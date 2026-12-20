from figures import *
bg='#0d151f';ink='#ebeff6';accent='#f4bc76';dim='#b5c3d2';cool='#85dfd5'
def labels(img,subtitle,code):
    text(img,(23,15),subtitle,29,ink)
    text(img,(img.width-269,24),code,17,dim)
def header(img,n,x,y,angle=None):
    title='ASH-12  原厂' if n==NAMES[0] else 'M4A1  原厂'
    text(img,(x+10,y),title,21,accent)
    if angle is not None:text(img,(x+513,y+3),angle,17,cool,False)
def main():
    A=Image.new('RGB',(1518,1118),bg)
    labels(A,'共振二代   /   四指穿孔抓握','静态调试    ·    R2     /    01')
    for j,n in enumerate(NAMES):
        x=12+j*753
        header(A,n,x,72)
        A.paste(show(n,'four',(741,515),[-1.,-.15,-.15],False,True,247,[10,179,-53]),(x,115))
        A.paste(show(n,'four',(741,429),[-.60,-.51,-1.],True,False,348,[65.,160.,-26]),(x,641))
    text(A,(24,1082),'上排为手套侧视，下排为裸手斜视。手指按原骨长抓握，安装面保持原位。',17,dim,False)
    A.save(dest/'Four_R2.png')
    B=Image.new('RGB',(1518,1175),bg)
    labels(B,'共振二代   /   手腕与前臂','同角度对照    ·    R2   /   02')
    for j,n in enumerate(NAMES):
        x=12+j*753
        header(B,n,x,63)
        for i,mode in enumerate(['original','three','four']):
            file=source/(n+('_three' if mode=='three' else '')+'_arm.json')
            inf=json.loads(file.read_text())
            a=inf['three_reference' if mode=='original' else 'candidate']['bend_deg']
            y=109+343*i
            text(B,(x+12,y),['01   原三指版','02   三指 · 调整手腕','03   四指 · 调整手腕'][i],18,ink)
            text(B,(x+566,y),'腕部弯折  %.1f°'%a,17,cool if i else dim)
            B.paste(show(n,mode,(741,295),[.28,-1.,-.42],True,False,294,[106.,162.,-60]),(x,y+36))
    text(B,(24,1140),'角度取前臂骨轴与手部绑定姿态中性轴之差，仅对应当前待机样本。',16,dim,False)
    B.save(dest/'Wrist_R2.png')
    C=Image.new('RGB',(1518,1184),bg)
    labels(C,'共振二代   /   三指与四指','同尺度对照    ·    R2   /   03')
    for i,n in enumerate(NAMES):
        for j,k in enumerate(['three','four']):
            x=12+j*753;y=76+546*i
            text(C,(x+10,y),('ASH-12' if i==0 else 'M4A1')+['    /    三指','    /    四指'][j],22,accent if j else dim)
            C.paste(show(n,k,(741,494),[-1.,-.15,-.15],False,True,250,[10,177,-53]),(x,y+42))
    C.save(dest/'Compare_R2.png')
if __name__=='__main__':main()
