"""Exercise the compiled foyer query with four temporary Pawn collision capsules in the isolated world."""
guard(u)
aa=u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
placed=[];positions=[]
try:
    for j in range(4):
        point=u.SceneSpawnValidation.find_safe_spawn(w,loc)
        if point is None:raise ValueError(('no free position',j))
        xyz=list(point.to_tuple())
        if abs(point.z-loc.z)>12 or any(math.dist(prev[:2],xyz[:2])<96 for prev in positions):raise ValueError(('occupied',j,xyz))
        body=aa.spawn_actor_from_class(u.Character,point,u.Rotator(),transient=True)
        if not body:raise RuntimeError('Pawn fixture')
        placed.append(body)
        cap=body.get_component_by_class(u.CapsuleComponent)
        cap.set_capsule_size(42.,96.)
        cap.set_collision_profile_name('Pawn')
        body.set_actor_location(point,False,True)
        if math.dist(body.get_actor_location().to_tuple(),xyz)>.1:raise RuntimeError('Fixture moved')
        positions.append(xyz)
finally:
    for pawn in placed:aa.destroy_actor(pawn)
free=u.SceneSpawnValidation.find_safe_spawn(w,loc)
if not free or math.dist(free.to_tuple(),positions[0])>.1:raise RuntimeError('Failed to release occupant')
write(dest/'admission.json',dict(capsules=positions,first_after_release=free.to_tuple(),scope='Transient character capsules on the saved world, no role simulation'))
report(('four capsules',positions))
