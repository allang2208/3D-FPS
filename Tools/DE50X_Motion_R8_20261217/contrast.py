"""Show full MDL P0 reload takes on the same clock. No time stretching between actions."""
from films7 import *
def pair():
    panels=[];N=409;cells={}
    for n in ['reload','empty']:
        clip=Clip(n)
        t=np.arange(round(clip.duration*180)+1)/180
        world=clip.sample(t)
        view.source=lambda:(lambda tt,poses=world:poses[min(len(poses)-1,round(tt*180))],clip.names,None)
        v=view.Viewer(1280,720,1.55)
        v.fov=90.
        root=inv(world[:,clip.names.index('tag_pistol_offset')])
        slide=root@world[:,clip.names.index('j_slide')]
        cells[n]={'source':selected[n],'length':clip.duration,'count':clip.count,'fps':30,'offset':slide[:,0,3].tolist()}
        panels.append(v)
    baseline=cells['reload']['offset'][0]
    for row in cells.values():
        dist=baseline-np.array(row.pop('offset'))
        row.update(travel_peak=float(dist.max()),start=float(dist[0]),end=float(dist[-1]),last_open=float(np.where(dist>.05)[0][-1]/180) if max(dist)>.05 else None)
    (work/'Project/Reload.json').write_text(json.dumps(cells,indent=2))
    print(cells)
    a=Encoder('ReloadDiff_1x');b=Encoder('ReloadDiff_Slow')
    tmpl=Image.new('RGB',(2560,936),dark);d=ImageDraw.Draw(tmpl)
    for i,(title,k,detail,c) in enumerate([('普通换弹','RELOAD','套筒保持前位',mint),('空仓换弹','RELOAD EMPTY','后锁开始，随后回位',amber)]):
        x=i*1280+41
        d.rounded_rectangle((x,25,x+7,78),4,fill=c)
        d.text((x+24,51),title,font=txt,fill=white,anchor='lm')
        d.text((x+237,51),k,font=sm,fill=c,anchor='lm')
        d.text((x+1190,51),detail,font=note,fill=dim,anchor='rm')
    d.text((45,880),'GMod  /  原版 MDL  ·  同步起点',font=note,fill=white,anchor='lm')
    d.text((2490,880),'左侧结束后保持尾帧 0.10 秒',font=note,fill=dim,anchor='rm')
    for i in range(N):
        im=tmpl.copy()
        for j,v in enumerate(panels):im.paste(Image.fromarray(v.draw(i/180)),(1280*j,105))
        d=ImageDraw.Draw(im)
        d.rectangle((1280,105,1282,824),fill=dark)
        d.line((798,881,1759,881),fill='#384652',width=7)
        d.line((798,881,798+round(961*i/(N-1)),881),fill=mint,width=7)
        d.text((695,881),'%.3f s'%(i/180),font=num,fill=white,anchor='rm')
        if i%3==0:
            tile=im.copy()
            ImageDraw.Draw(tile).text((1800,880),'1×',font=num,anchor='lm',fill=white)
            a.send(np.array(tile))
        d.text((1800,880),'1/3×',font=num,anchor='lm',fill=white)
        b.send(np.array(im))
        if i in [0,80,165,240,276,297]:im.save(dest/('ReloadDiff_%03d.jpg'%i),quality=95)
    a.end();b.end()
if __name__=='__main__':pair()
