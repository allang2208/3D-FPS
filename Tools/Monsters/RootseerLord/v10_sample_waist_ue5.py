"""Collect matched V10 animation/vertex inputs in a temporary editor world, no maps or assets saved."""
import base64
import json
import math
import os
from pathlib import Path
import sys
import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"Build"))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__, writes=False)
OUT=Path(os.environ.get("FPSGAME_ART_PRODUCTION","F:/FPSGAMEData/ArtProduction"))/"RootseerLord/V10Motion_20261230"
OUT.mkdir(parents=True,exist_ok=True)
ops=u.get_editor_subsystem(u.EditorActorSubsystem)
report=dict(batch=os.environ["FPSGAME_QUEUE_BATCH"],gameplay=False,shots=False,tracks={})
report["geometry"] = u.RootseerLordMonster.export_waist_geometry(str(OUT))


def xyz(value):
    return [value.x,value.y,value.z]


def read_bone(body,name):
    tr=body.get_socket_transform(name, u.RelativeTransformSpace.RTS_WORLD)
    q=tr.rotation
    return xyz(tr.translation)+[q.x,q.y,q.z,q.w]


def drive(label,hz,reference):
    boss=ops.spawn_actor_from_class(u.RootseerLordMonster,u.Vector(0,0,200),u.Rotator(),True)
    try:
        body=boss.get_component_by_class(u.SkeletalMeshComponent)
        body.set_editor_property("visibility_based_anim_tick_option",u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
        body.set_editor_property("enable_update_rate_optimizations",False)
        roots=boss.get_editor_property("anchored_roots_mesh")
        rows=[]
        yaw=0.
        step=1./hz
        def segment(key, motion, seconds, velocity, stop=None):
            nonlocal yaw
            for i in range(round(hz*seconds)):
                t=i*step
                rate=velocity(t) if callable(velocity) else velocity
                yaw+=rate*step
                if stop is not None: yaw=min(stop,yaw)
                target=(yaw+180)%360-180.
                raw=boss.sample_waist_motion(motion,t,target,step,reference)
                if not raw: raise RuntimeError(f"Missing evaluation for {key} {t}")
                skin.write(base64.b64decode(raw))
                mid=roots.get_material(0)
                def color(name):
                    v=mid.get_vector_parameter_value(name)
                    return [v.r,v.g,v.b]
                sample=dict(action=key,t=t,yaw=yaw,target=target,mid=read_bone(body,"trunk_mid"),
                    hover=read_bone(body,"body_hover"),upper=read_bone(body,"trunk_upper"),
                    eye=read_bone(body,"eye_ball"),root=read_bone(body,"root"),
                    ground=xyz(roots.get_world_location()),growth=mid.get_scalar_parameter_value("GrowthAlpha"))
                if reference:
                    sample.update(jitter=color("WaistJitterVec"),torque=mid.get_scalar_parameter_value("WaistTorqueRad"))
                else:
                    sample["wpo"]=[color("Waist"+n) for n in ("Bias","X","Y","Z")]
                    mid=body.get_material(0)
                    sample["inverse"]=[color(n) for n in ("SeatBias","InverseX","InverseY","InverseZ","MeshToFan","HeightAxis")]
                    sample["body_origin"]=xyz(body.get_world_location())
                rows.append(sample)
        with (OUT/(label+".skin")).open("wb") as skin:
            # Pass through +-180 in the middle of growth. Then lock directly behind.
            segment("plant","Plant",2.2,135.)
            segment("behind","Idle",1.0,-117.)
            segment("settle","Idle",.5,0.)
            segment("hit_back","Hit",.6,0.)
            segment("stun_back","Stun",3.2,0.)
            segment("laser_after_stun","Laser",5.85,lambda t: 140. if t<1.2 else 75. if t<1.45 else 44.)
            segment("turn_two_circuits","Idle",3.,240.)
            segment("hit_turn","Hit",.6,0.)
            segment("stun_turn","Stun",1.6,0.)
            segment("spore_reverse","Spore",1.72,-210.)
            segment("summon","Summon",1.35,220.)
            segment("entangle","Entangle",.85,-210.)
            segment("laser_reverse","Laser",5.85,lambda t: -140. if t<1.2 else -75. if t<1.45 else -44.)
            segment("idle","Idle",3.2,0.)
            segment("death","Death",2.25,0.)
        meta=dict(fps=hz,frames=len(rows),reference=reference,model=body.get_editor_property("skeletal_mesh_asset").get_path_name(),
                  ground=roots.get_editor_property("static_mesh").get_path_name(),
                  bones=[str(body.get_bone_name(i)) for i in range(body.get_num_bones())],
                  material=roots.get_material(0).get_editor_property("parent").get_path_name(),
                  body_material=body.get_material(0).get_editor_property("parent").get_path_name())
        (OUT/(label+".json")).write_text(json.dumps(dict(meta=meta,rows=rows),separators=(",",":")),encoding="utf-8")
        report["tracks"][label]=meta
        (OUT/"capture.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    finally:
        ops.destroy_actor(boss)


drive("reference",60,True)
drive("anchored",60,False)
drive("slow",24,False)
drive("fast",120,False)
if hasattr(u, "ForestVillageRegion") and hasattr(u.ForestVillageRegion,"flush_all_shader_compilation"):
    u.ForestVillageRegion.flush_all_shader_compilation()
if not report["geometry"]:
    raise RuntimeError("Incomplete V10 geometry capture (the pose tracks are independent)")
