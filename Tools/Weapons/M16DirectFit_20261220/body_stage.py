"""Self-contained editor-only authoring plugin. Base package names never leave this isolated staging tree."""
from core import *
from scipy.spatial.transform import Rotation
from scipy.spatial import cKDTree
import shutil,struct
host=batch/'Frame';mod='M16SeatTool'
folder=host/'Plugins'/mod
plug=folder/'Source'/mod;plug.mkdir(exist_ok=True,parents=True)
(host/'Config').mkdir(exist_ok=True)
shutil.copy2(batch/'Stage/Config/DefaultEngine.ini',host/'Config/DefaultEngine.ini')
(host/'FitFrame.uproject').write_text(json.dumps(dict(FileVersion=3,EngineAssociation='5.8',Plugins=[dict(Name=n,Enabled=True) for n in ['PythonScriptPlugin','EditorScriptingUtilities',mod]])))
(folder/(mod+'.uplugin')).write_text(json.dumps(dict(FileVersion=3,Version=1,VersionName='1.0',FriendlyName='M16 Seat Tool',CanContainContent=False,Modules=[dict(Name=mod,Type='Editor',LoadingPhase='Default')])))
for f in list(here.glob('M16SeatTool.*')):shutil.copy2(f,plug/f.name)
for name in json.loads((batch/'seed.json').read_text()):
    if not name.startswith(('Weapons/M16A2/','Weapons/QBZ191/TacticalSeat','Characters/','Weapons/Shared','Weapons/Surface')):continue
    p=host/'Content'/name;p.parent.mkdir(parents=True,exist_ok=True)
    if not p.exists():shutil.copy2(batch/'Stage/Content'/name,p)
# Include the complete source dependency graph, including imported metal and master materials.
for name in json.loads((batch/'seed.json').read_text()):
    p=host/'Content'/name
    if not p.exists():
        p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(batch/'Stage/Content'/name,p)
records=json.loads((batch/'records.json').read_text())
def space(k):
    w=np.array(records['SK'+str(k)]['wpn']);return w[:3],Rotation.from_quat(w[3:7]).as_matrix()
o,r=space(2);v,t,m=data('SK2');u=(v-o*10)@r
orig,f=body(2);after=np.load(tmp/'astral.npz')['v']
ids=np.flatnonzero(np.abs(orig[:,2]-after[:,2])>.0002)
d,j=cKDTree(orig[ids]).query(u)
mask=d<.001
if set(m[mask[t].any(1)])!={3}:raise RuntimeError('Displacement outside chassis')
dest=v[mask]+(after-orig)[ids[j[mask]]]@r.T
with (src/'lower.src').open('wb') as fh:
    fh.write(struct.pack('<i',len(dest)));(np.c_[v[mask],dest]*.1).astype('f').tofile(fh)
o,r=space(0)
with (src/'factory_rail.bin').open('rb') as f:
    h=json.loads(f.readline());n=h['vertices'];b=h['triangles']
    v=np.fromfile(f,'f',n*3).reshape(-1,3);t=np.fromfile(f,'i',b*3).reshape(-1,3)
    no=np.fromfile(f,'f',b*9).reshape(-1,3);uv=np.fromfile(f,'f',b*6)
with (src/'rail.src').open('wb') as f:
    f.write(struct.pack('<ii',n,b));(v@r.T+o).astype('f').tofile(f)
    t.tofile(f);(no@r.T).astype('f').tofile(f);uv.tofile(f)
for name in ['rail.src','lower.src']:shutil.copy2(src/name,host/name)
print('Lower frame vertices',len(dest),'Factory rail triangles',b)
