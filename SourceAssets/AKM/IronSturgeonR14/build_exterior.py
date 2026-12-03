"""Extend the Red Ridge game prop and blend its rear trim into the stock silhouettes."""
import json
from pathlib import Path
import sys

import bpy
import bmesh
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from length_layout import EXTRA, RECEIVER_JOIN, long_y, longitudinal_scale
from stock_trim import add_stock_trim, _swatch


def coordinates(obj):
    matrix=np.asarray(obj.matrix_world)
    local=np.empty((len(obj.data.vertices),3),dtype=np.float32)
    obj.data.vertices.foreach_get("co",local.ravel())
    return local @ matrix[:3,:3].T + matrix[:3,3]


def reshape_front(obj):
    mesh=obj.data
    world=coordinates(obj)
    y=world[:,1].copy()
    scale=longitudinal_scale(y)
    transform=np.asarray(obj.matrix_world)
    linear=transform[:3,:3]
    # Preserve the custom R13 shading and the bevel at the receiver seam; only
    # tilt the normals on faces whose longitudinal surface gradient changes.
    normal=np.empty((len(mesh.loops),3),dtype=np.float32)
    mesh.corner_normals.foreach_get("vector",normal.ravel())
    corner=np.empty(len(mesh.loops),dtype=np.int32)
    mesh.loops.foreach_get("vertex_index",corner)
    world[:,1]=long_y(y)
    local=(world-transform[:3,3]) @ np.linalg.inv(linear).T
    mesh.vertices.foreach_set("co",local.astype("float32").ravel())
    mesh.update()
    affected=np.abs(scale[corner]-1)>1e-7
    if np.any(affected):
        adjusted=normal[affected] @ np.linalg.inv(linear)
        adjusted[:,1]/=scale[corner[affected]]
        adjusted=adjusted @ linear
        adjusted/=np.maximum(np.linalg.norm(adjusted,axis=1,keepdims=True),1e-12)
        normal[affected]=adjusted
        mesh.normals_split_custom_set(normal.tolist())


def crown_insert(source, crown, material):
    # After the visor moves, finish the small area where the R13 display donor
    # broke the old top line. Fit the graphite inlay to the local artwork only.
    y0,y1=source[:,1].min(),source[:,1].max()
    hit,point,_,_=crown.ray_cast(((source[:,0].min()+source[:,0].max())*.5,
                                  (y0+y1)*.5,1.),(0.,0.,-1.))
    if not hit:
        raise ValueError("Missing elongated upper skin below former visor")
    deck=point.z
    protrusion=source[source[:,2]>deck-.00035]
    if not len(protrusion):
        return []
    low,high=protrusion.min(axis=0),protrusion.max(axis=0)
    mid=(low[0]+high[0])*.5
    width=(high[0]-low[0])*.80
    rise=high[2]-deck
    skirt=deck-.15*rise
    stations=((low[1]-1.55*width,.66,.035),(low[1]-1.1*width,.93,.26),
              (low[1]-.25*width,1.,1.14),(high[1]+.25*width,1.,1.14),
              (high[1]+1.18*width,.90,.24),(high[1]+1.68*width,.59,.035))
    vertices=[]
    for y,f,h in stations:
        half=width*f
        height=deck+rise*h
        ring=[(-.76,height),(.76,height),(1.,.67*height+.33*skirt),(1.,skirt),
              (-1.,skirt),(-1.,.67*height+.33*skirt)]
        vertices.extend((mid+x*half,y,z) for x,z in ring)
    faces=[tuple(range(5,-1,-1))]
    for j in range(len(stations)-1):
        for k in range(6):
            a=j*6+k
            b=j*6+(k+1)%6
            faces.append((a,b,b+6,a+6))
    faces.append(tuple(range(len(vertices)-6,len(vertices))))
    mesh=bpy.data.meshes.new("Graphite crown inlay")
    mesh.from_pydata(vertices,[],faces)
    mesh.materials.append(material)
    mesh.update()
    uv=mesh.uv_layers.new(name="ReferenceFinish")
    for face in mesh.polygons:
        for loop in face.loop_indices:
            x,y,z=vertices[mesh.loops[loop].vertex_index]
            u=(y-stations[0][0])/(stations[-1][0]-stations[0][0])
            v=.5+.45*(x-mid)/width if abs(face.normal.z)>.5 else .12+.72*(z-skirt)/(rise*1.29)
            if abs(face.normal.y)>.9:
                u=.5+.45*(x-mid)/width
            uv.data[loop].uv=_swatch("graphite",.08+.84*u,np.clip(v,.02,.98))
    obj=bpy.data.objects.new("R14 | Graphite crown inlay",mesh)
    crown.users_collection[0].objects.link(obj)
    return [obj]


def assign_finish(mat, folder):
    for node in mat.node_tree.nodes:
        if node.type=="TEX_IMAGE" and node.image:
            previous=node.image
            name=Path(bpy.path.abspath(previous.filepath)).name
            replacement=bpy.data.images.load(str(folder/name),check_existing=False)
            replacement.colorspace_settings.name=previous.colorspace_settings.name
            replacement.pack()
            node.image=replacement


def give_flat_samples_tangents(mesh):
    # Older coats and end returns intentionally sample a line or single point
    # in a finish swatch. Keep that sample, giving only these triangles enough
    # UV area for the tangent normal map. UV corners are independent per face.
    uv=mesh.uv_layers.active
    texel=np.array((4096.,2048.))
    raw=np.empty((len(uv.data),2),dtype=np.float32)
    uv.data.foreach_get("uv",raw.ravel())
    tri=raw.reshape(-1,3,2).astype(float)*texel
    a=tri[:,1]-tri[:,0]
    b=tri[:,2]-tri[:,0]
    det=a[:,0]*b[:,1]-a[:,1]*b[:,0]
    lengths=np.linalg.norm(tri[:,[1,2,0]]-tri,axis=2)
    widest=np.argmax(lengths,axis=1)
    degenerate=np.flatnonzero(np.abs(det)<np.maximum(lengths.max(axis=1)*.003,.0001))
    for face in degenerate:
        i=int(widest[face])
        j,k=(i+1)%3,(i+2)%3
        center=tri[face].mean(axis=0)
        if lengths[face,i]<.75:
            tri[face]=center+np.array([[-.72,-.42],[.72,-.42],[0,.84]])
        else:
            u,v=(tri[face,j]-tri[face,i])/lengths[face,i]
            tri[face,k]+=(-1 if det[face]<0 else 1)*np.array([-v,u])*.90
            tri[face]+=center-tri[face].mean(axis=0)
    raw.reshape(-1,3,2)[degenerate]=(tri[degenerate]/texel).astype("float32")
    uv.data.foreach_set("uv",raw.ravel())
    mesh.update()
    return len(degenerate)


def remove_flat_export_slivers(mesh):
    # Old bevel intersections leave triangles thinner than the static-mesh
    # import precision. Keep all editable pieces and their original shape;
    # strip only these collapsed faces from the triangulated game copy.
    xyz=np.empty((len(mesh.vertices),3),dtype=np.float32)
    mesh.vertices.foreach_get("co",xyz.ravel())
    indices=np.empty(len(mesh.loops),dtype=np.int32)
    mesh.loops.foreach_get("vertex_index",indices)
    p=xyz[indices.reshape(-1,3)].astype(float)
    longest=np.linalg.norm(p[:,[1,2,0]]-p,axis=2).max(axis=1)
    area2=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)
    slivers=np.flatnonzero((area2<2.e-8)&(area2<3.5e-6*np.maximum(longest,1.e-12)))
    if not len(slivers):
        return 0
    normals=np.empty((len(mesh.loops),3),dtype=np.float32)
    mesh.corner_normals.foreach_get("vector",normals.ravel())
    name="R14 original corner"
    ids=mesh.attributes.new(name,"INT","CORNER")
    ids.data.foreach_set("value",np.arange(len(mesh.loops),dtype=np.int32))
    edit=bmesh.new()
    edit.from_mesh(mesh)
    edit.faces.ensure_lookup_table()
    bmesh.ops.delete(edit,geom=[edit.faces[int(i)] for i in slivers],context="FACES")
    edit.to_mesh(mesh)
    edit.free()
    ids=mesh.attributes[name]
    remaining=np.empty(len(mesh.loops),dtype=np.int32)
    ids.data.foreach_get("value",remaining)
    mesh.attributes.remove(ids)
    mesh.normals_split_custom_set(normals[remaining].tolist())
    mesh.update()
    return len(slivers)


def export_game(parts, dest, stem):
    bpy.ops.object.select_all(action="DESELECT")
    graph=bpy.context.evaluated_depsgraph_get()
    duplicates=[]
    for part in parts:
        mesh=bpy.data.meshes.new_from_object(part.evaluated_get(graph),preserve_all_data_layers=True,depsgraph=graph)
        obj=bpy.data.objects.new("Export "+part.name,mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.matrix_world=part.matrix_world.copy()
        duplicates.append(obj)
    for obj in duplicates:
        obj.select_set(True)
    body=duplicates[0]
    bpy.context.view_layer.objects.active=body
    bpy.ops.object.join()
    body.name=body.data.name="SM_AKM_RedRidge_Exterior"
    tri=body.modifiers.new("Game triangles","TRIANGULATE")
    tri.keep_custom_normals=True
    bpy.ops.object.modifier_apply(modifier=tri.name)
    body.data.validate(clean_customdata=False)
    body.data.update()
    collapsed=remove_flat_export_slivers(body.data)
    uv_repairs=give_flat_samples_tangents(body.data)
    bpy.ops.export_scene.fbx(filepath=str(dest/(stem+"_Exterior.fbx")),use_selection=True,
        object_types={"MESH"},axis_forward="-Y",axis_up="Z",mesh_smooth_type="FACE",
        use_tspace=True,bake_anim=False,path_mode="RELATIVE")
    bpy.ops.export_scene.gltf(filepath=str(dest/(stem+"_Exterior.glb")),export_format="GLB",
        use_selection=True,export_tangents=True,export_animations=False,export_cameras=False,export_lights=False)
    return len(body.data.polygons),len(body.data.materials),uv_repairs,collapsed


def author(source, dest):
    bpy.ops.wm.open_mainfile(filepath=str(source))
    parts=[obj for obj in bpy.context.scene.objects if obj.type=="MESH" and
           not any(c.name.startswith("90 ") for c in obj.users_collection)]
    fronts=[obj for obj in parts if any(c.name.startswith("12 ") for c in obj.users_collection)]
    start=min(coordinates(o)[:,1].min() for o in fronts)
    mat=bpy.data.materials["RR_HexReliefFinish"]
    for obj in fronts:
        reshape_front(obj)
    end=min(coordinates(o)[:,1].min() for o in fronts)
    visor=[o for o in parts if o.name.startswith("Front visor | ")]
    original_visor=np.vstack([coordinates(o) for o in visor])
    for obj in visor:
        obj.location.y-=EXTRA
    bpy.context.view_layer.update()

    donor=next(o for o in bpy.context.scene.objects if o.name.startswith("Existing project AKM"))
    native=coordinates(donor)
    footprint=(native[:,1]>=original_visor[:,1].min()) & (native[:,1]<=original_visor[:,1].max())
    footprint &= np.abs(native[:,0])<=np.max(np.abs(original_visor[:,0]))
    parts+=crown_insert(native[footprint],bpy.data.objects["Continuous crown"],mat)
    rod,stock=add_stock_trim(parts,mat)
    parts+=rod
    assign_finish(mat,dest/"Textures")
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active=rod[0]
    stem="AKM_RedRidge_R14"
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(dest/(stem+"_Master.blend")),relative_remap=True)
    triangles,slots,uv_repairs,collapsed=export_game(parts,dest,stem)
    record=dict(revision="R14_LongExterior",source=source.as_posix(),fbx=stem+"_Exterior.fbx",
                reference_span="from the inherited receiver joint to the foremost decorative cap",
                length_factor=float((RECEIVER_JOIN-end)/(RECEIVER_JOIN-start)),
                stock_trim=stock,triangles=triangles,material_slots=slots,editable_parts=len(parts),
                tangent_uv_repairs=uv_repairs,collapsed_export_faces=collapsed,
                texture_receipt=(dest/"long_finish_ready.json").as_posix())
    marker=dest/"R14_SurfaceReady.json"
    pending=marker.with_suffix(".tmp")
    pending.write_text(json.dumps(record,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    pending.replace(marker)
    print("RED_RIDGE_R14_READY",record,flush=True)


if __name__=="__main__":
    src,output=sys.argv[sys.argv.index("--")+1:]
    author(Path(src).resolve(),Path(output).resolve())
