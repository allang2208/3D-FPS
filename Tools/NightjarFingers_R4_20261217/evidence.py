from solve import *
def proof():
    raw=json.loads((work/'reader.json').read_text())
    output={}
    for key,ctx in raw.items():
        data=np.load(work/'Readback'/(key+'.npz'));x=np.load(clips/(key+'.npz'))
        r2clip=oldclip(key);idx=data['ids']
        err=10*norm(data['p']-deform(x['bones'][idx].astype('d'))).max()
        row=dict(mesh_error_mm=round(float(err),5),read=len(idx),actors_equal_R2=np.array_equal(x['actors'],r2clip['actors']),clock_equal_R2=np.array_equal(x['t'],r2clip['t']))
        if 'inspect' not in key:
            lines=[index[t] for t in ('hand_l','lowerarm_l','lowerarm_twist_01_l','lowerarm_twist_02_l','upperarm_l')]
            row['support_arm_exact_R2']=np.array_equal(x['bones'][:,lines],r2clip['bones'][:,lines])
            row['max_delta_mm']=float(10*norm(x['bones'][:,:,:3,3]-r2clip['bones'][:,:,:3,3]).max())
        else:
            j=chain('index','r')
            a=lastclip(key)
            def hinge(clip,f):
                y=clip['bones'][f,j][:,:3,1]
                return np.degrees(np.arccos(np.clip((y[:-1]*y[1:]).sum(1),-1,1))).astype('d').round(1).tolist()
            f=124 if 'empty' in key else 156
            row['right_index_bends_deg']=dict(frame=f,R3=hinge(a,f),R4=hinge(x,f))
            z=samples(key);row['source']=dict(sequence=key,record=int(np.load(work/'Reference'/(key+'.npz'))['rec']),fps=30)
            if 'empty' in key:
                j=chain('thumb','l')
                s=range(310,350)
                axis=unit(z['j_thumb_le_4'][s,:3,3]-z['j_thumb_le_3'][s,:3,3])
                def error(a):
                    return np.round(np.degrees(np.arccos(np.clip((axis*a['bones'][s,j[2],:3,1]).sum(1),-1,1))).mean(),2)
                row['distal_axis_difference_deg_310_349']=dict(R3=error(a),R4=error(x))
                tier='xmaglrg' if 'xmaglrg'in key else 'xmag' if 'xmag'in key else 'mag'
                dist=np.load(work/'Reference'/(tier+'_readout.npz'))['dist']
                row['source_thumb_marker_to_prop_cm']={int(f):round(float(dist[f]),3) for f in [290,300,310,320,340,350,356]}
        output[key]=row
    (work/'matching.json').write_text(json.dumps(output,indent=2))
    rows=json.load(open(work/'verified.json'))
    print('readback',sum(r['read'] for r in output.values()),max(r['mesh_error_mm'] for r in output.values()),'total',len(rows))
    print('idle',output['idle'])
    print('inspect_empty',output['inspect_empty'])
    for role in ('grip','thumb','support'):
        part=[r for r in rows if r['role']==role]
        print(role,len(part),{k:max(r[k] for r in part) for k in part[0] if k not in ('clip','f','role')})
    for k in ('inspect_empty','inspect_xmag_empty','inspect_xmaglrg_empty'):
        print(k,next(r for r in rows if r['clip']==k and r['f']==320))
if __name__=='__main__':proof()
