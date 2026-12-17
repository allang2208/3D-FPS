def material_stage():
    # One physical paving coordinate drives colour, edge, fine relief, and moisture.
    setup("paving","Court / V6 wet chipped slate")
    uv=coords['UV']
    tile1=tex(tile/'T_HM_Flagstone_Chipped_BC.png')
    tile2=tex(tile/'T_HM_Flagstone_Moss_BC.png')
    mos=ramp(noise(.36,4),(.32,.10),(.73,.82))
    c=combine(tile1,tile2,mos)
    high=tex(tile/'T_HM_Flagstone_Height4_RGBA.png',True)
    h=component(high,1)
    stone=ramp(h,(.43,.17),(.69,.71),(.84,1.))
    c=mul(mul(c,(.69,.73,.78)),stone)
    coarse=noise(.93,5,.62,.12)
    puddle=ramp(add(coarse,product(sub(noise(18.,3.),.51),.18)),(.37,.02),(.58,.95))
    c=mul(c,sub(.99,product(.225,puddle)))
    arg(bs,'Coat Weight',product(.55,puddle));arg(bs,'Coat Roughness',.16)
    nor=normal(tile/'T_HM_Flagstone_Chipped_N.png',.75,True)
    r=add(sub(.577,product(.409,puddle)),product(.23,sub(noise(45.),.45)))
    finish(c,r,bump(noise(173.),.00084,.25,bump(h,.019,.50,nor)))
    setup('green','Dense clipped yew')
    q=scaled(coords['Object'],.42)
    block=tex(v3/'T_HMV3_hedge_fig_rich_BC.png',False,q,True)
    mottled=mul(block,combine((.48,.73,.63),(.92,1.32,1.2),noise(.56,4)))
    finish(mottled,.71,bump(noise(53.,3.),.004,.31,bump(component(block,1),.345,.97)))
    setup('root','Banyan / twisted grain')
    finish(mul(tex(bark/'T_HM_V11_VineBark_BC.png'),(.71,.65,.59)),.74,normal(bark/'T_HM_V11_VineBark_N.png',.90,True))
    for k,col in [('leaf',(.82,1.00,.82)),('fern',(1.06,1.42,.79)),('amber',(2.20,1.07,.40))]:
        setup(k,'Garden / '+k)
        im,alpha=tex(ivy/'T_HM_V10_HangingIvy_BO.png',alpha=True)
        if k=='amber':
            im=combine(im,(.226,.097,.022),.64)
        shade=mul(im,col)
        arg(bs,'Specular IOR Level',.284)
        finish(shade,.593,normal(ivy/'T_HM_V10_HangingIvy_N.png',.58,True))
    setup('spray','Portal ivy / clipped edge')
    im,a=tex(ivy/'T_HM_V10_HangingIvy_BO.png',alpha=True)
    arg(bs,'Alpha',calc('GREATER_THAN',a,.34))
    finish(mul(im,(.76,.94,.77)),.63)
    setup('russet','Edge / dry leaves')
    scan=tex(dry/'Assorted_Dried_Leaves_pjAtz2_2K_BaseColor.jpg')
    tint=combine((.247,.096,.016),(.103,.039,.013),noise(6.,2.))
    arg(bs,'Specular IOR Level',.30)
    finish(combine(scan,tint,.64),.68,bump(component(scan,0),.003,.48))
    setup('bank','Edge / compact leaves')
    finish(mul(tex(lib/'PlanA27/T_HM_A27_BankCH.png'),(.42,.425,.37)),.78,bump(noise(72.),.003,.53))
    setup('iron','Forged and pitted')
    rust=tex(project/'SourceAssets/ProductionToolMaterials20260913/T_MetalRust_00A_BaseColor.png')
    arg(bs,'Metallic',.63)
    finish(combine((.022,.020,.018),mul(rust,(.32,.28,.21)),.42),.507,bump(noise(90.,4),.002,.6))
    setup('coal','Char and hot fissures')
    n=noise(27.,4,.61,.35)
    finish((.022,.019,.018),.77,bump(n,.011,.57),(1.,.095,.003),ramp(n,(.52,.015),(.61,.10),(.68,2.5)))
    setup('ash','Coal bed')
    finish((.032,.017,.008),.52,None,(1.,.095,.007),2.8)
    setup('spark','Live sparks')
    finish((.2,.05,.007),.42,None,(1.,.16,.013),9.)
    setup('wick','Lantern glass')
    finish((.45,.274,.053),.22,None,(1.,.4,.096),5.)
    setup('fire','Preview / rolling hearth volume')
    coord=coords['Generated'];x,y,z=[component(coord,i) for i in range(3)]
    f=noise(4.,4,.56,.40,xyz_math('MULTIPLY',coord,(1.,1.,.72)))
    def sq(q):return product(q,q)
    radius=calc('SQRT',add(sq(sub(x,.5)),sq(sub(y,.5))))
    mask=add(product(z,.33),radius)
    m=sub(add(product(sub(f,.5),.87),.375),mask)
    intensity=product(ramp(m,(.0,0.),(.063,.12),(.126,.88),(.244,1.55)),ramp(z,(.0,.21),(.09,1.),(.86,.72),(.995,0.)))
    vol=nn('VolumePrincipled')
    arg(vol,'Density',product(intensity,.38))
    arg(vol,'Emission Color',ramp(m,(.01,(1.,.062,.002)),(.13,(1.,.19,.013)),(.285,(1.,.481,.051))))
    arg(vol,'Emission Strength',product(23.,intensity))
    for link in list(output.inputs['Surface'].links):nt.links.remove(link)
    arg(output,'Volume',vol.outputs[0]);arrange()
def cube(name,loc,ext,k,coll=staging):
    x,y,z=[w*.5 for w in ext]
    start()
    solid([(-x,-y),(x,-y),(x,y),(-x,y)],-z,z,k)
    ob=emit(name,0,coll);ob.location=loc
    return ob

cache={}
def library_mesh(rel,key,by=None):
    if rel in cache:return cache[rel]
    f=lib/(rel+'.fbx')
    used_files[f.name]=str(f)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.import_scene.fbx(filepath=str(f),use_image_search=False)
    obj=max([m for m in bpy.context.selected_objects if m.type=='MESH'],key=lambda m:len(m.data.polygons))
    mesh=obj.data
    mesh.transform(obj.matrix_world)
    mesh.materials.clear()
    if by:
        n=len(mesh.loops)
        tags=np.empty(2*n,np.float32)
        mesh.uv_layers[1].data.foreach_get("uv",tags)
        starts=np.empty(len(mesh.polygons),np.int32)
        mesh.polygons.foreach_get("loop_start",starts)
        tag=tags[starts*2]
        names,ids=np.unique(np.array([by(x) for x in tag]),return_inverse=True)
        for k in names:mesh.materials.append(mats[k])
        mesh.polygons.foreach_set('material_index',ids.astype(np.int32))
    else:mesh.materials.append(mats[key])
    if mesh.uv_layers:mesh.uv_layers.active_index=0;mesh.uv_layers[0].active_render=True
    bpy.data.objects.remove(obj,do_unlink=True)
    cache[rel]=mesh
    return mesh
def plant(rel,loc,yaw=0.,size=1.,key='leaf',by=None):
    me=library_mesh(rel,key,by)
    ob=bpy.data.objects.new(rel.split('/')[-1],me);staging.objects.link(ob)
    ob.location=loc;ob.rotation_euler[2]=yaw
    ob.scale=(size,)*3 if isinstance(size,(int,float)) else size
    return ob
def oven_key(x):
    group=int(x)
    if group<3:return 'grey'
    return {10:'iron',11:'brass',12:'coal',13:'ash',15:'coal'}.get(group,'iron')
def litter(slot,p,theta,sc):
    leaf='PlanA28/Meshes/SM_HM_A28_'+slot+random.choice('ABCD')
    return plant(leaf,p,theta,sc,by=lambda x:'bank' if x>1.5 else 'russet')
def fire_bowls():
    for side in [-1,1]:
        p=pt(side*4.2,0. if os.getenv('T6_ORIGINAL_AXIS')=='1' else radians(-29.),.008)
        plant('PlanA35/Closeup/Meshes/SM_HM_A35_CryptBrazier',p,.1*side,1.08,by=oven_key)
        cube('T6 | embers / volume',p+Z*1.534,(.84,.84,.74),'fire').rotation_euler.z=side*.83
        light('Coal bounce','POINT',p+Z*1.435,None,105.,(1.,.218,.039),.25)
        light('Hearth pool','POINT',p+Z*1.12+V((-.15,-.38,0)),None,39.,(1.,.238,.059),.39)
        start()
        for j in range(42):
            h=random.uniform(1.31,2.2)
            pos=p+pt(random.random()*tau,random.uniform(.051,.356),h)
            tube([pos,pos+V((random.uniform(-.009,.011),0,random.uniform(.005,.021)))],random.uniform(.00084,.0038),'spark',4)
        emit('HM36 | Spark traces',0,staging)
        for a in [-2.31,-1.1,.01,1.25,2.62]:
            litter('Pocket' if a==-2.31 else 'Fan',p+pt(.46,a,.002),a,random.uniform(.41,.62))
def green_key(x):return 'root' if x>.83 else 'leaf'
def herbage(t,where,a=0,sc=1.):
    name,k=t
    return plant('PlanA29/Meshes/SM_HM_A29_'+name,where,a,sc,k)
def frond():
    return random.choice([('Swordfern','fern'),('Bracken','fern'),('Oat','amber'),('Tuft','fern'),('Sedge','fern'),('Swordfern','fern')])
def bot(kind,at,yaw,size):
    return plant('PlanA22/Meshes/SM_HM_A22_'+kind+random.choice(['A','B'])+'_L1',at,yaw,size,by=green_key)

def wall_face(a,dist,lo,hi,bottom=0.,height=9.6,style=0):
    # A clipped green boundary with broad irregularity and rounded crest.
    nu=max(4,int((hi-lo)*7));nv=max(6,int((height-bottom)*6))
    start()
    prev=None
    for y in range(nv+1):
        row1=[]
        for x in range(nu+1):
            u=lo+(hi-lo)*x/nu;v=bottom+(height-bottom)*y/nv
            d=.078*sin(u*1.94+a)+.05*sin(v*1.51+cos(u*3.1))+.04*cos(6*u+.47*v)+random.uniform(-.045,.045)
            h=v+(y/nv)**8*(.104*sin(u*1.6)+.061*cos(u*3.95)+random.uniform(-.049,.048))
            if y==nv:d+=.1
            row1.append(row([pt(dist+d,a,h)+pt(u,a+pi/2)])[0])
        if prev:stitch(prev,row1,'green',True,False)
        prev=row1
    # Place a physical 160 cm hedge cap behind the uneven crown for the plan camera.
    edge=row(pt(dist+1.60,a,height-.13)+pt(lo+(hi-lo)*i/nu,a+pi/2) for i in range(nu+1))
    stitch(prev,edge,'green',True,False)
    last=row(pt(dist+1.60,a,bottom)+pt(lo+(hi-lo)*i/nu,a+pi/2) for i in range(nu+1))
    stitch(edge,last,'green',False,False)
    for idx,u in [(0,lo),(nu,hi)]:
        face([last[idx],edge[idx],prev[idx],row([pt(dist-.033,a,bottom)+pt(u,a+pi/2)])[0]],'green')
    hedge=emit('HM36 | clipped yew',0,staging)
    if bottom:hedge['overdoor']=True
    if not style:
        u=lo+1.14
        while u<hi+.4:
            p=pt(dist,a,height-.21)+pt(u,a+pi/2)
            bot('Crest',p,a,random.uniform(.83,1.16))
            if random.random()<.81:
                bot('Cascade',p-Z*.064,a,random.uniform(.75,1.34))
            if random.random()<.58:
                bot('Shelf',p-Z*random.uniform(2.1,5.35),a,random.uniform(.71,1.24))
            u+=random.uniform(1.67,2.43)
        if not bottom:
            u=lo+.75
            while u<hi:
                p=pt(dist-.17,a,.0)+pt(u,a+pi/2)
                bot('Bank',p,a,random.uniform(.8,1.54))
                if random.random()<.64:bot('Climber',p,a,random.uniform(.88,1.53))
                u+=random.uniform(1.21,2.29)
def garden_side(theta,lo,hi):
    # A 1.30m planting band, with discrete curb stones and leaf pockets.
    u=lo
    while u<hi-.015:
        e=min(hi,u+random.uniform(.66,1.25))
        def point_at(r,t,z):return pt(r,theta,z)+pt(t,theta+pi/2)
        if e-u>.08:
            slab([(10.68,u+.005),(10.915,u+.005),(10.915,e-.005),(10.68,e-.005)],
                -.035,random.uniform(.125,.166),random.choice(['grey','block','warm']),point_at,.013)
            solid([(10.84,u),(12.18,u),(12.18,e),(10.84,e)],-.02,.096,'seam',point_at)
        if random.random()<.86:
            litter(random.choice(['Edge','Edge','Fan']),point_at(10.68,.5*(u+e),.012),theta+pi,random.uniform(.67,1.19))
        for j in range(6):
            herbage(frond(),point_at(random.uniform(10.91,11.69),random.uniform(u,e),.105),random.random()*tau,random.uniform(.86,1.94))
        u=e
def hedge_court():
    # Openings on the two opposite X faces. Hedge backs recede down each path.
    for side in (1,-1):
        a=0. if side==1 else pi
        wall_face(a+pi/2,12,-12.25,12.25)
        wall_face(a,12,-12.21,-2.68);wall_face(a,12,2.68,12.21)
        wall_face(a,12,-2.72,2.72,4.97,9.6)
        for s in (-1,1):
            o=V((side*11.94,0.,0.))
            # Both arch layers share a single placement; only one copy at each opening.
            if s==1:
                plant('MeshesV11/SM_HM_V11_BotanicalVineArch',o,a,key='root')
                plant('MeshesV11/SM_HM_V11_BotanicalVineArch_Ivy',o,a,key='spray')
            for j in range(4):
                bot('Shelf',V((side*11.79,s*2.72,j*1.27+.37)),a,1.15)
        for m in [1,-1]:
            lo,hi=sorted([-m*side*11.68,-m*side*26.])
            wall_face(m*pi/2,2.73,lo,hi,0,9.6,1)
        wall_face(a,25.5,-2.89,2.89,0,9.6,1)
        for i,r in enumerate([14.16,19.0,23.41]):
            lamp=V((r*side,(-1)**i*2.28,1.9))
            start();lathe([(.124,-.219),(.132,.216)],'wick',8,lamp)
            lathe([(.162,.215),(.155,.24),(.057,.372)],'iron',8,lamp)
            lathe([(.16,-.238),(.148,-.201)],'iron',8,lamp)
            for j in range(4):tube([lamp+pt(.127,j*pi/2,-.24),lamp+pt(.127,j*pi/2,.22)],.012,'iron',6)
            tube([lamp+Z*.365,lamp+Z*.53,lamp+Z*.53+Y*(.65*(-1)**i)],.023,'iron',8)
            emit('Gallery lantern',0,staging)
            light('Light down the passage','POINT',lamp-V((.21*side,.21*(-1)**i,0)),None,71.,(1.,.43,.17),.21)
    start()
    for a in [0.,pi]:
        garden_side(a+pi/2,-10.96,10.96)
        garden_side(a,-10.66,-3.27);garden_side(a,3.27,10.66)
    emit('HM36 | Border and soil courses',.009,staging)
def atmosphere():
    global nt,output
    nt=scene.world.node_tree
    nt.nodes.clear()
    output=nn('OutputWorld');sky=nn('Background')
    arg(output,'Surface',sky.outputs[0])
    ray=nn('TexCoord').outputs['Normal']
    co=xyz_math('MULTIPLY',ray,(1.,1.,1.84))
    cloud=noise(4.2,7,.67,.58,co)
    # An uneven dusk sky reflected in the curved metal and rain sheen.
    break_light=nn('VectorMath',operation='DOT_PRODUCT')
    arg(break_light,0,ray);arg(break_light,1,tuple(-V((.335,.85,.413)).normalized()))
    glare=ramp(add(break_light.outputs[1],product(sub(cloud,.54),.058)),(.897,0.),(.978,.59),(.999,1.))
    sky_color=ramp(cloud,(.22,(.028,.04,.075)),(.44,(.091,.147,.258)),(.567,(.318,.526,.877)),(.75,(1.52,1.77,2.04)))
    arg(sky,'Color',combine(sky_color,scaled(sky_color,4.),glare))
    arg(sky,'Strength',.336)
    arrange()
    light('Silver key','SUN',(-5.82,11.1,9.78),(0.,0.,0.),3.65,(.81,.93,1.),2.3)
    light('Soft court sky','AREA',(-5.4,-1.,11.4),(0,0,1.2),540,(.59,.76,1.),10.)
    light('Late sun on brass','AREA',(-4.,5.84,8.67),(0,0,2.),735,(1.,.844,.708),3.8,2.7)
    light('Sky reflected on the steps','AREA',(-3.96,-4.56,3.9),(0,0,.57),82,(.92,.82,.67),2.83,2.29)
    light('North | boundary rake','AREA',(-2.,6.35,8.6),(-.52,12.,3.9),884,(.73,.79,1.),9.,3.)
    light('Eastern arch | rake','AREA',(7.45,6.1,6.63),(11.8,2.4,2.86),502,(.603,.761,1.),4.,3.)
    light('Trailing foliage','AREA',(4.,7.5,2.47),(1.,11.8,1.14),170,(.92,.781,.493),6.2,1.5)
    light('Blue return','AREA',(3.1,-6.,6.),(0,0,1.8),273,(.65,.765,1.),5.,7.)
    setup('mist','Preview / cool mist')
    vol=nn('VolumeScatter');arg(vol,'Color',(.63,.764,.942,1));arg(vol,'Density',.00165);arg(vol,'Anisotropy',.26)
    for link in list(output.inputs['Surface'].links):nt.links.remove(link)
    arg(output,'Volume',vol.outputs[0]);arrange()
    cube('Cool dusk haze',(0,0,6.1),(50,32,14),'mist',lighting)
def backdrop():
    random.seed(160036)
    material_stage()
    start();solid([(-29,-29),(29,-29),(29,29),(-29,29)],-.24,.002,'paving')
    emit('HM36 | Court paving / 2 m repeat',0,staging,2.)
    hedge_court()
    for a in [pi*.1,1.4,2.6,3.54,4.1,5.66]:
        litter('Fan',pt(1.89,a,.012),a,random.uniform(.35,.56))
    # A windrow extends beyond the narrow stone curb at the threshold. No solid props on the walking line.
    for a in [0.,pi]:
        for s in (-1,1):
            for j in range(5):
                pos=pt(random.uniform(8.25,11.5),a,.012)+pt(s*random.uniform(2.28,3.15),a+pi/2)
                litter('Pocket',pos,a+pi,random.uniform(.65,1.04))
    for a in [1.9,2.12,2.37,2.74,3.64,4.35,5.06,5.43,.26,.7]:
        litter(random.choice(['Fan','Crumb']),pt(random.uniform(2.,2.32),a,.011),a,random.uniform(.62,.98))
    for s in (-1,1):
        for j in range(9):
            a=s*(.49+j*.11)
            pos=pt(random.uniform(5.9,7.34),a+3.99,.009)
            litter('Fan' if j%3 else 'Pocket',pos,a+random.uniform(-2.,2.),random.uniform(.68,1.35))
    fire_bowls()
    # Two drifts lifted off the brazier feet, with only single leaf strays near the dial.
    for j in range(26):
        orig=os.getenv('T6_ORIGINAL_AXIS')=='1'
        p=V((-4.37-.98*(j/25),-.13-1.33*(j/25),.006)) if orig else V((-3.8-.92*(j/25),1.79-1.67*j/25,.006))
        p+=V((random.uniform(-.22,.29),random.uniform(-.23,.23),0.))
        litter('Crumb' if j%3 else 'Fan',p,random.random()*tau,random.uniform(.44,.79))
    for j in range(21):
        p=V((.86-.27*j,-6.02+.107*j,.008))
        p+=V((random.uniform(-.31,.33),random.uniform(-.20,.18),0.))
        litter('Crumb' if j%3 else 'Fan',p,random.random()*tau,random.uniform(.51,1.15))
    for s in (-1,1):
        for j in range(8):
            bot('Cascade',V((11.89,s*(3.68+j*1.21),random.uniform(5.9,9.36))),0.,random.uniform(.75,1.2))
            bot('Cascade',V((s*(.4+j*1.59),11.95,random.uniform(5.9,9.51))),pi/2,random.uniform(.76,1.22))
    for sign in (-1,1):
        for j in range(5):
            bot('Shelf',V((11.62,sign*2.85,4.47+j*.88)),0.,1.28)
            bot('Cascade',V((11.58,sign*(2.9+j*.69),8.-.3*j)),0.,1.06)
    for j in range(18):
        pos=V((random.uniform(-1.28,.32),random.uniform(-5.67,-5.14),.011))
        litter('Crumb' if j%2 else 'Fan',pos,random.random()*tau,random.uniform(.79,1.23))
    # Tie the deep portal-side seams into the canopy, like the live HISM crest layer.
    for a in (0.,pi):
        for k in [-1,1]:
            for z in [9.62,8.6,6.65]:
                bot('Cascade',pt(11.77,a,z)+pt(2.78*k,a+pi/2),a,1.05)
            for z in (9.61,9.51):
                bot('Crest',pt(11.86,a,z)+pt(2.44*k,a+pi/2),a,1.22)
            for j in range(5):
                bot('Bank',pt(11.53,a,.035)+pt(k*(j*.36+2.87),a+pi/2),a,random.uniform(1.17,1.52))
    atmosphere()
    cam=camera('D  |  First sight',(-6.20,-6.97,1.70),(.17,-.07,2.365),26.)
    close=camera('E  |  Three-quarter bronze',(-2.44,-5.1,2.02),(.02,-.33,1.91),42)
    plan=camera('F  |  Top / 25.6 m',(0,-.001,35),(0,0,0),38,29.9)
    side=camera('G  |  Threshold',(-10.2,-1.7,1.65),(.0,.25,2.33),30.)
    scene.camera=cam
    if mode=='courtyard':
        shot(cam,'Work_Court',1280,768,9)
        shot(close,'Work_Near',1040,760,7)
    else:
        scene.render.resolution_x=2144;scene.render.resolution_y=1280;scene.cycles.samples=48
        save(src/'HM36_Court.blend')
        shot(cam,'01_DuskCourt',2240,1344,48)
        shot(close,'05_InSitu',1800,1280,32)
        shot(side,'07_Threshold',1920,1152,32)
        # Only the plan camera cuts away the two hedge lintels and their overhanging sprays.
        hidden=[]
        for o in staging.objects:
            if o.get('overdoor') or (abs(o.location.x)>11.25 and abs(o.location.y)<3.1 and o.location.z>4.35):
                o.hide_render=True;hidden.append(o)
        shot(plan,'06_Plan',1536,1536,22)
        for o in hidden:o.hide_render=False
