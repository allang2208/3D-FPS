"""FG-FX-R01: offline reconstruction and source-level readback of the confirmed effects."""
from pathlib import Path
import ast, datetime, hashlib, json, os, re, shutil, subprocess, sys, wave
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
LIB=HERE.parents[1]
sys.path[:0]=[str(LIB/'WeaponCloseout'),str(LIB/'CampfireFoodCloseout/RACK')]
import compare as c
import mesh_layers,blocks

BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
OUT=ROOT/'Work/ForgeFX-01a2cd38'
BASE=ROOT/'SourceAssets/ForgeInteraction20260927'
CONTRAST=ROOT/'SourceAssets/ForgeContrast20261024'
HEAT=ROOT/'SourceAssets/ForgeHeat20260927'
HEAVY=ROOT/'SourceAssets/ForgeHammerRefine20261024'
SCRIPT=ROOT/'Tools/Forging'
LIVE=ROOT/'Content/Props/ForgeInteraction20260927'
CODE=ROOT/'Source/FPSGAME/Building'
RING='SM_ForgeRing'
SPARK='SM_ForgeSpark'
DONOR='SM_ForgeHammerGuide'
WAV='ForgeHammerImpact.wav'
MP3='ForgeHammerImpact.mp3'
MATS=['M_ForgeGuide','M_ForgeHammerGuide','M_ForgeFume','M_ForgeHeatVeil','M_ForgeHotSteel','M_ForgeScaleSpark']
HEATMAP={'SteelSurface':'M_ForgeHotSteel','SteelIncandescence':'M_ForgeHotSteel','HeatVeil':'M_ForgeHeatVeil',
         'Guide':'M_ForgeGuide','RollingSmoke':'M_ForgeFume'}
TEXTURES={'M_ForgeFume':'/Game/Weapons/GunplayFX/T_MuzzleSmokeMantaflowV14',
          'M_ForgeHeatVeil':'/Game/Realistic_Starter_VFX_Pack_Vol2/Textures/T_NoiseNormal_A'}

def need(test,why):
    if not test:raise ValueError(why)
def sha(p):
    with p.open('rb')as s:return hashlib.file_digest(s,'sha256').hexdigest()
def md5(p):return hashlib.md5(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def emit(p,d):
    with p.open('x',encoding='utf8')as f:json.dump(d,f,ensure_ascii=False,indent=2)
def rel(p):return p.relative_to(ROOT).as_posix()
def live(name):return (LIVE/'HammerRefine20261024'if 'HammerGuide'in name else LIVE)/(name+'.uasset')
def source(name):return (HEAVY/'Export' if name==DONOR else BASE)/(name+'.fbx')
def code(name):return CODE/(name+'.cpp')
def imported(file):
    (path,signature),=set(re.findall(rb'"RelativeFilename"\s*:\s*"([^"]+)"[^}]*?"FileMD5"\s*:\s*"([a-fA-F0-9]{32})"',file.read_bytes()))
    return path.decode('utf8'),signature.decode().lower()
def inventory():
    production=[SCRIPT/name for name in ('author_guide_carrier.py','author_forge.py','forge_guide_material.py','forge_materials.py','author_sound.py')]
    production.extend([HEAT/(name+'.hlsl')for name in ('SteelSurface','SteelIncandescence','HeatVeil')])
    production.extend([CONTRAST/'Guide.hlsl', ROOT/'SourceAssets/ImpactSmokeCorrosion20260924/RollingSmoke.hlsl',BASE/'AudioSource'/MP3])
    refs=[source(name)for name in (RING,SPARK,DONOR)]+[live(name)for name in (RING,SPARK,DONOR,*MATS,'SW_ForgeHammerImpact')]
    refs.extend([ROOT/'Content'/(path[6:]+'.uasset')for path in TEXTURES.values()])
    refs.extend([SCRIPT/'improve_forge_contrast.py',SCRIPT/'import_forge_audio.py',BASE/'AudioSource/README.md',
                 BASE/'audio-import-20260927-184530.json',BASE/WAV,BASE/'import-20260927-104229.json',
                 CONTRAST/'Guide_Carrier_Editable.blend',CONTRAST/'saved_assets.json',
                 ROOT/'Content/ColdSteelData/forge-grip.json',ROOT/'Content/ColdSteelData/forge-blanks.json',
                 code('ForgeInteraction'),code('ForgeHeatPresentation'),code('ForgeQuenchPresentation')])
    return production,refs
def sources():
    production,refs=inventory()
    return dict(id='FG-FX-R01',production={rel(p):sha(p)for p in production},comparisons={rel(p):sha(p)for p in refs})
def isolated(folder,spec):
    area=folder/'isolated'
    need(not folder.exists() and area.resolve()==area,folder)
    area.mkdir(parents=True)
    temp=area/'tmp'
    temp.mkdir()
    for name,digest in spec['production'].items():
        dest=area/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/name,dest)
        need(sha(dest)==digest,dest)
    shutil.copyfile(HERE/'produce.py',area/'produce.py')
    env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'}
    for key in ('TEMP','TMP','TMPDIR','BLENDER_USER_CONFIG','BLENDER_USER_SCRIPTS'):env[key]=str(temp)
    with (folder/'author.log').open('xb')as f:
        for cmd in ([str(BLENDER),'-b','--factory-startup','--offline-mode','--disable-autoexec','-t','2','--python-exit-code','2','-P',str(area/'produce.py')],
                    [sys.executable,'-I','-B','-X','utf8',str(area/rel(SCRIPT/'author_sound.py'))]):
            need((area/rel(BASE/'AudioSource'/MP3)).is_file(),'missing recording')
            subprocess.run(cmd,check=True,cwd=area,env=env,stdout=f,stderr=subprocess.STDOUT)
    result=read(area/'produced.json')
    export=area/result['export']
    need(export.resolve().is_relative_to(area)and list(sorted(p.name for p in export.iterdir()))==[RING+'.fbx',SPARK+'.fbx'],export)
    need(not (area/rel(BASE)/(RING+'.fbx')).exists()and not (area/rel(CONTRAST)).joinpath('Export').exists(),'in-place author output')
    return area,export,result

def shaders(area):
    # Reassemble file and inline Custom sources as individual author layers.
    shaderDir=area/'Shaders'
    shaderDir.mkdir()
    current={k:live(k).read_bytes()for k in MATS}
    layers={k:[]for k in MATS}
    def include(name,key,body):
        b=body.encode('utf8')
        need(b in current[name],(name,key))
        path=shaderDir/(name+'-'+key+'.hlsl')
        path.write_bytes(b)
        layers[name].append(dict(layer=key,sha256=sha(path),bytes=len(b),offset=current[name].find(b)))
    for key,name in HEATMAP.items():
        p,=area.glob('SourceAssets/*/'+key+'.hlsl')
        body=p.read_text(encoding='utf-8-sig')
        include(name,key,body)
        if key=='Guide':include('M_ForgeHammerGuide',key,body)
    for script in ('forge_materials.py','forge_guide_material.py'):
        for n in ast.walk(ast.parse((area/'Tools/Forging'/script).read_bytes())):
            if not isinstance(n,ast.Call)or getattr(n.func,'id',None)!='custom' or not isinstance(n.args[1],ast.Constant):continue
            names=['M_ForgeGuide','M_ForgeHammerGuide']if script=='forge_guide_material.py'else[
                {'material':'M_ForgeHotSteel','sparks':'M_ForgeScaleSpark','smoke':'M_ForgeFume','veil':'M_ForgeHeatVeil'}[n.args[0].id]]
            for name in names:include(name,'inline-%d'%n.lineno,n.args[1].value)
    need([len(layers[name])for name in MATS]==[3,3,2,5,6,1],'Custom node coverage')
    for name,path in TEXTURES.items():
        need(path.encode()in current[name]and (ROOT/'Content'/(path[6:]+'.uasset')).is_file(),path)
    return dict(packages={name:dict(path=rel(live(name)),sha256=sha(live(name)),layers=layers[name])for name in MATS},textureInputs=TEXTURES)

def sound(area):
    generated=area/rel(BASE/WAV)
    path,old=imported(live('SW_ForgeHammerImpact'))
    recording=area/rel(BASE/'AudioSource'/MP3)
    need(Path(os.path.normpath(LIVE/path))==BASE/WAV and old==md5(BASE/WAV),'UE sound source or file changed')
    def pcm(p):
        with wave.open(str(p),'rb')as w:
            need((w.getframerate(),w.getnchannels(),w.getsampwidth())==(48000,1,2),p)
            return w.getnframes(),hashlib.sha256(w.readframes(w.getnframes())).hexdigest()
    n,h=pcm(generated)
    need((n,h)==pcm(BASE/WAV),'PCM content changed')
    receipt=read(BASE/'audio-import-20260927-184530.json')
    need(abs(n/48000-receipt['duration_seconds'])<1e-6 and receipt['asset'].split('.')[-1]=='SW_ForgeHammerImpact','sound duration')
    return dict(mp3=sha(recording),frames=n,rate=48000,bits=16,channels=1,pcmSHA256=h,
                originalWavSHA256=sha(BASE/WAV),convertedWavSHA256=sha(generated),importMD5=old,source=path)

def parse_fbx(p,name):
    models,mats,settings=c.fbx(p)
    need(list(models)==[name]and mats==(['HotBlank'] if name==DONOR else ['Guide']),p)
    g,node=models[name]
    attrs=c.props(node)
    need(settings['UnitScaleFactor']==[1.]and settings['UpAxis']==[2]and attrs['Lcl Scaling']==[100.,100.,100.]and
         np.allclose(attrs['Lcl Rotation'],[0,0,180],atol=1e-5,rtol=0)and np.allclose(attrs.get('Lcl Translation',[0,0,0]),0),attrs)
    need(not c.arr(c.child(g,b'LayerElementMaterial'),b'Materials').any(),'slot')
    return g,attrs,settings
def arrays(p,name):
    g,attrs,settings=parse_fbx(p,name)
    ref,original,units=parse_fbx(source(name),name)
    a,b=c.arrays(g),c.arrays(ref)
    need(attrs==original and settings==units and a.keys()==b.keys(),name)
    checked={}
    for k,v in a.items():
        need(np.array_equal(v,b[k]),(name,k))
        checked[k]=dict(size=len(v),sha256=hashlib.sha256(v.tobytes()).hexdigest())
    return g,checked

def ring_boundary(tri):
    edges={(int(a),int(b))for t in tri for a,b in zip(t,np.roll(t,-1))}
    return sorted((a,b)for a,b in edges if (b,a)not in edges)
def compare_geometry(name,path):
    g,checked=arrays(path,name)
    target=live(name)
    import_path,import_md5=imported(target)
    ref=source(name)
    need(Path(os.path.normpath(target.parent/import_path))==ref and import_md5!=md5(ref),name)
    pos=c.arr(g,b'Vertices').reshape(-1,3)*[100,-100,100]
    ix=c.arr(g,b'PolygonVertexIndex')
    tri=np.where(ix<0,~ix,ix).reshape(-1,3)
    need(np.all(ix.reshape(-1,3)[:,2]<0),'triangle export')
    uv=c.expanded(g,b'UV');uv[:,1]=1.-uv[:,1]
    normal=c.expanded(g,b'Normal')*[1,-1,1]
    e,layout,bulk=c.source_payload(target)
    ue=e['Triangles__VertexInstanceIndex']
    indices=e['VertexInstances__VertexIndex'][ue]
    rows=ue.ravel()
    need(not e['Triangles__PolygonGroupIndex'].any()and b'/Game/Props/ForgeInteraction20260927/M_ForgeGuide' in target.read_bytes(),'Guide binding')
    slots=layout['names']['PolygonGroups__ImportedMaterialSlotName']
    info={}
    if name==RING:
        donor,donor_layout,donor_hash=c.source_payload(live(DONOR))
        need(imported(live(DONOR))[1]==md5(source(DONOR)),'donor import')
        need(len(tri)==len(indices)==2 and len(pos)==4 and slots==['None'],'ring')
        for layer in ('Vertices__Position','VertexInstances__VertexIndex','Triangles__VertexInstanceIndex',
                      'VertexInstances__Normal','VertexInstances__Tangent','VertexInstances__TextureCoordinate',
                      'VertexInstances__Color','VertexInstances__BinormalSign','Triangles__PolygonGroupIndex'):
            need(np.array_equal(e[layer],donor[layer]),layer)
        need(ring_boundary(tri)==ring_boundary(indices)and len(ring_boundary(tri))==4,'quad winding')
        need(np.allclose(pos[:,2],0) and np.allclose(uv,pos[tri.ravel(),:2]/3.7+.5,atol=1e-7),'affine UV')
        order=np.array([np.flatnonzero(tri.ravel()==i)[0]for i in indices.ravel()])
        need(np.array_equal(uv[order],e['VertexInstances__TextureCoordinate'][rows]),'surface continuity')
        need(np.all(e['VertexInstances__Color']==1),'white carrier')
        info.update(hammerSource=rel(live(DONOR)),donorImportMD5=md5(source(DONOR)),donorSlot=donor_layout['names']['PolygonGroups__ImportedMaterialSlotName'],
            donorBulkSHA256=donor_hash,donorOrientedTrianglesEqual=True,donorCornerLayersEqual=True,
            distinctEdgeHardness=not np.array_equal(e['Edges__IsHard'],donor['Edges__IsHard']),
            fbxTriangles=tri.tolist(),ueTriangles=indices.tolist(),orientedBoundary=ring_boundary(tri),
            triangulation='Opposite diagonal on the same planar quad. Welded corner UVs are affine on the full quad.',
            slotNote='The GeometryScript copy preserved the runtime material at slot 0. Imported slot label None is not the name of the FBX material.',
            runtimeMaterial='M_ForgeGuide / M_ForgeHammerGuide per blank profile')
    else:
        need(len(tri)==188 and len(indices)==84 and slots==['Guide'],'spark')
        # Preserve winding. Only cyclic rotations are accepted.
        mapping={tuple(t[np.roll(np.arange(3),k)]):(j,np.roll(np.arange(3),k)+3*j)
                 for j,t in enumerate(tri)for k in range(3)}
        need(len(mapping)==3*len(tri),'ambiguous faces')
        hits=[mapping[tuple(t)] for t in indices]
        order=np.concatenate([x[1]for x in hits])
        used={x[0]for x in hits}
        need(len(used)==84 and np.array_equal(tri.ravel()[order],indices.ravel()),'oriented faces')
        omitted=sorted(set(range(len(tri)))-used)
        xyz=pos[tri]
        areas=np.linalg.norm(np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0]),axis=1)*.5
        need(len(omitted)==104 and areas[omitted].min()>0 and areas[omitted].max()<areas[sorted(used)].min(),'small faces')
        need(np.allclose(e['VertexInstances__Color'],[.07818742,0,0,1]),'wear')
        info.update(orientedTriangleIndicesEqual=True,fbxFaces=len(tri),ueFaces=len(indices),retainedSourceIndices=[int(t[0]) for t in hits],
            excluded=[dict(fbxIndex=i,areaCm2=float(areas[i]))for i in omitted],
            smallestRetainedAreaCm2=float(areas[sorted(used)].min()),largestExcludedAreaCm2=float(areas[omitted].max()),
            color=dict(fbx=c.arr(c.child(g,b'LayerElementColor'),b'Colors').tolist(),editor=e['VertexInstances__Color'][0].tolist()),
            runtimeMaterial='M_ForgeScaleSpark (instance override)')
    err=dict(positionCm=float(np.abs(pos-e['Vertices__Position']).max()),
             uv=float(np.abs(uv[order]-e['VertexInstances__TextureCoordinate'][rows]).max()),
             normalComponent=float(np.abs(normal[order]-e['VertexInstances__Normal'][rows]).max()))
    need(err['positionCm']<1e-6 and err['uv']<1e-6 and err['normalComponent']<1e-6,err)
    return dict(asset=name,file=rel(ref),sha256=sha(ref),outputSHA256=sha(path),originalMD5=import_md5,
                currentMD5=md5(ref),originalFile=import_path,sourceMatchesHistoricDigest=False,
                package=rel(target),packageSHA256=sha(target),editorGeometrySHA256=bulk,positions=len(pos),slotLabels=slots,
                exactArrays=len(checked),layers=checked,maxError=err,materialByTriangleExact=True,**info)

def bindings():
    roles={code('ForgeInteraction'):['SM_ForgeSpark','SM_ForgeRing','SW_ForgeHammerImpact','SM_ForgeHammerGuide',
                'M_ForgeScaleSpark','ScaleSparks->SetMaterial(0,SparkSurface)','M_ForgeFume','M_ForgeHeatVeil',
                'bReadableGuide=R->Blank==FName(TEXT("warhammer"))||R->Blank==FName(TEXT("single_handed"))',
                'HeatRing->SetStaticMesh(Guide)','ContactSeconds=Data->GetNumberField','StrikeRadius/1.85f','ImpactSound)','EmitHotImpact(Surface)'],
           code('ForgeHeatPresentation'):['ImpactPoint','ImpactAge','HeatVeil->SetVisibility','ImpactPulse',
                'ScaleSparks->SetCustomDataValue(I,0','ScaleSparks->SetCustomDataValue(I,1','Steam'],
           code('ForgeQuenchPresentation'):['SteamOrigin=','QuenchTime','QuenchPoint'],
           SCRIPT/'improve_forge_contrast.py':['copy_mesh_from_static_mesh','copy_mesh_to_static_mesh','SM_ForgeHammerGuide','SM_ForgeRing','ring.set_material(0, guide)'],
           SCRIPT/'forge_guide_material.py':['disable_depth_test','MaterialExpressionEyeAdaptationInverse','MTP_AFTER_DOF']}
    locations={}
    for p,targets in roles.items():
        lines=p.read_text(encoding='utf-8-sig').splitlines()
        found={term:[i for i,v in enumerate(lines,1)if term in v]for term in targets}
        need(all(found.values()),(p,[k for k,v in found.items()if not v]))
        locations[rel(p)]=found
    initial=read(BASE/'import-20260927-104229.json')
    revision=read(CONTRAST/'saved_assets.json')
    ids={'sword','tang_dao','warhammer','single_handed'}
    need({RING,SPARK,'SW_ForgeHammerImpact'}<={x.split('.')[-1]for x in initial['saved']},'September source')
    need(set(revision['blank_profiles'])==ids and RING in {s.split('.')[-1]for s in revision['saved']},'October update')
    grip=read(ROOT/'Content/ColdSteelData/forge-grip.json')
    need(grip['contact_seconds']==.25 and grip['stroke_seconds']==.73,'stroke timing')
    profiles=read(ROOT/'Content/ColdSteelData/forge-blanks.json')['profiles']
    need(set(profiles)==ids and profiles['single_handed']['strike_radius_cm']==1.3,'profiles')
    return dict(references=locations,contactSeconds=grip['contact_seconds'],strokeSeconds=grip['stroke_seconds'],
                profiles={k:dict(carrier=DONOR if k in ('warhammer','single_handed')else RING,
                    strikeRadiusOverrideCm=v.get('strike_radius_cm'))for k,v in profiles.items()})

def run(stage,batch):
    need(stage in ('trial','official')and re.fullmatch('[a-zA-Z0-9_-]{1,38}',batch)and ROOT==Path.cwd(),batch)
    spec=read(HERE/'inputs.json')
    need(spec==sources(),'source drift')
    programs=[HERE/'inputs.json',HERE/'produce.py',HERE/'rebuild.py',LIB/'WeaponCloseout/blocks.py',LIB/'WeaponCloseout/mesh_layers.py',
              LIB/'CampfireFoodCloseout/RACK/compare.py',HERE/'history.json']
    tools={rel(p):sha(p)for p in programs}
    files={p.resolve().as_posix():sha(p)for part in inventory()for p in part}
    folder=OUT/batch
    area,export,result=isolated(folder,spec)
    comparison={name:compare_geometry(name,export/(name+'.fbx'))for name in (RING,SPARK)}
    history=read(HERE/'history.json')
    need(history['current']==comparison[RING]['editorGeometrySHA256']and
         history['recordingSHA256']==files[(BASE/'AudioSource'/MP3).resolve().as_posix()],'history mismatch')
    materials=shaders(area)
    audio=sound(area)
    use=bindings()
    need(sources()==spec and all(sha(ROOT/k)==v for k,v in tools.items()),'inputs changed during production')
    evidence=dict(id='FG-FX-R01',stage=stage,passed=True,at=datetime.datetime.now().astimezone().isoformat(),
         tools=tools,inputs=dict(files=files),production=result,comparison=comparison,materials=materials,
         sounds=audio,consumers=use,history=history,ueProcess=False,runtimeTested=False,rendered=False,gameDataChanged=False)
    emit(folder/'evidence.json',evidence)
    print('PASS',stage,folder,export,sorted(comparison),flush=True)
if __name__=='__main__':run(*sys.argv[1:])
