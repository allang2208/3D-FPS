from stills import *
st=Stage(492,276,1.18)
im=Image.new('RGB',(1476,276*6))
for i,f in enumerate(families):
    for j,(v,view) in enumerate([('OT',[29.,15.,-10.]),('DV',[16.,-22.,-19.]),('AO',[-26.,13.,1.])]):
        pic=frame(st,v,f,'fire',0,([0,29,5. if i==0 else 1.],view))
        im.paste(pic,(492*j,276*i))
im.save(W/'gripref.jpg',quality=93)
