from pathlib import Path
import os,shutil,re,sys
stage=Path(sys.argv[1])/'Content'
needed={'Dungeons/HedgeMaze/Materials/M_HM_V11_NaturalVineBark','Dungeons/HedgeMaze/WhisperGardenR3/M_WG3_Flora',
        'UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Albedo','UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Normal','Weather/Materials/MPC_FPS_Weather'}
needed.update({'Dungeons/HedgeMaze/ThornBellCourtR2/M_TB_AgedBronze',
    'Dungeons/HedgeMaze/PlanA32/Materials/MI_HM_A32_ClearwaterFont',
    'Dungeons/HedgeMaze/PlanA32/Materials/M_HM_A32_ClearwaterFont',
    'Dungeons/HedgeMaze/Textures/T_HM_stone_gate_pillar_BC','Dungeons/HedgeMaze/Textures/T_HM_stone_gate_pillar_N'})
for name in list(needed):
    needed.update(x.decode() for x in re.findall(rb'/Game/[\w/]+',Path('Content/'+name+'.uasset').read_bytes()) if '/' in x.decode())
for name in needed:
    rel=Path(name[6:]+'.uasset' if name.startswith('/Game/') else name+'.uasset')
    if (Path("Content")/rel.with_suffix("")).is_dir():continue
    (stage/rel).parent.mkdir(exist_ok=True,parents=True)
    shutil.copy2(Path('Content')/rel,stage/rel)
