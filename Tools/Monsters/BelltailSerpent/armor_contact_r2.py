"""Read the skin and animation samples used by Belltail V3/V4. No editing of model, UVs or motion."""
import argparse
from pathlib import Path
import json
import numpy as np
from scipy import sparse
from PIL import Image

BATCH='Armor_R2_20261229'
PARTS=['coils','belly','links','hammer']
KINDS={'Walk':'Slither','Crawl':'Slither','Rush':'Slither','Awake':'Awaken','Bite':'FangBite',
 'Sweep':'TailHammerSweep','Brake':'SlitherToIdle','Start':'IdleToSlither','Lunge':'CoilLunge',
 'Slam':'TailSlamDoubleBite','Whip':'BellStrike_Whip','Gather':'IdleToResonanceCharge',
 'Release':'ResonanceChargeToIdle','Resonate':'ResonanceCharge','Shriek':'SonicShriek',
 'Push':'Pushback','Expose':'Stun_WeakpointOpen','Hurt':'HitReact','Death':'Death','Idle':'Idle',
 'TailDrum':'TailDrum','Stun':'Stun','StunIn':'IdleToStun','Recover':'StunToIdle'}


def weighted_skin(root):
    data=np.load(root/'Motion_V3_20261224/Samples/geometry.npz')
    v,tri,uv=data['v'],data['tri'].astype(int),data['uv']
    ids,w=data['ids'].astype(int),data['w']
    label=ids[np.arange(len(v)),w.argmax(1)]
    base=np.c_[v,np.ones(len(v))].astype('f')
    rows=np.broadcast_to(np.arange(len(v))[:,None,None],(len(v),4,4))
    cols=ids[:,:,None]*4+np.arange(4)[None,None,:]
    mat=sparse.csr_matrix(((base[:,None,:]*w[:,:,None]).astype('f').ravel(),
                           (rows.ravel(),cols.ravel())),shape=(len(v),4*len(data['bones'])))
    mat.eliminate_zeros()
    face=v[tri]
    area=np.linalg.norm(np.cross(face[:,1]-face[:,0],face[:,2]-face[:,0]),axis=-1)/2
    # Use triangle area instead of vertex counts: the edge of a spike has many tiny triangles.
    weights=np.bincount(tri.ravel(),np.repeat(area/3,3),minlength=len(v))
    tex=np.asarray(Image.open(root/'Textures/T_BelltailSerpent_Raw_2_texture_0_metallic_roughness.png'))
    h,width=tex.shape[:2]
    samples=tex[((1-uv[:,:,1])*h).astype(int)%h,(uv[:,:,0]*width).astype(int)%width]
    metal=np.bincount(tri.ravel(),(samples[:,:,2]*area[:,None]/(3*255.)).ravel(),minlength=len(v))/np.maximum(1e-8,weights)
    # Segment boundaries come from SK_BelltailSerpent. The head, tongue and neck are not belly plates.
    masks=[(label>=1)&(label<=7),(label>=14)&(label<=23),(label>=24)&(label<=33),label>=34]
    return mat,weights,metal,masks,base.shape[0],len(data['bones'])


def times(move,frame):
    if move=='Sweep':return frame/(60.*1.22)
    if move in ('Crawl','Rush'):return frame/108*416/(205 if move=='Crawl' else 420)
    if move=='Brake':return frame/(60.*1.65)
    mark,rate={'Bite':(36,1.36),'Lunge':(61,1.35),'Slam':(166,1.28)}.get(move,(0,1.))
    return (np.minimum(frame,mark)+np.maximum(frame-mark,0)/rate)/60.


def bake(root):
    original=root/'Motion_V3_20261224/Samples'
    mat,mass,metal,masks,n,b=weighted_skin(root)
    print('LOD0',n,'skeleton',b,flush=True)
    # Flat flagstone plane at Z=0 in the artist rig. 3.5 cm tapers away from the
    # support layer, so adjacent plate bevels move from scraping to silent gradually.
    curves={}
    report=dict(vertices=n,bones=b,metal_channel='MR.B',sampling='60fps skinned vertices, area weighted; Z 0-3.5cm falloff',zones=PARTS,clips={})
    for move,clip in KINDS.items():
        if move=='Walk':continue
        path=original
        if move in ['Slam','TailDrum']:
            letter='D' if move=='Slam' else 'I'
            path=root/f'Motion_V4_{letter}_20261224/Samples'
        raw=np.load(path/('A_Belltail_'+clip+'.npz'))
        pose=raw['mat'].astype('f')
        frames=np.arange(len(pose))
        sec=times(move,frames)
        # Motion is in-place. A slither cycle travels 416 cm forward (-Y).
        # Preview lunges assume a clear, straight line. Actual distance varies with AI target and obstacles.
        translation=np.zeros(len(sec))
        if move in ['Crawl','Rush']:
            translation=-416.*frames/108
        if move in ['Lunge','Sweep']:
            begin,end,distance=(21,42,210.) if move=='Lunge' else (26,37,40.)
            alpha=np.clip((frames-begin)/(end-begin),0.,1.)
            translation=-distance*alpha*alpha*(3-2*alpha)
        zone=[]
        for mask in masks:
            a=mass[mask]
            sub=mat[mask]
            metal_fraction=metal[mask]
            data=[]
            for j,an in enumerate(pose):
                xyz=sub@an.transpose(0,2,1).reshape(-1,3)
                xyz[:,1]+=translation[j]
                if j:
                    vel=(xyz[:,:2]-prev[:,:2])/(sec[j]-sec[j-1])
                    dx=np.abs(vel[:,0]);dy=np.abs(vel[:,1])
                    speed=np.hypot(dx,dy)
                else:
                    speed=dx=dy=np.zeros(len(xyz))
                prev=xyz
                z=xyz[:,2]
                load=a*np.clip(1.-z/3.50,0.,1.)**1.4
                amt=load.sum()
                normal=load/max(1e-6,amt)
                data.append([z.min(),amt,np.sum(speed*normal),np.sum(dx*normal),np.sum(dy*normal),
                             np.sum(normal*metal_fraction),np.mean(speed)])
            vals=np.array(data)
            vals[0,2:5]=vals[1,2:5]
            vals[0,6]=vals[1,6]
            zone.append(vals)
        z=np.stack(zone,axis=1)
        curves[move]=z
        curves[move+'_t']=sec
        info=dict(clip=(path/('A_Belltail_'+clip+'.npz')).relative_to(root).as_posix(),
                  duration=round(float(sec[-1]),5),advance_cm=round(float(-translation[-1]),2),
                  near_frames_pct=np.round(np.mean(z[:,:,0]<3.5,axis=0)*100,1).tolist(),
                  clearance_min_max_cm=np.round(np.stack([z[:,:,0].min(0),z[:,:,0].max(0)],axis=1),2).tolist(),
                  median_load_cm2=np.round(np.median(z[:,:,1],axis=0),1).tolist(),
                  surface_metallic=np.round(np.sum(z[:,:,1]*z[:,:,5],axis=0)/np.maximum(1e-7,z[:,:,1].sum(0)),2).tolist(),
                  belly_speed_cm_s=np.round(np.percentile(z[:,1,2],[10,50,90]),1).tolist())
        report['clips'][move]=info
        if move in ['Idle','Crawl','Rush','Lunge','Sweep','TailDrum','Slam','Whip','Brake','Death']:
            print(move,'near %',info['near_frames_pct'],'gap cm',info['clearance_min_max_cm'],
                  'belly v',info['belly_speed_cm_s'],'MR.B',info['surface_metallic'],flush=True)
    out=root/'Audio'/BATCH
    out.mkdir(exist_ok=True,parents=True)
    report['columns']=['minimum Z','weighted area','speed','abs lateral speed','abs axial speed','MR.B','segment speed']
    np.savez_compressed(out/'armor_motion.npz',**curves)
    (out/'armor_motion.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--data-root',type=Path,required=True)
    bake(parser.parse_args().data_root.resolve()/'ArtProduction/SourceAssets/Monsters/BelltailSerpent')
