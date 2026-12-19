from pathlib import Path
import hashlib,json
here=Path(__file__).resolve().parent
work=here.parents[1]/'Work'/here.name
dest=Path('F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/OriginalComparison_R5_2')
names=['Original_vs_R52_1x.mp4','Original_vs_R52_Slow.mp4','Original_vs_R52_Wide.mp4','Original_vs_R52_Wide_1x.mp4','Compare_000.jpg','Compare_180.jpg','Compare_219.jpg','Wide_1000ms.jpg','Timing.json']
plan=[work/'Review'/k for k in names]+[work/'quality.json',here/'Index.html',here/'Notes.md']
if any(not v.is_file() for v in plan):raise FileNotFoundError('Missing comparison output')
dest.mkdir(exist_ok=False)
records=[]
for src in plan:
    h=hashlib.sha256()
    with src.open('rb') as r,(dest/src.name).open('xb') as stream:
        while buf:=r.read(2**20):stream.write(buf);h.update(buf)
        records.append(dict(path=src.name,bytes=stream.tell(),sha256=h.hexdigest()))
with (dest/'Files.json').open('x',encoding='utf8') as f:
    json.dump(dict(version='GMod / R5.2 local comparison',runtime_capture=False,files=records),f,indent=2,ensure_ascii=False)
print('Published',dest,len(records),sum(v['bytes'] for v in records))
