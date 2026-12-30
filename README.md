# Video matting duration evidence

The browser fixture uses the same 64 x 36, 24 fps synthetic input for pattern.mp4, before.mp4, after.mp4 and input.png. before.mp4 is the baseline output from 23dd72ef647dd2ec00561cc7624f5f93b439f112; after.mp4 is the candidate output from 6099fdc89f3d1499becdaee61e5d2f60c92af396. The two Trim panel screenshots show 1.77 s before and 1.00 s after.

The application path conforms the browser input to CFR H.264/AAC before matting. boundaries.json covers the application path across backgrounds, short and long audio, delayed audio, VFR input after conform, one-frame input, WebM after conform and no-audio input. raw-boundary.webm is the separately labeled raw WebM control that intentionally bypasses conform. raw-base.json and boundaries.json record the exact input hash. SAM3 uses the repository HTTPX tracking fixture.
