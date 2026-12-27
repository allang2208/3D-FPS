"""Individual pickup, fallback and contact views, using the same neutral studio for both passes."""
from pathlib import Path
exec(compile(Path(__file__).with_name('photos.py').read_text(encoding='utf-8-sig').split('def render(g,rig):')[0],__file__,'exec'))
def aliases():
    rows=db.read(db.ac/'R1/jobs.json')
    changes=db.ac/'R1/replacements.json'
    if changes.exists():
        links=db.read(changes)
        for r in rows:r.update(links.get(r['id'],{}))
    return rows
# Use the same world-space camera list, but spawn actors directly at the mount and discard prior view history.
# A commandlet does not tick between captures. Tick an invisible leader to advance the engine
# frame counter before the next image and let renderer resources retire normally.
motion=db.rigged(pb,'Jason')
guide=skin(motion['body_mesh'])
guide.set_visibility(False,False)
actors.remove(guide.get_owner())
clip=asset(motion['clips']['Rifle.Idle'])
fixed=read(root/'Before/Companions/cameras.json')
if len(fixed)!=25:raise ValueError('camera inputs')
for job in ['Before','After']:
    out=root/job/'Product';out.mkdir(parents=True,exist_ok=True)
    cameras=read(out/'cameras.json')if (out/'cameras.json').exists()else {}
    before=fixed
    evidence=read(out/'parts.json')if (out/'parts.json').exists()else {}
    for r in aliases():
        if r['kind']!='Companions'and not r.get('companion'):continue
        path=r['source']if job=='Before'else r['dest']
        mark=r['source_key']
        if mark in cameras and evidence.get(mark)==path and (out/(mark+'.png')).is_file():continue
        cameras.pop(mark,None)
        if r['skin']:c=skin(path)
        else:
            actor=spawn(u.StaticMeshActor,V(0.,0.,104.));actors.append(actor)
            c=actor.static_mesh_component;c.set_mobility(u.ComponentMobility.MOVABLE)
            # The isolated product has no environment receivers or physics.
            c.set_editor_property('affect_distance_field_lighting',False)
            c.set_editor_property('visible_in_ray_tracing',False)
            c.set_cast_shadow(False)
            c.set_static_mesh(asset(path));c.set_forced_lod_model(1)
            obj=asset(path);box=obj.get_bounding_box()
            u.log('CARRY_BOUNDS '+mark+' '+str(box.min)+' '+str(box.max))
        u.GuardPoseLibrary.freeze(guide,clip,0.)
        camrow=fixed[mark]
        shoot(mark,V(*camrow['eye']),V(*camrow['aim']),camrow['fov'])
        reset();gc.collect();u.GuardPoseLibrary.free_batch()
        evidence[mark]=path
        db.save(out/'parts.json',evidence)
        u.log('CARRY_DISPLAY '+job+' '+mark+' '+str(len(cameras)))
    assert cameras==fixed
