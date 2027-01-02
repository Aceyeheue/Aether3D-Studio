"""Render the look-test stills. Runs inside Blender:

blender --background --factory-startup --python-exit-code 1 \
        --python scripts/studio_look.py -- <out_dir> <eevee|cycles> [--smoke]
"""
import json
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
from aether3d.blender import character, look, village  # noqa: E402

# name: (camera position, target, lens, f-stop or None)
SHOTS = {
    "wide": ((1.4, -8.6, 2.15), (0.0, 1.6, 1.15), 38, None),
    "medium": ((-0.55, -4.1, 1.40), (0.05, 0.0, 0.98), 52, 2.8),
    "closeup": ((-0.15, -1.95, 1.52), (-0.62, 0.0, 1.43), 70, 2.0),
}


def stage_characters():
    specs = json.loads((ROOT / "productions/look_test/characters.json").read_text(encoding="utf-8"))
    hero = character.build(specs["hero"])
    hero.location, hero.rotation_euler.z = (-0.62, 0.0, 0.0), 0.12
    # a wave with the right hand, weight on one leg, head slightly tilted
    character.pose(hero, {
        "head": (0.07, -0.03, 1.0),
        "upper_arm.R": (-0.85, -0.25, 0.15), "forearm.R": (-0.25, -0.30, 0.95), "hand.R": (-0.05, -0.2, 1.0),
        "upper_arm.L": (0.45, 0.02, -0.9), "forearm.L": (0.2, -0.2, -0.95),
        "thigh.R": (-0.14, 0.0, -1.0), "shin.R": (-0.02, 0.0, -1.0), "foot.R": (-0.35, -0.9, -0.2),
    })
    friend = character.build(specs["friend"])
    friend.location, friend.rotation_euler.z = (0.72, 0.25, 0.0), -0.38
    character.pose(friend, {
        "head": (-0.08, -0.06, 1.0),
        "upper_arm.R": (-0.35, -0.5, -0.75), "forearm.R": (0.35, -0.9, 0.15), "hand.R": (0.3, -0.9, 0.2),
        "upper_arm.L": (0.35, -0.45, -0.8), "forearm.L": (-0.35, -0.9, 0.15), "hand.L": (-0.3, -0.9, 0.2),
    })


def build(engine):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    look.reset(engine)
    scene = bpy.context.scene
    village.build(scene)
    stage_characters()
    data = bpy.data.cameras.new("camera")
    camera = bpy.data.objects.new("camera", data)
    bpy.context.collection.objects.link(camera)
    scene.camera = camera
    return scene, camera


def frame_camera(camera, shot):
    position, target, lens, fstop = SHOTS[shot]
    camera.location = position
    direction = Vector(target) - Vector(position)
    camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = lens
    camera.data.dof.use_dof = fstop is not None
    if fstop:
        camera.data.dof.focus_distance = direction.length
        camera.data.dof.aperture_fstop = fstop


def configure(scene, engine, smoke, config):
    render = scene.render
    render.resolution_x, render.resolution_y = (320, 180) if smoke else (1920, 1080)
    render.resolution_percentage = 100
    render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"
    if engine == "eevee" and not smoke:
        render.engine = "BLENDER_EEVEE"
        scene.eevee.taa_render_samples = 64
        return
    render.engine = "CYCLES"
    scene.cycles.use_denoising = config["render"]["cycles"]["use_denoising"]
    scene.cycles.transparent_max_bounces = 32
    if smoke:
        scene.cycles.device, scene.cycles.samples = "CPU", 2
        return
    scene.cycles.samples = 256
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "CUDA"
    prefs.refresh_devices()
    if not any(d.type == "CUDA" for d in prefs.devices):
        raise RuntimeError("No CUDA GPU found")
    for device in prefs.devices:
        device.use = device.type == "CUDA"
    scene.cycles.device = "GPU"


def gpu_name():
    try:
        import gpu
        return f"{gpu.platform.vendor_get()} | {gpu.platform.renderer_get()} | {gpu.platform.backend_type_get()}"
    except Exception as error:  # the gpu module is optional in background mode
        return f"unknown ({error})"


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    out, engine, smoke = Path(args[0]), args[1], "--smoke" in args
    out.mkdir(parents=True, exist_ok=True)
    config_path = out / "config.json"
    config = json.loads(config_path.read_text()) if config_path.exists() else {"render": {"cycles": {"use_denoising": False}}}
    scene, camera = build(engine)
    configure(scene, engine, smoke, config)
    report = {"engine": engine, "blender": bpy.app.version_string, "smoke": smoke, "seconds": {}}
    for shot in SHOTS:
        frame_camera(camera, shot)
        scene.render.filepath = str(out / f"{engine}_{shot}.png")
        started = time.time()
        bpy.ops.render.render(write_still=True)
        report["seconds"][shot] = round(time.time() - started, 2)
        print("STILL", engine, shot, report["seconds"][shot], "s", flush=True)
    report["gpu"] = gpu_name() if engine == "eevee" and not smoke else engine
    (out / f"{engine}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


main()
