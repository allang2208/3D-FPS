"""Run the authored sight reduction on a new S12KDetail clone prior to its normal package save."""
from pathlib import Path
from collections import Counter
import array,gc,json,hashlib
import unreal as u
def apply(obj,folder):
    package='/Game/Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_eoth_holographic'
    if obj.get_path_name().split('.')[0]!=package:raise ValueError('Only the S12K optic')
    st=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    if st.get_lod_count(obj)==4:return
    G=u.GeometryScript_AssetUtils;M=u.GeometryScript_Materials;Q=u.GeometryScript_MeshQueries;L=u.GeometryScript_List
    def positions(dm):
        v=L.convert_vector_list_to_array(Q.get_all_vertex_positions(dm,False)[1])
        return hashlib.sha256(array.array('f',(c for t in v for c in (t.x,t.y,t.z))).tobytes()).hexdigest()
    def counts(dm):
        values=L.convert_index_list_to_array(M.get_all_triangle_material_i_ds(dm)[1])
        return {str(k):v for k,v in sorted(Counter(values).items())if k>=0}
    def dump(p,data):
        p.parent.mkdir(exist_ok=True,parents=True)
        p.write_text(json.dumps(data,indent=1,ensure_ascii=False),'utf8')
    folder=Path(folder)
    script=Path(__file__).resolve().with_name('optic.py')
    ctx=dict(u=u,st=st,G=G,M=M,Q=Q,L=L,numbers=positions,counts=counts,dump=dump,W=folder,
             paths={'EOTH':package},gc=gc,loc=lambda x:x.get_path_name() if x else None,
             log=lambda s:u.log(str(s)),persist=lambda x:None,stage=folder/'Reimport',target_optic=obj)
    exec(compile(script.read_text('utf8'),str(script),'exec'),ctx)
