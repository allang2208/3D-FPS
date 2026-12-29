"""Read the temporary player's camera-space LOD0 marker samples. No editor writes."""
import numpy as np
from pathlib import Path
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
import json,sys

def probe(d):
    names=(d/'bones.txt').read_text('utf8').splitlines()
    bones=np.fromfile(d/'drivers.bin',np.uint32)
    faces=np.fromfile(d/'triangles.bin',np.uint32).reshape(-1,3)
    f=(d/'000.txt').read_text('utf8').splitlines()
    info={'asset':f[0].split()[0],'N':len(bones),'components':[],'shape':{}}
    mat=np.full(len(bones),-1,int);mt=[]
    for line in f[1:]:
        if line.startswith('M '):
            _,a,n,on,k=line.split(' ',4)
            mat[faces[int(a):int(a)+int(n)]]=len(mt);mt.append(k)
        elif line.startswith('S '):info['components'].append(line)
    for bi in np.unique(bones):
        if 'WPN' in names[bi]:
            use=bones==bi
            info['shape'][names[bi]]={mt[i]:int((mat[use]==i).sum()) for i in np.unique(mat[use]) if i>=0}
    for file in sorted(d.glob('[0-9][0-9][0-9].bin')):
        p=np.fromfile(file,np.float32).reshape(-1,3)
        if not np.all(np.isfinite(p)):continue
        k=np.isin(bones,[i for i,name in enumerate(names) if 'WPN' in name])
        ids=np.where(k)[0]
        if not len(ids):continue
        # Combine connected triangles and adjacent submeshes within 1.8 mm.
        tri=faces[k[faces].all(axis=1)]
        edges=tri[:,[0,1,1,2,2,0]].reshape(-1,2)
        _,first,reverse=np.unique(np.round(p[ids],3),axis=0,return_index=True,return_inverse=True)
        group=ids[first]
        near=group[cKDTree(p[group]).query_pairs(.18,output_type='ndarray')]
        e=np.concatenate([edges,near,np.column_stack((ids,group[reverse]))],axis=0)
        graph=coo_matrix((np.ones(len(e),np.uint8),(e[:,0],e[:,1])),shape=(len(p),len(p)))
        n,l=connected_components(graph,directed=False)
        j,cnt=np.unique(l[ids],return_counts=True)
        pieces=[]
        for loc,size in sorted(zip(j,cnt),key=lambda v:-v[1]):
            if size<12:break
            use=np.where(l==loc)[0]
            a,b=p[use].min(axis=0),p[use].max(axis=0)
            pieces.append(dict(vertices=int(size),bones=[names[x] for x in np.unique(bones[use])],slots=[mt[x] for x in np.unique(mat[use]) if x>=0],
                   center=((a+b)/2).astype(float).round(3).tolist(),extent=(b-a).astype(float).round(3).tolist()))
        info[file.stem]=pieces
    return info

def main(d):
    data={}
    for file in sorted(d.glob('*/bones.txt')):
        s=data[file.parent.name]=probe(file.parent)
        print(file.parent.name,s['shape'].get('WPN_SOCKET_Magazine'),[x['vertices'] for x in s.get('036',[])][:14])
    (d/'geometry.json').write_text(json.dumps(data,indent=2),'utf8')
if __name__=='__main__':main(Path(sys.argv[1]))
