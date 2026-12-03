"""R8 game cosmetic. Run in Blender background with -- <art output directory>."""
import importlib.util
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("red_ridge_r7_geo", HERE.parent/"IronSturgeonR7"/"build_exterior.py")
previous = importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)

# Author coordinates of the existing game prop. All additions are blind decorative skins.
CUT = -.2440
LANES = {"steel":(.02,.09), "silver":(.11,.17), "copper":(.19,.25),
         "lacquer":(.27,.35), "weave":(.37,.48)}


def smoothstep(a,b,x):
    t=min(1.,max(0.,(x-a)/(b-a)))
    return t*t*(3-2*t)


def clip_horiz(points,z,above):
    """Clip a convex, decorative badge outline in its own plane."""
    result=[]
    for a,b in zip(points[-1:]+points[:-1],points):
        side_a=(a[1]-z)*(1 if above else -1)
        side_b=(b[1]-z)*(1 if above else -1)
        if (side_a<0)!=(side_b<0):
            f=side_a/(side_a-side_b)
            result.append((a[0]+(b[0]-a[0])*f,z))
        if side_b>=0:
            result.append(b)
    return result


def patch_uv(p,n,lane):
    lo,hi=LANES[lane]
    x,y,z=p
    if abs(n.y)>.80:
        u=.48+1.48*x
        t=(z+.013)/.125
    elif abs(n.z)>.58:
        u=(y+.54)*1.43
        t=.50+x/.080
    else:
        u=(y+.54)*1.43
        t=(z+.010)/.125
    return (u,lo+(hi-lo)*max(.025,min(.975,t)))


def clean_normals(mesh):
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


class Body:
    def __init__(self,mat):
        self.mat=mat
        self.parts=[]
        self.ribs=previous.group("07 Hexagonal forebody")
        self.badges=previous.group("08 Inlaid hexagonal facets")
        self.sights=previous.group("09 Iron sight exterior finish")
        self.relief={}

    def rear(self):
        geometry=previous.Exterior(self.mat)
        geometry.sculpt()
        for obj in geometry.parts:
            mesh=obj.data
            yy=[v.co.y for v in mesh.vertices]
            if max(yy)<=CUT:
                bpy.data.objects.remove(obj,do_unlink=True)
                continue
            if min(yy)<CUT:
                bm=bmesh.new()
                bm.from_mesh(mesh)
                hit=bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                    dist=1e-7,plane_co=(0,CUT,0),plane_no=(0,1,0),clear_inner=True)
                rim=[e for e in hit["geom_cut"] if isinstance(e,bmesh.types.BMEdge) and e.is_valid and e.is_boundary]
                if rim:
                    caps=bmesh.ops.holes_fill(bm,edges=rim,sides=0)["faces"]
                    uv_layer=bm.loops.layers.uv.active
                    for face in caps:
                        for loop in face.loops:
                            loop[uv_layer].uv=(.10,.21)
                bm.to_mesh(mesh)
                bm.free()
            # The open crown relief reveals the game's existing rear sight at the top.
            # Cosmetic lower flanks and the painted arch retain their approved positions.
            for v in mesh.vertices:
                p=v.co
                pocket=smoothstep(-.203,-.176,p.y)*(1-smoothstep(-.110,-.086,p.y))
                p.z-=.0138*pocket*smoothstep(.054,.082,p.z)
            for loop in mesh.uv_layers.active.data:
                loop.uv.y=.5+.5*loop.uv.y
            mesh.update()
            self.parts.append(obj)
            if "scute" in obj.users_collection[0].name.lower():
                self.relief[obj]=.00070
            elif "fold" in obj.name.lower() or "underleaf" in obj.name.lower():
                self.relief[obj]=.00045

    def mesh(self,name,collection,verts,faces,lanes,bevel=0.,depth=0.,soft=False):
        data=bpy.data.meshes.new(name)
        data.from_pydata(verts,[],faces)
        data.update()
        finish_for={tuple(sorted(face)):lane for face,lane in zip(faces,lanes)}
        clean_normals(data)
        data.materials.append(self.mat)
        uv=data.uv_layers.new(name="ReferenceFinish")
        for face in data.polygons:
            lane=finish_for[tuple(sorted(face.vertices))]
            for loop_index in face.loop_indices:
                co=data.vertices[data.loops[loop_index].vertex_index].co
                uv.data[loop_index].uv=patch_uv(co,face.normal,lane)
            face.use_smooth=soft and len(face.vertices)==4
        obj=bpy.data.objects.new(name,data)
        collection.objects.link(obj)
        if bevel:
            edge=obj.modifiers.new("Polished arris","BEVEL")
            edge.width=bevel
            edge.segments=3
            edge.limit_method="ANGLE"
            edge.angle_limit=math.radians(16)
            edge.harden_normals=True
            norm=obj.modifiers.new("Facet normals","WEIGHTED_NORMAL")
            norm.keep_sharp=True
        self.parts.append(obj)
        if depth:
            self.relief[obj]=depth
        return obj

    def prism(self,name,ends,w,high,low,body="steel",cap="steel",liner=False):
        # Six dominant longitudinal faces. Flat end planes and small perimeter bevels
        # give each collar its own blunt front and a clear shadow against its neighbour.
        ya,yb=ends
        section=[(-.68,1),(.68,1),(1,.80),(1,0),(-1,0),(-1,.80)]
        cross=[]
        wall=["weave","weave","steel","lacquer","steel","weave"] if body=="steel" and not liner else [body]*6
        rings=[(0,.88),(.026,.965),(.070,1),(.24,1),(.46,1),(.66,1),(.87,1),(.948,1),(.985,.963),(1,.88)]
        perim=[]
        face_lanes=[]
        for i,(a,b) in enumerate(zip(section,section[1:]+section[:1])):
            for j in range(4):
                f=j/4
                perim.append((a[0]+f*(b[0]-a[0]),a[1]+f*(b[1]-a[1])))
                face_lanes.append(wall[i])
        for f,scale in rings:
            zbot=low[0]+(low[1]-low[0])*f
            ztop=high[0]+(high[1]-high[0])*f
            mid=(ztop+zbot)*.5
            y=ya+(yb-ya)*f
            half=w[0]+(w[1]-w[0])*f
            cross.extend((sx*half*scale,y,mid+(sz-.5)*(ztop-zbot)*scale) for sx,sz in perim)
        count=len(perim)
        faces=[tuple(range(count))]
        lanes=[cap]
        for r in range(len(rings)-1):
            for k in range(count):
                i=r*count+k
                j=r*count+(k+1)%count
                faces.append((i,j,j+count,i+count))
                lane=face_lanes[k]
                if r in (0,len(rings)-2) and not liner: lane="steel"
                lanes.append(lane)
        faces.append(tuple(range(len(cross)-count,len(cross))))
        lanes.append(cap)
        return self.mesh(name,self.ribs,cross,faces,lanes,.00034 if not liner else .00016)

    def plaque(self,name,outline,sign,base,thick,face,rim,group=None,relief=0.,hump=0.,cuts=2):
        # The stepped edge has a concentric polished reveal. The face is a subdivided
        # convex fan with common perimeter vertices so that displacement stays continuous.
        if not group: group=self.badges
        cy=sum(p[0] for p in outline)/len(outline)
        cz=sum(p[1] for p in outline)/len(outline)
        perim=[]
        for a,b in zip(outline,outline[1:]+outline[:1]):
            count=max(1,math.ceil(math.dist(a,b)/(.006 if relief else .020)))
            for i in range(count):
                f=i/count
                perim.append((a[0]*(1-f)+b[0]*f,a[1]*(1-f)+b[1]*f))
        n=len(perim)
        st=[(.975,.0),(1,.25),(.992,.60),(.946,.945),(.91,1)]
        st.extend((.91*(1-j/(cuts+1)),1) for j in range(1,cuts+1))
        verts=[]
        for scale,raised in st:
            for y,z in perim:
                yy=cy+(y-cy)*scale; zz=cz+(z-cz)*scale
                x=base(yy) if callable(base) else base
                x+=thick*raised+hump*(1-scale*scale)*raised
                verts.append((x*sign,yy,zz))
        # Fan the back instead of feeding a collinear multi-corner ring to the bevel tool.
        faces=[];lanes=[]
        for row in range(len(st)-1):
            for k in range(n):
                i=row*n+k;j=row*n+(k+1)%n
                faces.append((i,j,j+n,i+n));lanes.append(rim if row<3 else face)
        center=len(verts)
        base_x=base(cy) if callable(base) else base
        verts.extend(((sign*(base_x+thick+hump),cy,cz),(sign*base_x,cy,cz)))
        for k in range(n):
            faces.append(((len(st)-1)*n+k,(len(st)-1)*n+(k+1)%n,center))
            lanes.append(face)
            faces.append((k,(k+1)%n,center+1));lanes.append(rim)
        obj=self.mesh(name,group,verts,faces,lanes,0,relief,False)
        # Share the shading normal across the curved inner skin. The stepped
        # perimeter keeps its hard planes without exposing the fan triangulation.
        for polygon in obj.data.polygons:
            polygon.use_smooth=all(3*n<=index<=center for index in polygon.vertices)
        return obj

    def blocks(self):
        segments=[(-.517,-.434,.0214,.0226,.0585,.0751,.0027,.0020),
                  (-.432,-.345,.0227,.0244,.0751,.0828,.0020,.0013),
                  (-.343,-.241,.0244,.0260,.0828,.0880,.0013,.0001)]
        for i,(ya,yb,wa,wb,ha,hb,la,lb) in enumerate(segments):
            self.prism(f"Faceted collar {i+1}",(ya,yb),(wa,wb),(ha,hb),(la,lb))
            if i:
                self.prism(f"Recessed copper reveal {i}",(ya-.0033,ya+.0008),
                           (wa*.952,wa*.952),(ha-.0015,ha-.0015),
                           (la+.0015,la+.0015),"copper","steel",True)
            length=yb-ya
            top=(ha+hb)*.5
            bottom=(la+lb)*.5
            h=(top-bottom)*.875
            dz=(top+bottom)*.5
            oy=ya+.070*length
            ey=yb-.055*length
            mid=(oy+ey)*.5
            # Six-sided SHORT shields with prominent vertical front/rear faces.
            # The hexagon has its vertices at the top and bottom, never at the muzzle.
            pts=[(oy,dz-h*.26),(oy,dz+h*.26),(mid-.035*length,dz+h*.50),
                 (ey,dz+h*.26),(ey,dz-h*.26),(mid+.035*length,dz-h*.50)]
            def shell_at(y):
                return wa+(wb-wa)*(y-ya)/length
            inside=[(mid+(y-mid)*.944,dz+(z-dz)*.934) for y,z in pts]
            seam=dz-.12*h
            for sign,hand in ((1,"L"),(-1,"R")):
                self.plaque(f"Hex {i+1} dark chamfer {hand}",pts,sign,shell_at,.00230,"steel","steel",hump=.00013)
                # Crown and lower lacquer stay broad. The copper is a recessed break,
                # not a directional slash. Both halves exactly follow the hex surround.
                self.plaque(f"Hex {i+1} copper seam {hand}",inside,sign,
                            lambda y:shell_at(y)+.0018,.00115,"copper","steel")
                for title,polygon,lane in (
                    ("woven crown",clip_horiz(inside,seam+.00080,True),"weave"),
                    ("enamel lower facet",clip_horiz(inside,seam-.00065,False),"lacquer")):
                    self.plaque(f"Hex {i+1} {title} {hand}",polygon,sign,
                                lambda y:shell_at(y)+.0029,.00110,lane,lane,
                                relief=.00074 if lane=="weave" else .00045,hump=.00048,cuts=7)
        # Dark step at the transition to the curved rear body; no exposed square cut.
        self.prism("Rear transition welt",(-.2455,-.2388),(.0260,.0251),
                   (.0876,.0857),(.0001,.0001),"steel","steel",True)

    def sight_frame(self,name,hand,sign,outer,inner):
        # The dark cheek frames the donor's open silhouette. Metal along the open
        # inner edge and a narrow outer bevel stay visible when seen at a grazing angle.
        cy=sum(y for y,z in outer)/len(outer)
        cz=sum(z for y,z in outer)/len(outer)
        def around(poly,offset,scale):
            return [(sign*offset,cy+(y-cy)*scale,cz+(z-cz)*scale) for y,z in poly]
        rings=[around(outer,.0096,.975),around(outer,.0105,1.),around(outer,.0117,.970),
               around(inner,.0117,1.065),around(inner,.0106,1.),around(inner,.0096,1.)]
        verts=[p for ring in rings for p in ring]
        faces=[];lanes=[]
        n=len(outer)
        for i,lane in enumerate(("steel","silver","steel","silver","steel","steel")):
            j=(i+1)%len(rings)
            for k in range(n):
                h=(k+1)%n
                faces.append((i*n+k,i*n+h,j*n+h,j*n+k))
                lanes.append(lane)
        self.mesh(name+" "+hand,self.sights,verts,faces,lanes,.00017)

    def sight_trim(self):
        # Position the matching embossed cheeks against the existing donor art; the
        # exposed crest, post and notch continue to belong to the game's original mesh.
        for hand,sgn in (("L",1),("R",-1)):
            front=[(-.5090,.0596),(-.5088,.0660),(-.5053,.0790),(-.5018,.0821),
                   (-.4980,.0798),(-.4816,.0617),(-.4825,.0593)]
            aperture=[(-.5028,.0645),(-.5027,.0657),(-.5020,.0700),(-.5009,.0714),
                      (-.4996,.0706),(-.4916,.0648),(-.4929,.0642)]
            self.sight_frame("Front sight | open graphite surround",hand,sgn,front,aperture)
            self.plaque("Front sight | raised outer ridge "+hand,
                        [(-.5073,.0643),(-.5050,.0754),(-.5035,.0768),
                         (-.5032,.0741),(-.5059,.0640)],sgn,.0117,.00060,
                        "steel","silver",self.sights)
            self.plaque("Front sight | wine enamel inlay "+hand,
                        [(-.5002,.0764),(-.4992,.0765),(-.4871,.0642),(-.4890,.0649)],
                        sgn,.01168,.00040,"lacquer","steel",self.sights)
            rear=[(-.180,.0740),(-.175,.0804),(-.167,.0845),(-.128,.0839),
                  (-.115,.0820),(-.110,.0791),(-.113,.0741),(-.157,.0712)]
            self.plaque("Rear sight | scalloped flank "+hand,rear,sgn,.0154,.00275,
                        "steel","silver",self.sights,hump=.00034)
            self.plaque("Rear sight | slim raised spine "+hand,
                        [(-.172,.0781),(-.167,.0819),(-.133,.0815),(-.121,.0798),
                         (-.123,.0789),(-.159,.0799)],sgn,.0183,.00075,"steel","silver",self.sights)
            self.plaque("Rear sight | oxblood line "+hand,
                        [(-.164,.0754),(-.160,.0767),(-.132,.0767),(-.129,.0753)],
                        sgn,.01838,.00048,"lacquer","steel",self.sights)


def bake_height_geometry(body,height_path):
    image=bpy.data.images.load(str(height_path),check_existing=True)
    image.colorspace_settings.name="Non-Color"
    width,height=image.size
    rgba=np.empty(width*height*4,dtype=np.float32)
    image.pixels.foreach_get(rgba)
    pixels=rgba.reshape((height,width,4))[:,:,0].copy()
    del rgba
    # A separate image datablock travels with the editable source and can be revised.
    image.use_fake_user=True
    for obj,strength in body.relief.items():
        mesh=obj.data
        bm=bmesh.new()
        bm.from_mesh(mesh)
        # The production capture also sees lifted edges. Increase sampling on the
        # wide inner patches, without subdividing the tiny polished rolls repeatedly.
        large=[e for e in bm.edges if e.calc_length()>.0050]
        if large:
            bmesh.ops.subdivide_edges(bm,edges=large,cuts=1,use_grid_fill=True)
        bm.to_mesh(mesh);bm.free();mesh.update()
        uv=mesh.uv_layers.active.data
        n=len(mesh.vertices)
        sums=np.zeros(n);weights=np.zeros(n);pinned=np.zeros(n,dtype=bool)
        first=np.full((n,2),np.nan)
        for face in mesh.polygons:
            # Move outer skins and broad crown faces. Keep hard returns, artwork seams
            # and trim boundaries fixed so the ambient gaps survive the relief pass.
            for j in face.loop_indices:
                vi=mesh.loops[j].vertex_index
                u,v=uv[j].uv
                if np.isnan(first[vi,0]):first[vi]=(u,v)
                elif abs(first[vi,0]-u)+abs(first[vi,1]-v)>.008:pinned[vi]=True
                px=max(0,min(width-1.001,u*width-.5));py=max(0,min(height-1.001,v*height-.5))
                ix,iy=int(px),int(py);fx,fy=px-ix,py-iy
                a=pixels[iy,ix]*(1-fx)+pixels[iy,ix+1]*fx
                b=pixels[iy+1,ix]*(1-fx)+pixels[iy+1,ix+1]*fx
                w=max(.000000001,face.area)
                sums[vi]+=((a*(1-fy)+b*fy)-.5)*2*w
                weights[vi]+=w
        values=np.clip(sums/np.maximum(weights,1e-12),-1,1)
        vg=obj.vertex_groups.new(name="Relief | continuous skin")
        for vert in mesh.vertices:
            can_move=vert.co.y>CUT+.001 or obj.users_collection[0]==body.badges
            if can_move and not pinned[vert.index]:
                vg.add([vert.index],1.,"REPLACE")
        # Shape key records the actual sampled coordinates, visible in source and
        # applied by the evaluated mesh used in both game exports.
        obj.shape_key_add(name="Undisplaced skin",from_mix=False)
        key=obj.shape_key_add(name="Engraved relief | height16",from_mix=False)
        for vert in mesh.vertices:
            if any(gr.group==vg.index for gr in vert.groups):
                delta=float(values[vert.index])*strength
                key.data[vert.index].co=vert.co+vert.normal*delta
        key.value=1.
        obj["height_image"]=height_path.name
        obj["displacement_strength"]=strength


def main(out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system="METRIC"
    tex=out/"Textures"
    mat=previous.atlas_material(tex)
    mat.name="RR_HexReliefFinish"
    body=Body(mat)
    body.rear()
    body.blocks()
    body.sight_trim()
    bake_height_geometry(body,tex/"RR_Height16.png")
    previous.add_display_context()
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                view=area.spaces.active
                view.region_3d.view_distance=1.08
                view.region_3d.view_location=(0,-.075,-.03)
                view.region_3d.view_rotation=Vector((-1,.06,-.10)).to_track_quat("-Z","Y")
                view.region_3d.view_perspective="ORTHO"
                view.overlay.show_overlays=False
                view.shading.type="MATERIAL"
    for img in bpy.data.images:
        if img.users and img.source=="FILE" and img.filepath and not img.packed_file:img.pack()
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active=body.parts[0]
    bpy.context.preferences.filepaths.save_version=0
    stem="AKM_RedRidge_R8"
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(stem+"_Master.blend")))
    dg=bpy.context.evaluated_depsgraph_get()
    copies=[]
    for part in body.parts:
        data=bpy.data.meshes.new_from_object(part.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg)
        cp=bpy.data.objects.new("Export "+part.name,data)
        bpy.context.scene.collection.objects.link(cp)
        copies.append(cp)
    bpy.ops.object.select_all(action="DESELECT")
    for cp in copies: cp.select_set(True)
    obj=copies[0]
    bpy.context.view_layer.objects.active=obj
    bpy.ops.object.join()
    obj.name=obj.data.name="SM_AKM_RedRidge_Exterior"
    tri=obj.modifiers.new("Export triangles","TRIANGULATE")
    tri.keep_custom_normals=True
    bpy.ops.object.modifier_apply(modifier=tri.name)
    # Interpolated caps can leave duplicate triangles after the reference-body cut.
    # Clean the shared export mesh before writing either format.
    obj.data.validate(clean_customdata=False)
    obj.data.update()
    bpy.ops.export_scene.fbx(filepath=str(out/(stem+"_Exterior.fbx")),use_selection=True,object_types={"MESH"},
                            axis_forward="-Y",axis_up="Z",bake_anim=False,use_tspace=True,path_mode="RELATIVE")
    bpy.ops.export_scene.gltf(filepath=str(out/(stem+"_Exterior.glb")),use_selection=True,export_format="GLB",
                              export_tangents=True,export_animations=False,export_lights=False,export_cameras=False)
    print(f"R8_EXTERIOR parts={len(body.parts)} triangles={len(obj.data.polygons)} slots={len(obj.data.materials)} "
          f"height_displaced_parts={len(body.relief)} front_blocks=3 sights=2",flush=True)


if __name__=="__main__":
    main(Path(sys.argv[sys.argv.index("--")+1]).resolve())
