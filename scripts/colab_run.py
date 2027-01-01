"""Download Blender on Colab (GPU runtime) and render the test frame.

Usage in a Colab cell:  !python scripts/colab_run.py
"""
import hashlib
import json
import os
import re
import subprocess
import tarfile
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CACHE = Path(os.environ.get("BLENDER_CACHE") or ("/content/blender" if Path("/content").is_dir() else ROOT / "cache"))
OUTPUT = ROOT / "output" / "render_test.png"
LIBRARIES = ["libxi6", "libxxf86vm1", "libxfixes3", "libxrender1", "libxkbcommon0", "libsm6", "libgl1"]


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Aether3D-Studio"})
    return urllib.request.urlopen(request, timeout=120)


def install_blender(series):
    base = f"https://download.blender.org/release/Blender{series}/"
    index = fetch(base).read().decode()
    pattern = rf"blender-({re.escape(series)}\.(\d+))-linux-x64\.tar\.xz"
    found = {int(patch): version for version, patch in re.findall(pattern, index)}
    if not found:
        raise RuntimeError(f"No Linux build of Blender {series} at {base}")
    version = found[max(found)]
    name = f"blender-{version}-linux-x64"
    binary = CACHE / name / "blender"
    if binary.exists():
        return binary

    CACHE.mkdir(parents=True, exist_ok=True)
    archive = CACHE / f"{name}.tar.xz"
    print("Downloading", archive.name)
    digest = hashlib.sha256()
    with fetch(base + archive.name) as response, open(archive, "wb") as target:
        while chunk := response.read(1 << 20):
            target.write(chunk)
            digest.update(chunk)
    checksums = fetch(f"{base}blender-{version}.sha256").read().decode()
    if f"{digest.hexdigest()}  {archive.name}" not in checksums:
        archive.unlink()
        raise RuntimeError("Checksum mismatch, download removed. Run again.")
    with tarfile.open(archive) as bundle:
        bundle.extractall(CACHE)
    archive.unlink()
    return binary


def main():
    if subprocess.run("nvidia-smi", shell=True).returncode != 0:
        raise SystemExit("No GPU. In Colab: Runtime > Change runtime type > GPU.")
    subprocess.run(["apt-get", "update", "-qq"], check=True)
    subprocess.run(["apt-get", "install", "-y", "-qq", *LIBRARIES], check=True)

    config = yaml.safe_load((ROOT / "config" / "studio.yaml").read_text(encoding="utf-8"))
    binary = install_blender(config["render"]["blender_version"])

    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.unlink(missing_ok=True)
    settings = OUTPUT.parent / "config.json"
    settings.write_text(json.dumps(config), encoding="utf-8")
    subprocess.run(
        [str(binary), "--background", "--factory-startup", "--python-exit-code", "1",
         "--python", str(ROOT / "scripts" / "render_test.py"), "--", str(settings), str(OUTPUT)],
        check=True,
    )
    if not OUTPUT.exists():
        raise SystemExit("Blender finished but no image was written.")
    print("Done:", OUTPUT)


if __name__ == "__main__":
    main()
