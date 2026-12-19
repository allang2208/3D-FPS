from core import *
from PIL import Image,ImageFont,ImageDraw
titles={'idle':'待机','holster':'收起','draw':'装备','draw_first':'首次装备',
'ads_in':'视角切入','ads_out':'视角退出','aim_offset':'视角偏移','empty_offset':'空仓偏移','a_idle_active':'动态待机','grip_gripvertshort_offset':'握姿偏移 A','grip_cowboy_offset':'握姿偏移 B','a_landdelta':'落地附加','jump_land':'落地','jump':'起跳','a_jumpdelta':'起跳附加','freefall_loop':'下落循环'}
gaits={'walk':'走路','jog':'慢跑','sprint':'冲刺','super_sprint':'快速冲刺'}
def describe(e):
    k=e['sequence'];txt=titles.get(k,k)
    if e['quick']:txt='快速'+txt
    if e['mode'] in ('inspection','exchange'):
        txt=('快速' if 'fast' in k else '')+('空仓' if 'empty' in k else '')+('检视' if 'inspect' in k else '换弹')
        txt+='  ·  '+('加长版' if 'xmaglrg' in k else '扩展版' if 'xmag' in k else '标准版')
    if e['mode']=='reaction':txt=('末次反馈' if 'last' in k else '动作反馈')+('  ·  握姿 B' if 'gripvert' in k else '')
    if k.startswith('melee'):txt='近战'+('命中' if 'hit' in k else '挥空')+'  '+k[-2:]
    for unit,name in gaits.items():
        if k=='a_walk_to_'+unit:txt='走路转'+name
        if k=='a_'+unit+'_to_walk':txt=name+'转走路'
        for suffix,lbl in [('_offset','偏移'),('_loop','循环'),('_in','进入'),('_out','退出')]:
            if k==unit+suffix:txt=name+lbl
    if e['parameters']:txt+='  /  P'+str(e['endpoint'])
    return txt
def tag(e):
    if e.get('preview_layer'):return '叠加演示'
    if e['neutral']:return '中性参考'
    if e['mode']=='pose':return '静态姿势'
    if e['layer']:return '附加动作'
    return '主动作'
dest=w/'Review';clips=dest/'Clips';slow=dest/'Slow'
for d in [clips,slow]:d.mkdir(parents=True,exist_ok=True)
def file(e,half=False):
    return (slow if half else clips)/('%03d_'%(cuts.index(e)+1)+e['id']+('_Slow' if half else '')+'.mp4')
def font(key,n):
    return ImageFont.truetype('C:/Windows/Fonts/'+key,n)
cn=font('msyhbd.ttc',33);latin=font('consola.ttf',23);num=font('consolab.ttf',30);small=font('msyhbd.ttc',21)
class Mark:
    def __init__(self,e,half=False):
        i=cuts.index(e)+1
        c='#ffc37b' if half else '#8de2d3' if not e.get('preview_layer') else '#b3bcff'
        title=describe(e);name=e['id']
        self.n=e['samples'];self.color=bytes.fromhex(c[1:])
        width=int(max(186+cn.getlength(title),140+latin.getlength(name),440))
        art=Image.new('RGBA',(width,115));d=ImageDraw.Draw(art)
        d.rounded_rectangle((0,0,width-1,111),10,fill=(7,15,23,208))
        d.rectangle((0,13,4,97),fill=c)
        d.text((50,34),'%03d'%i,anchor='mm',font=num,fill=c)
        d.line((94,18,94,89),fill='#44525f',width=2)
        d.text((119,34),title,anchor='lm',font=cn,fill='white')
        d.text((119,79),name,anchor='lm',font=latin,fill='#c6d3de')
        d.text((50,78),'R5.1',anchor='mm',font=latin,fill='#abbac7')
        info=('慢放   1/3×' if half else tag(e)+'    1×')
        pill=Image.new('RGBA',(208,57));dp=ImageDraw.Draw(pill)
        dp.rounded_rectangle((2,0,207,55),9,fill=(7,15,23,201))
        dp.text((106,27),info,anchor='mm',font=small,fill=c)
        self.draws=[]
        for im,x,y in [(art,45,41),(pill,1667,41)]:
            ar=np.array(im);a=ar[:,:,3:].astype('f')/255.
            self.draws.append((slice(y,y+im.height),slice(x,x+im.width),1-a,ar[:,:,:3]*a))
        self.color=tuple(self.color);self.width=width-23
    def label(self,img,f):
        for y,x,a,b in self.draws:img[y,x]=img[y,x]*a+b
        img[150:153,56:56+int((f+1)*self.width/self.n)]=self.color
        return img
