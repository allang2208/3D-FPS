from pass02 import mist
from kit import *
banks=[(-680,1725,-142,845,.068,.017,4.3,.0023),(337,1665,-154,878,.065,.019,4.32,.0026),(1261,1568,-105,774,.063,.019,4.2,.0024),(187,938,-136,510,.009,.006,4.1,.0015)]
def air(lookup,ratio=1.,radial=1.,glow=1.):
    rows=[]
    for i,(x,y,z,radius,density,height,fall,energy) in enumerate(banks):
        a=lookup['A24_Mist_'+str(i)]
        move(a,(100*x,100*y,100*z))
        rows.append((x,y,z,radius,density*radial,height*ratio,fall,energy*glow))
    mist(lookup,rows)
    return rows
