"""Adjust the proportions of the Red Ridge cosmetic while keeping its layered side artwork."""
import importlib.util
import json
from pathlib import Path
import sys

import bpy
import numpy as np

HERE=Path(__file__).resolve().parent
AKM=HERE.parent
sys.path.insert(0,str(AKM/"IronSturgeonR14"))
from length_layout import RECEIVER_JOIN, long_y
from stock_trim import _swatch


def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    result=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


exporter=module("rr14_game_export",AKM/"IronSturgeonR14/build_exterior.py")
chart=module("rr_front_chart",AKM/"IronSturgeonR10/finish_layout.py")
SPAN_GAIN=.05
CAP="Blunt graphite face and rolled bezel"
FLANKS=("Inlaid longitudinal fascia L","Inlaid longitudinal fascia R")
SKINS=(*FLANKS,"Continuous crown","Continuous undercut")


def loop_normals(mesh):
    values=np.empty((len(mesh.loops),3),np.float32)
    mesh.corner_normals.foreach_get("vector",values.ravel())
    return values


def coords(mesh):
    values=np.empty((len(mesh.vertices),3),np.float32)
    mesh.vertices.foreach_get("co",values.ravel())
    return values.astype(float)


class Front:
    def __init__(self,parts,prior):
        self.joint=prior["sculpt"]["graphite_lead_joint_y"]
        self.low=coords(parts["Continuous undercut"].data)[:,2].min()
        self.high=coords(parts["Continuous crown"].data)[:,2].max()
        self.tip=coords(parts[CAP].data)[:,1].min()
        self.delta=(RECEIVER_JOIN-self.tip)*SPAN_GAIN
        # Use the same graphite-chart densities on both sides of the extrusion.
        self.chart_source=np.linspace(chart.NOSE-.01,chart.JOIN+.01,8193)
        self.chart_physical=long_y(self.chart_source)

    def rake(self,z):
        return .020*((z-self.low)/(self.high-self.low)-.5)

    def warp_lip(self,obj):
        mesh=obj.data
        p=coords(mesh)
        transition=.064
        if p[:,1].min()>=self.joint+transition:
            return
        y=p[:,1].copy()
        k=self.rake(p[:,2])
        f=np.clip((y-self.joint)/transition,0.,1.)
        weight=1.-f*f*(3.-2.*f)
        slope=-6.*f*(1.-f)/transition
        normals=loop_normals(mesh)
        ids=np.empty(len(mesh.loops),dtype=np.int32)
        mesh.loops.foreach_get("vertex_index",ids)
        p[:,1]+=weight*k
        mesh.vertices.foreach_set("co",p.astype("float32").ravel())
        mesh.update()
        normals[:,1]/=(1.+slope[ids]*k[ids])
        normals[:,2]-=normals[:,1]*weight[ids]*(.020/(self.high-self.low))
        normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1.e-12)
        mesh.normals_split_custom_set(normals.tolist())
        mesh.update()

    def graphite_uv(self,uv,offset):
        left,right=chart.SIDE[:2]  # Side and crown share the same U projection.
        old_y=chart.NOSE+(uv[0]-left)*(chart.JOIN-chart.NOSE)/(right-left)
        unfolded=np.interp(float(long_y(old_y))+offset,self.chart_physical,self.chart_source)
        return (left+(right-left)*(unfolded-chart.NOSE)/(chart.JOIN-chart.NOSE),uv[1])

    def extend_skin(self,obj):
        # Extend the real cut edges. The seam at the front of the added area
        # shares vertices with the R16 cap and continues its existing UVs.
        old=obj.data
        p=coords(old)
        aft=p[:,1].max()
        moved=p.copy()
        moved[:,1]-=self.delta
        vert=moved.tolist()
        faces=[]; uvsets=[]; ns=[]; smooth=[]
        normal=loop_normals(old)
        uv=old.uv_layers.active
        ends={}
        for face in old.polygons:
            loops=list(face.loop_indices)
            keys=list(face.vertices)
            faces.append(keys)
            uvsets.append([tuple(uv.data[h].uv) for h in loops])
            ns.append(normal[loops].tolist())
            smooth.append(face.use_smooth)
            for i,k in enumerate(keys):
                j=(i+1)%len(keys);m=keys[j]
                if abs(p[k,1]-aft)>2e-6 or abs(p[m,1]-aft)>2e-6:
                    continue
                pair=tuple(sorted((k,m)))
                if pair in ends:
                    ends[pair]=None
                else:
                    ends[pair]=(k,m,loops[i],loops[j],face.use_smooth)
        edges=[edge for edge in ends.values() if edge is not None]
        if not edges:
            raise ValueError(f"No terminal art edge on {obj.name}")
        distances=self.delta+self.rake(p[:,2])
        rows=[0.,.25,.50,.75,1.]
        indices={(0,k):k for edge in edges for k in edge[:2]}
        for index in {k for edge in edges for k in edge[:2]}:
            for row,f in enumerate(rows[1:],1):
                x,y,z=moved[index]
                indices[row,index]=len(vert)
                vert.append((x,y+f*distances[index],z))
        for a,b,la,lb,soft in edges:
            for j in range(len(rows)-1):
                pairs=((j,b,lb),(j,a,la),(j+1,a,la),(j+1,b,lb))
                faces.append([indices[row,k] for row,k,_ in pairs])
                uvsets.append([self.graphite_uv(uv.data[loop].uv,rows[row]*distances[k])
                               for row,k,loop in pairs])
                side_norm=[]
                for row,k,loop in pairs:
                    n=normal[loop].copy()
                    n[1]*=1-rows[row]
                    n/=max(1e-9,np.linalg.norm(n))
                    side_norm.append(n.tolist())
                ns.append(side_norm)
                smooth.append(soft)
        mesh=bpy.data.meshes.new(old.name+" R17")
        mesh.from_pydata(vert,[],faces)
        for mat in old.materials:
            mesh.materials.append(mat)
        mesh.update()
        layer=mesh.uv_layers.new(name=uv.name)
        for face,cu,soft in zip(mesh.polygons,uvsets,smooth,strict=True):
            face.use_smooth=soft
            for i,xy in zip(face.loop_indices,cu,strict=True):
                layer.data[i].uv=xy
        mesh.normals_split_custom_set([n for normals in ns for n in normals])
        mesh.update()
        obj.data=mesh

    def finish_seam(self,band):
        # Retain the captured R16 front and back edge profiles. Only a narrow
        # central chamfer of the oblique gasket picks up the red-copper accent.
        self.warp_lip(band)
        mesh=band.data
        layers=mesh.uv_layers.active
        rings=10
        count=len(mesh.vertices)//rings
        for poly in mesh.polygons:
            j,k=divmod(poly.index,count)
            if j!=4:
                continue
            n=poly.normal
            if abs(n.x)<.50:
                continue
            for loop in poly.loop_indices:
                local=mesh.loops[loop].vertex_index
                ring,angle=divmod(local,count)
                layers.data[loop].uv=_swatch("copper",.22+.55*angle/count,
                                             .27+.40*(ring-j))
        mesh.update()


def author(art):
    old=art/"R16_LayeredReturn"
    master=old/"AKM_RedRidge_R16_Master.blend"
    prior=json.loads((old/"R16_SurfaceReady.json").read_text(encoding="utf8"))
    dest=art/"R17_ReferenceFinishInline"
    dest.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(master))
    parts={o.name:o for o in bpy.context.scene.objects if o.type=="MESH" and
           not any(c.name.startswith("90 ") for c in o.users_collection)}
    front=Front(parts,prior)
    for name in SKINS:
        front.extend_skin(parts[name])
    # Both the visor and its fitted foot move with the nose without scaling.
    for obj in parts.values():
        if obj.name==CAP or obj.name.startswith("Front visor | "):
            obj.location.y-=front.delta
    band=parts[prior["sculpt"]["binding"]]
    front.finish_seam(band)
    for name in prior["sculpt"]["illustration_objects"]:
        front.warp_lip(parts[name])
    bpy.context.view_layer.update()
    stem="AKM_RedRidge_R17"
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active=band
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(dest/(stem+"_Master.blend")),relative_remap=True)
    triangles,slots,repairs,slivers=exporter.export_game(list(parts.values()),dest,stem)
    sockets={k:list(v) for k,v in prior["sockets_mesh_local_cm"].items()}
    landmarks=dict(prior["donor_landmarks"])
    end=exporter.coordinates(parts[CAP])
    front_face=end[np.abs(end[:,1]-end[:,1].min())<1.e-6]
    tip=(front_face.min(axis=0)+front_face.max(axis=0))*.5
    landmarks["muzzle_cap_center"]=tip.tolist()
    # Use the converter's same graphics frame as the three original sockets.
    tx,ty,tz=map(float,tip)
    sockets["RR_VisualMuzzleSeat"]=[100*(.985*tx+.0008),-100*(.985*ty-.066),100*(.985*tz+.014)]
    gain=float((RECEIVER_JOIN-ty)/(RECEIVER_JOIN-front.tip))
    record=dict(revision="R17_ReferenceFinishInline",source=master.as_posix(),fbx=stem+"_Exterior.fbx",
                glb=stem+"_Exterior.glb",reference_parts=prior["sculpt"]["illustration_objects"],
                forward_length_factor=prior["forward_length_factor"]*gain,
                relative_to_R16=gain,measurement="receiver-body artwork junction to the foremost cap",
                donor_landmarks=landmarks,sockets=prior["sockets"],sockets_mesh_local_cm=sockets,
                triangles=triangles,material_slots=slots,editable_parts=len(parts),
                tangent_uv_repairs=repairs,collapsed_export_faces=slivers)
    stamp=dest/"R17_SurfaceReady.json"
    tmp=stamp.with_suffix(".tmp")
    tmp.write_text(json.dumps(record,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    tmp.replace(stamp)
    print(f"R17_LONG_FRONT_READY ratio={gain:.6f} parts={len(parts)} slots={slots} triangles={triangles}")


if __name__=="__main__":
    author(Path(sys.argv[sys.argv.index("--")+1]).resolve())
