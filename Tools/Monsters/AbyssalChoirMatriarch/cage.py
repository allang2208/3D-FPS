import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'MonsterSoftCorpse'))
import author_cages
author_cages.ROOT=Path(os.environ['CHOIR_SOURCE'])
author_cages.author(dict(key='Corpse',source='/Game/Monsters/MineZombies/AbyssalChoirMatriarch/Meshes/SK_AbyssalChoirMatriarch'))
