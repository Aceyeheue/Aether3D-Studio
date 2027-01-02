"""Render the look test on a Kaggle GPU and collect everything into ./result."""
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
SLUG = "aether3d-studio-look"

KERNEL = '''import base64, glob, json, os, re, subprocess, sys, traceback
from pathlib import Path

root = Path("/tmp/repo")
for name, data in {files!r}.items():
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(base64.b64decode(data))
os.environ["BLENDER_CACHE"] = "/tmp/blender"
sys.path.insert(0, str(root / "scripts"))
import yaml
from colab_run import LIBRARIES, install_blender

work = Path("/kaggle/working")
config = yaml.safe_load((root / "config/studio.yaml").read_text())
(work / "config.json").write_text(json.dumps(config))

def sh(command):
    done = subprocess.run(command, shell=True, capture_output=True, text=True)
    print("$", command, "\\n", done.stdout[-3000:], done.stderr[-3000:], flush=True)
    return done.stdout.strip()

driver = sh("nvidia-smi --query-gpu=driver_version --format=csv,noheader").split("\\n")[0]
sh("apt-get update -qq")
sh("apt-get install -y -qq " + " ".join(LIBRARIES) + " libegl1 libvulkan1")
sh(f"apt-get install -y -qq --no-install-recommends libnvidia-gl-{{driver.split('.')[0]}}={{driver}}* "
   f"|| apt-get install -y -qq --no-install-recommends libnvidia-gl-{{driver.split('.')[0]}}")
vendor = Path("/usr/share/glvnd/egl_vendor.d/10_nvidia.json")
if not vendor.exists():
    vendor.parent.mkdir(parents=True, exist_ok=True)
    vendor.write_text(json.dumps({{"file_format_version": "1.0.0", "ICD": {{"library_path": "libEGL_nvidia.so.0"}}}}))
sh("ls /usr/lib/x86_64-linux-gnu/ | grep -i -E 'libEGL|nvidia' | head -30")

binary = install_blender(config["render"]["blender_version"])

def render(engine, extra, env, tag):
    command = [str(binary), "--background", "--factory-startup", *extra, "--python-exit-code", "1",
               "--python", str(root / "scripts/studio_look.py"), "--", str(work), engine]
    log = work / f"{{engine}}_{{tag}}.log"
    with open(log, "w") as handle:
        code = subprocess.run(command, stdout=handle, stderr=subprocess.STDOUT, env=env, timeout=3600).returncode
    print(engine, tag, "exit", code, "\\n", log.read_text()[-3000:], flush=True)
    return code == 0

results = {{}}
egl = dict(os.environ, EGL_PLATFORM="surfaceless", __EGL_VENDOR_LIBRARY_FILENAMES=str(vendor))
for tag, extra in (("opengl", ["--gpu-backend", "opengl"]), ("vulkan", ["--gpu-backend", "vulkan"])):
    try:
        if render("eevee", extra, egl, tag):
            results["eevee"] = tag
            break
    except Exception:
        traceback.print_exc()
try:
    if render("cycles", [], dict(os.environ), "cuda"):
        results["cycles"] = "cuda"
except Exception:
    traceback.print_exc()
(work / "summary.json").write_text(json.dumps({{"driver": driver, "ok": results}}))
'''


def kaggle(*args, attempts=4):
    """A passing API error must not throw away a render that is still running."""
    for attempt in range(1, attempts + 1):
        done = subprocess.run(["kaggle", *args], capture_output=True, text=True)
        text = done.stdout + done.stderr
        print(text, flush=True)
        if done.returncode == 0:
            return text
        if attempt < attempts:
            time.sleep(20 * attempt)
    raise SystemExit(f"kaggle {' '.join(args)} failed {attempts} times")


def username():
    if os.environ.get("KAGGLE_USERNAME"):
        return os.environ["KAGGLE_USERNAME"]
    match = re.search(r"username:\s*(\S+)", kaggle("config", "view"))
    if not match or match.group(1) == "None":
        raise SystemExit("Add a repository variable named KAGGLE_USERNAME.")
    return match.group(1)


def bundle():
    paths = [*ROOT.glob("aether3d/**/*.py"), *ROOT.glob("productions/**/*.json"),
             ROOT / "scripts/studio_look.py", ROOT / "scripts/colab_run.py", ROOT / "config/studio.yaml"]
    return {p.relative_to(ROOT).as_posix(): base64.b64encode(p.read_bytes()).decode() for p in sorted(paths)}


def main():
    if not os.environ.get("KAGGLE_API_TOKEN"):
        raise SystemExit("Missing repository secret KAGGLE_API_TOKEN.")
    kernel = f"{username()}/{SLUG}"
    JOB.mkdir(exist_ok=True)
    RESULT.mkdir(exist_ok=True)
    (JOB / "render.py").write_text(KERNEL.format(files=bundle()), encoding="utf-8")
    metadata = {"id": kernel, "title": "Aether3D Studio Look", "code_file": "render.py",
                "language": "python", "kernel_type": "script", "is_private": True,
                "enable_gpu": True, "enable_internet": True, "machine_shape": "NvidiaTeslaT4"}
    (JOB / "kernel-metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
    if "push error" in kaggle("kernels", "push", "-p", str(JOB), "-t", "10800", attempts=1).lower():
        raise SystemExit("Kaggle rejected the job.")

    deadline, state = time.time() + 200 * 60, None
    while state is None:
        if time.time() > deadline:
            raise SystemExit("Timed out waiting for Kaggle.")
        time.sleep(30)
        match = re.search(r'status "(?:kernelworkerstatus\.)?(\w+)', kaggle("kernels", "status", kernel).lower())
        if match and match.group(1) in ("complete", "error", "cancel_acknowledged"):
            state = match.group(1)

    download = JOB / "output"
    kaggle("kernels", "output", kernel, "-p", str(download))
    for path in download.rglob("*"):
        if path.suffix in (".png", ".json", ".log"):
            shutil.copy(path, RESULT / path.name)
    stills = sorted(p.name for p in RESULT.glob("*.png"))
    print("Stills:", stills)
    if state != "complete" or len(stills) < 3:
        sys.exit(f"Look test failed with status: {state}")


if __name__ == "__main__":
    main()
