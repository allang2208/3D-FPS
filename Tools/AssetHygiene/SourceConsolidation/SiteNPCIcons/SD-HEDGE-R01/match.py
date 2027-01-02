"""Resolve historical import metadata against production donors and native UE mesh positions."""
from pathlib import Path
import hashlib,json,gzip,re,sys,struct,zlib,os,collections
import numpy as np
from scipy.spatial import cKDTree
H=Path(__file__).resolve().parent
R=H.parents[4]
sys.path.insert(0,str(H.parents[1]/'ArcanaRetirement/Monster'))
import native
key,where=sys.argv[1:]
here=H.parent/('SD-'+key+'-R01')
dst=Path(where).resolve()
inputs=json.loads((dst/'inputs.json').read_bytes())
links=[]
for name,info in inputs.items():
    pkg=R/'Content'/(name[6:]+'.uasset')
    assert hashlib.sha256(pkg.read_bytes()).hexdigest()==info['hash']
    for p,prev,live,status in info['source']:
        if status=='same bytes':continue
        record=dict(asset=name,registration=p,importFingerprint=prev,liveFingerprint=live,nativeSource=pkg.relative_to(R).as_posix(),nativeInputSha256=info['hash'])
        x=np.load(dst/'geometry'/name[6:]/'mesh-0.npy',allow_pickle=False)
        record['points']=len(x)
        path=Path(p)
        if key=='WIND':
            suffix={'SM_MillFieldstoneA':'00A','SM_MillFieldstoneB':'02A'}[pkg.stem]
            donor=R/'Content/UnrealNormandy/StaticMeshes'/('SM_Stone_'+suffix+'.uasset')
            b=donor.read_bytes()
            label,tags=native.properties(b,donor.stem)
            raw=json.loads(tags['AssetImportData'])[0]
            assert raw['FileMD5'].lower()==prev and label=='StaticMesh'
            record.update(conclusion='已定位石材供体及复制脚本，双方原始导入指纹一致',registration=raw['RelativeFilename'],donor=donor.relative_to(R).as_posix(),recipe='Tools/WorldGeneration/VillageWindmill/import_work_details.py')
        elif status=='historical path only':
            candidates=[]
            if 'SourceAssets' in path.parts:candidates.append(R/Path(*path.parts[path.parts.index('SourceAssets'):]))
            if 'TreasureVault' in path.parts:candidates.append(path.parent.parent/'ExportsV2'/path.name)
            record['conclusion']='历史导入路径缺失，保留正式编辑网格'
            for donor in candidates:
                if donor.is_file() and hashlib.md5(donor.read_bytes()).hexdigest()==prev:
                    record.update(conclusion='现役供体与原导入散列相同',donor=donor.as_posix())
                    break
        else:
            raw=path.read_bytes()
            assert hashlib.md5(raw).hexdigest()==live
            candidates=[]
            for m in re.finditer(rb'\x08Verticesd',raw):
                i=m.end()
                length,compressed,n=struct.unpack_from('<3I',raw,i)
                block=raw[i+12:i+12+n]
                a=np.frombuffer(zlib.decompress(block)if compressed else block,'<f8').reshape(-1,3)
                assert a.size==length
                candidates.append(a)
            record['conclusion']='导入指纹有差异，现役编辑网格和外部输入分别保留'
            if candidates:
                a=np.concatenate(candidates)*np.array([1.,-1.,1.])
                scale=min((1.,100.),key=lambda v:np.abs(a.max(0)*v-x.max(0)).sum()+np.abs(a.min(0)*v-x.min(0)).sum())
                a=a*scale
                error1=cKDTree(a).query(x)[0].max()
                error2=cKDTree(x).query(a)[0].max()
                error=float(max(error1,error2))
                record.update(sourcePoints=len(a),centimetresPerUnit=scale,maxBidirectionalDistanceCm=error)
                if len(a)==len(x) and error<=.02:record['conclusion']='顶点数相同，双向点距不超过0.02厘米，保留两端'
        links.append(record)
counts=collections.Counter(v['conclusion']for v in links)
(here/'source-links.json').write_text(json.dumps(dict(counts=counts,records=links),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(key,counts)
