from pathlib import Path

from PIL import Image

from app.converter import build_output_path, convert_image, detect_category, get_target_formats


def test_detect_category_returns_expected_group() -> None:
    assert detect_category("png") == "image"
    assert detect_category(".mp3") == "audio"
    assert detect_category("mkv") == "video"
    assert detect_category("docx") is None


def test_get_target_formats_excludes_source_format() -> None:
    targets = get_target_formats("png")
    assert "png" not in targets
    assert "jpg" in targets


def test_convert_image_png_to_jpg(tmp_path: Path) -> None:
    source = tmp_path / "source.png"
    output = tmp_path / "result.jpg"

    image = Image.new("RGBA", (32, 32), (0, 180, 120, 180))
    image.save(source, format="PNG")

    convert_image(source, output, "jpg")

    assert output.exists()
    assert output.suffix == ".jpg"


def test_build_output_path_uses_job_id_and_target_format(tmp_path: Path) -> None:
    result = build_output_path("abc123", "webp", tmp_path)
    assert result == tmp_path / "abc123.webp"
