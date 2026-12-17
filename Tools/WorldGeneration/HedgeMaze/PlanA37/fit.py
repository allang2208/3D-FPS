from pathlib import Path
import unreal as u
exec((Path(__file__).parent/"common.py").read_text(encoding="utf8"))
sm=must(json.loads((batch/'saved.json').read_text())['path'])
boxes=sm.get_editor_property('body_setup').get_editor_property('agg_geom').get_editor_property('box_elems')
if len(boxes)!=14:raise RuntimeError('Missing profile collision')
world=u.EditorLoadingAndSavingUtils.load_map('/Game/GameMaps/Design/L_HedgeMaze_Subject')
gen=next(a for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors() if isinstance(a,u.HedgeMazeDungeonGenerator))
result={}
for seed in (73109,32861):
    if not gen.generate_with_seed(seed):raise RuntimeError("Layout")
    room=next(r for r in json.loads(gen.get_editor_property('layout_manifest_json'))['rooms'] if r['code']=='T6')
    positions={}
    for h in gen.get_components_by_class(u.HierarchicalInstancedStaticMeshComponent):
        if not h.static_mesh:continue
        n=h.static_mesh.get_name()
        if n not in [sm.get_name(),'SM_HM_V11_BotanicalVineArch']:continue
        for i in range(h.get_instance_count()):
            t=h.get_instance_transform(i,True)
            v=t.translation
            pos=tuple(round(x,1) for x in [v.x,v.y,v.z,t.rotation.rotator().yaw])
            positions.setdefault(n,[]).append(pos)
    x0=4660+320*room['x0'];y0=320*room['y0'];x1=x0+320*room['cells_w'];y1=y0+320*room['cells_h']
    frame=lambda p:x0-.1<=p[0]<=x1+.1 and y0-.1<=p[1]<=y1+.1 and min(abs(p[0]-x0),abs(p[1]-y0),abs(p[0]-x1),abs(p[1]-y1))<.1
    expected=sorted(p for p in positions['SM_HM_V11_BotanicalVineArch'] if frame(p))
    actual=sorted(positions.get(sm.get_name(),[]))
    print('HM37 fit',seed,'expected',expected,'actual',actual,flush=True)
    if len(actual)<2 or actual!=expected:raise RuntimeError("Header mismatch")
    result[seed]=dict(room=room,matched=actual,arches=len(positions['SM_HM_V11_BotanicalVineArch']))
receipt("fitted",dict(boxes=len(boxes),seeds=result))
