"""Isolated procedural re-authoring and UE 5.8 source-layer comparison."""
from pathlib import Path as P
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

import numpy as np

SUITE = P(__file__).resolve().parents[1]
ROOT = SUITE.parents[3]
LIB = SUITE.parent / 'WeaponCloseout'
FBX = SUITE.parent / 'CampfireFoodCloseout/RACK'
sys.path[:0] = [str(LIB), str(FBX)]
from compare import arr, arrays, child, corners, expanded, fbx, props, source_payload

EDITOR = ROOT / 'SourceAssets'
SCRIPTS = ROOT / 'Tools/Forging'
BUILD = ROOT / 'Source/FPSGAME/Building'
DATA = ROOT / 'Content/ColdSteelData'
KUKRI = EDITOR / 'Kukri20261020/model.json'
GUIDE = '/Game/Props/ForgeInteraction20260927/HammerRefine20261024/SM_ForgeHammerGuide'
STEEL = '/Game/Props/ForgeInteraction20260927/M_ForgeHotSteel'
BLENDER = P('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
WORK = ROOT / 'Work/ForgeVariants-01a2cd38'
GROUPS = {
    'DAO': ('tang_dao', 'ForgeBlankVariants20261015', 'SM_ForgeDaoBlank', ('ue_tang_dao', 'ue_zhanmadao')),
    'HAMMER': ('warhammer', 'ForgeHammerRefine20261024', 'SM_ForgeHammerBlank',
               ('ue_steel_warhammer', 'ue_runebound_warhammer', 'ue_thunder_god_hammer')),
    'SINGLE': ('single_handed', 'ForgeAllMelee20261024', 'SM_ForgeSingleHandedBlank',
               ('ue_kukri', 'ue_tactical_hatchet', 'ue_crystal_dagger')),
}

def need(value, why):
    if not value:
        raise ValueError(why)

def read(path):
    return json.loads(path.read_bytes())

def save(path, value):
    with path.open('x', encoding='utf8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def rel(p):
    return p.relative_to(ROOT).as_posix()

def asset(path):
    need(path.startswith('/Game/'), path)
    return ROOT / 'Content' / (path[6:].split('.')[0] + '.uasset')

def author(tag):
    if tag == 'SINGLE':
        return SCRIPTS / 'author_single_handed_blank.py'
    return SCRIPTS / 'author_blank_variants.py'

def inventory(tag):
    branch, directory, prefix, outputs = GROUPS[tag]
    src = EDITOR / directory
    supply = [author(tag)]
    if tag == 'SINGLE':
        supply.append(KUKRI)
    refs = [src/'authored.json', src/'import_receipt.json',
            src/('single_handed_profile.json' if tag == 'SINGLE' else 'profiles.json'),
            src/('Single_Handed_Blank_Editable.blend' if tag == 'SINGLE' else 'Forge_Blank_Variants_Editable.blend'),
            DATA/'forge-blanks.json', DATA/'forge-grip.json', DATA/'forging-recipes.json', asset(STEEL)]
    refs += [BUILD/f for f in ['ForgeInteraction.cpp','ForgeQuenchPresentation.cpp','ForgeHeatPresentation.cpp',
                              'ForgingSystem.cpp','ForgeBlankProfile.h']]
    profile = read(DATA/'forge-blanks.json')['profiles'][branch]
    need(len(profile['stages']) == 3, branch)
    for i, layer in enumerate(profile['stages']):
        name = prefix + str(i)
        need(layer['mesh'].endswith('/'+name), name)
        if tag == 'HAMMER':
            need(layer['mesh'] == GUIDE.rsplit('/',1)[0]+'/'+name, 'unapproved hammer edition')
        refs += [src/'Export'/(name+'.fbx'), asset(layer['mesh'])]
    if tag in ('SINGLE','HAMMER'):
        refs += [asset(GUIDE),asset(GUIDE.replace('SM_ForgeHammerGuide','M_ForgeHammerGuide'))]
    if tag == 'HAMMER':
        refs += [src/'Export/SM_ForgeHammerGuide.fbx', src/'delivery.json']
    if tag == 'DAO':
        refs += [asset('/Game/Props/ForgeInteraction20260927/SM_ForgeRing')]
    return dict(id='FG-'+tag+'-R01', production=list(map(rel, supply)),
                files={rel(p):sha(p) for p in supply+refs})

def produce(tag, dest, spec):
    area = dest/'isolated'
    area.mkdir(parents=True)
    for name in spec['production']:
        src, staged = ROOT/name, area/name
        staged.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(src, staged)
        need(sha(staged) == spec['files'][name], name)
    script = area/rel(author(tag))
    args = []
    branch, directory, _, _ = GROUPS[tag]
    if tag != 'SINGLE':
        # Select only the target procedural branch in the private copy. No
        # runtime profile JSON or legacy FBX is an input to this producer.
        text = script.read_text(encoding='utf-8-sig')
        need("profile_path=ROOT/" in text and 'outputs=[]' in text, 'author layout changed')
        if tag == 'DAO':
            text = text.split('outputs=[]')[0]
            text = text.replace("OUT = ROOT / 'SourceAssets/ForgeHammerRefine20261024'",
                                "OUT = ROOT / 'SourceAssets/ForgeBlankVariants20261015'")
            text += """
outputs = [author(dao, stage) for stage in dao['stages']]
bpy.data.objects['SM_ForgeDaoBlank2'].hide_set(False)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'Forge_Blank_Variants_Editable.blend'))
selected = dao
"""
        else:
            args = ['--','--warhammer-only']
            text = text.split('profile_path=ROOT/')[0] + '\nselected = hammer\n'
        text += """
(OUT/'result.json').write_text(json.dumps(dict(profile=selected, assets=outputs),ensure_ascii=False),encoding='utf8')
"""
        script.write_text(text,encoding='utf8')
    temp = area/'temp'
    temp.mkdir()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    for k in ('TEMP','TMP','TMPDIR','BLENDER_USER_CONFIG','BLENDER_USER_SCRIPTS'):
        env[k] = str(temp)
    with (dest/'blender.log').open('xb') as log:
        subprocess.run([str(BLENDER), '-b','--factory-startup','--offline-mode','--disable-autoexec','-t','3',
                        '--python-exit-code','2','-P',str(script),*args],
                       cwd=area,check=True,env=env,stdout=log,stderr=subprocess.STDOUT)
    output = area/'SourceAssets'/directory
    if tag == 'SINGLE':
        data = dict(profile=read(output/'single_handed_profile.json'),assets=read(output/'authored.json')['assets'])
    else:
        data = read(output/'result.json')
    blend, = output.glob('*.blend')
    need(blend.stat().st_size > 0 and not (area/'Content').exists(), 'isolation')
    data.update(editable=blend.relative_to(dest).as_posix(),editableSHA256=sha(blend),
                stagedAuthor=sha(script),logSHA256=sha(dest/'blender.log'))
    save(dest/'result.json',data)
    return output, data

def compare_mesh(row, src, dest, approved):
    output = P(row['file'])
    ref = src/'Export'/output.name
    pkg = asset(row['mesh'])
    need(output.resolve() == (dest/'Export'/ref.name).resolve(),output)
    need(P(approved['file']) == ref and all(approved[k]==row[k] for k in ('mesh','vertices','triangles')),ref)
    import_records = set(re.findall(rb'"RelativeFilename"\s*:\s*"([^"]+)"[^}]*?"FileMD5"\s*:\s*"([0-9a-fA-F]+)"',pkg.read_bytes()))
    original,md = next(iter(import_records))
    need(len(import_records)==1 and (pkg.parent/original.decode('utf8')).resolve()==ref,import_records)
    need(hashlib.md5(ref.read_bytes()).hexdigest()==md.decode().lower(),ref)
    new,slots,axes=fbx(output)
    old,old_slots,old_axes=fbx(ref)
    name=ref.stem
    need(new.keys()==old.keys()=={name} and slots==old_slots==['HotBlank'],ref)
    need(axes==old_axes and axes['UnitScaleFactor']==[1.] and axes['UpAxis']==[2],ref)
    obj,node=new[name]
    other,old_node=old[name]
    transform=props(node)
    need(transform==props(old_node) and transform['Lcl Scaling']==[100.,100.,100.] and
         np.allclose(transform['Lcl Rotation'],[0,0,180],rtol=0,atol=1.e-5),transform)
    current,reference=arrays(obj),arrays(other)
    need(current.keys()==reference.keys(),name)
    for k,layer in current.items():
        need(layer.dtype==reference[k].dtype and np.array_equal(layer,reference[k]),(name,k))
    guide=row['mesh']==GUIDE
    expected=GUIDE.replace('SM_ForgeHammerGuide','M_ForgeHammerGuide') if guide else STEEL
    materials=set(s.decode()for s in re.findall(rb'/Game/[\w/]+/M_[\w]+',pkg.read_bytes()))
    need(materials=={expected} and asset(expected).is_file(),(name,materials))
    e,layout,bulk=source_payload(pkg)
    xyz=arr(obj,b'Vertices').reshape(-1,3)*[100,-100,100]
    ix=arr(obj,b'PolygonVertexIndex')
    uv=expanded(obj,b'UV')
    uv[:,1]=1-uv[:,1]
    normals=expanded(obj,b'Normal')*[1,-1,1]
    tri=e['Triangles__VertexInstanceIndex']
    need(row['vertices']==len(xyz) and row['triangles']==len(tri),row)
    src_corner,face,detail=corners(ix,e,name,xyz)
    need(not detail.get('collapsed'),name)
    need(layout['names']['PolygonGroups__ImportedMaterialSlotName']==slots,slots)
    slot_indices=arr(child(obj,b'LayerElementMaterial'),b'Materials')
    need(np.array_equal(np.broadcast_to(slot_indices,(int((ix<0).sum()),))[face],
                        e['Triangles__PolygonGroupIndex']),name)
    errors=dict(positionCm=float(np.max(abs(xyz-e['Vertices__Position']))),
                uv=float(np.max(abs(uv[src_corner]-e['VertexInstances__TextureCoordinate'][tri.ravel()]))),
                normalComponent=float(np.max(abs(normals[src_corner]-e['VertexInstances__Normal'][tri.ravel()]))))
    need(errors['positionCm']<4e-6 and errors['uv']<1e-6 and errors['normalComponent']<1e-6,errors)
    colors=np.unique(e['VertexInstances__Color'],axis=0)
    need(len(colors)==1 and np.allclose(colors[0],[1]*4 if guide else [.07818742,0,0,1],atol=1e-6),colors)
    if guide:
        need(np.array_equal(np.min(uv,axis=0),[0,0])and np.array_equal(np.max(uv,axis=0),[1,1]),'guide')
        need(np.allclose(np.ptp(xyz,axis=0),[3.7,3.7,0],atol=1e-6),'guide extent')
    return dict(package=rel(pkg),packageSHA256=sha(pkg),sourceGeometrySHA256=bulk,approved=rel(ref),
                approvedSHA256=sha(ref),outputSHA256=sha(output),ueImportMD5=md.decode(),originalPath=original.decode(),
                exactArrays=len(current),vertices=len(xyz),triangles=len(tri),orientedCorners=len(src_corner),
                material=expected,materialSlot=slots[0],ueWearColor=colors[0].tolist(),materialByFaceExact=True,
                triangleWindingExact=True,extentsCm=np.ptp(xyz,axis=0).tolist(),maxError=errors)

def contacts(profile):
    # Mirror ForgePlanePoint -> WorkYaw 180 -> FColdSteelForgeBlank::SurfaceHeight.
    need(read(DATA/'forge-grip.json')['station_layout']['work_yaw']==180,'work yaw')
    need(profile['grip_cm']==[-24,0,.475] and len(profile['points'])==8,'contact contract')
    cx,cy=profile.get('eye_center_cm',(0,0))
    rx,ry=profile.get('eye_radius_cm',(0,0))
    lo,hi=profile['crown']
    def top(sections,x,y):
        if rx and ry and ((x-cx)/rx)**2+((y-cy)/ry)**2<1:
            return None
        for a,b in zip(sections,sections[1:]):
            if a[0]<=x<=b[0]:
                t=(x-a[0])/(b[0]-a[0])
                low,high,peak,edge=[u+(v-u)*t for u,v in zip(a[1:],b[1:])]
                if low<=y<=high:
                    s=(y-low)/(high-low)
                    weight=s/lo if s<lo else (1-s)/(1-hi) if s>hi else 1
                    return edge+(peak-edge)*weight
        return None
    stages=[]
    for stage in profile['stages']:
        sections=stage['sections']
        need(all(a[0]<b[0]for a,b in zip(sections,sections[1:])),stage['mesh'])
        gx,gy,gz=profile['grip_cm']
        height=top(sections,gx,gy)
        need(height and 0<gz<height,'grip')
        points=[]
        for u,v in profile['points']:
            x,y=(.375-v)*60,(.5-u)*24
            z=top(sections,x,y)
            need(z is not None and z>0,(stage['mesh'],x,y))
            points.append([x,y,z])
        if rx:need(top(sections,cx,cy)is None,'hammer eye')
        stages.append(dict(mesh=stage['mesh'],gripTopCm=height,targetCentersCm=points))
    return dict(gripCm=profile['grip_cm'],stages=stages,
            quenchTip=profile['quench_tip_cm'],quenchHeel=profile['quench_heel_cm'],
            quenchDrop=profile['quench_drop_cm'],strikeRadius=profile.get('strike_radius_cm',1.85),
            heatSpan=profile['heat_span_cm'],aim=[profile['aim_min'],profile['aim_max']])

def consumers(tag,profile):
    branch,_,_,outputs=GROUPS[tag]
    recipes=[r for r in read(DATA/'forging-recipes.json')['recipes'] if r.get('blank','sword')==branch]
    need(sorted(outputs)==sorted(r['output']for r in recipes),outputs)
    guide=GUIDE if tag!='DAO' else '/Game/Props/ForgeInteraction20260927/SM_ForgeRing'
    need(asset(guide).is_file(),guide)
    terms={'ForgeInteraction.cpp':['SM_ForgeRing','HammerRefine20261024/SM_ForgeHammerGuide','bReadableGuide',
                                 'BlankMeshOffsets','Profile->SurfaceHeight','BlankProfile()->Grip','work_yaw'],
           'ForgingSystem.cpp':['forge-blanks.json','forging-recipes.json','"sections"','"blank"'],
           'ForgeHeatPresentation.cpp':['HeatSpan','SurfaceHeight'],
           'ForgeQuenchPresentation.cpp':['QuenchDrop','QuenchTip','QuenchHeel'],
           'ForgeBlankProfile.h':['CrownWeight','EyeRadius','SurfaceHeight']}
    sites={}
    for n,tokens in terms.items():
        lines=(BUILD/n).read_text(encoding='utf-8-sig').splitlines()
        sites[n]={s:[i for i,line in enumerate(lines,1) if s in line] for s in tokens}
        need(all(sites[n].values()),sites[n])
    return dict(blank=branch,guide=guide,recipes=recipes,sourceLines=sites,contacts=contacts(profile))

def run(tag,stage,batch):
    need(stage in ('trial','official') and tag in GROUPS and P.cwd()==ROOT,'project root, stage')
    need(re.fullmatch('[a-zA-Z0-9_-]{1,40}',batch),batch)
    dest=WORK/(tag+'-'+batch)
    need(dest.resolve()==dest and not dest.exists(),dest)
    pin=SUITE/tag/'inputs.json'
    spec=read(pin)
    need(spec==inventory(tag),'Changed authoring data or reference assets')
    output,data=produce(tag,dest,spec)
    branch,directory,prefix,_=GROUPS[tag]
    src=EDITOR/directory
    profile=read(DATA/'forge-blanks.json')['profiles'][branch]
    approved=read(src/'single_handed_profile.json') if tag=='SINGLE' else read(src/'profiles.json')['profiles'][branch]
    need(data['profile']==approved==profile,'Profile mismatch for '+branch)
    consumers_report=consumers(tag,profile)
    expected={row['mesh']for row in profile['stages']}
    if tag=='HAMMER':
        expected.add(GUIDE)
    need(expected=={r['mesh']for r in data['assets']} and len(expected)==len(data['assets']),'mesh list')
    saved={p.split('.')[0]for p in read(src/'import_receipt.json')['saved']}
    need(expected<=saved,'saved mesh receipt')
    authored={row['mesh']:row for row in read(src/'authored.json')['assets'] if row['mesh'] in expected}
    comparison={row['mesh']:compare_mesh(row,src,output,authored[row['mesh']])for row in data['assets']}
    inputs={(ROOT/k).resolve().as_posix():v for k,v in spec['files'].items()}
    tools={rel(p):sha(p)for p in [P(__file__).resolve(),SUITE/tag/'rebuild.py',pin,
                                  FBX/'compare.py',LIB/'blocks.py',LIB/'mesh_layers.py']}
    need(inventory(tag)==spec,'Reference changed during production')
    for r in data['assets']:
        r['file']=P(r['file']).relative_to(dest).as_posix()
    proof=dict(id=spec['id'],stage=stage,passed=True,at=datetime.datetime.now().astimezone().isoformat(),
               inputs=dict(files=inputs),tools=tools,production=data,comparison=comparison,consumers=consumers_report,
               totalArrays=sum(q['exactArrays'] for q in comparison.values()),runtimeTested=False,ueRun=False)
    save(dest/'evidence.json',proof)
    print('PASS',tag,stage,batch,proof['totalArrays'],flush=True)
