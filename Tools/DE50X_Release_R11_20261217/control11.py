"""The two connected left-side trim islands share their own catch travel channel."""
import bpy,numpy as np
def install(work,transform):
    ob=bpy.data.objects['DE50X_Display'];me=ob.data
    lev=np.load(work/'lever.npz')
    if not me.shape_keys:ob.shape_key_add(name='Basis')
    lifted=ob.shape_key_add(name='R11_CatchLift',from_mix=False)
    basis=me.shape_keys.reference_key
    for j,idx in enumerate(lev['ids']):
        k=int(idx)
        R=transform[:3,:3];p=transform[:3,3]
        orig=R@lev['old'][j]+p
        if np.max(abs(np.asarray(basis.data[k].co)-orig))>.001:raise ValueError('Unexpected catch topology')
        flat=R@lev['flat'][j]+p
        me.vertices[k].co=flat
        for key in me.shape_keys.key_blocks:key.data[k].co=flat
        lifted.data[k].co=R@lev['raised'][j]+p
    me.update()
    lifted.value=0.
    ob['Release']='R11_CatchLift • left lever / right V9 thumb'
    return lifted,lev
def curve(block,signal,label):
    keys=block.id_data
    if keys.animation_data is None:keys.animation_data_create()
    action=bpy.data.actions.new(label)
    slot=action.slots.new(id_type='KEY',name='Catch')
    action.use_fake_user=True
    bag=action.layers.new('Slide catch').strips.new(type='KEYFRAME').channelbag(slot,ensure=True)
    fc=bag.fcurves.new(block.path_from_id('value'),index=0)
    fc.keyframe_points.add(len(signal))
    xy=np.column_stack((np.arange(1,len(signal)+1),signal)).astype('f')
    fc.keyframe_points.foreach_set('co',xy.ravel())
    for point in fc.keyframe_points:point.interpolation='LINEAR'
    fc.update()
    action.use_frame_range=True;action.frame_start=1;action.frame_end=len(signal)
    return action,slot
def events(sc,at):
    for f,title in [(0,'01   /   Empty'),(187,'02   /   Mag seated'),(196,'03   /   Thumb press'),(207,'04   /   Release'),(219,'05   /   Slide closed'),(296,'06   /   Support hand')]:
        sc.timeline_markers.new(title,frame=at+f)
