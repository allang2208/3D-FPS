from pathlib import Path
import os,sys,json,struct,numpy as np
w=Path(os.environ['DN_WORK']);ref=Path(os.environ['DN_R3'])
a=w/'Author';e=w/'Export';temp=w/'Temp'
class InputGLB:
    def __init__(self,path):
        self.file=open(path,'rb')
        self.file.seek(12);self.g=json.loads(self.file.read(struct.unpack('<II',self.file.read(8))[0]));self.offset=self.file.tell()+8
    def view(self,i):
        v=self.g['bufferViews'][i];self.file.seek(self.offset+v.get('byteOffset',0));return self.file.read(v['byteLength'])
    def read(self,i):
        a=self.g['accessors'][i]
        return np.frombuffer(self.view(a['bufferView']),dtype={5126:'f',5123:'H',5121:'B',5125:'I'}[a['componentType']],offset=a.get('byteOffset',0),count=a['count']*{'VEC2':2,'VEC3':3,'VEC4':4,'SCALAR':1}[a['type']]).reshape(a['count'],-1)
def blender_xyz(p):return p[:,[0,2,1]]*np.array([1.,-1.,1.])
src=InputGLB(ref/'Export/DrownedNun_Fitted_R3.glb')
g=src.g;p=g['meshes'][-1]['primitives'][0]
body={key:src.read(idx) for key,idx in p['attributes'].items()}
body['tri']=src.read(p['indices']).reshape(-1,3).astype('i')
bones=[g['nodes'][j]['name'] for j in g['skins'][0]['joints']]
