"""Restore selected 725 trash entries to a new directory. No implicit writes to production."""
import argparse, hashlib, json, zipfile
from pathlib import Path, PurePosixPath

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("trash", type=Path, help="folder with verified.json, manifest.json and retired.zip")
    ap.add_argument("dest", type=Path, help="new empty review directory")
    ap.add_argument("prefix", nargs="+", help="manifest root or root/subfolder")
    args = ap.parse_args()
    raw = (args.trash/"manifest.json").read_bytes()
    proof = json.loads((args.trash/"verified.json").read_text('utf-8-sig'))
    if hashlib.sha256(raw).hexdigest().upper() != proof["manifest"]:
        raise SystemExit("Manifest mismatch")
    plan = json.loads(raw.decode('utf-8-sig'))
    chosen = []
    for row in plan["files"]:
        key = row['root']+'/'+row['rel']
        if not any(key == p.rstrip('/') or key.startswith(p.rstrip('/')+'/') for p in args.prefix):
            continue
        parts = PurePosixPath(key).parts
        if not parts or '..' in parts or any(':' in p or '/' in p or chr(92) in p for p in parts):
            raise ValueError(key)
        chosen.append((row, parts))
    if not chosen:
        raise SystemExit("No matching files")
    args.dest.mkdir(parents=True, exist_ok=False)
    base = args.dest.resolve()
    with zipfile.ZipFile(args.trash/'retired.zip') as z:
        for row, parts in chosen:
            path = base.joinpath(*parts)
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.resolve().is_relative_to(base): raise ValueError(path)
            info = z.getinfo(row['entry'])
            if info.file_size != row['n']: raise ValueError(path)
            h = hashlib.sha256()
            with z.open(info) as src, path.open('xb') as out:
                while True:
                    block = src.read(1024*1024)
                    if not block: break
                    h.update(block)
                    out.write(block)
            if h.hexdigest().upper() != row['sha256']: raise ValueError(path)
    print("Recovered", len(chosen), "files to", base)

if __name__ == "__main__":
    main()
