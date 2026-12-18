"""Visual stock art profiles. Positions are in the local display space of existing UE meshes.
Only the cosmetic silhouette and the game's attachment frames are described here."""
# label, donor, host surface, collar transition, silhouette half-width, upper/lower land,
# swept shoulder, matched length scale, height scale and vertical rest offset.
specs=[
('M4','ue_m4a1',.55,1.90,1.55,1.59,1.63,0,1,1,0),
('M4Frost','ue_m4a1',.91,2.18,1.52,1.68,1.64,0,1,1,0),
('M4Energy','ue_m4a1',1.09,2.29,1.50,1.61,1.61,0,1,1,0),
('AKM','ue_akm',.20,1.99,1.85,1.74,2.28,0,1,1,0),
('RedRidge','red',.51,1.70,1.49,1.19,1.34,0,1,1,0),
('BlackFalcon','ue_akm',2.82,4.16,1.46,1.45,2.72,0,1,1,0),
('M16','ue_m16a2',-.12,1.41,1.87,1.89,1.89,0,1,1,0),
('A762','ue_a762',-.52,.74,1.34,2.25,2.22,0,1,1,0),
('A762Rail','ue_a762',2.17,3.56,1.42,2.09,2.08,0,1,1,0),
('SVD','ue_svd',-4.255,-2.26,1.71,1.62,3.17,-.415,1,1,0),
('SVCH','ue_svch',-.24,1.46,1.77,1.21,4.68,0,.805,.84,2.26),
('M249','ue_m249',-1.78,.28,1.63,1.41,1.57,.316,1,1,0),
('PKM','ue_pkm_lowpoly',-.21,1.06,1.58,1.72,3.27,0,1,1,0),
('LMG201','ue_lmg201',-.89,.56,1.94,2.27,3.73,0,1,1,0),
('HK416','ue_hk416',.65,1.94,1.51,1.64,1.46,0,1,1,0),
('Super90','ue_super90',.54,1.82,1.47,1.43,1.55,0,1,1,0),
('M870','ue_m870',.54,1.82,1.47,1.43,1.55,0,1,1,0),
('Saiga12K','ue_saiga12k',2.83,4.17,1.60,1.57,1.61,0,1,1,0)]
def variant(k):
 home,body=k.split('__')
 return {'iron_sturgeon_red_ridge':'RedRidge','black_falcon_chassis':'BlackFalcon','m4a1_frost_arcane_system':'M4Frost',
         'm4a1_energy_accelerator_system':'M4Energy','a762_em_rail_system':'A762Rail'}.get(body,
         {row[1]:row[0] for row in specs[::-1]}.get(home,'QBZ191'))
def package(profile,family):
 name=dict(M4='SM_SkeletonStock',M4Frost='SM_SkeletonStock',M4Energy='SM_SkeletonStock',AKM='SM_SkeletonStock',RedRidge='SM_AKM_RR_SkeletonStock',BlackFalcon='SM_SkeletonStock',A762Rail='SM_A762_skeleton').get(profile,'SM_'+profile+'_skeleton')
 return '/Game/Weapons/SkeletonFamily20261218/'+profile+'/'+name
