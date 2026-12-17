"""Narrow only RoseLine's decorative shell in its illustration frame."""
from pathlib import Path
import json,bpy,numpy as np
root=Path(__file__).resolve().parents[3]
work=root/'Work/ASH12RoseLine_Slim_20261217'
prior=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ASH12RoseLine_20261215/Hex_20261216')
package=work/'Package'
center=.00035
bulk=.85
def contract(q):
    # Fade out behind the unchanged fore-end, leaving the forward fit keys and all hand targets alone.
    t=np.clip((q[:,0]-.166)/.090,0.,1.)
    k=bulk+(1.-bulk)*t*t*(3.-2.*t)
    out=q.copy()
    out[:,1]=center+(q[:,1]-center)*k
    return out
def get(points):
    v=np.empty(len(points)*3,np.float32)
    points.foreach_get('co',v)
    return v.reshape((-1,3))
def revise(suffix):
    bpy.ops.wm.open_mainfile(filepath=str(prior/('ASH12_RoseLine_Hex'+suffix+'.blend')),load_ui=False)
    sc=bpy.context.scene
    changed=[];labels=0
    for obj in sc.objects:
        if obj.get('atlas') and obj.name.split()[0] in ('05','06','07','10','11','16'):
            m=obj.data
            basis=contract(get(m.vertices))
            if m.shape_keys:
                for key in m.shape_keys.key_blocks:
                    key.data.foreach_set('co',contract(get(key.data)).ravel())
            m.vertices.foreach_set('co',basis.ravel())
            m.update()
            obj['RoseLineWidthRevision']='Slim08'
            changed.append(obj.name)
        elif obj.type=='FONT' and obj.name.startswith('RL ') and obj.location.x<.166:
            obj.location.y=center+(obj.location.y-center)*bulk
            obj.data.extrude*=bulk
            obj.data.bevel_depth*=bulk
            labels+=1
    for image in bpy.data.images:
        if not image.library and not image.packed_file and image.filepath.startswith('//'):
            image.filepath=bpy.path.abspath(image.filepath)
    for lib in bpy.data.libraries:
        if not lib.parent and lib.filepath.startswith('//'):lib.filepath=bpy.path.abspath(lib.filepath)
    sc['RoseLineWidthRevision']='Slim08'
    bpy.context.view_layer.update()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(package/('ASH12_RoseLine_Slim'+suffix+'.blend')),compress=True,relative_remap=False)
    return dict(changed=sorted(changed),labels=labels,bulk=bulk)
(work/'Records/slim.json').write_text(json.dumps({k:revise(s) for k,s in (('base',''),('kit','_Studio'))},indent=2))
