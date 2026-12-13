"""Additional modelling for the close-view assembly. All hardware in master metres."""
import math
from mathutils import Vector
import sculpt as s


def fittings(parent, offset, radius, mid, prism_radius):
    c=s.layer('04.5 • Finish machining',parent)
    for k,theta in enumerate(s.STATIONS):
        r,t=s.unit(theta),s.unit(theta+math.pi*.5)
        centre=r*radius+s.Z*offset
        # Thin liner bed under the clipped plate, four captive washers, and a
        # polished contact land between the cheeks and the ring on the pivot.
        s.block(c,'Iron sole liner',centre+s.Z*.001,(.357,.34,.012),'dark',.0024,theta,.039)
        for sign in (-1,1):
            for side in (-1,1):
                bolt=centre+r*(.125*side)+t*(.116*sign)
                s.oval(c,'Bolt seat',bolt+s.Z*.0385,r,t,.027,.027,.0018,'dark',10,6)
                s.bolt(c,'Stamped crown',bolt+s.Z*.0628,s.Z,.0095,.0016,'iron',12,.0007)
            pin=centre+s.Z*.128
            s.bolt(c,'Thrust ring',pin+t*sign*.038,t,.030,.009,'bronze',30,.0018)
            s.oval(c,'Collar relief',pin+t*sign*.089,r,s.Z,.033,.033,.0017,'bronze',14,7)
            s.oval(c,'Axle reveal',pin+t*sign*.1055,r,s.Z,.021,.021,.0012,'dark',14,6)
            # The blackened plinth has an old struck bead at its two port edges.
            s.block(c,'Rolled bead',centre+t*sign*.149+s.Z*.037,(.200,.0034,.0036),'iron',.0014,theta)
        angle=theta+(-math.pi/12 if k%2==0 else math.pi/12)
        n,b=s.unit(angle),s.unit(angle+math.pi/2)
        plate=r*(prism_radius*math.cos(math.pi/6)/math.cos(math.pi/12))+s.Z*mid
        for side in (-1,1):
            s.oval(c,'Countersunk collar',plate+n*.037+s.Z*.065*side,b,s.Z,.027,.027,.0026,'bronze',12,7)
            s.oval(c,'Keeper lip',plate+n*.07+b*side*.089,n,s.Z,.016,.016,.0015,'dark',12,6)
            for i in (-1,1):
                s.oval(c,'Bezel lip',plate+n*.037+b*(i*.029)+s.Z*.094*side,b,s.Z,
                       .009,.009,.00125,'dark',9,6)


def forge_link(ob):
    # The four contact bends are burnished slightly flat through long use.
    for v in ob.data.vertices:
        q=v.co
        bend=max(0.,min(1.,(abs(q.x)-.039)/.011))
        q.z*=1.-bend*.054
        q.y+=.00027*math.sin(315*q.x+.8)*min(1.,abs(q.y)/.02)
        q.z+=.00016*math.sin(422*q.x+255*q.y)
    ob.data.update()


def inclusion_geometry(ob, parent, roles):
    # Preserve the placement from the author file, thinning by size instead
    # of collapsing disconnected sub-mm bevels.
    points=[]
    vv=ob.data.vertices
    for i in range(0,len(vv)-5,6):
        ctr=ob.matrix_world@((vv[i].co+vv[i+2].co)*.5)
        size=(vv[i].co-vv[i+2].co).length*.5
        if size<.00145:continue
        size*=1.17
        points.append((ctr,(size,size*.83,size*(1.24+.55*math.sin(i*.239)))))
    if points:
        g=s.facets(parent,'Integral flecks',points,'bronze')
        roles['Veins'].append((g,'Veins'))


def metal_vertex(src, me, index, normal):
    # U stores abrasion at corners and inner contact pads. V distinguishes
    # recessed gunmetal, ordinary iron and the exceptionally smooth pivot lands.
    q=me.vertices[index].co
    n=normal.normalized()
    name=src.name
    if name.startswith(('Swept link','Cross tie','Swivelling pad eye','Harness D ring')):
        radial=abs(q.normalized().dot(n))
        pressure=abs(q.x)/.061 if name.startswith('Swept link') else .54
        wear=.07+.48*radial**3+.33*radial*min(1.,pressure)**6
        finish=.64
    else:
        # On flat manufactured parts the curved bevel normals have multiple nonzero axes.
        crown=1.-max(abs(n.x),abs(n.y),abs(n.z))
        wear=.065+min(.72,3.7*crown)
        finish=.52
        if name.startswith(('Axle','Thrust','Keeper','Peened','Bezel','Stamped','Rolled','Copper')):
            wear=min(.96,wear+.275)
            finish=.85
        if name.startswith(('Iron sole','Bolt seat','Blacked','Tarred','Core bed')):
            wear*=.38
            finish=.08
    return min(wear,.99),1.-finish


def finish_uv(mesh,role,metadata):
    # Exporter flips V into UE. The masonry datum remains common to all blocks.
    aux=mesh.uv_layers.new(name='Finish')
    first=mesh.uv_layers[0]
    mats=[m.name.removeprefix('TE_') for m in mesh.materials]
    for face in mesh.polygons:
        material=mats[face.material_index]
        inds=list(face.loop_indices)
        link_uv=[]
        for k in inds:
            index=mesh.loops[k].vertex_index
            p=mesh.vertices[index].co
            if material in ('Iron','Bronze'):
                aux.data[k].uv=metadata[index]
                if role=='Link':
                    # Ring cross-section has 14 sides. Carry grinding lines
                    # continuously around both half circles and the two flats.
                    link_uv.append([(index//14)/26.,(index%14)/14.])
                else:
                    first.data[k].uv*=3.2
            elif material in ('Rock','Receiver','Moss'):
                aux.data[k].uv=(p.x/560.+.5,p.y/560.+.5)
                if material=='Receiver':
                    first.data[k].uv*=1.52
            elif material=='Veins':
                aux.data[k].uv=metadata[index]
            else:
                aux.data[k].uv=(p.x/174.+.5,p.y/174.+.5)
        if link_uv:
            for axis in (0,1):
                if max(pair[axis] for pair in link_uv)-min(pair[axis] for pair in link_uv)>.5:
                    for pair in link_uv:
                        if pair[axis]<.5:pair[axis]+=1.
            for i,k in enumerate(inds):
                first.data[k].uv=link_uv[i]
    mesh.uv_layers.active_index=0
    first.active_render=True
    if role=='Stone':
        prepare_stone_tangents(mesh,first,aux)


def prepare_stone_tangents(mesh,first,aux):
    # Protect the tiny gauge marks, washer bevels and long narrow inlay facets
    # from a collapsed UV basis at half precision. Keep the atlas centre fixed.
    from mathutils import Vector
    def parameterize(poly,layer,width):
        indices=list(poly.loop_indices)
        a,b,c=[layer.data[k].uv.copy() for k in indices]
        e1,e2=b-a,c-a
        if abs(e1.cross(e2))>width*width and min(e1.length,e2.length,(b-c).length)>width*.5:return
        mid=(a+b+c)/3
        for k,xy in zip(indices,[(-.66,-.66),(1.34,-.66),(-.66,1.34)]):
            layer.data[k].uv=mid+Vector(xy)*width
    for f in mesh.polygons:
        # Keep tiling coordinates local to a single repeat near each primitive,
        # retaining seam alignment while avoiding half-float cancellation.
        centre=first.data[f.loop_start].uv
        shift=Vector((math.floor(centre.x),math.floor(centre.y)))
        for k in f.loop_indices:first.data[k].uv-=shift
        parameterize(f,first,.0022)
        parameterize(f,aux,.00084)
    mesh.calc_tangents(uvmap=first.name)
    normals=[loop.normal.copy() for loop in mesh.loops]
    # Singular shading frames at a sharp edge are split onto the real face
    # normal rather than forcing a flat normal across the entire stone.
    for f in mesh.polygons:
        for k in f.loop_indices:
            loop=mesh.loops[k]
            if loop.tangent.length_squared<.25 or abs(loop.tangent.dot(normals[k]))>.998:
                normals[k]=f.normal
    mesh.free_tangents()
    mesh.normals_split_custom_set(normals)
