"""Closed chain hand IK. Rotate each fitted fist about its handle, then solve
the elbow swivel on the two-bone circle. No sliding of the grasp along the grip."""
import numpy as np
from scipy.ndimage import gaussian_filter1d
from motion import *
def vecangle(u,v):
    return np.arccos(np.clip(np.sum(unit(u)*unit(v),axis=-1),-1.,1.))
def cross(a,b):return np.cross(a,b)
def dot(a,b):return np.sum(a*b,axis=-1,keepdims=True)
def rotate(axis,angle):
    return R.from_rotvec(unit(axis)*np.radians(angle)).as_matrix()
def perp(v,axis):return v-axis*dot(v,axis)
def rolls(s,g,lever,shoulder,grasp,bones,initial_pole,prior=0,angles=None):
    k='_l' if s==1 else '_r'
    h=bones['hand'+k][1]
    ua=bones['lowerarm'+k][1]-bones['upperarm'+k][1]
    fa=h-bones['lowerarm'+k][1]
    a=np.linalg.norm(ua);b=np.linalg.norm(fa)
    if angles is None:angles=np.arange(-100.,101.,1.)
    theta=np.asarray(angles).reshape(-1,1)
    radius=h-grasp
    start=lever@frame(shaft(s),V(1,0,0))@frame(glove_axis(s,k),V(1,0,0)).T
    hand=rotate(lever@shaft(s),theta)@start
    wrist=g+hand@radius
    axis=unit(wrist-shoulder)
    dist=np.linalg.norm(wrist-shoulder,axis=1,keepdims=True)
    along=(a*a-b*b+dist**2)/(2*dist)
    centre=shoulder+axis*along
    height=np.sqrt(np.maximum(.00001,a*a-along*along))
    neutral_pole=unit(perp(initial_pole,axis))
    # Combined forearm and metacarpal direction. Bias away from the torso.
    palm=unit(bones['hand'+k][2]-h)
    expected=hand@unit(unit(fa)*.64+palm*.36)
    best=perp(-expected,axis)
    joint=unit(best+.42*neutral_pole)
    elbow=centre+height*joint
    fore=unit(wrist-elbow)
    bend=vecangle(hand@fa,fore)
    cost=(bend**2+.42*vecangle(hand@palm,fore)**2+.19*np.sum((joint-neutral_pole)**2,axis=1)
          +.000042*(theta[:,0]-prior)**2+.18*np.maximum(0,dist[:,0]-a-b+1.4)**2
          +.018*np.maximum(0,-4.-s*(elbow[:,0]-shoulder[0]))**2)
    return cost,elbow,wrist,hand,np.rad2deg(bend),dist[:,0]
