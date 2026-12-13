from PIL import Image
import numpy as np

from kawaii_lab.importer import (
    _extract_embedded_texture,
    _resolve_texture_path,
    _sample_texture_vertex_colors,
)


def test_diffuse_texture_is_sampled_at_uvs_and_respects_diffuse_tint(tmp_path):
    image_path = tmp_path / "diffuse.png"
    image = Image.new("RGBA", (2, 2))
    image.putpixel((0, 0), (255, 0, 0, 255))
    image.putpixel((1, 0), (0, 255, 0, 255))
    image.putpixel((0, 1), (0, 0, 255, 255))
    image.putpixel((1, 1), (255, 255, 255, 255))
    image.save(image_path)

    uv = np.array([[0, 1], [1, 1], [0, 0], [1, 0]], dtype=float)
    colors = _sample_texture_vertex_colors(image_path, uv, diffuse=(1.0, 0.5, 1.0, 1.0))

    assert colors.shape == (4, 4)
    assert colors.dtype == np.uint8
    assert np.array_equal(colors[0], [255, 0, 0, 255])
    assert np.array_equal(colors[1], [0, 127, 0, 255])
    assert np.array_equal(colors[2], [0, 0, 255, 255])
    assert np.array_equal(colors[3], [255, 127, 255, 255])


def test_texture_path_resolves_relative_to_model_folder(tmp_path):
    model_folder = tmp_path / "character"
    texture_folder = model_folder / "Textures"
    texture_folder.mkdir(parents=True)
    texture = texture_folder / "body.png"
    texture.write_bytes(b"test")

    # If the absolute path in the FBX is stale, fall back to a matching texture
    # beside the model or in its common Textures folder.
    resolved = _resolve_texture_path(model_folder / "character.fbx", r"D:\Missing\body.png")
    assert resolved == texture.resolve()

    # A different missing basename must still be reported as unresolved.
    resolved = _resolve_texture_path(model_folder / "character.fbx", r"D:\Missing\missing_body.png")
    assert resolved is None

    resolved = _resolve_texture_path(model_folder / "character.fbx", "Textures/body.png")
    assert resolved == texture.resolve()


def test_embedded_texture_marker_is_reported_as_unresolved(tmp_path):
    assert _resolve_texture_path(tmp_path / "character.fbx", "*0") is None


def test_embedded_texture_payload_can_be_extracted_to_a_local_cache():
    class Texture:
        filename = "embedded.png"
        data = b"\x89PNG\r\n\x1a\n"

    class Source:
        embedded_textures = [Texture()]

    path = _extract_embedded_texture(Source(), "*0")
    assert path is not None
    assert path.suffix == ".png"
    assert path.is_file()
