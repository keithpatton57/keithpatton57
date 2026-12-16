# TikTok Shop Video Pipeline

Tools and examples for making vertical 9:16 TikTok Shop product videos.

## Files
- `build.py`: a Python builder for a repeatable 16-second, product-only sneaker commercial (720x1280, 30 fps). It lays out 8 timed shots cut to a music bed, adds slow continuous camera drift, adds an edge-tts voiceover, and runs an automatic QC check (`ffmpeg freezedetect`, a sliding-window motion check, a loop-seam check, and a format check) that fails the build if the video has frozen or still frames. Needs Python (OpenCV, NumPy, edge-tts), ffmpeg and a music bed at `assets/bed16.wav` (not included).
- `FORMULA.md`: the written style rules for that format: bright studio backgrounds, shoe size in frame, title placement, camera motion, a do-not list, the 8-shot list, and the QC gates.
- `maya-video-frame-sheet.jpg`: frames from an AI-presenter TikTok Shop video featuring an AI character showing embroidered black Vans Old Skool roses sneakers in a holiday-decorated room, with the on-screen hook "Roses on men's shoes?".
