from skin10 import *
def close():
    a=np.load(w9/'inspect.npz');b=np.load(out/'inspect.npz')
    m=a['m'];p=a['p'];q=b['p']
    stage=ReviewStage(4032,2268,1.12,90.)
    im=Image.new('RGB',(1560,945))
    for ii,i in enumerate([600,554]):
        view=inv(m[i,5])
        focus=view@np.r_[a['bones'][i,47,:3,3],1.]
        l=round(2016-1512*focus[0]/focus[2]-260)
        t=round(1134+1512*focus[1]/focus[2]-227)
        for j,(x,detail) in enumerate([(p,False),(q,False),(q,True)]):
            change(detail)
            pic=stage.draw(x[i],m[i])
            im.paste(Image.fromarray(pic[t:t+470,l:l+520]),(520*j,ii*472))
    im.save(out/'view.jpg',quality=98)
if __name__=='__main__':close()
