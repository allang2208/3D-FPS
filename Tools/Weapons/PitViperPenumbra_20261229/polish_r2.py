"""Second art pass for DEB-01. Reconstruct the polymer skin from original face order.
No changes to the input maquette, live assets, skeleton, arm poses or sockets.
"""
from math import radians, copysign
from mathutils import Matrix, Vector
import bpy,bmesh,json
import numpy as np

def grip_frame(obj,part,high):
    # The imported V2 art has split normals at every UV island. Join only identical
    # corners. Recalculating a whole open skin as one volume can invert exterior islands.
    points=np.asarray(part['v'],dtype=np.float64)
    _,keep,indices=np.unique(points.round(5),axis=0,return_index=True,return_inverse=True)
    triangles=indices.ravel()[np.asarray(part['f'],dtype=np.int32)]
    old=obj.data
    mesh=bpy.data.meshes.new('DEB / Viper polymer with authored winding')
    mesh.from_pydata(points[keep].tolist(),[],triangles.tolist())
    mesh.materials.append(old.materials[0])
    mesh.update()
    bm=bmesh.new();bm.from_mesh(mesh);bm.normal_update()
    # Keep the original open edges where the other sections meet. Only break convex
    # hard edges whose surrounding faces form a single continuous sheet.
    candidates=[]
    for e in bm.edges:
        if not e.is_contiguous or not e.is_manifold:continue
        if not all(v.is_manifold and not v.is_boundary for v in e.verts):continue
        a=e.calc_face_angle_signed(0.)
        if a<radians(32) or a>radians(134) or e.calc_length()<.19:continue
        if min(adj.calc_length() for v in e.verts for adj in v.link_edges)<.165:continue
        candidates.append(e)
    # Only bevel on the known-good source loops, before UVs and rigid skinning.
    bmesh.ops.bevel(bm,geom=candidates,offset=.119,segments=3 if high else 2,profile=.5,
                    affect='EDGES',clamp_overlap=True,loop_slide=False,harden_normals=False)
    bm.normal_update()
    for e in bm.edges:e.smooth=e.is_contiguous and e.calc_face_angle(0.)<radians(47)
    for f in bm.faces:f.smooth=True
    bm.to_mesh(mesh);bm.free();mesh.update()
    obj.modifiers.clear()
    obj.data=mesh;obj.matrix_world=Matrix.Identity(4)
    mod=obj.modifiers.new('Polymer weighted planes','WEIGHTED_NORMAL')
    mod.keep_sharp=True;mod.weight=39

def seat(obj,ma):
    # The legacy stud is a disconnected component with a through-centre stem.
    # Retain the stem under the new facing; move only its two protruding caps.
    me=obj.data
    me.materials.append(ma);index=len(me.materials)-1
    caps=set()
    for v in me.vertices:
        x,y,z=v.co
        if abs(x)>14.1 and (y-25.97632)**2+(z+2.20395)**2<4.50**2:
            v.co.x=copysign(14.58+.35*(abs(x)-14.58),x)
            caps.add(v.index)
    for f in me.polygons:
        if any(i in caps for i in f.vertices):f.material_index=index
    me.update()

def ferrules(sc):
    for o in list(sc.objects):
        if not o.name.startswith('DEB / Upper ferrule'):continue
        # Centre on the original opening. A narrow black skirt sits behind the
        # rim. All highlights stay within the previous outer silhouette.
        for v in o.data.vertices:
            x,y,z=v.co
            v.co=(copysign(15.79+(abs(x)-15.38)*.97,x),
                  25.97632+(y-26.2)*1.126,-2.20395+(z+1.54)*1.126)
        o.data.update()

def finish(prefix,base,rough,metal):
    mat=next(m for m in bpy.data.materials if m.name.startswith(prefix))
    mat.metallic=metal;mat.roughness=rough
    mat.diffuse_color=(*base,1.)
    bs=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    bs.inputs['Metallic'].default_value=metal
    bs.inputs['Base Color'].default_value=(*base,1.)
    bs.inputs['Roughness'].default_value=rough
    if bs.inputs['Roughness'].is_linked:
        add=bs.inputs['Roughness'].links[0].from_node
        if add.type=='MATH' and add.operation=='ADD':
            old=add.inputs[1].links[0].from_node
            if old.type=='MATH':add.inputs[0].default_value=rough-.5*old.inputs[1].default_value
    # Preserve the master procedural grain and place the same pigment under it.
    for n in mat.node_tree.nodes:
        if n.type=='MIX_RGB' and n.blend_type=='MULTIPLY' and not n.inputs[1].is_linked:
            n.inputs[1].default_value=(*base,1.)

def close_trim(sc,surface,high):
    # Return the decorative orange bands to their own underside, so the reverse
    # view sees a solid edge rather than a paper-thin, one-sided strip.
    from mathutils.geometry import delaunay_2d_cdt
    from retopo_r1 import simplify
    for obj in list(sc.objects):
        name=obj.name
        if not name.startswith(('VB / Bow face','VB / Bow outline','VB / Polished looping rim')):continue
        band=surface.Sculpt()
        base=obj.data.materials[0]
        if obj.type=='CURVE':
            contours=[];verts=[];edges=[]
            for spl in obj.data.splines:
                path=[tuple(p.co[:2]) for p in spl.points]
                if not high:
                    rails=[(*v,0) for v in path+[path[0]]]
                    path=[path[j] for j in simplify(rails,.013)[:-1]]
                start=len(verts);verts.extend([Vector(v) for v in path])
                edges.extend((start+i,start+(i+1)%len(path)) for i in range(len(path)))
                contours.append(path)
            co,_,tris,*_=delaunay_2d_cdt(verts,edges,[],1,1e-6)
            def points(z):
                return band.row([obj.matrix_world@Vector((v.x,v.y,z)) for v in co])
            back,front=points(-obj.data.extrude),points(obj.data.extrude)
            for tri in tris:
                centre=sum((co[i] for i in tri),Vector((0,0)))/len(tri)
                if not surface.inside(*centre,contours[0]) or any(surface.inside(*centre,path) for path in contours[1:]):continue
                band.face([back[j] for j in tri],base)
                band.face([front[j] for j in tri],base)
            for path in contours:
                sides=[band.row([obj.matrix_world@Vector((*v,d)) for v in path]) for d in (-obj.data.extrude,obj.data.extrude)]
                band.join(*sides,base)
        else:
            is_rim=name.startswith('VB / Polished')
            n=5 if is_rim else 2
            rails=np.array([tuple(obj.matrix_world@v.co) for v in obj.data.vertices]).reshape(n,-1,3)
            if not high:
                path=np.concatenate([rails,rails[:,0:1]],axis=1).transpose(1,0,2)
                rails=rails[:,simplify(path,.013)[:-1]]
            if not is_rim:
                inner=rails[1].copy()
                inner[:,0]=np.sign(inner[:,0])*2.84
                rails=np.concatenate([rails,inner[None]],axis=0)
            loops=[band.row(list(row)) for row in rails]
            for j,row in enumerate(loops):
                band.join(loops[j-1],row,obj.data.materials[j-1] if j and j-1<len(obj.data.materials) else base)
        col=obj.users_collection[0]
        bpy.data.objects.remove(obj,do_unlink=True)
        new=band.make(name,col,'WPN_Trigger')
        new['closed_trim']=True

def apply(sc,library,surface,high):
    close_trim(sc,surface,high)
    data=json.loads((library/'PitViperV2_20261218/parts.json').read_text())['Object_37']
    grip_frame(bpy.data.objects['PV2 / Grip frame'],data,high)
    seat(bpy.data.objects['PV2 / Chassis'],surface.anthra)
    ferrules(sc)
    finish('Graphite   |',(.087,.094,.103),.335,.78)
    finish('Silver   |',(.46,.475,.49),.234,.92)
    finish('Frosted alloy',(.46,.466,.447),.31,.82)
    finish('Carbon   |',(.036,.041,.048),.365,.59)
    for o in list(sc.objects):
        if o.type!='MESH':continue
        if o.name.startswith('VB / Thumb bevel'):
            # The pair is independently modelled, not an object-level negative scale.
            if o.data.users>1:o.data=o.data.copy()
            o.data.flip_normals();o.data.update()
        elif o.name.startswith('Transfer') and 'P I T' in o.name:
            # Use the clear vertical field above the lower chamfer, on both sides.
            o.location.z+=1.91
            o.location.x=copysign(11.961,o.location.x)
            o.scale*=1.09
        elif o.name.startswith('Inspection slashes'):
            o.location.z+=1.91
            for v in o.data.vertices:
                v.co.x=copysign(11.923+(abs(v.co.x)-12.051)*.91,v.co.x)
            o.data.update()
        elif o.name.startswith('Index / slash') and o.data.vertices[0].co.y>20:
            o.location.x+=copysign(.108,o.data.vertices[0].co.x)
        elif o.name.startswith('Slide stop   /  fluting'):
            o.data.materials[0]=surface.brushed
    bpy.context.view_layer.update()
