"""Build an offline, side-by-side viewer using exact offscreen UE frames. No compositing or resampling."""
from pathlib import Path
import json,sys,hashlib,shutil
from match import compare
ROOT=Path(__file__).resolve().parents[3]
w=ROOT/'Work/MinerDetailAudit_20270101'
new,host,old,trial=sys.argv[1:5]
names={2:'挖矿',3:'搬运',5:'左侧上车',6:'驾车',7:'左侧下车',8:'右侧上车',10:'右侧下车',11:'酒馆入座',12:'近景',13:'中近景',14:'中景',15:'远景',16:'仅客机在场',17:'双方离开',18:'重返现场',19:'与采石工同屏',20:'硫磺矿',21:'铅矿',22:'钨矿'}
out=Path(sys.argv[5])
out.mkdir(parents=True,exist_ok=True)
def photo(f,frame):
    if not f:return ''
    side=json.loads((w/f/'summary.json').read_text(encoding='utf-8-sig'))['render']
    src=w/f/side/'Saved'/'MinerResults'/frame
    rel=Path('frames')/f/frame
    if not src.is_file():return ''
    dest=out/rel
    dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.exists():shutil.copyfile(src,dest)
    if src.read_bytes()!=dest.read_bytes():raise RuntimeError('conflict '+str(dest))
    return rel.as_posix()
groups=[]
def album(title,a,b,desc,labs,stages,override=None):
    compare(a,b)
    pairs=json.loads((w/b/('vs-'+a+'.json')).read_bytes())
    pics=[]
    for k in stages:
        data=pairs.get(str(k))
        if not data:continue
        x,y=data['before'],data['after']
        if override and k in override:
            l,r=override[k];px=photo(a,'scene_'+l+'.png');py=photo(b,'scene_'+r+'.png');note='同一工序 · 实际采样帧'
        else:
            px=photo(a,x['img']);py=photo(b,y['img'])
            note=(f"动作进度 {100*x['phase']:.1f}% / {100*y['phase']:.1f}%" if k<=11 else '相同机位和场景步骤')
        if px and py:pics.append([names[k],px,py,note])
    if pics:groups.append([title,labs,desc,pics])
album('缺陷修复',trial,new,'同为优化后的矿工模型，查看衣袖停顿、坐姿错位和首堆原矿悬空。',['修复前 · 客机','修复后 · 客机'],[2,11,20,3,18],{2:('02_00','02_00'),11:('11_02','11_02'),20:('20_00','20_00')})
album('原模与减面版',old,new,'两组共用修复后的动作。按动作进度匹配接近的帧，实际动作、毛发和阴影仍可能有时间差。',['原版模型 · 客机','优化模型 · 客机'],[2,3,5,6,7,8,10,11,12,13,14,15,18,19])
album('主客机',host,new,'两场本机 UDP 实测分别开启房主或客机的 D3D12 渲染。两端来自独立场次。',['房主渲染','客机渲染'],list(names))
lod=[]
for i,label in enumerate(('近看','退后','拉远','中距离','远景','折返','靠近','回到近景','近看细节')):
    frame=f'scene_24_{i:02d}.png'
    x,y=photo(host,frame),photo(new,frame)
    if x and y:lod.append([label,x,y,'同一条移动路线 · 独立运行帧'])
if lod:groups.append(['LOD 往返',['房主渲染','客机渲染'],'镜头连续拉远后折返。各档转换依据实际屏占比，每名工人到镜头的距离略有不同。',lod])
template=(Path(__file__).parent/'viewer.html').read_text(encoding='utf8')
(out/'index.html').write_text(template.replace('/*PAIRS*/[]',json.dumps(groups,ensure_ascii=False)),encoding='utf8')
print('view',out,len(groups),len(list(out.rglob('*.png'))))
