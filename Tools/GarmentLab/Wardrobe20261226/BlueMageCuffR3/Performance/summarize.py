"""Summarize matched 60 Hz poses in the R3 commandlet. No winsorization or time filtering."""
import argparse
import csv
import json
from pathlib import Path
import statistics as st

def stats(us):
    return {'n':len(us),'mean_ms':st.mean(us)/1000,'p50_ms':st.median(us)/1000,
            'p95_ms':st.quantiles(us,n=100,method='inclusive')[94]/1000}

def compare(rows,gpu):
    a,b=('stock_gpu_us','r3_gpu_us') if gpu else ('stock_us','r3_us')
    good=[row for row in rows if min(row[a],row[b])>0]
    if not good:return None
    delta=[r[b]-r[a] for r in good]
    def sub(by):
        return {str(i):stats([r[b]-r[a] for r in good if r[by]==i]) for i in sorted(set(r[by] for r in good))}
    s=dict(invalid=len(rows)-len(good),old=stats([r[a] for r in good]),
           r3=stats([r[b] for r in good]),paired=stats(delta),order=sub('first'),run=sub('run'))
    if gpu:
        jitter=[r['repeat_gpu_us']-r[a if r['first']==1 else b] for r in good if r['repeat_gpu_us']>0]
        if jitter:s.update(control=stats(jitter),absolute_control=stats(list(map(abs,jitter))))
    return s

def collect(root):
    groups={}
    for action,expected in (('reload',110),('swing',108)):
        file=root/action/'stock-vs-r3.csv'
        if not file.exists():continue
        with file.open(encoding='utf-8-sig') as src:
            for row in csv.DictReader(src):
                row={k:(v if k=='scene' else int(v) if k in ['count','run','frame','first'] else float(v)) for k,v in row.items()}
                groups.setdefault((action,row['scene']),[]).append(row)
        for name in ('view','detail','grid4','grid16','hidden16'):
            rows=groups[(action,name)]
            runs={r['run'] for r in rows}
            keys={(r['run'],r['frame']) for r in rows}
            if len(keys)!=len(rows) or keys!={(run,i) for run in runs for i in range(expected)}:
                raise ValueError(f'Incomplete or duplicated pairs in {file} {name}')
            if sum(r['first'] for r in rows)*2!=len(rows):raise ValueError('Unbalanced draw order')
    if not groups:raise ValueError(root)
    return groups

def main():
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    args=p.parse_args()
    groups=collect(args.root)
    results={}
    for (action,scene),rows in groups.items():
        results[f'{action}/{scene}']=dict(cpu=compare(rows,False),gpu=compare(rows,True))
    for scene in ('view','detail','grid4','grid16','hidden16'):
        rows=[r for (name,label),rs in groups.items() if label==scene for r in rs]
        results[f'combined/{scene}']=dict(cpu=compare(rows,False),gpu=compare(rows,True))
    (args.root/'cost-summary.json').write_text(json.dumps(results,indent=2),encoding='utf8')
    cols=['scene','metric','pairs','invalid','mean_old_ms','mean_R3_ms','mean_delta_ms',
          'median_delta_ms','old_p95_ms','R3_p95_ms','same_render_abs_median_ms','batch_mean_deltas_ms']
    with (args.root/'cost-summary.csv').open('w',encoding='utf-8-sig',newline='') as fp:
        writer=csv.writer(fp)
        writer.writerow(cols)
        for key,row in results.items():
            for metric,d in row.items():
                if not d:continue
                means=' / '.join(f"{k['mean_ms']:+.4f}"for k in d['run'].values())
                line=[key,metric,d['paired']['n'],d['invalid'],d['old']['mean_ms'],d['r3']['mean_ms'],
                    d['paired']['mean_ms'],d['paired']['p50_ms'],d['old']['p95_ms'],d['r3']['p95_ms'],
                    d.get('absolute_control',{}).get('p50_ms',''),means]
                line=[round(n,6) if type(n)==float else n for n in line]
                writer.writerow(line)
                print(*line)

if __name__=='__main__':main()
