from belts import *
def altered(ref,sex,label,axis,D,lod):
    b,a=shape(ref,lod)
    v=a['v'].astype(float)+D
    if label=='rest':return v,a
    delta,hip,sp=poses(sex,label)
    pinv=np.linalg.inv(hip if axis=='waist'else sp)
    mat=np.array([pinv@delta.get(x['name'],np.eye(4))for x in b])
    return lbs(v,weights(a),mat),a
def proposed(r):
    return np.fromfile(r['file'],dtype='<f4').reshape(-1,3)
def gaps(v,a,field,sex):
    inside=radial(v,a['t'],False)
    valid=(inside>3.)&(field>4.)&(zgrid[:,None]>=87.)&(zgrid[:,None]<112.)
    gap=np.where(valid,inside-field,np.nan)
    mid=95.7 if sex=='Jason'else 96.2
    return dict(full=sampling(gap),mid=sampling(gap[np.abs(zgrid-mid)<2.05,:]))
def simulate(version):
    group={g['id']:g for g in sets}
    for pose in poses_to_fit:
        out={};backs={}
        for plan in plans():
            row=read(author/'Recipes'/(plan['id']+'.json'))
            sex=row['sex'];ref=row['source']
            d=proposed(row)
            v,a=altered(ref,sex,pose,'waist',d[:len(shape(ref)[1]['v'])],0)
            _,hip,sp=poses(sex,pose)
            transform_v=transform(v,np.linalg.inv(sp)@hip)
            rearview=rear(transform_v,a['t'],-1.)
            for name in row['sets']:
                g=group[name];field=fields('Before',sex,g,pose)['waist']
                out['/'.join([sex,name,row['item']])]=gaps(v,a,field,sex)
                backs.setdefault(sex+'_'+name,[]).append(rearview)
        save(cache/version/(pose+'.json'),out)
        np.savez_compressed(cache/version/(pose+'.npz'),**{k:np.stack(v)for k,v in backs.items()})
        print(pose,flush=True)
if __name__=='__main__':simulate(sys.argv[1])
