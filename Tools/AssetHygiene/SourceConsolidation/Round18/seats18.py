"""Current magazine meshes including HK416's three sealed standalone parts."""
from paths18 import GUN
SEATS={'AR03':['AttachmentFinish20260913/M4/Meshes/SM_M4_LargeDrum','M4GridUnified20260919/SM_M4_ExtMag40_Grid','M4/EnergyAccelerator_20261213/Attachments/SM_M4_EnergyAccel_Magazine','M4/EnergyAccelerator_20261213/Attachments/SM_M4_EnergyAccel_ExtMagazine'],
'AR04':['HK416/CommonAttachments20260930/Meshes/SM_HK416_ext_mag','HK416/Reworked20260930/Attachments/SM_HK416_factory_magazine','HK416/CommonAttachments20260930/Meshes/SM_HK416_large_drum'],
'AR05':['QBZ191/Attachments20260913/SM_QBZ191_drum','QBZ191/Obsidian20261216/SM_QBZ191_OBS_Magazine','ExtMagRemodel20260919/SM_ExtMag_QBZ40_Remodel'],
'AR06':['M16A2/UniversalAttachments20260920/Meshes/SM_M16_ext_mag','M16A2/UniversalAttachments20260920/Meshes/SM_M16_large_drum'],
'AR07':['ASH12/MagazineFinish20260919/SM_ASH12_ExtMag30_Finish']}
for k0,x in SEATS.items():x.append('DroppedMagazines_20261218/SM_DropMag_'+GUN[k0].lower())
