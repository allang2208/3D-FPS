from rig import *
from render import Stage,Playback,Image,cv2
def build():
    st=Stage(1280,720,1.2)
    for j,c in enumerate(json.loads((studio/'Timeline.json').read_text(encoding='utf8'))[:2]):
        play=Playback(c)
        for i,f in enumerate([68,129,242,298] if j==0 else [68,129]):
            if j and 'both' not in sys.argv:continue
            row=[]
            for r in [18,22,24,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,45]:
                img=st.draw(play,f+r)
                if r in (27,31,33,35,39):Image.fromarray(img).save(job/f'key_{j}_{i}_{r}.jpg',quality=95)
                view=cv2.resize(img,(416,234),interpolation=cv2.INTER_AREA)
                cv2.putText(view,str(r),(12,25),0,.53,(251,213,145),1,cv2.LINE_AA);row.append(view)
            Image.fromarray(np.vstack([np.hstack(row[q:q+4]) for q in range(0,len(row),4)])).save(job/f'S{j}_{i}.jpg',quality=94)
            print(j,i,flush=True)
if __name__=='__main__':build()
