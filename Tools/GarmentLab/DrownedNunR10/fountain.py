"""Keep the 60 Hz projectile and recoil spray in Blender as editable, absolute shapes."""
import sys,os,bpy,numpy as np
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from player import rig,a,w,table,activate,scene,control,focus
def fluid(title,col,shine,rough,metal,light,energy,sc):
    m=bpy.data.materials.new('DN10 | '+title);m.use_nodes=True;m.diffuse_color=(*col,1)
    nt=m.node_tree;b=nt.nodes.get('Principled BSDF')
    for k,v in {'Base Color':(*col,1.),'Roughness':rough,'IOR':1.333,'Metallic':metal,'Transmission Weight':shine,
       'Coat Weight':.39,'Coat Roughness':.095,'Emission Color':(*light,1.),'Emission Strength':energy}.items():b.inputs[k].default_value=v
    g=nt.nodes.new('ShaderNodeNewGeometry');g.location=(-957,45)
    noise=nt.nodes.new('ShaderNodeTexNoise');noise.location=(-744,67)
    noise.inputs['Scale'].default_value=sc;noise.inputs['Detail'].default_value=2.6
    nt.links.new(g.outputs['Position'],noise.inputs['Vector'])
    bump=nt.nodes.new('ShaderNodeBump');bump.location=(-362,39)
    bump.inputs['Strength'].default_value=.235;bump.inputs['Distance'].default_value=.012
    nt.links.new(noise.outputs['Fac'],bump.inputs['Height']);nt.links.new(bump.outputs['Normal'],b.inputs['Normal'])
    return m
styles=[
fluid('Breaking sheet',(.057,.281,.289),.64,.114,.158,(.017,.16,.166),.39,31.),
fluid('Silver spray',(.476,.698,.737),.55,.091,.17,(.141,.401,.433),.26,42.),
fluid('Foam lace',(.312,.491,.519),.35,.23,.25,(.152,.321,.323),.22,76.),
fluid('Spring core',(.049,.347,.392),.48,.102,.148,(.028,.26,.324),.61,23.),
fluid('Pressure',(.126,.541,.594),.185,.146,.223,(.138,.705,.786),1.57,26.)]
col=bpy.data.collections.new('08 | Spring lances · Volley');scene.collection.children.link(col)
for idx,name in [(4,'Volley')]:
    dat=np.load(a/('FX_'+name+'.npz'));v=dat['v'];f=dat['f']
    me=bpy.data.meshes.new('Water | '+name)
    me.from_pydata(v[0].tolist(),[],f.tolist());me.update()
    obj=bpy.data.objects.new(me.name,me);col.objects.link(obj)
    for m in styles:me.materials.append(m)
    me.polygons.foreach_set('material_index',dat['mat'])
    me.polygons.foreach_set('use_smooth',np.ones(len(f),bool))
    basis=obj.shape_key_add(name='Origin',from_mix=False);basis.interpolation='KEY_LINEAR'
    keys=me.shape_keys;keys.use_relative=False
    for i,points in enumerate(v[1:],1):
        key=obj.shape_key_add(name='T %03d'%(3*i),from_mix=False)
        key.data.foreach_set('co',points.ravel());key.interpolation='KEY_LINEAR'
    dt=keys.key_blocks[1].frame-keys.key_blocks[0].frame
    driver=keys.driver_add('eval_time').driver;driver.type='SCRIPTED'
    driver.expression=f'max(0,(frame-1)*{dt})'
    for prop in ['hide_render','hide_viewport']:control(obj,prop,'abs(clip-'+str(idx)+')>0.1')
    obj['sample_fps']=60;obj['source_clip']=name;obj['source_frames']=list(range(0,table[name]['length']+1,1))
    print(name,len(v),dt,flush=True)
activate('Volley',1);focus(rig)
bpy.context.view_layer.update()
path=w/'Stage.blend' if '--review' in sys.argv else a/'DrownedNun_R10.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True,relative_remap=False)
