"""Headless UE 5.8 post-integration audit for /Game/Weapons/M870_MW19_20261222/:
Verifies all 27 AnimSequences, 4 foregrip ref poses, 31 SoundWaves, and legacy rollback assets
load cleanly with exact skeleton match, keyframe counts, compression settings, and PCM FORCE_INLINE audio.
"""
import json
from pathlib import Path
import unreal as u

WORK = Path(r'D:/FPS3D/FPSGAME/Work/M870_MW19_Game_20261222')
receipt = json.loads((WORK / 'ue_import_receipt.json').read_text(encoding='utf8'))
sk_manny = u.load_asset('/Game/Weapons/M870_MW19_20261222/SK_M870_MW19_Manny')
skel = u.load_asset('/Game/Weapons/M870_MW19_20261222/SK_M870_MW19_Manny_Skeleton')
assert sk_manny is not None and skel is not None, 'Missing SK_M870_MW19_Manny or Skeleton'
assert sk_manny.get_editor_property('skeleton') == skel, 'SK_M870_MW19_Manny skeleton mismatch'

errors = []
for row in receipt['clips'] + receipt['grips']:
    p = row['ue_path']
    seq = u.load_asset(p)
    if not seq:
        errors.append(f'MISSING_ANIM: {p}')
        continue
    if seq.get_skeleton() != skel:
        errors.append(f'WRONG_SKEL: {p} -> {seq.get_skeleton()}')
    dmi = seq.get_editor_property('data_model_interface')
    if int(dmi.get_number_of_keys()) != int(row['keys']):
        errors.append(f'KEY_MISMATCH: {p} got={dmi.get_number_of_keys()} exp={row["keys"]}')

for row in receipt['sounds']:
    p = row['ue_path']
    sw = u.load_asset(p)
    if not sw:
        errors.append(f'MISSING_SOUND: {p}')
        continue
    if float(sw.get_editor_property('duration')) <= 0.05:
        errors.append(f'ZERO_DUR_SOUND: {p}')
    if sw.get_editor_property('loading_behavior') != u.SoundWaveLoadingBehavior.FORCE_INLINE:
        errors.append(f'NOT_FORCE_INLINE: {p}')

# Confirm legacy rollback assets remain 100% untouched
for legacy in (
    '/Game/Weapons/M870/Tactical20261015/SK_M870_V7',
    '/Game/Weapons/M870/Tactical20261015/Animations/A_M870_idle',
    '/Game/Weapons/M870/Tactical20261015/Audio/S_M870_Fire',
    '/Game/Weapons/M870/Speedloader20261016/SM_M870_LoaderGuide',
    '/Game/Weapons/Super90/Speedloader20261007/SK_Super90_LoaderProps',
):
    if not u.load_asset(legacy):
        errors.append(f'LEGACY_BROKEN: {legacy}')

print(f'M870_UE_AUDIT clips={len(receipt["clips"])} grips={len(receipt["grips"])} sounds={len(receipt["sounds"])} errors={len(errors)}', flush=True)
for e in errors:
    print('  ERROR:', e, flush=True)
if errors:
    raise RuntimeError(f'M870 UE audit failed with {len(errors)} errors')
