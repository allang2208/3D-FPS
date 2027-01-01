"""Capture only the exact launch tickets of this batch. Never promote an output from an earlier DLL."""
from match import *
jobs={
'Interfaces':'0639343691251777815-f89756c2ffa84748a20ee8acc7d4b894',
'AmmoR2':'0639343692472765216-583f8e990d94442abbd4eddd79a118a8',
'DropsR2':'0639343692700019866-826ced2861cb423c88e2f8ec3e028823',
'DualR2':'0639343692735312665-5f4a6ba4f2164b9d97a6f989494c8c5a',
'contact':'0639343694359932994-fb6dabad6ed74924a46d8a220f6b78e7',
'ServerR2':'0639343705104785881-6c420294e06045348cb7a5d886cf120f',
'FeedsR2':'0639343706045657610-a33295e1a78941029b4f752db4678f33',
'LoadoutsR2':'0639343706093996072-3e989492be9b4221ab626aaf879f5872',
'WireR2':'0639343706340384949-91c539bf35b441d6beebba85b5a1ae4d',
'BooksMarkersR2':'0639343712037994044-124e5355a9fa4df491121df1171a0175',
'LaserR2':'0639343712090162286-596d29302e9c4ab48f442771417e8358'}
def collect():
    jobs.update(manage.load(work/'additional-requests.json'))
    src=ROOT/'Saved/BuildEditor/QueueV2/Results'
    rows={}
    for label,batch in jobs.items():
        path=src/(batch+'.json')
        row=manage.load(path)
        accepted=label not in ('BooksMarkersR2','LaserR2')
        rows[label]={**{k:row.get(k)for k in ['Kind','State','Label','ExitCode','RuntimeBatch','StartedUtc','EndedUtc','WaitSeconds']},'batch':batch,
            'used':accepted,'sha256':manage.sha(path)}
    verify(all(k in rows for k in ('BooksMarkersR3','LaserR3')),'missing supplemental batch')
    for label in ('BooksMarkersR3','LaserR3'):
        verify(rows[label]['RuntimeBatch'] and rows[label]['RuntimeBatch']!=rows[label.replace('R3','R2')]['RuntimeBatch'],'stale '+label)
    verify(len([q for q in load('BooksMarkersR3')['observations']if 'remaining_markers'in q])==65,'missing native marker counter')
    verify(len(load('LaserR3/host')['cases'])==10 and all('laser_remote_1'in z for z in load('LaserR3/host')['cases']),'missing actual laser checks')
    mode=load('FirstStaffMode')
    verify(rows['StaffFeedR5']['RuntimeBatch']==rows['FirstStaffR6']['RuntimeBatch']==mode['runtime']==manage.load(work/'build7.json')['Batch'],'unverified staff DLL')
    verify(mode['ticket']==jobs['FirstStaffR6']and rows['FirstStaffR6']['State']=='Succeeded'and mode['applied'],'first-load proof')
    save('queue',rows)
if __name__=='__main__':collect()
