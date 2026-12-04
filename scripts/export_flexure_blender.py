"""Build a Blender scene from the elastic flexure replay format (schema v1)."""

from __future__ import annotations

import argparse
import bisect
import csv
import json
import math
import runpy
import sys
from pathlib import Path

MM_TO_M = 1e-3
ORIENTATIONS = ("flat", "upright")
MAX_TRACE_SAMPLES = 4_000
BLUE = (0.03, 0.18, 0.8, 1)
NEUTRAL = (0.86, 0.87, 0.89, 1)
RED = (0.8, 0.035, 0.015, 1)


def _mapping(value, name):
    if not isinstance(value, dict):
        raise ValueError(f"{name} must be an object")
    return value


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return float(value)


def _positive(value, name):
    value = _number(value, name)
    if value <= 0:
        raise ValueError(f"{name} must be positive")
    return value


def _vectors(value, name):
    if not isinstance(value, list) or not value:
        raise ValueError(f"{name} must be a non-empty array")
    result = []
    for vector in value:
        if not isinstance(vector, list) or len(vector) != 3:
            raise ValueError(f"{name} must contain three-component vectors")
        result.append(tuple(_number(component, name) for component in vector))
    return result


def _triangles(value, points, name):
    if not isinstance(value, list) or not value:
        raise ValueError(f"{name} must be a non-empty array")
    result = []
    for face in value:
        if (
            not isinstance(face, list)
            or len(face) != 3
            or any(type(i) is not int or not 0 <= i < len(points) for i in face)
            or len(set(face)) != 3
        ):
            raise ValueError(f"{name} contains invalid triangle indices")
        a, b, c = (points[index] for index in face)
        u = tuple(y - x for x, y in zip(a, b, strict=True))
        v = tuple(y - x for x, y in zip(a, c, strict=True))
        area_twice = math.hypot(
            u[1] * v[2] - u[2] * v[1],
            u[2] * v[0] - u[0] * v[2],
            u[0] * v[1] - u[1] * v[0],
        )
        if area_twice == 0:
            raise ValueError(f"{name} contains a zero-area triangle")
        result.append(tuple(face))
    return result


def validate_replay(payload):
    """Validate the versioned payload without requiring Blender or third-party packages."""
    payload = _mapping(payload, "replay")
    if type(payload.get("schema_version")) is not int or payload["schema_version"] != 1:
        raise ValueError("supported replay schema_version is 1")
    raw_geom = _mapping(payload.get("geometry"), "geometry")
    geom = {
        key: _positive(raw_geom.get(key), key)
        for key in ("length_mm", "width_mm", "depth_mm", "span_mm")
    }
    for key in ("left_support_x_mm", "right_support_x_mm", "nose_x_mm"):
        geom[key] = _number(raw_geom.get(key), key)
    left, nose, right = (geom[k] for k in ("left_support_x_mm", "nose_x_mm", "right_support_x_mm"))
    if not 0 <= left < nose < right <= geom["length_mm"]:
        raise ValueError("the support and loading nose locators must lie on the bar in rig order")
    if not math.isclose(right - left, geom["span_mm"], rel_tol=1e-7, abs_tol=1e-7):
        raise ValueError("geometry.span_mm does not match the support spacing")
    if not math.isclose(nose, (left + right) / 2, rel_tol=1e-7, abs_tol=1e-7):
        raise ValueError("the three-point bending loading nose must lie at midspan")

    reference = _positive(payload.get("reference_deflection_mm"), "reference_deflection_mm")
    raw_cases = _mapping(payload.get("cases"), "cases")
    cases = {}
    for orientation in ORIENTATIONS:
        case = _mapping(raw_cases.get(orientation), f"cases.{orientation}")
        points = _vectors(case.get("points_mm"), f"{orientation}.points_mm")
        disp = _vectors(case.get("displacement_mm"), f"{orientation}.displacement_mm")
        stress = case.get("axial_stress_mpa")
        if len(disp) != len(points) or not isinstance(stress, list) or len(stress) != len(points):
            raise ValueError(f"{orientation} needs one displacement and stress per point")
        cases[orientation] = {
            "points_mm": points,
            "surface_triangles": _triangles(
                case.get("surface_triangles"), points, f"{orientation}.surface_triangles"
            ),
            "displacement_mm": disp,
            "axial_stress_mpa": [_number(x, f"{orientation}.axial_stress_mpa") for x in stress],
            "reference_force_n": _positive(
                case.get("reference_force_n"), f"{orientation}.reference_force_n"
            ),
        }
    max_abs_stress = max(abs(x) for case in cases.values() for x in case["axial_stress_mpa"])
    return {
        "geometry": geom,
        "reference_deflection_mm": reference,
        "cases": cases,
        "stress_limit_mpa": max_abs_stress or 1.0,
    }


def make_timeline(reference_deflection_mm, fps, duration_s, trace_csv=None):
    """Return (Blender frame, elastic multiplier), optionally using measured midspan motion."""
    reference = _positive(reference_deflection_mm, "reference_deflection_mm")
    fps = _positive(fps, "fps")
    duration = _positive(duration_s, "duration")
    if trace_csv is None:
        return [(1, 0), (1 + duration * fps, 1)]

    with Path(trace_csv).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or not {"time_s", "deflection_mm"} <= set(reader.fieldnames):
            raise ValueError("trace CSV requires time_s and deflection_mm columns")
        timeline = []
        first_time = previous = None
        for row in reader:
            if len(timeline) == MAX_TRACE_SAMPLES:
                raise ValueError(f"trace CSV must contain at most {MAX_TRACE_SAMPLES} samples")
            try:
                time = _number(float(row["time_s"]), "time_s")
                deflection = _number(float(row["deflection_mm"]), "deflection_mm")
            except (TypeError, ValueError) as error:
                raise ValueError(
                    f"invalid measured trace sample on CSV line {reader.line_num}"
                ) from error
            if previous is not None and time <= previous:
                raise ValueError("trace timestamps must be strictly increasing")
            if not 0 <= deflection <= reference:
                raise ValueError("trace deflection is outside the simulated elastic interval")
            if first_time is None:
                first_time = time
            previous = time
            frame = _number(1 + (time - first_time) * fps, "frame")
            timeline.append((frame, deflection / reference))
    if len(timeline) < 2:
        raise ValueError("trace CSV needs at least two samples")
    return timeline


def _linear(animation_owner):
    # Blender 4.4+ supports layered actions; earlier versions use legacy fcurves.
    data = animation_owner.animation_data
    action = data.action
    if hasattr(data, "action_slot") and getattr(action, "layers", None):
        curves = (
            curve
            for layer in action.layers
            for strip in layer.strips
            if hasattr(strip, "channelbag")
            for bag in [strip.channelbag(data.action_slot)]
            if bag
            for curve in bag.fcurves
        )
    else:
        curves = iter(action.fcurves)
    for curve in curves:
        for point in curve.keyframe_points:
            point.interpolation = "LINEAR"


def _material(bpy, name, color, roughness=0.5, metallic=0.0):
    material = bpy.data.materials.new(name)
    material.diffuse_color = color
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    return material


def _stress_material(bpy, limit_mpa, timeline):
    material = _material(bpy, "Axial stress (blue compression, red tension)", NEUTRAL, 0.44)
    tree = material.node_tree
    attribute = tree.nodes.new("ShaderNodeAttribute")
    attribute.attribute_name = "axial_stress_ref_mpa"
    attribute.label = "Reference longitudinal stress [MPa]"
    scale = tree.nodes.new("ShaderNodeValue")
    scale.label = "Elastic load fraction"
    for frame, fraction in timeline:
        scale.outputs[0].default_value = fraction
        scale.outputs[0].keyframe_insert("default_value", frame=frame)
    _linear(tree)
    magnitude = tree.nodes.new("ShaderNodeMath")
    magnitude.operation = "MULTIPLY"
    linear_range = tree.nodes.new("ShaderNodeMath")
    linear_range.operation = "MULTIPLY_ADD"
    linear_range.inputs[1].default_value = 0.5 / limit_mpa
    linear_range.inputs[2].default_value = 0.5
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.label = f"Fixed ±{limit_mpa:.6g} MPa"
    ramp.color_ramp.interpolation = "LINEAR"
    ramp.color_ramp.elements[0].color = BLUE
    ramp.color_ramp.elements[1].color = RED
    ramp.color_ramp.elements.new(0.5).color = NEUTRAL
    tree.links.new(attribute.outputs["Fac"], magnitude.inputs[0])
    tree.links.new(scale.outputs[0], magnitude.inputs[1])
    tree.links.new(magnitude.outputs[0], linear_range.inputs[0])
    tree.links.new(linear_range.outputs[0], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])
    return material


def _switch_driver(socket, owner, prop):
    driver = socket.driver_add("default_value").driver
    var = driver.variables.new()
    var.name = "enabled"
    var.type = "SINGLE_PROP"
    var.targets[0].id = owner
    var.targets[0].data_path = f'["{prop}"]'
    driver.expression = "enabled"


def _add_display_layers(bpy, mesh, specimen, case, layer_profile, show_stress_map):
    """Layer position follows each reference vertex, not the deformed world axes."""
    specimen["show_stress_map"] = show_stress_map
    specimen["show_layer_lines"] = True
    specimen["layer_source"] = (
        "commanded G-code layer planes"
        if layer_profile["source"] == "gcode"
        else "illustrative nominal layer planes"
    )
    material = specimen.active_material
    tree = material.node_tree
    ramp = next(node for node in tree.nodes if node.type == "VALTORGB")
    stress = tree.nodes.new("ShaderNodeMixRGB")
    stress.name = "Stress map switch"
    stress.inputs[1].default_value = NEUTRAL
    _switch_driver(stress.inputs[0], specimen, "show_stress_map")
    tree.links.new(ramp.outputs["Color"], stress.inputs[2])
    finish = tree.nodes.new("ShaderNodeMixRGB")
    finish.name = "Layer finish"
    finish.blend_type = "MULTIPLY"
    finish.inputs[2].default_value = (0.13, 0.16, 0.23, 1)
    tree.links.new(stress.outputs["Color"], finish.inputs[1])
    tree.links.new(finish.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])

    axis, extent = (layer_profile[key] for key in ("axis", "extent_mm"))
    reference = mesh.attributes.new("layer_coordinate_ref", "FLOAT", "POINT")
    reference.data.foreach_set("value", [point[axis] / extent for point in case["points_mm"]])
    attr = tree.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = reference.name
    uv = tree.nodes.new("ShaderNodeCombineXYZ")
    uv.inputs["Y"].default_value = 0.5
    tree.links.new(attr.outputs["Fac"], uv.inputs["X"])

    planes = layer_profile["planes_mm"]
    width = max(512, min(8192, int(math.ceil(extent / 0.01))))
    strip = bpy.data.images.new("Build layer lines: packed reference coordinates", width, 1)
    strip.colorspace_settings.name = "Non-Color"
    pixels = []
    for i in range(width):
        pos = (i + 0.5) * extent / width
        j = bisect.bisect_left(planes, pos)
        candidates = planes[max(0, j - 1) : j + 1]
        distance = min((abs(pos - layer) for layer in candidates), default=1.0)
        stripe = 0.68 * max(0.0, 1 - distance / 0.048)
        pixels.extend((stripe, stripe, stripe, 1))
    strip.pixels.foreach_set(pixels)
    strip.pack()
    texture = tree.nodes.new("ShaderNodeTexImage")
    texture.image = strip
    texture.extension = "EXTEND"
    tree.links.new(uv.outputs["Vector"], texture.inputs["Vector"])
    gain = tree.nodes.new("ShaderNodeMath")
    gain.operation = "MULTIPLY"
    _switch_driver(gain.inputs[1], specimen, "show_layer_lines")
    tree.links.new(texture.outputs["Color"], gain.inputs[0])
    tree.links.new(gain.outputs[0], finish.inputs[0])


def _specimen(bpy, scene, case, timeline, stress_limit):
    mesh = bpy.data.meshes.new("Reference specimen surface, metres")
    mesh.from_pydata(
        [tuple(x * MM_TO_M for x in xyz) for xyz in case["points_mm"]],
        [],
        case["surface_triangles"],
    )
    mesh.update()
    specimen = bpy.data.objects.new("Specimen", mesh)
    scene.collection.objects.link(specimen)
    specimen.shape_key_add(name="Undeformed", from_mix=False)
    deformed = specimen.shape_key_add(name="Reference deflection", from_mix=False)
    # Shape-key coordinates are relative to the same fixed-topology basis mesh.
    for index, (point, disp) in enumerate(
        zip(case["points_mm"], case["displacement_mm"], strict=True)
    ):
        deformed.data[index].co = tuple(
            (value + delta) * MM_TO_M for value, delta in zip(point, disp, strict=True)
        )
    for frame, fraction in timeline:
        deformed.value = fraction
        deformed.keyframe_insert("value", frame=frame)
    _linear(mesh.shape_keys)
    stress = mesh.attributes.new("axial_stress_ref_mpa", "FLOAT", "POINT")
    stress.data.foreach_set("value", case["axial_stress_mpa"])
    mesh.materials.append(_stress_material(bpy, stress_limit, timeline))
    return specimen


def _locator(bpy, collection, name, location_m, size):
    locator = bpy.data.objects.new(name, None)
    collection.objects.link(locator)
    locator.empty_display_type = "PLAIN_AXES"
    locator.empty_display_size = size
    locator.location = location_m
    return locator


def _move_to_collection(obj, collection):
    collection.objects.link(obj)
    for previous in list(obj.users_collection):
        if previous != collection:
            previous.objects.unlink(obj)


def _roller(bpy, collection, name, anchor, radius, length, side, material):
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=radius, depth=length)
    proxy = bpy.context.object
    proxy.name = name
    _move_to_collection(proxy, collection)
    proxy.parent = anchor
    proxy.location = (0, 0, side * radius)
    proxy.rotation_euler = (math.pi / 2, 0, 0)
    proxy.data.materials.append(material)
    for polygon in proxy.data.polygons:
        polygon.use_smooth = len(polygon.vertices) == 4


def _rig(bpy, scene, geom_m, reference_m, timeline):
    locators = bpy.data.collections.new("Rig interfaces - keep for final CAD")
    proxies = bpy.data.collections.new("Proxy rig - replace with final CAD")
    scene.collection.children.link(locators)
    scene.collection.children.link(proxies)
    y = geom_m["width_mm"] / 2
    z = geom_m["depth_mm"]
    radius = 0.003  # Visual proxy only; the solver does not simulate roller contact.
    radius_display = 0.7 * radius
    roller_length = geom_m["width_mm"] + 0.008
    left = _locator(
        bpy, locators, "Left_Support_Anchor", (geom_m["left_support_x_mm"], y, 0), radius_display
    )
    right = _locator(
        bpy, locators, "Right_Support_Anchor", (geom_m["right_support_x_mm"], y, 0), radius_display
    )
    nose_anchor = _locator(
        bpy, locators, "Nose_Anchor", (geom_m["nose_x_mm"], y, z), radius_display
    )
    nose = _locator(bpy, locators, "Loading_Nose", (0, 0, 0), radius_display)
    nose.parent = nose_anchor
    for frame, fraction in timeline:
        nose.location.z = -reference_m * fraction
        nose.keyframe_insert("location", index=2, frame=frame)
    _linear(nose)
    support_style = _material(bpy, "Proxy supports", (0.15, 0.24, 0.34, 1), 0.32, 0.65)
    nose_style = _material(bpy, "Proxy nose", (0.65, 0.41, 0.17, 1), 0.32, 0.65)
    _roller(bpy, proxies, "Left_Support_Proxy", left, radius, roller_length, -1, support_style)
    _roller(bpy, proxies, "Right_Support_Proxy", right, radius, roller_length, -1, support_style)
    _roller(bpy, proxies, "Nose_Proxy", nose, radius, roller_length, 1, nose_style)


def _presentation(bpy, scene, geom_m):
    from mathutils import Vector

    length = geom_m["length_mm"]
    width = geom_m["width_mm"]
    target = Vector((length / 2, width / 2, 0))
    bpy.ops.object.camera_add(location=target + Vector((length * 0.73, -length * 1.23, length)))
    camera = bpy.context.object
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = length * 1.38
    camera.data.clip_start = 0.0001
    scene.camera = camera
    world = bpy.data.worlds.new("Replay studio")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.12, 0.15, 0.21, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.35
    scene.world = world
    for name, angle, energy in (
        ("Key", (-0.22, -0.5, 0.95), 0.30),
        ("Fill", (0.38, 0.66, 0.8), 0.15),
    ):
        lamp = bpy.data.lights.new(name, "AREA")
        lamp.energy = energy * (length / 0.08) ** 2
        lamp.shape = "DISK"
        lamp.size = length * 0.85
        obj = bpy.data.objects.new(name, lamp)
        scene.collection.objects.link(obj)
        obj.location = target + Vector(angle) * length
        obj.rotation_euler = (target - obj.location).to_track_quat("-Z", "Y").to_euler()


def build_scene(
    replay, orientation, timeline, fps, output, layer_profile=None, show_stress_map=True
):
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    geom_m = {key: value * MM_TO_M for key, value in replay["geometry"].items()}
    reference_mm = replay["reference_deflection_mm"]
    case = replay["cases"][orientation]
    specimen = _specimen(bpy, scene, case, timeline, replay["stress_limit_mpa"])
    if layer_profile is None:
        layer_helpers = runpy.run_path(str(Path(__file__).with_name("flexure_layers.py")))
        layer_profile = layer_helpers["make_profiles"](replay["geometry"], 0.2, {})["cases"][
            orientation
        ]
    _add_display_layers(bpy, specimen.data, specimen, case, layer_profile, show_stress_map)
    _rig(bpy, scene, geom_m, reference_mm * MM_TO_M, timeline)
    _presentation(bpy, scene, geom_m)
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.length_unit = "MILLIMETERS"
    scene.render.fps = fps
    scene.frame_start = 1
    scene.frame_end = math.ceil(timeline[-1][0])
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene["replay_case"] = orientation
    scene["reference_deflection_mm"] = reference_mm
    scene["reference_force_n"] = case["reference_force_n"]
    scene["stress_limit_mpa"] = replay["stress_limit_mpa"]
    scene["stress_mapping"] = "Longitudinal MPa: blue negative, neutral zero, red positive"
    scene["model_limit"] = "Linear-elastic reference only. Proxy geometry does not model contact."
    bpy.ops.object.select_all(action="DESELECT")
    specimen.select_set(True)
    bpy.context.view_layer.objects.active = specimen
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(output))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("replay", type=Path)
    parser.add_argument("output", type=Path, help="Destination .blend file (must not exist)")
    parser.add_argument("--case", choices=ORIENTATIONS, default="flat")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--duration-s", type=float, default=2.0)
    parser.add_argument("--layers-json", type=Path, help="Layer profile exported from G-code")
    parser.add_argument("--no-stress-map", action="store_true", help="Start with the map off")
    parser.add_argument("--trace-csv", type=Path, help="Optional measured midspan displacement")
    if argv is None:
        argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    args = parser.parse_args(argv)
    try:
        if args.output.suffix.lower() != ".blend":
            raise ValueError("output must end in .blend")
        if args.output.exists():
            raise ValueError("output already exists; choose a different .blend filename")
        if not 1 <= args.fps <= 240:
            raise ValueError("FPS must be between 1 and 240")
        replay = validate_replay(json.loads(args.replay.read_text(encoding="utf-8")))
        timeline = make_timeline(
            replay["reference_deflection_mm"], args.fps, args.duration_s, args.trace_csv
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        profile = None
        if args.layers_json:
            layer_helpers = runpy.run_path(str(Path(__file__).with_name("flexure_layers.py")))
            profile = layer_helpers["validate_profiles"](
                json.loads(args.layers_json.read_bytes()), replay["geometry"]
            )["cases"][args.case]
        build_scene(
            replay,
            args.case,
            timeline,
            args.fps,
            args.output.resolve(),
            profile,
            not args.no_stress_map,
        )
    except (OSError, ValueError, ImportError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
