"""R10 projection. Keep the R9 shell cut, visible embroidery and three authored levels."""
import runpy,sys
from pathlib import Path
kit=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(kit/'Contour'),str(kit/'Atelier'),str(kit/'Shell'),str(kit/'Nacre'),str(kit/'Tide')]
from cage import *
from panels import refine,face
config=json.loads((a/sys.argv[1]).read_bytes())
if globals().get('prepared_cut'):
    low=dict(np.load(a/'tailored.npz'))
else:
    low=dict(original)
    high=dict(np.load(prior/'Author/high.npz'))
    for key in ('Coat','Tunic'):
        base=surface(key)
        p,w=controls(base,key,config)
        active=base[0][:,:,2]<107.35
        low[key+'_w'][active]=pack(w[active])
        delta=p-base[0]
        low[key]=original[key]+delta
        high[key]=(high[key]+refine(delta,high[key].shape,key=='Tunic')).astype('f')
    np.savez_compressed(a/'tailored.npz',**low)
    np.savez_compressed(a/'high.npz',**high)
import wrap,finish
if 'carry' in config:
    finish.pack_binding=lambda:finish.mix(finish.solid('pelvis'),finish.solid('thigh_l'),config['carry'])
wrap.hip_stand=config.get('hip_stand',.13)
def hang(M):
    # The backing and the lamellae use one continuous bend field in the hip area.
    # Below the bag buckle the leather belongs to the bag; blend the strap contacts up toward the waist.
    for i,(p,w,uv,f,slot,name) in enumerate(M.parts):
        if name=='Riding_yoke' and config.get('yoke8'):
            from yoke import patch
            bind,complete=patch(M.body)
            if not np.allclose(bind,p,atol=.0001):raise RuntimeError('Gusset order')
            M.parts[i]=p,complete,uv,f,slot,name
            continue
        if config.get('sync_cuff',False) and (name.startswith('Leg_') or p[:,2].max()<41.):
            # In the boot overlap use the same calf transform on both sides of the rolled seam.
            # Above and below this interval the native corrective weights remain active.
            transfer=ease((p[:,2]-22.1)/4.6)*ease((43.5-p[:,2])/5.1)
            if np.any(transfer):
                ids=np.flatnonzero(transfer>0.)
                adjusted=np.array(w,copy=True)
                for j in ids:
                    full=M.solid('calf_'+('l' if p[j,0]>0 else 'r'))
                    adjusted[j,:6]=finish.mix(w[j],full,transfer[j])
                    adjusted[j,6:]=0.
                M.parts[i]=p,adjusted,uv,f,slot,name
            continue
        if name=='Coat_fold':
            # Skive the narrow return over the posterior knee and let its inner
            # edge follow the adjacent sewn row. Preserve the visible lip.
            pp=p.reshape(4,-1,3);ww=w.reshape(4,-1,w.shape[1],2)
            factor=ease((63.-pp[0,:,2])/9.)*ease((-pp[0,:,1]-3.)/6.)
            target=np.flatnonzero(factor>0.)
            for j in target:
                column=np.argmin(np.linalg.norm(low['Coat'][-1]-pp[0,j],axis=1))
                top=low['Coat'][-2,column]
                d=factor[j]
                pp[3,j]=(1-d)*pp[3,j]+d*(pp[2,j]+.248*(top-pp[0,j]))
                neighbor=unpack(low['Coat_w'][-2,column])
                blend=.248*d
                ww[3,j]=pack((1-blend)*unpack(ww[3,j])+blend*neighbor,w.shape[1])
            continue
        hip=name.startswith(('Scale_skirt_','Scale_haunch_','Scale_ring_','Cuirass_indigo'))
        belt=name.startswith(('Waist','Rolled_hide_edge','Belt_keeper'))
        strap=name in ('Strap_front','Strap_back','Sling_thread')
        if not hip and not strap and not belt:continue
        W=unpack(w)
        x,y,z=p.T
        fit=joint(W,x,y,z,config)
        if strap:
            factor=ease((z-94.45)/5.2)*ease((108.-z)/5.5)
        else:
            factor=np.full(len(z),config.get('conform',.976))
        active=(factor>0.)&(z<107.35)
        new=np.array(w,copy=True)
        if active.any():
            values=W+(fit-W)*factor[:,None]
            new[active]=pack(values[active],w.shape[1])
        M.parts[i]=p,new,uv,f,slot,name
hooks=dict(stride_bind=hang,bag_size=config.get('case_scale',1.),bag_clearance=np.asarray(config.get('bag_xyz',np.array([.79,.61,0.])*config['shift'])),
           strap_clearance=config.get('strap',.51),bag_angle=config.get('yaw',0.))
runpy.run_path(str(kit/'Tide/build.py'),init_globals=dict(stride_hooks=hooks))
(a/'binding.json').write_text(json.dumps(config,indent=2))
