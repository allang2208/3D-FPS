import os,sys,json,math
from pathlib import Path
here=Path(__file__).resolve().parent
root=Path(os.getenv('FPS_ART_DATA','F:/FPSGAMEData'))
assets=root/'ArtProduction/SourceAssets/Weapons'
r1=assets/here.parent.name/'Game_R1'
out=r1.parent/here.name
rev=root/'ArtReviews/Weapons'/here.parent.name/here.name
fit=assets/'DesertEagleGunsmith_20261227/Model_R1'
hx=assets/'Holographic_20261223/Model_R2'
guide=json.loads((fit/'fitted_manifest.json').read_text(encoding='utf-8-sig'))
sys.path.insert(0,str(here.parent/'R6/SightReview'))
sys.path.insert(0,str(here.parent/'R5'))
def attach(file=None):
    import audit as a
    a.out=out
    a.openfile()
    a.setmode('hx10')
    return a
def islands(ob):
    from collections import defaultdict
    data=ob.data
    link=list(range(len(data.vertices)))
    def get(i):
        while link[i]!=i:
            link[i]=link[link[i]];i=link[i]
        return i
    for e in data.edges:
        x,y=e.vertices;link[get(x)]=get(y)
    faces=defaultdict(list)
    for f in data.polygons:faces[get(f.vertices[0])].append(f)
    return sorted(faces.values(),key=lambda s:-len(s))
