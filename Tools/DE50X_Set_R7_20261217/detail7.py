from screen7 import *
def review(label,indices,suffix):
    d=np.load(work/(label+'.npz'));p,m=d['p'],d['m']
    st=ReviewStage(520,292,1.65,62.)
    im=Image.new('RGB',(1560,292*len(indices)))
    for i,f in enumerate(indices):
        for j in range(3):
            root=m[f,0]
            cam=m[f].copy()
            if j:
                target=cam[3]@np.array([0,0,3.6,1.]) if f<447 and f>130 and label.startswith('inspect') else root@np.array([0,35.,-12.,1])
                if f>510 and f<700:target=root@np.array([0,35.,-7.8,1])
                offset=(root[:3,:3] if f>447 else cam[3,:3,:3])@np.array([16.,18.,2.]) if j==2 else unit(cam[5,:3,3]-target[:3])*23.8
                z=unit(offset);x=unit(np.cross([0,0,1],z));y=np.cross(z,x)
                cam[5]=mat(np.stack([x,y,z],1),target[:3]+offset)
            st.fov=86 if not j else 56
            a=Image.fromarray(st.draw(p[f],cam));ImageDraw.Draw(a).text((5,5),str(f))
            im.paste(a,(j*520,i*292))
    im.save(work/(suffix+'.jpg'),quality=95)
if __name__=='__main__':review(sys.argv[1],[int(v) for v in sys.argv[2:]],'detail')
