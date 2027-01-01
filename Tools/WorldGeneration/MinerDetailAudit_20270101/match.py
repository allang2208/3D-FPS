from pathlib import Path
import itertools, re, csv, sys, json
root=Path(__file__).resolve().parents[3]
b=root/'Work/MinerDetailAudit_20270101'
def shots(d,role):
    t=(d/(role+'.log')).read_text(encoding="utf-8-sig",errors="replace")
    captures={}
    for line in t.splitlines():
        row=dict(re.findall(r'(\w+)=([^\s]+)',line))
        if "MINAB pose" in line:
            i,j,k=row['file'].split('_')
            if k=='Smith':captures[int(i),int(j)]=dict(phase=float(row['phase']),state=int(row['state']),t=float(row['t']),lod=int(row['lod']))
        if 'MINAB photo=' in line:
            i=int(row['photo'].split('_')[1])
            if (i,int(row['sample'])) in captures:captures[i,int(row['sample'])]['img']=row['photo']
    return {k:v for k,v in captures.items() if 'img' in v}
def compare(a,b2):
    left,right=b/a,b/b2
    mode=lambda x:json.loads((x/'summary.json').read_text(encoding='utf-8-sig'))['render']
    d1,d2=shots(left,mode(left)),shots(right,mode(right))
    out={}
    for step in (2,3,5,6,7,8,9,10,11,12,13,14,15,18,19,20,21,22):
        rows=[(abs(x['phase']-y['phase']),x,y) for (i,j),x in d1.items() for (m,n),y in d2.items() if i==m==step and x['state']==y['state']]
        if rows:
            score,x,y=min(rows,key=lambda t:t[0])
            out[step]=dict(before=x,after=y,phase_difference=round(score,5))
            print(step,x['img'],y['img'],x['phase'],y['phase'])
    (right/('vs-'+a+'.json')).write_text(json.dumps(out,indent=1),encoding='utf8')
if __name__=='__main__':compare(*sys.argv[1:])
