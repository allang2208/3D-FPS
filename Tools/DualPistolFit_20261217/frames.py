from render import *
def frame_set():
    st=Stage(1440,810,1.26)
    play=Playback(json.load(open(studio/'Timeline.json',encoding='utf8'))[0])
    for f in [100,101,177,786,787,790,473,84,792]:
        im=st.draw(play,f)
        Image.fromarray(im).save(job/('frame%d.jpg'%f),quality=96)
if __name__=='__main__':frame_set()
