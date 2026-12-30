"""Decode real multipart file parts captured by the project's httpx.MockTransport test helper."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from random import Random
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from PIL import Image, __version__


FILES = ('packages/core/src/opendirector/media/image_normalize.py',
         'packages/core/src/opendirector/integrations/reference_inputs.py',
         'packages/core/src/opendirector/integrations/providers.py',
         'tests/python/canvas/test_reference_image_normalize.py')


def sample(mode, width, transparent):
    if mode == 'I;16':
        key = 32768
        side = key.to_bytes(2, 'little') * (width // 4)
        center = (16448).to_bytes(2, 'little') * (width // 4) + (32769).to_bytes(2, 'little') * (width // 4)
        normal = side + center + side
        blank = side * 4
        rng = Random(7)
        band = b''.join(side + rng.randbytes(width) + side for _ in range(384))
        pixels = blank * 384 + normal * 768 + band + normal * 768 + blank * 384
        image = Image.frombytes(mode, (width, 2688), pixels)
        stream = BytesIO()
        image.save(stream, 'PNG', transparency=key)
        return stream.getvalue()
    # Known, reproducible PNG fixtures. Complexity in the center band makes JPEG smaller.
    key = (0, 255, 0) if mode == 'RGB' else 0
    foreground = (21, 47, 145) if mode == 'RGB' else 152
    image = Image.new(mode, (width, 2688), key)
    image.paste(foreground, (width // 4, 384, 3 * width // 4, 2304))
    size = (width // 2, 384)
    pixels = Random(7).randbytes(size[0] * size[1] * len(image.getbands()))
    image.paste(Image.frombytes(mode, size, pixels), (width // 4, 1152))
    stream = BytesIO()
    image.save(stream, 'PNG', **({'transparency': key} if transparent else {}))
    return stream.getvalue()


def record(folder, name, data):
    with Image.open(BytesIO(data)) as image:
        fmt = image.format
        if image.mode == 'I;16':
            assert image.info['transparency'] == 32768 and image.getpixel((10, 10)) == 32768
            assert image.getpixel((image.width // 2, image.height // 3)) == 32769
            assert image.getpixel((image.width // 3, image.height // 3)) == 16448
            samples = [255] * 65536
            samples[32768] = 0
            alpha = image.convert('I').point(samples, 'L')
        else:
            alpha = image.convert('RGBA').getchannel('A')
        points = [image.getpixel((x, image.height // 3)) for x in (image.width // 3, 2 * image.width // 3)]
        path = folder / (name + ('.png' if fmt == 'PNG' else '.jpg'))
        if path.exists():
            assert path.read_bytes() == data, 'Two serializers produced different files'
        else:
            path.write_bytes(data)
        return dict(file=path.name, samplePixels=points, format=fmt, mode=image.mode, size=image.size, bytes=len(data),
                    sha256=sha256(data).hexdigest(), transparencyKey=image.info.get('transparency'),
                    alphaRange=alpha.getextrema(), backgroundAlpha=alpha.getpixel((10, 10)),
                    foregroundAlpha=alpha.getpixel((image.width // 2, image.height // 3)),
                    nonBinaryAlpha=sum(alpha.histogram()[1:255]))


def capture(folder, out):
    sys.path[:0] = [str(folder / 'packages/core/src'), str(folder / 'tests/python/canvas')]
    from test_reference_image_normalize import meta_for, submit_and_capture, task_for
    from opendirector.media import image_normalize
    assert Path(image_normalize.__file__).resolve() == folder / FILES[0]
    for mode, width, transparent in [('RGB', 6336, True), ('L', 6336, True), ('I;16', 6336, True),
                                     ('RGB', 6336, False), ('RGB', 5760, True)]:
        name = f'{mode}-{width}-'.replace(';', '') + ('tRNS' if transparent else 'opaque')
        data = sample(mode, width, transparent)
        source = record(out, name + '-input', data)
        assert source['backgroundAlpha'] == (0 if transparent else 255)
        assert source['foregroundAlpha'] == 255
        meta = meta_for(width, 2688)
        for model in ['MiniMax-H3-Ref2VA-BF16-Turbo8', 'FastH3-Omni']:
            for pinned in [False, True]:
                task = {**task_for(meta['id']), 'parameters': {'duration': 5, 'size': '832x480'}}
                if pinned:
                    task['referenceRoles'] = [{'assetId': meta['id'], 'role': 'keyframe', 'frameTimeMs': 1000}]
                with TemporaryDirectory() as work:
                    parts = submit_and_capture(Path(work), model, task, {meta['id']: (data, meta)})
                field, = [f for f in ('input_reference', 'input_references', 'guide_files') if f in parts]
                assert (field == 'guide_files') == pinned
                part, = parts[field]
                result = part.get_payload(decode=True)
                wire = record(out, name + '-multipart', result)
                assert part.get_content_type() == 'image/' + wire['format'].lower()
                assert wire['size'] == ((5760, 2444) if width == 6336 else (5760, 2688))
                assert wire['foregroundAlpha'] == 255
                if width == 5760:
                    assert result == data
                yield dict(name=name, model=model, field=field, filename=part.get_filename(),
                           mime=part.get_content_type(), source=source, wire=wire, verbatim=result == data)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('repository', type=Path)
    parser.add_argument('revision')
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    git = ['git', '-C', str(args.repository.resolve())]
    revision = subprocess.check_output([*git, 'rev-parse', '--verify', args.revision + '^{commit}'], text=True).strip()
    args.output.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory() as temp:
        folder = Path(temp).resolve()
        archive = folder / 'source.zip'
        subprocess.run([*git, 'archive', '--format=zip', '-o', archive, revision,
                        'packages/core/src', 'tests/python/canvas'], check=True)
        with ZipFile(archive) as source:
            source.extractall(folder)
        blobs = {}
        for path in FILES:
            oid = subprocess.check_output([*git, 'rev-parse', revision + ':' + path], text=True).strip()
            actual = subprocess.check_output([*git, 'hash-object', '--no-filters', folder / path], text=True).strip()
            assert oid == actual, path
            blobs[path] = oid
        cases = list(capture(folder, args.output))
    receipt = dict(commit=revision, sourceBlobs=blobs, capturedUtc=datetime.now(timezone.utc).isoformat(),
                   python=sys.version.split()[0], pillow=__version__, scriptSha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                   scope='Synthetic PNG files, real provider multipart encoding, httpx.MockTransport, no model inference',
                   cases=cases)
    (args.output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    for case in cases[::4]:
        print(case['name'], case['wire'])


if __name__ == '__main__':
    main()
