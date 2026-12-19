from draw import *
m=Models();v=Stage(440,365,1.3)
def detail(kind,k,frames):
    data=np.load(job/kind/(k+'.npz'));p,sc=data['p'],data['sc']
    rows=[]
    for f in frames:
        frame=m.placed(p[f],sc[f])
        views=[]
        for s in ['l','r']:
            c=np.mean([pos(p[f,I(n+'_'+s)]) for n in ('hand','middle_01','index_02','ring_02','pinky_02','thumb_03')],axis=0)
            img=v.frame(frame,focus=c,fov=np.degrees(2*np.arctan2(11.,max(8,-c[1]))))
            cv2.putText(img,str(f),(10,23),0,.6,(233,222,180),1,cv2.LINE_AA);views.append(img)
        rows.append(np.hstack(views))
    Image.fromarray(np.vstack(rows)).save(job/(kind+'_'+k+'_detail.jpg'),quality=95)
detail(sys.argv[1],sys.argv[2],list(map(int,sys.argv[3:])))
