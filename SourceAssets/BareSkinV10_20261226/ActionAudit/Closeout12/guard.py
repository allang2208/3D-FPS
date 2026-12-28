"""Align remote idle guard warnings against the producing pawn's sampled game clock."""
from timeline import stamp,markers,rows,V
import sys,re,bisect,statistics
def guards(d):
    result=[]
    for name in ['guest','rejoin']:
        if not (d/(name+'.log')).exists(): continue
        log=(d/(name+'.log')).read_text(errors='replace')
        f=d/'host.csv'
        if not f.is_file():continue
        z=list(rows(f))
        offsets=[]
        for t,frame,kind,line in markers(d/'host.log'):
            if kind!='ARM_LIVE_EQUIP':continue
            item=line.split('item=')[-1]
            # Engine log frame numbers wrap at 1000. A slot can reuse an instance.
            step=int(line.split()[1])
            row=next((r for r in z if r['index']==step and r['expected']==item and r['engineFrame']%1000==frame),None)
            if row:offsets.append(t-row['time'])
        if not offsets: continue
        times=[r['time'] for r in z];offset=statistics.median(offsets)
        # Entering the slot can itself stall inside the frame. The frame-start
        # timer is sampled before the marker. Keep the median of short anchors.
        good=[o for o in offsets if abs(o-offset)<.075]
        if good:offsets=good;offset=statistics.median(offsets)
        for s in log.splitlines():
            if 'MPTEST sim frozen' not in s:continue
            moment=stamp(s[1:24])-offset
            section=z[bisect.bisect_left(times,moment-.36):bisect.bisect_right(times,moment-.04)]
            result.append(dict(peer=name,when=s[1:24],sourceSpeedCmS=max([r['speed']for r in section],default=None),hostSamples=len(section),hostPhase=sorted(set(r['phase']for r in section)),
                              timingSpreadMs=round((max(offsets)-min(offsets))*1000,2)))
    return result
if __name__=='__main__':
    for n in sys.argv[1:]:
        data=guards(V/'Peers'/n)
        print(n,len(data),[(x['sourceSpeedCmS'],x['hostPhase'],x['timingSpreadMs'])for x in data])
