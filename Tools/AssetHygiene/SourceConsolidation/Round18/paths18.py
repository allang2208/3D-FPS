"""Actual scoped weapon path bindings. No editor dependencies."""
GUN={'AR03':'M4A1','AR04':'HK416','AR05':'QBZ191','AR06':'M16A2','AR07':'ASH12'}
GID={k:'ue_'+v.lower()for k,v in GUN.items()}
BATCH='RifleCloseout-20261231-2245'
RIGS={
'AR03':{'factory':'M4HK416Replica/SK_M4_FoldingSights_HK416','frost':'M4/FrostArcane_20261213/SK_M4_FrostArcane_HK416','energy':'M4/EnergyAccelerator_20261213/SK_M4_EnergyAccelerator_HK416'},
'AR04':{'factory':'HK416/Reworked20260930/SK_HK416_Manny','silent':'HK416/SilentHunter_20261214/SK_HK416_SilentHunter_Manny','hydraulic':'HK416/HeavyHydraulic_20261214/SK_HK416_HeavyHydraulic_Manny'},
'AR05':{'factory':'QBZ191/RearGrip20260913/SK_QBZ191_Manny','obsidian':'QBZ191/Obsidian20261216/SK_QBZ191_Obsidian_Manny','argent':'QBZ191/Argent20261217/SK_QBZ191_Argent_Manny'},
'AR06':{'OT':'M16A2/Gameplay20260919/SK_M16_Manny','DV':'M16A2/DawnVerdict_20261214/SK_M16_DawnVerdict_Manny','AO':'M16A2/AstralOrrery_20261215/SK_M16_AstralOrrery_Manny'},
'AR07':{'OT':'ASH12/Surface20260919/SK_ASH12_Surface','EX':'ASH12/EclipseX_R3/SK_ASH12_EclipseX_Manny','RL':'ASH12/RoseLine_R3/SK_ASH12_RoseLine_Manny'}}
BANKS={k:'M4A1_MW19_R8/'+n for k,n in list(GUN.items())[:3]}
BANKS.update(AR06='M16A2/MW19_R1',AR07='ASH12/Oden_R1')
AUDIO={'AR03':['M4A1_MW19_R8/Audio','M4OriginalAudio20260913','RifleSuppressedAudio20261015/M4','M4/EnergyAccelerator_20261213/Audio'],
 'AR04':['HK416'],'AR05':['FreeFirearmAudio20260913'],'AR06':['M16A2'],'AR07':['ASH12']}
COUNTS={'AR03':38,'AR04':38,'AR05':38,'AR06':636,'AR07':168}
def sound_files(k,root):
    for folder in AUDIO[k]:
        for p in sorted((root/folder).rglob('*.uasset')):
            if not p.name.startswith(('S_','SW_')):continue
            if k=='AR05'and 'QBZ191'not in p.name:continue
            yield p
def animation_files(k,root):
    return sorted((root/BANKS[k]).rglob('A_*.uasset'))
