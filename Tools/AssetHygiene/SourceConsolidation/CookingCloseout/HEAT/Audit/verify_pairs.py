"""Recheck only this exact set of accepted UE 5.8 source/FBX pairs."""
from pathlib import Path
import subprocess,sys,json,re
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
def main():
    if ROOT!=Path.cwd() or len(sys.argv)!=2 or not re.fullmatch('[A-Za-z0-9_-]{1,48}',sys.argv[1]):
        raise ValueError('Run at FPSGAME root with a new batch label')
    name=sys.argv[1]+'.json'
    target=ROOT/'Work/CookClose-01a2cd38'/name
    if target.exists() or target.resolve()!=target:
        raise FileExistsError(target)
    pinned=json.loads((HERE/'pairs.json').read_bytes())['pairs']
    subprocess.run([sys.executable,'-B','-I','-X','utf8',str(HERE/'reconcile.py'),name],cwd=ROOT,check=True)
    run=json.loads(target.read_bytes())
    observed={k:dict(package=v['packageSHA256'],recordedMD5=v['importMD5'],fileMD5=v['currentMD5'],
                  lods=[z['sha256']for z in v['lods']],sourceGeometry=[z['ueRawMeshDescriptionSHA256']for z in v['lods']])
              for k,v in run['assets'].items()}
    if pinned!=observed or run['passed'] is not True:
        raise RuntimeError('New edition or changed import. The existing closeout does not cover these files.')
    print('Both source and package fingerprints confirmed for the registered revision.')
if __name__=='__main__':
    main()
