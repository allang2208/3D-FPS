"""Recreate this dedicated grip offline from retained inputs. Never run a publisher."""
from pathlib import Path
import os,sys,hashlib,json,subprocess,argparse
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_bytes())
def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('output',type=Path)
    cli.add_argument('--source',type=Path,help='Directory containing master.npz and protect.npy')
    cli.add_argument('--blender',default='blender')
    args=cli.parse_args()
    info=read(HERE/'edition.json')
    recipe=read(HERE/'near.json')
    m=args.source or (Path(os.getenv('FPSGAME_DATA_ROOT',info['dataRoot']))/info['author']).parent
    out=args.output.absolute()
    if out.exists() or out.resolve()!=out or out.is_relative_to(m.resolve()) or '..' in out.parts:
        raise RuntimeError('Supply a new, empty output path on a physical drive, outside the author directory')
    for path,expected in [(m/'master.npz',recipe['master']),(m/'protect.npy',recipe['anchors']),
            (HERE.parents[1]/'WorldGeneration/MinerDetailR1_20270101/meshoptimizer_1_3_0/meshopt_simplifier.mjs',read(HERE/'isolated.json')['solver'])]:
        if sha(path)!=expected:raise RuntimeError(f'Input revision drift {path}')
    out.mkdir(parents=True)
    subprocess.run([sys.executable,'-B','-I',HERE/'fit.py',m/'master.npz',out/'fit',m/'protect.npy'],check=True)
    if sha(out/'fit/model.npz')!=recipe['model']:
        raise RuntimeError('Geometry has changed. Preserve this version and review inputs.')
    subprocess.run([args.blender,'--background','--factory-startup','--disable-autoexec','--python-exit-code','7','-P',HERE/'author.py','--',out/'fit/model.npz',out/'export'],check=True)
    if sha(out/'export/grip.meshzip')!=read(HERE/'isolated.json')['model']['files']['grip.meshzip']:
        raise RuntimeError('Independent geometry streams differ from the edition.')
    print('Saved offline sources in',out/'export')
if __name__=='__main__':main()
