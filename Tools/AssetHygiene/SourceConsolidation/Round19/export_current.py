"""Rebuild a pistol's effective channels and editable meshes in a completely fresh checkout."""
from edition19 import *
if __name__=='__main__':
    g,label=sys.argv[1:]
    require(g in GUN and re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{2,60}',label),label)
    b=ROOT/'Work'/label;spec=load(edition(g))
    run(g,b,True)
    for n,h in spec.get('author',{}).items():require(plain(actual(n))and sha(actual(n))==h,n)
    for rec in spec.get('donor_tracks',{}).values():require(sha(actual(rec['source']))==rec['sha'],rec['source'])
    if g=='HG03':g18author(b/'G18Author',True)
    if g=='HG04':
        from eagle19 import recreate
        recreate(b/'TacticalSprint',True)
    print(g,b)
