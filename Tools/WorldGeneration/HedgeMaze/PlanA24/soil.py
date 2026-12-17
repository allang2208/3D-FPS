"""Run in build.py. A rotated tile and every variant share the same non-flat, reversible boundary."""
N=32
def field(u,v,i):
    # The even cosine series has zero transverse derivative on every seam.
    # Reflections and 90 degree rotations preserve its value and slope along the seam.
    def line(t):
        return .83*cos(tau*t*2)-.47*cos(tau*t*3)+.25*cos(tau*t*5)-.16*cos(tau*t*7)
    def ramp(t):
        x=max(0.,min(1.,(min(t,1.-t)-1./N)*5.1))
        return x*x*(3.-2.*x)
    k=ramp(u)*ramp(v)
    a=[.43,1.04,2.38][i];s=cos(a);c=sin(a)
    q=u*s+v*c;w=v*s-u*c
    p=1.17+3.55*i
    meander=.22*sin(tau*q*1.22+p)+.1*sin(tau*w*2.73)
    broad=1.85*sin(tau*(q*.91+w*.44)+p)+1.21*cos(tau*(w*1.94+meander))
    trough=-1.75*math.exp(-((w-.19*sin(q*5.3+p)-[.13,-.27,-.67][i])/.109)**2)
    grain=.51*sin(23.*q+3.*cos(6.*w))+ .42*cos(31.*w-13.*q+p)+.18*cos(51.*w+28.*q)
    z=6.2+line(u)+line(v)+k*(broad+trough+grain)
    return round(10*max(1.7,min(12.6,z)))
grid=bytearray()
parts={}
for i,ch in enumerate("ABC"):
    name="SM_HM_A24_Nursery_"+ch
    top=[field(x/N,y/N,i) for y in range(N+1) for x in range(N+1)]
    grid.extend(top)
    vs=[];fs=[];st=[];colors=[]
    def at(x,y):return top[(y%N)*(N+1)+(x%N)]*.1
    for y in range(N+1):
        for x in range(N+1):
            h=at(x,y)
            bowl=at(x+1,y)+at(x-1,y)+at(x,y+1)+at(x,y-1)-4*h
            vs.append(((x-N/2)*.1,-(y-N/2)*.1,h*.01))
            st.append((x/N,1.-y/N))
            colors.append((max(.03,min(1.,(h-1.4)/10.)),.5,min(1.,max(.41,.87-.135*bowl)),1.))
            if x<N and y<N:
                k=y*(N+1)+x
                fs.extend([(k,k+N+1,k+1),(k+1,k+N+1,k+N+2)])
    me=bpy.data.meshes.new(name);me.from_pydata(vs,[],fs)
    chan=me.uv_layers.new(name="BedUV")
    vc=me.color_attributes.new(name='Soil',type='BYTE_COLOR',domain='CORNER')
    for loop in me.loops:
        chan.data[loop.index].uv=st[loop.vertex_index]
        vc.data[loop.index].color_srgb=colors[loop.vertex_index]
    for poly in me.polygons:poly.use_smooth=True
    me.normals_split_custom_set_from_vertices([Vector((-(at(x+1,y)-at(x-1,y))/20.,(at(x,y+1)-at(x,y-1))/20.,1.)).normalized() for y in range(N+1) for x in range(N+1)])
    me.materials.append(bpy.data.materials.get("Nursery") or bpy.data.materials.new("Nursery"))
    obj=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True);bpy.context.view_layer.objects.active=obj
    dest=fbx/(name+".fbx")
    bpy.ops.export_scene.fbx(filepath=str(dest),use_selection=True,object_types={"MESH"},mesh_smooth_type="FACE",
        use_tspace=True,add_leaf_bones=False,bake_anim=False,axis_forward="-Z",axis_up="Y",apply_scale_options="FBX_SCALE_ALL")
    parts["garden_soil_bed_"+ch.lower()]=dict(name=name,min_cm=min(top)/10.,max_cm=max(top)/10.,triangles=len(fs))
(out/"soil-grid.bin").write_bytes(grid)
(out/"beds.json").write_text(json.dumps(parts,indent=2))
print("Nursery",parts)
