"""Measure the matted output against its picture on a pinned OpenDirector Git revision."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from PIL import Image


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1] / 'worktrees/OD16'
BACKGROUNDS = ('black', 'green', 'transparent')
BASE = '23dd72ef647dd2ec00561cc7624f5f93b439f112'


def command(*args):
    return subprocess.check_output(args, timeout=30, stdin=subprocess.DEVNULL)


def make_source(path, label):
    rate = {'ntsc': '30000/1001', 'vfr': '10', 'webm25': '25'}.get(label, '24')
    length = '0.04' if label == 'single' else '1'
    args = ['ffmpeg', '-nostdin', '-v', 'error', '-n', '-f', 'lavfi', '-i',
            f'testsrc2=size=64x36:rate={rate}:duration={length}']
    if label == 'delayed':
        args += ['-itsoffset', '0.25']
    if label != 'silent-video':
        audio = '0.5' if label == 'ntsc' else '1.8'
        args += ['-f', 'lavfi', '-i', f'sine=frequency=440:sample_rate=48000:duration={audio}']
    if label == 'vfr':
        args += ['-vf', "select='eq(n,0)+eq(n,1)+eq(n,4)+eq(n,8)'", '-fps_mode', 'passthrough']
    if path.suffix == '.webm':
        args += ['-c:v', 'libvpx', '-c:a', 'libopus']
    else:
        args += ['-c:v', 'libx264', '-c:a', 'aac']
    command(*args, '-threads:v', '1', path)
    return args + ['-threads:v', '1', path.name]


def inspect(path):
    result = json.loads(command('ffprobe', '-v', 'error', '-count_frames', '-show_entries',
        'format=duration:stream=codec_name,codec_type,start_time,duration,nb_read_frames,r_frame_rate',
        '-of', 'json', path))
    video, *audio = result['streams']
    times = json.loads(command('ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                               'frame=best_effort_timestamp_time', '-of', 'json', path))['frames']
    pts = [float(frame['best_effort_timestamp_time']) for frame in times]
    assert len(pts) == int(video['nb_read_frames'])
    return {'sha256': sha256(path.read_bytes()).hexdigest(), 'frames': len(pts), 'pts': pts,
            'video': video, 'audio': audio, 'seconds': float(result['format']['duration'])}


def check_case(media, label, folder, shared=None):
    folder.mkdir()
    direct = label in ('silent-video', 'webm25', 'webm24-direct')
    original = folder / ('raw.webm' if label.startswith('webm') else 'raw.mp4')
    if shared is None:
        args = make_source(original, label)
    else:
        fixture, args = shared
        original.write_bytes(fixture.read_bytes())
    fps = media.video_info(original)['fps']
    clip = original if direct else media.conform(original, folder / 'clip.mp4', width=64, height=36, fps=fps)
    source = inspect(clip)
    info = media.video_info(clip)
    if label.startswith('webm') and direct:
        assert 'duration' not in source['video'] and info.get('videoDuration', 0) == 0
    mask = Image.new('L', (64, 36), 0)
    mask.paste(255, (0, 0, 32, 36))
    for index in range(source['frames']):
        mask.save(folder / f'{index:05d}.png')
    expected = source['frames'] / fps
    outputs = {}
    for background in BACKGROUNDS:
        _, ext = media.matte(clip, str(folder / '%05d.png'), fps, folder / background, background=background)
        result = inspect(folder / f'{background}.{ext}')
        assert bool(result['audio']) == bool(source['audio'])
        if label != 'webm24-direct':
            assert result['frames'] == source['frames'], (label, background, result['frames'], source['frames'])
            assert abs(result['seconds'] - expected) <= 1 / fps, (label, background, result['seconds'], expected)
        outputs[background] = result
        print(label, background, result['frames'], result['seconds'], flush=True)
    return {'sourceCommand': args, 'direct': direct, 'input': inspect(original), 'matteInput': source,
            'expected': expected, 'fps': fps, 'outputs': outputs}


def main():
    revision, name = sys.argv[1:]
    report = HERE / name
    assert report.parent == HERE and not report.exists()
    os.environ.update(CUDA_VISIBLE_DEVICES='', OPENDIRECTOR_HWACCEL='off')
    commit = command('git', '-C', REPO, 'rev-parse', '--verify', revision + '^{commit}').decode().strip()
    assert commit == revision
    with TemporaryDirectory(prefix='od16-check-') as tmp:
        root = Path(tmp)
        data = command('git', '-C', REPO, 'archive', '--format=zip', commit, 'packages/core/src')
        with ZipFile(BytesIO(data)) as snapshot:
            snapshot.extractall(root)
        sys.path.insert(0, str(root / 'packages/core/src'))
        from opendirector.media import processing
        assert Path(processing.__file__).is_relative_to(root)
        labels = ('long', 'ntsc', 'delayed', 'vfr', 'single', 'webm24', 'silent-video', 'webm25')
        fixture = HERE / 'shared-24.webm'
        if commit == BASE:
            if fixture.exists():
                fixture.unlink()
            args = make_source(fixture, 'webm24')
            cases = {}
        else:
            prior = json.loads((HERE / 'raw-base.json').read_bytes())
            assert prior['revision'] == BASE and prior['scriptSha256'] == sha256(Path(__file__).read_bytes()).hexdigest()
            original = prior['rawWebmWithoutConform']
            assert sha256(fixture.read_bytes()).hexdigest() == original['input']['sha256']
            args = original['sourceCommand']
            cases = {label: check_case(processing, label, root / label, (fixture, args) if label == 'webm24' else None)
                     for label in labels}
        raw = check_case(processing, 'webm24-direct', root / 'webm24-direct', (fixture, args))
        if commit != BASE:
            assert raw['input'] == original['input'] == cases['webm24']['input']
            for background in BACKGROUNDS:
                assert raw['outputs'][background]['pts'] == original['outputs'][background]['pts']
    receipt = {'revision': commit, 'scriptSha256': sha256(Path(__file__).read_bytes()).hexdigest(),
               'time': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
               'ffmpeg': command('ffmpeg', '-version').decode().splitlines()[0],
               'scope': 'Real FFmpeg with synthetic half-frame masks. Direct probes bypass conform. No model calls.',
               'cases': cases, 'rawWebmWithoutConform': raw}
    with report.open('x', encoding='utf-8', newline='\n') as dest:
        print(json.dumps(receipt, indent=2), file=dest)


if __name__ == '__main__':
    main()
