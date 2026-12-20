from hand import *
def solve(p,r,lp,lr,side,dst,orient,bias,shift):
    # Two-bone analytic IK. Follow the authored pole and distribute roll to the Manny twist chains.
    h='hand_'+side;l='lowerarm_'+side;u='upperarm_'+side;c='clavicle_'+side
    shoulder=p[u];pole=p[l];hand=p[h]
    A=length(pole-shoulder);B=length(hand-pole)
    axis=unit(dst-shoulder-shift)
    offset=np.maximum(length(dst-shoulder-shift)-.999*(A+B),0.)
    start=shoulder+shift+axis*offset[:,None]
    d=np.maximum(.01,length(dst-start))
    x=(d*d+A*A-B*B)/(2*d)
    refpole=bias
    perp=unit(refpole-axis*(axis*refpole).sum(-1)[:,None])
    elbow=start+axis*x[:,None]+perp*np.sqrt(np.maximum(0.,A*A-x*x))[:,None]
    from fit import swing
    rc=swing(shoulder-p[c],start-p[c])@r[c]
    ru=swing(pole-shoulder,elbow-start)@r[u]
    rl=swing(hand-pole,dst-elbow)@r[l]
    lp[c]+=vec(inv(r[parents[c]]),start-p[c]-vec(rc,lp[u]))
    lr[c]=inv(r[parents[c]])@rc
    lr[u]=inv(rc)@ru;lr[l]=inv(ru)@rl;lr[h]=inv(rl)@orient
    for bone,br,end,er,v in ((u,ru,l,rl,elbow-start),(l,rl,h,orient,dst-elbow)):
        carry=er@inv(r[end])@r[bone]
        axial=swing(vec(carry,vec(inv(r[bone]),unit(p[end]-p[bone]))),v)@carry
        for i in ('01','02'):
            tw=bone[:-1]+'twist_'+i+'_'+side
            w=length(lp[tw])/np.maximum(length(lp[end]),.001)
            lr[tw]=inv(br)@mix(br,axial,np.clip(w,0,1))@lr[tw]
    ik='ik_hand_'+side
    lp[ik]=vec(inv(r[parents[ik]]),dst-p[parents[ik]])
    lr[ik]=inv(r[parents[ik]])@orient
