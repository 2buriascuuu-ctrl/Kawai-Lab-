from pathlib import Path
import tomllib


def test_runtime_floor_and_assimp_version_are_pinned():
    data = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    assert data["project"]["requires-python"] == ">=3.12"
    assert "assimp-py==1.2.0" in data["project"]["dependencies"]
