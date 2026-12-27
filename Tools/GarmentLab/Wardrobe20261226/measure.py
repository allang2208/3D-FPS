from arms import *
inv=read(batch/'Before/inventory.json')
m=read(batch/'Before/modular_outfits.json')
styles={}
for typ,item,gsm,stretch,bend,ease in [('Gambeson','ue_chainmail_shirt',325,680,.00018,1.02),('Ripstop','ue_st6_sleeves',230,620,.00013,1.013),('Twill','ue_archmage_robe',252,530,.00011,1.019),('Jersey','ue_work_jacket',207,470,.000085,1.025)]:
    ref=m['items'][item]['rig_meshes']['M4']
    b,a=unpack(key(ref),True)
    idx={q['name']:np.array(q['tf'][:3])for q in b}
    lines=[];rads=[];z0=0.
    for prox,dist in [('upperarm','lowerarm'),('lowerarm','hand')]:
        p=idx[prox+'_l'];e=idx[dist+'_l'];z=unit(e-p);x=unit(np.cross(z,np.eye(3)[np.argmin(abs(z))]))
        v=(a['v']-p)@np.stack([x,np.cross(z,x),z],axis=1)
        rings=np.array([.16,.39,.64,.925] if prox=='upperarm' else [.09,.28,.52,.70,.9])*np.linalg.norm(e-p)
        d=cover(v,a['t'],rings,rays)
        lines.extend((rings+z0).tolist())
        rads.extend([float(np.median(row[(row>1.5)&(row<10)])) if ((row>1.5)&(row<10)).sum()>=25 else 3.7 for row in d])
        z0+=np.linalg.norm(e-p)
    styles[typ]=dict(asset=ref,sha256=sha(disk(ref)),gsm=gsm,stretch=stretch,bend=bend,ease=ease,
        drop=[0.,*lines,z0],measurements=rads,outer=[rads[0]*.96,*[min(6.6,max(2.8,v*.88)) for v in rads],2.85])
save(work/'SleeveR1/measure.json',styles)
