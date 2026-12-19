from films9 import *
from setup9 import w7
frames=np.load(w7/'idle/evaluated.npy','r')
poses=np.load(w7/'idle/motion.npz')['m']
stage=ReviewStage(1920,1080,1.3,90.)
enc=Encoder('idle_Clean',1920,1080)
for i in range(0,len(frames),3):
    enc.send(stage.draw(frames[i],poses[i]))
enc.end()
