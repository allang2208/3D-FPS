from data import *
import cv2,subprocess,imageio_ffmpeg as ff
from PIL import Image
report={}
for key in ('reload','reload_empty'):
    p=np.load(job/(key+'_read.npz'))['p'][::2]
    base,_=load_pose(work/'Single'/(key+'.npz'))
    a,_=load_pose(job/'Single'/(key+'.npz'))
    stats={}
    for ver,v in [('R1',base),('R2',p)]:
        js=joint_stats(v)
        h=I('hand_l');l=I('lowerarm_l')
        x=unit(pos(v[:,h])-pos(v[:,l]));u=v[:,h,:3,0]
        stats[ver]=dict(left_wrist_max=float(np.degrees(np.arccos(np.clip((x*u).sum(1),-1,1))).max()),
            left_index_MCP_step_deg=float(js['index_01_l'][1].max()),max_step_deg=max(float(row[1].max()) for row in js.values()))
    stats['max_readback_cm']=float(norm(pos(p[:,11:65])-pos(a[:,11:65])).max())
    stats['max_weapon_motion_change_cm']=float(norm(pos(p[:,[wp,mag,-1]])-pos(base[:,[wp,mag,-1]])).max())
    print(key,stats)
    report[key]=stats
images=[]
for stem,stamps in [('G18_R2_X13_Sync',[.72,2.83,6.69,10.08]),('G18_R2_Hands_Detail',[1.2,4.35,5.94,7.9])]:
    fn=job/(stem+'.mp4')
    cap=cv2.VideoCapture(str(fn))
    frames=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    print(stem,frames,cap.get(cv2.CAP_PROP_FPS))
    for j,stamp in enumerate(stamps):
        cap.set(cv2.CAP_PROP_POS_FRAMES,round(stamp*60))
        ok,a=cap.read()
        if not ok:raise RuntimeError(stem)
        if j in [0,1]:images.append(cv2.resize(a,(1040,441),interpolation=cv2.INTER_AREA))
    cap.release()
    subprocess.run([ff.get_ffmpeg_exe(),'-v','error','-xerror','-i',str(fn),'-map','0:a','-map','0:v','-f','null','-'],check=True)
cv2.imwrite(str(job/'contact.jpg'),np.vstack(images),[cv2.IMWRITE_JPEG_QUALITY,95])
(job/'measure.json').write_text(json.dumps(report,indent=2))
