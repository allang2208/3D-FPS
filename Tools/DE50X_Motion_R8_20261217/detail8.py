from films7 import *
def main():
    a,r=controller('inspect',2560,1440,1.35)
    a.fov=r.fov=90.
    old=np.load(w7/'inspect/evaluated.npy','r')
    new=np.load(work/'inspect/evaluated.npy','r')
    m=np.load(work/'inspect.npz')['m']
    tile=Image.new('RGB',(1920,843),dark)
    d=ImageDraw.Draw(tile)
    d.text((35,36),'DE-50X   /   INSPECT     + 03.333 s',font=num,fill=mint)
    d.text((1880,36),'普通检视   ·   套筒后移时的双手接触',font=note,anchor='ra',fill=dim)
    for j,(img,label) in enumerate([(a.draw(600/180),'GMod  /  源动画'),(r.draw(old[600],m[600]),'R7  /  调整前'),(r.draw(new[600],m[600]),'R8  /  调整后')]):
        px=32+j*625
        tile.paste(Image.fromarray(img).crop((1072,433,1678,1053)),(px,101))
        d.text((px+8,750),label,font=txt,fill=[white,amber,mint][j])
    tile.save(work/'Show'/'Finger_3333.jpg',quality=97)
if __name__=='__main__':main()
