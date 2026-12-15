#include "MineWeakpointAuditCommandlet.h"
#include "../Monsters/MagicCrystalObelisk.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SphereComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "Misc/ScopeExit.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"

int32 UMineWeakpointAuditCommandlet::Main(const FString& Params)
{
    const auto Options=UWorld::InitializationValues().CreatePhysicsScene(true).CreateNavigation(false)
        .CreateAISystem(false).AllowAudioPlayback(false).RequiresHitProxies(false)
        .ShouldSimulatePhysics(false).SetTransactional(false);
    auto* World=UWorld::CreateWorld(EWorldType::Game,false,TEXT("MineWeakpointAudit"),nullptr,true,ERHIFeatureLevel::Num,&Options);
    if (!World) return 2;
    ON_SCOPE_EXIT { World->DestroyWorld(false); };
    FActorSpawnParameters Spawn;
    Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    Spawn.CustomPreSpawnInitialization=[](AActor* A){CastChecked<ACharacter>(A)->AutoPossessAI=EAutoPossessAI::Disabled;};
    auto* Tower=World->SpawnActor<AMagicCrystalObelisk>(AMagicCrystalObelisk::StaticClass(),FVector(800,-250,360),FRotator::ZeroRotator,Spawn);
    if (!Tower) return 2;
    auto* Crystal=Cast<USceneComponent>(Tower->GetDefaultSubobjectByName(TEXT("FloatingCrystal")));
    auto* Combat=Tower->FindComponentByClass<UMonsterCombatComponent>();
    if (!Crystal || !Combat) return 2;
    int32 Errors=0,Checks=0;
    auto Check=[&](bool OK,const TCHAR* Label)
    {
        ++Checks;
        if (!OK) ++Errors;
        UE_LOG(LogTemp,Display,TEXT("[MineEye] %s %s"),OK?TEXT("PASS"):TEXT("FAIL"),Label);
    };
    // Trace the real capsule with a low player viewpoint and a short sweep.
    // Rebuild the same contact without a component, as in remote settlement.
    const auto Probe=[&](FVector Start,FVector Aim,bool Expected,const TCHAR* Label)
    {
        FHitResult Hit;
        const FVector End=Aim+(Aim-Start).GetSafeNormal()*280.;
        const FCollisionQueryParams Query(SCENE_QUERY_STAT(MineEyeAudit),true);
        const bool Found=World->LineTraceSingleByChannel(Hit,Start,End,ECC_Visibility,Query)&&Hit.GetActor()==Tower;
        bool OK=Found && ColdSteelSkills::IsCriticalHit(Hit)==Expected;
        if (Found)
        {
            Hit.Component=nullptr;
            Hit.BoneName=Expected?NAME_None:FName(TEXT("Head"));
            Hit.TraceEnd=Hit.ImpactPoint;
            OK &= Combat->ResolveNetworkHit(Hit,0.) && ColdSteelSkills::IsCriticalHit(Hit)==Expected;
        }
        FHitResult Sweep;
        OK &= World->SweepSingleByChannel(Sweep,Start,End,FQuat::Identity,ECC_Visibility,FCollisionShape::MakeSphere(2.f),Query)
            && Sweep.GetActor()==Tower && ColdSteelSkills::IsCriticalHit(Sweep)==Expected;
        Check(OK,Label);
    };
    const FVector Eye=Tower->GetEyeLocation();
    const FVector From=Eye+FVector(1200,0,-315);
    Probe(From,Eye,true,TEXT("open centre from player height"));
    Probe(From+FVector(0,550,0),Eye,true,TEXT("oblique front"));
    Probe(From,Eye+FVector(0,48,0),true,TEXT("inner iris"));
    Probe(From,Eye+FVector(0,58,0),false,TEXT("horizontal stone rim"));
    Probe(From,Eye-FVector(0,0,72),false,TEXT("below iris"));
    Probe(From,Eye-FVector(0,0,245),false,TEXT("solid lower body"));
    Probe(Eye-FVector(1200,0,300),Eye,false,TEXT("rear centre"));
    Probe(Eye+FVector(0,1000,0),Eye,false,TEXT("side centre"));
    Crystal->SetRelativeLocationAndRotation(FVector(0,0,72.5),FRotator(0,90,0));
    const FVector Raised=Tower->GetEyeLocation();
    Probe(Raised+FVector(0,1300,-460),Raised,true,TEXT("turned and raised 145 cm"));
    Probe(Raised+FVector(0,1300,-460),Raised-FVector(0,0,145),false,TEXT("vacated height"));
    Crystal->SetRelativeLocationAndRotation(FVector(0,0,-31.7),FRotator(0,-45,0));
    const FVector Low=Tower->GetEyeLocation();
    Probe(Low+FVector(960,-960,-250),Low,true,TEXT("slam low point"));
    FHitResult Fake(Tower,Tower->GetCapsuleComponent(),Low,FVector::UpVector);
    Fake.BoneName=TEXT("Head");
    Check(!ColdSteelSkills::IsCriticalHit(Fake),TEXT("synthetic overlap cannot grant a weakpoint"));

    // Three other mine encounters declare component-based cores. Inspect the
    // dedicated query shapes and feed them through the same hit classifier.
    for (const TCHAR* Name:{TEXT("MagicCrystalConstructBoss"),TEXT("SymbioticHeartBoss"),TEXT("GantryWinchJuggernautBoss")})
    {
        UClass* Type=LoadClass<ACharacter>(nullptr,*FString::Printf(TEXT("/Script/FPSGAME.%s"),Name));
        auto* Boss=Type?World->SpawnActor<ACharacter>(Type,FVector(-5000,0,500),FRotator::ZeroRotator,Spawn):nullptr;
        const FName Key=FCString::Strcmp(Name,TEXT("SymbioticHeartBoss"))==0?TEXT("HeartWeakpointSphere"):TEXT("CoreWeakpointSphere");
        auto* Core=Boss?Cast<USphereComponent>(Boss->GetDefaultSubobjectByName(Key)):nullptr;
        if (!Core) { Check(false,Name); continue; }
        const FVector Centre=Core->GetComponentLocation();
        FHitResult CoreHit;
        const bool bHit=Core->LineTraceComponent(CoreHit,Centre+FVector(400,0,0),Centre-FVector(400,0,0),
            FCollisionQueryParams::DefaultQueryParam);
        Check(bHit && Core->GetCollisionResponseToChannel(ECC_Visibility)==ECR_Block &&
            ColdSteelSkills::IsCriticalHit(CoreHit),Name);
    }

    // Enumerate actual collision bodies, not skeleton names alone. No AI or
    // BeginPlay. This pass specifically probes skeletal contacts, not gear.
    struct FRig { const TCHAR* Type; const TCHAR* Asset; };
    const TCHAR* Miner=TEXT("MineZombies/Meshes/SK_MinerZombie_Base");
    const TCHAR* Researcher=TEXT("MineZombies/BlueCrystalResearcher/Meshes/SK_BlueCrystalResearcher");
    const TCHAR* Jason=TEXT("/Game/Characters/ModularOutfit20260924/JasonPlayer20261003/EquipmentFit20261003/SK_Jason_Base");
    const TCHAR* Kaitlin=TEXT("/Game/Characters/ModularOutfit20260924/KaitlinPlayer20261023/Body/SK_Kaitlin_Base");
    const FRig Rigs[]={
        {TEXT("MinerZombie"),Miner},{TEXT("HammerMinerZombie"),Miner},{TEXT("LanternMinerZombie"),Miner},
        {TEXT("DemolisherMinerZombie"),Miner},{TEXT("ForemanZombie"),TEXT("ForemanZombie/Meshes/SK_ForemanZombie")},
        {TEXT("SupportBeamBrute"),TEXT("SupportBeamBrute/Meshes/SK_SupportBeamBrute")},
        {TEXT("CrystalCorruptedMiner"),TEXT("MineZombies/CrystalCorruptedMiner/Meshes/SK_CrystalCorruptedMiner")},
        {TEXT("BlueCrystalResearcher"),Researcher},{TEXT("ObeliskResearcher"),Researcher},
        {TEXT("FreshlyCorruptedResearcher"),TEXT("MineZombies/FreshlyCorruptedResearcher/Meshes/SK_FreshlyCorruptedResearcher")},
        {TEXT("BlueCrystalOreSpider"),TEXT("MineZombies/BlueCrystalOreSpider/Meshes/SK_BlueCrystalOreSpider")},
        {TEXT("ChestSerpentElite"),TEXT("MineZombies/ChestSerpent/Meshes/SK_ChestSerpent")},
        {TEXT("MimicSpriteBoss"),TEXT("MineZombies/MimicSprite/Meshes/SK_MimicSprite")},
        {TEXT("BlueCrystalKnight"),TEXT("MineZombies/BlueCrystalKnight/Meshes/SK_BlueCrystalKnight")},
        {TEXT("BlueCrystalSeveredHand"),TEXT("MineZombies/BlueCrystalKnight/SeveredHand/Meshes/SK_BlueCrystalSeveredHand")},
        {TEXT("AbyssalChoirMatriarch"),TEXT("MineZombies/AbyssalChoirMatriarch/Meshes/SK_Choir_V2")},
        {TEXT("ScorchedFireMage"),Jason},{TEXT("MirrorPhantomBoss"),Jason},{TEXT("MirrorPhantomBoss"),Kaitlin},
        {TEXT("UnknownHumanoid"),Jason},{TEXT("UnknownHumanoid"),Kaitlin}
    };
    int32 Offset=0;
    for (const FRig& Rig:Rigs)
    {
        FString Asset=Rig.Asset;
        if (!Asset.StartsWith(TEXT("/Game/"))) Asset=TEXT("/Game/Monsters/")+Asset;
        Asset+=TEXT(".")+FPaths::GetCleanFilename(Asset);
        UClass* Type=LoadClass<ACharacter>(nullptr,*FString::Printf(TEXT("/Script/FPSGAME.%s"),Rig.Type));
        auto* SK=LoadObject<USkeletalMesh>(nullptr,*Asset);
        auto* Unit=Type?World->SpawnActor<ACharacter>(Type,FVector(0,5000.+2000.*Offset++,0),FRotator::ZeroRotator,Spawn):nullptr;
        if (!Unit || !SK || !Unit->GetMesh())
        {
            UE_LOG(LogTemp,Display,TEXT("[MineRig] Unavailable %s %s"),Rig.Type,*Asset);
            ++Errors;
            continue;
        }
        auto* Mesh=Unit->GetMesh();
        Mesh->SetSkeletalMeshAsset(SK);
        Mesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
        Mesh->RefreshBoneTransforms();
        Mesh->RecreatePhysicsState();
        const auto* PA=Mesh->GetPhysicsAsset();
        TSet<FName> Critical,Contact;
        FString All;
        if (PA) for (const auto& Body:PA->SkeletalBodySetups)
        {
            if (!Body) continue;
            All+=TEXT(" ")+Body->BoneName.ToString();
            const auto* Instance=Mesh->GetBodyInstance(Body->BoneName);
            if (!Instance || !Instance->IsValidBodyInstance()) continue;
            const FVector Centre=Instance->GetBodyBounds().GetCenter();
            // Slightly off-axis rays avoid the undefined normal on a perfectly
            // axial shot along the seam of a capsule in the bind pose.
            for (const FVector& Axis:{FVector(1,.017,.031),FVector(.029,1,.013),FVector(.027,.019,1)})
                for (double Sign:{-1.,1.})
                {
                    FHitResult Hit;
                    if (!Mesh->LineTraceComponent(Hit,Centre+Axis*Sign*750.,Centre-Axis*Sign*750.,FCollisionQueryParams::DefaultQueryParam)) continue;
                    Contact.Add(Hit.BoneName);
                    if (ColdSteelSkills::IsCriticalHit(Hit)) Critical.Add(Hit.BoneName);
                }
        }
        FString Weak;
        for (FName Name:Critical) Weak+=TEXT(" ")+Name.ToString();
        UE_LOG(LogTemp,Display,TEXT("[MineRig] %s %s bodies=%d traced=%d weak=%s"),Rig.Type,*SK->GetName(),
            PA?PA->SkeletalBodySetups.Num():0,Contact.Num(),Weak.IsEmpty()?TEXT("NONE"):*Weak);
        if (Contact.IsEmpty()) ++Errors;
        if (Weak.IsEmpty()) UE_LOG(LogTemp,Display,TEXT("[MineBodies] %s%s"),Rig.Type,*All);
    }
    UE_LOG(LogTemp,Display,TEXT("[MineEye] checks=%d errors=%d"),Checks,Errors);
    return Errors?1:0;
}
