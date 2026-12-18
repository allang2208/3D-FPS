"""Build the interactive review Index.html and atomically publish R8 source & review bundles to F: drive (preserving R1–R7 intact)."""
from pathlib import Path
import json, sys, shutil, hashlib, os, subprocess
import imageio_ffmpeg as ff

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
JOB = PRJ / 'Work' / TOOL.name
REVIEW = JOB / 'Review'
PACK = JOB / 'Animation'

def write_index():
    data = json.loads((REVIEW / 'M4A1_Timeline.json').read_text(encoding='utf8'))
    page = (TOOL / 'player.html').read_text(encoding='utf8').replace(
        '__TIMES__', json.dumps(data, ensure_ascii=False).replace('</', '<\\/'))
    (REVIEW / 'Index.html').write_text(page, encoding='utf8')
    # Create a quick 6s highlight GIF from 01_Standard (draw_first -> fire -> reload_empty)
    subprocess.run([
        ff.get_ffmpeg_exe(), '-loglevel', 'error', '-y', '-ss', '0.0', '-t', '5.5',
        '-i', str(REVIEW / '01_Standard.mp4'),
        '-filter_complex', 'fps=15,scale=640:-2:flags=lanczos,split[a][b];[a]palettegen=max_colors=160[p];[b][p]paletteuse=dither=bayer:bayer_scale=4',
        '-loop', '0', str(REVIEW / 'M4A1_Preview.gif'),
    ], check=True)
    print(f'INDEX_READY clips={len(data)}', flush=True)

def digest(f):
    with f.open('rb') as reader:
        return hashlib.file_digest(reader, 'sha256').hexdigest()

def publish_tree(folder, paths, version_label):
    folder.mkdir(parents=True, exist_ok=True)
    manifest = []
    for src_file, rel in paths:
        target = folder / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        sha = digest(src_file)
        if target.exists():
            if digest(target) != sha:
                raise FileExistsError(f'Refusing to overwrite differing file: {target}')
        else:
            with target.open('xb') as dst, src_file.open('rb') as src:
                shutil.copyfileobj(src, dst, 1024 * 1024)
        manifest.append(dict(path=rel, bytes=src_file.stat().st_size, sha256=sha))
    receipt = folder / 'Files.json'
    payload = json.dumps(dict(version=version_label, files=manifest), indent=2, ensure_ascii=False)
    if not receipt.exists():
        receipt.write_text(payload, encoding='utf8')
    print(f'PUBLISHED {folder} files={len(manifest)} bytes={sum(r["bytes"] for r in manifest):,}', flush=True)

def walk_files(folder, rel_prefix):
    for p in sorted(folder.rglob('*')):
        if p.is_file() and p.suffix not in ('.blend1', '.blend2', '.pyc', '.tmp'):
            rel = (Path(rel_prefix) / p.relative_to(folder)).as_posix() if rel_prefix else p.relative_to(folder).as_posix()
            yield p, rel

def archive():
    art = Path(os.environ.get('FPS_WEAPON_ART_ROOT', 'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons')) / 'M4A1_MW19_20261217' / 'R8'
    rev = Path(os.environ.get('FPS_WEAPON_REVIEW_ROOT', 'F:/FPSGAMEData/ArtReviews/Weapons')) / 'M4A1_MW19_20261217' / 'R8'

    publish_tree(rev, list(walk_files(REVIEW, '')), 'M4A1 MW19 R6 / R8 Review')

    art_paths = []
    art_paths.extend(walk_files(JOB / 'Model', 'Model'))
    art_paths.extend(walk_files(PACK, 'Animation'))
    art_paths.extend(walk_files(JOB / 'native', 'Source/Records'))
    for p in sorted(TOOL.iterdir()):
        if p.is_file() and p.suffix in ('.py', '.html', '.md', '.json'):
            art_paths.append((p, 'Recipe/' + p.name))
    for key in ('source.json', 'mesh.json', 'parts_meta.json'):
        kp = JOB / key
        if kp.exists():
            art_paths.append((kp, 'Source/' + kp.name))
    study_p = PRJ / 'Work/GModStudy/MW19_M4A1_20261217/study.json'
    if study_p.exists():
        art_paths.append((study_p, 'Source/study.json'))
    audit_p = REVIEW / 'ReadbackAudit.json'
    if audit_p.exists():
        art_paths.append((audit_p, 'Evidence/ReadbackAudit.json'))
    publish_tree(art, art_paths, 'M4A1 MW19 R6 / R8 Source')

if __name__ == '__main__':
    write_index()
    if '--publish' in sys.argv:
        archive()
