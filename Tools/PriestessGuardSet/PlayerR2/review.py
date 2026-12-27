"""Matched LOD0 renders for every arm profile. Use the same frozen pose module and lighting as PlayerR1."""
import sys,os,traceback
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from routes import *
rebind=os.environ['PG_REVIEW_PASS']=='Rebind'
version='Before' if rebind else os.environ['PG_REVIEW_PASS']
studio=previous/'review.py'
exec(compile(studio.read_text(encoding='utf8').split("if job not in ('RigOnly','Eye'):")[0],str(studio),'exec'))
mo=read(batch/'Before/modular_outfits.json' if version=='Before' else batch/(version+'.json'))
pb=read(batch/'Before/player_body.json')
rigset(mo)
if rebind:
    out=review/'Before'
    log=read(out/'poses.json')
manifest=read(out/'cameras.json') if rebind else {}
shot0=shoot
def shoot(name,eye,aim,fov=38.,rt=wide):
    manifest[name]=dict(eye=vector(eye),aim=vector(aim),fov=fov)
    shot0(name,eye,aim,fov,rt)
    write(out/'cameras.json',manifest)

def arm_views(rig,clip,label,t):
    src=source(mo,rig,clip)
    entry=mo['profiles'][src]
    panel=mo['items']
    pos=V(0,0,240)
    yaw=-90 if rig.startswith(('DW715','M1911')) else (0 if rig=='Bow' else 90)
    driver=skin(src,None,pos,yaw)
    base=skin(entry.get('native_bare_skin') or entry['base'],driver,pos,yaw)
    hide(base,entry.get('base_hide_materials',[])+panel[PIECES[1]]['covers']+panel[PIECES[3]]['covers'])
    sl=skin(panel[PIECES[1]]['rig_meshes'][rig],driver,pos,yaw)
    gl=skin(panel[PIECES[3]]['rig_meshes'][rig],driver,pos,yaw)
    for layer in (driver,base,sl,gl):layer.set_bounds_scale(24.)
    pick='r' if rig.endswith('_r') else 'l'
    before=vector(driver.get_socket_location('hand_'+pick))
    anim=asset(clip)
    sec=min(t,anim.get_play_length()*.8)
    u.GuardPoseLibrary.freeze(driver,anim,sec)
    hide(driver,entry['hide_source_materials'])
    u.AutomationLibrary.finish_loading_before_screenshot()
    data=dict(rig=rig,source=src,clip=clip,time=sec,start=before,posed=vector(driver.get_socket_location('hand_'+pick)),
       sleeve=panel[PIECES[1]]['rig_meshes'][rig],glove=panel[PIECES[3]]['rig_meshes'][rig],sides={})
    if rig!='Body':
        origin=pos+V(0,0,128) if rig=='Traversal' else pos
        aim=origin+V(100,0,-28 if rig in ('Super90','FrostArms','Bow') else 0)
        shoot(label+'_Eye',origin,aim,eye_fov,eye_rt)
    if label in ('ASH12','M4Reload','AKM','Super90MW22','RuneSword'):
        origin=pos+V(-3,0,0)
        aim=origin+(V(100,19,-26) if rig=='RuneSword' else V(100,0,-16))
        shoot(label+'_View',origin,aim,87,wide)
    driver.set_visibility(False,False)
    if rig=='Body':base.set_visibility(False,False)
    for side in sides(rig):
        upper,elbow,wrist,mid=[driver.get_socket_location(b+'_'+side) for b in ('upperarm','lowerarm','hand','middle_01')]
        back=norm(elbow-wrist)
        angle=norm(upper-elbow)-back
        if angle.length()<.01:angle=V(0,1,0)
        inside=norm(angle)
        axis=norm(cross(inside,back))
        center=wrist*.54+elbow*.46
        # Side-specific view across hand, vambrace, couter and the start of the sleeve.
        shoot(label+'_'+side,center-inside*38-axis*61,center,62)
        if label in ('ASH12','AKM','M4','M4Reload','M4Inspect','RuneSword','Super90MW22','M16'):
            start=elbow-back*4.
            shoot(label+'_'+side+'_Couter',start-inside*30-axis*12,start,52)
            shoot(label+'_'+side+'_Fold',start+inside*21+axis*30,start,49)
        data['sides'][side]=dict(hand=vector(wrist),elbow=vector(elbow),
              glove=vector(gl.get_socket_location('hand_'+side)),sleeve=vector(sl.get_socket_location('lowerarm_'+side)))
    record(label,data)
    reset()
    u.log('R2_ARM '+label+' '+str(data['posed']))
# Warm all four shared surface groups before the comparison.
for key in ('cuirass','gauntlets'):skin(mo['items'][PREFIX+key]['rig_meshes']['M4'])
u.AutomationLibrary.finish_loading_before_screenshot()
reset()
if not rebind:
    world_set('Kaitlin')
    world_set('Jason')
for k,anim in paths.items():
    if rebind and k!='Bow':continue
    try:arm_views(k,anim,k,.25 if k=='RuneSword' else .15)
    except Exception:
        u.log_warning('R2_ARM '+k+' '+traceback.format_exc())
        reset()
for k,anim,label,t in [('M4',mw22,'Super90MW22',.10),('M4',clips('M4')[1],'M4Inspect',1.1),('M4',clips('M4')[2],'M4Reload',1.22),('M4',apex[0],'BowApex',.15)]:
    if rebind and label!='BowApex':continue
    arm_views(k,anim,label,t)
def knee_panel(doc,which,boot,role,t):
    b=pb['body_variants']['kaitlin']
    pants=doc['body_variants']['kaitlin']['items'][PIECES[2]]
    route=pants['shoe_fit_meshes'][PIECES[4]] if boot else pants['rig_meshes']
    leader=skin(b['body_mesh'])
    leader.set_visibility(False,False)
    wear=skin(route['Kaitlin'],leader)
    pose(leader,b['clips'][role],t)
    left=leader.get_socket_location('calf_l')
    right=leader.get_socket_location('calf_r')
    center=(left+right)*.5+V(0,0,7)
    for level in ([1,2,3] if role=='Unarmed.Idle' else [1]):
        wear.set_forced_lod(level)
        name=which+'_'+('Boot' if boot else 'Standard')+'_'+role.replace('.','_')+'_'+str(level-1)
        shoot(name,center+V(9,96,8),center,42)
    reset()
if not rebind and version!='Before':
    for boot in (True,False):
        for role,t in [('Unarmed.Idle',.21),('Unarmed.Jog.Fwd',.22),('Crouch.Idle',.16)]:
            for doc,tag in ((read(batch/'Before/modular_outfits.json'),'Original'),(mo,'Tucked')):
                knee_panel(doc,tag,boot,role,t)
u.log('R2_ARM FINISHED '+str(len(log)))
