# One physical wavefield at 7.5 s. Integrate the shared normal spectrum as height
# here because these are high-resolution stills, not the runtime displacement mesh.
def height(x,y,top=False):
    h=0.
    for w in waves:
        ph=(x*w["dir"][0]+y*w["dir"][1])*w["k"]+w["phase"]-w["omega"]*clock
        h+=.145*w["amplitude"]*np.sin(ph)
    for dx,dy,period,amp,rate in [(1,.30,.44,.43,1.04),(-.55,1,.23,.23,1.38)]:
        h+=.0023*amp*np.sin((x*dx+y*dy)/math.hypot(dx,dy)*tau/period-clock*rate)
    h+=.00031*np.sin(43*x+1.45*np.cos(y*26))*np.cos(36*y-.83*np.sin(x*52))
    if top:
        d=np.hypot(x,y)
        h+=.055*np.exp(-d*d/.008)+.009*np.cos(52*d-1.6)*np.exp(-d*2.2)
        return font_z+h
    for i,a in enumerate(spouts):
        d=np.hypot(x-landing*cos(a),y-landing*sin(a))
        h+=np.exp(-d*2.36)*(.0096*np.sin(40*d+i*.9)+.0023*np.cos(72*d-i*1.64))
        h+=.018*np.exp(-((d-.077)/.026)**2)
    return water_z+h
def reservoir(n,span,zbottom,key,top=False):
    # Regular grid on top with a closed perimeter and base for volume extinction.
    t=np.linspace(-span,span,n,dtype=np.float32)
    x,y=np.meshgrid(t,t)
    if top:
        factor=np.maximum(abs(x+y),abs(x-y))/np.maximum(np.maximum(abs(x),abs(y)),.00001)
        m=np.maximum(1.,factor/math.sqrt(2))
        x=x/m;y=y/m
    z=height(x,y,top)
    grid=np.arange(n*n,dtype='i').reshape(n,n)
    edgeidx=np.concatenate((grid[0,:-1],grid[:-1,-1],grid[-1,:0:-1],grid[:0:-1,0]))
    botidx=np.arange(len(edgeidx),dtype='i')+n*n
    co=np.stack((x.ravel(),y.ravel(),z.ravel()),axis=1)
    low=co[edgeidx].copy();low[:,2]=zbottom
    co=np.vstack((co,low)).astype('f')
    a=grid[:-1,:-1].ravel()
    faces=np.vstack((np.stack((a,a+1,a+n+1,a+n),axis=1),
                     np.stack((botidx,np.roll(botidx,-1),np.roll(edgeidx,-1),edgeidx),axis=1)))
    mesh=bpy.data.meshes.new('T3 | Clearwater '+key)
    mesh.vertices.add(len(co));mesh.vertices.foreach_set('co',co.ravel())
    ids=np.concatenate((faces.ravel(),botidx[::-1])).astype('i')
    mesh.loops.add(len(ids));mesh.loops.foreach_set('vertex_index',ids)
    mesh.polygons.add(len(faces)+1)
    mesh.polygons.foreach_set('loop_start',np.arange(len(faces)+1,dtype='i')*4)
    mesh.polygons.foreach_set('use_smooth',np.arange(len(faces)+1)<len(a))
    mesh.materials.append(mats[key]);mesh.update(calc_edges=True)
    obj=bpy.data.objects.new(mesh.name,mesh);water.objects.link(obj)
    obj.visible_shadow=False
    obj['level_m']=font_z if top else water_z
    obj['role']='Blender preview / non-colliding surface'
landing=1.42+.74*((sqrt(.55**2+2*9.81*(.664-water_z))-.55)/9.81)
reservoir(501,3.81,floor_z-.035,'pool')
reservoir(165,.996,.823,'shallow',True)

def pearl(p,r,k,stretch=1.):
    lathe([(r*.25,-.98*r*stretch),(r*.80,-.58*r*stretch),(r,0),(r*.78,.63*r*stretch),(.24*r,.978*r*stretch)],k,7,p)
start()
for idx,a in enumerate(spouts):
    path=[];rads=[]
    for j in range(67):
        t=j*.424/66
        vel=math.hypot(.74,.55+9.81*t)
        r=1.418+.74*t
        z=.666-.55*t-4.905*t*t
        offset=.0016*sin(t*79+idx)*t*2.
        path.append(pt(r,a,z)+pt(offset,a+pi/2))
        rads.append(.030*sqrt(.922/vel)*(1.+.092*sin(142*t)+rng.uniform(-.064,.056)))
    tube(path,rads,'jet',16,False,pt(1.,a+pi/2))
    for s in (-1,1):
        strand=[v+pt(s*rads[j]*.93,a+pi/2)+pt(.003*sin(102*v.z),a) for j,v in enumerate(path)]
        tube(strand,[r*.203 for r in rads],'jet',6)
    contact=pt(landing,a,water_z)
    for i in range(158):
        b=rng.uniform(0,tau);r=.135*rng.random()**1.19
        p=contact+pt(r,b,rng.uniform(-.008,.025)+.05*max(0,1-r/.15)*rng.random()**3)
        pearl(p,rng.uniform(.0024,.0097),rng.choice(['air','air','jet']),1+rng.random()*.76)
    for i in range(15):
        b=i*tau/15+rng.uniform(-.15,.15)
        start_pt=contact+pt(.024,b,-.005)
        high=rng.uniform(.045,.143)
        r=rng.uniform(.074,.159)
        tube(bez(start_pt,contact+pt(.048,b,high*.44),contact+pt(.071,b,high),contact+pt(r,b,high*.76),8),
             [.014-.0014*j for j in range(9)],'jet',7)
    for i in range(58):
        b=rng.uniform(0,tau);r=rng.uniform(.052,.197)
        p=contact+pt(r,b,rng.uniform(.04,.145))
        pearl(p,rng.uniform(.001,.0054),'jet',1.64)
# A low upwelling above the upper bowl. Broken beads remain attached at its base.
for j in range(22):
    a=j*tau/22
    h=rng.uniform(.043,.156)
    tube(bez(Z*(font_z-.015),pt(.018,a,font_z+h*1.26),pt(.079,a,font_z+h),pt(.139,a,font_z-.012),13),
        [.016*(1.-.46*sin(pi*i/13)) for i in range(14)],'jet',9)
for j in range(136):
    pearl(pt(rng.random()*.139,rng.random()*tau,font_z+rng.random()*.118),rng.uniform(.0013,.008),rng.choice(['jet','jet','air']))
obj=emit('T3 | Upwelling • four streams and contact spray',0,water)
obj.visible_shadow=False
