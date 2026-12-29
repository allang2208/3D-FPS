"""Compare rendered P18 parts on the players' current attachments, including each materialized frame."""
from pathlib import Path
import json,sys,re
def measure(root):
 rows={}
 for folder in sorted(root.iterdir()):
  if not folder.is_dir():continue
  frames=list(sorted(folder.glob('[0-9][0-9][0-9].txt')))
  if not frames:continue
  stats={}
  for path in frames:
   lines=path.read_text('utf-8-sig').splitlines()
   stats[path.stem]={'frame':float(lines[0].split()[1]),
          'props':[line.split()[2] for line in lines if line.startswith('S ') and 'SM_P18_' in line],
          'attachments':[line.split()[2] for line in lines if line.startswith('S ') and 'SM_P18_' not in line],
          'profiles':[line.split()[2] for line in lines if line.startswith('K ')]}
  n=sum(bool(x['props']) for x in stats.values())
  rows[folder.name]=dict(markers=n,frames=len(stats),samples=stats)
  print(folder.name,n,len(stats))
 log=root.with_suffix('.out').read_text('utf8',errors='replace')
 feeds=re.findall('P18_SWITCH (\\w+) before=(\\w+) armed=(\\d+) visible_during_feed=(\\d+) auto=(\\d+)',log)
 res={'feeds':feeds,'cases':rows,'frames':sum(r['frames'] for r in rows.values()),'leaks':sum(r['markers'] for r in rows.values())}
 print('cases,frames,leaks,selector passes',len(rows),res['frames'],res['leaks'],sum(all(k=='1' for k in f[2:])for f in feeds))
 (root/'visibility.json').write_text(json.dumps(res,indent=2),'utf8')
if __name__=='__main__':measure(Path(sys.argv[1]))
