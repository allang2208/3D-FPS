import sys,bpy,bmesh
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from red import *
from mathutils.bvhtree import BVHTree
from mathutils import Vector,Matrix
import studio
def mat(name,paths,dx=True):
    m=bpy.data.materials.new(name);m.use_nodes=True
    n=m.node_tree.nodes;links=m.node_tree.links
    bs=n.get('Principled BSDF')
    for i,path in enumerate(paths):
        image=bpy.data.images.load(str(path),check_existing=True)
        if i and i!=3:image.colorspace_settings.name='Non-Color'
        if not image.packed_file:image.pack()
        tn=n.new('ShaderNodeTexImage');tn.image=image;tn.location=(-780,330-295*i)
        if i==0:links.new(tn.outputs[0],bs.inputs[0])
        if i==1:
            sep=n.new('ShaderNodeSeparateColor');sep.location=(-440,80)
            links.new(tn.outputs[0],sep.inputs[0]);links.new(sep.outputs[1],bs.inputs['Roughness']);links.new(sep.outputs[2],bs.inputs['Metallic'])
        if i==2:
            inp=tn.outputs[0]
            if dx:
                t=n.new('ShaderNodeVectorMath');t.operation='MULTIPLY_ADD';t.location=(-530,-245)
                t.inputs[1].default_value=(1,-1,1);t.inputs[2].default_value=(0,1,0)
                links.new(inp,t.inputs[0]);inp=t.outputs[0]
            nm=n.new('ShaderNodeNormalMap');nm.location=(-255,-230);links.new(inp,nm.inputs[1]);links.new(nm.outputs[0],bs.inputs['Normal'])
        if i==3:
            links.new(tn.outputs[0],bs.inputs['Emission Color']);bs.inputs['Emission Strength'].default_value=1.8
    return m
def source(kind):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if kind=='Stock':
        bpy.ops.import_scene.fbx(filepath=str(pyre/'RefExport/SK_DE50_Manny.fbx'),use_custom_normals=True,use_anim=False)
        o=next(ob for ob in bpy.context.scene.objects if ob.type=='MESH')
        mw=o.matrix_world.copy();o.shape_key_clear();o.modifiers.clear();o.parent=None;o.matrix_world=mw
        for ob in list(bpy.context.scene.objects):
            if ob!=o:bpy.data.objects.remove(ob,do_unlink=True)
        bm=bmesh.new();bm.from_mesh(o.data);bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.material_index not in (3,4,5)],context='FACES')
        bm.to_mesh(o.data);bm.free()
        maps=stock/'Game_R1/Export/Maps'
        for i,slot in enumerate(o.material_slots):
            print(i,slot.name)
            if i in (3,4,5):
                tag='A' if i==3 else 'B'
                slot.material=mat('Stock '+tag,[maps/('T_DE50X_'+tag+'_'+t+'.png') for t in ('BaseColor','ORM','NormalDX')])
        o.name='DE50 • stock'
        return [o]
    if kind=='Pyre':
        with bpy.data.libraries.load(str(pyre/'Model_R1/DE50_SovereignPyre_V3_BakedMaster.blend'),link=False) as (src,dst):
            dst.objects=['SP_Body_Merged','SP_Core_Merged','SP_Mag_Merged']
        for o in dst.objects:
            bpy.context.collection.objects.link(o)
            o.hide_render=False;o.hide_viewport=False
            for slot in o.material_slots:
                for node in slot.material.node_tree.nodes:
                    if node.type=='TEX_IMAGE' and node.image and not node.image.packed_file:
                        node.image.filepath=str(pyre/'Textures_4K'/Path(node.image.filepath).name)
                        node.image.pack()
        return dst.objects
def sample(obs,kind):
    verts=[];tris=[]
    for o in obs:
        start=len(verts);m=o.data;m.calc_loop_triangles()
        verts.extend([(o.matrix_world@v.co)*1000 for v in m.vertices])
        tris.extend([[start+i for i in f.vertices] for f in m.loop_triangles])
    tree=BVHTree.FromPolygons(verts,tris,all_triangles=True)
    q=np.arange(-26,26.01,.25);z=np.arange(-91,-10.99,.25)
    for sg in (1,-1):
        grid=np.zeros((len(z),len(q)))
        for i,v in enumerate(z):
            for j,t in enumerate(q):
                hit=tree.ray_cast((sg*40.,back(t,v),v),(-sg,0,0))[0]
                if hit:grid[i,j]=sg*hit.x
        np.save(info/(kind+str(sg)+'.npy'),grid)
        for y in (-16,-24,-42,-52,-69,-85):
            print(kind,sg,y,grid[int((y+91)*4),20:195:16].round(2))
if __name__=='__main__':
    for kind in ('Stock','Pyre'):
        obs=source(kind);bpy.context.view_layer.update()
        sample(obs,kind)
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.wm.save_as_mainfile(filepath=str(info/(kind+'.blend')),compress=True)
