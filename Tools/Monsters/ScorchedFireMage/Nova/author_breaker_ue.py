"""Add staff strike materials without rebuilding the existing veil or shared atlases."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from author_nova_ue import shader, DEST, OUT, OUTPUTS, LIB

field = LIB.load_asset(DEST + '/T_Pavel_NovaLattice')
branches = LIB.load_asset('/Game/Skills/ThunderJudgment/T_TJ_LichtenbergScorch_2K')
if not field or not branches:
    raise RuntimeError('Missing impact data')
shader('breaker',field,None)
shader('impact',field,branches)
shader('veil',field,LIB.load_asset('/Game/Skills/AbsoluteZero/T_AbsoluteZeroArcaneV3'))
OUT.mkdir(parents=True,exist_ok=True)
(OUT/'breaker.json').write_text(json.dumps(dict(saved=OUTPUTS, gameplay_tested=False),indent=2),encoding='utf8')
