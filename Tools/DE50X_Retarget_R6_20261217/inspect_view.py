from screen import *
def check(label,frames,suffix='close',W=660):
    h=W*9//16
    p,m,b=take(label)
    v=ReviewStage(W,h,2.,68)
    out=Image.new('RGB',(W*2,h*len(frames)))
    for j,i in enumerate(frames):
        for k in range(2):
            matx=m[i].copy()
            c=matx[5]
            center=matx[0]@np.array([0,34,-14,1])
            if i>74 and i<276:
                center=center*.49+.51*(matx[3]@np.array([0,0,3.,1]))
            if k:
                shift=matx[0,:3,:3]@np.array([15,19,-5.]);v.fov=62
                look=-unit(shift)
            else:
                shift=unit(c[:3,3]-center[:3])*24;v.fov=63
                look=-unit(shift)
            x=unit(np.cross(look,[0.,0.,1.]));y=np.cross(x,look)
            matx[5]=mat(np.stack([x,y,-look],axis=1),center[:3]+shift)
            tile=Image.fromarray(v.draw(p[i],matx))
            ImageDraw.Draw(tile).text((9,10),str(i),fill='white');out.paste(tile,(k*W,j*h))
    out.save(work/(suffix+'.jpg'),quality=94)
if __name__=='__main__':check(sys.argv[1],list(map(int,sys.argv[2:])))
