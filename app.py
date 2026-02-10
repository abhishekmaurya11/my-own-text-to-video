import textwrap
import uuid
import wave
from pathlib import Path

import pyttsx3
from flask import Flask, jsonify, render_template, request, send_from_directory
from moviepy.editor import AudioFileClip, ImageClip, concatenate_videoclips
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "generated"
OUTPUT_DIR.mkdir(exist_ok=True)

MAX_CHARS_PER_CHUNK = 240
DEFAULT_FPS = 24

app = Flask(__name__)


def split_text_into_chunks(text: str, chunk_size: int = MAX_CHARS_PER_CHUNK) -> list[str]:
    words = text.split()
    if not words:
        return []

    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for word in words:
        add_len = len(word) + (1 if current else 0)
        if current and current_len + add_len > chunk_size:
            chunks.append(" ".join(current))
            current = [word]
            current_len = len(word)
        else:
            current.append(word)
            current_len += add_len

    if current:
        chunks.append(" ".join(current))

    return chunks


def synthesize_offline_audio(text_chunks: list[str], voice_id: str | None, speech_rate: int, temp_dir: Path) -> list[Path]:
    engine = pyttsx3.init()
    engine.setProperty("rate", speech_rate)

    if voice_id:
        for voice in engine.getProperty("voices"):
            if voice.id == voice_id:
                engine.setProperty("voice", voice.id)
                break

    paths: list[Path] = []
    for idx, chunk in enumerate(text_chunks, start=1):
        chunk_path = temp_dir / f"audio_{idx:04d}.wav"
        engine.save_to_file(chunk, str(chunk_path))
        engine.runAndWait()
        paths.append(chunk_path)

    engine.stop()
    return paths


def create_text_image(text: str, size: tuple[int, int]) -> "Image.Image":
    width, height = size
    image = Image.new("RGB", size, (13, 18, 38))
    draw = ImageDraw.Draw(image)

    title_font = ImageFont.load_default()
    body_font = ImageFont.load_default()

    title = "Offline Text-to-Video"
    draw.text((width * 0.08, height * 0.12), title, fill=(135, 188, 255), font=title_font)

    wrapped = textwrap.fill(text, width=max(22, int(width / 20)))
    draw.multiline_text(
        (width * 0.08, height * 0.24),
        wrapped,
        fill=(241, 245, 255),
        font=body_font,
        spacing=12,
    )

    footer = "Generated fully offline"
    draw.text((width * 0.08, height * 0.9), footer, fill=(147, 164, 203), font=ImageFont.load_default())

    return image


def get_wav_duration_seconds(wav_path: Path) -> float:
    with wave.open(str(wav_path), "rb") as wav_file:
        frame_count = wav_file.getnframes()
        frame_rate = wav_file.getframerate()
        return max(frame_count / float(frame_rate), 0.1)


def build_video_from_chunks(text_chunks: list[str], audio_paths: list[Path], size: tuple[int, int], fps: int, output_path: Path) -> None:
    clips = []
    audio_clips = []

    try:
        for chunk, audio_path in zip(text_chunks, audio_paths):
            duration = get_wav_duration_seconds(audio_path)
            frame = create_text_image(chunk, size=size)
            img_clip = ImageClip(frame).set_duration(duration)

            audio_clip = AudioFileClip(str(audio_path))
            audio_clips.append(audio_clip)
            clips.append(img_clip.set_audio(audio_clip))

        final_clip = concatenate_videoclips(clips, method="compose")
        final_clip.write_videofile(
            str(output_path),
            fps=fps,
            codec="libx264",
            audio_codec="aac",
            verbose=False,
            logger=None,
        )
        final_clip.close()
    finally:
        for clip in clips:
            clip.close()
        for audio_clip in audio_clips:
            audio_clip.close()


@app.route("/")
def index():
    voices = []
    try:
        engine = pyttsx3.init()
        for voice in engine.getProperty("voices"):
            voices.append({"id": voice.id, "name": voice.name})
        engine.stop()
    except Exception:
        voices = []
    return render_template("index.html", voices=voices)


@app.post("/generate")
def generate_video():
    text = request.form.get("text", "").strip()
    width = int(request.form.get("width", 1280))
    height = int(request.form.get("height", 720))
    fps = int(request.form.get("fps", DEFAULT_FPS))
    speech_rate = int(request.form.get("speech_rate", 170))
    voice_id = request.form.get("voice_id") or None

    if not text:
        return jsonify({"error": "Please provide text to generate video."}), 400
    if len(text) < 3:
        return jsonify({"error": "Text is too short. Please provide a longer sentence."}), 400

    video_id = uuid.uuid4().hex
    temp_dir = OUTPUT_DIR / f"tmp_{video_id}"
    temp_dir.mkdir(parents=True, exist_ok=True)
    video_path = OUTPUT_DIR / f"{video_id}.mp4"

    try:
        text_chunks = split_text_into_chunks(text)
        if not text_chunks:
            return jsonify({"error": "Could not create chunks from input text."}), 400

        audio_paths = synthesize_offline_audio(
            text_chunks=text_chunks,
            voice_id=voice_id,
            speech_rate=speech_rate,
            temp_dir=temp_dir,
        )

        build_video_from_chunks(
            text_chunks=text_chunks,
            audio_paths=audio_paths,
            size=(width, height),
            fps=fps,
            output_path=video_path,
        )

        return jsonify(
            {
                "video_url": f"/generated/{video_path.name}",
                "chunks": len(text_chunks),
                "mode": "offline",
            }
        )
    except Exception as exc:
        return jsonify({"error": f"Generation failed: {exc}"}), 500
    finally:
        for wav_file in temp_dir.glob("*.wav"):
            wav_file.unlink(missing_ok=True)
        temp_dir.rmdir()


@app.route("/generated/<path:filename>")
def download_generated(filename: str):
    return send_from_directory(OUTPUT_DIR, filename)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)
