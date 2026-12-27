"""Underlapping flexible steel courses on the front of the knee. No change to the rigid shell."""
from pathlib import Path
import json,sys,os,math,gzip,shutil
sys.path.insert(0,str(Path(__file__).resolve().parent))
from routes import *
sys.path.insert(0,str(here.parent/'Stage2R9'))
import import_pg as pg
import unreal as u
revision=os.environ['PG_REVIEW_PASS']
if not (pg.base/'Content').samefile(PROJECT/'Content') or pg.base.name!='NativeHost':raise RuntimeError(pg.base)
pg.REV_TAG='PG_PlayerR2_'+revision
def smooth(k):
    t=min(1.,max(0.,k));return t*t*(3.-2.*t)
def shape(mesh,lod):
    d=json.loads(gzip.decompress(mesh.read_bytes()))
    bones={b['name']:b for b in d['bones']}
    for sign,side in [(1,'l'),(-1,'r')]:
        knee=bones['calf_'+side]
        thigh=bones['thigh_'+side]
        x0,y0,z0=knee['position']
        # Keep cloth under the proximal cuisse when the leg is flexed in a running stride.
        _,base0,count=next(r for r in d['regions'] if r[0]=='Legs_ArmingTrousers')
        for vi in range(base0,base0+count):
            x,y,z=d['positions'][vi]
            if x*sign<=0 or not 60<z<83:continue
            f=smooth((z-60)/9)*smooth((83-z)/7)*smooth((y-y0+3)/6)
            if f<=0:continue
            xref=x0+(thigh['position'][0]-x0)*((z-z0)/(thigh['position'][2]-z0))
            d['positions'][vi]=[x-(x-xref)*f*.12,y-(y-y0)*f*.18,z]
            row={j:w*(1.-f*.57) for j,w in d['weights'][vi]}
            row[thigh['index']]=row.get(thigh['index'],0.)+f*.57
            row=sorted(row.items(),key=lambda k:-k[1])[:8]
            d['weights'][vi]=[[j,w/sum(v for _,v in row)] for j,w in row]
        # Small changes in influence are distributed over several rows. The top/bottom are buried under
        # the cuisse and shin lames, with short returns at the wings. Knee backs remain open.
        profile=[(17.,5.68,6.05,1.),(14.,5.82,6.31,.995),(11.5,5.95,6.45,.956),
            (9.4,6.04,6.53,.896),(7.,6.05,6.55,.83),(5.5,6.07,6.75,.754),
            (4.,6.09,6.88,.668),(2.4,6.15,6.96,.58),(1.,6.15,7.05,.515),
            (-.55,6.12,6.97,.453),(-2.,6.11,6.84,.38),(-3.35,6.05,6.58,.311),
            (-4.8,5.99,6.22,.248),(-6.25,5.89,5.94,.174),(-7.8,5.73,5.52,.109),
            (-9.9,5.53,5.2,.062),(-12.,5.21,4.68,.025)]
        n=(36,26,18)[lod]
        offset=len(d['positions'])
        normals=[];uv=[]
        for j,(height,rx,ry,tw) in enumerate(profile):
            for i in range(n+1):
                ang=(i/n-.5)*4.46
                st,ct=math.sin(ang),math.cos(ang)
                lower=smooth((2.-height)/6.0)
                fold=.055*math.cos(height*1.7)*max(ct,0.)
                # Stay behind the existing raised shin lips even at the tip of the chevron.
                wing=1.-.12*smooth((-ct-.10)/.42)
                point=[x0+sign*(.91-.055*max(height,0.))+st*(rx+fold-.38-.48*lower)*wing,
                       y0+ct*(ry+fold-.25-1.24*lower)-.65*max(-ct,0.),z0+height+.59*max(ct,0.)**4]
                d['positions'].append(point)
                d['weights'].append([[thigh['index'],tw],[knee['index'],1.-tw]] if tw<1 else [[thigh['index'],1.]])
                normals.append([st,ct,0.]);uv.append([i/n,j/(len(profile)-1)])
                if not j or not i:continue
                a=j*(n+1)+i
                for face in ([a-n-2,a,a-n-1],[a-n-2,a-1,a]):
                    d['triangles'].append([offset+q for q in face])
                    d['normals'].append([normals[q] for q in face])
                    d['uv'].append([uv[q] for q in face])
                    d['triangle_materials'].append(d['keys'].index('Iron'))
        d['regions'].append(['Knee_InternalOverlap_'+side,offset,len(normals)])
    return d
def fix():
    dest2=src2/revision
    dest2.mkdir(exist_ok=True,parents=True)
    for name in ('R2.json','R2_saved.json'):
        if not (batch/('Initial_'+name)).exists():shutil.copy2(batch/name,batch/('Initial_'+name))
    recipe=read(batch/'Initial_R2.json')
    saved=read(batch/'Initial_R2_saved.json')
    for mode in ['','_boot']:
        part='Legs' if mode else 'LegsStandard'
        for lod,lev in enumerate(('','_LOD1','_LOD2')):
            name=part+lev+'.json.gz'
            geo=shape(src2/'Kaitlin'/name,lod)
            (dest2/name).write_bytes(gzip.compress(json.dumps(geo,separators=(',',':')).encode(),compresslevel=4,mtime=0))
        leaf='SK_PG_Legs_Kaitlin'+mode
        old=prefix+'/R2/Legs/Kaitlin/'+leaf
        entry=saved.pop(old)
        target=prefix+'/'+revision+'/Legs/Kaitlin'
        row=pg.save_skeletal_mesh(dest2/(part+'.json.gz'),entry['asset'],target,leaf,pg.E.load_asset(pg.POLICY_PATH))
        saved[target+'/'+leaf]=row
        recipe=json.loads(json.dumps(recipe).replace(entry['asset'],row['asset']))
        u.log('R2_ARM '+row['asset'])
    write(batch/'R2_saved.json',saved)
    write(batch/'R2.json',recipe)
fix()
# Re-load the saved revision and render only the changed legs and bone-dependent inspection cameras.
os.environ['PG_REVIEW_PASS']='R2'
r=here/'review.py'
studio_source=r.read_text(encoding='utf8')
exec(compile(studio_source.split('# Warm all four')[0],str(r),'exec'))
exec(compile('def knee_panel'+studio_source.split('def knee_panel',1)[1].split('if not rebind and version',1)[0],str(r),'exec'))
out=review/'R2'
log=read(out/'poses.json')
manifest=read(out/'cameras.json')
original=read(review/'Before/cameras.json')
base_shot=shot0
def locked(name,eye,aim,fov=38.,rt=wide):
    if name in original:
        record0=original[name]
        eye=V(*record0['eye']);aim=V(*record0['aim']);fov=record0['fov']
    manifest[name]=dict(eye=vector(eye),aim=vector(aim),fov=fov)
    base_shot(name,eye,aim,fov,rt)
    write(out/'cameras.json',manifest)
shoot=locked
for rig in ['DW715_l','DW715','DW715_r','M1911_l','M1911','M1911_r','Body','Bow','Traversal','Super90','FrostArms']:
    if any(k in original and original[k]!=manifest[k] for k in [rig+'_'+s for s in sides(rig)]):
        arm_views(rig,paths[rig],rig,.15)
world_set('Kaitlin')
for boot in (True,False):
    for role,t in [('Unarmed.Idle',.21),('Unarmed.Jog.Fwd',.22),('Crouch.Idle',.16)]:
        knee_panel(mo,'Tucked',boot,role,t)
u.log('R2_ARM KNEES READY')
