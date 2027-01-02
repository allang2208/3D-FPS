"""Repack the six original scans without opening UE or writing active paths."""
import argparse, hashlib, json, subprocess, sys, zipfile, shutil
from pathlib import Path
from PIL import Image
here = Path(__file__).resolve().parent

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def check(value, reason):
    if not value:
        raise ValueError(str(reason))

def build(project, dest):
    dest = dest.absolute()
    project = project.absolute()
    check(dest.resolve() == dest and not dest.exists() and dest.is_relative_to(project/'Work'), dest)
    catalog = json.loads((here/'index.json').read_bytes())
    for folder in ['Content','Saved','SourceAssets','Binaries']:
        check(not dest.is_relative_to(project/folder), folder)
    dest.mkdir(parents=True)
    for key, expected in catalog['sources'].items():
        source = project / key
        check(source.resolve() == source and source.is_relative_to(project/'SourceAssets') and '..' not in Path(key).parts, source)
        output = dest / key
        output.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,output)
        check(sha(output) == expected, source)
    # Check every packed member. Keep channels in their original archives.
    for archive, members in catalog['archives'].items():
        with zipfile.ZipFile(dest/archive) as z:
            check(set(members) == set(z.namelist()),archive)
            for member, digest in members.items():
                check(hashlib.sha256(z.read(member)).hexdigest() == digest, member)
    for recipe in catalog['recipes']:
        script = dest / recipe
        (script.parent/'Receipts').mkdir(exist_ok=True)
        subprocess.run([sys.executable,'-I','-B','-X','utf8',str(script)],check=True,cwd=dest)
    result = {}
    for key, expected in catalog['products'].items():
        path = dest / key
        same_bytes = sha(path) == expected['sha256']
        row = {'sameBytes':same_bytes,'sha256':sha(path)}
        if path.suffix.lower() == '.png':
            with Image.open(path) as image:
                row.update(pixels=hashlib.sha256(image.tobytes()).hexdigest(),size=list(image.size),mode=image.mode)
            check(all(row[k] == expected[k] for k in ('size','mode','pixels')),key)
        else:
            check(same_bytes,key)
        result[key] = row
    (dest/'output.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print('Repacked',len(result),'files in',dest)
    return result

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output',type=Path,required=True,help='Fresh output directory below Work')
    build(here.parents[3],cli.parse_args().output)
