"""Write a new Blender file with only the studio sweep material changed.

blender -b comparison.blend --python-exit-code 1 \
    --python apply_flexure_backdrop.py -- porcelain new.blend
"""

import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from preview_flexure_backdrops import STYLES, backdrop  # noqa: E402

style, destination = sys.argv[sys.argv.index("--") + 1 :]
target = Path(destination).resolve()
source = Path(bpy.data.filepath).resolve()
if style not in STYLES or target.suffix != ".blend" or target.exists() or target == source:
    raise ValueError("Choose porcelain or graphite and a new .blend output path.")
scene = bpy.context.scene
stage = next(o for o in scene.objects if o.name.startswith("Continuous studio sweep"))
if stage.type != "MESH" or len(stage.data.materials) != 1 or stage.location.length > 1e-6:
    raise ValueError("Unexpected studio sweep object; refusing to alter the scene.")
if stage.data.users > 1:
    stage.data = stage.data.copy()
stage.data.materials[0] = backdrop(style)
bpy.ops.wm.save_as_mainfile(filepath=str(target), copy=True)
