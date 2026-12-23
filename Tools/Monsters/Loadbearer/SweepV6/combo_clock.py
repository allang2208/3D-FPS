"""Export the runtime sweep clock for offline animation authoring, without rendering.
Pass first accepted source frames for an illustrative hit, or -1 for a miss.
"""
from pathlib import Path
import json,math,re,sys

def from_header(path,reach=False,chop=False):
    body=path.read_text(encoding='utf8')
    def keys(label):
        table=body.split('FKey '+label+'[]={',1)[1].split('};',1)[0]
        return [[float(x) for x in row.split(',')] for row in re.findall(r'\{([^{}]+)\}',table)]
    def scalar(name):
        return float(body.split('double '+name+'=',1)[1].split(';',1)[0])
    if chop:return keys('ChopStrike'),scalar('ChopStop')
    if reach:return keys('ReachStrike'),scalar('ReachHold')
    return [keys('Slash'),keys('Backswing')],[scalar('FirstStop'),scalar('ReturnStop')]

def frame(keys,t):
    if t<=0:return keys[0][1]
    for (a,f0,v0),(b,f1,v1) in zip(keys,keys[1:]):
        if t<=b:
            u=(t-a)/(b-a)
            return f0+(f1-f0)*u*u*(3-2*u)+(b-a)*u*(1-u)*(v0*(1-u)-v1*u)
    return keys[-1][1]

def age(keys,source):
    a,b=0.,keys[-1][0]
    for _ in range(28):
        mid=(a+b)*.5
        if frame(keys,mid)<source:a=mid
        else:b=mid
    return b

def export(header,output,contacts):
    keys,delays=from_header(header)
    events=[]
    chain=next(b[0] for a,b in zip(keys[0],keys[0][1:]) if a[1]==b[1] and a[2]==b[2]==0)
    for j,hit in enumerate(contacts):
        if hit<0:
            events.append(None)
            delays[j]=0.
        else:
            local=age(keys[j],hit)
            events.append([local,local+delays[j]])
    switch=chain+delays[0]
    duration=switch+keys[1][-1][0]+delays[1]
    samples=[]
    for i in range(math.ceil(duration*60)+1):
        t=i/60.
        j=int(t>=switch)
        if j:t-=switch
        stop=events[j]
        held=bool(stop and stop[0]<=t<stop[1])
        if stop:t-=min(delays[j],max(0.,t-stop[0]))
        samples.append([j,frame(keys[j],t),held])
    data=dict(branch=switch,seconds=duration,keys=keys,contacts=contacts,samples=samples)
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(data,indent=1),encoding='utf8')

def export_reach(header,output,root):
    keys,hold=from_header(header,True)
    info=json.loads((root/'Receipts/motion.json').read_text())['Pullback']
    plant=keys[-1][0]
    branch=plant+hold
    # V12 includes the original hold in the assembled, editable action.
    original_branch=info['branch_frame']+round(60*info['hold'])
    duration=branch+info['seconds']
    samples=[];joined=[]
    for i in range(round(duration*60)+1):
        t=i/60.
        if t<branch:
            source=frame(keys,t)
            samples.append([0,source,t>=plant])
            joined.append(source)
        else:
            source=round((t-branch)*60,7)
            samples.append([1,source,False])
            joined.append(original_branch+source)
    data=dict(branch=branch,seconds=duration,samples=samples,keys=keys,joined=joined)
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(data,indent=1),encoding='utf8')

def export_chop(header,output,hit):
    keys,stop=from_header(header,chop=True)
    if hit!=-1 and not 85<=hit<=91:raise ValueError('Use a near-cleave contact frame or -1')
    if hit==-1:stop=0.
    start=age(keys,hit) if stop else keys[-1][0]
    seconds=keys[-1][0]+stop
    poses=[];held=[]
    for i in range(math.ceil(seconds*60)+1):
        t=i/60.
        poses.append(frame(keys,t-min(stop,max(0.,t-start))))
        held.append(start<=t<start+stop)
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(dict(keys=keys,hit=hit,stop=stop,seconds=seconds,frames=poses,
        held=held,first=age(keys,85),landing=age(keys,91)+(stop if hit<91 else 0.)),indent=1),encoding='utf8')

if __name__=='__main__':
    out=Path(sys.argv[1])
    header=Path(__file__).resolve().parents[4]/'Source/FPSGAME/Monsters/LoadbearerSweepTiming.h'
    if sys.argv[2]=='--reach':export_reach(header,out,Path(sys.argv[3]))
    elif sys.argv[2]=='--chop':export_chop(header,out,int(sys.argv[3]))
    else:export(header,out,[int(sys.argv[2]),int(sys.argv[3])])
