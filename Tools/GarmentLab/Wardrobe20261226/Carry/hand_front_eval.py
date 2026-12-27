"""Keep same-actor groups together. Preserve displaced source images before updating the gallery."""
from hand_base import *
from PIL import Image,ImageChops,ImageStat
def diff(a,b):
    with Image.open(a)as x,Image.open(b)as y:
        assert x.size==y.size==(1080,864)
        z=ImageChops.difference(x.convert('RGB'),y.convert('RGB'))
        return round(sum(ImageStat.Stat(z).mean)/3,5),round(sum(z.convert('L').histogram()[25:])/9331.2,5)
def pairs(apply=False):
    d=art/'Hand27Before/Studio';e=art/'Hand27After/Studio';new=pictures/'Front';prev=pictures/'CrossProcess'
    batch=read(new/'paired.json')
    cases=read(root/'published.json')
    cams=read(d/'cameras.json')
    result={}
    for k,r in cases.items():
        if r['kind']!='web':continue
        id_=r['code']+'_B'
        rows=[];src=[]
        for i in [-1,0,1,2]:
            q=id_+('_L'+str(i)if i>0 else '')
            name=q+('_old'if i<0 else '')
            if name not in batch:break
            a=batch[name]
            assert a['camera']==cams[id_] and a['key']==k and a['level']==i
            assert a['digest']==(r['source']if i==-1 else r['final'])
            f=new/(name+'.png')
            assert sha(f)==a['frame']
            old=(d if i<0 else e)/(q+'.png')
            archived=prev/(name+'.png')
            src.append((f,old,archived))
            before=archived if archived.is_file()else old
            if i<0:left=before;left2=f
            else:rows.append([diff(left,before),diff(left2,f)])
        if len(rows)!=3:continue
        print(id_,[x[0][0]for x in rows],[x[1][0]for x in rows],flush=True)
        result[id_]=dict(score=rows)
        if apply:
            assert max(x[1][0]for x in rows)<5 and max(x[1][1]for x in rows)<4.5
            prev.mkdir(exist_ok=True)
            for f,old,archive in src:
                if not archive.exists():shutil.copyfile(old,archive)
                assert sha(old)in(sha(archive),sha(f))
                if sha(f)!=sha(old):
                    t=old.with_suffix('.paired-'+str(os.getpid())+'.tmp')
                    shutil.copyfile(f,t);assert sha(f)==sha(t);t.replace(old)
                assert sha(f)==sha(old)
    if apply:
        assert len(result)==14
        save(new/'score.json',result)
if __name__=='__main__':pairs(len(sys.argv)>1 and sys.argv[1]=='install')
