"""Compile the touched editor translation units into an isolated directory while the editor holds its DLL."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import re,subprocess,sys
tool=Path(__file__).resolve().parent;project=tool.parents[1]
units=["FPSGAMECharacter.cpp","FPSGAMECharacterActionPose.cpp","FPSGAMECharacterActionAvailability.cpp","FPSGAMECharacterCamera.cpp","FPSGAMECharacterAssetsAudio.cpp","FPSGAMECharacterInput.cpp","FPSGAMECharacterInitialization.cpp","FPSGAMECharacterFiring.cpp","FPSGAMECharacterWeaponState.cpp","FPSGAMECharacterReloadInput.cpp","FPSGAMECharacterProfile.cpp","FPSPlayerBodyPistolMagazine.cpp","FPSPlayerBodyEquipment.cpp","ColdSteelPistolRecovery.cpp","ColdSteelPistolAuthority.cpp","FPSGunplayAnimInstance.cpp","GunsmithSystem.cpp","M4StandalonePreview.cpp","M4GunsmithPreview.cpp","ColdSteelIconResources.cpp","ColdSteelPickupWeapon.cpp","ColdSteelPickupStudio.cpp","ColdSteelShopModel.cpp","ColdSteelProfileRuntime.cpp","ColdSteelWeaponIconCatalogCommandlet.cpp","PistolDualWieldComponent.cpp","PistolDualWieldCombat.cpp","DesignFolioReader.cpp","ColdSteelWarehouseModel.cpp","PistolDualEquipment.cpp","ColdSteelWeaponIcons.cpp","WeaponOwnershipPreloadSubsystem.cpp","WeaponReloadStages.cpp"]
mod=project/'Intermediate/Build/Win64/x64/UnrealEditor/Development/FPSGAME'
dest=project/'Work'/tool.name/'Native'
dest.mkdir(exist_ok=True)
vs=Path('C:/Program Files/Microsoft Visual Studio/2022/Community/VC/Tools/MSVC/14.44.35207/bin/Hostx64/x64')
cwd='E:/Program Files (x86)/UE_5.8/Engine/Source'
def build(unit):
    rsp=mod/(unit+'.obj.rsp')
    if not rsp.exists():return (unit,'No response')
    lines=rsp.read_text(encoding='utf-8-sig').splitlines()
    opts=[]
    for l in lines:
        if l.startswith(('/experimental:log','/sourceDependencies')):continue
        if l.startswith('/Fo'):l='/Fo"'+(dest/(unit+'.obj')).as_posix()+'"'
        opts.append(l)
    response=dest/rsp.name
    response.write_text('\n'.join(opts)+'\n',encoding='utf8')
    out=dest/(unit+'.log')
    with out.open('wb') as log:ret=subprocess.run([str(vs/'cl.exe'),'@'+str(response)],cwd=cwd,stdout=log,stderr=subprocess.STDOUT).returncode
    print(unit,ret,flush=True)
    return (unit,ret)
with ThreadPoolExecutor(4) as p:failed=[x for x in p.map(build,sys.argv[1:] or units) if x[1]]
print(failed)
if failed:sys.exit(1)
