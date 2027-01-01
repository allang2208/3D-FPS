"""Prepare a single scoped Excel revision from an unpublished CloseoutBoard done candidate.
Publish only with CloseoutBoard/manage.py publish after reviewing all previews."""
import json,os,sys,shutil,subprocess,uuid,re
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'CloseoutBoard'))
import manage as m
from manage import check,load,write,read,sha,extract,session,LIVE
key='PI-HG04-B02-R01'
def update(batch):
    check(re.fullmatch('[a-f0-9]{32}',batch),batch)
    pool=m.WORK/session()
    old=pool/batch;prev=load(old/'verified.json')
    check(prev['batch']==batch and prev['owner']==session()and not (old/'published.json').exists(),'draft only')
    changes=load(old/'operations.json')
    check(len(changes)==1 and changes[0]['op']=='done'and changes[0]['id']==key,'unexpected changes')
    src=old/'candidate.xlsx'
    check(sha(src)==prev['after']and sha(old/'base.snapshot')==prev['before'],'draft changed')
    target=pool/uuid.uuid4().hex;target.mkdir()
    with m.exclusive(),m.protect()as raw:
        check(m.hashlib.sha256(raw).hexdigest()==prev['before'],'主表已变化，请重新准备')
        (target/'base.snapshot').write_bytes(raw)
    prior=read(src);names,cells,flags,tables=prior
    check(any(r[0]==key and r[3]=='已完成'and r[4]=='✓'for r in extract(prior)[0]),key)
    debt='退役线索';archive='归档交接'
    match=[int(addr[1:])for (n,addr),(_,v)in cells.items()if n==debt and addr.startswith('A')and v=='B-02']
    check(len(match)==1 and cells[debt,'C'+str(match[0])][1]=='部分退役','retirement changed')
    row=match[0]
    last=max(int(addr[1:])for (n,addr)in cells if n==archive and re.fullmatch('A[0-9]+',addr))
    check(not any(n==archive and v==key for (n,addr),(_,v)in cells.items()),'already logged')
    total=last+1
    proof=(m.ROOT/changes[0]['receipt']).resolve()
    reg=load(proof);back=load(Path(reg['stages']['backup']))
    location=Path(back['']['archive']).parent
    count=sum(x['files']for x in back.values())
    check(len(back)==3 and all(x['readback']for x in back.values()),'archive count')
    data=dict(row=row,next=total,state='✓ 已退役',note='B-02 的 5 份工程及对应配方已退役。R12 由认可母版装配，R13 叠加检视修正。原 HG04 的 15 份导出件不重复计入。',receipt=proof.as_posix(),
              line=[key,'沙漠之鹰标准动作 B-02',reg['stages']['retirement'],location.as_posix(),count,'通过','原件、配套输入与新母版共三份清单','待用户转存',None,None])
    job=target/'supplement.json';write(job,data)
    rt=Path(os.environ['FPS_BOARD_RUNTIME_DIR']);modules=rt/'node_modules'
    check(session()in str(rt) and modules.samefile(m.NODE/'node_modules'),'runtime')
    script=rt/(target.name+'.mjs')
    shutil.copyfile(here/'ledger.mjs',script)
    subprocess.run([m.NODE/'bin/node.exe',script,src,job],cwd=target,env={**os.environ,'ARTIFACT_TOOL_DOCS':str(modules/'@oai/artifact-tool/docs/spreadsheets')},check=True)
    out=target/'candidate.xlsx'
    newer=read(out)
    nn,cc,ff,tt=newer
    check(nn==names and extract(newer)==extract(prior),'board changed')
    changeset={(debt,'C'+str(row)):data['state'],(debt,'F'+str(row)):data['note'],(debt,'G'+str(row)):data['receipt']}
    changeset.update({(archive,chr(65+i)+str(total)):str(x)for i,x in enumerate(data['line'])if x is not None})
    delta={k for k in set(cells)|set(cc)if cells.get(k)!=cc.get(k)}
    check(delta==set(changeset),('unexpected differences',list(delta^set(changeset))[:6]))
    for pos,v in changeset.items():check(cc[pos]==(None,v),(pos,v,cc[pos]))
    expected=sorted((name,'A1:J'+str(total)if name=='BackupQueue'else addr,flt)for name,addr,flt in tables)
    check(expected==tt,('table mismatch',tt))
    oldpane,validation,cf=flags[archive]
    flags[archive]=(oldpane,[(s.replace(str(last),str(total)),v)for s,v in validation],cf)
    check(flags==ff,('validation or visibility changed',[(k,flags[k],ff[k])for k in flags if flags[k]!=ff[k]][:3]))
    check(sha(src)==prev['after'],'changed while extending')
    prev.update(batch=target.name,sourceBatch=batch,after=sha(out),time=m.stamp(),addedCells=len(changeset),archiveRow=total)
    write(target/'operations.json',changes);write(target/'verified.json',prev)
    print('ready',target.name,total,prev['after'])
if __name__=='__main__':update(sys.argv[1])
