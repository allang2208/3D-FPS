"""Second exchange. Work in the horizontal frame at the end of take B."""
import sys

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d, maximum_filter1d

import run
from choreography import REST, T, S, Y, P, R, AY, AP, AR, PIN, J, beat, key, mix, rise, rattle, taste
from lenses import cameras
from solve import solve, fk, pos, tail

sys.path.append(str(run.HERE.parent))
from V3.attacks import slam

F = np.arange(841,dtype=float)
BEATS = {960:("measure","贴身试探"),1006:("feint","虚晃诱闪"),
         1065:("close","压低逼近"),1106:("cross_a","侧咬第一击"),
         1149:("cross_b","反向追咬"),1208:("circle","绕侧追视"),
         1288:("flank","绕背收颈"),1343:("intercept","回身截击"),
         1398:("pivot","顺势回盘"),1467:("anchor","盘身蓄力"),
         1512:("hoist","举锤悬停"),1567:("strike","尾锤重砸"),
         1591:("exposed","失衡反击窗"),1666:("pry","拔锤起身"),
         1738:("guard","重新锁定")}
MARKS = dict(fake_stop=1038,lock_left=1117,bite_left=1134,lock_right=1169,
             bite_right=1186,flank_lock=1348,intercept_bite=1369,hammer_lock=1550,
             ground_strike=1580,open_start=1591,open_end=1666)
if run.DOUBLE:
    import slam_d
    BEATS = {k:v for k,v in BEATS.items() if k<1580}
    BEATS.update(slam_d.BEATS)
    MARKS.pop("open_start")
    MARKS.pop("open_end")
    MARKS.update(slam_d.MARKS)


def path(knots):
    k = np.array(knots)
    return gaussian_filter1d(PchipInterpolator(k[:,0],k[:,1:])(F),2.,axis=0,mode="nearest")


def routes(initial):
    base = path([(0,0,0),(10,3,4),(44,-50,-35),(66,-82,-41),(77,-72,-57),
                 (103,-46,-76),(134,-6,-105),(154,2,-126),(164,-3,-143),
                 (174,-10,-219),(188,-23,-235),(204,-31,-232),(214,-43,-240),
                 (226,-92,-298),(240,-110,-312),(259,-116,-309),(295,-94,-324),
                 (319,-48,-323),(344,-19,-304),(369,-23,-277),(388,-16,-246),
                 (399,-15,-236),(409,32,-158),(418,36,-138),(429,29,-137),(451,41,-125),
                 (480,98,-162),(505,145,-178),(535,177,-170),(562,175,-162),
                 (700,175,-162),(727,148,-170),(755,142,-184),(783,172,-203),
                 (808,205,-212),(840,215,-219)])
    player = path([(0,*initial),(10,2,-402),(44,-18,-345),(67,-26,-354),
                   (94,86,-442),(122,125,-472),(150,66,-466),(159,43,-474),
                   (174,-57,-545),(185,-115,-559),(202,-174,-555),(213,-163,-561),
                   (226,-102,-604),(244,-7,-618),(262,76,-582),(287,197,-474),
                   (314,242,-300),(342,219,-122),(363,129,-6),(380,75,32),
                   (389,93,59),(409,263,87),(430,325,21),(449,332,-40),
                   (466,345,-120),(510,410,-126),(532,463,-190),(550,472,-177),
                   (590,485,-178),(600,490,-201),(620,540,-344),(638,537,-388),
                   (658,520,-412),(682,496,-425),(702,501,-407),(729,524,-364),
                   (752,535,-314),(786,562,-270),(840,577,-244)])
    yaw = key(F,0,0,44,5,65,11,82,11,116,23,137,18,157,10,176,8,193,-16,
              209,-25,228,-25,244,-17,269,2,311,30,343,53,365,82,389,107,
              405,122,414,124,440,103,465,88,500,98,536,89,553,90,706,90,
              747,77,784,79,815,82,840,86)
    base -= base[0]
    player += initial-player[0]
    if run.DOUBLE:
        slam_d.blocking(F,base,player,yaw)
    return base,player,yaw


def abdomen(v,first):
    # The rear coil opens late. The raised guard follows the runner through
    # the first quadrant while the bronze segments still point up the old lane.
    t = F[:,None]
    rest = -REST[AY]
    stages = [
        (0,first[AY]),(50,first[AY]+17*np.sin(S*6.1)),
        (101,first[AY]-24*np.sin(S*5.4)),
        (157,np.array([-16,-25,-29,-23,-13,0,14,26,39,48,52,50,39,27,10,-8,-25,-39,-47,-52,-54])),
        (187,-25*np.sin(6*S+.8)),(216,25*np.sin(7*S+.3)-7),
        (244,14*np.cos(S*6.)-18),(285,8+25*np.sin(S*6.8-.85)),
        (338,14+22*S+28*np.sin(7.2*S-.24)),
        (380,34+47*S+26*np.sin(6.2*S)),
        (411,41+70*S+32*np.sin(5.7*S)),
        (440,19+106*S+22*np.sin(5.3*S)),
        (482,.75*rest+20*np.sin(S*np.pi)),(527,rest),
        (706,rest),(767,rest+12*np.sin(S*8.)),(840,rest-18*np.sin(S*6.3))]
    when,shape = zip(*stages)
    pose = PchipInterpolator(when,np.stack(shape))
    for i,s in enumerate(S):
        v[:,AY.start+i] = pose(np.clip(F-10*s*beat(F,15,53,447,525),0,840))[:,i]
    ripple = np.sin(t*.067-S*7.2)
    v[:,AY] += ripple*np.sin(S*np.pi)*5
    v[:,AR] = 5*np.sin(t*.062-S*5.)*np.sin(S*np.pi)
    for at in (78,174,226,409):
        drive = beat(t-12*S,at-10,at,at+5,at+24)
        v[:,AP] += drive*rise(S,.47,.97)*(4 if at==78 else 9)
        v[:,AR] += drive*np.sin(S*np.pi)*9
    v[:,PIN] = 0.


def chase(v,yaw,base,player):
    t = F[:,None]
    pulse = np.sin(t*.054-2.5*T)
    bow = -v[:,AY.start,None]
    flank = key(t,0,-26,40,25,96,-21,141,19,193,-20,255,18,316,29,364,34,
                419,-8,481,-25,529,17,744,4,795,-27,840,22)
    v[:,Y] = bow*(1-rise(T,0,.73))+flank*np.sin(T*np.pi)+5*pulse
    v[:,P] += pulse*[3,5,6,6,6,5,4,2]
    v[:,R] += pulse*(2+9*T)
    v[:,J] = key(F,0,10,27,4,51,13,68,7,76,-42,81,-37,88,13,117,9,
                 143,2,161,-14,169,-46,171,-43,174,14,184,12,195,-4,
                 211,-15,219,-47,223,-42,226,16,237,12,253,-15,271,9,
                 311,3,354,-14,374,9,389,1,402,-46,406,-45,409,15,422,11,
                 437,-19,462,12,513,-7,534,10,761,2,798,-19,817,12,840,5)
    # Fake the first movement of a real strike, then arrest the extension
    # before the belly launches. A beat of stillness follows the empty snap.
    pull = beat(t-2*T,39,61,66,76)
    false = beat(t-2*T,66,76,79,91)
    v[:,P] = mix(v[:,P],[24,63,89,120,103,64,14,-11],pull)
    v[:,Y] += pull*np.sin(T*5.8)*27
    v[:,P] = mix(v[:,P],[13,39,65,86,67,38,6,-16],false)
    v[:,R] -= 19*false*T
    v[:,P] -= beat(t,105,128,143,158)*[6,15,23,31,26,16,7,1]
    # Cross the line, catch the head on the opposite side, then spring back
    # out of that curve. Different levels and jaw timing distinguish the bites.
    for at,sign in ((174,1),(226,-1)):
        u = t-1.8*T
        draw = beat(u,at-38,at-20,at-13,at-2)
        fire = beat(u,at-15,at-2,at+3,at+23)
        rip = key(u,at-4,0,at+8,1,at+12,.89,at+29,0)
        v[:,Y] = mix(v[:,Y],sign*np.array([19,42,59,51,19,-15,-38,-30]),draw)
        v[:,P] = mix(v[:,P],[12,38,78,102,91,43,14,-8],draw)
        v[:,Y] = mix(v[:,Y],sign*np.array([6,16,23,17,5,-8,-17,-24]),fire)
        v[:,Y] -= sign*rip*(4+26*T)
        reach = [10,21,29,31,26,17,8,-2] if sign==1 else [16,32,41,39,31,25,8,-7]
        v[:,P] = mix(v[:,P],reach,fire)
        v[:,P] -= rip*T*12
        v[:,R] += sign*(-22*draw+23*fire+11*rip)*T
    # As the runner passes the flank, the eyes lead the turn and the lower
    # third stays behind. Head and spine bank into the intercept together.
    turn = beat(t+4*T,263,326,367,407)
    v[:,Y] = mix(v[:,Y],[-12,1,22,41,56,64,75,84],turn)
    v[:,P] = mix(v[:,P],[11,28,52,70,50,24,9,-7]+4*pulse,turn)
    v[:,R] -= (5+14*T)*turn
    tuck = beat(t-1.5*T,347,379,390,404)
    hit = beat(t-2*T,388,406,413,449)
    v[:,Y] = mix(v[:,Y],[-35,-18,15,46,73,87,84,71],tuck)
    v[:,P] = mix(v[:,P],[15,36,75,100,90,54,28,-11],tuck)
    v[:,Y] = mix(v[:,Y],[-23,1,23,44,52,49,43,32],hit)
    v[:,P] = mix(v[:,P],[8,17,27,32,29,18,9,0],hit)
    v[:,R] += (17*tuck-22*hit)*T
    v[:,Y] -= beat(t-2*T,410,424,427,460)*(5+41*T)
    v[:,P] -= beat(t,414,428,435,456)*T*14
    # Do not chase the dodge after a direction has been committed.
    follow = (1-beat(F,56,68,88,102)-beat(F,145,157,193,202)
              -beat(F,202,209,243,274)-beat(F,370,388,444,472)
              -beat(F,495,531,765,806))
    a = np.radians(yaw)
    x,y = (player-base).T
    for _ in range(2):
        relative = np.c_[x*np.cos(a)+y*np.sin(a),y*np.cos(a)-x*np.sin(a),154+0*x]-fk(v)[1][:,9]
        bearing = np.degrees(np.arctan2(relative[:,0],-relative[:,1]))
        vertical = np.degrees(np.arctan2(relative[:,2],np.linalg.norm(relative[:,:2],axis=1)))
        v[:,Y] += (follow*(np.clip(bearing,-72,104)-v[:,Y.stop-1]))[:,None]*T**2.8
        v[:,P] += (follow*(np.clip(vertical,-24,19)-v[:,P.stop-1]))[:,None]*T**4


def cast(v):
    # Reuse the project hammer's linked overhead geometry. Mirror it to keep
    # the incoming turn and use a separate, long post-impact weight transfer.
    time = key(F,0,0,532,0,551,9,568,23,584,32,600,39,607,42,614,47,
               618,51,620,54,623,58,631,63,660,69,696,75,706,77,
               720,84,733,91,752,107,779,135,791,144,840,144)
    hammer = np.stack([slam(u) for u in time])
    for k in (0,Y,R,AY,AR):
        hammer[:,k] *= -1
    hammer[:,PIN] = 0
    t = F[:,None]
    if run.DOUBLE:
        slam_d.choreograph(F,hammer)
        v[:] = mix(v,hammer,beat(t,486,541,732,794))
        return
    # C only: drop the jaw on the exposed side as the casting settles.
    tired = beat(t-2*T,620,641,685,720)
    hammer[:,P] = mix(hammer[:,P],[5,12,18,21,11,4,-4,-6],tired)
    hammer[:,Y] = mix(hammer[:,Y],[-22,-37,-50,-57,-55,-42,-29,-13],tired)
    hammer[:,R] -= (10+19*T)*tired
    hammer[:,P] += tired*np.sin(t*.128-T)*[1,2,3,2,1,2,2,1]
    hammer[:,Y] += key(t,641,0,664,-5,683,5,696,9,707,0)*T
    hammer[:,J] += key(F,621,0,642,-14,659,-19,688,-9,706,0)
    hammer[:,AR] += key(t-2*S,618,0,622,8,627,-5,633,2,641,0)*np.sin(np.pi*S)
    v[:] = mix(v,hammer,beat(t,486,541,732,794))
    # Keep the throat out of the return path of the cast metal.
    block = v[510:785]
    for _ in range(5):
        rot,xyz = fk(block)
        def segment(i):
            axis = rot[:,i]@(tail[i]-pos[i])
            return xyz[:,i,None]+axis[:,None]*np.linspace(0,1,5)[None,:,None]
        face = np.concatenate([xyz[:,6:9],segment(9),segment(10)],axis=1)
        weight = np.concatenate([xyz[:,23:34],segment(34)],axis=1)
        radius = np.r_[33,34,40,[39]*5,[29]*5][:,None]+np.r_[26,[19]*10,24,33,40,33,24]
        gap = radius+5-np.linalg.norm(face[:,:,None]-weight[:,None],axis=-1)
        lead = gaussian_filter1d(maximum_filter1d(np.maximum(0,gap.max((1,2))),7),2.5)
        block[:,Y] -= np.minimum(6.,.28*lead[:,None])*np.sin(.93*np.pi*T)


def extend(place):
    with np.load(run.PREFIX_TAKE) as saved:
        first = dict(saved)
    start = first["angles"][-1]
    anchor = first["root"][-1,:2]
    angle = first["yaw"][-1]
    c,s = np.cos(np.radians(angle)),np.sin(np.radians(angle))
    basis = np.array([[c,-s],[s,c]])
    base,player,yaw = routes((first["player"][-1]-anchor)@basis)
    v = np.tile(REST,(len(F),1))
    v[:,:3] = 0
    abdomen(v,start)
    chase(v,yaw,base,player)
    cast(v)
    for f,pose in enumerate(v):
        for at in ((8,113,283,477,801) if run.DOUBLE else (8,113,283,477,678,801)):
            taste(pose,f/60,at/60,.32,.9)
        for at in (31,138,357,497,779):
            rattle(pose,f/60,at/60,(at+29)/60,6)
    v[:] = mix(start,v,rise(F[:,None],0,26))
    bend = v[:,Y.start]+v[:,AY.start]
    excess = (bend-np.clip(bend,-12,12))[:,None]
    v[:,Y.start:Y.start+4] -= excess*.64*[1,.67,.32,.1]
    v[:,AY.start:AY.start+4] -= excess*.36*[1,.67,.32,.1]
    filtered = gaussian_filter1d(v[:,3:90],.86,axis=0,mode="nearest")
    v[:,3:90] = mix(filtered,v[:,3:90],beat(F[:,None],611,617,621,628))
    if run.DOUBLE:
        slam_d.game_clip(v)
    extra = place(solve(v,start=start),base@basis.T+anchor,yaw+angle,player@basis.T+anchor)
    signs = (first["q"][-1]*extra["q"][0]).sum(1)<0
    extra["q"][:,signs] *= -1.
    joined = {k:np.concatenate((first[k],x[1:])) for k,x in extra.items()}
    joined.update(cameras(joined,fast=True,double=run.DOUBLE))
    # Ease out of the exact B camera transforms while the first coil opens.
    for k in ("side","eye"):
        offset = first[k][-1]-joined[k][960]
        joined[k][:961] = first[k]
        joined[k][961:991] += (1-rise(F[1:31,None],0,30))*offset
        joined[k+"_cam"][:961] = first[k+"_cam"]
    return joined
