from screen7 import *
def plate():
    a,v=controller('inspect',1920,1080,1.7)
    a.fov=v.fov=90.
    base=np.load(w7/'inspect.npz')
    new=np.load(work/'inspect.npz')
    out=Image.new('RGB',(3*480,3*440),'#0d161f')
    for row,(i,x,y) in enumerate([(555,1040,466),(600,1030,472),(650,998,461)]):
        for j,im in enumerate([a.draw(i/180.),v.draw(base['p'][i],base['m'][i]),v.draw(new['p'][i],new['m'][i])]):
            tile=Image.fromarray(im).crop((x-240,y-184,x+240,y+256))
            out.paste(tile,(j*480,row*440))
    out.save(work/'finger.jpg',quality=97)
if __name__=='__main__':plate()
