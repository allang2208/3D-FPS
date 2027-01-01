"""V10 contact space and angular continuity from UE pose samples. Centimetres, degrees."""
import os
import hashlib
from pathlib import Path
import json
import numpy as np
from scipy.spatial.transform import Rotation

OUT=Path(os.environ.get("FPSGAME_ART_PRODUCTION","F:/FPSGAMEData/ArtProduction"))/"RootseerLord/V10Motion_20261230"


def geometry(kind, lod):
    with (OUT/f"{kind}{lod}.bin").open("rb") as f:
        nv,ni=np.fromfile(f,"<i4",2)
        size=10 if kind=="roots" else 3+2*int(np.fromfile(f,"<i4",1)[0])
        v=np.fromfile(f,"<f4",nv*size).reshape(nv,size).astype(float)
        tri=np.fromfile(f,"<u4",ni).reshape(-1,3)
        assert not f.read(1) and tri.max()<len(v)
    if kind=="body":
        weights=v[:,3+(size-3)//2:]
        weights/=weights.sum(axis=1,keepdims=True)
    return v,tri


def smooth(t):
    t=np.clip(t,0,1)
    return t*t*(3-2*t)


class Samples:
    def __init__(self,label):
        data=json.loads((OUT/(label+".json")).read_text(encoding="utf-8"))
        self.meta=data["meta"]
        self.rows=data["rows"]
        self.bones=self.meta["bones"]
        self.mat=np.fromfile(OUT/(label+".skin"),"<f4").reshape(len(self.rows),len(self.bones),4,4).astype(float)
        self.legacy=self.meta["reference"]
        self.action=np.array([r["action"] for r in self.rows])
        self.growth=self.data("growth")
        self.mid=self.data("mid")[:,:3]
        self.origin=self.data("ground")
        self.rot=self.mat[:,self.bones.index("trunk_mid"),:3,:3].transpose(0,2,1)
        # V10 mesh mounting is -90 degrees. Subtract the aim twist about world up.
        self.relative=Rotation.from_matrix(self.rot@Rotation.from_euler("z",90,degrees=True).as_matrix())
        q=self.relative.as_quat()
        q[:,:2]=0
        self.heading=Rotation.from_quat(q)
        self.swing=self.relative*self.heading.inv()
        self.lean=self.swing.as_matrix()
        self.angle=np.degrees(self.swing.magnitude())
        self.step=np.r_[0,np.degrees((self.heading[:-1].inv()*self.heading[1:]).magnitude())]
        self.wrap=np.r_[False,np.abs(np.diff(self.data("target")))>180]
        self.settled=self.growth>=.995
        self.upper=self.data("upper")

    def data(self,key):
        return np.asarray([r[key] for r in self.rows])

    def roots(self,p,i):
        if self.legacy:
            rel=p-[18.7,4.9,74.5]
            z=rel[:,2]
            phi=smooth((z-56)/112)*self.rows[i]["torque"]
            r=p.copy()
            r[:,:2]+=rel[:,:2]*(np.cos(phi)-1)[:,None]+rel[:,1::-1]*[-1,1]*np.sin(phi)[:,None]
            m=smooth((z-44)/124)**1.55*(1+.14*smooth((z-140)/48))
            return r+self.origin[i]+m[:,None]*self.rows[i]["jitter"]
        w=np.asarray(self.rows[i]["wpo"])
        return p+self.origin[i]+smooth((p[:,2]-88)/66)[:,None]*(p@w[1:]+w[0])

    def skin(self,body,i):
        n=(body.shape[1]-3)//2
        points=np.zeros((len(body),3))
        for k in range(n):
            ids=body[:,3+k].astype(int)
            w=body[:,3+n+k]
            m=self.mat[i,ids]
            points+=w[:,None]*(np.einsum('ij,ijk->ik',body[:,:3],m[:,:3,:3])+m[:,3,:3])
        return points

    def hanging(self,world,i):
        if "inverse" not in self.rows[i]:
            return world
        coef=np.asarray(self.rows[i]["inverse"])
        p=world-self.rows[i]["body_origin"]+coef[4]
        undo=(p-coef[0])@coef[1:4]-coef[0]
        h=np.einsum("ij,j->i",p+undo,coef[5])
        return world+(1-smooth((h-88)/66))[:,None]*undo


def metrics(label,seat,patch):
    d=Samples(label)
    expected=np.einsum("nij,kj->nki",d.lean,patch-seat)+d.mid[:,None,:]
    current=np.array([d.roots(patch,i) for i in range(len(d.rows))])
    gap=np.linalg.norm(current-expected,axis=2).max(1)
    shift=np.linalg.norm(d.mid-seat,axis=1)
    # A shared physical point on both sides must be mapped to the same place.
    # This tests the motion field, not the visibility of individual triangle contacts.
    fan,_=geometry("roots",0)
    probes=fan[(fan[:,2]>48)&(fan[:,2]<155)&(np.linalg.norm(fan[:,:2],axis=1)<58),:3][::9]
    def residual(i):
        full=(probes-seat)@d.lean[i].T+d.mid[i]
        return float(np.linalg.norm(d.hanging(full,i)-d.roots(probes,i),axis=1).max())
    difference=np.array([residual(i) for i in range(len(d.rows))])
    eye=d.data("eye")[:,:3]
    eye_move=np.r_[0,np.linalg.norm(np.diff(eye,axis=0),axis=1)]
    ground=np.linalg.norm(d.data("root")[:,:3]-d.data("root")[0,:3],axis=1)
    idx=d.bones.index("trunk_mid")
    lower=[i for i,n in enumerate(d.bones) if n.startswith("root_")]
    relative=d.mat[:,lower] @ np.linalg.inv(d.mat[:,idx])[:,None,:,:]
    stable=relative[d.action!="plant"]
    result={"frames":len(d.rows),"fps":d.meta["fps"],"wraps":int(d.wrap.sum()),
            "max_heading_step":float(d.step.max()),"max_wrap_step":float(d.step[d.wrap].max()),
            "max_anchor_shift_cm":float(shift[d.action!="plant"].max()),"max_root_motion_cm":float(ground.max()),
            "max_clasp_residual_cm":float(gap[d.settled].max()),
            "low_samples":len(probes),"max_common_point_error_cm":float(difference[d.settled].max()),
            "max_plant_follow_error_cm":float(difference[(d.action=="plant") & (d.growth>.02)].max()),
            "max_relative_chain_translation_cm":float(np.linalg.norm(stable[:,:,3,:3]-stable[0,:,3,:3],axis=-1).max()),
            "max_relative_chain_linear_diff":float(np.abs(stable[:,:,:3,:3]-stable[0,:,:3,:3]).max()),
            "actions":{}}
    for key in dict.fromkeys(d.action):
        mask=d.action==key
        sel=mask & (d.growth>.4)
        result["actions"][str(key)]={"frames":int(mask.sum()),"max_step_deg":float(d.step[mask].max()),
            "max_swing_deg":float(d.angle[mask].max()),"anchor_shift_cm":float(shift[mask].max()),
            "max_eye_step_cm":float(eye_move[mask].max()),"clasp_residual_cm":float(gap[sel].max()),
            "common_point_error_cm":float(difference[sel].max())}
    print(label,{k:round(v,6) for k,v in result.items() if k!="actions"})
    return result


if __name__=="__main__":
    data=Samples("anchored")
    seat=np.median(data.mid[data.settled],axis=0)
    v,_=geometry("roots",0)
    tips=v[(v[:,2]>=150)&(v[:,2]<=177),:3]
    patch=np.vstack([seat]+[tips[np.argmin(np.linalg.norm(tips-seat-axis,axis=1))]
                            for axis in ([20,0,0],[-20,0,0],[0,20,0],[0,-20,0])])
    print("pivot + contact samples",patch)
    results={k:metrics(k,seat,patch) for k in ("reference","anchored","slow","fast")}
    (OUT/"metrics.json").write_text(json.dumps(dict(contacts=patch.tolist(),tracks=results),indent=2),encoding="utf8")
    base=json.loads((OUT/"base_assets.json").read_text(encoding="utf-8-sig"))
    files={}
    for item in base:
        file=Path(item["Path"])
        files[file.name]=hashlib.sha256(file.read_bytes()).hexdigest().lower()==item["Hash"].lower()
    (OUT/"asset_preservation.json").write_text(json.dumps(files,indent=2),encoding="utf8")
    print("Unchanged V10 packages",sum(files.values()),"/",len(files))
