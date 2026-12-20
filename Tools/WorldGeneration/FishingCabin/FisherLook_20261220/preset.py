"""Register the fisherman in the existing NPC face catalogue, without creating a level spawn or player preset."""
import os,shutil,json
from pathlib import Path
w=Path(__file__).resolve().parent
root=Path(os.getenv('FPSGAME_ROOT',str(w.parents[2] if w.parents[1].name=='Work' else w.parents[3])))
world=root/'Source/FPSGAME/WorldGeneration'
cfg=json.loads((w/'Fisher.json').read_text(encoding='utf-8-sig'))
before=Path('F:/FPSGAMEData/ArtProduction/FishingCabin/FisherLook_20261220/Before')
h=world/'FPSWorkerHeadAppearance.h'
c=world/'FPSWorkerHeadAppearance.cpp'
for file in (h,c):
 if not (before/file.name).exists():shutil.copy2(file,before/file.name)
def apply(file,contents):
 if file.read_bytes()==contents:return
 if (before/file.name).read_bytes()!=file.read_bytes():raise RuntimeError(f'Other changes in {file}')
 file.write_bytes(contents)
def add(file,anchor,code,after=False):
 raw=(before/file.name).read_bytes();tag=anchor.encode()
 assert raw.count(tag)==1
 cut=raw.index(tag)
 if after:cut=raw.index(b'\n',cut)+1
 nl=b'\r\n' if b'\r\n' in raw else b'\n'
 return raw[:cut]+code.encode().replace(b'\n',nl)+raw[cut:]
hs=add(h,'HunterLodge = 3,','\t\tFishingCabin = 4,\n',True)
fields=cfg['Face']
assert len(fields)==27 and cfg['BrowKey']=='flat_thick' and fields['EyebrowStyleId']==2
assert fields['BeardStyleId']==4 and cfg['BeardKey']=='short_full'
lines=['\t\tif (Site == EWorkerSite::FishingCabin)','\t\t{','\t\t\t// FisherLook_20261220. NPC-only settings on the shared Jason head.','\t\t\tstatic const FWorkerFaceSpec Fisher = []','\t\t\t{','\t\t\t\tFWorkerFaceSpec S;',f'\t\t\t\tS.HairKey = TEXT("{cfg["HairKey"]}");']
for key,val in fields.items():
 assert key.isidentifier() and type(val)==int and -100<=val<=100
 lines.append(f'\t\t\t\tS.Face.{key} = {val};')
lines+=['\t\t\t\tS.Face.Sanitize();','\t\t\t\treturn S;','\t\t\t}();','\t\t\treturn Fisher;','\t\t}','']
cs=add(c,'\t\tif (Site == EWorkerSite::HunterLodge) return HunterSpec;', '\n'.join(lines))
needle=b'for (uint8 Role = 0; Role < 3; ++Role)'
i=cs.index(needle,cs.index(b'void GatherWorkerHeadAssetPaths('))
cs=cs[:i]+cs[i:].replace(needle,b'for (uint8 Role = 0; Role < (Site == EWorkerSite::FishingCabin ? 1 : 3); ++Role)',1)
if any((before/p.name).read_bytes()!=p.read_bytes() and p.read_bytes()!=new for p,new in [(h,hs),(c,cs)]):raise RuntimeError('Concurrent source change')
apply(h,hs);apply(c,cs)
print('NPC face registered')
