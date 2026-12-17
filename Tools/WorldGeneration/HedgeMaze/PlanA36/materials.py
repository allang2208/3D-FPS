# Physically scaled Blender materials for the model master.
brass_src=project/'SourceAssets/LeatherQuiverBelt20261025/Textures'
hill=project/'SourceAssets/HillsVillageHighWall20261120/HotOil/PropTextures'
gate=lib/'PreparedTextures'
stone_src=lib.parents[2]/'HedgeMaze/20261215-PlanA33/Inputs'
tile=lib/'V6_AIRelief/03_BakedPBR/UE5_Ready'
ivy=lib/'V10_DenseVineAndCampWood/Textures'
bark=lib/'V11_ConceptVineArch/Textures'
v3=lib/'PreparedTexturesV3'
dry=lib/'PlanA19/Fab/leaf_litter/extracted'
used_files={}
def arg(n,k,v):
    if isinstance(v,bpy.types.NodeSocket):nt.links.new(v,n.inputs[k])
    elif v is not None:n.inputs[k].default_value=v
def nn(name,**kw):
    s=nt.nodes.new('ShaderNode'+name)
    for k,v in kw.items():setattr(s,k,v)
    return s
def setup(k,label,color=(.1,.1,.1),r=.54,metal=0):
    global nt,bs,coords,output
    m=bpy.data.materials.new('HM36  ·  '+label)
    mats[k]=m
    m.use_nodes=True
    m.diffuse_color=(*color,1.)
    nt=m.node_tree
    nt.nodes.clear()
    bs=nn('BsdfPrincipled')
    output=nn('OutputMaterial')
    coords=nn('TexCoord').outputs
    arg(output,'Surface',bs.outputs[0])
    arg(bs,'Base Color',(*color,1.))
    arg(bs,'Roughness',r);arg(bs,'Metallic',metal)
    return m
def arrange():
    # Topological columns make the packed nodes readable on opening the master.
    children={}
    for l in nt.links:children.setdefault(l.to_node,[]).append(l.from_node)
    levels={}
    def visit(n,d):
        if levels.get(n,-1)>=d:return
        levels[n]=d
        for c in children.get(n,[]):visit(c,d+1)
    visit(output,0);by={}
    for n,d in levels.items():by.setdefault(d,[]).append(n)
    for d,column in by.items():
        for j,n in enumerate(column):
            n.location=(740-286*d,435*((len(column)-1)*.5-j))
def calc(op,a,b=None):
    n=nn('Math',operation=op);arg(n,0,a);arg(n,1,b);return n.outputs[0]
def product(a,b):return calc('MULTIPLY',a,b)
def add(a,b):return calc('ADD',a,b)
def sub(a,b):return calc('SUBTRACT',a,b)
def xyz_math(op,a,b):
    n=nn('VectorMath',operation=op)
    arg(n,0,a);arg(n,'Scale' if op=='SCALE' else 1,b)
    return n.outputs[0]
def scaled(a,b):return xyz_math('SCALE',a,b)
def rgb(col):return tuple(col)+(1.,) if isinstance(col,(list,tuple)) and len(col)==3 else col
def combine(a,b,t=1.,op='MIX'):
    n=nn('MixRGB',blend_type=op)
    arg(n,0,t);arg(n,1,rgb(a));arg(n,2,rgb(b))
    return n.outputs[0]
def mul(a,b,t=1.):return combine(a,b,t,'MULTIPLY')
def ramp(v,*pairs):
    n=nn('ValToRGB');c=n.color_ramp
    c.interpolation='EASE'
    for i,(f,col) in enumerate(pairs):
        e=c.elements[i] if i<2 else c.elements.new(f)
        e.position=f
        e.color=rgb(col if isinstance(col,tuple) else (col,)*3)
    arg(n,0,v)
    return n.outputs[0]
def noise(s,detail=4.,rough=.64,dist=.1,co=None,col=False):
    n=nn('TexNoise')
    for key,val in [('Scale',s),('Detail',detail),('Roughness',rough),('Distortion',dist),('Vector',co if co is not None else coords['Object'])]:arg(n,key,val)
    return n.outputs['Color' if col else 'Fac']
def edge(s,co):
    n=nn('TexVoronoi',feature='DISTANCE_TO_EDGE');arg(n,'Scale',s);arg(n,'Vector',co)
    return n.outputs[0]
def bump(h,d=.002,strength=.4,base=None):
    n=nn('Bump');arg(n,'Distance',d);arg(n,'Height',h);arg(n,'Strength',strength)
    if base is not None:arg(n,'Normal',base)
    return n.outputs[0]
def tex(path,linear=False,co=None,box=False,alpha=False):
    f=Path(path)
    if not f.is_file():raise FileNotFoundError(str(f))
    used_files[f.name]=str(f)
    im=bpy.data.images.load(str(f),check_existing=True)
    if linear:im.colorspace_settings.name='Non-Color'
    n=nn('TexImage',image=im)
    if box:n.projection='BOX';n.projection_blend=.24
    if co is not None:arg(n,'Vector',co)
    if alpha:return n.outputs[0],n.outputs[1]
    return n.outputs[0]
def component(img,idx):
    n=nn('SeparateXYZ');arg(n,0,img)
    return n.outputs[idx]
def normal(f,amp=.68,dx=False,co=None):
    inp=tex(f,True,co)
    if dx:
        n=nn('VectorMath',operation='MULTIPLY_ADD')
        arg(n,0,inp);arg(n,1,(1.,-1.,1.));arg(n,2,(0.,1.,0.))
        inp=n.outputs[0]
    n=nn('NormalMap');arg(n,0,amp);arg(n,1,inp)
    return n.outputs[0]
def finish(c,r=None,n=None,em=None,power=0):
    arg(bs,'Base Color',rgb(c))
    if r is not None:arg(bs,'Roughness',r)
    if n is not None:arg(bs,'Normal',n)
    if em is not None:arg(bs,'Emission Color',rgb(em));arg(bs,'Emission Strength',power)
    arrange()
def stone_mats():
    # Past village scan exported losslessly for V33. Match the courtyard's gentle shoulder.
    for k,scale,tint in [('block',1.02,(.84,.85,.81)),('grey',1.,(.67,.735,.72)),('warm',.89,(.95,.91,.80)),('seam',.81,(.24,.255,.21))]:
        setup(k,'Rain limestone / '+k)
        loc=coords['Object']
        p=tex(stone_src/'T_StoneSurface_00A_BaseColor.tga',False,scaled(loc,scale),True)
        slab=tex(gate/'T_HM_stone_gate_pillar_BC.png',False,scaled(loc,.84),True)
        grain=noise(35.,5.,.73);bits=noise(215.,2.)
        high=component(loc,2)
        weather=ramp(add(noise(3.8,6),product(ramp(high,(0.,1.),(.43,.0)),.17)),(.48,.0),(.64,.41),(.78,.95))
        c=mul(combine(p,slab,.18),tint)
        c=mul(c,combine((1.,1.,1.),(.42,.55,.36),weather))
        c=mul(c,ramp(grain,(.26,.59),(.46,.91),(.73,1.22)))
        rough=add(.32,product(noise(6.),.67))
        n=bump(bits,.001,.34,bump(grain,.0037,.39,bump(component(p,0),.033,.52)))
        finish(c,rough,n)
    setup('glassrock','Obsidian / inclusions',(.014,.018,.025),.28,.095)
    v=xyz_math('MULTIPLY',coords['Object'],(.92,.96,.64))
    warp=xyz_math('ADD',v,scaled(noise(2.7,6,.68,.31,v,True),.23))
    warp=xyz_math('ADD',warp,scaled(noise(37.,4,.67,.13,v,True),.012))
    broad=noise(3.,6,.65,.66,v)
    quartz=product(ramp(edge(1.56,warp),(.0001,1.),(.0011,.49),(.0047,0.)),ramp(noise(3.8,4),(.32,0.),(.57,.96)))
    hair=product(ramp(edge(4.27,warp),(.0,.67),(.0055,0.)),ramp(noise(7.3),(.38,.0),(.66,.80)))
    field=ramp(broad,(.21,(.0035,.004,.008)),(.48,(.009,.012,.018)),(.69,(.021,.025,.030)),(.82,(.043,.044,.048)))
    vein=add(quartz,product(hair,.32))
    c=combine(field,(.113,.096,.074),product(vein,.64))
    chips=noise(125.,3,.67,.22)
    c=mul(c,ramp(chips,(.18,.5),(.78,1.24)))
    r=add(add(.111,product(noise(7.,5),.30)),product(vein,.19))
    arg(bs,'Coat Weight',.118);arg(bs,'Coat Roughness',.226)
    arg(bs,'Specular IOR Level',.386)
    r=add(r,product(.097,ramp(component(coords['Object'],2),(4.72,0.),(4.91,1.))))
    finish(c,r,bump(chips,.00052,.26,bump(sub(broad,vein),.0023,.46)))
def metal_mats():
    for k,name,dark,metal in [('brass','Calibrated antique brass',.19,.83),('brass2','Deep brass',.32,.84),('gold','Polished lip',.062,.91),('bronze','Patinated bearing',.43,.81)]:
        setup(k,name,(.27,.164,.051),.37,metal)
        uv=scaled(coords['Object'],1.79)
        sheet=tex(brass_src/'T_Metal_AgedBrass_BaseColor.png',False,uv,True)
        core=tex(hill/'OilAgedBrass_base_color.png',False,scaled(coords['Object'],1.17),True)
        oxide=tex(brass_src/'T_Metal_OxidizedBrass_BaseColor.png',False,uv,True)
        height=tex(brass_src/'T_Metal_AgedBrass_Height.png',True,uv,True)
        pat=noise(6.4,5,.72,.36);fine=noise(142.,3.)
        scuff=add(pat,product(sub(fine,.5),.31))
        tarnish=ramp(scuff,(.616-dark*.34,.0),(.753-dark*.42,.89))
        raw=combine(sheet,core,dark+.17)
        raw=combine(raw,oxide,product(pat,dark*2.2))
        raw=mul(raw,ramp(scuff,(.14,1.15),(.52,.92),(.82,.47)))
        rich=combine(mul(raw,(.76,.78,.71)),(.023,.063,.052),tarnish)
        r=add(add(.195+dark*.37,product(pat,.266)),product(tarnish,.37))
        arg(bs,'Metallic',sub(metal,product(tarnish,.52)))
        finish(rich,r,bump(fine,.00045,.19,bump(height,.0014,.26)))
    setup('incised','Punch cut / oxidised',(.008,.007,.004),.75,.2)
    arrange()
