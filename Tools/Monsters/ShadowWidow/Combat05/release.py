"""Record versions for a non-destructive handoff. Never replace shared files from snapshots."""
import os,json,shutil,hashlib
from pathlib import Path
p=Path(os.environ['SW_PROJ']);m=Path(os.environ['SW_SRC']);h=Path(os.environ['SW_HOST']);r=Path(os.environ['SW_DIR']);t=Path(os.environ['SW_TOOL']);d=Path(os.environ['SW_REVIEW'])
def file(f):
 with f.open('rb') as fp:v=hashlib.file_digest(fp,'sha256').hexdigest()
 return dict(logical=str(f),physical=str(f.resolve()),size=f.stat().st_size,sha256=v)
names=['ShadowWidowLord.h','ShadowWidowLord.cpp','ShadowSutureGeometry.h','ShadowSuture.inl','ShadowSundialGeometry.h','ShadowSundial.inl','ShadowVeilGeometry.h','ShadowVeil.inl','ShadowCinder.inl','ShadowContacts.h','ShadowRitualSound.inl','MonsterCombatComponent.cpp']
files=[m/n for n in names]+[m.parent/'Skills/FPSFireballProjectile.cpp',p/'Docs/Monsters/ShadowWidowCombat0520261220.md']
tools=['README.md','Listen.html','audition.py','mix.py','cinder.py','bake.py','export.py','author.py','donors.py','contacts.cpp','audit.cmd','release.py']
files.extend(t/n for n in tools)
saved=[]
for src in files:
 target=r/'Release'/src.relative_to(p)
 target.parent.mkdir(parents=True,exist_ok=True)
 shutil.copyfile(src,target);saved.append(file(target))
manifest=json.loads((h/'Published.json').read_text(encoding='utf-8-sig'))
assets=[file(p/'Content/Monsters/MineZombies/ShadowWidow'/n) for n in manifest['Files']]
logs=[file(h/n) for n in ['Link.log','ContactMath.log','ContactMathFinal.log','Final.log','Completed.log','Closed.log'] if (h/n).is_file()]
out=dict(version='ShadowWidow-Combat-V3-20261220',previous='ShadowWidow-Veil-V2',files=saved,published=assets,
 recording=[file(x) for x in [r/'provenance.json',r/'Export/A_SW_Cinder04.fbx',r/'Master/SW_Cinder04.blend',*sorted((r/'Masters').glob('*.wav'))]],
 recovery=[file(x) for x in sorted((r/'Before').glob('*')) if x.is_file()],audit=logs,audition=file(d/'ShadowWidowAudio.zip'),
 linked=os.environ['SW_LINK_RESULT'],pie=False,multiplayer_session=False,
 restore='Restore by merging just the Shadow Widow changes from Before. Preserve any later edits of shared FPSFireballProjectile.cpp and MonsterCombatComponent.cpp. The new animation and sixteen mono sound waves have no previous package. No donor removed.')
(h/'Release.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(h/'Release.json',flush=True)
