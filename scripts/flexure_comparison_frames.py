"""Render exact load fractions in Blender for the paired MP4 exporter."""

import json
import runpy
import sys
from pathlib import Path


def main():
    import bpy
    from mathutils import Vector

    replay_file, plan_file, output = (Path(arg) for arg in sys.argv[sys.argv.index("--") + 1 :])
    source = runpy.run_path(str(Path(__file__).with_name("export_flexure_blender.py")))
    replay = source["validate_replay"](json.loads(replay_file.read_text(encoding="utf-8")))
    plan = json.loads(plan_file.read_text(encoding="utf-8"))
    geom = replay["geometry"]
    scale = plan["motion_scale"]
    replay["stress_limit_mpa"] = plan["stress_limit_mpa"]
    replay["reference_deflection_mm"] *= scale
    for case in replay["cases"].values():
        case["displacement_mm"] = [
            [component * scale for component in delta] for delta in case["displacement_mm"]
        ]

    for orientation in ("flat", "upright"):
        case_dir = output / orientation
        case_dir.mkdir()
        timeline = list(enumerate(plan["fractions"][orientation], 1))
        transient = case_dir / "scene.blend"
        source["build_scene"](
            replay,
            orientation,
            timeline,
            plan["fps"],
            transient,
            plan["layers"]["cases"][orientation],
            plan["show_stress_map"],
        )
        transient.unlink()
        scene = bpy.context.scene
        length, width = (geom[name] * 1e-3 for name in ("length_mm", "width_mm"))
        focus = Vector((length / 2, width / 2, -0.0007))
        scene.camera.location = focus + Vector((length * 0.21, -length * 1.65, length * 0.31))
        scene.camera.rotation_euler = (
            (focus - scene.camera.location).to_track_quat("-Z", "Y").to_euler()
        )
        scene.camera.data.ortho_scale = length * 1.13

        # Use the same signed ramp as the original Blender replay, but publish it
        # as emission, so lighting does not desaturate it or shift the legend.
        mesh = bpy.data.objects["Specimen"]
        tree = mesh.active_material.node_tree
        lamp = tree.nodes.new("ShaderNodeEmission")
        finish = tree.nodes["Layer finish"]
        tree.links.new(finish.outputs["Color"], lamp.inputs["Color"])
        tree.links.new(lamp.outputs[0], tree.nodes["Material Output"].inputs["Surface"])

        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = plan["samples"]
        scene.cycles.use_denoising = False
        scene.cycles.max_bounces = 2
        scene.render.film_transparent = True
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGBA"
        scene.render.resolution_x = 1088
        scene.render.resolution_y = 444
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.look = "None"
        scene.view_settings.exposure = 0
        scene.view_settings.gamma = 1

        for frame, _ in timeline:
            scene.frame_set(frame)
            scene.render.filepath = str(case_dir / f"{frame:04d}.png")
            bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
