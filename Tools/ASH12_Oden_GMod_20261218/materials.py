from pathlib import Path
import os,json
ROOT=Path(__file__).resolve().parents[2]
DIR=ROOT/'Work'/Path(__file__).resolve().parent.name
ART=Path(os.environ.get("FPS_WEAPON_ART","F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons"))
mesh_list=json.loads((DIR/'mesh.json').read_text(encoding='utf8'))
def maps():
    T=DIR/'Palette'
    out={}
    for key in sorted({r[3] for r in mesh_list}):
        prefix,atlas=key.split('_',1)
        if prefix in ('Ink','Glass'):
            paths=[T/(key+'.png'),T/'normal.png',T/'mask.png',T/'black.png']
        elif prefix=='ASH12':
            k='T_'+key
            maps=ROOT/'SourceAssets/ASH12Surface20260919/Textures'
            paths=[ROOT/'SourceAssets/ASH1220260917/Textures'/(k+'_BaseColor.png'),maps/(k+'_NormalDX.png'),maps/(k+'_ORM.png'),T/'black.png']
        else:
            root=ART/('ASH12RoseLine_20261215' if prefix=='RL' else 'ASH12EclipseX_20261215')
            k='T_'+key.replace('Solar_','EX_')
            paths=[root/('Solar' if prefix=='Solar' else 'R3')/'Textures'/atlas/(k+'_'+typ+'.png') for typ in ['BaseColor','NormalGL','ORM','Emissive']]
        out[key]=paths
    return out
if __name__=='__main__':
    from PIL import Image
    T=DIR/'Palette'; T.mkdir(exist_ok=True)
    for key,col in dict(normal=(128,128,255),mask=(255,130,30),black=(0,0,0),Glass_RL=(64,42,62),Ink_RL=(70,29,44),Ink_EX=(229,198,132)).items():
        Image.new('RGB',(4,4),col).save(T/(key+'.png'))
    for name,paths in maps().items():
        for p in paths:
            if not p.exists():raise FileNotFoundError(p)
        print(name,Image.open(paths[0]).size)
