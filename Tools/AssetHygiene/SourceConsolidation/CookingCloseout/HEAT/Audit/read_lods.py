"""Read source models 0–2 without editor-only subsystems. Replaces the initial read_source.py probe. No package writes. Run through Invoke-UEPython."""
import hashlib
import json
import sys
import os
from pathlib import Path
import unreal as u

ROOT=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
sys.path.insert(0,str(ROOT/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=False)
out=ROOT/'Work/CookClose-01a2cd38'/('source-'+os.environ['FPSGAME_QUEUE_BATCH'])
if out.resolve()!=out:
    raise RuntimeError('Unexpected directory junction')
out.mkdir(parents=True)
G=u.GeometryScript_AssetUtils
Q=u.GeometryScript_MeshQueries
L=u.GeometryScript_List
M=u.GeometryScript_Materials
SOURCE_LODS=(0,1,2)   # Exact registered LODs, available in commandlet mode
def xyz(p):return [p.x,p.y,p.z]
def output(path,value):
    with path.open('x',encoding='utf8')as stream:
        json.dump(value,stream,ensure_ascii=False,allow_nan=False,separators=(',',':'))
def read_lod(mesh,n):
    opt=u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False,request_tangents=False)
    lod=u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL,lod_index=n)
    dm,ret=G.copy_mesh_from_static_mesh(mesh,u.DynamicMesh(),opt,lod)
    if ret!=u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError('Cannot read LOD '+str(n))
    _,vs,_=Q.get_all_vertex_positions(dm,False)
    _,fs,_=Q.get_all_triangle_indices(dm,False)
    pos=[xyz(v)for v in L.convert_vector_list_to_array(vs)]
    faces=[xyz(v)for v in L.convert_triangle_list_to_array(fs)]
    data=dict(positions=pos,faces=faces,materials=[],normals=[],uv=[],numUV=Q.get_num_uv_sets(dm))
    for i in range(len(faces)):
        data['materials'].append(int(M.get_triangle_material_id(dm,i)[0]))
        if data['numUV']:
            a,b,c,ok=Q.get_triangle_u_vs(dm,0,i)
            data['uv'].append([[v.x,v.y]for v in (a,b,c)]if ok else None)
        _,a,b,c,ok=Q.get_triangle_normals(dm,i)
        data['normals'].append([xyz(v)for v in (a,b,c)]if ok else None)
    return data
def inspect(name):
    package='/Game/Building/CookingWorkbench20261207/Props/'+name
    p=ROOT/'Content'/(package[6:]+'.uasset')
    sha=hashlib.sha256(p.read_bytes()).hexdigest()
    obj=u.load_asset(package)
    if not isinstance(obj,u.StaticMesh):
        raise RuntimeError(package)
    mats=[dict(name=str(x.material_slot_name),asset=x.material_interface.get_path_name() if x.material_interface else None) for x in obj.static_materials]
    boxes=[]
    for b in obj.get_editor_property('body_setup').get_editor_property('agg_geom').get_editor_property('box_elems'):
        rot=b.get_editor_property('rotation')
        boxes.append(dict(center=xyz(b.get_editor_property('center')),size=[b.get_editor_property(q)for q in ('x','y','z')],rpy=[rot.roll,rot.pitch,rot.yaw]))
    data=dict(name=name,package=package,sha256=sha,materials=mats,boxes=boxes,lods=[])
    for n in SOURCE_LODS:
        z=read_lod(obj,n)
        data['lods'].append(z)
        u.log('COOK_SOURCE '+name+' LOD '+str(n)+' '+str(len(z['faces'])))
    if hashlib.sha256(p.read_bytes()).hexdigest()!=sha:
        raise RuntimeError('Concurrent package change')
    output(out/(name+'.json'),data)
    return dict(hash=sha,triangles=[len(z['faces'])for z in data['lods']],boxes=len(boxes))
details=dict(ticket=os.environ['FPSGAME_QUEUE_BATCH'],engine=u.SystemLibrary.get_engine_version(),meshes={},save=False)
for name in ('SM_CookingWok','SM_CookingSpatula','SM_CookingHeatDialBase','SM_CookingHeatLever','SM_CookingKnife'):
    details['meshes'][name]=inspect(name)
output(out/'capture.json',details)
u.log('COOK_READ_SOURCE_COMPLETE '+str(out))
