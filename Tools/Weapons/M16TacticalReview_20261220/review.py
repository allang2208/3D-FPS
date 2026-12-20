"""Orthographic geometry and sampled surface diagnostics. No photos, game capture or external inputs."""
from station import *
from PIL import Image,ImageFont,ImageDraw
from functools import lru_cache
project=projection()
data=json.loads((out/'measurements.json').read_text())
bg='#0c121b';panel='#19222d';teal='#65e3ce';white='#f1f6fc';muted='#adc0d5';red='#ff907c';orange='#ffc080'
@lru_cache(None)
def font(s,bold):return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if bold else '')+'.ttc',s)
def tx(x,y,s,z=21,c=white,b=True):
    d.text((x,y),s,font=font(z,b),fill=c,anchor='lm')
def tile(x,y,w,h):
    d.rounded_rectangle((x,y,x+w-1,y+h-1),radius=12,fill=panel)
def label(x,y,text,col=teal):
    d.rounded_rectangle((x,y,x+6,y+20),3,fill=col)
    tx(x+16,y+9,text,19)
metal=(156,174,194);bronze=(202,133,78);device=[(104,206,192),(234,183,81),(111,183,249)]
def part(k):
    result=[(*body(k),metal)]
    if k==2:result.extend([(*g,(218,177,111)) for g in rings()])
    return result
def print_board():
    global im,d
    im=Image.new('RGB',(1680,1105),bg);d=ImageDraw.Draw(im)
    tx(36,46,'M16A2   /   底部战术挂点',36)
    tx(1640-353,48,'现有模型   ·   单挂   ·   离线几何视图',19,muted)
    tx(37,97,'左侧展示三种挂件。橙色为人体工学握把，右侧红色区域表示握把顶部与护木重叠。',21,muted,False)
    for k in range(3):
        y=137+k*308;D=data['body'][k]
        tile(28,y,228,292);tile(268,y,648,292);tile(928,y,394,292);tile(1334,y,318,292)
        tx(47,y+34,'0'+str(k+1)+'   '+cn[k],24)
        tx(47,y+84,['圆孔护木','连续长齿轨','前段短齿轨'][k],22,teal)
        tx(47,y+130,['缺少横向锁槽','齿面延至握把区','握把区为斜下框'][k],19,muted,False)
        tx(47,y+216,'前握把与手电间距',17,muted,False)
        tx(47,y+254,'%.1f mm'%D['FL']['ahead_mm']['angled'],25)
        a=part(k);scene=a+[(*geom('angled'),bronze),(*mounted(k,tags[k]),device[k])]
        im.paste(project(scene,644,237,1.116,[0,352,38],[1,-.025,-.08],[0,0,1]),(270,y+49))
        label(291,y+17,'装配侧视    /    '+['红色激光镭射','赐福激光镭射','战术手电筒'][k],device[k])
        im.paste(project(a,390,235,1.0,[0,366,76],[.36,-.08,-1],[1,0,0]),(930,y+50))
        label(950,y+17,'护木底面    /    枪口向右')
        label(1353,y+17,'握把顶部重叠区',red)
        q=np.load(work/f'angled{k}_seat.npz')
        depth=q['top']-q['z']
        c=np.full((*depth.shape,3),[42,57,73],dtype=np.uint8)
        c[np.isfinite(depth)]=[115,137,157]
        c[depth>.12]=[255,122,96];c[depth>6.]=[211,62,57]
        p=Image.fromarray(np.ascontiguousarray(c[::-1].transpose(1,0,2)[::-1,::-1])).resize((278,61),Image.Resampling.LANCZOS)
        im.paste(p,(1354,y+99))
        tx(1354,y+72,'后端',16,muted,False);tx(1597,y+72,'前端',16,muted,False)
        tx(1354,y+205,'沿竖直方向分离所需位移',17,muted,False)
        tx(1354,y+251,'%.2f mm'%D['angled']['outward_to_boundary_mm'],29,red)
    tx(34,1078,'位移只衡量当前相交程度，不作为握把下移方案。图中隐藏手臂和材质，未对导轨做改动。',18,muted,False)
    im.save(out/'M16_Rails.png')
def detail_board():
    global im,d
    im=Image.new('RGB',(1680,1034),bg);d=ImageDraw.Draw(im)
    tx(34,44,'M16A2   /   九处夹座接触面',35)
    tx(35,92,'下方数字为挂件沿竖直方向向上试移至首次接触的距离。局部接近不代表两侧夹爪已包住导轨。',20,muted,False)
    for j,title in enumerate(['红色激光镭射   RL-01','赐福激光镭射   BL-01','战术手电筒   FL-01']):
        label(240+j*476,137,title,['#65e3ce','#ffc56f','#7abffc'][j])
    for k in range(3):
        y=184+274*k
        tile(28,y,177,257)
        tx(46,y+55,'0'+str(k+1),21,teal)
        tx(46,y+101,cn[k],26)
        tx(46,y+166,['弧形底面','长齿轨','短齿轨'][k],21,muted)
        for j,tag in enumerate(tags):
            x=219+476*j
            scene=[(*body(k),metal),(*mounted(k,tag),device[j])]
            tile(x,y,464,257)
            im.paste(project(scene,460,191,5.2,[0.,445.,58 if k==0 else 54],[1,-.04,-.09],[0,0,1],3),(x+2,y+4))
            m=data['body'][k][tag]
            tx(x+19,y+221,'首次接触   %.3f mm'%-m['outward_to_boundary_mm'],19)
            tx(x+289,y+221,'未交叉' if not m['intersections'] else '交叉',18,teal)
    im.save(out/'M16_Seats.png')
if __name__=='__main__':print_board();detail_board()
