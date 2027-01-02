from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from rebuild import *
def run(d):
    inputs=[TOOL+'assemble.py']
    for n in ('kukri','tactical-hatchet','crystal-dagger','shield'):
        inputs+=['FData/Content/ColdSteelData/'+n+'-gunsmith.json','FData/Content/ColdSteelData/'+('wooden-buckler'if n=='shield'else n)+'-modules.json']
    inputs+=['FData/Content/ColdSteelData/shared-'+t+'-options.json'for t in ('knife-blade','axe-blade','knife-component')]
    pins=copy(d,inputs)
    change(d/TOOL/'assemble.py',"root=Path('Content/ColdSteelData')","root=Path('FData/Content/ColdSteelData')")
    launch(d,TOOL+'assemble.py')
    result={}
    for k in ('OH01','OH02','OH03','SH01'):
        p=d/(k+'.json')
        x=read(p)
        paths=re.findall(r'"/Game/[^"]+"',text(p))
        packages={s[1:-1].split('.')[0]for s in paths}
        actual={s:DATA/'Content'/(s[6:]+'.uasset')for s in packages}
        req(all(p.is_file()for p in actual.values()),[s for s,p in actual.items()if not p.is_file()])
        result[k]=dict(sha=sha(p),choices=x['catalog_total'],logical_product=x['combos'],marks=len(x.get('runes',{})),stations=len(x.get('stations',{})),buckler=len(x.get('states',{})),referenced={k:sha(p)for k,p in actual.items()})
    only(result,d,pins)
if __name__=='__main__':
    req(re.fullmatch('[a-zA-Z0-9_-]{1,40}',sys.argv[1]),'job')
    d=WORK/sys.argv[1]
    req(d.resolve()==d and not d.exists(),d);run(d)
