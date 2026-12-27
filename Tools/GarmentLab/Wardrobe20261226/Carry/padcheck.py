from packs import *
def check(row,sex,g,pose):
    ref=row['source'];item=row['item'];s=g['pieces'][1]
    q=contacts[sex,item,s];env=fields('Before',sex,g,pose)
    v,a=altered(ref,sex,pose,'spine',proposed(row)[:len(shape(ref)[1]['v'])],0)
    mask=red(ref)
    base,tri,shell=rigid_or_moving(a,v,mask,q)
    f=np.array(q['current_and_previous_wpo'])
    v+=((v-f[:3])@f[3:12].reshape(3,3).T+f[12:15])*mask[:,None]
    if shell:
        base[:,1]+=row['shift']
        if item!=bags[3]:
            r=read(author/'Recipes'/(row['id'].replace('Web_','Pad_')+'.json'))
            base+=proposed(r).reshape(-1,6)[:,3:]@placement(q)[0].T
    depth=rear(base,tri,1.)
    field=env['back']
    zshift=7 if sex=='Kaitlin'else 0
    lateral=np.abs(np.arange(depth.shape[0])[:,None]*STEP-25)
    ok=(field>-998)&(depth>-998)&(lateral<11.5)&(zgrid[None,:]>103-zshift)&(zgrid[None,:]<142-zshift)
    inner=np.where(ok,-field-depth,np.nan)
    fixed=(mask<.08)&(v[:,2]>100.-zshift)&(v[:,2]<152.-zshift)
    rr=np.linalg.norm(v[:,:2],axis=1)
    rad=sample(env['radial'],v)
    topfield=fill(env['top'])
    h=raster(topfield,(v[:,0]+22.)/STEP,(v[:,1]+18.)/STEP)
    shoulder_top=(v[:,2]>133.-zshift)&(np.abs(v[:,1])<10.5)&(np.abs(v[:,0])>5.0)&(np.abs(v[:,0])<16.)
    press=np.where(fixed&~shoulder_top&(rad>2.),rr-rad,np.nan)
    lift=np.where(fixed&shoulder_top&(h>113.-zshift),v[:,2]-h,np.nan)
    # True torso clearance in the saddle and chest, comparing with the nearest escape direction.
    below=np.where(rad>2.,np.maximum(lift,rr-rad),lift)
    return inner,np.where(lateral>2.,inner,np.nan),press,below

def checkall(label):
    for pose in poses_to_fit:
        report={}
        for file in sorted((author/'Recipes').glob('Web_*.json')):
            row=read(file);sex=row['sex']
            g=next(g for g in sets if g['id']==row['sets'][0])
            a=check(row,sex,g,pose)
            report['/'.join((sex,g['id'],row['item']))]=dict(zip(('shell','pads','strap','saddle'),map(sampling,a)))
        save(cache/label/(pose+'.json'),report)
        print(label,pose,len(report),flush=True)
if __name__=='__main__':checkall(sys.argv[1])
