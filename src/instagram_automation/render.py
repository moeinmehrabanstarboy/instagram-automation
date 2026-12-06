from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

WIDTH, HEIGHT = 1080, 1350
BACKGROUND = (13, 24, 42)
ACCENT = (56, 189, 166)
WHITE = (247, 249, 252)
MUTED = (187, 200, 216)


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf" if bold else "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def _latin_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidate = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    if Path(candidate).exists():
        return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def _wrap(text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        proposal = f"{current} {word}".strip()
        try:
            width = font.getlength(proposal, direction="rtl")
        except (TypeError, ValueError):
            width = font.getlength(proposal)
        if width <= max_width or not current:
            current = proposal
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _background(size: tuple[int, int] = (WIDTH, HEIGHT)) -> Image.Image:
    width, height = size
    # Render one vertical pixel column, then expand it with a nearest-neighbour
    # resize. This preserves the row gradient while avoiding millions of Python
    # pixel assignments on the free GitHub-hosted runner.
    gradient = Image.new("RGB", (1, height))
    top = (9, 18, 33)
    bottom = (18, 39, 57)
    for y in range(height):
        ratio = y / max(1, height - 1)
        color = tuple(round(top[channel] * (1 - ratio) + bottom[channel] * ratio) for channel in range(3))
        gradient.putpixel((0, y), color)
    image = gradient.resize(size, Image.Resampling.NEAREST)
    glow = Image.new("RGBA", size, (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    glow_draw.ellipse((-260, int(height * 0.55), 390, height + 40), fill=(31, 174, 157, 38))
    glow_draw.ellipse((760, -240, 1320, 320), fill=(31, 174, 157, 28))
    glow = glow.filter(ImageFilter.GaussianBlur(105))
    return Image.alpha_composite(image.convert("RGBA"), glow).convert("RGB")


def render_slide(text: str, index: int, total: int, output: Path, brand: str = "ردپای حقیقت") -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    image = _background()
    draw = ImageDraw.Draw(image)

    # Editorial frame and restrained accent elements.
    draw.rounded_rectangle((70, 70, 1010, 1280), radius=42, outline=(43, 68, 91), width=3)
    draw.rounded_rectangle((88, 88, 992, 104), radius=8, fill=ACCENT)
    draw.rounded_rectangle((88, 145, 370, 202), radius=18, fill=(22, 48, 65))
    draw.rounded_rectangle((88, 145, 96, 202), radius=4, fill=ACCENT)

    brand_font = _font(34, bold=True)
    label_font = _font(22)
    title_font = _font(67 if len(text) < 70 else 56, bold=True)
    footer_font = _font(25)
    small_font = _latin_font(20)

    draw.text((950, 165), brand, font=brand_font, fill=ACCENT, anchor="ra", direction="rtl")
    draw.text((340, 174), "آموزش امنیت دیجیتال", font=label_font, fill=MUTED, anchor="ra", direction="rtl")

    lines = _wrap(text, title_font, 790)
    line_height = 112 if title_font.size >= 65 else 96
    visible_lines = lines[:8]
    block_height = len(visible_lines) * line_height
    y = max(390, min(780, (HEIGHT - block_height) // 2))
    draw.rounded_rectangle((915, y - 10, 930, y + min(block_height, 720)), radius=7, fill=ACCENT)
    for line in visible_lines:
        draw.text((880, y), line, font=title_font, fill=WHITE, anchor="ra", direction="rtl", spacing=10)
        y += line_height

    draw.line((145, 1112, 935, 1112), fill=(45, 68, 88), width=2)
    draw.text((935, 1150), "آگاهی، اولین قدم پیشگیری است", font=footer_font, fill=MUTED, anchor="ra", direction="rtl")
    draw.text((145, 1150), f"{index + 1:02d} / {total:02d}", font=small_font, fill=ACCENT, anchor="la")
    progress_width = round(790 * (index + 1) / max(total, 1))
    draw.rounded_rectangle((145, 1218, 935, 1226), radius=4, fill=(35, 54, 72))
    draw.rounded_rectangle((145, 1218, 145 + progress_width, 1226), radius=4, fill=ACCENT)

    image.save(output, format="JPEG", quality=93, optimize=True)
    return output


def validate_carousel(paths: list[Path]) -> None:
    """Verify every export is a decodable Instagram portrait JPEG before upload."""
    if not 3 <= len(paths) <= 10:
        raise ValueError("Carousel requires between 3 and 10 image assets")
    for path in paths:
        if not path.is_file() or not 1_000 <= path.stat().st_size <= 8 * 1024 * 1024:
            raise ValueError("Carousel image is missing or outside the allowed file-size range")
        try:
            with Image.open(path) as image:
                if image.format != "JPEG" or image.size != (WIDTH, HEIGHT):
                    raise ValueError("Carousel images must be 1080x1350 JPEG files")
                image.verify()
        except (OSError, ValueError) as exc:
            raise ValueError("Carousel image failed media integrity validation") from exc


def render_carousel(slides: list[str], output_dir: Path) -> list[Path]:
    if not 3 <= len(slides) <= 10:
        raise ValueError("Carousel requires between 3 and 10 slides")
    paths = [
        render_slide(text, index, len(slides), output_dir / f"slide-{index + 1:02d}.jpg")
        for index, text in enumerate(slides)
    ]
    validate_carousel(paths)
    return paths


def _reel_scenes(script: str, fallback_slides: list[str]) -> list[str]:
    scenes = [part.strip() for part in re.split(r"(?<=[.!؟?])\s+|[\r\n]+", script) if len(part.strip()) >= 12]
    if len(scenes) < 3:
        return fallback_slides
    if len(scenes) > 8:
        # Merge adjacent sentences into a maximum of eight readable scenes.
        merged: list[str] = []
        target = (len(scenes) + 7) // 8
        for index in range(0, len(scenes), target):
            merged.append(" ".join(scenes[index:index + target]))
        scenes = merged[:8]
    return scenes


def _render_reel_scene(text: str, index: int, total: int, output: Path) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    size = (1080, 1920)
    image = _background(size)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((62, 70, 1018, 1850), radius=48, outline=(43, 68, 91), width=3)
    draw.rounded_rectangle((92, 100, 988, 118), radius=9, fill=ACCENT)
    brand_font = _font(38, bold=True)
    label_font = _font(27)
    title_font = _font(64 if len(text) < 80 else 53, bold=True)
    footer_font = _font(29)
    small_font = _latin_font(22)
    draw.text((950, 190), "ردپای حقیقت", font=brand_font, fill=ACCENT, anchor="ra", direction="rtl")
    draw.text((950, 250), "آموزش امنیت دیجیتال", font=label_font, fill=MUTED, anchor="ra", direction="rtl")
    lines = _wrap(text, title_font, 810)[:10]
    line_height = 112 if title_font.size >= 64 else 96
    block_height = len(lines) * line_height
    y = max(500, min(1080, (1920 - block_height) // 2))
    draw.rounded_rectangle((930, y - 18, 948, y + min(block_height, 980)), radius=8, fill=ACCENT)
    for line in lines:
        draw.text((890, y), line, font=title_font, fill=WHITE, anchor="ra", direction="rtl", spacing=10)
        y += line_height
    draw.line((145, 1650, 935, 1650), fill=(45, 68, 88), width=2)
    draw.text((935, 1705), "آگاهی، اولین قدم پیشگیری است", font=footer_font, fill=MUTED, anchor="ra", direction="rtl")
    draw.text((145, 1707), f"{index + 1:02d}/{total:02d}", font=small_font, fill=ACCENT, anchor="la")
    progress_width = round(790 * (index + 1) / max(total, 1))
    draw.rounded_rectangle((145, 1790, 935, 1800), radius=5, fill=(35, 54, 72))
    draw.rounded_rectangle((145, 1790, 145 + progress_width, 1800), radius=5, fill=ACCENT)
    image.save(output, format="JPEG", quality=92, optimize=True)
    return output


def validate_reel(path: Path) -> None:
    """Confirm a vertical H.264 MP4 with the AAC audio stream expected by publishing specs."""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe is required to validate the generated Reel")
    if not path.is_file() or not 10_000 <= path.stat().st_size <= 100 * 1024 * 1024:
        raise ValueError("Reel file is missing or outside the allowed file-size range")
    result = subprocess.run(
        [
            ffprobe, "-v", "error",
            "-show_entries", "stream=codec_type,codec_name,width,height,sample_rate,channels",
            "-show_entries", "format=duration", "-of", "json", str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    if result.returncode != 0:
        raise ValueError("Generated Reel could not be inspected by ffprobe")
    try:
        payload = json.loads(result.stdout)
        if not isinstance(payload, dict):
            raise TypeError("ffprobe response must be an object")
        streams = payload.get("streams", [])
        format_info = payload.get("format", {})
        if not isinstance(streams, list) or not all(isinstance(item, dict) for item in streams):
            raise TypeError("ffprobe streams must be a list of objects")
        if not isinstance(format_info, dict):
            raise TypeError("ffprobe format must be an object")
        duration = float(format_info.get("duration", 0))
    except (ValueError, TypeError, json.JSONDecodeError, AttributeError) as exc:
        raise ValueError("Generated Reel metadata is invalid") from exc
    video_streams = [stream for stream in streams if stream.get("codec_type") == "video"]
    audio_streams = [stream for stream in streams if stream.get("codec_type") == "audio"]
    video = video_streams[0] if len(video_streams) == 1 else {}
    audio = audio_streams[0] if len(audio_streams) == 1 else {}
    if (
        len(streams) != 2
        or video.get("codec_name") != "h264"
        or video.get("width") != 1080
        or video.get("height") != 1920
        or audio.get("codec_name") != "aac"
        or audio.get("sample_rate") != "48000"
        or audio.get("channels") != 2
        or not 3 <= duration <= 90
    ):
        raise ValueError("Reel must be a 3–90 second 1080x1920 H.264 MP4 with stereo AAC audio at 48 kHz")


def render_reel(
    slides: list[str], output: Path, seconds_per_slide: int = 4, reel_script: str = ""
) -> Path | None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None
    if not 2 <= seconds_per_slide <= 12:
        raise ValueError("seconds_per_slide must be between 2 and 12")
    scenes = _reel_scenes(reel_script, slides)
    if not scenes:
        raise ValueError("Reel requires at least one scene")
    frame_dir = output.parent / "reel-frames"
    frame_dir.mkdir(parents=True, exist_ok=True)
    # Delete stale frames so a resumed run cannot mix old and new storyboards.
    for stale in frame_dir.glob("scene-*.jpg"):
        stale.unlink()
    frames = [
        _render_reel_scene(text, index, len(scenes), frame_dir / f"scene-{index + 1:02d}.jpg")
        for index, text in enumerate(scenes)
    ]
    listing = frame_dir / "concat.txt"
    listing.write_text(
        "".join(f"file '{frame.name}'\nduration {seconds_per_slide}\n" for frame in frames)
        + f"file '{frames[-1].name}'\n",
        encoding="utf-8",
    )
    duration = seconds_per_slide * len(frames)
    command = [
        ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
        "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
        "-map", "0:v:0", "-map", "1:a:0", "-t", str(duration),
        "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-profile:v", "high",
        "-preset", "veryfast", "-crf", "23", "-maxrate", "10M", "-bufsize", "20M",
        "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
        "-shortest", "-movflags", "+faststart", str(output),
    ]
    subprocess.run(command, cwd=frame_dir, check=True, capture_output=True, text=True, timeout=180)
    validate_reel(output)
    return output
