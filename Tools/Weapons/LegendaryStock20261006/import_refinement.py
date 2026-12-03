"""Save V5 surfaces, master meshes, nine active fitted meshes and shared icon in one batch."""
import json
import runpy
from pathlib import Path

T = Path(__file__).resolve().parent
P = T.parents[2]
O = P / 'SourceAssets/LegendaryStock20261006'
R = O / 'RefinementV5'
R.mkdir(parents=True, exist_ok=True)

runpy.run_path(str(T / 'import_model.py'), run_name='__main__')
runpy.run_path(str(T / 'import_fitted.py'), run_name='__main__')
runpy.run_path(str(T / 'import_icon.py'), run_name='__main__')
master = json.loads((O / 'import-receipt.json').read_text(encoding='utf-8'))
fitted = json.loads((O / 'Integration/fitted-import-receipt.json').read_text(encoding='utf-8'))
icon = json.loads((R / 'icon-import-receipt.json').read_text(encoding='utf-8'))
receipt = {
    'visual_revision': master.get('visual_revision', 'V5_specops_skeleton_conceptB'),
    'status': 'master_surfaces_nine_fittings_and_icon_saved',
    'master': master,
    'fitted': fitted,
    'icon': icon,
    'native_code_changed': False,
    'stats_changed': False,
    'game_tested': False,
}
(R / 'asset-install-receipt.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf-8')
print('TACTICAL_STOCK_V5_ALL_28_SAVED ' + str(R / 'asset-install-receipt.json'))
