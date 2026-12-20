from film import *
def text(d,p,st,size=19,fill='#e9eef4',style='msyhbd.ttc',anchor='lm'):
    d.text(p,st,font=font(size,style),fill=fill,anchor=anchor)
def grids():
    st=Stage(544,306,1.65)
    im=Image.new('RGB',(1664,1794),(13,19,25));pen=ImageDraw.Draw(im)
    text(pen,(22,44),'M16A2',40,style='bahnschrift.ttf')
    text(pen,(196,43),'左手握持对照',29)
    text(pen,(1638,44),'MW19    /    V9      +      60 Hz       •       R1',22,'#9aafba','bahnschrift.ttf','rm')
    for j,v in enumerate(variants):
        x=8+550*j
        pen.rectangle((x,88,x+543,91),fill=tints[v])
        text(pen,(x+14,120),labels[j],24,tints[v])
        text(pen,(x+526,120),('FACTORY','DAWN VERDICT','ASTRAL ORRERY')[j],18,'#9dacbb','bahnschrift.ttf','rm')
        for i,f in enumerate(families):
            d=clip(v,f,'fire')
            a=d['actors'][0];p=m.deform(d['bones'][:1].astype('d'))[0]
            aim=[0.,28.7,4.8 if i==0 else 1.6]
            pic=Image.fromarray(st.frame(p,a,52.,side(a,aim,[28.,7.,-10.]),v,f,'std',d['vis_mag'][0]))
            y=149+274*i
            im.paste(pic.crop((0,19,544,288)),(x,y))
            pen.rectangle((x+8,y+9,x+166,y+44),fill='#111b23')
            text(pen,(x+18,y+26),f'0{i+1}',18,tints[v],'bahnschrift.ttf')
            text(pen,(x+51,y+26),names[i],17)
    im.save(out/'Contact.jpg',quality=95,subsampling=0)
def overview():
    st=Stage(728,410,1.6)
    im=Image.new('RGB',(1466,1104),(13,19,25));dr=ImageDraw.Draw(im)
    text(dr,(22,39),'M16A2',39,style='bahnschrift.ttf')
    text(dr,(187,40),'第一人称动作预览',26)
    text(dr,(1443,39),'MW19     /     GAME R6c      •      R1',20,'#a4b4c4','bahnschrift.ttf','rm')
    for j,v in enumerate(variants):
        y=79+j*341
        f=['base','vertical','canted'][j]
        d=clip(v,f,'fire')
        a=d['actors'][0];p=m.deform(d['bones'][:1].astype('d'))[0]
        im.paste(Image.fromarray(st.frame(p,a,62.,side(a,[0.,30.,7.],[-55.,-21.,15.]),v,f,'std',d['vis_mag'][0])).crop((0,32,728,366)),(3,y))
        kk=['reload','reload_empty','inspect'][j];i=[60,87,188][j]
        d=clip(v,f,kk)
        im.paste(next(Image.fromarray(q) for q in poseview(st,v,f,kk,d,[i])).crop((0,54,728,388)),(735,y))
        dr.rectangle((3,y,9,y+333),fill=tints[v])
        dr.rectangle((10,y,310,y+44),fill='#111b23')
        text(dr,(25,y+22),labels[j],22,tints[v]);text(dr,(147,y+22),names[families.index(f)],18)
        dr.rectangle((735,y,900,y+44),fill='#111b23')
        text(dr,(750,y+22),title[kk],18,tints[v])
    im.save(out/'Overview.jpg',quality=95,subsampling=0)
if __name__=='__main__':grids();overview()
