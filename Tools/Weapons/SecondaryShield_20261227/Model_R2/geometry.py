"""Selected SD-01 R2 CAD to master + production tessellation. Blender 5.1 background."""
import sys,os,json,bpy,bmesh,math,re,ast
from collections import defaultdict
from pathlib import Path
from mathutils import Vector,Matrix
import numpy as np
from math import pi,tau,sqrt,sin,cos
sys.dont_write_bytecode=True
dst,tmp=[Path(s) for s in sys.argv[sys.argv.index('--')+1:][:2]]
rl=Path(__file__).resolve().parents[2]/'RedLaser_20261219'
src=dst.parent/'Concept_R2/SD01_Aegis_Concept_R2.blend'
sys.path.insert(0,str(rl))
sys.path.insert(0,str(Path(__file__).resolve().parent))
import detailing
from detail_r3 import solid,pt,base
# Reuse the same profiles and tooling as RL-01 R3. Supply SD-01's own
# hardware positions and host objects, never execute RL-01's part selection.
source=(rl/'detail_r3.py').read_text(encoding='utf-8-sig')
def section(a,b):
    from textwrap import dedent
    return dedent(source[source.index(a):source.index(b,source.index(a))])
exec(compile(section('    def ridge(', '    for s in (-1,1):')+
             section('    def fastener(', '    for side in (-1,1):'),str(rl/'detail_r3.py'),'exec'))
drill=compile(section('    bpy.context.view_layer.update()\n    for name,cuts','    sc['),str(rl/'detail_r3.py'),'exec')
model=ast.parse((rl/'model.py').read_text(encoding='utf-8-sig'))
model.body=[q for q in model.body if isinstance(q,ast.FunctionDef) and q.name=='extract']
exec(compile(model,'model.py','exec'))

def tag(o):
    return int(o.users_collection[0].name[:2])
def decal(o):
    return base(o).startswith(('Datum etch','Trace etch','Lens registration','Industrial stencil','Etch •','Field |','Paint break',
        'Cold index','Etched return','Index / side','Identifier |','Emitter witness'))
def initial():
    bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene
    for c in list(scene.collection.children):
        if not c.name.startswith(('01','02','03','04')):
            for ob in list(c.objects):bpy.data.objects.remove(ob,do_unlink=True)
            bpy.data.collections.remove(c)
    for ob in list(scene.objects):
        if base(ob) in ('Bore','Countersink','Six lobe  /  captive','Tactile rib','Tail rib'):
            bpy.data.objects.remove(ob,do_unlink=True)
    return scene

def replace_hardware():
    for i in range(9):
        ridge('Crown tread',2,35.94,1.89+i*1.708,7.42 if i in (0,8) else 8.65,.95,.50,3)
    for i in range(-4,5):
        ridge('Tail tread',0,40.67,i*1.347,2*sqrt(42-(i*1.347)**2),.83,.41,4)
    for ob in cat[4].objects:
        if base(ob)=='Tail tread':
            ob.data.transform(Matrix.Translation((0,0,20.45)))
    for side in (-1,1):
        side_plate=next(ob for ob in cat[1].objects if ob.name.startswith('Shouldered side armor') and ob.data.vertices[0].co.y*side>0)
        for x,z in ((-19.98,15.),(20.3,25.68)):
            fastener(1,x,z,side*14.77,side,1.10,x,1,[side_plate.name])
        for sign in (-1,1):
            fastener(0,side*11.42,20.45+sign*6.32,-39.64,-1,1.01,sign+side,2,['Front shroud'])
            fastener(0,side*10.,20.45+sign*5.48,36.17,1,1.03,sign,4,['Battery end cap'])
        for x in (-19.24,21.48):
            fastener(2,x,4.75*side,34.84,1,1.08,x,3,['Top • milled guard'])
    exec(drill,globals())

def rings(o):
    # Profile indices stay aligned between the authored mesh and UV charts.
    name=base(o)
    if name=='Lock cap | 48 teeth':
        o['lathe']=[0,0,20.45,192,0]
    elif name=='Cobalt recess':
        o['lathe']=[0,0,20.45,128,4]
    elif name in ('Rear seal','Rear pad'):
        o['lathe']=[0,0,20.45,96,0]
    for mod in list(o.modifiers):
        if mod.type!='BEVEL':continue
        if mod.width<.085 or o.get('lathe') or name.startswith(('Shadow in flute','Crown flute','Heel rib')):
            o.modifiers.remove(mod)
        else:mod.segments=2 if mod.width>=.285 else 1
def collect():
    bpy.context.view_layer.update()
    dep=bpy.context.evaluated_depsgraph_get()
    data={k:[] for k in 'pfmni'}
    records=[]
    nv=0
    for o in sorted(sc.objects,key=lambda ob:ob.name):
        if o.type!='MESH' or (not high and decal(o)):continue
        v,f,m,n=extract(o,dep)
        if o.name.startswith(('Recessed buckler','Fractured sapphire')):
            # Distinct IDs on the faceted crystal, no metal contribution.
            m=np.array([14+p.material_index for p in o.data.loop_triangles],np.int16) if len(o.data.loop_triangles)==len(f) else m
        if o.name.startswith('Charge marks') and m[0]==12:m[:]=20
        valid=np.linalg.norm(np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]),axis=1)>1e-10
        f=f[valid];m=m[valid];n=n[valid]
        if not len(f):continue
        for k,x in zip('pfmni',(v,f+nv,m,n,np.full(len(f),len(records),'i'))):data[k].append(x)
        nv+=len(v)
        records.append((o.name,tag(o),decal(o),list(o.get('lathe',[]))))
    path=tmp/('high' if high else 'low')
    path.with_suffix('.json').write_text(json.dumps(records))
    np.savez(path.with_suffix('.npz'),**{k:np.concatenate(v) for k,v in data.items()})
    print(path.stem,'parts',len(records),'triangles',sum(len(f) for f in data['f']),flush=True)

for high in (True,False):
    sc=initial()
    cat={int(c.name[:2]):c for c in sc.collection.children}
    mats={int(m.name[:2]):m for m in bpy.data.materials if m.name[:2].isdigit()}
    elastomer=mats[6]
    holes=defaultdict(list)
    if not high:
        for ob in sc.objects:rings(ob)
    detailing.build(cat,mats,high)
    replace_hardware()
    for ob in sc.objects:
        if ob.name.startswith(('Recessed buckler','Fractured sapphire')):
            ob.data.calc_loop_triangles()
            for mt in ob.data.materials:
                p=mt.node_tree.nodes.get('Principled BSDF')
                p.inputs['Metallic'].default_value=0
                p.inputs['Emission Strength'].default_value*=.73
    collect()
    if high:
        sc['Project']='SD-01 | High R2 | 16 recessed drives / 18 raised EPDM ribs'
        sc['Mount']='Use the keyed interfaces in SD01_Fitted.blend'
        sc.camera=None
        bpy.ops.wm.save_as_mainfile(filepath=str(dst/'SD01_High.blend'),compress=True)
