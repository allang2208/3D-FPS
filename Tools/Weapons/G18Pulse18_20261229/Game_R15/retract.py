"""Open around a handstop before crossing the rail. Outside the pinch these offsets move the whole hand."""
from pose import *
def adjust(host,t):
    if host=='de':
        time=min(t,1.18-t)
        return np.array([.08,.64,-.28])*curve(0,.033,time)*(1.-curve(.053,.115,time))
    if host!='fore':return np.zeros(3)
    # A vertical withdrawal puts both curled fingers beyond the edge, before the lateral reach.
    return correction(t)
@functools.lru_cache
def offset():
    a=Take('rsh_prism_handstop_R0','Release')
    m=invposes(clean(a.gun))@a.b('hand_l')
    dif=at(m[1:120])-at(m[0])
    return dif
def correction(t):
    i=round(t*100)
    prev=offset()[i]
    time=min(t,1.18-t)
    r=curve(0.,.066 if i<35 else .09,time)
    target=np.array([.075,1.52,-6.44])*r
    target[0]+=.12*curve(.00,.023,time)*(1-curve(.035,.066,time))
    target[1]-=.005*curve(.0,.025,time)*(1-curve(.044,.071,time))
    bias=np.array([0.,0.,-1.12])*curve(.998,1.074,t)*(1.-curve(1.085,1.122,t))
    return bias+(target-prev)*(1.-curve(.040 if i<30 else .057,.112 if i<30 else .135,time))
