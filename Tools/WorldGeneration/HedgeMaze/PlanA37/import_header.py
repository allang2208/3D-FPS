from pathlib import Path
import unreal as u
exec((Path(__file__).parent/"common.py").read_text(encoding="utf8"))
exec((recipe.parent/"PlanA20/lib.py").read_text(encoding="utf8"))
mesh_sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
def box_mm(x0: float, y0: float, z0: float, x1: float, y1: float, z1: float) -> dict:
    return {"center": ((x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5), "size": (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))}


def apply_kbox_collisions(sm: u.StaticMesh, colliders: list[dict]) -> None:
    sm.modify()
    mesh_sub.remove_collisions(sm)
    body=sm.get_editor_property('body_setup')
    agg = body.get_editor_property("agg_geom")
    boxes = []
    for col in colliders:
        box = u.KBoxElem()
        c, s = col["center"], col["size"]
        box.set_editor_property("center", u.Vector(float(c[0]), float(c[1]), float(c[2])))
        box.set_editor_property("x", float(s[0]))
        box.set_editor_property("y", float(s[1]))
        box.set_editor_property("z", float(s[2]))
        pitch, yaw, roll = float(col.get("pitch", 0.0)), float(col.get("yaw", 0.0)), float(col.get("roll", 0.0))
        if abs(pitch) > 0.01 or abs(yaw) > 0.01 or abs(roll) > 0.01:
            box.set_editor_property("rotation", u.Rotator(pitch=pitch, yaw=yaw, roll=roll))
        boxes.append(box)
    agg.set_editor_property("box_elems", boxes)
    body.set_editor_property("agg_geom", agg)
    body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    sm.set_editor_property("body_setup", body)


folder=out+"/Meshes"
info=json.loads((batch/'header.json').read_text())
lib.make_directory(folder)
name=info['name'];path=folder+'/'+name
clean(path)
sm=import_piece(name)
sm.modify()
slots=[]
for i,slot in enumerate(sm.static_materials):
    l=[k for k in info['channels'] if k.lower() in str(slot.material_slot_name).lower()]
    if len(l)!=1:raise RuntimeError(str(slot.material_slot_name))
    sm.set_material(i,must(hm+"/Materials/"+l[0]))
    slots.append(l[0])
# Interchange strips the unused DeadShrubTwigs slot in this V7 sheet.
if not set(info['channels'][:2]).issubset(slots):raise RuntimeError(str(slots))
apply_kbox_collisions(sm,[box_mm(*b) for b in info['boxes']])
ns=sm.get_editor_property('nanite_settings');ns.enabled=True;ns.explicit_tangents=True
ns.fallback_target=u.NaniteFallbackTarget.PERCENT_TRIANGLES;ns.fallback_percent_triangles=.08
sm.set_editor_property('nanite_settings',ns)
save(sm)
b=sm.get_bounding_box()
receipt('saved',dict(path=path,slots=slots,mins=[b.min.x,b.min.y,b.min.z],maxs=[b.max.x,b.max.y,b.max.z]))
print("HM37 SAVED",path,slots,b.min,b.max)
