"""Separate single, left, mixed, dedicated-pair and MW19 hosts. Keep equal filenames distinct."""
from paths19 import *
from pathlib import Path
import hashlib,re
AKIMBO='DualAkimboMW19_20261220'
REVOLVERS='DualRevolversMW19_20261220'
FAMILY='PistolFamily/R3'
SHORT={'HG01':'M1911','HG02':'PitViper2011','HG03':'G18','HG04':'DesertEagle','HG05':'DW715','HG06':'RSH12'}
SINGLE={'HG01':'PistolFamily/R3/M1911/Single/SK_N9_Manny','HG02':'PitViper2011/Integrated20261002/Single/SK_PitViper2011_Manny',
'HG03':'G18/X13_R2_20261218/Single/SK_G18_Manny','HG04':'DesertEagle/R13/Single/SK_DE50_Manny','HG05':'DanWesson715/Chrome20260914/SK_DW715_Manny','HG06':'RSH12/Native71520261003/single/SK_RSH12_Manny'}
FOLDERS={
'HG01':['NightjarN9/R5/Single/Animations',FAMILY+'/M1911',FAMILY+'/Melee_20261219/M1911','M1911/RevolverInspect20260927','M1911/QuickCombat20260919'],
'HG02':[FAMILY+'/PitViper2011',FAMILY+'/Melee_20261219/PitViper2011','PitViper2011/Integrated20261002','PitViper2011/LeftTwoHand20261020'],
'HG03':['G18/X13_R2_20261218','G18/DualActions_20261218','G18/DualSpinR3_20261218','G18/Pulse18_20261229','G18/Drum50_20261003'],
'HG04':['DesertEagle/R12/Single','DesertEagle/R13','DesertEagle/QuickMelee_20261218','DesertEagle/TacticalSprint_20261228',FAMILY+'/DesertEagle',FAMILY+'/Melee_20261219/DesertEagle'],
'HG05':['DanWesson715/'+n for n in ('BasiliskR2','BasiliskFullR1','PalmClearance20260915','LeftRecovery20260914','QuickCombat20260918','Upgrade20260914')]+['PistolDualWield20260914/DW715','DualPistolQuickCombat20260920/SpinRecoveryV5/DW715','PistolLeftTwoHand20261020/DW715'],
'HG06':['RSH12','PistolLeftTwoHand20261020/RSH12']}
def roots(g):
    k=SHORT[g]
    return [GUN[g],(AKIMBO if g<'HG05' else REVOLVERS)+'/'+k]+{
    'HG01':['NightjarN9/R5',FAMILY+'/M1911',FAMILY+'/Melee_20261219/M1911','PistolDualWield20260914/M1911','PistolLeftTwoHand20261020/M1911','DualPistolQuickCombat20260920/SpinRecoveryV5/M1911',AKIMBO+'/Audio','PistolSharedAudio20261002'],
    'HG02':[FAMILY+'/PitViper2011',FAMILY+'/Melee_20261219/PitViper2011'],
    'HG03':['PistolLeftTwoHand20261020/G18'],
    'HG04':[FAMILY+'/DesertEagle',FAMILY+'/Melee_20261219/DesertEagle'],
    'HG05':[REVOLVERS+'/Audio',*FOLDERS[g][-3:]],
    'HG06':['PistolLeftTwoHand20261020/RSH12']}[g]
def key(s):
    return Path(s).name[:68]+'_'+hashlib.sha256(s.encode()).hexdigest()[:10]
def allpaths(g,d):
    groups={'rig':set(),'static':set(),'animation':set(),'sound':set()}
    n=GUN[g];alias=SHORT[g];dual=(AKIMBO if g<'HG05' else REVOLVERS)+'/'+alias
    def names(root,mask):return [p.relative_to(d).with_suffix('').as_posix()for p in (d/root).rglob(mask+'.uasset')]
    def rig(q):
        if not re.search('Physics|Skeleton|_SKEL',q,re.I):groups['rig'].add(q)
    rig(SINGLE[g])
    for f in [dual,*{'HG01':[FAMILY+'/M1911','M1911/SplitBolt_20261227','M1911/DeadeyeBounty_20261227'],'HG02':[n],'HG03':['G18/X13_R2_20261218','G18/Pulse18_20261229'],'HG04':[FAMILY+'/DesertEagle','DesertEagle/FerroMKIV_20261228','DesertEagle/SovereignPyre_20261227'],'HG05':['PistolDualWield20260914/DW715'],'HG06':['RSH12/Native71520261003']}[g]]:
        for p in names(f,'SK_*'):rig(p)
    for f in [dual,*FOLDERS[g]]:
        for p in names(f,'A_*'):groups['animation'].add(p)
    for f in [n,*{'HG01':['NightjarN9/R5',AKIMBO+'/Audio','PistolSharedAudio20261002'],'HG05':[REVOLVERS+'/Audio']}.get(g,[])]:
        for z in ('S_*','SW_*'):
            for p in names(f,z):groups['sound'].add(p)
    for p in names(n,'SM_*'):
        if re.search('(?:mag|drum|loader|grip|cylinder|hammer|optic|trigger|Drum50|MarkerLauncher)',Path(p).name,re.I):groups['static'].add(p)
    if g<'HG05':
        groups['static'].update(names('DualPistolMagazineDrop20261022','SM_'+alias+'_*'))
        groups['static'].add('DroppedMagazines_20261218/SM_DropMag_'+GID[g][3:])
    else:groups['static'].update(names('DualRevolverReload20261022','SM_'+alias+'_*'))
    if g=='HG01':groups['static'].update(names('NightjarN9/R5','SM_*Mag*'))
    return {k0:sorted(v)for k0,v in groups.items()}
