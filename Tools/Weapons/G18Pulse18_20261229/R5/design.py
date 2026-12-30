"""P18 R5. User-marked skin areas and four exterior details, in concept-image coordinates."""
from paths import TOOL,WORK
import sys
sys.path.insert(0,str(TOOL.parent))
from R4.design import *
sys.path[:0]=[str(TOOL),str(TOOL.parent/'R4')]
MAT.update({
 'SwitchWell':('0b0d0f',.48,0,0),
 'SwitchDLC':('222326',.395,0,0),
 'SwitchSteel':('414144',.362,0,0),
 'SwitchCap':('3c3d40',.37,0,0),
 'SwitchEdge':('989996',.3,1,0),
 'SwitchGlint':('b4b4b3',.254,1,0),
 'SwitchBed':('3e3e40',.415,0,.42),
 'SwitchFoot':('212226',.411,0,0),
 'SwitchTooth':('25262a',.40,0,0),
 'SwitchFlank':('55585b',.355,0,0),
 'ButtonBody':('202125',.41,0,0),
 'PivotBlack':('121317',.425,0,0),
 'PivotFace':('39393b',.39,0,0),
 'PivotEdge':('58595b',.34,1,0)})
def retired(p):
    name=split_label(p['name'])
    if name in ('Pin recess','Flush pin','Seat edge'):
        return mid([v[0] for v in p['v']])<800
    return name in ('Bolt shoulder','Stop ledge','Release','Release seat','Release rib',
                    'Catch seat','Catch','Catch rib','Magazine button','Magazine button rib','Magazine button seat')
PARTS[:]=[p for p in PARTS if not retired(p)]
old_count=len(PARTS)
# R3 sight marks, hand pads, apertures, surface lettering and lens layers retain their identity.
def classify(p):
    if p['group'] in ('01_Slide','02_Nose','03_FrontTrim','04_Selector','06_Reflex','13_Sensor'):
        return 'Lacquer'
    if p['group']=='07_Frame' and split_label(p['name']) not in ('Guard','Guard moulding','Index pad','Index recess'):
        return 'Lacquer'
    if p['name']=='Palm contour':return 'TopBand'
    return 'Original'
for p in PARTS:p['finish_zone']=classify(p)
group('07_Frame')
# The left-hand sketch uses a softly radiused angular socket, not a rectangular pad.
incline=path((654.5,231.5),(655,225,664,224,674,224),(695.6,223.6),
             (702,224,707,226,709.1,233.2),(718.8,263.7),(722.2,270.5,710.5,275.8,698,276.3),
             (688.5,276.5,673,272.8,665.6,267.3),(661.3,264.3,656.4,244.6,654.5,231.5))
pivot=(687.85,250.75)
def turn(g,ang,org):return rotate(g,ang,origin=org)
def lever(g):return turn(g,72.3,pivot)
def localrect(x,y,w,h,r,org=pivot):
    return R(org[0]+x-w/2,org[1]+y-h/2,w,h,r)
slotpath=lever(localrect(0,0,34.35,10.82,1.12))
# Turn the shoulder inward toward the top and bottom contours. Its centre remains level.
def ramp_edge(g,face_z,name,mat,depth=2.65):
    # Shared, smooth perimeter loops avoid a separate bright outline across the front.
    ring=list(g.exterior.coords)[:-1];mx,my=g.centroid.coords[0]
    pts=[]
    for t,z in [(1.,-depth),(.998,-depth*.69),(.989,-depth*.4),(.97,-depth*.23),(.943,-depth*.058),(.913,0)]:
        pts.append([(mx+t*(x-mx),my+t*(y-my),face_z+z) for x,y in ring])
    swept(name,pts,mat,axis='side',shape=rings(g))
ramp_edge(incline,61.91,'Pedestal return','SwitchBed',4.62)
inset=scale(incline,.92,.92,origin='centroid')
part('Slanted pedestal',inset-slotpath,58.5,62.08,'SwitchBed',.33)
part('Lever socket',slotpath.buffer(.42),55.2,60.9,'SwitchWell',.56)
part('Release inner frame',slotpath-slotpath.buffer(-.79),58.6,62.64,'SwitchDLC',.34)
part('Release tab long face',lever(localrect(.04,0,32.35,8.72,.94)),59.3,62.33,'SwitchWell',.68)
part('Release upper shoe',lever(localrect(-9.3,0,14.95,8.94,.85)),61.4,63.39,'SwitchWell',.54)
# Each crest has its own ramp and narrow polished edge. The lower half stays black and smooth.
for k,x in enumerate([-15.,-9.25,-3.5]):
    part('Release flute %d'%k,lever(localrect(x+.45,0,3.5,8.42,.62)),62.4,65.1,'SwitchSteel',.71)
    part('Release catchlight %d'%k,lever(localrect(x-.19,0,1.24,7.88,.38)),64.74,65.52,'SwitchGlint',.33,level=2)
part('Release end chamfer',lever(localrect(17.07,0,.79,9.95,.33)),62.04,62.76,'SwitchEdge',.25,level=2)
# Rear-side cover has no operating tab in the reference family.
part('Blind cheek',incline,-60.8,-54,'SwitchBed',1.62)
# Two different seat diameters and rim depths. The visible face has a shallow crown.
def pivotcap(x,y,r,inner,depth,key):
    pair(key+' recess',C(x,y,r,64),depth-4.6,depth+.63,'PivotBlack',.44)
    annulus(key+' dark annulus',x,y,[(inner-.21,depth+.46),(inner,depth+1.73),
        (inner+.68,depth+1.96),(r-.56,depth+1.34),(r,depth+.45),(r-.26,depth-.39),
        (inner-.45,depth-.58)],'SwitchWell',seg=64)
    annulus(key+' rim',x,y,[(r-.73,depth+.94),(r-.55,depth+1.17),
        (r-.245,depth+1.04),(r+.035,depth+.53),(r-.32,depth+.25)],'PivotEdge',seg=64,level=2)
    for s in (1,-1):
        lat=[(1.,-.2),(.998,.72),(.95,1.12),(.87,1.37),(.70,1.49),(.42,1.53),(.12,1.56)]
        rs=[[(x+inner*q*math.cos(t),y+inner*q*math.sin(t),s*(depth+h))
             for t in np.arange(48)*math.tau/48]for q,h in lat]
        swept(key+' dish',rs,'PivotFace',axis='side',shape=rings(C(x,y,inner,48)))
pivotcap(762.8,234.05,6.85,5.31,57.35,'High pin')
pivotcap(751.93,263.03,10.22,6.45,58.44,'Low pin')
# The upper catch rests above a fixed scalloped ledge with an open centre.
ledge=path((827.9,247.4),(836.9,247.1),(838.6,250.6,842.1,254.,849.1,254.25),
           (877.4,254.18),(883.45,254.1,887.8,252.,888.78,247.25),(897.,247.23),
           (897.2,257.75,893.15,264.62,886.58,265.1),(837.9,265.1),
           (832.75,265.1,829.75,258.85,827.9,247.4))
part('Catch scalloped ledge',ledge,52.7,62.17,'SwitchFoot',1.92)
lip=path((828.25,247.17),(837,247.1),(838.6,250.6,842.1,254.,849.1,254.25),
         (877.4,254.18),(883.45,254.1,887.8,252.,888.78,247.25),(896.9,247.23),
         (895.94,249.2),(889.9,249.3),(886.,256.3,880.,256.5,875.5,256.51),
         (848.,256.55),(840.4,256.5,838.,254.8,835.66,249.26),(828.85,249.45))
part('Catch ledge upper bevel',lip,60.45,62.6,'SwitchCap',.44,level=2)
def ridge_curve(points,depths,name,material):
    # The bright part runs along the upper tangent, fading into the wide lower return.
    section=[]
    for x,y in points:
        section.append([(x,y+dd,d)for dd,d in depths])
    swept(name,section,material,level=2)
arc=[(829,247.56),(833.,247.5),(836.75,247.5)]
for q in np.linspace(.08,1,18):
    arc.append((836.76+11.7*q,247.5+6.99*(1.-(1.-q)**2.62)))
arc+=[(855,254.62),(874.83,254.58)]
for q in np.linspace(.02,.99,18):
    arc.append((875+13.91*q,254.57-7.05*q**2.65))
arc+=[(889.6,247.5),(895.9,247.5)]
ridge_curve(arc,[(-.08,61.2),(0,62.32),(.38,62.87),(.84,62.94),(1.1,62.46),(1.44,61.54)],'Cradle rolled lip','SwitchEdge')
group('07_Frame','WPN_SlideRelease')
hub=(863.55,235.4)
def catch(g):return turn(g,-1.4,hub)
part('Catch root',catch(localrect(0,.14,43.65,31.73,6.7,hub)),53.5,63.6,'SwitchWell',1.92)
contour=path((842.1,221.2),(872,221.15),(872,224.75),(879.7,224.75),
             (883.4,224.75,884.55,228.1,884.55,231.1),(884.55,239.2),
             (884.55,244.2,881.6,246.95,877.5,246.95),(849.35,246.95),
             (844.8,246.95,842.1,243.9,842.1,239.35))
part('Catch undercut',catch(contour),60.5,67.85,'SwitchDLC',1.39)
part('Catch raised tab',catch(localrect(-5.65,-11.16,29.1,6.49,1.32,hub)),66.1,69.23,'SwitchSteel',.86)
part('Catch bevel top',catch(localrect(-5.65,-11.65,28.56,1.95,.55,hub)),68.6,69.72,'SwitchGlint',.37,level=2)
for i,(offset,width) in enumerate([(-4.5,40.04),(1.25,40.23),(6.75,38.35)]):
    part('Catch step %d'%i,catch(localrect(0,offset+.69,width,4.88,1.05,hub)),66.82,70.2,'SwitchSteel',.8)
    part('Catch bevel %d'%i,catch(localrect(-.18,offset-.15,width-.99,1.06,.45,hub)),69.84,70.57,'SwitchEdge',.30,level=2)
    part('Catch valley %d'%i,catch(localrect(0,offset+2.48,width-1.77,.83,.33,hub)),69.,70.12,'SwitchDLC',.20,level=2)
# Closely spaced vertical flutes following the diagonal magazine key's outline.
group('09_Grip','WPN_MagRelease')
hub=(860.,357.)
def button(g):return turn(g,-17.65,hub)
# Buttressed seat follows the host at the bottom and terminates at a clean reveal.
def bed(x,y,d):
    return (x,y,palm_depth(x,y)-3.1 if d<55 else d)
part('Key mount',button(localrect(-.26,-.87,51.32,36.38,4.68,hub)),46,63.54,'SwitchWell',1.29,warp=bed)
part('Key collar',button(localrect(.22,.06,49.92,33.60,3.43,hub)),60.6,66.5,'SwitchDLC',1.4)
part('Key face',button(localrect(.15,.39,47.89,31.02,2.5,hub)),64.1,68.71,'ButtonBody',1.04)
# Each chamfer turns from a black face to a narrow reflective flank. Ends stop at the rim.
for j,x in enumerate((-20.25,-16.,-11.5,-7.25,-2.5,2.25,6.75,11.25,16.,20.83)):
    h=28.82-1.96*(abs(x)/20.83)**5
    part('Key fin %02d'%j,button(localrect(x+.25,.5,3.94,h,.84,hub)),67.84,70.33,'SwitchTooth',.62)
    part('Key polished flank %02d'%j,button(localrect(x-.41,.29,.89,h-.78,.36,hub)),69.76,70.49,'SwitchFlank',.23,level=2)
    part('Key crown %02d'%j,button(localrect(x-.07,-h*.5+1.06,2.8,1.04,.38,hub)),69.65,70.57,'SwitchGlint',.27,level=1)
for p in PARTS[old_count:]:
    p['finish_zone']='Control'
if __name__=='__main__':
    WORK.mkdir(exist_ok=True,parents=True)
    (WORK/'irons.json').write_text(json.dumps(dict(parts=IRON,center=Y)))
    (WORK/'solids.json').write_text(json.dumps(dict(materials=MAT,parts=PARTS),separators=(',',':')))
    print('R5:',len(PARTS),'solids;',len(PARTS)-old_count,'detail parts')
