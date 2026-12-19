from dependencies import *
if __name__=='__main__':
    # Separate import destination. Preserve the first stage for comparison.
    output=lab/'Edit/Content'
    targets=['Weapons/PistolFamily/R3/M1911/Left/SK_N9_Manny.uasset','Weapons/PitViper2011/Integrated20261002/Single/SK_PitViper2011_Manny.uasset','Weapons/PistolGripSurface20260927/M1911/SM_M1911_GripSurface.uasset']
    for name in ('ue_m1911','ue_nightjar_n9','ue_pit_viper2011'):
        for ext in ('.uasset','.png'):targets.append('ColdSteelData/Icons/'+name+ext)
    original=json.loads((job/'inputs.json').read_text())
    for rel in targets:
        mirror(live/rel,lab/'Before/Content'/rel)
        original[rel]=digest(lab/'Before/Content'/rel)
    for p in stage.rglob('*'):
        if not p.is_file():continue
        rel=p.relative_to(stage)
        if rel.as_posix() not in targets:mirror(p,output/rel)
    for p in (live/'Weapons/PistolGripSurface20260927').rglob('*.uasset'):
        rel=p.relative_to(live)
        if rel.as_posix() not in targets:mirror(p,output/rel)
    shutil.copy2(job/'Export/ue_nightjar_n9.png',job/'Export/ue_m1911.png')
    (job/'inputs.json').write_text(json.dumps(original,indent=2))
    print('Isolated edit inputs prepared.')
