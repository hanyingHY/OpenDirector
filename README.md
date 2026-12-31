# Last frame of an interpolated video

The same synthetic 320 × 180 MP4 was imported in two isolated local Chrome projects. Its first 15 frames are blue and the last is red. It has 2 seconds of 48 kHz AAC audio. The test used Enhance & audio → Frame interpolation → 30 FPS → Generate and hovered over the output node through the end of playback.

| Canvas | Revision | Picture | Last frame |
| --- | --- | --- | --- |
| before.png | 23dd72ef647dd2ec00561cc7624f5f93b439f112 | before.mp4, 53 frames | Blue |
| after.png | 1ce999a1682b9b4f9070860aa53587b47e24e7ec | after.mp4, 60 frames | Red |

The left node in both screenshots is the input at the start. The right node is the result at the end. See setup.png for the selected frame rate. paired.json includes the input FFmpeg command, per-frame center RGB, video and audio metadata, playback counters and a digest of ordered AAC packet timestamps, durations and payload hashes. The output players both ended at two seconds because the audio lasted two seconds.

boundaries.json records separate calls to the committed Python helper for 14 synthetic inputs at 16 target settings on FFmpeg 9.0.2. filter-comparison.json records a separate pre-commit experiment with the equivalent FFmpeg filter on 21 inputs at 29 target settings. One VFR sample with B frames has a different final frame duration across builds. The CLI experiments use 96 × 64 inputs.
