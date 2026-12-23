"""V45. Loaded right hand, extension through the heels, drive down and recover.
Rig in centimetres (-Y forward). The stone remains a runtime Chaos body.
Uses the V41 skeleton, FK and planted-sole helpers without editing earlier recipes.
"""
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'TenBeats'))
import author as rig
rig.frames(841)
from author import (a,b,f,N,q,ref,fk,loc,mv,unit,length,tr,rot,dot,stack,put,line,track,turn,guide,normal,
    solve_legs,envelope,pulse,base_pose,left_guard,complete,articulate,write,mix,root,eye,kron,
    diags,vstack,np,least_squares,sole,surface,parents)
def support_legs(m,src):
    skin=surface('unbound')
    feet={}
    for side in 'lr':
        right=side=='r'
        enter=envelope(12,46) if right else envelope(44,69)
        exit=envelope(777,808) if right else envelope(797,829)
        moved=enter-exit
        h=(np.sin(np.pi*enter)**2+np.sin(np.pi*exit)**2)*17.
        anchor=loc(src,'foot_'+side)+moved[:,None]*([-22.,-51.,0.] if right else [7.,-28.,0.])
        roll=h*.38
        feet[side]=sole(side,anchor,roll,roll*.55,moved*(-15. if right else -9.),h,skin)
    solve_legs(m,feet,src)

def channel_body(src):
    m={'root':src['root']}
    # The waist loads before the shoulder. Heel pressure goes through the
    # knees and the trunk rises before the bottom of the stone comes clear.
    hip=track([(0,0,0,0),(18,-10,2,-15),(28,-21,-3,-23),
        (39,-2,5,-4),(53,-19,-11,-26),(64,-31,-24,-45),
        (71,-32,-27,-48),(85,-21,-14,-17),(97,-10,0,3),(104,-8,1,3),
        (110,-13,-6,-7),(118,-25,-24,-35),(123,-30,-28,-51),(127,-27,-22,-42)],
        [(-28,-8,-3,-13),(-17,5,5,-21),(-10,-1,-1,-14),(-3,-17,-15,-20),
         (2,-21,-20,-26),(9,-16,-15,-20),(20,-6,-3,-13)],
        [(735,-5,-4,-12),(758,4,5,-5),(789,-12,-1,-16),(835,0,0,0)])
    yaw=track([(0,0,0,0),(22,-1,-2,-21),(36,-7,-3,3),(54,5,-4,14),
        (68,14,-8,16),(79,7,-5,13),(97,-6,5,-5),(105,-5,4,-6),
        (117,9,-7,12),(123,12,-10,16),(128,6,-7,12)],
        [(-26,-1,0,0),(-17,-5,3,-15),(-12,-4,2,-12),(-4,4,-4,12),
         (1,7,-5,16),(11,4,-3,9),(20,0,0,2)],
        [(736,-2,0,0),(758,-4,2,-6),(799,1,0,-8),(838,0,0,0)])
    put(m,'pelvis',rot(yaw)@q(src,'pelvis'),loc(src,'pelvis')+hip)
    support_legs(m,src)
    ribs=track([(0,0,0,0),(24,4,-5,-29),(32,2,-5,-23),(42,-13,-3,6),(59,16,-9,21),
        (71,24,-10,24),(80,14,-6,25),(94,-9,2,18),(104,-17,4,11),
        (109,-14,2,10),(115,1,-5,18),(121,21,-10,27),(125,23,-9,25),(128,14,-6,18)],
        [(-27,0,2,1),(-16,-9,5,-22),(-11,-9,5,-23),(-6,-4,3,-8),
         (-1,8,-4,17),(3,11,-5,23),(10,8,-2,17),(23,1,0,6)],
        [(739,-5,0,2),(761,-10,2,-4),(799,2,0,-14),(838,0,0,0)])
    impulse=track([(0,0,0,0),(23,1,0,-8),(43,-6,4,-3),(70,9,-6,8),
        (82,1,-3,8),(98,-8,6,4),(108,-10,6,4),(115,-4,1,8),(122,8,-7,10),(128,4,-3,5)],
        [(-26,-3,0,-2),(-13,-6,4,-8),(-6,-5,3,-8),(1,6,-1,7),(6,5,-1,4),(21,0,0,0)],
        [(741,-3,2,-1),(774,1,1,-6),(835,0,0,0)])
    # A low-frequency weight change keeps the feet rooted without cloning the torso.
    breath=pulse(118,143,688,733)*np.sin((f-128.)*np.pi/94.)
    ribs+=breath[:,None]*[1.1,.95,1.7]
    for k,d in [('spine',.48*yaw+.52*ribs),('chest',ribs),('clavicle_r',ribs+impulse),
        ('clavicle_l',ribs*.59-impulse*.27)]:
        put(m,k,rot(d)@q(src,k))
    look=line([(0,0,0,0),(23,7,3,-18),(52,11,-4,8),(71,22,-7,17),
        (85,9,-4,13),(99,-9,3,12),(106,-11,3,10),(116,10,-6,14),(124,26,-6,18),
        (133,13,-4,12),(729,13,-4,12),(765,-3,0,-2),(838,0,0,0)])
    put(m,'neck',rot(look*.6+ribs*.28)@q(src,'neck'))
    put(m,'head',rot(look+ribs*.14)@q(src,'head'))
    left_guard(m,src,ribs,breath*1.5)
    return m

def lift_path():
    # Same local pivot as ULoadbearerStoneBody::RaiseStone. Catch the
    # tapered shoulder and wrap fingers over its +X edge, not the broad base.
    tip=0.89*(1.-envelope(66,94))
    rise=envelope(72,103)
    plunge=np.clip((f-106.)/15.,0.,1.)
    loft=114.*rise*(1.-plunge**2)
    tuck=envelope(71,102)*(1.-envelope(105,121))
    back=np.array([-.8660254038,.5,0.])
    wide=np.array([-.5,-.8660254038,0.])
    up=np.array([0.,0.,1.])
    rail=np.array([-132.,-170.,1.1])+back*40.+wide*(-5.)+tuck[:,None]*[10.,25.,0.]
    # At h=126 the actual narrow side is 14 cm from the mesh centre.
    # Keep space for the padded palm between the wrist and contact plane.
    h=126.
    grasp=rail+back*(h*np.sin(tip)-16.*np.cos(tip))[:,None]+up*(h*np.cos(tip)+16.*np.sin(tip)+loft)[:,None]
    direction=-np.cos(tip)[:,None]*back+np.sin(tip)[:,None]*up
    return grasp,unit(direction),tip,loft,back
def forearm(m):
    S=loc(m,'clavicle_r')+q(m,'clavicle_r')@(a['upperarm_r']-a['clavicle_r'])
    home=[0.,0.,0.,36.,-53.,2.,-6.,5.]
    knots=track([(0,*home),(23,-17,23,-26,56,-18,1,-2,2),(40,28,27,-10,92,-4,-3,-3,0),
        (55,-36,15,-13,65,20,1,-4,1),(68,-47,7,-2,58,33,0,-1,1),
        (86,-57,7,-8,96,42,2,-4,1),(102,-75,16,-9,109,42,0,-4,0),
        (110,-72,14,-9,105,43,0,-4,0),(122,-49,8,-6,87,46,0,-3,0)],
        [(-24,-39,20,-8,98,33,0,-4,0),(-12,-22,30,-14,84,14,0,-3,0),
         (-5,-40,20,-16,86,30,1,-3,0),(0,-50,6,-3,98,49,0,-2,0),
         (6,-51,10,-9,106,46,1,-1,-1),(19,-45,17,-13,95,37,0,-2,0)],
        [(737,-32,22,-8,90,27,0,-4,3),(765,-17,19,-23,72,11,1,-4,0),
         (795,-10,14,-27,66,-23,1,-4,2),(833,*home)])
    target=track([(0,-180,112,90),(16,-210,117,87),(25,-243,50,83),(34,-215,-12,126),
        (44,-178,8,212),(52,-191,-41,176),(63,-226,-78,103),
        (70,-223,-103,109),(103,-142,-130,241),(120,-152,-153,128),(126,-169,-137,132)],
        [(-26,-186,-105,160),(-14,-243,-60,189),(-9,-251,-64,196),
         (-5,-222,-95,176),(-2,-179,-131,149),(0,-163,-142,136),
         (3,-163,-142,136),(9,-181,-122,145),(18,-194,-104,156)],
        [(735,-186,-88,170),(758,-186,-58,158),(778,-190,-16,111),
         (801,-193,62,93),(836,-180,112,90)])
    grasp,inward,tilt,loft,back=lift_path()
    contact=pulse(53,65,123,135)
    target+=(grasp-target)*contact[:,None]
    impact=np.zeros(N)
    for i in range(10):
        t=156+i*60
        impact+=pulse(t-10,t,t+3,t+12)
    active=pulse(0,14,807,839)
    guard=1.-active
    force=1.+contact*14.+impact*17.
    wanted=unit((1.-contact[:,None])*(-back+[0.,0.,-.14])+contact[:,None]*inward)
    def err(x):
        U,D,H,E,W,P=fk(x,S)
        pos=lambda a:np.maximum(a,0.)
        cuff=W+np.array([-21.,0.,-40.])+11.*unit(E-W)
        free=pulse(43,64,757,788)
        elbow_clear=pos(E[:,0]-S[:,0]+26.)
        return np.column_stack([(P-target)*force[:,None]/8.,
           (H@normal-wanted)*(.35+contact*8.+impact*13.)[:,None],
           (x-knots)/[45.,42.,45.,38.,26.,8.,8.,8.],
           (x-home)*guard[:,None],pos(19.-x[:,3]),pos(x[:,3]-121.),
           pos(abs(x[:,4])-54.)*1.3,pos(length(x[:,5:])-9.)*2.2,
           pos(17.-dot(W+H@[15.,-5.,-15.]-[-132.,-170.,1.1],back))*(contact*envelope(82,100)+impact)*.55,
           elbow_clear*.53,pos(62.-length(E-loc(m,'head'))),pos(68.-length(P-loc(m,'head'))),
           pos(length(cuff-np.c_[-132.+0.*f,-170.+0.*f,15.+loft])-213.)*free*.37,
           pos(44.-W[:,2])*.7,pos(41.-length(W-loc(m,'calf_r')))*.35])
    size=knots.size
    operators=[diags(c,np.arange(len(c))*8,shape=(size-8*(len(c)-1),size))
        for c in ([-1.,1.],[1.,-2.,1.],[-1.,3.,-3.,1.])]
    jac=vstack([kron(eye(N),np.ones((err(knots).shape[1],8))),*(abs(o) for o in operators)],format='csr')
    def loss(z):
        return np.r_[err(z.reshape(N,8)).ravel(),.11*(operators[0]@z),.78*(operators[1]@z),1.03*(operators[2]@z)]
    result=least_squares(loss,knots.ravel(),jac_sparsity=jac,max_nfev=52,ftol=1.6e-5,diff_step=1e-5)
    x=home+(result.x.reshape(N,8)-home)*active[:,None]
    U,D,H,E,W,P=fk(x,S)
    for k,r in zip(('upperarm_r','lowerarm_r','hand_r'),(U,D,H)):put(m,k,r)
    return x
def articulate(m,src,breaking=False):
    spread=[[-31.,-25.,-10.],[-6.,4.,0.],[7.,6.,0.],
        [-3.,-5.,3.],[5.,0.,0.],[4.,0.,0.],[-2.,0.,1.],[7.,0.,0.],[4.,0.,0.],
        [1.,4.,0.],[6.,0.,0.],[5.,0.,0.],[3.,10.,1.],[8.,0.,0.],[7.,0.,0.]]
    hook=[[-27.,-15.,-7.],[-8.,10.,4.],[6.,15.,0.],
        [25.,2.,0.],[25.,0.,0.],[20.,1.,0.],[19.,4.,0.],[30.,0.,1.],[28.,0.,0.],
        [23.,3.,0.],[33.,1.,0.],[25.,0.,1.],[17.,-2.,0.],[26.,2.,0.],[24.,0.,0.]]
    hit=np.zeros(N)
    if not breaking:
        for i in range(10):
            t=156+i*60
            hit+=pulse(t-14,t-2,t+3,t+15)
    for i,left in enumerate(np.load(b/'hands.npz')['keys'].tolist()):
        k=left[:-1]+'r';p=parents[k]
        old=tr(q(src,p))@q(src,k)
        j=i//3
        off=[0,1,2,4,5][j]
        palm_open=1.-envelope(6+off,25+off) if breaking else pulse(43+off,58+off,756+off,779+off)
        curl=np.zeros(N) if breaking else pulse(56+off,67+off,120+off,132+off)
        open_r=rot(np.array(spread[i])+hit[:,None]*([0.,0.,0.] if i<3 else [14. if i%3==0 else 3.,0.,0.]))
        stone=mix(open_r,np.broadcast_to(rot(np.array(hook[i])*([1.45,1.,1.] if i>=3 else [1.,1.,1.])),open_r.shape),curl)
        put(m,k,q(m,p)@mix(old,stone,palm_open))

def main():
    manifest={}
    for name,source in [('Resonance',rig.idle),('LeftResonance',rig.dual)]:
        src=base_pose(source)
        m=channel_body(src)
        forearm(m)
        articulate(m,src)
        write(name,complete(m,src,True),manifest)
        manifest[name].update(catch=66,rise=72,raised=103,drive=106,plant=121,release=134)
    (root/'Receipts/motion.json').write_text(json.dumps(manifest,indent=2))
if __name__=='__main__':main()
