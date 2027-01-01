"""Create a new, separate production checkout without any historical backup, ledger or receipt input."""
from release17 import assemble,run,require,re,ROOT,GUN,sys
from bridge17 import build,load,edition
def export(g,label):
    require(g in GUN and re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{2,60}',label),label)
    dest=ROOT/'Work'/label
    require(dest.resolve()==dest and not dest.exists(),dest)
    assemble(g,dest/'Author',True)
    if g=='AKM':build(g,'StockOfficial',dest/'Stock')
    assemble(g,dest/'Fittings',True,load(edition(g))['fittings'])
    if g=='A762':
        from dual762 import rebuild
        from materials762 import rebuild as read_mounts
        from parts_build762 import create,compare_parts
        v=load(edition(g))
        read_mounts(dest/'Materials',v['mounts'],True)
        rebuild(dest/'RigReference',v['rig_reference'])
        create(dest/'Parts',v['parts'])
        require(all(x['sha256']==v['parts_exports'][k]['sha']for k,x in compare_parts(dest/'Parts',v['parts_exports']).items()),'A762 component changed')
    run(g,dest/'Game',True)
    print(dest)
if __name__=='__main__':export(*sys.argv[1:])
