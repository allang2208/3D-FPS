"""Read shipped files, not just node labels. Positive/negative Y, ORM identity, map bit depth, graph links and missing sources."""
import json,cv2,numpy as np,sys
from pathlib import Path
dest,tmp=map(lambda a:Path(a).resolve(),sys.argv[1:3])
root=dest/'Textures_4K'
audit=json.loads((dest/'R5_material_nodes.json').read_text(encoding='utf8'))
stats={'source':'M4_Energy_Finish_R5.blend','maps':{},'sets':{},'missing':audit['external_missing'],'unassigned':audit['objects_without_material'],'uv':audit['uv']}
for f in sorted(root.rglob('*.png')):
    im=cv2.imread(str(f),cv2.IMREAD_UNCHANGED)
    if im is None:raise FileNotFoundError(f)
    stats['maps'][f.name]=dict(shape=list(im.shape),bits=int(im.dtype.itemsize*8),minimum=int(im.min()),maximum=int(im.max()))
for k in ['Guard','Receiver','Emitter']:
    def get(tag):
        a=cv2.imread(str(root/k/('T_EA_'+k+'_'+tag+'.png')),cv2.IMREAD_UNCHANGED)
        return a if a.ndim==2 else a[:,:,::-1]
    orm=get('ORM')
    pack=[int(np.count_nonzero(orm[:,:,i]!=get(name))) for i,name in enumerate(('AO','Roughness','Metallic'))]
    gl=get('N_GL');dx=get('N_DX')
    flip=int(np.count_nonzero((gl[:,:,0]!=dx[:,:,0])|(gl[:,:,2]!=dx[:,:,2])|((255-gl[:,:,1])!=dx[:,:,1])))
    worst=0.
    for row in range(0,4096,256):
        length=np.linalg.norm(gl[row:row+256].astype('f')/127.5-1.,axis=2)
        worst=max(worst,float(np.max(np.abs(length-1))))
    mat=next(d for n,d in audit['materials'].items() if ('  '+k+'  ') in n)
    stats['sets'][k]={'orm_channel_mismatches':pack,'dx_gl_mismatches':flip,'max_normal_length_error':worst,'graph':mat['links'],'maps':mat['maps']}
    print(k,pack,flip,round(worst,6))
print(len(stats['maps']),'files',[(k,v['shape'],v['bits']) for k,v in stats['maps'].items() if v['shape'][:2]!=[4096,4096] or v['bits']!=8 or v['minimum']==v['maximum']])
(dest/'R5_textures.json').write_text(json.dumps(stats,indent=2,ensure_ascii=False),encoding='utf8')
