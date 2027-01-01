"""Download Blender on Colab (GPU runtime) and render the test frame.

Usage in a Colab cell:  !python scripts/colab_run.py
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tarfile
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CACHE = Path(os.environ.get("BLENDER_CACHE") or ("/content/blender" if Path("/content").is_dir() else ROOT / "cache"))
OUTPUT = ROOT / "output"
LIBRARIES = ["libxi6", "libxxf86vm1", "libxfixes3", "libxrender1", "libxkbcommon0", "libsm6", "libgl1", "ffmpeg"]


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

    job = json.loads((ROOT / "render" / "job.json").read_text(encoding="utf-8"))
    frames = CACHE.parent / "frames"
    shutil.rmtree(frames, ignore_errors=True)
    frames.mkdir(parents=True)
    OUTPUT.mkdir(exist_ok=True)
    settings = OUTPUT / "config.json"
    settings.write_text(json.dumps(config), encoding="utf-8")
    subprocess.run(
        [str(binary), "--background", "--factory-startup", "--python-exit-code", "1",
         "--python", str(ROOT / "scripts" / job["script"]), "--",
         str(settings), str(frames), job["mode"]],
        check=True,
    )
    source = str(frames / "frame_%04d.png")
    rate = str(config["production"]["frame_rate"])
    if job["mode"] == "preview":
        target = OUTPUT / "preview.png"
        command = ["ffmpeg", "-y", "-i", source, "-vf", "tile=2x2:padding=8", "-frames:v", "1"]
    else:
        target = OUTPUT / "video.mp4"
        command = ["ffmpeg", "-y", "-framerate", rate, "-i", source,
                   "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    subprocess.run([*command, str(target)], check=True)
    print("Done:", target)


if __name__ == "__main__":
    main()
