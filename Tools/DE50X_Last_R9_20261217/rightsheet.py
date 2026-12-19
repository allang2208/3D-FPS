from screen9 import *
v=ReviewStage(1920,1080,1.15,90.)
for label,ids in [('inspect',[40,102,146,270,378,410]),('reload',[90,114,150,179,220,245])]:
    n=label+sys.argv[1]
    d=np.load(work/(n+'.npz'));p=d['p'];m=d['m']
    sheet=Image.new('RGB',(1320,806))
    for j,i in enumerate(ids):
        q=m[i,0]@np.array([0,35,-15,1])
        x,y,z,w=inv(m[i,5])@q
        l=round(np.clip(960-720*x/z-220,0,1480));t=round(np.clip(540+720*y/z-201,0,678))
        img=v.draw(p[i],m[i])
        tile=Image.fromarray(img[t:t+402,l:l+440]);sheet.paste(tile,((j%3)*440,(j//3)*403))
    sheet.save(work/(n+'_right.jpg'),quality=96)
