"""Run the test render on a Kaggle GPU and collect the result into ./result.

Used by .github/workflows/render.yml. Needs KAGGLE_API_TOKEN in the environment.
"""
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JOB = ROOT / "kaggle_job"
RESULT = ROOT / "result"
SLUG = "aether3d-render-test"
FILES = ["scripts/colab_run.py", "scripts/render_test.py", "scripts/engine_scene.py",
         "config/studio.yaml", "render/job.json"]

KERNEL = '''import base64, os, shutil, subprocess, sys
from pathlib import Path

root = Path("/tmp/repo")
for name, data in {files!r}.items():
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(base64.b64decode(data))
os.environ["BLENDER_CACHE"] = "/tmp/blender"
subprocess.run([sys.executable, str(root / "scripts/colab_run.py")], check=True)
for path in (root / "output").glob("[pv]*.[pm][np]*"):
    shutil.copy(path, "/kaggle/working/" + path.name)
'''


def kaggle(*args):
    done = subprocess.run(["kaggle", *args], capture_output=True, text=True)
    text = done.stdout + done.stderr
    print(text, flush=True)
    if done.returncode != 0:
        raise SystemExit(f"kaggle {' '.join(args)} failed")
    return text


def username():
    if os.environ.get("KAGGLE_USERNAME"):
        return os.environ["KAGGLE_USERNAME"]
    match = re.search(r"username:\s*(\S+)", kaggle("config", "view"))
    if not match or match.group(1) == "None":
        raise SystemExit("Add a repository variable named KAGGLE_USERNAME.")
    return match.group(1)


def main():
    if not os.environ.get("KAGGLE_API_TOKEN"):
        raise SystemExit("Missing repository secret KAGGLE_API_TOKEN.")
    kernel = f"{username()}/{SLUG}"
    JOB.mkdir(exist_ok=True)
    RESULT.mkdir(exist_ok=True)
    files = {name: base64.b64encode((ROOT / name).read_bytes()).decode() for name in FILES}
    (JOB / "render.py").write_text(KERNEL.format(files=files), encoding="utf-8")
    metadata = {
        "id": kernel, "title": "Aether3D Render Test", "code_file": "render.py",
        "language": "python", "kernel_type": "script", "is_private": True,
        "enable_gpu": True, "enable_internet": True, "machine_shape": "NvidiaTeslaT4",
    }
    (JOB / "kernel-metadata.json").write_text(json.dumps(metadata), encoding="utf-8")

    if "push error" in kaggle("kernels", "push", "-p", str(JOB), "-t", "18000").lower():
        raise SystemExit("Kaggle rejected the job.")

    deadline = time.time() + 310 * 60
    state = None
    while state is None:
        if time.time() > deadline:
            raise SystemExit("Timed out waiting for Kaggle (queued or still running).")
        time.sleep(30)
        status = kaggle("kernels", "status", kernel).lower()
        match = re.search(r'status "(?:kernelworkerstatus\.)?(\w+)', status)
        if match and match.group(1) in ("complete", "error", "cancel_acknowledged"):
            state = match.group(1)

    download = JOB / "output"
    kaggle("kernels", "output", kernel, "-p", str(download))
    for path in download.rglob("*"):
        if path.suffix in (".png", ".mp4", ".log"):
            shutil.copy(path, RESULT / path.name)
    if state != "complete" or not list(RESULT.glob("[pv]*.[pm][np]*")):
        sys.exit(f"Render failed with status: {state}")


if __name__ == "__main__":
    main()
