"""Keep each tested rail as editable parts alongside the original receiver and hidden device mockups."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from rev_model import *
from mathutils import Vector,Matrix
dest=art/'ASH12TacticalReview_20261219/RailRevision/Source'
details=json.loads((result/'concept.json').read_text())
def reference(col,label,v,f,tint):
    m=bpy.data.meshes.new(label);m.from_pydata((v*[.001,-.001,.001]).tolist(),[],f.tolist());m.update()
    ob=bpy.data.objects.new(label,m);col.objects.link(ob);ob.hide_select=True;ob.color=(*tint,1.);ob['reference_only']=True
def trial_view(key):
    return np.load(rev/(key+'.npz'))
for title,slots in [('Eclipse_Upper',['EX_L','EX_R']),('Roseline_A_Upper',['RL_L','under']),('Roseline_B_Forward',['RL_Nose','under'])]:
    a.blank();a.mat=a.trim_material();scene=bpy.context.scene
    i=1 if title.startswith('Eclipse') else 2
    reference(scene.collection,'Host • unaltered handguard',*fetch(f'assembly_{i}___angled'),(.28,.32,.37))
    reference(scene.collection,'Foregrip • existing mesh',*geo(i,grips[0]),(.15,.112,.08))
    for key in slots:
        if key!='under':
            col=bpy.data.collections.new(key+' • fitted short rail');scene.collection.children.link(col)
            a.pieces=[];a.collection=col
            plate(key)
            M,pos=layout(key);pos+=M[:,0]*(details[key]['shift']+.00034)
            for ob in a.pieces:
                ob.matrix_world=Matrix(M.tolist()).to_4x4()
                ob.location=(pos*[.001,-.001,.001]).tolist()
                ob.color=(.033,.46,.395,1.)
        for tag in ['RL','BL','FL']:
            c=bpy.data.collections.new(key+' • '+tag+' reference');scene.collection.children.link(c)
            d=np.load(w/('rose_under_'+tag+'.npz')) if key=='under' else trial_view(key+'_'+tag)
            n=int(d['base']);v=d['p'];faces=d['f']
            reference(c,tag+' housing',v,faces[:n],{'BL':(.8,.48,.115),'RL':(.68,.17,.076),'FL':(.15,.37,.72)}[tag])
            reference(c,tag+' integrated foot',v,faces[n:],(.032,.35,.31))
            c.hide_viewport=True;c.hide_render=True
    scene['review']='Rail placement study, not the final game assembly'
    scene.unit_settings.system='METRIC';scene.unit_settings.length_unit='MILLIMETERS'
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active;space.clip_start=.00002;space.clip_end=6.
            space.overlay.show_overlays=False;space.shading.color_type='OBJECT'
            reg=space.region_3d;reg.view_perspective='ORTHO';reg.view_distance=.285 if i==1 else .375
            reg.view_rotation=Vector((-1,-.19,-.17)).to_track_quat('-Z','Y')
            reg.view_location=(.016,-(.03 if i==1 else .079),-.005)
    bpy.ops.wm.save_as_mainfile(filepath=str(dest/(title+'.blend')),relative_remap=True,compress=True)
