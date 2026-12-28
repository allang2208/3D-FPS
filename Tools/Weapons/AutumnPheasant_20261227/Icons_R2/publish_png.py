"""Loose Slate files only. UE package import is handled separately under its native queue lease."""
import hashlib,shutil
from paths725icons import *
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
snapshot=WORK/'Before'
base=snapshot/'baseline.json'
previous=read(base) if base.exists() else {}
copies=[]
for o in read(OUT/'mapping.json')['views']:
    if o['shared']:continue
    for group,dest in [('Raw',ICONS),('FramedFirearms',FRAMES)]:
        src=OUT/group/(o['key']+'.png')
        target=dest/src.name
        rel=target.relative_to(ICONS)
        name=str(rel)
        if name not in previous:
            previous[name]=sha(target) if target.exists() else None
            if previous[name]:
                archive=snapshot/'Icons'/rel
                archive.parent.mkdir(parents=True,exist_ok=True)
                if not archive.exists():shutil.copy2(target,archive)
        copies.append((src,target,name,sha(src)))
write(base,previous)
for src,dst,name,digest in copies:
    old=sha(dst) if dst.exists() else None
    if old==digest:continue
    if old!=previous[name]:raise RuntimeError('Parallel edit '+name)
    tmp=dst.with_name(dst.name+'.ap725_png_tmp')
    shutil.copy2(src,tmp);os.replace(tmp,dst)
write(WORK/'installed_png.json',{name:digest for src,dst,name,digest in copies})
print('Published',len(copies),'loose PNGs. No uasset or cache edits.')
