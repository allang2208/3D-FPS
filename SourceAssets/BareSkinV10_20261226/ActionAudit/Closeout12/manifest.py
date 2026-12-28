from pathlib import Path
import hashlib,json,sys
S=Path(__file__).resolve().parent
P=S.parents[3]
D=P/'Work/BareSkinV10_20261226/ActionAudit'
V=D/'Closeout12'
L=S/'References'
def sha(f):
    with f.open('rb')as h:return hashlib.file_digest(h,'sha256').hexdigest()
def save(p,x):p.write_text(json.dumps(x,indent=1,ensure_ascii=False),'utf8')
def load(p):return json.loads(p.read_text('utf-8-sig'))
import shutil,datetime
files=["Props/FPSPracticeTarget.cpp","FPSGAME.cpp","UI/ColdSteelWorldText.h","WorldGeneration/GrassDeform/GrassFootstepFeedbackComponent.cpp","Characters/FPSPlayerBodyAppearance.cpp","Weapons/FPSBallisticsComponent.h","Weapons/M1911SplitBolt.cpp","Production/ProductionToolEquipment.cpp","Characters/FPSBodyRifleMagazineFit.h","Characters/FPSBodyRifleMagazineFit.cpp","Characters/FPSPlayerBodyComponent.h","Characters/FPSPlayerBodyComponent.cpp","Characters/FPSPlayerBodyAnimInstance.cpp","UI/ColdSteelAmmoPresentation.cpp","Weapons/RecentWeaponReceivers.h","Weapons/M249TacticalSeat.cpp","Weapons/M249TacticalSeat.h","Weapons/PKMBipodComponent.cpp","Weapons/Unarmed/FPSUnarmedIdleComponent.cpp","Movement/FPSDodgeNetwork.cpp","Movement/FPSCharacterMovementComponent.h","Movement/FPSCharacterMovementComponent.cpp","UI/ProactiveStreamingSubsystem.cpp","Weapons/M249WristVisualAudit.cpp","FPSGAMECharacterActionPriority.cpp","FPSGAMECharacterProfile.cpp","FPSGAMECharacterInitialization.cpp","FPSGAMECharacterActionAvailability.cpp","FPSGAMECharacterViewmodel.cpp","FPSGAMECharacterWeaponState.cpp","Characters/FPSPlayerBodyEquipment.cpp","Characters/FPSPlayerBodyWeaponAssembly.cpp","Weapons/WeaponOwnershipPreloadSubsystem.h","Weapons/WeaponOwnershipPreloadSubsystem.cpp","Weapons/ArmLiveWireAudit.inl","Multiplayer/ColdSteelWeaponLoadout.cpp","Weapons/WeaponSwitchStreaming.cpp","Weapons/WeaponEquipWireAudit.cpp"]
def update():
    old=L/'installed.json'
    if (V/'Rose/published.json').exists():
        old=V/'Rose/After/installed.json'
        assert sha(old)==load(V/'Rose/published.json')['newManifest']
    for r in load(old)['by_asset']:
        if r['outputs']:assert sha(P/'Content/ColdSteelData/FirstPersonArms/V10'/r['file'])==r['sha256']
    if not (V/'installed.json').exists():shutil.copy2(old,V/'installed.json')
    dll=P/'Binaries/Win64/UnrealEditor-FPSGAME.dll'
    src=P/'Source/FPSGAME'
    sources=[src/f for f in files]
    proof=dict(module=sha(dll),dll_mtime=dll.stat().st_mtime_ns,bank_manifest=sha(old),package_manifest=sha(L/'published.json'),sources={f.relative_to(src).as_posix():sha(f) for f in sources},newer=[f.name for f in sources if f.stat().st_mtime_ns>dll.stat().st_mtime_ns])
    return proof
