from rig import *
from render import Stage,Playback,cv2,Image
def cast(c):
    return Playback(dict(c,guns='RL',name='V5_'+c['name'])),Playback(c)
def build():
    st=Stage(928,522,1.36)
    for j,c in enumerate(json.loads((studio/'Timeline.json').read_text(encoding='utf8'))):
        if j not in (0,2):continue
        v5,r3=cast(c)
        for start,side,k in c['events']:
            tiles=[]
            for t in [0,10,16,21,24,27,32,41,46,50,53,56,59,63,67,70,74,80,84,90]:
                i=start+t;a=st.draw(v5,i);b=st.draw(r3,i)
                if t in [0,21,56,67,74,80]:Image.fromarray(np.hstack([a,b])).save(job/(f'pair{j}_{side}_{t}.jpg'),quality=95)
                view=cv2.resize(np.hstack([a,b]),(616,173),interpolation=cv2.INTER_AREA)
                cv2.putText(view,str(t),(8,20),0,.44,(250,189,124),1,cv2.LINE_AA);tiles.append(view)
            chunks=[np.hstack(tiles[i:i+2]) for i in range(0,len(tiles),2)]
            Image.fromarray(np.vstack(chunks)).save(job/f'take{j}_{side}.jpg',quality=94)
            print('Scene',j,side,flush=True)
if __name__=='__main__':build()
