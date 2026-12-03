"""Restore the reference sculpture on the R15 game prop and dress the stock collar."""
import importlib.util
import json
from pathlib import Path
import sys

import bpy

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from layered_body import restore_body


def sibling_module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    sys.path.insert(0,str(path.parent))
    spec.loader.exec_module(module)
    return module


R7=sibling_module("rr_reference_mesh",HERE.parent/"IronSturgeonR7/build_exterior.py")
R14=sibling_module("rr_extended_export",HERE.parent/"IronSturgeonR14/build_exterior.py")


def reference_material(directory):
    mat=R7.atlas_material(directory)
    mat.name="RR_ReferenceLayers"
    for node in mat.node_tree.nodes:
        if node.type=="TEX_IMAGE" and node.image is not None:
            node.image.pack()
    return mat


def dress_collar(collar, mat, anchors):
    # Rebuild the two vertical bands within the R15 ring, leaving the roof,
    # underside and stock seating plane at their original coordinates.
    old=collar.data
    original=old.materials[0]
    top=anchors["roof_height"]
    points=[v.co.copy() for v in old.vertices]
    rings=[points[i:i+14] for i in range(0,len(points),14)]
    start, end=rings[0][0].y,rings[-1][0].y
    new=[]
    coords=[]
    stages=(.13,.23,.39,.46,.78)
    finishes=("graphite","carbon","carbon","shadow","copper","wine","wine")
    for ring in rings:
        y=ring[0].y
        t=(y-start)/(end-start)
        depth=top-ring[7].z
        cut=.552-.15*t+.027*max(0.,1.-abs(t-.40)/.24)
        weight=min(1.,t/.15,(1-t)/.12)
        levels=(.13,.215,cut-.037,cut,cut+.029,cut+.048,.65,.78)
        relief=(0.,.0001,.00046,.00067,.00004,.00011,.00058,0.)
        def cheek(indices,sign):
            xs=[ring[i].x for i in indices]
            band=[]
            for drop,rise in zip(levels,relief):
                j=next((i for i in range(4) if drop<=stages[i+1]),3)
                f=(drop-stages[j])/(stages[j+1]-stages[j])
                x=xs[j]+f*(xs[j+1]-xs[j])+sign*rise*weight
                band.append((x,y,top-depth*drop))
            return band
        right=cheek((2,3,4,5,6),1)
        left=cheek((13,12,11,10,9),-1)
        new.append([tuple(ring[0]),tuple(ring[1]),*right,tuple(ring[7]),tuple(ring[8]),*reversed(left)])
    lanes=("graphite","graphite",*finishes,"satin","satin","satin",*reversed(finishes),"graphite")
    count=len(lanes)
    v=[point for r in new for point in r]
    faces=[]
    mats=[]
    swatch=R14._swatch
    def uv_at(finish,point,across):
        x,y,z=point
        along=(y-start)/(end-start)
        if finish=="carbon":
            # A real lateral tow sample matches the body. The service strip
            # uses a different projection and overstates the relief on a short cheek.
            px=1745+(y-start)*2760
            py=285+(top-z)*2760
            return px/2172.,1-(py-240.)/543.
        if finish=="wine":
            px=1208+(y-start)*2600
            py=426+(top-z)*1070
            return px/2172.,1-(py-240.)/543.
        if finish=="copper":
            return .39+.10*along,.158+.020*across
        return swatch("graphite" if finish=="graphite" else "satin",.08+.82*along,.13+.72*across)
    for i in range(len(new)-1):
        for k,lane in enumerate(lanes):
            j=(k+1)%count
            face=(i*count+k,i*count+j,(i+1)*count+j,(i+1)*count+k)
            faces.append(face)
            coords.append([uv_at(lane,v[vi],across) for vi,across in zip(face,(0,1,1,0))])
            mats.append(int(lane in ("carbon","wine","copper")))
    for off,rev in ((0,True),((len(new)-1)*count,False)):
        local=list(range(off,off+count))
        if rev: local.reverse()
        faces.append(local)
        coords.append([swatch("graphite",.5+v[vi][0]*20,.5+(v[vi][2]-top+.012)*24) for vi in local])
        mats.append(0)
    mesh=bpy.data.meshes.new("Inline collar | woven lip and folded garnish")
    mesh.from_pydata(v,[],faces)
    mesh.materials.append(original)
    mesh.materials.append(mat)
    mesh.update()
    uv=mesh.uv_layers.new(name="ReferenceFinish")
    for f,which,xy in zip(mesh.polygons,mats,coords,strict=True):
        f.material_index=which
        for j,pair in zip(f.loop_indices,xy,strict=True):
            uv.data[j].uv=pair
    collar.data=mesh
    return [collar.name]


def author(art_root):
    current=art_root/"R15_InlineMounts"
    source=current/"AKM_RedRidge_R15_Master.blend"
    early=art_root/"R7_Model02/AKM_RedRidge_R7_Master.blend"
    output=art_root/"R16_LayeredReturn"
    inherited=json.loads((current/"R15_SurfaceReady.json").read_text(encoding="utf8"))
    bpy.ops.wm.open_mainfile(filepath=str(source))
    parts=[o for o in bpy.context.scene.objects if o.type=="MESH" and
           not any(c.name.startswith("90 ") for c in o.users_collection)]
    graphite=bpy.data.materials["RR_HexReliefFinish"]
    layers=reference_material(output/"Textures")
    parts,sculpt=restore_body(parts,early,layers,graphite)
    collar=bpy.data.objects[inherited["source_parts"]["collar"]]
    cheeks=dress_collar(collar,layers,inherited["donor_landmarks"])
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active=collar
    bpy.context.preferences.filepaths.save_version=0
    stem="AKM_RedRidge_R16"
    bpy.ops.wm.save_as_mainfile(filepath=str(output/(stem+"_Master.blend")),relative_remap=True)
    triangles,slots,uv_repairs,slivers=R14.export_game(parts,output,stem)
    nu=output/(stem+"_Exterior.glb")
    record=dict(revision="R16_LayeredReturn",source=source.as_posix(),early_master=early.as_posix(),
                fbx=stem+"_Exterior.fbx",glb=nu.name,material_slots=slots,
                materials=[graphite.name,layers.name],triangles=triangles,editable_parts=len(parts),
                sculpt=sculpt,collar_cheeks=cheeks,
                texture_receipt=(output/"reference_surface_ready.json").as_posix(),
                collapsed_export_faces=slivers,tangent_uv_repairs=uv_repairs)
    for key in ("forward_length_factor","donor_landmarks","sockets","sockets_mesh_local_cm"):
        record[key]=inherited[key]
    ready=output/"R16_SurfaceReady.json"
    pending=ready.with_suffix(".tmp")
    pending.write_text(json.dumps(record,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    pending.replace(ready)
    print(f"R16_EXPORT parts={len(parts)} layers={len(sculpt['illustration_objects'])} "
          f"triangles={triangles} slots={slots}",flush=True)


if __name__=="__main__":
    author(Path(sys.argv[sys.argv.index("--")+1]).resolve())
