"""Generate real bows, arrows and staff animation controls from registered files, into a new workspace."""
from pathlib import Path
import sys,os,re,subprocess,shutil,json,hashlib
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from catalog import *
HERE=Path(__file__).resolve().parent
from streaming import room
sys.path.insert(0,str(T/'Round16'))
from mesh16 import mesh
import numpy as np
A=D/'BowArrowVariants20260927'
ARROW=D/'DarkBow20260925/ArmsV2'
HIGH=D/'WoodSteelLongbow20261026'
FRONT=D/'FrontierCompoundBow20261122'
STAFF=D/'ApprenticeStaff20260927'
HOLD=STAFF/'PrimaryWholeArmV28'
DARK=W/'DarkBowRestAlign_20261224'
SIGHTS=W/'BowFactorySights_20261223'
FARM=ROOT/'Tools'
PATHS={'BW01':FARM/'DarkBowRestAlign_20261224/build_aligned_rests.py','BW02':FARM/'BowFactorySights_20261223/build_factory_sights.py','BW03':FRONT/'RigContactR2/refine.py','ST01':HOLD/'author_motion.py','ARROWS':A/'author_arrows.py'}
def inputs(g):
    rows={rel(PATHS[g]):PATHS[g]}
    if g in ('BW01','BW02','ARROWS'):
        editable={'BW01':DARK/'DarkBow_AlignedRests.blend','BW02':SIGHTS/'WoodSteel/SM_WoodSteel_HighlandIronSight.blend','ARROWS':A/'Bow_ArrowVariants.blend'}[g]
        rows[editable.name]=editable
    if g=='ARROWS':
        p=ARROW/'WoodArrow_Editable.blend'
        rows[rel(p)]=p
    elif g=='BW01':
        for n in ['original','steady','swift','heavy']:
            rows['Probes/dark_riser_'+n+'.fbx']=D/('BowFlex20260927/Export/SK_Bow_Flex_'+n.title()+'.fbx')
        rows['Probes/dark_grip.fbx']=D/'BowGripContact20260927/Export/SM_Bow_GripWrap_Fitted.fbx'
        for n in ['WovenLinen','SlimLeather','PaddedLeather']:
            p=D/('BowGripSeries20260927/Export/SM_Bow_Grip_'+n+'.fbx')
            rows[rel(p)]=p
    elif g=='BW02':
        rows['Probes/ws_riser_original.fbx']=HIGH/'Export/SK_WoodSteelLongbow_Original.fbx'
        for p in files(SIGHTS/'WoodSteel/Textures'):rows['Product/WoodSteel/Textures/'+p.name]=p
    elif g=='BW03':
        for p in [FRONT/'RigContactR2/wheel_geometry.py',FRONT/'FrontierCompoundBow.blend']:rows[rel(p)]=p
        import zlib
        recipe=F/LIB/'Recipes/Weapons/FrontierCompoundBow20261122/FrontierCompoundBow.blend.rebuild'
        for _,n,_,_ in json.loads(zlib.decompress(recipe.read_bytes()))['images']:
            require(sha(F/n)==Path(n).stem,n)
            rows[n]=F/n
    else:
        p=STAFF/'ArmSupportV13/full-pose.json';rows[rel(p)]=p
    for n,p in rows.items():
        q=p.resolve(strict=True)
        require(p==q or any(p.is_relative_to(base)and q==W/base.name/p.relative_to(base)for base in (FRONT,STAFF)),p)
    return {n:p.resolve(strict=True) for n,p in rows.items()}
def reference(g):
    if g=='ARROWS':return sorted((A/'Export').glob('*.fbx'))+[A/'authoring.json',A/'materials.json']
    if g=='BW01':return sorted((DARK/'FBX').glob('*.fbx'))+[DARK/'fit_audit.json']
    if g=='BW02':return [SIGHTS/'WoodSteel/SM_WoodSteel_HighlandIronSight.fbx',SIGHTS/'build_manifest.json']
    if g=='BW03':return sorted((FRONT/'RigContactR2/Export').glob('*.fbx'))+[FRONT/'RigContactR2/anchors.json']
    return [C/'Staff/StaffAuthoredPrimaryV28.h',C/'Staff/StaffPrimaryKeys.h',HOLD/'v30-kinetic-curve.json']
def convert(g,script):
    s=script.read_text(encoding='utf-8-sig')
    if g in ('BW01','BW02'):
        s=re.sub(r'^ROOT = Path\(r".*?\)$','ROOT = Path.cwd()',s,flags=re.M)
        s=re.sub(r'^PROBE_DIR = .*$','PROBE_DIR = ROOT / "Probes"',s,flags=re.M)
        s=re.sub(r'^SRC_OUT = .*$','SRC_OUT = ROOT / "Product"',s,flags=re.M)
        s=s.replace('bpy.ops.import_scene.fbx(filepath=str(fbx_path))','bpy.ops.import_scene.fbx(filepath=str(fbx_path),use_image_search=False,use_anim=False)')
        if g=='BW02':
            s=s.split('def main():')[0]
            s=re.sub(r'FRONTIER_SIGHT_FBX = Path\(.*?\n\)','FRONTIER_SIGHT_FBX = None',s,flags=re.S)
            # Retain the published texture layers. No preview renders, rebakes or icon output.
            s=re.sub(r'^    tex_paths = bake_2k_pbr\(obj, m_body, met_sock, col_sock, rgh_sock, tex_dir, "T_WoodSteelSight_Body".*?$', '    tex_paths = {q.name:str(q) for q in tex_dir.iterdir()}',s,flags=re.M)
            s=s.replace('    rewire_material_to_baked_textures(m_body, tex_paths)','    # The assembly retains procedural author controls.')
            s+='\nPath("built.json").write_text(json.dumps(build_woodsteel_bow_sight()))\n'
    if g=='ARROWS':
        s=s.split('# Macro product icons:')[0]
        require('Bow_ArrowVariants.blend'in s and 'ops.render'not in s,'arrows')
    if g=='BW03':s=s.replace("bpy.ops.wm.open_mainfile(filepath=str(P.parent/'FrontierCompoundBow.blend'))","bpy.ops.wm.open_mainfile(filepath=str(P.parent/'FrontierCompoundBow.blend'),use_scripts=False)\nretarget_images()")
    return s
def compare(a,b):
    x,m=mesh(a);y,n=mesh(b)
    require(set(x)==set(y)and m==n,(a,m,n,set(x)^set(y)))
    result={}
    for k in x:
        require(x[k].shape==y[k].shape,(a.name,k,x[k].shape,y[k].shape))
        if np.array_equal(x[k],y[k]):continue
        result[k]=float(np.max(np.abs(x[k].astype('f8')-y[k].astype('f8'))))
    return dict(mask=list(m),arrays=len(x),different=result,vertices=len(x['/Vertices'])//3,indices=len(x['/PolygonVertexIndex']))
def operate(g,name):
    require(g in PATHS and re.fullmatch('[A-Za-z0-9_-]{1,48}',name),g)
    d=WORK/'Archery'/g/name
    require(not d.exists()and d.resolve()==d,d)
    args=inputs(g)
    record={n:dict(source=rel(p),sha=sha(p))for n,p in args.items()}
    if (HERE/(g+'.json')).exists():
        v=load(HERE/(g+'.json'))
        require(v['controls']==record,g)
    for n,p in args.items():
        require(plain(p)and not p.is_relative_to(ROOT/'Work') and not p.is_relative_to(NAS),p)
        savecopy(p,d/n,record[n]['sha'])
    script=d/rel(PATHS[g])
    script.write_text(convert(g,script),encoding='utf8')
    for p in ('Source/FPSGAME/Weapons/Staff','SourceAssets/FrontierCompoundBow20261122/RigContactR2/Export','Product/FBX','temp'): (d/p).mkdir(exist_ok=True,parents=True)
    dump(d/'allowed.json',dict(files=record,script=rel(PATHS[g]),job=g,staged=sha(script)))
    driver=d/'worker.py';savecopy(HERE/'worker.py',driver,sha(HERE/'worker.py'))
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',TEMP=str(d/'temp'),TMP=str(d/'temp'),OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
    env.update(APPDATA=str(d/'temp'),BLENDER_USER_RESOURCES=str(d/'temp/blender'),BLENDER_USER_EXTENSIONS=str(d/'temp/blender/extensions'))
    cmd=[sys.executable,'-I','-B','-X','utf8',str(driver)] if g=='ST01'else[str(BLENDER),'-b','--factory-startup','--disable-autoexec','--offline-mode','-t','2','--python-exit-code','43','-P',str(driver)]
    room(2800)
    with (d/'author.log').open('xb')as log:
        p=subprocess.run(cmd,cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    if p.returncode:raise RuntimeError((d/'author.log').read_text(encoding='utf8',errors='replace')[-900:])
    require(not load(d/'reads.json')['denied'],g)
    compared={};details={}
    controlled=g in ('BW01','BW02','ARROWS')
    if controlled:
        script=d/'finish.py';savecopy(HERE/'finish.py',script,sha(HERE/'finish.py'))
        (d/'Accepted').mkdir()
        dump(d/'finish.json',dict(files=record,job=g,script='finish.py',staged=sha(script),objects=[p.stem for p in reference(g)if p.suffix=='.fbx']))
        with (d/'finish.log').open('xb')as log:
            finished=subprocess.run(cmd+['--','finish'],cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        if finished.returncode:raise RuntimeError((d/'finish.log').read_text(encoding='utf8',errors='replace')[-670:])
        require(not load(d/'finish-reads.json')['denied'],g)
    for p in reference(g):
        n=rel(p);item=d/n
        if g=='BW01':item=d/'Product'/p.relative_to(DARK)
        if g=='BW02':
            if p.suffix=='.json':
                t=load(d/'built.json');old=load(p)['woodsteel']
                details[p.name]={k:t[k] for k in ('center_ue_cm','tris','r_in_cm','r_out_cm','materials')}
                require(all(old[k]==v for k,v in details[p.name].items()),p)
                continue
            item=d/'Product'/p.relative_to(SIGHTS)
        if p.suffix=='.fbx':
            if controlled:
                x,_=mesh(item);y,_=mesh(p)
                require(x['/Vertices'].shape==y['/Vertices'].shape and x['/PolygonVertexIndex'].shape==y['/PolygonVertexIndex'].shape,p)
                item=d/'Accepted'/p.name
            compared[n]=compare(item,p)
        elif p.suffix=='.h':
            ta=item.read_text(encoding='utf-8-sig');tb=p.read_text(encoding='utf-8-sig')
            details[p.name]=dict(equal=ta==tb,sha=digest(ta.encode()),lines=len(ta.splitlines()))
        else:
            a=load(item);b=load(p)
            if g=='ARROWS' and p.name=='authoring.json':a.pop('source');b.pop('source')
            if g=='BW01':a={k:a[k]for k in ('arrow_rest_cm_ue','arrow_radius_cm','saddle_z_cm','shaft_clearance_audit')};b={k:b[k]for k in a}
            details[p.name]=dict(equal=a==b,keys=list(a)[:20] if type(a)==dict else None)
    result=dict(controls=record,files=compared,details=details,refs={rel(p):sha(p)for p in reference(g)})
    dump(d/'comparison.json',result)
    print(g,[(Path(n).name,r['vertices'],list(r['different'].items())[:5])for n,r in compared.items()],details,flush=True)
    if (HERE/(g+'.json')).is_file():
        expected=load(HERE/(g+'.json'))['products']
        for data in (expected,result):
            for row in data['files'].values():
                require(all(('Tangent' in k or 'Binormal'in k) and v<=0.000001 for k,v in row['different'].items()),row)
                row.pop('different')
        require(expected==result,'author changed')
if __name__=='__main__':
    for g in sys.argv[2:]:
        try:operate(g,sys.argv[1])
        except Exception as e:print(g,'HELD',repr(e),flush=True)
