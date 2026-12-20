from registration import *
from pathlib import Path
def main():
    key='lmg201_0'
    positions=batch/'mounts.json'
    all_m=json.loads(positions.read_text())
    data=all_m[key]
    if data.get('lower'):return
    z=np.load(tmp/(key+'_shape.npz'));v,f=z['v'],z['t']
    R=np.array(data['turn']);a=np.array(data['anchor'])
    h=-((v-a)@R)[:,2]
    ratio=np.clip((h-4.5)/11.,0.,1.)
    extend=12.0*ratio*ratio*(3.-2.*ratio)
    v=v-extend[:,None]*R[:,2]
    job=json.loads((batch/'mesh_jobs.json').read_text())[key]
    native=(v-job['t'])@np.linalg.inv(job['M']).T
    file=batch/'Source'/(key+'.xyz')
    if (batch/'Release'/(key+'.json')).exists():raise RuntimeError('Already authoring')
    (native*.1).astype('f').tofile(file)
    data['lower']=12.
    data['anchor']=(a-12.*R[:,2]).tolist()
    save(positions,all_m)
    np.savez(tmp/(key+'_shape.npz'),v=v,t=f)
    np.save(tmp/(key+'_route.npy'),np.load(tmp/'akm_0_route.npy'))
if __name__=='__main__':main()
