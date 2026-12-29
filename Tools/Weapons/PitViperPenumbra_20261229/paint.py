"""Rebake transfers and contact grain from the sculpture recipe."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy,model,atlas
panels=model.generate(False)
atlas.make(model.root,[ob for ob in bpy.context.scene.objects if ob.get('graphic',False)],panels)
