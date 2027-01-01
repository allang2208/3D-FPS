from assets19 import *
def extra(g,root):
    body=GUN[g]
    cues={'HG01':'SB2_MicroReflex|Polymer_Long|Polymer_Standard','HG02':'SICompensator|PitViper2011_flashlight|PitViper2011_laser','HG03':'P18_|G18_laser','HG04':'Ferro|RedSpine|DesertEagle_multi_caliber_suppressor|GoldCore|GoldPillar|GoldShockRing|GoldCrosshair|GoldSpark','HG05':'handgun_scope_2x|target_muzzle_weight|compact_compensator|muzzle_brake','HG06':'QuickDraw|HeavyGrip|MuzzleBrake|Rail_|PSOReceiverShoe|_PSO1|_angled|_canted|_vertical|_prism|_Cartridge|Suppressor'}[g]
    skip=set(allpaths(g,root)['static'])
    out={p.relative_to(root).with_suffix('').as_posix()for p in (root/body).rglob('SM_*.uasset')if re.search(cues,p.stem,re.I)}
    if g=='HG01':out.add('PistolFamily/R3/M1911/SM_M1911_Ext')
    return sorted(out-skip)
def tactics(g,root):
    return sorted(p.relative_to(root).with_suffix('').as_posix()for p in (root/'PistolTactical20261218'/SHORT[g]).rglob('A_*.uasset'))
