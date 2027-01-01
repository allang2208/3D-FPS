"""Run from Blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P export.py -- job recipe approved sourceassets output."""
import bpy, sys, types, json, shutil, hashlib, collections
from pathlib import Path
from io_scene_fbx import parse_fbx
job,recipe,approved,sourceassets,out = (Path(v).resolve() for v in sys.argv[sys.argv.index('--')+1:])
out.mkdir(parents=True, exist_ok=False)
paths=sys.modules['paths715']=types.ModuleType('paths715')
paths.assets=out
paths.job=job
paths.source=sourceassets/'DanWesson715PalmClearance20260915/DanWesson715_PalmClearance_Editable.blend'
paths.detail=sourceassets/'DanWesson715Detail20260914/Textures'
paths.model='SK_DW715_Manny'
paths.arms='SK_Manny_Arms_Export'
shutil.copytree(approved/'Audio',out/'Audio')
code=recipe/'master.py'
# Preserve the shared Manny library when moving the output away from PalmClearance.
program=code.read_text(encoding="utf-8")
if program.count("relative_remap=False")!=1:
    raise ValueError("Review changed save operation")
program=program.replace("relative_remap=False","relative_remap=True")
exec(compile(program,str(code),'exec'),{'__name__':'__main__','__file__':str(code)})
def fingerprint(path):
    root,_=parse_fbx.parse(str(path))
    payload=collections.defaultdict(list)
    def visit(node):
        if node.id in (b'Vertices',b'PolygonVertexIndex',b'Normals',b'UV',b'UVIndex',b'Weights',b'Indexes',b'KeyTime',b'KeyValueFloat',b'Transform',b'TransformLink',b'Materials'):
            payload[node.id.decode()].append(hashlib.sha256(node.props[0].tobytes()).hexdigest())
        for child in node.elems:
            visit(child)
    visit(root)
    return {k:sorted(v) for k,v in payload.items()}
rows=[]
for p in sorted((out/'FBX').rglob('*.fbx')):
    data=fingerprint(p)
    original=fingerprint(approved/p.relative_to(out))
    rows.append(dict(name=p.name,arrays={k:len(v) for k,v in data.items()},diff=[k for k in data.keys()|original.keys() if data.get(k)!=original.get(k)],digest=hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()))
(out/'export-proof.json').write_text(json.dumps(dict(files=rows,source=str(paths.source),detail=str(paths.detail),audio=str(approved/'Audio'),libraries=[lib.filepath for lib in bpy.data.libraries],unpacked=[im.filepath for im in bpy.data.images if im.source=='FILE' and not im.packed_file]),indent=2))

if len(rows)!=12 or any(r['diff'] or not r['arrays'] for r in rows):
    raise RuntimeError("Review FBX payload differences")
for lib in bpy.data.libraries:
    if not Path(bpy.path.abspath(lib.filepath)).is_file():
        raise FileNotFoundError(lib.filepath)
