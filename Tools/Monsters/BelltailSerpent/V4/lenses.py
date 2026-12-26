"""The eye follows the player's dodges. The side dolly keeps the passes in profile."""
import numpy as np
from scipy.ndimage import gaussian_filter1d,maximum_filter1d
from choreography import beat, key


def unit(v):
    return v/np.maximum(1.e-6,np.linalg.norm(v,axis=-1,keepdims=True))


def filtered(v,n):
    return gaussian_filter1d(v,n,axis=0,mode="nearest")


def axes(direction):
    forward = unit(direction)
    right = unit(np.cross(forward,[0,0,1]))
    return np.stack([right,np.cross(right,forward),-forward],axis=-1)


def cameras(data,fast=False,double=False):
    centers = data["stations"]
    f = np.arange(len(centers))
    # Camera remains at the moving observer's eyes. Small dips only on dodges.
    duck = (beat(f,290,307,313,339)+beat(f,494,509,516,543)+beat(f,605,621,625,653))
    t = f-960
    duck += beat(t,69,86,90,107)+beat(t,152,174,182,202)+beat(t,210,226,232,259)
    duck += beat(t,388,405,411,439)
    duck += beat(t,666,689,693,720) if double else beat(t,596,618,627,655)
    eye = np.c_[data["player"],154-21*duck+1.7*np.sin(f*.16)]
    interest = .42*data["nose"]+.4*centers[:,9]+.18*centers[:,6]
    tail = key(f,564,0,584,.16,602,.25,615,.47,622,.52,632,.38,654,.23,676,0)
    if fast:
        tail = key(f,564,0,584,.16,594,.32,601,.55,605,.69,609,.63,617,.53,632,.32,662,0)
    tail += (key(t,512,0,544,.12,566,.4,594,.54,610,.52,620,.39,627,.1,636,0)
             if double else key(t,512,0,544,.12,566,.4,594,.54,610,.57,621,.46,633,.17,651,0))
    interest = interest*(1-tail[:,None])+tail[:,None]*data["hammer"]
    # Let the head move across the frame on a miss, then turn to reacquire it.
    torso = beat(f,278,300,327,352)+beat(f,481,504,524,556)
    torso += .4*beat(t,145,164,232,263)+.44*beat(t,365,392,414,447)
    glance = interest*(1-.42*torso[:,None])+centers[:,3]*(.42*torso[:,None])
    aim = glance-eye
    yaw = np.unwrap(np.arctan2(aim[:,1],aim[:,0]))
    yaw = filtered(yaw,6)
    pitch = filtered(np.arctan2(aim[:,2],np.linalg.norm(aim[:,:2],axis=1)),6)
    pitch = pitch*.82-.046
    if fast:
        pitch -= .093*beat(f,593,606,633,655)
    pitch += .11*beat(t,540,581,604,623)
    pitch -= .15*beat(t,609,621,623,635) if double else .19*beat(t,609,621,631,653)
    look = np.c_[np.cos(yaw)*np.cos(pitch),np.sin(yaw)*np.cos(pitch),np.sin(pitch)]
    # One fixed focal length, moving boom. Bound all rings, jaws and player.
    az = np.deg2rad(key(f,0,14,115,28,194,38,258,20,315,1,395,19,504,-19,
                        566,-43,616,-63,702,-68,833,-57,960,-49))
    el = np.deg2rad(key(f,0,24,205,29,331,33,399,42,518,34,612,39,760,28,960,23))
    az += np.deg2rad(key(t,0,0,145,-19,232,-14,312,10,410,62,517,89,620,97,723,109,840,88))
    el += np.deg2rad(key(t,0,0,126,5,245,8,350,30,415,18,500,8,579,-6,636,2,705,10,840,3))
    arm = np.c_[np.cos(az)*np.cos(el),np.sin(az)*np.cos(el),np.sin(el)]
    view = axes(-arm)
    field = np.concatenate([centers,data["nose"][:,None],data["hammer"][:,None],
                             eye[:,None],np.c_[data["player"],0*f][:,None]],axis=1)
    local = field@view
    pivot = filtered(((local.min(1)+local.max(1))*.5)[:,None]@view.transpose(0,2,1),12)[:,0]
    local = (field-pivot[:,None])@view
    ext = np.maximum((abs(local[:,:,0])+78)/.9,(abs(local[:,:,1])+78)*16/9/.86)
    distance = (local[:,:,2]+ext/np.tan(np.radians(20))).max(1)
    distance = filtered(maximum_filter1d(np.maximum(distance,1220),size=35),24)
    return dict(eye=eye,eye_cam=axes(look),eye_fov=92.,
                side=pivot+distance[:,None]*arm,side_cam=view,side_fov=40.)
