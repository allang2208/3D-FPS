"""Produce the editable master from the approved display scene; no changes to the input file."""
from pathlib import Path
import sys,re,json,math
import bpy,bmesh
from mathutils import Vector, Matrix
import numpy as np
from collections import Counter
sys.dont_write_bytecode=True
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
sys.path.insert(1,str(here.parent/'PitViperVenomBite_20261228'))
import surface
root=Path(sys.argv[sys.argv.index('--')+1])
library=root.parents[1]
revision=next((v for v in ('R4','R3','R2') if root.name.startswith('Model_'+v)),'R1')
source=root.parent/'Concept_R1/PV2011_DEB01_Concept_R1.blend'
prev=library/'PitViperVenomBite_20261228/Game_R5'
parts=json.loads((library/'PitViperV2_20261218/layout.json').read_text())['parts']
slots=['M_DEB01_Body','M_PitViper2011_FactoryCompensator','M_PitViper2011_Magazine_stell','M_DEB01_FactoryGrip']
folders=['01  Frame','02  Slide','03  Nose & sight','04  Recessed display','05  Grip panels',
         '06  Trigger','07  Controls','08  Magazine','09  Graphic transfer','10  Hammer']
def key(o):return re.sub(r'\.\d+$','',o.name)
def center(ob):return ob.matrix_world @ (sum((Vector(v) for v in ob.bound_box),Vector())*.125)
def assign(o):
    k=key(o);name=o.name
    if 'joint' in o:return o['joint'],o['section']
    if name in parts or k in parts:
        bone=parts[name if name in parts else k]['bone']
        return bone,2 if bone=='WPN_SOCKET_Magazine' else 0
    if k.startswith(('SM_PitViper','Graphite   /   uniform')):return 'WPN_root',3
    if k.startswith(('Rakers','Grip   /   two-tone','Chine','Inspection slashes','Diagonal ticks','VB / Index stud')):return 'WPN_root',0
    if k.startswith(('VB / Fibre','VB / Thin shoe','VB / Housing','VB / Window','VB / Jade','VB / Light falloff','VB / End key','VB / Dark core','VB / Micro ridges','VB / Satin track','VB / Top inlay')):return 'WPN_Barrel',0
    if k.startswith(('VB / Stud','VB / Diamond','VB / Button')):return 'WPN_MagRelease',0
    if k.startswith(('VB / Bow','VB / Polished','VB / Satin separation','Grip accent')):return 'WPN_Trigger',0
    if k.startswith(('VB / Rear','VB / Fender','VB / Wing','VB / Top satin','VB / Thumb','VB / Pivot sleeve','VB / Concentric','VB / Pin')):return 'WPN_Safety',0
    if k.startswith(('R4 / Satin paddle','VB / Pivot stain','VB / Reverse medallion','VB / Index deboss','Slide stop')):return 'WPN_SlideRelease',0
    if k.startswith('Transfer') and center(o).z<12:return 'WPN_root',0
    if k.startswith('Index') and center(o).y<-148:return 'WPN_Barrel',0
    return 'WPN_Slide',0
def graphic(o):
    return key(o).startswith(('Transfer','Data line','Mineral grain','Ticks ','Vertical check','Inspection slashes','Diagonal ticks'))
def group(o,bone,slot):
    if slot==3:return 4
    if graphic(o):return 8
    if 'Smoked display' in o.name or 'Nickel gauge' in o.name or 'Window ferrule' in o.name:return 3
    return {'WPN_root':0,'WPN_Slide':1,'WPN_Barrel':2,'WPN_Trigger':5,'WPN_SOCKET_Magazine':7,'WPN_Hammer':9}.get(bone,6)
def generate(high):
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
    bpy.context.preferences.filepaths.save_version=0
    sc=bpy.context.scene
    groups=[]
    for n in folders:
        c=bpy.data.collections.new(n);sc.collection.children.link(c);groups.append(c)
    for ob in list(sc.objects):
        if ob.type not in ('MESH','CURVE'):continue
        if key(ob).startswith(('Whiteout','Front   /   narrow','Crown','Front slash','Pair of recessed','Rear window',
                               'Optic-black','Window fine','Glass trim','Rear tab','Window   /   keeper','Grips / inset','Graphite   /   panel border')):
            bpy.data.objects.remove(ob,do_unlink=True)
    bpy.context.view_layer.update()
    contours=surface.create(high,[groups[1],groups[3],groups[4]])
    if revision in ('R2','R3','R4'):
        import polish_r2
        polish_r2.apply(sc,library,surface,high)
    if revision=='R4':
        import rear_tab_r4
        rear_tab_r4.apply(sc,groups[6],surface,high,assign)
    elif revision=='R3':
        import rear_tab_r3
        rear_tab_r3.apply(sc,groups[6],surface,high,assign)
    # New carriers have local coordinates equal to the original model at rest. They keep the masking
    # fields fixed to each moving part when artists rotate or translate the carrier in the master.
    bpy.context.view_layer.update()
    carriers={}
    def carrier(b):
        if b in carriers:return carriers[b]
        node=bpy.data.objects.new('ART / '+b,None)
        node.empty_display_type='PLAIN_AXES';node.empty_display_size=.8
        sc.collection.objects.link(node);carriers[b]=node
        return node
    moved={}
    for o in list(sc.objects):
        if o.type not in ('MESH','CURVE'):continue
        joint,slot=assign(o)
        c=groups[group(o,joint,slot)]
        for old in list(o.users_collection):
            if old!=c:old.objects.unlink(o)
        if c not in list(o.users_collection):c.objects.link(o)
        o['joint']=joint;o['section']=slot;o['graphic']=graphic(o)
        if high:
            mat=o.matrix_world.copy();o.parent=carrier(joint);o.matrix_world=mat
            for i,m in enumerate(o.data.materials):
                if not m or not m.node_tree:continue
                if (joint,m) not in moved:
                    cp=m.copy();nt=cp.node_tree
                    cp.name=m.name+' / '+joint
                    for node in list(nt.nodes):
                        if node.type!='NEW_GEOMETRY':continue
                        tex=nt.nodes.new('ShaderNodeTexCoord');tex.object=carrier(joint);tex.location=node.location
                        for old in list(node.outputs['Position'].links):nt.links.new(tex.outputs['Object'],old.to_socket)
                        nt.nodes.remove(node)
                    moved[joint,m]=cp
                o.data.materials[i]=moved[joint,m]
    for c in list(bpy.data.collections):
        if not len(c.objects) and not len(c.children):bpy.data.collections.remove(c)
    bpy.data.orphans_purge(do_local_ids=True,do_linked_ids=False,do_recursive=True)
    bpy.context.view_layer.update()
    return contours
def record():
    generate(True)
    sc=bpy.context.scene
    sc['edition']=f'Pit Viper 2011 | DEB-01 | Model {revision} | sculpture'
    sc['note']='Fictional game exterior only. Carriers use Viper rest space. See companion optimized LOD0 for texture UVs.'
    notes=bpy.data.texts.get('READ ME')
    notes.write(f'\n\nModel_{revision} / FPSGAME. Closed cosmetic surfaces, independently grouped controls, curved grip seams.\nColor carriers follow ART empties. Edit these for part transforms. Shared carrier artwork is not a simulated mechanism.\n')
    dep=bpy.context.evaluated_depsgraph_get()
    ledger={};counts=Counter()
    for o in sc.objects:
        if o.type not in ('MESH','CURVE'):continue
        ev=o.evaluated_get(dep);me=ev.to_mesh()
        n=len(me.loop_triangles)
        ledger[o.name]=[o['joint'],o['section'],n]
        counts[o['joint']]+=n
        ev.to_mesh_clear()
    out=root/'Master';out.mkdir(exist_ok=True,parents=True)
    (out/'sculpture.json').write_text(json.dumps(dict(parts=ledger,by_joint=counts,triangles=sum(counts.values())),indent=1))
    bpy.ops.wm.save_as_mainfile(filepath=str(out/f'PitViper2011_DEB01_{revision}.blend'),compress=True,relative_remap=False)
    print('DEB01 master',len(ledger),sum(counts.values()),counts,flush=True)
if __name__=='__main__':record()
