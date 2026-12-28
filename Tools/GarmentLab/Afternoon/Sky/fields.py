"""Tileable material coefficients for the face. Linear RGB, no colour transforms."""
from pathlib import Path
import os
from PIL import Image
import numpy as np
from scipy.ndimage import map_coordinates
root=Path(os.environ['DN_WORK'])
rng=np.random.default_rng(3729)
N=512
y,x=np.mgrid[0:N,0:N]/N
def sample(u,v,n,m):
    return map_coordinates(rng.normal(size=(m,n)),[v*m,u*n],mode='grid-wrap',order=3)
def norm(q):
    return np.clip(.5+.185*(q-q.mean())/q.std(),0,1)
warp=sample(x,y,6,5)
u=x+.032*warp;v=y+.021*sample(x,y,5,6)
cloud=norm(sum(.58**j*sample(u,v,4<<j,6<<j) for j in range(7)))
flow=norm(sum(.54**j*sample(x,y,9<<j,5<<j) for j in range(6)))
chop=norm(sum(.55**j*sample(x,y,6<<j,28<<j) for j in range(5)))
data=np.stack([cloud,flow,chop],axis=-1)
Image.fromarray(np.rint(data*255).astype(np.uint8)).save(root/'Game/WeatherField.png')
