"""Editable ornamental inlay tray and five independent puzzle tiles, in game cm."""
import bpy, bmesh, sys, json
from pathlib import Path
src=Path(sys.argv[sys.argv.index('--')+1])
directory=src/'Mesh'
directory.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=.01
paper=bpy.data.materials.new('ProofSurface')
paper.use_nodes=True
nodes=paper.node_tree
img=nodes.nodes.new('ShaderNodeTexImage')
img.image=bpy.data.images.load(str(src/'Spreads/T_ProofMat.png'))
nodes.links.new(img.outputs['Color'],nodes.nodes.get('Principled BSDF').inputs['Base Color'])
ink=bpy.data.materials.new('EdgeInk')
ink.diffuse_color=(.036,.068,.086,1)
brass=bpy.data.materials.new('Gilt')
brass.diffuse_color=(.55,.27,.066,1)
brass.metallic=.83
brass.roughness=.4
data=json.loads((src/'prepared.json').read_text(encoding='utf8'))['recipes'][-1]
def block(dest,cx,cy,w,h,z0,z1,bevel,material,region=None):
    # Draw in board-space: horizontal = UE +Y, up = UE +X. FBX mirrors Blender Y.
    bm=bmesh.new()
    loop=[(cx+w*u,cy+h*v) for u,v in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))]
    front,back=[[bm.verts.new((v,-u,z)) for u,v in loop] for z in (z1,z0)]
    bm.faces.new(front);bm.faces.new(back[::-1])
    for i in range(4):bm.faces.new((front[i-1],front[i],back[i],back[i-1]))
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bmesh.ops.bevel(bm,geom=list(bm.edges)+list(bm.verts),offset=bevel,segments=3,profile=.5,affect='EDGES')
    bm.normal_update()
    uv=bm.loops.layers.uv.new('Layout')
    for f in bm.faces:
        face=region and f.normal.z>.995
        f.material_index=0 if face else material
        axis=max(range(3),key=lambda j:abs(f.normal[j]))
        f.smooth=abs(f.normal[axis])<.995
        for lp in f.loops:
            x,y,z=lp.vert.co
            if face:
                l,t,r,b=region
                u=(l+(r-l)*(.5+(-y-cx)/(w-2*bevel)))/2048.
                v=1-(t+(b-t)*(.5-(x-cy)/(h-2*bevel)))/2048.
            else:
                a,b=[(y,z),(x,z),(x,y)][axis]
                u=.5+.01*a;v=.5+.01*b
            lp[uv].uv=(u,v)
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    part=bpy.data.meshes.new('Part')
    for m in (paper,ink,brass):part.materials.append(m)
    bm.to_mesh(part);bm.free()
    dest.from_mesh(part)
    bpy.data.meshes.remove(part)

def export(name,position,n):
    bm=bmesh.new()
    if n<0:
        block(bm,0,0,66,28.8,-.70,.64,.19,1,(32,32,2016,896))
        for s in (-1,1):
            block(bm,s*32.59,0,.46,27.97,.48,.91,.107,2)
            block(bm,0,s*14.04,65.54,.46,.49,.91,.105,2)
        for x in (-18,-6,6,18):block(bm,x,0,.075,21.48,.61,.72,.02,2)
    else:
        block(bm,0,0,11.86,21.6,-.46,.46,.127,2,(64+n*384,1112,64+(n+1)*384,1804))
        block(bm,0,0,11.92,21.67,-.28,.12,.09,1)
    mesh=bpy.data.meshes.new(name)
    for m in (paper,ink,brass):mesh.materials.append(m)
    bm.to_mesh(mesh);bm.free();mesh.update()
    ob=bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(ob)
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active=ob
    bpy.context.view_layer.update()
    bpy.ops.export_scene.fbx(filepath=str(directory/(name+'.fbx')),use_selection=True,object_types={'MESH'},
      axis_forward='-Y',axis_up='Z',apply_unit_scale=True,apply_scale_options='FBX_SCALE_ALL',mesh_smooth_type='FACE',
      use_tspace=True,bake_anim=False,path_mode='STRIP')
    ob.location=(position[0]-82,-position[1],position[2]-96)

export('SM_ProofFrame',data['body_position'],-1)
for n,cell in enumerate(data['parts']):export('SM_ProofTile'+str(n+1),cell['target'],n)
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(src/'FolioPuzzle.blend'),compress=True)
print('PUZZLE_READY',directory)
