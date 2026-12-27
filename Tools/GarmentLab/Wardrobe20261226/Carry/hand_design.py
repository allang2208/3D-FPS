"""Re-cut the native web ribbons at real longitudinal stations, preserving UVs, four corner radii,
skin weights and the painted motion field. Dimensions in cm in the wearer's spine reference frame."""
from hand_base import *
from close_contact import section,env
import numpy as np,metrics as mm,struct,functools
from surface import poses,lbs,weights,sample,raster,fill,STEP
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
phase=['rest','Rifle.Idle','Crouch.Idle']
specs=read(hand/'jobs.json')
contacts=contact_map('Close27')
def curves(a):
    v=a['v'];t=a['t']
    edges=coo_matrix((np.ones(len(t)*3),(t.ravel(),np.roll(t,1,1).ravel())),shape=(len(v),len(v)))
    nc,c=connected_components(edges,directed=False);ret={}
    for i in range(nc):
        ids=np.where(c==i)[0]
        if len(ids)<100:continue
        uv=a['tex'][ids];order=np.lexsort((uv[:,0],uv[:,1]))
        rails=ids[order].reshape(-1,13)
        assert np.all(a['tex'][rails][:,:,1]==a['tex'][rails[:,0],1][:,None])
        assert np.array_equal(v[rails[:,0]],v[rails[:,-1]])
        n=len(rails)
        if n>130:name='sling'
        elif n==129:name='waist'
        elif n>=100:name='L' if np.mean(v[ids,0])<0 else 'R'
        elif n==33:name='chest'
        else:name='lockL'if v[ids,0].mean()<0 else 'lockR'
        assert name not in ret
        ret[name]=rails
    return ret
def inputs(k):
    r=specs[k];sex=r['sex']
    b,a=mm.unpack(k,True)
    assert np.fromfile(cache/'Masks'/(k+'.rgba'),'u1').size==len(a['v'])*4
    mask=np.fromfile(cache/'Masks'/(k+'.rgba'),'u1').reshape(-1,4)[:,2].astype(float)/255
    q=contacts[sex,r['item'],r['shirt']]
    return r,b,a,mask,q
def pose_fields(r,b,a,mask,q):
    sex=r['sex'];f=np.asarray(q['current_and_previous_wpo'])
    result=[]
    for pose in phase:
        field=env(sex,r['group'],pose)
        if pose=='rest':v=a['v'].astype(float)
        else:
            delta,hip,sp=poses(sex,pose)
            v=lbs(a['v'],weights(a),np.array([np.linalg.inv(sp)@delta.get(x['name'],np.eye(4)) for x in b]))
        v+=((v-f[:3])@f[3:12].reshape(3,3).T+f[12:15])*mask[:,None]
        off=7 if sex=='Kaitlin'else 0
        fixed=(mask<.08)&(v[:,2]>100.-off)&(v[:,2]<152.-off)
        crown=(v[:,2]>133.-off)&(abs(v[:,1])<10.5)&(abs(v[:,0])>5.)&(abs(v[:,0])<16.)
        rad=sample(field['radial'],v);h=raster(fill(field['top']),(v[:,0]+22)/STEP,(v[:,1]+18)/STEP)
        gap=np.where(rad>2.,np.linalg.norm(v[:,:2],axis=1)-rad,-100.)
        g=np.where(fixed&~crown&(rad>2),gap,np.inf)
        top=np.where(fixed&crown&(h>113.-off),np.maximum(v[:,2]-h,gap),np.inf)
        result.append((v,g,top))
    return result
def investigate():
    for k,r in specs.items():
        if r['kind']!='web':continue
        r,b,a,mask,q=inputs(k);panels=curves(a)
        posed=pose_fields(r,b,a,mask,q)
        desc={}
        for label,grid in panels.items():
            xy=a['v'][grid].mean(1)
            low=np.min([np.minimum(g,h)[grid].min(1)for v,g,h in posed],axis=0)
            risky=np.where(low<-.2)[0]
            if len(risky):desc[label]=(len(grid),int(xy[:,2].argmax()),int(risky.min()),int(risky.max()),int(low.argmin()),round(float(low.min()),2))
        print(r['name'][7:],desc)
if __name__=='__main__':investigate()
