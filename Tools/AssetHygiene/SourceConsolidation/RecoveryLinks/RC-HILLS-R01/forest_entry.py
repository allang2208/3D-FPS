"""Read-only background front door for the saved forest world. No retired fallback."""
from pathlib import Path
import os,re,sys
import json
PROJECT=Path(__file__).resolve().parents[5]
HEADER='Source/FPSGAME/WorldGeneration/ForestVillageMap.h'
def active(root):
    text=(root/HEADER).read_text('utf-8-sig')
    def parse(symbol):
        values=re.findall(r'\b'+symbol+r'\[\]\s*=\s*TEXT\("([^"]+)"\)',text)
        if len(values)!=1:raise ValueError(symbol)
        return values[0]
    name,pkg=parse('Name'),parse('Package')
    if not re.fullmatch(r'L_[A-Za-z0-9_]+',name) or pkg!='/Game/GameMaps/'+name:raise ValueError(pkg)
    return pkg
def authorize(script,u):
    sys.path.insert(0,str(PROJECT/'Tools/Build'))
    from ue_python_queue import require_ue_ticket
    require_ue_ticket(script,writes=False)
    if '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower():raise RuntimeError('Use the queued commandlet, never a shared editor')
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=PROJECT:raise RuntimeError('Wrong host')
    package=active(PROJECT)
    approved=json.loads((PROJECT/'SourceAssets/ProductionMasters_20261228/RecoveryLinks/RC-HILLS-R01/index.json').read_text('utf-8-sig'))
    if package!=approved['package'] or package==approved['retired'] or not (PROJECT/'Content'/(package[6:]+'.umap')).is_file():
        raise RuntimeError('Current forest package changed or unavailable. Rebuild the routing index.')
    output=PROJECT/'Work/ForestInspections'/os.environ['FPSGAME_QUEUE_BATCH']/Path(script).stem
    output.mkdir(parents=True,exist_ok=False)
    u.log('Forest scope '+package+' -> '+str(output))
    return package,output
def require_world(world,package):
    if not world or world.get_path_name().split('.')[0]!=package:
        raise RuntimeError('Unable to read requested world '+package)
    return world
def load(u,package):
    return require_world(u.EditorLoadingAndSavingUtils.load_map(package),package)
