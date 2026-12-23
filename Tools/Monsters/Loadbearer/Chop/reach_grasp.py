"""Small axial slide into an oblique power grip, seated between the two collars."""
import json
import numpy as np

def extend(base,root,spin,pose,solve,S,H,C,rest,Rotation):
    swap=np.load(base/'turn.npz')
    old=swap['digits'][-1,:,:3,:3].copy()
    # Undo accumulated phalanx rotations to recover the local hinge parameters.
    for j in (2,1):old[j::3]=old[j-1::3].transpose(0,2,1)@old[j::3]
    src=Rotation.from_matrix(old).as_euler('xyz',degrees=True)
    origin=swap['centers'][-1];start=swap['matrices'][-1]
    previous=np.r_[origin,src.ravel()]
    centers=[origin];axes=[start];digits=[swap['digits'][-1]]
    for j in range(1,19):
        x=j/18.
        blend=x*x*(3.-2.*x)
        tilt=spin(np.cross(S,H),np.deg2rad(20.*blend))
        local=tilt@start
        shaft=local@rest[:,1]
        # Rotate around the grip, not the mesh origin. Choke -5cm, pinky remains above the butt.
        target=origin+(C-origin)*blend+shaft*5.*blend
        guess=previous.copy()
        guess[:3]=previous[:3]+(target-previous[:3])*.72
        r=solve(guess,target,shaft,src,0.,previous)
        centers.append(r[:3]);axes.append(local);digits.append(pose(r[3:]))
        previous=r
    np.savez(base/'long_grip.npz',centers=np.stack(centers),matrices=np.stack(axes),digits=np.stack(digits))
    (root/'Receipts/reach_grip.json').write_text(json.dumps(dict(
        start=origin.tolist(),end=centers[-1].tolist(),shaft=shaft.tolist(),
        longitudinal_cm=float((C-centers[-1])@shaft),tilt_deg=20.),indent=2))
    print('Power grip',centers[-1],shaft,flush=True)
