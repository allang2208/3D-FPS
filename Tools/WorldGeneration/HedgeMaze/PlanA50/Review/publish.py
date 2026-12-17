"""Publish the reference viewer after matching the logged camera poses. No image edits."""
import json,re,struct
from pathlib import Path
out=Path('F:/FPSGAMEData/ArtReviews/HedgeMaze/20261217-PlanA50')
ref=out.parent/'20261217-PlanA49'
photos={}
def poses(folder):
    doc=(folder/'run.txt').read_text(encoding='utf-8-sig')
    if not 'FINISH reason=complete failures=0' in doc:raise RuntimeError(str(folder))
    return dict(re.findall(r'SHOT (\S+) (at=.+)',doc))
for batch in ('Day','Dusk','Other'):
    folder=out/batch
    data=poses(folder)
    for name in data:
        with (folder/(name+'.png')).open('rb') as fp:
            assert struct.unpack('>II',fp.read(24)[16:24])==(1920,1080)
    if batch!='Other':
        source=poses(ref/('Final'+batch))
        old={key[:-4]:value for key,value in source.items() if key.endswith('_V49')}
        if len(old)!=9:raise RuntimeError(str(old))
        for key,pose in old.items():
            assert data[key+'_V50']==pose, (key,pose,data[key+'_V50'])
            assert (ref/('Final'+batch)/(key+'_V49.png')).is_file()
        assert (folder/'UpperEdge.png').is_file() and (folder/'Details.png').is_file()
    else:
        assert data['UpperWithout_V50']==data['Crown_V50']
    photos[batch]=data
    print(batch,len(data),'1920x1080')
(out/'cameras.json').write_text(json.dumps(photos,indent=2),encoding='utf8')
(out/'index.html').write_text((Path(__file__).parent/'gallery.html').read_text(encoding='utf8'),encoding='utf8')
