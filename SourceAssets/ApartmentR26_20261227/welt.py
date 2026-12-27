"""A two-plane thread ridge follows a host surface and omits the four hidden faces of a boxed stitch."""
from architecture import face,Vector
def stitch(a,b,n,width=.083,height=.047,mat='Stitch'):
    p,q=Vector(a),Vector(b)
    t=(q-p).normalized()
    v=Vector(n).cross(t).normalized()
    s=t.cross(v)*height
    A=v*(width*.49)
    # tapered entry and exit at the needle hole, oriented by the host normal
    a=p-A;b=q-A*.73;c=q+A*.73;d=p+A
    face([a,b,q+s,p+s],mat,True)
    face([p+s,q+s,c,d],mat,True)
