"""Matched-camera studio for actual saved armour. Offscreen commandlet only."""
from pathlib import Path
import sys,os,traceback,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
import inventory as db
sys.path.insert(0,str(db.P/'Tools/PriestessGuardSet/PlayerR2'))
import routes as pg
studio=pg.previous/'review.py'
source=studio.read_text(encoding='utf-8-sig').split('def world_set(rig):')[0]
source=source.replace('target(1152,1792)','target(900,1400)').replace('target(1512,1008)','target(1200,800)').replace('target(1920,1080)','target(1280,720)').replace('range(9)','range(4)').replace('sleep(.032)','sleep(.025)')
exec(compile(source,str(studio),'exec'))
filters=os.environ['WARD_FILTER'].replace(' ',',').split(',')
path=db.batch/job
mo=read(path/'modular_outfits.json')
pb=read(path/'player_body.json')
inv=read(path/'inventory.json')
out=root/job/'Studio'
out.mkdir(exist_ok=True,parents=True)
prior=root/'Before/Studio/cameras.json'
cameras=read(out/'cameras.json') if (out/'cameras.json').exists() else {}
before=read(prior) if job!='Before' else {}
redo=False
capture=shoot
def shoot(name,eye,aim,fov=38.,rt=wide):
    if name in cameras and (out/(name+'.png')).is_file():
        if not redo:return
        import shutil
        raw=root/'StudioDiagnostic/Hair'
        raw.mkdir(exist_ok=True,parents=True)
        if not (raw/(name+'.png')).exists():shutil.copy2(out/(name+'.png'),raw/(name+'.png'))
    if name in before:
        stored=before[name]
        eye,aim,fov=V(*stored['eye']),V(*stored['aim']),stored['fov']
    eye=V(*vector(eye));aim=V(*vector(aim))
    capture(name,eye,aim,fov,rt)
    cameras[name]=dict(eye=vector(eye),aim=vector(aim),fov=fov)
    db.save(out/'cameras.json',cameras)
def attach_grooms(comp,listings):
    for d in listings:
        if not d.get('asset'):continue
        obj=asset(d['asset'])
        bind=asset(d['binding']) if d.get('binding') else None
        a=spawn(u.GroomActor);actors.append(a)
        a.attach_to_component(comp,u.Name(''),*[u.AttachmentRule.KEEP_RELATIVE]*3,False)
        v=a.groom_component
        v.set_editor_property('use_attach_parent_bound',True)
        v.set_groom_asset(obj)
        if bind:v.set_binding_asset(bind)
def head(leader,b,hat):
    gear=b['head_equipment'][hat]
    face=b['heads'][b['default_head']]
    if not gear.get('hide_head_mesh'):
        c=skin(face['mesh'],leader)
        names=[str(k)for k in c.get_material_slot_names()]
        for k,v in face.get('materials',{}).items():
            if k in names:c.set_material(names.index(k),asset(v))
        attach_grooms(c,face.get('grooms',[]))
        if face.get('eyebrow_styles'):attach_grooms(c,next(iter(face['eyebrow_styles'].values())).get('grooms',[]))
        if not gear.get('covers_scalp_hair'):
            style=face.get('default_hair')
            # Mirror ResolveHatAdjustedHairId for the exact default hair choices of these two heads.
            mode=gear.get('hat_hair_mode','')
            if mode in ('deep_helmet','open_brim'):
                if style=='long_straight':style='hat_low_ponytail' if mode=='deep_helmet' else 'hat_long_drape'
                elif style=='curly_fade':style='hat_short_fade'
            attach_grooms(c,face['hair_styles'][style].get('grooms',[]))
    if gear.get('follow_body_pose'):
        skin(gear['skeletal_mesh'],leader);return
    if gear.get('skeletal_mesh'):
        comp=skin(gear['skeletal_mesh'])
        a=comp.get_owner()
    else:
        a=spawn(u.StaticMeshActor);actors.append(a);comp=a.static_mesh_component
        comp.set_mobility(u.ComponentMobility.MOVABLE)
        comp.set_static_mesh(asset(gear['static_mesh']));comp.set_forced_lod_model(1)
    a.attach_to_component(leader,u.Name(gear.get('attach_bone') or 'head'),*[u.AttachmentRule.SNAP_TO_TARGET]*3,False)
    fit=gear['fits'][b['default_head']]
    p,y,r=fit['rotation']
    comp.set_relative_location_and_rotation(V(*fit['location']),R(pitch=p,yaw=y,roll=r),False,True)
    comp.set_relative_scale3d(V(*fit['scale']))
def wear(g,sex):
    m=db.rigged(mo,sex);b=db.rigged(pb,sex)
    h,s,p,a,f=g['pieces'];it=m['items']
    q=it[s];gl=it[a];refs=db.outfit(m,b,sex,g)
    base=b['body_mesh'];profile=m['profiles'][base]
    leader=skin(base)
    leader.set_visibility(False,False)
    layer=q.get('underlayer_meshes',{})
    body=gl.get('skin_meshes',{}).get(sex)or profile.get('native_bare_skin')or profile['base']
    bc=skin(layer.get(body,body),leader)
    cover=profile.get('base_hide_materials',[])+q.get('rig_world_covers',{}).get(sex,q.get('world_covers',q.get('covers',profile['shirt_covers'])))+gl.get('covers',profile['glove_covers'])
    for part in (p,f):cover+=it[part].get('rig_world_covers',{}).get(sex,it[part].get('world_covers',[]))
    for n,ref in q.get('base_material_overrides',{}).get(sex,{}).items():bc.set_material(int(n),asset(ref))
    # Same material-section visibility as FFPSRobeStairSections::Apply.
    for i,n in enumerate(bc.get_material_slot_names()):
        tag=str(n)
        if tag.startswith('RobeStairCap_') or (tag.startswith('RobeStairHidden_')and tag.rsplit('_',1)[-1].isdigit()and int(tag.rsplit('_',1)[-1]) in set(profile.get('base_hide_materials',[])+gl.get('covers',profile['glove_covers'])+it[p].get('rig_world_covers',{}).get(sex,[])+it[f].get('rig_world_covers',{}).get(sex,[]))):
            cover.append(i)
    hide(bc,cover)
    components=[]
    for part in ['shirt','gloves','pants','boots']:
        if part=='gloves' and gl.get('glove_in_base') and not profile.get('separate_gloves'):continue
        mesh=refs[part]
        if part in ('pants','boots'):mesh=layer.get(mesh,mesh)
        if mesh:
            cp=skin(mesh,leader);components.append(cp)
            if part=='shirt' and q.get('cloth_simulation'):
                cp.set_bounds_scale(32.)
                try:cp.set_editor_property('component_use_fixed_skel_bounds',True)
                except Exception:cp.set_bounds_scale(80.)
                cp.suspend_clothing_simulation()
            if part in ('pants','boots'):hide(cp,[i for i,n in enumerate(cp.get_material_slot_names()) if str(n).startswith('RobeStairCap_')])
    head(leader,b,h)
    prefix=g['id']+'_'+sex+'_'
    def animate(label,frac):
        clip=asset(b['clips'][label])
        t=min(.21,clip.get_play_length()*.6) if frac<0 else clip.get_play_length()*frac
        u.GuardPoseLibrary.freeze(leader,clip,t)
        u.AutomationLibrary.finish_loading_before_screenshot()
        return [label,t,vector(leader.get_socket_location('head')),vector(leader.get_socket_location('hand_l'))]
    poses=[animate('Unarmed.Idle',-1)]
    for key,x,y in [('Front',0,418),('Side',418,0),('Back',0,-418)]:shoot(prefix+key,V(x,y,95),V(0,0,94),20.1,portrait)
    shoot(prefix+'Collar',V(44,88,159),V(0,0,144),37)
    shoot(prefix+'Knee',V(11,101,56),V(0,0,55),39)
    for key,clip,t,eye,focus,angle in [('Crouch','Crouch.Idle',.42,(180,135,78),(0,0,69),53),('Raised','Unarmed.FullBody.PunchRight',.4,(96,117,133),(0,12,126),52),('Guard','Melee.FullBody.GuardHit',.36,(-125,140,121),(0,0,119),52),('Dead','Dead',1.,(122,33,316),(0,0,18),49)]:
        poses.append(animate(clip,t))
        aim=V(*focus)
        if key=='Dead':
            aim=(leader.get_socket_location('head')+leader.get_socket_location('foot_l'))*.5
            eye=vector(aim+V(73,60,298))
        shoot(prefix+key,V(*eye),aim,angle)
    for c in components:c.set_forced_lod(3)
    poses.append(animate('Unarmed.Idle',-1))
    shoot(prefix+'Far',V(0,418,95),V(0,0,94),20.1,portrait)
    db.save(out/(prefix+'parts.json'),dict(wear=refs,poses=poses,cover=cover,underlayers={k:v for k,v in layer.items() if k in [body,*refs.values()]}))
    reset()
def arm(g,rig,clip,sec,label):
    pos=V(0,0,240); yaw=-90 if rig.startswith(('DW715','M1911')) else (0 if rig=='Bow' else 90)
    src=pg.source(mo,rig,clip);profile=mo['profiles'][src];m=mo['items']
    sh=m[g['pieces'][1]];gl=m[g['pieces'][3]]
    driver=skin(src,None,pos,yaw)
    body=skin(gl.get('skin_meshes',{}).get(rig) or profile.get('native_bare_skin') or profile['base'],driver,pos,yaw)
    hide(body,profile.get('base_hide_materials',[])+sh.get('covers',profile.get('shirt_covers',[]))+gl.get('covers',profile.get('glove_covers',[])))
    sleeve=skin(sh['rig_meshes'][rig],driver,pos,yaw)
    if not gl.get('glove_in_base') or profile.get('separate_gloves'):
        skin(gl['rig_meshes'][rig],driver,pos,yaw).set_bounds_scale(24.)
    for c in (sleeve,body,driver):c.set_bounds_scale(24.)
    for i,v in enumerate(sh.get('first_person_materials',[])):sleeve.set_material(i,asset(v))
    anim=asset(clip);u.GuardPoseLibrary.freeze(driver,anim,min(sec,anim.get_play_length()*.83))
    hide(driver,profile['hide_source_materials'])
    prefix=g['id']+'_FP_'+label
    if rig!='Body':
        origin=pos+V(0,0,128) if rig=='Traversal' else pos
        shoot(prefix+'_Eye',origin,origin+V(100,0,-28 if rig in ('Super90','FrostArms','Bow') else 0),eye_fov,eye_rt)
    driver.set_visibility(False,False)
    if rig=='Body':body.set_visibility(False,False)
    for side in pg.sides(rig):
        upper,elbow,wrist=[driver.get_socket_location(b+'_'+side)for b in ('upperarm','lowerarm','hand')]
        back=norm(elbow-wrist);vec=norm(upper-elbow)-back
        inside=norm(vec) if vec.length()>.01 else V(0,1,0)
        axis=norm(cross(inside,back));center=wrist*.54+elbow*.46
        shoot(prefix+'_'+side,center-inside*38-axis*61,center,62)
        if label=='M4Reload':
            start=elbow-back*4
            shoot(prefix+'_'+side+'_Fold',start+inside*21+axis*30,start,49)
            shoot(prefix+'_'+side+'_Shoulder',upper-norm(elbow-upper)*41,upper,50)
    reset()
def horse():
    rig='/Game/WorldGeneration/TemperateHills/VillageStable/Horses/'
    body=skin(rig+'SK_StableWarhorse')
    for k,v in inv['assets'].items():
        if v['routes'][0].startswith('horse/SK_Tack_'):skin(v['ref'],body)
    for name,frac in [('Idle',.22),('Canter',.35),('HurdleJump',.6)]:
        anim=asset(rig+'Animations/A_Warhorse_'+name)
        u.GuardPoseLibrary.freeze(body,anim,frac*anim.get_play_length())
        for key,x,y in [('Front',520,0),('Side',0,520),('Back',-520,0),('Rear',0,-520)]:shoot('Horse_'+name+'_'+key,V(x,y,135),V(0,0,109),43)
    reset()
if 'all' not in filters and not set(filters)&({'horse'}|{g['id']for g in inv['sets']}):raise RuntimeError('Bad filter '+repr(filters))
fail={}
for g in inv['sets']:
    if 'all' not in filters and g['id'] not in filters:continue
    if job in ('ReviewR2','ReviewR3','ReviewR4','ReviewR5') and pb['head_equipment'][g['pieces'][0]].get('hat_hair_mode')in ['deep_helmet','open_brim']:
        after_doc=(mo,pb,cameras,out)
        try:
            mo=read(db.batch/'Before/modular_outfits.json')
            pb=read(db.batch/'Before/player_body.json')
            out=root/'Before/Studio';cameras=read(out/'cameras.json');redo=True
            for sex in ('Jason','Kaitlin'):wear(g,sex)
        finally:
            mo,pb,cameras,out=after_doc;redo=False;reset()
    for sex in ('Jason','Kaitlin'):
        try:wear(g,sex)
        except Exception:
            fail[g['id']+'_'+sex]=traceback.format_exc();u.log_warning('WARD_VIEW '+traceback.format_exc());reset()
    for rig,clip,sec,name in [('M4',pg.paths['M4'].replace('_idle','_reload_empty'),1.22,'M4Reload'),('ASH12',pg.paths['ASH12'],.15,'ASH12'),('RuneSword',pg.paths['RuneSword'],.2,'RuneSword')]:
        try:arm(g,rig,clip,sec,name)
        except Exception:
            fail[g['id']+'_'+rig]=traceback.format_exc();u.log_warning('WARD_VIEW '+traceback.format_exc());reset()
    db.save(out/'issues.json',fail)
    gc.collect();(u.GuardPoseLibrary.free_batch() if hasattr(u.GuardPoseLibrary,'free_batch') else u.SystemLibrary.collect_garbage())
    u.log('WARD_VIEW '+g['id']+' cumulative captures '+str(len(cameras)))
if 'all' in filters or 'horse' in filters:horse()
if fail:raise RuntimeError(str(list(fail)))
