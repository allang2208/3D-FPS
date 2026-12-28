"""Summarise observations of the actual hub resident, recorded after the last evaluated pose."""
from pathlib import Path
import re,csv,json,sys,statistics
p=Path(sys.argv[1])
text=(p/'runtime.log').read_text(encoding='utf-8-sig',errors='replace')
m=re.findall(r'AFTERNOON_CARRY frame=(\d+) travel=([-\d.]+) tilt=([-\d.]+) extension=([-\d.]+) gap=([-\d.]+)',text)
rows=[(int(i),*map(float,v)) for i,*v in m]
if [q[0] for q in rows]!=list(range(120)) or 'AFTERNOON_REVIEW complete' not in text:
    raise RuntimeError('A completed 120-frame review is required')
cols=['frame','pivot_displacement_cm','orientation_change_deg','positive_length_error_cm','central_probe_clearance_cm']
with (p/'carry.csv').open('w',newline='',encoding='utf-8-sig')as f:
    w=csv.writer(f);w.writerow(cols);w.writerows(rows)
def summary(a):
    return dict(min=min(a),max=max(a),mean=round(statistics.mean(a),5))
stats={k:summary(v) for k,v in list(zip(cols,zip(*rows)))[1:]}
report=dict(samples=len(rows),metrics=stats,
   distance_stop_frames=sum(x[1]>=3.549 for x in rows),
   angle_stop_frames=sum(x[2]>=10.885 for x in rows),
   sample_scope='Relative to the pelvis-skinned case. Gaps are the three centre probes of the nine-point coat contact proxy, not a triangle-level collision audit.')
(p/'carry.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report))
