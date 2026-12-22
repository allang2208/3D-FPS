"""Keep FC's remeshing, physical seam graph and rest lengths; lay its panels on the 3D form."""
from layout import *
from scipy.ndimage import map_coordinates
import numpy as np,json
dest=OUT/'Pattern';guides=np.load(A/'Arrangement.npz')
state=json.loads((dest/'CuttingBoard.json').read_text());meta=json.loads((dest/'Coord.json').read_text())
x=np.array(state['state']['x']);posed=np.zeros_like(x);uv=np.zeros((len(x),3));dress=np.zeros_like(x)
ops=[]
for i,(name,piece) in enumerate(meta.items()):
    x0,y0=piece['offset'];key=piece['key'];g=guides[key];closed=key not in ('Veil','Cape')
    if closed:g=np.concatenate((g,g[:,:1]),axis=1)
    mask=(x[:,0]>x0-.00001)&(x[:,0]<x0+1.6)&(x[:,1]<y0+.00001)&(x[:,1]>y0-1.80)
    u=x[mask,0]-x0;v=y0-x[mask,1]
    h=np.interp(v,piece['length'],piece['knots'])
    xn=(u-max(piece['w'])/2)/np.interp(v,piece['length'],piece['w'])+.5
    s=np.clip(xn,0,1)
    u0,u1=piece['start'],piece['end'];s0=s*(u1-u0)+u0
    uv[mask]=np.stack([h,s0,np.full(len(v),i)],-1)
    # Leave a finite initial sewing gap so the edge constraints actually draw panels together.
    gap=.016 if piece['n']>2 else .010 if piece['n']==2 else .009
    sx=(gap+(1.-2*gap)*s)*(u1-u0)+u0
    loc=np.stack([map_coordinates(g[...,j],[h*(len(g)-1),sx*(g.shape[1]-1)],order=1,mode='nearest') for j in range(3)],1)
    dress[mask]=loc
    # Sew the torso and two skirts on a common form. The small components
    # have individual sewing mandrels to keep their exposed edges separate.
    phi=(sx-.5)*2*np.pi
    if key in ('Gown','Bodice','Surcoat'):
        if key=='Bodice':
            z=1.622-.376*h
            rx=np.interp(h,[0,.16,.45,.8,1],[.102,.22,.196,.155,.144])
            ry=np.interp(h,[0,.16,.45,.8,1],[.091,.13,.15,.123,.115])
        else:
            inner=key=='Gown'
            z=(1.237 if inner else 1.227)-h*(1.188 if inner else .826)
            rx=np.interp(z,[0.,.72,.975,1.1,1.245],[.37,.241,.224,.202,.148])+(0 if inner else .024)
            ry=np.interp(z,[0.,.72,.975,1.1,1.245],[.335,.175,.171,.166,.113])+(0 if inner else .024)
        centre=np.interp(z,[0,.93,1.22,1.35,1.43,1.57],[.033,.037,.008,.011,.023,.054])
        tighten=np.clip(1.-abs(z-1.233)/.089,0.,1.)
        small=.0 if key!='Surcoat' else .013
        rx=rx+.011-(.018+small)*tighten
        ry=ry+.014-(.021+small)*tighten
        # Resample the ellipse by arc length instead of distributing each paper
        # interval by angle. Avoid stretching the front and rear waist darts.
        target=phi.copy()
        for _ in range(4):
            arc_scale=(rx-ry)/(rx+ry)
            phi=target-.5*arc_scale*np.sin(2*phi)+.0625*arc_scale**2*np.sin(4*phi)
        loc=np.stack([rx*np.sin(phi),centre-ry*np.cos(phi),z],1)
    else:
        keys=list(guides.files);j=keys.index(key)
        width=np.interp(h,piece['knots'],piece['w'])*piece['n']
        arc=2*np.pi if closed else 3.55
        radius=width/arc
        ang=phi*arc/(2*np.pi)
        loc=np.stack([1.32+.87*(j%5)+radius*np.sin(ang),1.16*(j//5)-radius*np.cos(ang),1.7-v],1)
    posed[mask]=loc[:,[0,2,1]]*[1,1,-1]
    # Pin through the native tool. Structured pieces keep their sewing landmarks.
    pivot={'Gown':.008,'Surcoat':.01,'Bodice':.205,'Veil':.145,'Cape':.09,'Cap':.6,'Sash':.04,'Brow':.025,'Yoke':.05,'Neck':.05}.get(key,.10)
    r=.033 if key in ('Gown','Surcoat','Bodice','Veil','Cape') else .031
    if key in ('Sash','Neck','Brow','Yoke','Cap'):r=.027
    if key in ('Bodice','Gown','Surcoat'):r=.032
    if key=='Surcoat':
        pivot=0.
        r=.018
    if key=='Cap':pivot=.33
    ops.append(dict(tool='pin',piece=name,action='add',at_cm=[max(piece['w'])*50,100*np.interp(pivot,piece['knots'],piece['length'])],radius_cm=r*100))
state['state']['x']=posed.tolist()
state['avatar_path']=(dest/'Form.obj').as_posix()
state['state']['v']=np.zeros_like(x).tolist()
(dest/'Mandrels.json').write_text(json.dumps(state))
np.savez_compressed(A/'PanelMap3.npz',paper=x,rest=posed,uv=uv,dress=dress)
ops.extend([dict(tool='simulate',seconds=6.75,until_settled=True),dict(tool='save_project',name='Habit_R3.fcraft'),dict(tool='export_garment',format='obj',name='Habit_R3_Sewn')])
(dest/'AtelierOps.json').write_text(json.dumps(ops))
