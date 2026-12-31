# Last frame of an interpolated video

The same synthetic 320 × 180 MP4 was imported in isolated local Chrome projects. Its first 15 frames are blue and the last is red. It has 2 seconds of 48 kHz AAC audio. The test used Enhance & audio → Frame interpolation → 30 FPS → Generate and hovered over the output node through the end of playback.

| Canvas | Revision | Picture | Last frame |
| --- | --- | --- | --- |
| before.png | 34f1f13df46ee35ed16266cfe1f7dd4c54ee8fac | before.mp4, 53 frames | Blue |
| after.png | 716bef1e62fd44d9548d7447715ca8d874cba0c8 | after.mp4, 60 frames | Red |

The left node in both screenshots is the input at the start. The right node is the result at the end. See setup.png for the selected frame rate. paired.json includes the input FFmpeg command, per-frame center RGB, video and audio metadata, playback counters and a digest of ordered AAC packet timestamps, durations and payload hashes. The two-second AAC track brought both players to the same end time. A third run on the local merge tree reproduced the candidate output byte for byte.

boundaries.json records separate calls to the committed Python helper for 14 synthetic inputs at 16 target settings on FFmpeg 9.0.2. filter-comparison.json records a separate pre-commit experiment with the equivalent FFmpeg filter on 21 inputs at 29 target settings. One VFR sample with B frames has a different final frame duration across builds. The CLI experiments use 96 × 64 inputs.

The motion regression uses a separate synthetic clip. A four-pixel white stripe steps left eight pixels at a time. It skips x=46 between x=48–51 and x=40–43. The test checks whether any decoded frame has a bright green channel at (46, 32). The white stripe crosses that position only during interpolation. The blue background and the red final frame both have low green values.

motion-cross.json records the FFmpeg 7.1 and 9.0.2 commands for the production filter in the first revision. The follow-up changes only the test. The green channel peaks at 255 for 8→30 FPS and 248 for 24→60 FPS on both builds. Reversing the blend inputs in a temporary copy gives a peak of zero while still producing 60 and 120 frames with the red terminal marker.
