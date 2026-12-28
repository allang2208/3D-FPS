"""Assemble only the battle form. Outputs are isolated from the R6 day outfit."""
from pathlib import Path
import sys
kit=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(kit/'Atelier'),str(kit/'Shell')]
from needle import *
import armour,leather,scutes

def hide_uv(q):
    # Arc length on the midline, real distance around the rolled cross-section.
    h=np.r_[0,np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=2).mean(1))]
    w=np.r_[0,np.cumsum(np.linalg.norm(np.diff(q,axis=1),axis=2).mean(0))]
    return np.stack(np.meshgrid(w/16,h/16),-1)
def waist(hull):
    phi=np.linspace(-np.pi,np.pi,145)
    x=14.6*np.sin(phi)
    height=scutes.belt_height(x)
    rings=[]
    for t,r in [(0,-.21),(0,0),(.05,.12),(.132,.18),(.42,.21),(.872,.18),(.95,.12),(1.,0),(1.,-.21)]:
        z=height+3.37*(.5-t)
        clearance=.53+.60*np.maximum(0,np.cos(phi))**.48
        if 'ranks' in globals():
            clearance=1.252+.105*np.cos(phi)
        p,D=hull.at(phi,z,clearance+r)
        rings.append(p)
    q=np.array(rings);wt=basis.coat.wt(q)
    sheet(q,wt,hide_uv(q),grid(*q.shape[:2]),4,'Waist')
    for j in (3,-4):
        stitch('Waist_thread',q[j]+.056*D,wt[j],.038,'Book',.468)
        thin_tube('Rolled_hide_edge',q[j-1 if j==3 else j+1]+.018*D,.047,wt[j],'Leather',5)
    i=61
    C=q[4,i];axis=unit(q[4,i+1]-q[4,i-1])
    upaxis=unit(q[1,i]-q[7,i])
    N=unit(np.cross(upaxis,axis));upaxis=unit(np.cross(axis,N))
    R=np.stack([axis,N,upaxis],1)
    clasp_frame('Waist',C+.225*N,R,2.26,1.92,wt[4,i],.155)
    for j in [66,69,72,75]:disc('Waist_punch',q[4,j]+D[j]*.005,D[j],.127,.046,wt[4,j],'Sole',10)
    for j in (i-5,i+5):
        centre=q[4,j]
        hardware('Belt_keeper',centre+.205*D[j],[.438,.145,1.89],wt[4,j],'Boot',R,bevel=.097)
def seat(q,sg):
    # The upper part of the sling actually runs behind the two layers of wool.
    # Pull the centre-line clear of the scales without following the cape overhang.
    if sg>0:
        stations=[(94,15.9),(98,15.63),(101,15.55),(106,15.75),(110,15.99),(114,16.6),
                  (117,17.92),(120,19.15),(122,19.34),(124,19.02),(126,17.54),(129,15.47)]
    else:
        stations=[(94,9.17),(99,8.18),(105,8.33),(109,8.99),(115,10.19),(120,11.75),(126,12.77)]
    points=np.asarray(stations)
    z=q[:,3,2].copy()
    C=q[:,3].copy()
    C[:,1]+=smooth((z-93.2)/4.9)*(sg*PchipInterpolator(*points.T)(z)-C[:,1])
    slope=unit(np.gradient(C,axis=0))
    face=np.broadcast_to([0.,sg,0.],C.shape)
    wide=unit(np.cross(face,slope))
    N=unit(np.cross(slope,wide))
    section=np.array([[-1.34,-.39],[-1.34,-.15],[-1.23,-.051],[0,0],[1.23,-.051],[1.34,-.15],[1.34,-.39],[-1.34,-.39]])
    replacement=C[:,None]+wide[:,None]*section[None,:,0:1]+N[:,None]*section[None,:,1:2]
    if 'ranks' in globals():
        addition=.48 if sg>0 else 1.11
        replacement[:,:,1]+=sg*addition*smooth((z-92)/4.5)[:,None]*(1-smooth((z-109.)/9.))[:,None]
        if sg<0:replacement[:,:,1]-=1.195*np.exp(-((z-116.4)/3.91)**2)[:,None]
        replacement[:,:,1]+=sg*globals().get('strap_clearance',0.)*np.exp(-((z-101.3)/6.5)**2)[:,None]
    return q+smooth((z-94.)/6.)[:,None,None]*(replacement-q)
def belts_and_uv(front,back):
    # Remap all long straps before the edge seams and fittings are attached.
    leather.sling(front,back,True,globals().get('strap_rail',seat))
    for j,(p,w,uv,tri,slot,tag) in enumerate(M.parts):
        if tag in ('Strap_front','Strap_back','Flap_tab'):
            q=p.reshape(-1,7 if tag=='Flap_tab' else 8,3)
            M.parts[j]=(p,w,hide_uv(q).reshape(-1,2),tri,4,tag)
        elif tag in ('Saddlebag','Bag_flap','Pouch_ear','Pencil_sleeve'):
            # Local-planar leather on the flap, full perimeter mapping on the gusset.
            if len(p)%11:continue
            q=p.reshape(11,-1,3)
            a=uv.reshape(11,-1,2).copy()
            radius=7.36 if tag in ('Saddlebag','Bag_flap') else .69
            depth={'Saddlebag':8.26,'Bag_flap':4.53,'Pouch_ear':2.1}.get(tag,3.)
            a*=[radius/8,depth/8]
            ids=np.arange(len(q)*q.shape[1]).reshape(11,-1)
            for lo,hi in [(0,3),(3,6),(6,10)]:
                v=ids[lo:hi+1]
                coords=hide_uv(q[lo:hi+1]) if lo==3 else a[lo:hi+1]
                sheet(q[lo:hi+1],w[v],coords,grid(*v.shape)[:,::-1],4,tag+'_hide')
            M.parts[j]=None
    M.parts[:]=[p for p in M.parts if p is not None]
def trim():
    # Bindings and covered fastening. Leave an unobstructed opening for the split tabard.
    p,w,n=M.all_layers['Coat']
    for j in (2,-3):
        line=p[53:,j]+n[53:,j]*.181
        stitch('Coat_binding',line,w[53:,j],.041,'Book',.55)
    p,w,n=M.all_layers['Mantle']
    for j in (-2,-3):
        line=p[j]+n[j]*.057
        stitch('Mantle_edge',line,w[j],.035,'Book' if j==-2 else 'Stitch',.525)
    p,w,n=M.all_layers['Scarf']
    for h in (1,-2):
        thin_tube('Scarf_roll',p[h]+.052*n[h],.075,w[h],'Book',6)
    stitch('Scarf_edge',p[-3]+.062*n[-3],w[-3],.025,'Leather',.41)
M.parts=[];M.all_layers={}
for key in charts:M.all_layers[key]=M.dress(key,True,True)
basis.coat=basis.Section(['Coat','Tunic']);basis.cape=basis.Section(['Mantle'])
basis.underlays();basis.face_insert();M.fingers();armour.gauntlets()
wraps();patchwork(True,globals().get('pocket_shift',(0.,0.)))
M.parts[:]=[part for part in M.parts if part[-1] not in ('Linen_ridge','Waxed_loop','Horn_button','Button_face','Button_hole')]
trim()
for side in (1,-1):globals().get('bootmaker',leather.boots)(side)
hull=scutes.set_scales(globals().get('ranks'))
waist(hull)
bag_begin=len(M.parts)
front,back=leather.case()
if 'bag_position' in globals():
    front,back=bag_position(bag_begin,front,back)
belts_and_uv(front,back)
if 'complete' in globals():complete(hull)
M.export('WhiteDragon')
