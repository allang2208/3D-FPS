from r19 import *
def publish(g,private):
    r=REC if g=='Init'else record(g);ev=ARCH/BATCH if g=='Init'else saved(g)/'Evidence';item={'group':g}if g=='Init'else load(r/'completed.json')
    require(item['group']==g and not(r/'ledger.json').exists(),g)
    meta=load(private/('candidate-'+g+'.json'));candidate=private/'outputs'/('ledger-'+g+'.xlsx')
    require(meta['group']==g and meta['after']==sha(candidate),g)
    def ready():
        guard(LEDGER);require(meta['before']==sha(LEDGER)and not LEDGER.with_name('~$'+LEDGER.name).exists(),'tracker busy or changed')
    ready()
    if g=='Init' or receipt(g,'inputs-')['Evidence/ledger-at-entry.xlsx']['sha256']!=meta['before']:
        prev=ev/'ledger-before.xlsx'
        if not prev.exists():savecopy(LEDGER,prev,meta['before'])
        require(sha(prev)==meta['before'],prev)
        with zipfile.ZipFile(prev)as z:require(z.testzip()is None,prev)
    with zipfile.ZipFile(candidate)as z:require(z.testzip()is None,candidate)
    tmp=LEDGER.with_name(LEDGER.stem+'_'+g+'.tmp')
    savecopy(candidate,tmp,meta['after']);ready()
    replace=k.ReplaceFileW;replace.argtypes=[ct.c_wchar_p,ct.c_wchar_p,ct.c_wchar_p,ct.c_uint,ct.c_void_p,ct.c_void_p];replace.restype=ct.c_int
    if not replace(str(LEDGER),str(tmp),None,0,None,None):raise ct.WinError(ct.get_last_error())
    require(sha(LEDGER)==meta['after'],LEDGER)
    meta.update(published=now(),source=str(LEDGER),receipt=str(r/'completed.json')if g!='Init'else 'roster')
    dump(r/'ledger.json',meta);savecopy(r/'ledger.json',ev/'ledger.json',sha(r/'ledger.json'))
    if all((record(gg)/'ledger.json').exists()for gg in GUN):
        dump(REC/'ledger-final.json',meta);savecopy(LEDGER,ev/LEDGER.name,meta['after'])
    print(g,meta['affected'],meta['after'])

if __name__=='__main__':
    if sys.argv[1]!='Init':from archive19 import receipt
    publish(sys.argv[1],Path(sys.argv[2]))
