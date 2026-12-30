"""Use the project's actual medallion frame and the two isolated model renders."""
from paths import root as ROOT,out,DEST
from PIL import Image,ImageFilter
from pathlib import Path
import numpy as np
icons=out('Icons');out('Icons/FramedFirearms')
source=ROOT/'Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/muzzle_brake.png'
art=Image.open(source).convert('RGBA')
w,h=art.size
y,x=np.mgrid[0:h,0:w];r=np.hypot(x-w*.5,y-h*.5)
a=np.clip((w*.378-r)/4,0,1)[...,None]
v=22+(1-np.clip(r/(w*.378),0,1)**1.45)*30+2*np.sin((x+y)*.32)+1.2*np.sin((x-y)*.10)
board=np.stack([v*.98,v,v*1.04,v*0+255],axis=2)
plate=Image.fromarray(np.clip(np.asarray(art)*(1-a)+board*a,0,255).astype('uint8'))
def fit(im,n,fill):
    out=Image.new('RGBA',(n,n));scale=n*fill/max(im.size)
    thumb=im.resize(tuple(round(t*scale)for t in im.size),Image.Resampling.LANCZOS)
    out.alpha_composite(thumb,((n-thumb.width)//2,(n-thumb.height)//2))
    return out
for key in ['ue_g18_receiver_g18_pulse18','tactical_smart_marker_launcher']:
    im=Image.open(DEST/'Raw'/(key+'.png')).convert('RGBA')
    im=im.crop(im.getbbox());gun='receiver' in key
    fit(im,1024,.86 if gun else .8).save(icons/(key+'.png'))
    if gun:
        old=ROOT/'Content/ColdSteelData/Icons/ue_g18_g18_pulse18.png'
        size=Image.open(old).size
        scale=min(size[0]/im.width,size[1]/im.height)*.94
        thumb=im.resize(tuple(round(t*scale) for t in im.size),Image.Resampling.LANCZOS)
        weapon=Image.new('RGBA',size)
        weapon.alpha_composite(thumb,((size[0]-thumb.width)//2,(size[1]-thumb.height)//2))
        weapon.save(out('Catalog')/old.name)
    centered=fit(im,w,.67 if gun else .68)
    sh=Image.new('RGBA',(w,h));sh.paste((0,0,0,190),(10,14,w+10,h+14),centered.getchannel('A'))
    framed=Image.alpha_composite(plate,sh.filter(ImageFilter.GaussianBlur(13)))
    framed.alpha_composite(centered);framed.save(icons/'FramedFirearms'/(key+'.png'))
