"""Restore the approved rollback set to a NEW, standalone directory. Never write into production."""
import hashlib, json, sys, zipfile
from pathlib import Path


def digest(file):
    with file.open('rb') as fh:
        return hashlib.file_digest(fh, 'sha256').hexdigest()


def need(valid, reason):
    if not valid:
        raise RuntimeError(str(reason))


def restore(source, fresh):
    source = source.resolve()
    fresh = fresh.absolute()
    need(fresh.resolve() == fresh and not fresh.exists(), fresh)
    fresh.mkdir(parents=True, exist_ok=False)
    paths = set()
    for basename, stem in [('Originals', ''), ('Master', 'master-')]:
        zip_path = source / (basename + '.zip')
        manifest = source / (stem + 'manifest.json')
        proof = json.loads((source / (stem + 'verified.json')).read_bytes())
        need(proof['id'] == 'SC-SPIRE-R01' and digest(manifest) == proof['manifestSHA256']
             and digest(zip_path) == proof['sha256'], basename)
        entries = json.loads(manifest.read_bytes())
        with zipfile.ZipFile(zip_path) as z:
            need(len(z.namelist()) == len(entries) and set(z.namelist()) == set(entries), basename)
            for name, info in entries.items():
                rel = Path(name)
                need(not rel.is_absolute() and '..' not in rel.parts and ':' not in name and
                     rel.parts[0] in {'Project', 'FData'} and name not in paths, name)
                dst = fresh / rel
                need(dst.resolve().is_relative_to(fresh), dst)
                dst.parent.mkdir(parents=True, exist_ok=True)
                with z.open(name) as src, dst.open('xb') as out:
                    while data := src.read(1 << 20):
                        out.write(data)
                need(dst.stat().st_size == info['bytes'] and digest(dst) == info['sha256'], dst)
                paths.add(name)
    print(len(paths), 'recovered members. Project/ is the project root and FData/ the external storage root.')


if __name__ == '__main__':
    need(len(sys.argv) == 3, 'restore.py folder-containing-both-volumes NEW-directory')
    restore(Path(sys.argv[1]), Path(sys.argv[2]))
