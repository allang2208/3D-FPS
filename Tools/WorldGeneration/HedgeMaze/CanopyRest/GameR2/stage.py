"""Build game texture sheets, stage read-only GardenWeather and T7 dependencies."""
import os,sys,shutil,re,json,struct,io
from pathlib import Path
from PIL import Image
root=Path(os.environ['T8_HOST']);src=Path(os.environ['T8_R1']);out=Path(os.environ['T8_GAME'])
(root/'Config').mkdir(exist_ok=True,parents=True)
(root/'TB.uproject').write_text(json.dumps(dict(FileVersion=3,EngineAssociation='5.8',Plugins=[dict(Name=p,Enabled=True) for p in ('PythonScriptPlugin','EditorScriptingUtilities')])))
(root/'Config/DefaultEngine.ini').write_text('[ConsoleVariables]\nInterchange.FeatureFlags.Import.FBX=False\n')
deps={'Weather/Materials/MPC_FPS_Weather','Fluids/GardenWeather/MPC_GW_Local','Dungeons/HedgeMaze/BrokenWingCourtR2/M_BW2_Cap'}
for name in list(deps):
    deps.update(i.decode() for i in re.findall(rb'/Game/([_a-zA-Z0-9/]+)',(Path('Content')/(name+'.uasset')).read_bytes()))
for d in sorted(deps):
    rel=Path('Content')/(d+'.uasset')
    (root/rel).parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(rel,root/rel)
(root/'dependencies.json').write_text(json.dumps(sorted(deps),indent=2))
with next((src/'Original').glob('*.glb')).open('rb') as f:
    size=struct.unpack_from('<I',f.read(20),12)[0];j=json.loads(f.read(size));f.read(8);data=f.read()
def channel(i):
    b=j['bufferViews'][j['images'][i]['bufferView']];s=b['byteOffset']
    return Image.open(io.BytesIO(data[s:s+b['byteLength']])).convert('RGB')
def dx(tex):
    a,b,c=tex.split()
    return Image.merge('RGB',(a,b.point(lambda x:255-x),c))
mat=j['materials'][0];p=mat['pbrMetallicRoughness']
def mapof(info):return channel(j['textures'][info['index']]['source'])
dx(mapof(mat['normalTexture'])).save(out/'T_CR2_Rest_N.png')
mapof(p['baseColorTexture']).save(out/'T_CR2_Rest_BC.png')
mapof(p['metallicRoughnessTexture']).save(out/'T_CR2_Rest_MR.png')
# One combined sheet keeps the same two material slots even through manual LOD imports.
A=Image.new('RGBA',(2048,2048),(29,47,25,0));A.paste(Image.open(src/'Maps/T_CR_Oak_BC.png'),(0,0))
A.paste(Image.open(src/'Maps/T_CR_Spray_BC.png'),(0,1024));A.save(out/'T_CR2_Oak_BC.png')
N=Image.new('RGB',(2048,2048),(128,128,255));N.paste(dx(Image.open(src/'Maps/T_CR_Oak_NT.png').convert('RGB')),(0,0));N.save(out/'T_CR2_Oak_N.png')
print('Prepared',len(deps),'private dependencies')
