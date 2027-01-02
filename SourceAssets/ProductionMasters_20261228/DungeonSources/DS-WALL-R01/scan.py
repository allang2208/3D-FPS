"""Resolve only the six original Fab scans used by the wall upgrade."""
from pathlib import Path
import hashlib, json

def sources(root):
    # Authored receipts are immutable. The old cache is provenance only.
    project = root.parents[1]
    receipt = root.parent / 'DungeonWallDamage20260923/Sources/provenance.json'
    archive = (project / 'Content').resolve().parent / 'ArtProduction/SourceAssets/Environment/DungeonWallDamage20260923/FabOriginal/fbx/FMP_MBL_EXP_CWS05_FBX_v01/Textures/8K'
    data = json.loads(receipt.read_bytes())
    scans = {}
    for channel in ('BaseColor', 'Normal', 'ORM'):
        for tile in ('1001', '1003'):
            name = f'T_FMP_MBL_EXP_CWS05_v01_{channel}_8K_UDIM.{tile}.png'
            row, = [entry for entry in data['source_textures'] if Path(entry['file']).name == name]
            path = archive / name
            if path.resolve() != path or not path.is_file():
                raise FileNotFoundError(path)
            with path.open('rb') as src:
                if hashlib.file_digest(src, 'sha256').hexdigest() != row['sha256'].lower():
                    raise ValueError(f'Unexpected texture revision: {path}')
            scans[channel, tile] = (path, row['crop'])
    return data, scans
