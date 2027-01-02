"""Checks that run without Blender."""
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))


def test_requirements_lines_are_valid():
    for name in ("requirements.txt", "requirements-audio.txt"):
        for line in (ROOT / name).read_text().splitlines():
            if line.strip() and not line.startswith("#"):
                assert re.fullmatch(r"[A-Za-z0-9_.\-\[\]]+([<>=!~]=?[\w.*,<>=!~]+)?", line.strip()), (name, line)


def test_gitignore_covers_generated_files():
    for path in ("aether3d/__pycache__/x.cpython-312.pyc", "shot.blend", "shot.blend1", "output/a.png", ".env"):
        done = subprocess.run(["git", "check-ignore", "-q", "--no-index", path], cwd=ROOT)
        assert done.returncode == 0, path


def test_config_keeps_its_sections():
    config = yaml.safe_load((ROOT / "config/studio.yaml").read_text())
    assert config["production"]["resolution"] == {"width": 1920, "height": 1080}
    assert config["render"]["cycles"]["device"] == "CUDA"


def test_character_bible_is_complete():
    bible = json.loads((ROOT / "productions/look_test/characters.json").read_text())
    for spec in bible.values():
        assert {"name", "height", "skin", "tunic", "scarf", "boots", "hair", "accessories"} <= spec.keys()
        for key in ("skin", "tunic", "scarf", "boots", "hair"):
            assert len(spec[key]) == 3 and all(0 <= v <= 1 for v in spec[key])


def test_kaggle_kernel_is_valid_python():
    import studio_kaggle

    files = studio_kaggle.bundle()
    assert "scripts/studio_look.py" in files and "aether3d/blender/character.py" in files
    ast.parse(studio_kaggle.KERNEL.format(files=files))
