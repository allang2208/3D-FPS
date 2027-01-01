"""Guarded publication of a validated row to the existing tracker, one row at a time."""
from close16 import *
def publish(g,private):
    r=record(g)
    evidence=load(r/'completed.json')
    require(evidence['group']==g and not vault(g).exists()and not(WORK/g).exists() and not root(g).exists(),g)
    meta=load(private/('candidate-'+g+'.json'));candidate=private/'outputs'/('ledger-'+g+'.xlsx')
    require(meta['group']==g and meta['after']==sha(candidate)and not(r/'ledger.json').exists(),g)
    require(sha(LEDGER)==meta['before']and not LEDGER.with_name('~$'+LEDGER.name).exists(),'ledger changed or busy')
    guard(LEDGER)
    if receipt(g)[rel(LEDGER)]['sha256']!=meta['before']:
        prev=saved(g)/'Evidence/ledger-prior.xlsx';savecopy(LEDGER,prev,meta['before'])
        with zipfile.ZipFile(prev)as z:require(z.testzip()is None,prev)
    with zipfile.ZipFile(candidate)as z:require(z.testzip()is None,candidate)
    tmp=LEDGER.with_name(LEDGER.stem+'_'+g+'.tmp')
    savecopy(candidate,tmp,meta['after'])
    guard(LEDGER);require(sha(LEDGER)==meta['before'] and not LEDGER.with_name('~$'+LEDGER.name).exists(),LEDGER)
    replace=k.ReplaceFileW;replace.argtypes=[ct.c_wchar_p,ct.c_wchar_p,ct.c_wchar_p,ct.c_uint,ct.c_void_p,ct.c_void_p];replace.restype=ct.c_int
    if not replace(str(LEDGER),str(tmp),None,0,None,None):raise ct.WinError(ct.get_last_error())
    require(sha(LEDGER)==meta['after'],LEDGER)
    meta.update(published=now(),source=str(LEDGER),receipt=str(r/'completed.json'))
    dump(r/'ledger.json',meta)
    if all((record(k0)/'ledger.json').is_file()for k0 in GUN):dump(REC/'ledger-final.json',meta)
    print(g,'ledger',meta['row'],meta['after'])
if __name__=='__main__':publish(sys.argv[1],Path(sys.argv[2]))
