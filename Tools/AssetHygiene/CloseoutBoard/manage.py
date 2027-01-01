"""Single ledger. Prepare a small change set, inspect it and publish with compare-and-swap."""
import argparse, contextlib, copy, ctypes, msvcrt, os, shutil, subprocess, sys, tempfile, time, uuid, zipfile
import xml.etree.ElementTree as X
from tasks import *
from pistol_scope import collect

HERE=Path(__file__).resolve().parent
LIVE=ROOT/'Docs/Production/outputs/01a2c531-56c9-7e02-be13-bb10765ae3aa/FPSGAME_唯一制作源收束台账.xlsx'
WORK=ROOT/'Work/CloseoutBoard'
ARCH=Path('F:/FPSGAMEData/RetiredSources/待转存NAS/收束台账')
NODE=Path(sys.executable).parent.parent/'node'
NOTE='原勾仅覆盖认可制作源、隔离重建及旧件处置。左右手搭配与改造核验另见“收束待办”，不能据此判断实测通过。'
def write(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def load(p):return json.loads(p.read_bytes())
def session():
    return str(uuid.UUID(os.environ.get('CODEX_THREAD_ID')or os.environ['CODEX_SESSION_ID']))
def read(p):
 with zipfile.ZipFile(p)as z:
  check(z.testzip() is None,'工作簿 CRC 错误')
  def xml(n):return X.fromstring(z.read('xl/'+n+'.xml'))
  names=[s.attrib['name'] for s in xml('workbook').findall('.//{*}sheet')]
  shared=[''.join(n.itertext())for n in xml('sharedStrings')]
  cells={};stats={}
  for i,name in enumerate(names,1):
   tree=xml('worksheets/sheet'+str(i));check(all(len(tree.findall('{*}'+k))<=1 for k in ['hyperlinks','printOptions','pageMargins','pageSetup','drawing']),'工作簿含重复节点')
   stats[name]=([x.attrib for x in tree.findall('.//{*}pane')],sorted((x.attrib['sqref'],x.findtext('{*}formula1'))for x in tree.findall('.//{*}dataValidation')),len(tree.findall('.//{*}cfRule')))
   for cell in tree.findall('.//{*}c'):
    check(cell.attrib.get('t')!='e',(name,cell.attrib))
    fx=cell.findtext('{*}f');v=cell.findtext('{*}v')
    if cell.attrib.get('t')=='s':v=shared[int(v)]
    if cell.attrib.get('t')=='inlineStr':v=''.join(cell.find('{*}is').itertext())
    if fx or v:cells[name,cell.attrib['r']]=(fx,v or "")
  tabs=sorted((t.get('name'),t.get('ref'),t.find('{*}autoFilter')is not None)for n in z.namelist()if n.startswith('xl/tables/')for t in [X.fromstring(z.read(n))])
 return names,cells,stats,tabs

def extract(book):
    names,cells=book[:2]
    lists=[]
    for j,tab in enumerate(TABS):
        start=1 if j else 5
        stop=max([int(re.search('[0-9]+',k)[0]) for (t,k) in cells if t==tab]+[0])
        def row(r):
            return [cells.get((tab,chr(65+c)+str(r)),('',''))[1] for c in range(len(HEAD[j]))]
        check(row(start)==HEAD[j],tab+' 表头改变，请先确认')
        rows=[row(r)for r in range(start+1,stop+1)]
        check(all(z[0]for z in rows)and len({z[0] for z in rows})==len(rows),'存在空行或重复编号 '+tab)
        lists.append(rows)
    return lists
def compare(old,new,plan,rows):
    n,x,s,t=old
    m,y,v,u=new
    init=plan['init']
    check(m==n+(TABS if init else []),'工作表增减或顺序变化')
    check(all(v[k]==s[k]for k in n),'原有冻结、验证或条件格式变更')
    known=t+([('PistolPairs','A1:J'+str(len(rows[1])+1),True),('PistolParts','A1:K'+str(len(rows[2])+1),True)] if init else [])
    check(sorted(known)==u,'筛选范围或原表发生变化')
    if init:check(y['手枪','A12'][1]==NOTE,'缺少范围说明')
    allowed={(TABS[0],k+'3') for k in 'BDFH'}
    for j,r,_,fresh in plan['changes']:
        for c in (range(len(HEAD[j])) if not j else range(len(HEAD[j])-2,len(HEAD[j]))):
            allowed.add((TABS[j],chr(c+65)+str(r)))
    bad=[k for k in set(x)|set(y) if x.get(k)!=y.get(k) and k not in allowed and not (init and (k==('手枪','A12') or k[0]in TABS))]
    check(not bad,('其他单元格变化',len(bad),bad[:5]))
    saved=extract(new)
    for j,a in enumerate(rows):
        check(len(saved[j])==len(a),'行数变化')
        for r,z in enumerate(a):
            if saved[j][r]!=z:raise ValueError(('落盘值不一致',TABS[j],r+1,[(v1,v2)for v1,v2 in zip(z,saved[j][r]) if v1!=v2][:1]))
    total=len(rows[0]);done=sum(z[4]=='✓' for z in rows[0])
    metrics=[int(y[TABS[0],k+'3'][1])for k in 'BDFH']
    check(metrics==[total,done,total-done,sum(z[3]=='受阻'for z in rows[0])],metrics)
    return metrics
def busy():
    for name in ['~$'+LIVE.name,'~$'+LIVE.name[2:],'.~lock.'+LIVE.name+'#']:
        check(not LIVE.with_name(name).exists(),'Excel 或 WPS 占用台账，请保留本地计划')
@contextlib.contextmanager
def exclusive():
    WORK.mkdir(parents=True,exist_ok=True)
    with (WORK/'writer.lock').open('a+b')as f:
        f.seek(0)
        for i in range(40):
            try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1);break
            except OSError:time.sleep(.25)
        else:raise RuntimeError('主表写入忙，本次未登记')
        try:yield
        finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
@contextlib.contextmanager
def protect():
    # Deny other open handles during the read. Close before Windows replaces the file.
    busy()
    api=ctypes.WinDLL('kernel32',use_last_error=True)
    api.CreateFileW.restype=ctypes.c_void_p
    h=api.CreateFileW(str(LIVE),0x80000000,0,None,3,0x80,None)
    if h in (0,None,ctypes.c_void_p(-1).value):raise OSError('Excel / WPS 或其他程序正占用台账，不强制关闭')
    with os.fdopen(msvcrt.open_osfhandle(h,os.O_RDONLY|os.O_BINARY),'rb') as f:yield f.read()
def nodejob(work,source):
    # Keep the runtime junction outside the project tree.
    check((NODE/'bin/node.exe').exists() and (NODE/'node_modules/@oai/artifact-tool').exists(),'请使用 Codex 随附 Python 和对应表格运行库')
    tmp=Path(os.environ.get('FPS_BOARD_RUNTIME_DIR',str(Path(tempfile.gettempdir())/('FPSCloseout-'+session()+'-'+sha(NODE/'bin/node.exe')[:8]))))
    check(session() in str(tmp),'临时运行目录须属于当前会话')
    tmp.mkdir(exist_ok=True)
    modules=tmp/'node_modules'
    if not modules.exists():
        subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',
            'New-Item -ItemType Junction -Path $env:BOARD_LINK -Target $env:BOARD_DEPS | Out-Null'],
            env={**os.environ,'BOARD_LINK':str(modules),'BOARD_DEPS':str(NODE/'node_modules')},check=True)
    check(modules.samefile(NODE/'node_modules'),'运行库链接不一致')
    builder=tmp/(work.name+'.mjs')
    shutil.copyfile(HERE/'board.mjs',builder)
    subprocess.run([NODE/'bin/node.exe',builder,source,work/'candidate.xlsx',work/'changes.json'],cwd=work,
        env={**os.environ,'ARTIFACT_TOOL_DOCS':str(modules/'@oai/artifact-tool/docs/spreadsheets')},check=True)
def prepare(init,request):
    owner=session()
    work=WORK/owner/uuid.uuid4().hex
    work.mkdir(parents=True)
    print('候选批次',work.name,flush=True)
    source=work/'base.snapshot'
    with exclusive(),protect() as raw:source.write_bytes(raw)
    old=read(source); proof={}
    if init:
        check(not set(TABS).intersection(old[0])and old[1]['手枪','A12'][1]=='仅在原件和母版均已回读、正式入口独立重建且旧件处置完毕后打勾。未验证的内容留空。','禁止二次初始化或改写已有备注')
        data=collect()
        proof=data['inputs']
        write(work/'scope.json',data)
        previous=[[],[],[]];rows=initial(data)
    else:
        previous=extract(old)
        rows=copy.deepcopy(previous)
        actions=load(Path(request));write(work/'operations.json',actions)
        proof=update(rows,actions,owner)
    counts={}
    for j in [1,2]:
        for i,num in Counter(r[1]for r in rows[j]).items():counts[i]=[j,num]
    changes=[]
    for j,tab in enumerate(rows):
        for pos,row in enumerate(tab):
            fresh=pos>=len(previous[j])
            if fresh or row!=previous[j][pos]:changes.append([j,pos+(2 if j else 6),row,fresh])
    check(changes,'没有新增工作')
    plan=dict(init=init,changes=changes,head=HEAD,tabs=TABS,note=NOTE,sizes=list(map(len,rows)),limit=LIMIT,counts=counts)
    write(work/'changes.json',plan)
    nodejob(work,source)
    candidate=work/'candidate.xlsx'
    metrics=compare(old,read(candidate),plan,rows)
    record=dict(before=sha(source),after=sha(candidate),owner=owner,batch=work.name,time=stamp(),proof=proof,metrics=metrics)
    write(work/'verified.json',record)
    print('已准备，未发布',record['batch'],metrics,record['after'])
def publish(batch,local_trash=False):
    check(re.fullmatch('[0-9a-f]{32}',batch),'使用本会话已准备的候选批次')
    owner=session();work=WORK/owner/batch
    record=load(work/'verified.json')
    candidate=work/'candidate.xlsx'
    check(record['owner']==owner and record['batch']==batch and sha(candidate)==record['after'],'回执或候选表已变')
    for path,digest in record['proof'].items():check(sha(ROOT/path)==digest,'证据变化，重新核定 '+path)
    with exclusive():
        with protect() as raw:
            check(hashlib.sha256(raw).hexdigest()==record['before'],'主表已有更新，须从最新表重新准备增量')
        archive=ROOT/'trash'/'CloseoutBoard'/owner if local_trash else ARCH
        if local_trash:
            check(archive.resolve()==archive and archive.drive==LIVE.drive,'主表备份只能进入本工程同卷 trash')
        backup=archive/record['before']/LIVE.name
        backup.parent.mkdir(parents=True,exist_ok=True)
        if not backup.exists():
            with backup.open('xb') as f:f.write(raw)
        check(sha(backup)==record['before'],'台账备份回读不一致')
        read(backup)
        approval=backup.parent/(batch+'.json')
        write(approval,record)
        staged=LIVE.with_name('.'+batch+'.tmp')
        if not staged.exists():
            with staged.open('xb')as f:f.write(candidate.read_bytes())
        check(sha(staged)==record['after'],'就位前哈希异常')
        with protect() as current:
            check(current==raw,'台账在备份期间发生变化，取消发布')
        os.replace(staged,LIVE)
        check(sha(LIVE)==record['after'],'发布后发生变化，保留现场并重新核定')
        read(LIVE)
        write(work/'published.json',dict(**record,backup=backup.as_posix(),published=stamp()))
        print('已回读',record['metrics'],sha(LIVE),backup)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    sub=ap.add_subparsers(dest='cmd',required=True)
    sub.add_parser('init')
    sub.add_parser('list')
    sub.add_parser('prepare').add_argument('request')
    pub=sub.add_parser('publish')
    pub.add_argument('batch')
    pub.add_argument('--local-trash',action='store_true',help='用户指定仅本地移交时，主表改前副本保存在 D 盘项目 trash')
    a=ap.parse_args()
    if a.cmd=='list':
        print(json.dumps([dict(zip(HEAD[0],z))for z in extract(read(LIVE))[0]],ensure_ascii=False,indent=2))
    elif a.cmd=='publish':publish(a.batch,a.local_trash)
    else:prepare(a.cmd=='init',getattr(a,'request',None))
