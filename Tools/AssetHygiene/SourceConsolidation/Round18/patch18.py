"""Private cutover candidates for the two remaining direct historical readers."""
from archive18 import *
import ast
STATION=U/'M16TacticalReview_20261220/station.py'
REVIEW=U/'M4TacticalSeat_20261219/EnergyFinish_R4'
IMP=TOOLS/'QBZ191Obsidian_20261215/RearReview/import_revision.py'
OBS=P/'QBZ191Obsidian_20261215/V5_1'
def old_ob():
    return {n:OBS/'UE_Before'/(n+'.uasset')for n in ['SK_QBZ191_Obsidian_Manny','Textures/T_OBS_A_BaseColor','Textures/T_OBS_A_ORM']}
def targets(g):
    return {'AR03':{REVIEW/n for n in ('views.py','build.ps1','compare.html')},'AR05':{IMP},'AR06':{STATION}}.get(g,set())
def stage(g):
    before=base(g)
    def put(p,t):
        require(p in targets(g)and sha(p)==before[rel(p)]['sha256'],p)
        q=plan(g)/rel(p);q.parent.mkdir(parents=True,exist_ok=True)
        if p.suffix=='.py':ast.parse(t)
        with q.open('x',encoding='utf8',newline='\n')as f:f.write(t)
    if g=='AR03':
        p=REVIEW/'views.py'
        s=code(p).replace("old=dest.parent/'EnergyFinish_R3'/'M4_Energy_Finish_R3.blend'\n",'')
        s=s.replace("    sc=open_file(old if key=='R3' else new)","    if key!='R4':raise ValueError('Use the archived review bundle for R3')\n    sc=open_file(new)")
        put(p,s)
        p=REVIEW/'build.ps1'
        s=code(p).replace("$steps+=@('views','views')","$steps+=@('views')").replace("    $version='R3'","    $version='R4'")
        start=s.index("                if($version -eq 'R3')")
        stop=s.index('\n            }',start)
        s=s[:start]+"                $viewArgs=@('R4','Detail','Checkering','Status','Receiver','Reactor','Hero','Rifle','BL01')"+s[stop:]
        put(p,s)
        p=REVIEW/'compare.html';s=code(p).split('<main>')[0]
        s=s[:s.index('</style>')].replace('R3 / R4','R4')
        put(p,s+'''#after{position:static;clip-path:none}figure input{position:static;width:auto;opacity:1}figure:not(.compare) :is(#before,i,input){display:none}
</style><main><header><h1>能量加速 · R4 构造审阅</h1><small>R4</small></header>
<nav id="tabs"></nav>
<figure id="viewer"><img id="after" alt="当前视图"><img id="before" alt="自选对照"><i></i><input type="range" id="split" min="0" max="100" value="38" aria-label="对比分隔位置"></figure>
<footer><label>选择同视角对照图 <input id="image" type="file" accept="image/*"></label><a id="original" target="_blank" rel="noopener">打开原图</a></footer></main>
<script>
const el=id=>document.getElementById(id)
let url=''
function clearFile(){
 if(url)URL.revokeObjectURL(url)
 url=''
 el('before').removeAttribute('src')
 el('viewer').classList.remove('compare')
}
el('image').onchange=()=>{
 const file=el('image').files[0]
 clearFile()
 if(file){url=URL.createObjectURL(file);el('before').src=url;el('viewer').classList.add('compare')}
}
el('split').oninput=()=>el('viewer').style.setProperty('--p',el('split').value+'%')
const views={Detail:'机匣整体',Checkering:'菱纹与铜标',Status:'指示灯',Receiver:'右侧透视',Reactor:'聚能核心',Hero:'整体',Rifle:'侧面',BL01:'挂件'}
for(const [key,label]of Object.entries(views)){
 const button=document.createElement('button')
 button.textContent=label
 button.onclick=()=>{
  clearFile()
  el('image').value=''
  for(const btn of document.querySelectorAll('button'))btn.setAttribute('aria-pressed',btn===button)
  el('after').src=el('original').href='R4_'+key+'.png'
 }
 el('tabs').appendChild(button)
}
el('tabs').firstChild.click()
</script></html>
''')
    if g=='AR05':
        expected={n:before[rel(p)]['sha256']for n,p in old_ob().items()}
        require(all(sha(p)==expected[n]for n,p in old_ob().items()),'predecessor')
        s=code(IMP).replace("task='QBZ191Obsidian_20261215'",'''import sys
sys.path.insert(0,str(root/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
# Preserve the original package comparison, even when the previous files are offline.
EXPECTED_BASE = '''+repr(expected)+"\ntask='QBZ191Obsidian_20261215'")
        put(IMP,s.replace("sha(revision/'UE_Before'/(key+'.uasset'))","EXPECTED_BASE[key]"))
    if g=='AR06':
        s=code(STATION)
        s=s.replace("source=store.parent/'ResonancePose_20261220/Game_R2'","source=store.parent/'M16DirectFit_20261220/Game_R3'")
        s=s[:s.index('def body(k):')]+'''def body(k):
    # The captured receiver and recorded WPN_root are the direct-fit station in cm.
    if k not in (0,1,2):raise ValueError(k)
    with (source/'Input'/f'SK{k}.bin').open('rb') as f:
        n,i=np.fromfile(f,'<i4',2)
        v=np.fromfile(f,'<f4',n*3).reshape(-1,3).astype('d')
        t=np.fromfile(f,'<i4',i).reshape(-1,3)
        slots=np.fromfile(f,'<i4')
    w=np.asarray(json.loads((source/'records.json').read_bytes())['SK'+str(k)]['wpn'],dtype='d')
    x,y,z,r=w[3:7]/np.linalg.norm(w[3:7])
    mat=np.array([[1-2*(y*y+z*z),2*(x*y-r*z),2*(x*z+r*y)],
                  [2*(x*y+r*z),1-2*(x*x+z*z),2*(y*z-r*x)],
                  [2*(x*z-r*y),2*(y*z+r*x),1-2*(x*x+y*y)]])
    points=((v-w[:3]*10)@mat).astype('<f4').astype('d')
    return points,t[slots<[13,8,7][k]]
def geom(k):
    return raw(source/'Input'/(k+'.bin'))
'''+s[s.index('def mounted(k,t):'):]
        put(STATION,s)
def inspect_patch(g,live):
    get=lambda p:code(p if live else plan(g)/rel(p))
    if g=='AR03':
        v=get(REVIEW/'views.py');s=get(REVIEW/'build.ps1');h=get(REVIEW/'compare.html')
        require('M4_Energy_Finish_R3.blend'not in v and 'sc=open_file(new)'in v and "$version='R4'"in s and "'R3'"not in s and 'R3_'not in h and 'R4_'in h and 'EA_R3_Construction.blend'in code(REVIEW/'author.py'),'R4 review')
    if g=='AR05':
        s=get(IMP)
        n,=[a for a in ast.parse(s).body if isinstance(a,ast.Assign)and getattr(a.targets[0],'id','')=='EXPECTED_BASE']
        expected=ast.literal_eval(n.value)
        require('UE_Before'not in s and 'sha(package)!=EXPECTED_BASE[key]'in s and "get_metadata_tag(asset,'ObsidianFile')!=sha(path)"in s,'base pin')
        verified=base(g);require(expected=={key:verified[rel(p)]['sha256']for key,p in old_ob().items()},g)
    if g=='AR06':
        s=get(STATION);require('ResonancePose_'not in s and 'Input/Work'not in s,STATION)
        nodes=[a for a in ast.parse(s).body if isinstance(a,ast.FunctionDef) and a.name in ('body','geom','raw')]
        import numpy as np
        ctx={'np':np,'json':json,'source':P/'M16DirectFit_20261220/Game_R3'}
        exec(compile(ast.Module(body=nodes,type_ignores=[]),str(STATION),'exec'),ctx)
        for j in range(3):
            v,t=ctx['body'](j)
            ref,tri=ctx['raw'](WORK/g/'Fit3/M16DirectFit_20261220/Game_R3/Input'/('body'+str(j)+'.bin'))
            require(np.array_equal(t,tri) and abs(v-ref).max()<1e-5,(j,abs(v-ref).max()))
        for name in ('angled','canted','vertical','prism','tactical_vertical',*[x+str(j)for x in ('RL','BL','FL')for j in range(3)]):
            v,t=ctx['geom'](name);require(len(v)>0 and len(t)>0,name)
if __name__=='__main__':
    for g in sys.argv[1:]:stage(g);inspect_patch(g,False);print(g,len(targets(g)))
