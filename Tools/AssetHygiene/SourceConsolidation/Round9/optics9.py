"""Additional shared external scope textures; no changes to optics."""
from r9 import *
def scopes():
    tab=load(REC/'Core'/'survey.json')
    rows=load(REC/'Core'/'manifest.json')
    exposed={}
    for name,item in tab.items():
        if not name.startswith('AKMBridgeRefine20260911/'):continue
        for kind,im,s in item['external']:
            p=Path(s)
            key=p.relative_to(D).as_posix()
            if key in rows:continue
            require(key.split('/')[0] in ('LPVO1to6X20260911','PanoramicRedDot20260911','PrismScope2X20260911') and kind=='image' and p.suffix.lower()=='.png',p)
            exposed[key]=p
    require(len(exposed)==12,exposed)
    return exposed
if __name__=='__main__':archive('Optics','Inputs',scopes())
