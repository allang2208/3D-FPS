"""Retain native UVs on the laser shell. All old attachment parts are excluded."""
from pathlib import Path
import sys,numpy as np,json,bpy,bmesh
from mathutils import Matrix,Vector
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from common import *
sys.path.append(str(Path(__file__).resolve().parent.parent/'RailLock_20261219/Direct_R3'))
import forge
root=Path(__file__).resolve().parents[3]
models=art/'SourceAssets/Weapons'
def pbr(tag):
    mat=bpy.data.materials.new(tag+' • original finish');mat.use_nodes=True
    graph=mat.node_tree;shader=graph.nodes.get('Principled BSDF')
    if tag=='FL':
        shader.inputs['Base Color'].default_value=(.054,.064,.081,1.)
        shader.inputs['Roughness'].default_value=.385;shader.inputs['Metallic'].default_value=.87
        mat['UE_material']='/Game/Weapons/A762/SurfaceStandard08/Accessories/Materials/MI_A762_WS_flashlight_0'
        return mat
    folder=models/('RedLaser_20261219/Model_R5' if tag=='RL' else 'BlessedLaser_20261219/Model_R2')/'Textures'
    for i,key in enumerate(['BaseColor','ORM','NormalGL','Emissive']):
        img=graph.nodes.new('ShaderNodeTexImage');img.location=(-910,330-300*i)
        img.image=bpy.data.images.load(str(folder/('T_'+tag+'01_'+key+'_4K.png')),check_existing=True)
        img.image.colorspace_settings.name='sRGB' if i in (0,3) else 'Non-Color'
        if not i:graph.links.new(img.outputs[0],shader.inputs['Base Color'])
        if i==1:
            ch=graph.nodes.new('ShaderNodeSeparateColor');ch.location=(-448,30)
            graph.links.new(img.outputs[0],ch.inputs[0]);graph.links.new(ch.outputs[1],shader.inputs['Roughness']);graph.links.new(ch.outputs[2],shader.inputs['Metallic'])
        if i==2:
            normal=graph.nodes.new('ShaderNodeNormalMap');normal.location=(-442,-296)
            graph.links.new(img.outputs[0],normal.inputs[1]);graph.links.new(normal.outputs[0],shader.inputs['Normal'])
        if i==3:
            graph.links.new(img.outputs[0],shader.inputs['Emission Color']);shader.inputs['Emission Strength'].default_value=14 if tag=='RL' else 22
    return mat
def bare(tag):
    path={'RL':art/'RedLaser_20261219/Game_R4/Fitted/SM_RL01_QBZ191_argent_1_LOD0.fbx','BL':models/'BlessedLaser_20261219/Model_R2/FBX/QBZ191_argent_1/SM_BL01_QBZ191_argent_1_LOD0.fbx','FL':root/'SourceAssets/DualTactical20261008/FitReview/Repaired/A762-flashlight-1.fbx'}[tag]
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.import_scene.fbx(filepath=str(path),use_anim=False)
    ob=max((a for a in bpy.context.selected_objects if a.type=='MESH'),key=lambda obj:len(obj.data.polygons))
    me=ob.data;me.transform(ob.matrix_world.copy());ob.parent=None;ob.matrix_world=Matrix.Identity(4)
    bm=bmesh.new();bm.from_mesh(me)
    if tag=='FL':
        faces=[f for f in bm.faces if 'Fitted_Bearing' in me.materials[f.material_index].name]
        if not faces:raise RuntimeError('Missing light shoe')
        bmesh.ops.delete(bm,geom=faces,context='FACES')
    else:
        cutoff=.04048 if tag=='RL' else .03965
        gone={v for v in bm.verts if v.co.x<cutoff};stack=list(gone)
        while stack:
            pt=stack.pop()
            for e in pt.link_edges:
                q=e.other_vert(pt)
                if q not in gone:gone.add(q);stack.append(q)
        if any(v.co.x>.0425 for v in gone):raise RuntimeError('Housing selection extended into body')
        bmesh.ops.delete(bm,geom=list(gone),context='VERTS')
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS')
    if not bm.verts:raise RuntimeError(tag)
    for f in bm.faces:f.material_index=0
    bm.to_mesh(me);bm.free();me.update();me.materials.clear();me.materials.append(pbr(tag))
    me.name=tag+' • upper housing UV0';me.use_fake_user=True
    print('UPPER',tag,len(me.polygons),flush=True)
    for a in list(bpy.context.selected_objects):bpy.data.objects.remove(a,do_unlink=True)
    return me
forge.blank()
poses=json.loads((r3/'placements.json').read_text())
loc=json.loads((batch/'placements.json').read_text())
originals={k:bare(k) for k in donors}
forge.mat=forge.trim_material()
sockets=json.loads((batch/'donors.json').read_text())
for i,s in [(i,s) for i in range(3) for s in (1,2)]:
    scene=bpy.context.scene;st=f'ASH12_{i}_{s}'
    v,t=ref(i,'receiver')
    if i:
        P,T=get(w/f'Rail_{i}.npz')
        t=np.vstack([t,T+len(v)]);v=np.vstack([v,P])
    origin=np.array(loc[st+'_RL']['origin'])
    v,t=clip((v-origin)@profile(i,s),t,[-70,-128,-71],[10,128,68])
    me=bpy.data.meshes.new('Rail profile');me.from_pydata((v*[.001,-.001,.001]).tolist(),[],t.tolist());me.update()
    gun=bpy.data.objects.new(st+' • reference only',me);scene.collection.objects.link(gun);gun.hide_select=True
    gun.color=(.19,.24,.28,1);gun['export']=False
    cols=[]
    for tag in ('RL','BL','FL'):
        label=st+'_'+tag;spec=loc[label];place=-np.array(poses['M4_1_1_'+tag]['datum'])*[.001,-.001,.001]
        col=bpy.data.collections.new(tag+' • single device');scene.collection.children.link(col);cols.append(col)
        obj=bpy.data.objects.new(tag+' • housing',originals[tag]);col.objects.link(obj);obj.location=place.tolist()
        obj.color=(.108,.126,.145,1.) if tag!='BL' else (.14,.13,.119,1.)
        for key,pt in sockets[tag]['sockets'].items():
            e=bpy.data.objects.new(tag+' • '+key,None);col.objects.link(e);e.empty_display_size=.002;e.location=(np.array(pt)*[.01,-.01,.01]+place).tolist()
        forge.collection=col;forge.pieces=[];forge.shell(label,spec['shape'])
        for ob in forge.pieces:
            ob.location.x=0.
            ob.color=(.135,.15,.168,1.)
        col.hide_render=col.hide_viewport=(tag!='RL')
    scene.unit_settings.system='METRIC';scene.unit_settings.length_unit='MILLIMETERS'
    scene['assembly']=st;scene['note']='Choose one of RL, BL, FL in the Outliner. Sockets are expressed in the native module coordinates.'
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            a=area.spaces.active;a.clip_start=.00003;a.clip_end=25.
            a.overlay.show_overlays=False;a.shading.color_type='OBJECT'
            a.region_3d.view_perspective='ORTHO';a.region_3d.view_distance=.124
            a.region_3d.view_rotation=Vector((-.36,-.20,1.)).to_track_quat('-Z','X')
            a.region_3d.view_location=(.012,0.,0.)
    bpy.ops.wm.save_as_mainfile(filepath=str(src/(st+'.blend')),compress=True,relative_remap=True,copy=True)
    bpy.data.objects.remove(gun,do_unlink=True);bpy.data.meshes.remove(me)
    for col in cols:
        for ob in list(col.objects):
            m=ob.data;bpy.data.objects.remove(ob,do_unlink=True)
            if m and not m.users:bpy.data.meshes.remove(m)
        bpy.data.collections.remove(col)
