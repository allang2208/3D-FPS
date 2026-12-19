"""Versioned production source and integration receipts. Do not copy shared maps, binaries or unrelated job caches."""
from publish import *
dest=Path(os.environ.get('FPS_WEAPON_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))/tool.name/'Game_R3'
manifest=[]
def add(p,relative):
    sha=digest(p)
    install(p,dest/relative,sha)
    manifest.append(dict(path=relative.as_posix(),sha256=sha,bytes=p.stat().st_size))
for folder in ['Export','BeforeCatalog']:
    for p in sorted((job/folder).rglob('*')):
        if p.is_file():add(p,p.relative_to(job))
for p in sorted(tool.iterdir()):
    if p.is_file() and p.suffix in ('.py','.ps1','.md'):add(p,Path('Recipe')/p.name)
for name in ['catalog.json','published.json','ue_import.json','build_receipt.json']:
    add(job/name,Path(name))
build=json.loads((job/'build_receipt.json').read_text(encoding='utf-8-sig'))
add(Path(build['log']),Path(build['log']).relative_to(job))
for p in sorted((proj/'Source/FPSGAME').rglob('*')):
    if not p.is_file() or p.suffix not in ('.h','.cpp'):continue
    if p.name in {'FPSGAMECharacter.h','FPSGAMECharacterRuntimePrivate.h','FPSGAMECharacterActionPose.cpp','FPSGAMECharacterFiring.cpp','FPSGAMECharacterInput.cpp','FPSGAMECharacterReloadInput.cpp','FPSGAMECharacterWeaponState.cpp','FPSGAMECharacterCamera.cpp','FPSGAMECharacterProfile.cpp','FPSBodySinglePistolSource.h','FPSPlayerBodyPistolMagazine.cpp','ColdSteelPistolAuthority.cpp','ColdSteelPistolRecovery.cpp','ColdSteelSharedContainers.cpp','ColdSteelSharedInventorySubsystem.cpp','ColdSteelProfileItems.cpp','ColdSteelInventoryRules.cpp','ColdSteelAmmoRuntime.cpp','ColdSteelInventoryTypes.h','ColdSteelProfileRuntime.cpp','ColdSteelShopModel.cpp','ColdSteelWarehouseModel.cpp','ColdSteelWeaponIcons.cpp','ColdSteelWeaponIconCatalogCommandlet.cpp','ColdSteelIconResources.cpp','ColdSteelPickupStudio.cpp','ColdSteelPickupWeapon.cpp','DesignFolioReader.cpp','M4StandalonePreview.cpp','WeaponOwnershipPreloadSubsystem.cpp','PistolFamilyR3.h','PistolDualEquipment.cpp','PistolDualWieldComponent.h','PistolDualWieldComponent.cpp','PistolDualWieldCombat.cpp','PitViper2011WeaponAssets.h','LonePistolTwoHandAssets.h','M1911WeaponAssets.h','DesertEagleAssets.h','NightjarAssets.h','WeaponReloadStages.h','WeaponReloadStages.cpp','M1911MagazineVisual.cpp','M1911AttachmentVisual.cpp','OffhandShieldPistolBrace.h','FPSGunplayAnimInstance.cpp'}:
        add(p,Path('IntegrationSnapshot')/p.relative_to(proj))
payload=json.dumps(dict(version='PistolFamily Game R3',files=manifest),ensure_ascii=False,indent=2)
receipt=dest/'Files.json'
if not receipt.exists():receipt.write_text(payload,encoding='utf8')
print('Archived',dest,len(manifest),sum(row['bytes'] for row in manifest))
