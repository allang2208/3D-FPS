"""Author a compatible two-stencil version of the existing illumination pass.
The original material, depth-only proxy material and arrow sources are untouched."""
import sys,json,os
from pathlib import Path
tools=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(tools/'Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__)
import unreal as u
base=Path(os.environ['VECTOR_PROD'])
dst='/Game/Weapons/PitViper2011/VectorCalibration_R4/Materials/M_CalibratedMarkOutline'
src='/Game/Skills/IlluminationArrow20261027/M_IlluminationMarkOutline'
E=u.EditorAssetLibrary
lib=u.MaterialEditingLibrary
if E.does_asset_exist(dst):
    mat=u.load_asset(dst)
    if E.get_metadata_tag(mat,'VCOutline')!='236-237':raise RuntimeError('Unowned outline '+dst)
else:
    mat=E.duplicate_asset(src,dst)
if not mat:raise RuntimeError('Missing illumination pass')
node,=[n for n in lib.get_material_expressions(mat) if isinstance(n,u.MaterialExpressionCustom) and 'StencilInput' in n.get_editor_property('code')]
hlsl=(tools.parent/'SourceAssets/IlluminationArrow20261027/mark_outline.hlsl').read_text('utf8')
hlsl=hlsl.replace('if(abs(StencilInput.r-236)<.5)','if(abs(StencilInput.r-236)<.5 || abs(StencilInput.r-237)<.5)').replace('float edge=0;', 'float edge=0, orange=0;')
hlsl=hlsl.replace('edge=max(edge,abs(stencil-236)<.5?1:0);','edge=max(edge,abs(stencil-236)<.5?1:0); orange=max(orange,abs(stencil-237)<.5?1:0);')
hlsl=hlsl.replace('return lerp(scene,float3(1,.035,.018),edge*.95);','return lerp(lerp(scene,float3(1,.035,.018),edge*.95),float3(1.,.205,.018),orange*.985);')
if 'orange*.985' not in hlsl or 'stencil-237' not in hlsl:raise RuntimeError('Upstream outline changed')
node.set_editor_property('code',hlsl)
errors=lib.recompile_material(mat)
if errors:raise RuntimeError(str(errors))
E.set_metadata_tag(mat,'VCOutline','236-237')
if not E.save_loaded_asset(mat,False):raise RuntimeError('Outline save failed')
(base/'outline.json').write_text(json.dumps(dict(source=src,saved=mat.get_path_name(),stencils=[236,237]),indent=2))
u.log('VC04 OUTLINE SAVED '+mat.get_path_name())
