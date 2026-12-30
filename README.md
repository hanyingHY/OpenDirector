# Video matting duration evidence

All media in this directory came from the same 64 x 36, 24 fps synthetic input. before.mp4 is the baseline output from 23dd72ef647dd2ec00561cc7624f5f93b439f112; after.mp4 is the candidate output from 6099fdc89f3d1499becdaee61e5d2f60c92af396. input.png shows the local video-matting setup. The two Trim panel screenshots show 1.77 s before and 1.00 s after.

The application path conforms the input to CFR H.264/AAC before matting. boundaries.json covers the application path across backgrounds, short and long audio, delayed audio, VFR input after conform, one-frame input, and a raw WebM control. The raw WebM control intentionally bypasses conform and is reported separately. SAM3 uses the repository HTTPX tracking fixture.
