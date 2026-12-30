"""P18 R4 / exact R3 iron set, local conformal details, glazing and edge tooling."""
from paths import TOOL,WORK
import sys
sys.path.insert(0,str(TOOL.parent))
from R3.design import *
sys.path.insert(0,str(TOOL))  # Resolve the current paint masks before the historical family file.
from R2.design import face as palm_depth
# All faces in this design live in the original art's coordinate system.
MAT.update({
'void':('131619',.71,0,1),'graphite':('2f3033',.475,0,2.1),'core':('242528',.51,0,1.8),
'elastomer':('28292c',.605,0,4.5),'steel':('595858',.405,1,1.55),
'machined':('777874',.29,1,1.6),'black':('464747',.431,1,1.6),'edge':('949495',.31,1,1.5),
'slate':('515d60',.465,0,1.52),'fog':('787979',.36,1,1.55),'white':('c7c9c3',.42,0,1.25),
'signal':('eabe24',.414,0,1.3),'ochre':('c7971c',.34,1,1.35),'aqua':('48b6bf',.455,0,1.2),
'light':('65dfe4',.265,0,0),'glass':('5299a2',.12,0,0),'led':('08151a',.269,1,0),
'shadow':('191a1e',.54,0,1.7),'gasket':('0d0e10',.75,0,.7),
'pillar':('515051',.476,1,1.5),'gunmetal':('747777',.413,1,1.5),'crown':('777675',.355,1,1.2),
'spec':('a7a9a7',.23,1,1.2),'amber':('c89919',.435,0,1.4),'prism':('0f2831',.14,1,0),
'beadblast':('4d5659',.462,0,2.1),'cast':('35383b',.458,0,2.1),'glint':('979891',.26,1,.6),
'cut':('282a2b',.58,0,1.3),'nickel':('676761',.32,1,1.45),'turquoise':('0a3840',.19,1,.5),
'vapor':('18414d',.15,1,.5),'pit':('090b0d',.86,0,.6),'pad':('2c2c2f',.608,0,2.65),
'gold':('ecbd29',.348,0,1.45),'tempered':('434448',.471,0,1.4),
'blackglass':('081317',.22,1,.2),'lensdot':('46a7b0',.22,0,.1),
'stencil':('c5c8be',.49,0,1.0),'shadowsteel':('333334',.44,1,1.1),
'WornPVD':('48494b',.39,0,1.6)})
def mid(a):return sum(a)/len(a)
def split_label(name):
    return name[:-2] if name.endswith(('_L','_R')) else name
# Tighten fitting around the thumb scallop. Use surface-local seats for the back pin and front ridges.
for p in PARTS:
    name=split_label(p['name'])
    if p['group']=='05_Irons':continue
    if name in ['Pin recess','Seat edge','Flush pin'] and mid([v[0] for v in p['v']])>980:
        def seat(x,y,d):
            z=palm_depth(x,y)
            return x,y,math.copysign(z+.82+(abs(d)-60)*.87,d)
        p['v']=[seat(*v) for v in p['v']]
        p['bevel']=min(.42,p['bevel'])
        p['material']='shadow' if name=='Flush pin' else 'pit'
    if name=='Thumb tread':
        p['v']=[(x,y,math.copysign(palm_depth(x,y)+(1.38 if abs(d)>53 else -4.2),d)) for x,y,d in p['v']]
    if name=='Vertical backstrap':
        p['v']=[(x,y,math.copysign(min(abs(d),palm_depth(x,y)+1.4),d)) for x,y,d in p['v']]
    if name=='Clamp chamfer':
        p['material']='fog'
    if name=='Rail band':
        p['material']='black'
    if name in ('Window arch','Optic wall','Mount seat','Selector dial','Lever facet','Shoulder key','Module facet'):p['material']='tempered'
    if name in ('Lens recess','Index recess','Lens return'):p['material']='cut'
    if name=='Index pad':p['material']='elastomer'
    if name=='Lens rim':p['material']='pillar'
    if name in ('Haunch','Clamp face'):p['material']='beadblast'
    if name in ('Sole plate','Knurled heel','Vertical backstrap','Finger grip','Thumb tread'):p['material']='pad'
    if name in ('Module facet','Undershoe','Louvred mask','Rail spine'):p['material']='WornPVD'
    if name in ('Slotted floor','Slot floor','Guide end'):p['material']='pit'
    if name=='Signal blade':p['material']='gold'
    if name=='Shoe lip':p['material']='gunmetal'
    if name in ('OLED glass','Polarizer edge'):p['material']='blackglass'
    if name=='Sapphire':p['material']='glass'
    if name in ('Return','Sensor pin'):p['material']='lensdot'
    if name=='OLED rim':p['material']='nickel'
    if name in ('Slide lug','Traction flute','Shoulder key'):p['material']='cast'
    if name in ('Grip cut','Guide end'):p['material']='pit'
    if name=='Saddle foot':p['material']='core'
    if name=='Magazine skin':p['material']='shadowsteel'
    if name=='Press line':p['material']='shadow'
    if name=='Front trim':p['material']='steel'
# Deep polished throats behind the two banks of vents. Close the visual joins on the foreframe.
group('02_Nose',SLIDE)
for i in range(3):
    x=248+18*i
    a=slot(x,140,x+12,169.4,9.75,10)
    b=slot(x,222,x+14,192,9.75,10)&box(230,181,311,217.35)
    for hole in [a,b]:
        pair('Channel black',hole,47.9,49.5,'pit',.43,2)
        pair('Channel step',hole-hole.buffer(-.82),49.3,50.66,'shadowsteel',.24,1)
    pair('Vent wall glint',slot(x+4.25,140.8,x+13.7,163.3,.57),51,52.5,'gunmetal',.17,1)
pair('Front shoe seam',P(227,144,229,144,229,215,227,215),52.7,56.78,'gunmetal',.31,2)
pair('Front leading edge',slot(230.1,146.2,230.1,214.3,.77),56.07,56.86,'nickel',.21,1)
pair('Sleeve separation',P(356.7,144.4,358.7,144.4,358.7,167.2,375,180.8,375,217,373.4,217,373.4,181.7,356.7,168),54.7,56.92,'gasket',.38,2)
group('01_Slide',SLIDE)
# Chamfers around the display: inset enamel return, dark seal and a slim nickel highlight.
s=R(808.5,160.5,87,43.4,8.2)
pair('Display reveal',s.buffer(.99)-s.buffer(.05),55.1,56.28,'shadowsteel',.22,2)
pair('Glass rebate',s.buffer(-3.7)-s.buffer(-4.74),54.2,55.48,'tempered',.33,2)
pair('Glass upper return',slot(817,165,887,165,.56),54.9,55.47,'turquoise',.14,1)
pair('Case chamfer',slot(1067.5,148,1067.5,213,1.05),55.58,56.67,'WornPVD',.31,1)
# Three-stage control with knurled edge and a small engraved reference bar.
group('04_Selector','WPN_Safety')
annulus('Knob land',1006,184,[(20.8,65.05),(21.3,65.57),(22.8,65.54),(23.42,65.03),(22.84,64.49),(21.15,64.49)],'pillar',[1],64,2)
part('Lever polished bevel',slot(994.5,165,1023.5,194,.78),71.3,72.1,'nickel',.18,level=1)
part('Thumb pivot bed',soft(P(958.7,157,974,141.2,988,148.5,992,160,977,174),2.55),56.9,63.4,'shadowsteel',1.35)
for j in range(4):
    part('Selector keyway',slot(969+3.55*j,161+3.55*j,978+3.55*j,152+3.55*j,.86),68,71.39,'gasket',.25,level=1)
group('06_Reflex',SLIDE)
# Machined lens seat and internal, angled baffles behind the existing clear combiner.
for j in range(3):
    a=R(-44.9,58,89.8,52.7,10)-R(-43.1,59.7,86.2,49.8,9)
    part('Lens nesting lip',a,832+j*1.52,833.1+j*1.52,'shadowsteel' if j!=1 else 'gasket',.32,'end',2,warp=lambda x,y,d:(x+(75-y)*.18,y,d))
pair('Sight bottom gasket',soft(P(815,131,996,131,994,135,817,135),.7),52,57.1,'gasket',.63)
pair('Wing glint',slot(828,63.2,868.6,63.2,.66),58.82,59.6,'nickel',.18,1)
pair('Lateral bridge edge',slot(946,106.8,979,106.8,.78),56,56.94,'machined',.27,1)
for j in range(2):
    part('Saddle socket',C(953,(-1)**j*30,6.5),101.99,105.3,'shadowsteel',.69,'top',2)
    part('Saddle drive',C(953,(-1)**j*30,3.12,12),101.35,102.42,'gasket',.32,'top',1)
group('07_Frame')
pair('Back of bridge',soft(P(547,229,554,223,566,229,563,262,554,271,547,265),2.6),51.8,58.2,'graphite',1.2)
pair('Slide seam',slot(221,220,1071,220,2),43,48,'pit',.57,2)
pair('Dust cover gap',R(355.8,221,2.2,48,.78),51.5,53.8,'pit',.5,1)
pair('Dust cover lower return',slot(239,268.2,375,268.2,1.05),50,53.2,'steel',.33,1)
# Full-width lead-in. Old casting had a bright open joint between the clamp and the rail.
part('Rail shadow',soft(P(226,280,304,280,309,283,354,283,366,280,421,280,421,291,227,291),1.25),-35.5,35.5,'shadow',1.1)
group('13_Sensor')
pair('Cell barrel band',soft(P(229,292,236,286,240,286,240,397,232,397,228,383),1.8),53.2,59,'pillar',1.34)
pair('Sensor shoulder cut',slot(242.2,287.3,242.2,319,1.55),55,57.3,'black',.39,1)
pair('Bed fillet',soft(P(315,304,346,304,379,337,388,338,375,342,349,317,315,317),2.5),49,56.84,'beadblast',.86,2)
pair('Lamp clamp seam',slot(386,306,524,306,1.3),62,64.5,'gasket',.25,1)
# Blackened floors and edge catches in the three recessed clamp slots.
for i in range(3):
    x=402+18*i
    g=slot(x,294,x+13,277,7.6,8)
    pair('Clamp vent core',g,54.5,59.5,'pit',.83,2)
    pair('Clamp channel lip',slot(x+2.6,295.7,x+15.6,278.7,.76),60,62.66,'nickel',.17,1)
# Optical elements built from curved sections rather than painted circles.
def dome(name,z,d,r,h,axis,mat,side=1,n=40):
    lat=[(1.,-.16),(.999,.08),(.96,.27),(.875,.48),(.69,.72),(.43,.89),(.18,.985),(.065,1.)]
    def v(a,t,w):
        if axis=='end':return (d-h*w,z+r*t*math.sin(a),r*t*math.cos(a))
        return (263+r*t*math.cos(a),z+r*t*math.sin(a),side*(d+h*w))
    swept(name,[[v(a,t,w) for a in np.arange(n)*math.tau/n]for t,w in lat],mat,level=2)
for z in [315,368]:
    endcap('Lens crown',218.95,223,z,16.85,14.4,'nickel',b=.48,level=2)
    endcap('Dark seat',219,222,z,14.48,11.93,'gasket',b=.44,level=2)
    endcap('Iris',219.45,222,z,12.1,10.38,'turquoise',b=.4,level=2)
    dome('Convex optical glass',z,220.62,10.6,1.85,'end','vapor')
    for i in range(4):
        dr=i*math.pi/2+math.pi/4
        part('Retainer mark',C(15.55*math.sin(dr),z+15.55*math.cos(dr),.84,16),218.74,219.7,'black',.22,'end',1)
for s in (1,-1):
    dome('Sensor lens',336,60.33,6.95,1.57,'side','vapor',s)
    part('Reflector',C(262.6,335.8,1.18,20),s*61.61,s*62.18,'lensdot',.18,level=2)
annulus('Sensor fillet',263,336,[(7.1,60.6),(7.36,61.36),(7.98,61.1),(7.98,60.45)],'turquoise',seg=44)
group('12_Magazine',MAG)
pair('Floor bevel',slot(992,696.4,1071.4,670.45,1.46),53.2,54.36,'nickel',.61,1)
# Rebuild the magazine flare with rounded ends and continuous sections. Keep the R3 grip interface.
PARTS[:]=[p for p in PARTS if p['group']!='11_Heel']
group('11_Heel')
def flare(y,l,r,d):
    curve=[]
    for origin,a,phi in [(l+29,29,math.pi/2),(r-30,30,-math.pi/2)]:
        for angle in np.linspace(phi,phi+math.pi,21):
            curve.append((origin+a*math.cos(angle),math.sin(angle)*d))
        for f in np.arange(1,32)/32:
            curve.append((l+29+(r-l-59)*(f if phi>0 else 1-f),-d if phi>0 else d))
    result=[]
    for x,z in curve:
        dip=14.7*math.exp(-((x-1095)/14.5)**2)*max(0,1-(y-594)/31)
        result.append((x,y+dip,z))
    return result
profile=[(593.8,903,1117,56.3),(594.2,900,1119,59.6),(595.1,899,1121,61.8),
         (596,898.5,1121.6,62.4),(616,890,1127.3,64.95),(619.5,888.6,1128.3,65.38),
         (621,888.65,1128.4,65.8),(624.2,889,1127.4,65.5),(628.2,892,1123.4,62.5),
         (630.1,897.2,1119.7,58.4),(630.5,900,1117,57.)]
swept('Cuff flare',[flare(*a)for a in profile],'gunmetal')
pocket=soft(P(971,607,1049,607,1065,624,956,624),1.76)
pair('Cuff inset',pocket,61.6,66.25,'shadow',1.18)
pair('Cuff return',P(961,620,1060,620,1063,623.7,958,623.7),65.8,66.89,'steel',.47,2)
pair('Cuff inner lip',slot(970,620.3,1058,620.3,.89),66.65,67.11,'machined',.2,1)
# Exposed return bevels, locating shoulders, seam and the dark reveal under the optic.
group('06_Reflex',SLIDE)
pair('Bevel rail',slot(943,105.8,983,105.8,1.4),54.5,57.05,'fog',.38,1)
pair('Saddle tracer',slot(882,116,929,116,1.38),59.4,60.1,'WornPVD',.29,2)
pair('Heel of saddle',P(981,105,991,105,995,112,995,117),54.4,57,'gunmetal',.57,2)
group('02_Nose',SLIDE)
endcap('Mouth shoulder',223,228,170,29,0,'pillar',0,.95)
endcap('End sleeve',219.6,225,176,26.65,24.38,'gunmetal',0,.69)
group('07_Frame')
pair('Cover shoulder',slot(226,224.3,357,224.3,.77),52.3,53.33,'WornPVD',.31,2)
group('13_Sensor')
pair('Pod rim',slot(397,266,519,266,1.22),62.8,64.77,'nickel',.33,2)
pair('Pod toe light',slot(393,336.4,534,336.4,.85),56.7,57.55,'machined',.27,2)
if __name__=='__main__':
    WORK.mkdir(exist_ok=True,parents=True)
    (WORK/'irons.json').write_text(json.dumps(dict(parts=IRON,center=Y)))
    (WORK/'solids.json').write_text(json.dumps(dict(materials=MAT,parts=PARTS),separators=(',',':')))
    print('R4',len(PARTS),'solids',flush=True)
