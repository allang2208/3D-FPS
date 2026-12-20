from core import *
from PIL import Image,ImageOps
out=W/'Maps';out.mkdir(exist_ok=True)
def image(p,n):
    if isinstance(p,tuple):return Image.new('RGB',(16,16),p)
    if isinstance(p,Image.Image):return p
    im=Image.open(p).convert('RGB')
    if im.width>n:im=im.resize((n,n),Image.Resampling.LANCZOS)
    return im
def save(k,a,b=(128,128,255),d=(250,128,35),n=2048,dx=False):
    for j,p in enumerate([a,b,d]):
        im=image(p,n)
        if j==1 and dx:
            r,g,b0=im.split();im=Image.merge('RGB',(r,ImageOps.invert(g),b0))
        im.save(out/f'{k}_{j}.png',compress_level=2)
def combine(stem):
    return Image.merge('RGB',tuple(image(stem+'/'+n+'.png',2048).getchannel(0) for n in ('AO','Roughness','Metallic')))
s=S/'M16A2Migration20260919/Textures'
save('Factory',s/'m16a2_BaseColor.png',s/'m16a2_Normal.png',Image.merge('RGB',tuple(image(s/f'm16a2_{n}.png',2048).getchannel(0) for n in ('AO','Roughness','Metallic'))))
for batch,stem,keys in [('M16DawnVerdict_20261214','M16Dawn',['Body','Handguard']),('M16AstralOrrery_20261215','M16Astral',['Barrel','Chassis'])]:
    for part in keys:save(part,*[A/batch/'Textures'/f'T_{stem}_{part}_{n}.png' for n in ('BC','N','ORM')],dx=True)
for key,stem in [('Poly','Set01_Polymer'),('Metal','Set02_SteelAmmo')]:
    save(key,*[G/'DrumV2_MW19/Textures4K'/f'T_DrumV2_{stem}_{n}.png' for n in ('BC','N_GL','ORM')],n=1024)
for k,col in dict(Gold=(243,145,32),Jewel=(255,195,71),Azure=(44,158,255),Core=(70,175,255),Steel=(64,69,77),Dark=(49,53,58),Glass=(26,36,43),Brass=(183,130,62),Silver=(178,191,220)).items():
    save(k,col,d=(255,85 if k!='Dark' else 158,205 if k not in ('Dark','Glass') else 46))
print('maps written',flush=True)
