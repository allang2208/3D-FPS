from stage import *
def pages(seq,points,prefix,mx=mats):
    frames=[]
    for e in seq:
        a,b=e['start'],e['end']
        frames.extend([int(a+(b-a)*x) for x in ((.11,.41,.67,.9) if not e['neutral'] and e['mode']!='pose' else [.5])])
    for k in range(0,len(frames),36):
        show(frames[k:k+36],prefix+str(k//36),points,mx,272,6)
if __name__=='__main__':
    pages([e for e in cuts[:94] if e['mode'] not in ('exchange','inspection')],xyz,'audit')
    show([399,400,401,402,420,422,424,426,427,428,429,430,452,454,455,457,458,459,460,461,487,491,493,494,495,496,497,500],'transfer',width=416,ncol=4)
