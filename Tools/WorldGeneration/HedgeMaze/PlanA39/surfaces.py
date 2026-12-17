# Material values for a still at 7.5 s. Use the original spectral and caustic data.
clock=7.5
atlas=project/'SourceAssets/ClearwaterNative20260926/T_ClearwaterCausticsAtlas.png'
spectrum=project/'SourceAssets/ClearwaterWater20260926/waves.json'
waves=json.loads(spectrum.read_text(encoding='utf8'))['waves']
def material(k,label,*args):
    m=setup(k,label,*args);m.name='T3  |  '+label
    return m
def caustic():
    # Atlas frame 4 of 32, Blender texture coordinates start at lower left.
    uv=xyz_math('FRACTION',scaled(coords['Object'],1/.84),(0,0,0))
    uv=xyz_math('ADD',xyz_math('MULTIPLY',uv,(503/4096,503/2048,0)),((2048+4.5)/4096,(1536+4.5)/2048,0))
    return xyz_math('ADD',scaled(tex(atlas,True,uv),.72),(1,1,1))
def mineral(k,dye,submerged=False):
    material(k,k,dye,.49)
    v=coords['Object']
    src_img=next(n.image for n in mats['grey'].node_tree.nodes if n.type=='TEX_IMAGE' and '00A' in n.image.name)
    n=nn('TexImage',image=src_img);n.projection='BOX';n.projection_blend=.24
    arg(n,0,scaled(v,1.72))
    val=n.outputs[0]
    stone=mul(dye,add(.49,product(component(val,0),2.76)))
    cloudy=noise(4.6,6,.65,.26)
    grain=noise(96.,4)
    stain=ramp(add(cloudy,product(sub(grain,.5),.36)),(.50,.0),(.68,.65),(.84,1.))
    c=combine(stone,mul(stone,(.32,.56,.32)),stain)
    h=component(v,2)
    tide=ramp(add(add(h,.338),product(sub(cloudy,.5),.145)),(.001,1.),(.057,.65),(.087,.0))
    wet=ramp(add(add(h,.330),product(sub(cloudy,.5),.16)),(.02,1.),(.126,.39),(.198,.0))
    c=mul(c,sub(1.,product(wet,.42)))
    if not submerged:c=mul(c,combine((1.,1.,1.),(.44,.72,.335),tide))
    fleck=noise(48.,4,.714)
    grain_mask=ramp(add(cloudy,product(sub(fleck,.54),.81)),(.29,.18),(.47,.78),(.65,1.21),(.74,.77))
    c=mul(c,grain_mask)
    if submerged:
        c=mul(mul(c,caustic()),(.31,.309,.36) if k in ('pearl','biscuit') else (.19,.209,.218))
    else:
        moss=noise(2.02,5,.71,.48,xyz_math('MULTIPLY',v,(2.14,2.14,.63)))
        dirt=ramp(add(moss,product(sub(fleck,.54),.63)),(.49,0.),(.64,.42),(.746,.88))
        c=combine(c,(.027,.040,.011),dirt)
    rough=add(sub(.494,product(wet,.235)),product(sub(grain,.5),.47))
    if not submerged:
        arg(bs,'Coat Weight',add(.19,product(wet,.31)));arg(bs,'Coat Roughness',.15)
    finish(c,rough,bump(grain,.0023,.5,bump(component(val,0),.028,.49,bump(cloudy,.008,.51))))
for key,dye in [('chalk',(.263,.254,.218)),('ash',(.115,.123,.117)),('lintel',(.162,.155,.134)),('wet',(.097,.111,.104))]:
    mineral(key,dye)
for key,dye in [('ink',(.046,.089,.103)),('smalt',(.072,.158,.206)),('jade',(.086,.211,.199)),('pearl',(.52,.477,.337)),('aqua',(.131,.276,.29)),('indigo',(.036,.059,.089)),('biscuit',(.38,.338,.251))]:
    mineral(key,dye,True)
material('inlaid','Sunken patinated brass',(.09,.061,.024),.53,.58)
finish(ramp(noise(11.,5,.641),(.35,(.027,.044,.039)),(.57,(.121,.095,.045)),(.7,(.197,.140,.076))),.44,bump(noise(75.),.005,.34))
material('verde','Rain-washed verdigris',(.1,.21,.165),.38,.65)
pat=ramp(add(noise(8.1,5,.72,.14),product(sub(noise(132.),.5),.43)),(.22,(.116,.07,.026)),(.39,(.084,.089,.056)),(.48,(.023,.069,.061)),(.61,(.064,.19,.149)),(.76,(.212,.31,.194)))
finish(pat,add(.22,product(noise(31.),.34)),bump(noise(137.),.0012,.44))
# Build true dielectric surfaces. Atlas modulates the real stone albedo under the water.
def clear(k,label,rough,absorption,scatter):
    m=material(k,label,(.91,.99,1.),rough)
    g=nn('BsdfGlass');arg(g,'Color',(.997,.999,1.,1.));arg(g,'Roughness',rough);arg(g,'IOR',1.3335)
    arg(output,'Surface',g.outputs[0])
    if absorption:
        medium=nn('VolumeCoefficients')
        arg(medium,'Absorption Coefficients',tuple(p*100 for p in absorption))
        arg(medium,'Scatter Coefficients',tuple(p*100 for p in scatter))
        arg(medium,'Anisotropy',.66);arg(output,'Volume',medium.outputs[0])
        m['absorption per cm']=list(absorption);m['scattering per cm']=list(scatter)
    m['UE parent']='/Game/Props/RomanFountain20260917/Materials/M_FountainWaveWaterV3'
    m['spectrum']='ClearwaterWater20260926 / waves.json'
    m['frame_s']=clock
    m['native wave scale']=.145
    nt.nodes.remove(bs);arrange()
clear('pool','Clearwater • receiving pool',.044,(.004,.00074,.00088),(.00028,.00052,.00068))
clear('shallow','Clearwater • A32 cloister font',.055,(.019,.0056,.0078),(.00085,.0018,.00215))
mats['shallow']['UE instance']='/Game/Dungeons/HedgeMaze/PlanA32/Materials/MI_HM_A32_ClearwaterFont'
clear('jet','Clearwater • falls',.086,None,None)
material('air','Microbubbles',(.70,.84,.82),.23)
arg(bs,'Transmission Weight',.49);arg(bs,'IOR',1.21);arrange()
