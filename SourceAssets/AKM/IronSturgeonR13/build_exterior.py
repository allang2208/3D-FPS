"""Fit the two cosmetic flank surfaces to the R11 master and R13 material charts."""
import json
import importlib.util
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"IronSturgeonR10"))
from finish_layout import NOSE, JOIN, SIDE
base=importlib.util.spec_from_file_location("red_ridge_r10_body",HERE.parent/"IronSturgeonR10/build_exterior.py")
body=importlib.util.module_from_spec(base)
base.loader.exec_module(body)
Slice, context, evaluated_cloud=body.Slice, body.context, body.evaluated_cloud


LOW,HIGH=.035,.962
PLATE_EDGE_X=[436,545,710,840,960,1070,1140,1190,1250,1270]
PLATE_EDGE_Y=[306,288,260,235,215,195,184,177,169,166]
LOWER_X=[950,985,1065,1140,1190,1250,1270]
LOWER_Y=[315,308,297,285,277,269,265]
FOLD_RING=((540,171),(1128,169),(885,213),(721,244),(592,242),(487,246))
FOLD_CENTRE=(771,194)


def ramp(a,b,x):
    f=np.clip((x-a)/(b-a),0.,1.)
    return f*f*(3-2*f)


def mix(a,b,f):
    return a+(b-a)*f


class Receiver:
    def __init__(self, objects):
        graph=evaluated_cloud(objects)
        near=Slice(graph,JOIN+.000002)
        following=Slice(graph,JOIN+.0014)
        self.lo=near.bottom
        self.h=near.top-near.bottom
        self.half=(near.right-near.left)*.5
        self.t=np.linspace(LOW,HIGH,8193)
        self.x={}
        self.slope={}
        for sign in (-1,1):
            edge=self.sample(near,sign,self.t)
            ahead=self.sample(following,sign,self.t)
            self.x[sign]=edge
            self.slope[sign]=np.clip((ahead-edge)/.001398,-.36,.36)

    def sample(self, section, sign, t):
        z=self.lo+self.h*t
        x=np.full(z.shape,-np.inf)
        for (xa,za),(xb,zb) in section.segments:
            if abs(zb-za)<1e-12:
                continue
            active=(z>=min(za,zb)) & (z<=max(za,zb))
            if active.any():
                x[active]=np.maximum(x[active],sign*(xa+(xb-xa)*(z[active]-za)/(zb-za)))
        if not np.isfinite(x).all():
            raise RuntimeError("The selected receiver flank is open within the review section")
        return x

    def outline_keys(self,tolerance=.000035):
        # Sample narrow bevels at the cut as well as the main envelope. Keeping
        # only a uniform stack of heights used to miss the lips around the twill.
        kept={0,len(self.t)-1}
        pending=[(0,len(self.t)-1)]
        while pending:
            a,b=pending.pop()
            if b-a<2:
                continue
            delta=np.zeros(b-a-1)
            for values in self.x.values():
                interp=np.linspace(values[a],values[b],b-a+1)[1:-1]
                delta=np.maximum(delta,np.abs(values[a+1:b]-interp))
            j=int(np.argmax(delta))
            if delta[j]>tolerance:
                k=a+1+j
                kept.add(k)
                pending.extend(((a,k),(k,b)))
        return self.t[sorted(kept)]


def tracing(y,t):
    joint=-.361+.046*t
    xp=436+106*t
    x=np.where(y<=joint,mix(42,xp,(y-NOSE)/(joint-NOSE)),
               mix(xp,1270,(y-joint)/(JOIN-joint)))
    py=307-135*t
    return x,py,y-joint


def fan(x,y,center,outline):
    peak=np.zeros(np.broadcast(x,y).shape)
    cx,cy=center
    for (ax,ay),(bx,by) in zip(outline,(*outline[1:],outline[0])):
        det=(by-cy)*(ax-cx)+(cx-bx)*(ay-cy)
        u=((by-cy)*(x-cx)+(cx-bx)*(y-cy))/det
        v=((cy-ay)*(x-cx)+(ax-cx)*(y-cy))/det
        peak=np.where((u>=0)&(v>=0)&(u+v<=1),1.-u-v,peak)
    return peak


def relief(y,t):
    x,py,q=tracing(y,t)
    # The graphite groove and its small clipped lower corner end BEFORE the
    # metal seat. This keeps three distinct contours at the junction.
    distance=np.abs(t-.466)
    groove=np.interp(distance,[0,.010,.017,.026,.036,.046,.055,1],
                     [.00082,.00082,.00113,.00119,.00104,.00022,0.,0.])
    corner=ramp(-1.25,1.25,x-(424+(py-251)*.76))*ramp(250.3,254,py)
    nose=-groove-.00105*corner-.00011*ramp(.50,.89,t)

    upper=np.interp(x,PLATE_EDGE_X,PLATE_EDGE_Y)-py
    lower=py-np.interp(x,LOWER_X,LOWER_Y)
    band=np.maximum(upper,lower)
    # A raised lacquer arris, recessed composite, and broad low-angle wine
    # facets. Normals on the surface carry the fine strands and lacquer grain.
    wine=-.00105+.00030*np.clip(upper/98.,0,1)
    wine+=.00189*fan(x,py,FOLD_CENTRE,FOLD_RING)
    lower_face=fan(x,py,(574,256),((487,246),(721,244),(436,306)))
    wine+=.00084*lower_face
    flank=mix(-.00126,wine,ramp(-1.4,1.5,band))
    flank+=.00030*(1-ramp(0,2.4,np.abs(band-1.25)))
    # Shared vertices form the diagonal copper fillet and its two dark returns.
    seat=np.interp(q,[-.0025,-.0018,-.00115,-.00054,-.00018,.00012,.00044,.00092,
                        .00123,.00150,.00183,.00218,.00260],
                       [0,-.00008,-.00055,-.00112,-.00120,-.00049,-.00025,-.00025,
                        -.00046,-.00092,-.00103,-.00050,0])
    return mix(nose,flank,ramp(-.0016,.0026,q))+seat


def rail_edges(obj,sign):
    # Reuse the cut edges that already seat the R11 sight shoulders.
    verts=obj.data.vertices
    side=14 if sign>0 else 0
    points=sorted((verts[i].co.y,abs(verts[i].co.x)) for i in range(side,len(verts),15))
    return np.transpose(points)


class Flank:
    def __init__(self,receiver,old,sign):
        self.ref=receiver
        self.sign=sign
        self.low=rail_edges(bpy.data.objects["Continuous undercut"],sign)
        self.high=rail_edges(bpy.data.objects["Continuous crown"],sign)
        front=Slice(evaluated_cloud([old]),NOSE+.000006)
        # The end bezel remains a separate editable part.
        ts=np.linspace(LOW+.00008,HIGH-.00008,601)
        self.start=(ts,receiver.sample(front,sign,ts))

    def side(self,y,t):
        ref=self.ref
        half=ref.half
        y=np.asarray(y)
        t=np.asarray(t)
        finish=half+relief(y,t)
        # Keep the broad bevels of the existing upper rail and lower skirt.
        lo=np.interp(y,*self.low)
        hi=np.interp(y,*self.high)
        base=mix(lo,finish,np.clip((t-LOW)/(.076-LOW),0,1))
        base=mix(base,hi,np.clip((t-.914)/(HIGH-.914),0,1))
        rear=np.interp(t,ref.t,ref.x[self.sign])
        slope=np.interp(t,ref.t,ref.slope[self.sign])
        # Match position at the interface and recover the local direction of
        # the existing receiver for the last portion of the transition.
        continuation=rear+slope*np.clip(y-JOIN,-.0045,0.)
        shoulder=mix(base,continuation,ramp(-.148,JOIN,y))
        # At the rail vertices the rail edge itself defines the common boundary.
        rail_weight=1-ramp(-.148,JOIN,y)
        shoulder=mix(shoulder,lo,rail_weight*(1-ramp(LOW,LOW+.015,t)))
        shoulder=mix(shoulder,hi,rail_weight*(1-ramp(0,.015,HIGH-t)))
        return mix(np.interp(t,*self.start),shoulder,ramp(NOSE,NOSE+.0037,y))

    def create(self,old):
        ref=self.ref
        extra=ref.outline_keys()
        levels=np.unique(np.round(np.r_[np.linspace(LOW,HIGH,32),
                       [.036,.057,.074,.076,.078,.408,.418,.429,.437,.444,.450,.456,.466,.476,.483,
                        .493,.505,.514,.521,.912,.914,.916,.945,.961,LOW,HIGH]],8))
        # Column coordinates follow the diagonal, so each of its narrow bands
        # gets geometry of its own, without overlay decals or coincident faces.
        joint=-.361+.046*levels
        columns=[np.full_like(levels,NOSE+d) for d in (0,.0011,.0037,.008)]
        columns += [mix(NOSE+.008,joint-.0025,f) for f in np.linspace(0,1,18)[1:-1]]
        columns += [joint+d for d in (-.0025,-.0018,-.00115,-.00054,-.00018,.00012,
                                       .00044,.00092,.00123,.00150,.00183,.00218,.00260)]
        columns += [mix(joint+.00260,-.151,f) for f in np.linspace(0,1,38)[1:]]
        for y in np.linspace(-.151,JOIN,22)[1:]:
            columns.append(np.full_like(levels,y))
        cols=np.array(columns)
        ts=np.broadcast_to(levels,cols.shape)
        seed=np.stack((cols,ref.h*ts),axis=2).reshape(-1,2).tolist()
        constraints=[]
        row_len=len(levels)
        for j in range(len(columns)):
            for k in range(row_len):
                i=j*row_len+k
                if k+1<row_len:
                    constraints.append((i,i+1))
                if j+1<len(columns):
                    constraints.append((i,i+row_len))
        def line(points):
            indices=[]
            for y,z in points:
                indices.append(len(seed))
                seed.append((float(y),float(z)))
            constraints.extend(zip(indices,indices[1:]))
        # Retain the full-resolution receiver contour only where it influences
        # the surface. The diagonal, the enamel lip and the design's facet fan
        # become actual edges rather than highlights traversing a regular grid.
        for y in np.linspace(-.146,JOIN,15):
            line((y,ref.h*t) for t in sorted(set(extra)|set(levels)))
        # Clip the reference polylines to the registered flank before projection.
        def art_line(path):
            for (x0,p0),(x1,p1) in zip(path,path[1:]):
                a,b=0.,1.
                if abs(p1-p0)>1.e-8:
                    limits=sorted(((307-135*LOW-p0)/(p1-p0),(307-135*HIGH-p0)/(p1-p0)))
                    a=max(a,limits[0]);b=min(b,limits[1])
                if b<=a or (p0==p1 and not LOW<=(307-p0)/135<=HIGH):
                    continue
                count=max(2,int(np.hypot(x1-x0,p1-p0)*(b-a)/13)+2)
                values=np.linspace(a,b,count)
                x=mix(x0,x1,values)
                t=(307-mix(p0,p1,values))/135
                d=-.361+.046*t
                xp=436+106*t
                y=np.where(x>xp,mix(d,JOIN,(x-xp)/(1270-xp)),mix(NOSE,d,(x-42)/(xp-42)))
                line(zip(y,ref.h*t))
        for offset in (-3,-1.4,0,1.25,3.):
            for xx,yy in ((PLATE_EDGE_X,PLATE_EDGE_Y),(LOWER_X,LOWER_Y)):
                art_line(list(zip(xx,np.array(yy)+offset)))
        for node in FOLD_RING:
            art_line([node,FOLD_CENTRE])
        art_line([*FOLD_RING,FOLD_RING[0]])
        for node in ((487,246),(721,244),(436,306)):
            art_line([node,(574,256)])
        art_line([(487,246),(721,244)])
        for offset in (-2.2,-1.25,0,1.25,2.2):
            art_line([(424+offset,251),(453+offset,289)])
        result=delaunay_2d_cdt(seed,constraints,[],0,0.00000025,False)
        yz=np.array(result[0])
        faces=np.asarray(result[2],dtype='int32')
        cols=yz[:,0];ts=np.clip(yz[:,1]/ref.h,LOW,HIGH)
        widths=self.side(cols,ts)
        points=np.stack((self.sign*widths,cols,ref.lo+ts*ref.h),axis=1)
        if self.sign<0:
            faces=faces[:,::-1]
        mesh=bpy.data.meshes.new(old.name+" R13")
        mesh.from_pydata(points.tolist(),[],faces.tolist())
        mesh.materials.append(old.data.materials[0])
        mesh.update()
        uv=mesh.uv_layers.new(name="ReferenceFinish")
        s=(cols-NOSE)/(JOIN-NOSE)
        layer=np.stack((mix(SIDE[0],SIDE[1],s),mix(SIDE[2],SIDE[3],ts)),axis=1)
        uv.data.foreach_set("uv",layer[faces].astype("float32").ravel())
        # Analytic surface normals remove dark zipper highlights from the long
        # lacquer planes and preserve the direction of each intentional bevel.
        dy=.000030
        dt=.00040
        hy=(self.side(cols+dy,ts)-self.side(cols-dy,ts))/(2*dy)
        ht=(self.side(cols,np.minimum(HIGH,ts+dt))-self.side(cols,np.maximum(LOW,ts-dt)))
        ht/=ref.h*(np.minimum(HIGH,ts+dt)-np.maximum(LOW,ts-dt))
        normals=np.stack((np.full_like(cols,self.sign),-hy,-ht),axis=1)
        normals/=np.linalg.norm(normals,axis=1)[:,None]
        mesh.polygons.foreach_set("use_smooth",np.ones(len(faces),dtype=bool))
        mesh.normals_split_custom_set_from_vertices(normals.tolist())
        old.data=mesh


def residual(objs,receiver):
    # Compare side surfaces and the rear envelope at corresponding heights.
    front=Slice(evaluated_cloud(objs),JOIN-.000020)
    rows={}
    for sign in (-1,1):
        t=np.linspace(.04,.956,1801)
        error=np.abs(receiver.sample(front,sign,t)-np.interp(t,receiver.t,receiver.x[sign]))
        rows["left" if sign>0 else "right"]={
            key:round(float(value/receiver.half/2*100),4) for key,value in
            (("median_pct_width",np.median(error)),("p95_pct_width",np.percentile(error,95)),
             ("peak_pct_width",np.max(error)))}
    return rows


def remove_cut_highlight(objects):
    # The old bisect filled each rear piece and smoothed its closing face into
    # the visible skin, tipping otherwise matching shading normals about 45°.
    # Retain the cap and its UV, but derive the side's longitudinal component
    # solely from its own exterior faces.
    corrected=0
    for obj in objects:
        mesh=obj.data
        seam={v.index for v in mesh.vertices if abs((obj.matrix_world@v.co).y-JOIN)<.000014}
        if not seam:
            continue
        axis=(obj.matrix_world.to_3x3().transposed()@Vector((0,1,0))).normalized()
        saved=[n.vector.copy() for n in mesh.corner_normals]
        average={}
        edge_faces=[]
        for face in mesh.polygons:
            touched=seam.intersection(face.vertices)
            if not touched or (len(touched)==len(face.vertices) and abs(face.normal.dot(axis))>.86):
                continue
            edge_faces.append(face.index)
            for v in touched:
                component,total=average.get(v,(0.,0.))
                average[v]=(component+face.area*face.normal.dot(axis),total+face.area)
        for index in edge_faces:
            for loop in mesh.polygons[index].loop_indices:
                vertex=mesh.loops[loop].vertex_index
                if vertex not in average:
                    continue
                n=saved[loop]
                transverse=n-axis*n.dot(axis)
                if transverse.length_squared<1.e-9:
                    continue
                weighted,area=average[vertex]
                longitudinal=np.clip(weighted/max(area,1.e-18),-.96,.96)
                saved[loop]=transverse.normalized()*float(np.sqrt(1-longitudinal**2))+axis*float(longitudinal)
                corrected+=1
        mesh.normals_split_custom_set(saved)
        mesh.update()
    return corrected


def author(source,dest):
    bpy.ops.wm.open_mainfile(filepath=str(source))
    parts=[o for o in bpy.context.scene.objects if o.type=="MESH" and not context(o)]
    back=[o for o in parts if o.users_collection[0].name[:2] in ("01","02","03","04","05")]
    receiver=Receiver(back)
    corrected=remove_cut_highlight(back)
    flanks=[bpy.data.objects["Inlaid longitudinal fascia "+side] for side in ("L","R")]
    pre=residual(flanks,receiver)
    for obj,sign in zip(flanks,(1,-1)):
        Flank(receiver,obj,sign).create(obj)
    post=residual(flanks,receiver)
    sys.path.insert(0,str(HERE))
    from receiver_uv import apply_receiver_uv
    apply_receiver_uv(parts)
    mat=bpy.data.materials["RR_HexReliefFinish"]
    for node in mat.node_tree.nodes:
        if node.type=="TEX_IMAGE" and node.image:
            path=dest/"Textures"/Path(bpy.path.abspath(node.image.filepath)).name
            replacement=bpy.data.images.load(str(path),check_existing=False)
            replacement.colorspace_settings.name=node.image.colorspace_settings.name
            node.image=replacement
            replacement.pack()
    stem="AKM_RedRidge_R13"
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active=flanks[0]
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(dest/(stem+"_Master.blend")),relative_remap=True)
    graph=bpy.context.evaluated_depsgraph_get()
    copies=[]
    for ob in parts:
        mesh=bpy.data.meshes.new_from_object(ob.evaluated_get(graph),preserve_all_data_layers=True,depsgraph=graph)
        cp=bpy.data.objects.new("Export "+ob.name,mesh)
        bpy.context.scene.collection.objects.link(cp)
        cp.matrix_world=ob.matrix_world.copy()
        copies.append(cp)
    for cp in copies:
        cp.select_set(True)
    merged=copies[0]
    bpy.context.view_layer.objects.active=merged
    bpy.ops.object.join()
    merged.name=merged.data.name="SM_AKM_RedRidge_Exterior"
    tri=merged.modifiers.new("Game triangles","TRIANGULATE")
    tri.keep_custom_normals=True
    bpy.ops.object.modifier_apply(modifier=tri.name)
    merged.data.validate(verbose=True,clean_customdata=False)
    merged.data.update()
    bpy.ops.export_scene.fbx(filepath=str(dest/(stem+"_Exterior.fbx")),use_selection=True,
        object_types={"MESH"},axis_forward="-Y",axis_up="Z",use_tspace=True,bake_anim=False,path_mode="RELATIVE")
    bpy.ops.export_scene.gltf(filepath=str(dest/(stem+"_Exterior.glb")),export_format="GLB",
        use_selection=True,export_tangents=True,export_animations=False,export_cameras=False,export_lights=False)
    record=dict(revision="R13_SeamFinish",source=source.as_posix(),fbx=stem+"_Exterior.fbx",
        editable_parts=len(parts),triangles=len(merged.data.polygons),material_slots=len(merged.data.materials),
        measurement="lateral surface gap at the receiver interface, expressed as percent of body width",
        samples_per_flank=1801,corrected_receiver_corner_normals=corrected,before=pre,after=post)
    marker=dest/"R13_SurfaceReady.json"
    temp=marker.with_suffix(".tmp")
    temp.write_text(json.dumps(record,indent=2)+"\n",encoding="utf8")
    temp.replace(marker)
    print("R13_SEAM",record,flush=True)


if __name__=="__main__":
    src,out=sys.argv[sys.argv.index("--")+1:]
    author(Path(src).resolve(),Path(out).resolve())
