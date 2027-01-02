"""Build all five editable branches in a fresh workspace from three retained inputs."""
from pathlib import Path
import sys
import re

HERE = Path(__file__).resolve().parent
KEY = 'MO-RETIRE-B10-R01'
sys.path.insert(0, str(HERE.parent / 'MO-RETIRE-C04-R01'))
from engine import Stage, BASE, load, need

STEPS = [
    ('Bite', 'bite_r2.py', 'Bite_R2 rest rig', 'Bite_R2', 'clips'),
    ('Slam', 'slam_v15.py', 'V14', 'V15', 'export'),
    ('Disguise', 'extract_closed_v16.py', 'new V15', 'V16', 'closed'),
    ('Mantle', 'reveal_v17.py', 'V11 and new V15', 'V17', 'reveal'),
    ('Reveal', 'reveal_v18.py', 'new V17', 'V18', 'reveal'),
]


def change_once(script, source, replacement):
    text = script.read_text(encoding='utf8')
    need(text.count(source) == 1, script)
    script.write_text(text.replace(source, replacement), encoding='utf8')


def run(dest):
    w = Stage(dest, KEY, 'ChestSerpentMimic')
    for v in (11, 14):
        w.seed(f'V{v}_20261219/BlenderMaster/ChestSerpent_V{v}_cm.blend')
    w.seed('Bite_R2_20261219/BlenderMaster/ChestSerpent_Bite_R2_cm.blend')
    for n in ('links.json', 'mouth_cm.npz'):
        w.take(BASE/w.monster/'V14_20261219'/n)
    w.codefiles(['detail_v8_motion.py', 'detail_v9.py', 'detail_v8_anatomy.py', 'attacks_v14.py',
                 'export_chest_serpent_ue5_fbx.py', 'mantle_v17.py', 'serpent_v12_mesh.py',
                 'iron_v14.py', 'chain_v11.py', 'slam_v15.py'])
    for n in ('root_fit.py', 'root_offsets.json.gz', 'bite_r2.py', 'extract_closed_v16.py',
              'reveal_v17.py', 'reveal_v18.py'):
        w.take(HERE/n, w.code/n)
    helper = w.code / 'export_chest_serpent_ue5_fbx.py'
    txt = helper.read_text(encoding='utf8')
    for name, folder in [('SRC_ROOT', w.src), ('QA_DIR', w.priv/'capture')]:
        txt, n = re.subn('^'+name+r'\s*=\s*Path\(.+\)$', name+' = Path('+repr(folder.as_posix())+')', txt, flags=re.M)
        need(n == 1, name)
    helper.write_text(txt, encoding='utf8')

    # Fix the iteration order of each tube section before floating point summation.
    # Only the private copy changes. Earlier V11/V14 tools are still shared.
    center = '            center=sum((v.co for v in level),Vector())/len(level)'
    change_once(w.code/'serpent_v12_mesh.py', center, '            level=sorted(level,key=lambda v:v.index)\n'+center)
    change_once(w.code/'mantle_v17.py', '        roots(mesh,collar,lod)',
                '        from root_fit import apply_fit\n        start=len(source.vertices)\n'
                '        roots(mesh,collar,lod)\n        apply_fit(mesh,start,lod)')
    chain = []
    for tag, script, seed, folder, receipt in STEPS:
        w.execute(tag, script)
        details = load(w.src/(folder+'_20261219')/(receipt+'.json'))
        chain.append(dict(role=tag, script=script, source=seed, output=folder, receipt=details))
    w.finish({p.relative_to(w.root).as_posix():p.name for p in w.src.rglob('*.fbx')}, chain)


if __name__ == '__main__':
    need(sys.argv[2:] == [KEY], sys.argv)
    run(Path(sys.argv[1]))
