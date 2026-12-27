from lining import *
import shutil
for g in ward['sets']:
    if g['id']=='bandit_marksman':
        for r in sorted(set(m['items'][g['pieces'][1]]['rig_meshes'])-{'Jason'}):
            generate(g,r)
        generate(g,'Body','Kaitlin')
    if g['id'] in ('archmage','observatory_scholar'):generate(g,'Body','Kaitlin')
out=source/'SleeveR1'
for k in ['Pattern','Logs','measure.json','simulation.json','VBD.npz']:
    f=work/'SleeveR1'/k
    if f.is_file():shutil.copy2(f,out/k)
    else:shutil.copytree(f,out/k,dirs_exist_ok=True)
retopo={}
for f in outdir.glob('*/*.json.gz'):
    d=json.loads(gzip.decompress(f.read_bytes()))
    retopo[f.relative_to(outdir).as_posix()]=dict(donor=d['source'],triangles=len(d['triangles']),vertices=len(d['positions']),sha256=sha(f),style=d['style'],weights=d['transfer'])
save(out/'Retopo.json',retopo)
print(len(retopo),'sources',len(list((out/'Maps').glob('*.png'))),'maps')
