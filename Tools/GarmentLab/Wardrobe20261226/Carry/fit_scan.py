from surface import *
def sampling(x):
    x=x[np.isfinite(x)]
    if not len(x):return dict(n=0)
    return dict(n=len(x),low=round(float(x.min()),3),p05=round(float(np.percentile(x,5)),3),med=round(float(np.median(x)),3),p95=round(float(np.percentile(x,95)),3),penetrating=int((x<-.2).sum()),floating=int((x>3.).sum()))
def belt_points(ref,sex,pose,env,lod):
    v,a,b=dressed(ref,sex,pose,'waist',lod)
    # Continuous middle band for fit, plus complete azimuth-height sweep for hardware contact.
    inside=radial(v,a['t'],False)
    valid=(inside>3.)&(env>4.)&(zgrid[:,None]>=87.)&(zgrid[:,None]<112.)
    gap=np.where(valid,inside-env,np.nan)
    mid=95.7 if sex=='Jason'else 96.2
    pick=np.abs(zgrid-mid)<2.05
    return gap,gap[pick,:]
def placement(q):return Rotation.from_quat(q['rigid_rotation_quat']).as_matrix(),np.array(q['rigid_location'])
def pack_points(ref,sex,pose,q,env,lod):
    # All coordinates in the local spine frame, with the actual settled CPD deformation.
    v,a,b=dressed(ref,sex,pose,'spine',lod);t=a['t']
    mask=red(ref,lod)
    f=np.array(q['current_and_previous_wpo'])
    v+=((v-f[:3])@f[3:12].reshape(3,3).T+f[12:15])*mask[:,None]
    if q['rigid_mesh']:
        R,pos=placement(q)
        _,shell=shape(q['rigid_mesh'],lod)
        base=shell['v']@R.T+pos
        tri=shell['t']
    else:
        base=v
        tri=t[(mask[t].min(1)>.975)&(slots(a)!=1)&(slots(a)!=2)]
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
def run(ver,label,lod):
    body,mo,defs=read3(ver)
    data={};cs=contact_map(ver)
    for sex in rigs:
        for g in sets:
            s=g['pieces'][1];p=g['pieces'][2];name=g['id']
            field=fields('Before',sex,g,label)
            for item in belts:
                ref=beltref(mo,sex,item,s,p)
                raw,mid=belt_points(ref,sex,label,field['waist'],lod)
                data['/'.join([sex,name,item])]=dict(kind='belt',ref=ref,mid=sampling(mid),full=sampling(raw))
            for item in bags:
                q=cs[sex,item,s]
                ref,cargo=packref(body,sex,item,s)
                assert ref==q['harness'] and (cargo or '')==q['rigid_mesh']
                inner,sides,press,saddle=pack_points(ref,sex,label,q,field,lod)
                data['/'.join([sex,name,item])]=dict(kind='pack',ref=ref,rigid=cargo,shell=sampling(inner),pads=sampling(sides),strap=sampling(press),saddle=sampling(saddle))
            print(label,lod,sex,name,flush=True)
    assert len(data)==286
    save(cache/ver/(label+'_LOD'+str(lod)+'.json'),data)
if __name__=='__main__':run(sys.argv[1],sys.argv[2],int(sys.argv[3]))
