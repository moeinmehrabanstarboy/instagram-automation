import json
from pathlib import Path

import pytest
from PIL import Image

from instagram_automation.render import (
    _background,
    _reel_scenes,
    render_carousel,
    render_slide,
    validate_carousel,
    validate_reel,
)


def test_render_slide_has_instagram_portrait_dimensions(tmp_path: Path):
    output = render_slide("قبل از کلیک، فرستنده پیام را بررسی کن", 0, 3, tmp_path / "cover.jpg")
    with Image.open(output) as image:
        assert image.size == (1080, 1350)
        assert image.format == "JPEG"


def test_carousel_builds_multiple_slides(tmp_path: Path):
    files = render_carousel(["اسلاید نخست آموزشی", "راهکار دوم برای پیشگیری", "جمع‌بندی ایمن و کاربردی"], tmp_path)
    assert len(files) == 3
    assert all(path.exists() for path in files)


def test_reel_scenes_use_script_sentences_and_bound_scene_count():
    script = "جمله نخست برای آموزش. جمله دوم برای پیشگیری. جمله سوم برای جمع‌بندی."
    assert _reel_scenes(script, ["اسلاید جایگزین اول", "اسلاید جایگزین دوم"]) == [
        "جمله نخست برای آموزش.", "جمله دوم برای پیشگیری.", "جمله سوم برای جمع‌بندی."
    ]


def test_reel_scenes_fall_back_to_slides_for_short_script():
    slides = ["اسلاید نخست آموزشی", "راهکار دوم برای پیشگیری", "جمع‌بندی ایمن و کاربردی"]
    assert _reel_scenes("کوتاه", slides) == slides


def test_carousel_media_validator_rejects_non_instagram_dimensions(tmp_path: Path):
    wrong_size = tmp_path / "wrong.jpg"
    Image.new("RGB", (800, 800)).save(wrong_size, format="JPEG")
    with pytest.raises(ValueError, match="3 and 10"):
        validate_carousel([wrong_size])


def test_carousel_media_validator_rejects_corrupted_image(tmp_path: Path):
    broken = tmp_path / "broken.jpg"
    broken.write_bytes(b"not a jpeg" * 200)
    with pytest.raises(ValueError, match="integrity"):
        validate_carousel([broken] * 3)


def test_reel_validator_requires_h264_and_stereo_aac(monkeypatch, tmp_path: Path):
    reel = tmp_path / "reel.mp4"
    reel.write_bytes(b"valid-sized-placeholder" * 1000)

    class Result:
        returncode = 0
        stdout = json.dumps({
            "streams": [
                {"codec_type": "video", "codec_name": "h264", "width": 1080, "height": 1920},
                {"codec_type": "audio", "codec_name": "aac", "sample_rate": "48000", "channels": 2},
            ],
            "format": {"duration": "20.0"},
        })

    monkeypatch.setattr("instagram_automation.render.shutil.which", lambda name: "/usr/bin/ffprobe")
    monkeypatch.setattr("instagram_automation.render.subprocess.run", lambda *args, **kwargs: Result())
    validate_reel(reel)


def test_reel_validator_rejects_missing_aac_track(monkeypatch, tmp_path: Path):
    reel = tmp_path / "reel.mp4"
    reel.write_bytes(b"valid-sized-placeholder" * 1000)

    class Result:
        returncode = 0
        stdout = json.dumps({
            "streams": [
                {"codec_type": "video", "codec_name": "h264", "width": 1080, "height": 1920},
            ],
            "format": {"duration": "20.0"},
        })

    monkeypatch.setattr("instagram_automation.render.shutil.which", lambda name: "/usr/bin/ffprobe")
    monkeypatch.setattr("instagram_automation.render.subprocess.run", lambda *args, **kwargs: Result())
    with pytest.raises(ValueError, match="stereo AAC"):
        validate_reel(reel)


def test_reel_validator_rejects_malformed_ffprobe_json_shapes(monkeypatch, tmp_path: Path):
    reel = tmp_path / "reel.mp4"
    reel.write_bytes(b"valid-sized-placeholder" * 1000)

    class Result:
        returncode = 0
        stdout = json.dumps({"streams": [None], "format": {"duration": "20.0"}})

    monkeypatch.setattr("instagram_automation.render.shutil.which", lambda name: "/usr/bin/ffprobe")
    monkeypatch.setattr("instagram_automation.render.subprocess.run", lambda *args, **kwargs: Result())
    with pytest.raises(ValueError, match="metadata is invalid"):
        validate_reel(reel)


def test_background_gradient_has_expected_dimensions_and_uniform_rows():
    image = _background((64, 80))
    assert image.size == (64, 80)
    assert image.getpixel((0, 0)) == image.getpixel((63, 0))
    assert image.getpixel((0, 79)) == image.getpixel((63, 79))
    assert image.getpixel((0, 0)) != image.getpixel((0, 79))
