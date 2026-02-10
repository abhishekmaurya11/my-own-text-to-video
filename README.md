# my-own-text-to-video

A dynamic **Text-to-Video** web app that generates an MP4 with both:
- rendered text visuals
- synchronized spoken narration

This version is designed for **offline use** and long scripts (including hour-scale generation depending on your machine resources).

## Why this version is better
- Works **without internet** for speech synthesis (uses system TTS voices via `pyttsx3`)
- Handles long content by splitting input text into chunks and stitching clips together
- Lets you select system voice, speech rate, resolution, and FPS

## Tech stack
- Flask (web server)
- pyttsx3 (offline speech generation)
- MoviePy (video + audio composition)
- Pillow (server-side text rendering into frames)

## Install and run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Then open: `http://localhost:8000`

## Notes for hours-long generation
- Prefer lower FPS (e.g., 12–24) for faster rendering
- Use 720p instead of 1080p if generation is too slow
- Keep enough disk space for long outputs
- Rendering performance depends on CPU and ffmpeg availability

## Architecture reference inspiration
Implementation patterns were inspired by publicly available open-source examples and docs:
- Flask form + JSON endpoint patterns
- MoviePy clip composition workflows
- Offline `pyttsx3` synthesis usage patterns

(Implementation in this repository is written from scratch.)
