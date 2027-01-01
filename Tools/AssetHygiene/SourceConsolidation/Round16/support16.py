"""Supplementary, shared protected inputs discovered by tracing production receipts."""
from r16 import *
SEAL='RearGripLowerSealAudit_20261229'
SEALS=W/'RearGripUnifiedStandard_20261225'
PR='PrismUniform_20261223'
def extras(g):
    if g=='C-06':
        roots=[U/SEAL,U/'RearGripUGR2_Rifles',U/'RearGripUGR2_V63',SEALS/'LowerSealAudit_20261229']
        other=list((SEALS/'Textures_V63').glob('*akm_firelance*'))
    else:
        roots=[U/PR,W/PR]
        other=[UE/'Weapons/Super90_MW22_20261222/Grips/A_Super90_MW22_grip_prism.uasset']
    return {rel(p):p for p in [*other,*[v for d in roots for v in files(d) if '__pycache__'not in v.parts and v.suffix!='.pyc']]}
def baseline(g):
    rec=receipt(g);support=receipt(g,'inputs-');require(not set(rec)&set(support),'dup')
    return {**rec,**support}
if __name__=='__main__':
    for g in GUN:archive(g,'Inputs',extras(g))
