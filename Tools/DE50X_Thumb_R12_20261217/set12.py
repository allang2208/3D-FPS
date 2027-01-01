"""DE-50X standard action assembly. Stage from a clean folder using DesertEagle-B02-20270101/rebuild.py."""
from pathlib import Path
import bpy,numpy as np,sys,json,os,hashlib
def check(test,detail):
    if not test:raise RuntimeError(str(detail))
def sha(p):
    with p.open('rb')as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
def fingerprint(data):return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':')).encode()).hexdigest()
check('--' in sys.argv,'Run the isolated producer in Tools/AssetHygiene/DesertEagle-B02-20270101/assemble.py')
work=Path(sys.argv[-1]).resolve(strict=True)
check(Path(__file__).resolve().parent==work,'only a staged job is permitted')
install=Path(bpy.app.binary_path).parent.resolve()
seen=set();denied=[]
def audit(event,args):
    if event in ('os.system','subprocess.Popen','socket.connect'):raise RuntimeError(event)
    if event!='open'or not isinstance(args[0],(bytes,str)):return
    p=Path(os.fsdecode(args[0])).resolve()
    if p.is_relative_to(work):seen.add(p.relative_to(work).as_posix())
    elif not p.is_relative_to(install):
        denied.append(str(p));raise RuntimeError('external file '+str(p))
sys.addaudithook(audit)
def load(p):return json.loads(p.read_bytes())
data=load(work/'input.json');verified={}
for name,rec in data['sources'].items():
    p=work/name;check(p.is_relative_to(work)and p.resolve()==p and sha(p)==rec['hash'],name)
    verified[name]=rec['hash']
source=work/next(iter(data['jobs'].values()))['input']
timeline=load(work/'Data/Timeline.json')
check([x['key']for x in timeline]==['equip','idle','inspect','reload','fire','last','empty'] and sum(x['samples']for x in timeline)==6730,'timeline')
out=work/'Products';out.mkdir()
prefs=bpy.context.preferences.filepaths;prefs.save_version=0;prefs.use_auto_save_temporary_files=False
def read_scene(p):
    check('FINISHED'in bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False),p)
    check(not bpy.data.libraries,'linked library')
    for image in bpy.data.images:
        if image.source=='FILE' and not image.packed_file and image.filepath:
            file=Path(bpy.path.abspath(image.filepath)).resolve(strict=True)
            check(file.is_relative_to(work)and file.relative_to(work).as_posix()in verified,file)
    for sound in bpy.data.sounds:check(sound.packed_file,('unpacked audio',sound.name))
def digest_scene():
    sc=bpy.context.scene
    tracks={}; coords={}; geometry={}
    for ob in sorted(bpy.data.objects,key=lambda ob:ob.name):
        if ob.type=='MESH':
            m=ob.data;v=np.empty(len(m.vertices)*3,dtype=np.float32);m.vertices.foreach_get('co',v)
            geometry[ob.name]=[len(m.vertices),len(m.polygons),hashlib.sha256(v).hexdigest()]
            keys=m.shape_keys
            if keys and keys.name not in coords:
                dig=hashlib.sha256()
                for block in keys.key_blocks:
                    dig.update(block.name.encode());block.data.foreach_get('co',v);dig.update(v)
                coords[keys.name]=[len(keys.key_blocks),dig.hexdigest()]
    for obj in [*bpy.data.objects,*bpy.data.shape_keys]:
        if not obj.animation_data:continue
        strips=[]
        for track in obj.animation_data.nla_tracks:
            for st in track.strips:
                strips.append([track.name,track.mute,st.name,st.action.name,st.action_slot.identifier if st.action_slot else None,
                    st.frame_start,st.frame_end,st.action_frame_start,st.action_frame_end,st.blend_type,st.extrapolation,
                    st.influence,st.repeat,st.scale,st.mute,st.use_reverse])
        if strips:tracks[obj.name]=strips
    sounds=sorted([x.name,x.frame_final_start,x.frame_final_end,x.channel,x.sound.name,hashlib.sha256(x.sound.packed_file.data).hexdigest()]for x in sc.sequence_editor.strips if x.type=='SOUND')
    check(sounds and len(tracks['RT_V9_DE50X'])==7,'missing sounds or action strips')
    return dict(mesh=fingerprint(geometry),correctives=coords,nla=fingerprint(tracks),sound=fingerprint(sounds),
        sounds=len(sounds),strips={k:len(v)for k,v in tracks.items()},fps=sc.render.fps,rate=sc.render.fps_base,
        camera=sc.camera.name if sc.camera else None,start=sc.frame_start,end=sc.frame_end)
def rebuild_tracks():
    # Assemble the seven current takes from the master actions. Retain secondary
    # skin, catch and camera channels in the original authoring coordinate frame.
    ad=bpy.data.objects['RT_V9_DE50X'].animation_data
    by_start={int(s.frame_start):(tr,s)for tr in ad.nla_tracks for s in tr.strips}
    entries=[]
    for cue in timeline:
        tr,s=by_start[cue['start']]
        check(s.type=='CLIP'and s.action and not s.modifiers and not s.fcurves,(s.name,'custom strip'))
        entries.append((tr,s.name,s.action,s.action_slot,s.frame_start,s.frame_end,
            {a:getattr(s,a)for a in ('action_frame_start','action_frame_end','scale','repeat','blend_type','extrapolation','influence','use_auto_blend','blend_in','blend_out','mute','use_reverse','use_sync_length')}))
    for tr,s in by_start.values():tr.strips.remove(s)
    for tr,name,act,slot,start,end,settings in entries:
        s=tr.strips.new(name,int(start),act)
        s.name=name
        if slot:s.action_slot=slot
        for attr,val in settings.items():
            if getattr(s,attr)!=val:setattr(s,attr,val)
        check(abs(s.frame_end-end)<.0001,(name,s.frame_end,end))
    bpy.context.scene.frame_set(6529)
def save_scene(label):
    dst=source.parent.parent/('Generated'+label[-8:-6])/label
    dst.parent.mkdir(parents=True,exist_ok=True)
    check(not dst.exists()and 'FINISHED'in bpy.ops.wm.save_as_mainfile(filepath=str(dst),compress=True,relative_remap=False),dst)
    read_scene(dst)
    return dst
def inspect_patch():
    # The recorded absolute base path in the original NPZ is provenance only.
    with np.load(work/'Data/V9_Index_R13.npz',allow_pickle=False)as record:
        zone,ids,points=(record[k] for k in ('zone','ids','coords'))
        check(points.shape==(615,1144,3)and np.isfinite(points).all(),'R13 contact data')
        mesh=bpy.data.objects['V9_Surface'].data
        check(len(set(zone))==1144 and min(zone)>=0 and max(zone)<len(mesh.vertices)and len(set(ids))==615,'R13 keys')
        co=np.empty((len(mesh.vertices),3),'f')
        for n,pt in zip(ids,points):
            b=mesh.shape_keys.key_blocks['R10_Inspect_%03d'%(int(n)+1)]
            b.data.foreach_get('co',co.ravel());co[zone]=pt;b.data.foreach_set('co',co.ravel())
    sc=bpy.context.scene;sc.name='DE-50X + V9   /   R13'
    sc['R13']='V9 / inspect • right index, skin only. R12 timing retained.'
    sc.frame_set(5445)
read_scene(source)
baseline=digest_scene()
print('BASELINE',baseline,flush=True)
assembled={};products={}
if data['mode']=='assemble':
    first='DE50X_V9_Standard_R12.blend';second='DE50X_V9_Standard_R13.blend'
    rebuild_tracks()
    new12=save_scene(first);assembled[first]=digest_scene()
    check(assembled[first]==baseline,('R12 roundtrip',assembled[first]))
    inspect_patch()
    new13=save_scene(second);assembled[second]=digest_scene()
    check(assembled[second]==data['reference'],('R13 roundtrip',assembled[second]))
    sys.path.insert(0,str(work))
    from local_blender import produce
    data['jobs']={first:dict(input=new12.relative_to(work).as_posix()),second:dict(input=new13.relative_to(work).as_posix())}
    products=produce(work,out,data)
check(not denied,denied)
with (work/'result.json').open('x',encoding='utf8')as fp:
    json.dump(dict(verified=verified,opened=sorted(seen),denied=denied,baseline=baseline,assembled=assembled,products=products),fp,ensure_ascii=False,indent=2)

