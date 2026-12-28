"""A prop-only overhead illustration of the two separate animation channels."""
from paths import *
sys.path.append(str(HERE.parent/'Motion_R2'))
from compare import *
from pathlib import Path
def top():
    sc=Scene(740,676,4)
    joints=json.loads((STUDY/'joints.json').read_text(encoding='utf8'))
    sc.M[:,-4:]=0.;sc.M[:,:54]=0.
    # Collapse hands and props outside the view. Keep the current weapon deformations.
    for i in list(range(54))+list(range(sc.M.shape[1]-4,sc.M.shape[1])):
        sc.M[:,i,3,3]=1;sc.M[:,i,2,3]=-90
    screen=panel(1500,874)
    d=ImageDraw.Draw(screen)
    text(d,32,44,'秋林飞雉   /   机匣顶部',32,bold=True)
    text(d,1460,45,'R6   ·   模型俯视图     /     枪口朝上',22,'#acc1c3','rm')
    for dx,f in [(5,101),(755,598)]:
        root=sc.M[f,joints['tag_sling']].copy()
        scale=np.linalg.norm(root[:3,0])
        # Camera faces the top, pointed at the wrist of the stock.
        artcam=np.array([[0,-1,0,.171],[1,0,0,.010],[0,0,1,.326],[0,0,0,1]],float)
        camera=root@artcam;camera[:3,:3]/=scale
        fov=26.
        result=sc.draw(f,camera,fov)
        screen.paste(Image.fromarray(result),(dx,90))
        def mark(target,side,caption,x,y,col):
            pt=sc.M[f,joints[target]]@np.r_[side,1]
            clip=perspective(fov,740/676)@np.linalg.inv(camera)@pt
            tx=dx+370*(1+clip[0]/clip[3]);ty=90+338*(1-clip[1]/clip[3])
            mx=dx+x;my=90+y
            d.line([(tx,ty),(mx+146,my),(mx+4,my)],fill=col,width=3)
            d.ellipse((tx-6,ty-6,tx+6,ty+6),fill=col,outline='#151a1e',width=2)
            d.rounded_rectangle((mx, my-49,mx+158,my-4),7,fill='#131b1fee')
            text(d,mx+12,my-27,caption,21,col,'lm',True)
        mark('j_breakaction',[.166,0,.079], '开锁顶杆',32,210,'#ffcf77')
        mark('j_safety',[.196,0,.063], '保险兼选管钮',32,525,'#9df0e7')
        text(d,dx+370,815,('持枪待机     F0101' if f==101 else '换弹折开     F0598'),25,'#edebe1','mm')
    screen.save(MOV/'AP_Top.png')
if __name__=='__main__':top()
