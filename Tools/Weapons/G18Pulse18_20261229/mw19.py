"""Rebuild the open V9 hands using the G18 donor copy and the MW19 dual pistol recipe."""
import bpy,numpy as np
from paths import LIB
DATA=LIB/'G18X13_20261218/Inputs/Work/PistolFamily_20261217/M1911'
def open_hand(rig,side):
    # Same raw arm fields and material order as DualAkimboMW19_20261220/export_fbx.py.
    m=np.load(DATA/'Mesh.npz')
    names=np.load(DATA/'rig.npz')['names'].tolist()
    old=bpy.data.objects['G18_V9']
    materials=list(old.data.materials)
    bpy.data.objects.remove(old,do_unlink=True)
    mask=m['right']==(side=='r');idx=np.flatnonzero(mask)
    remap=np.full(len(mask),-1,int);remap[idx]=np.arange(len(idx))
    faces=m['faces'];use=faces.max(1)<len(mask)
    use[use]=mask[faces[use]].all(1)
    geo=bpy.data.meshes.new('P18_MW19_V9_'+side)
    ob=bpy.data.objects.new('G18_V9',geo)
    bpy.context.scene.collection.objects.link(ob)
    geo.from_pydata((m['raw'][idx]*.01).tolist(),[],remap[faces[use]].tolist())
    geo.update()
    for mat in materials:geo.materials.append(mat)
    uv=geo.uv_layers.new(name='UV0')
    uv.data.foreach_set('uv',np.ascontiguousarray(m['uv'].reshape(-1,3,2)[use],dtype='f').ravel())
    geo.polygons.foreach_set('material_index',np.ascontiguousarray(m['material'][use],dtype='i'))
    geo.polygons.foreach_set('use_smooth',np.ones(int(use.sum()),bool))
    geo.set_sharp_from_angle(angle=.74)
    weights=m['weight'][idx]
    for j,name in enumerate(names):
        w=weights[:,j];ids=np.flatnonzero(w>.00001)
        if not len(ids) or name not in rig.data.bones:continue
        vg=ob.vertex_groups.new(name=name)
        if w[ids].min()>.99999:vg.add(ids.tolist(),1.,'REPLACE')
        else:
            for i in ids:vg.add([int(i)],float(w[i]),'REPLACE')
    ob.parent=rig;ob.modifiers.new('Manny','ARMATURE').object=rig
