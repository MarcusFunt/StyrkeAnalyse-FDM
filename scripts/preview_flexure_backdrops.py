"""Non-destructive backdrop alternatives for the PLA bending comparison.

blender -b comparison.blend -t 4 --python preview_flexure_backdrops.py -- /tmp/backdrop-ab
Only the stage material changes. Camera, light, animation, and specimen data
are held constant. The baseline uses the original stage material.
"""

import sys
from pathlib import Path

import bpy

STYLES = {
    # Low-saturation blue-grey, neutral enough to read stress and strain colors.
    "porcelain": ((0.36, 0.39, 0.42), (0.50, 0.53, 0.56), 0.85),
    "graphite": ((0.043, 0.049, 0.060), (0.102, 0.117, 0.137), 0.83),
}


def backdrop(style):
    edge, centre, roughness = STYLES[style]
    material = bpy.data.materials.new(f"PLA backdrop · {style}")
    material.diffuse_color = (*centre, 1)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = 0.24
    coords = nodes.new("ShaderNodeTexCoord")
    coords.location = (-750, 100)
    shift = nodes.new("ShaderNodeVectorMath")
    shift.operation = "SUBTRACT"
    shift.inputs[1].default_value = (0, 7, -11.5)
    shift.location = (-520, 100)
    scale = nodes.new("ShaderNodeVectorMath")
    scale.operation = "MULTIPLY"
    scale.inputs[1].default_value = (1 / 230, 1 / 116, 1 / 136)
    scale.location = (-330, 100)
    dist = nodes.new("ShaderNodeVectorMath")
    dist.operation = "LENGTH"
    dist.location = (-140, 100)
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.location = (50, 100)
    ramp.color_ramp.interpolation = "EASE"
    ramp.color_ramp.elements[0].position = 0.02
    ramp.color_ramp.elements[0].color = (*centre, 1)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (*edge, 1)
    bsdf.location = (350, 100)
    nodes.get("Material Output").location = (650, 100)
    links.new(coords.outputs["Object"], shift.inputs[0])
    links.new(shift.outputs["Vector"], scale.inputs[0])
    links.new(scale.outputs["Vector"], dist.inputs[0])
    links.new(dist.outputs["Value"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    return material


def main():
    args = sys.argv[sys.argv.index("--") + 1 :]
    out = Path(args[0]).resolve()
    out.mkdir(parents=True, exist_ok=False)
    s = bpy.context.scene
    stage = next(o for o in s.objects if o.name.startswith("Continuous studio sweep"))
    assert stage.type == "MESH" and len(stage.data.materials) == 1
    assert stage.location.length < 1e-6
    frame = int(args[1]) if len(args) > 1 else 85
    original = stage.data.materials[0]
    ctrl = next(o for o in s.objects if o.name.startswith("Replay Controls"))
    for prop in ("Stress overlay", "Strain overlay", "Surface grid", "Layer accent"):
        if prop in ctrl:
            ctrl[prop] = 0.0
    ctrl.update_tag()
    s.frame_set(frame)
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = 32
    s.cycles.adaptive_min_samples = 8
    s.cycles.adaptive_threshold = 0.04
    s.cycles.use_denoising = True
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 960, 540, 100
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"
    s.render.use_persistent_data = True
    s.render.use_file_extension = True
    for name in ("baseline", *STYLES):
        stage.data.materials[0] = original if name == "baseline" else backdrop(name)
        s.render.filepath = str(out / f"{name}-{frame:04d}.png")
        bpy.ops.render.render(write_still=True, scene=s.name)
    stage.data.materials[0] = original


if __name__ == "__main__":
    main()
