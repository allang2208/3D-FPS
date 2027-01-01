#include "FPSMeleeLightningComponent.h"
#include "../Combat/FPSAttackQuery.h"
#include "../Production/ThunderHammerRunes.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "RuneSwordComponent.h"
#include "Kukri/KukriWeaponComponent.h"
#include "A762EMRail.h"
#include "GunsmithSystem.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Production/ProductionToolComponent.h"
#include "../Skills/FPSLightningArc.h"
#include "../Skills/BladeLightningMagic.h"
#include "../Skills/BladeSurfaceDischarge.h"
#include "../Skills/MagicOcclusion.h"
#include "../Skills/FPSElectricMagicComponent.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "Engine/GameInstance.h"
#include "GameFramework/Pawn.h"
#include "NiagaraSystem.h"
#include "Components/StaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/App.h"

namespace
{
bool IsDedicatedServerLightning(const UActorComponent* Comp)
{
    if (!Comp || Comp->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer() || !FApp::CanEverRender())
        return true;
    if (const UWorld* W = Comp->GetWorld())
        if (const UGameInstance* GI = W->GetGameInstance(); GI && GI->IsDedicatedServerInstance())
            return true;
    return false;
}
}

UFPSMeleeLightningComponent::UFPSMeleeLightningComponent()
{
    PrimaryComponentTick.bCanEverTick=true;
    PrimaryComponentTick.bStartWithTickEnabled=false;
    PrimaryComponentTick.TickGroup=TG_PostUpdateWork;
    ChainAsset=TSoftObjectPtr<UNiagaraSystem>(FSoftObjectPath(TEXT("/Game/Skills/Lightning/NS_LightningChain.NS_LightningChain")));
    BladeAsset=TSoftObjectPtr<UNiagaraSystem>(FSoftObjectPath(TEXT("/Game/Weapons/ElectrifiedMelee/NS_ElectrifiedBlade.NS_ElectrifiedBlade")));
    MeleeBladeAsset=TSoftObjectPtr<UNiagaraSystem>(FSoftObjectPath(TEXT("/Game/Weapons/ElectrifiedMelee/LightningMagic/NS_ElectrifiedLightningMagic.NS_ElectrifiedLightningMagic")));
    OrbitMeshAsset=TSoftObjectPtr<UStaticMesh>(FSoftObjectPath(TEXT("/Game/Weapons/ElectrifiedMelee/OrbitV2/SM_ElectrifiedOrbit.SM_ElectrifiedOrbit")));
    OrbitMaterialAsset=TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(TEXT("/Game/Weapons/ElectrifiedMelee/OrbitV2/M_ElectrifiedOrbit.M_ElectrifiedOrbit")));
}

void UFPSMeleeLightningComponent::BeginPlay()
{
    Super::BeginPlay();AddTickPrerequisiteActor(GetOwner());
    if(auto* Sword=GetOwner()->FindComponentByClass<URuneSwordComponent>())AddTickPrerequisiteComponent(Sword);
    if(auto* Knife=GetOwner()->FindComponentByClass<UKukriWeaponComponent>())AddTickPrerequisiteComponent(Knife);
    if(auto* Tool=GetOwner()->FindComponentByClass<UProductionToolComponent>())AddTickPrerequisiteComponent(Tool);
    CosmeticRandom.Initialize(int32(FPlatformTime::Cycles()));
    if(auto* Pawn=Cast<APawn>(GetOwner());Pawn&&!IsDedicatedServerLightning(this))
    {
        Pawn->ReceiveControllerChangedDelegate.AddUniqueDynamic(this,&ThisClass::PossessionChanged);
        PossessionChanged(Pawn,nullptr,Pawn->GetController());
    }
}

void UFPSMeleeLightningComponent::PossessionChanged(APawn* Pawn,AController*,AController*)
{
    ConfigureLocalProfile(Pawn&&Pawn->IsLocallyControlled()?ColdSteelAuthority::ForPawn(Pawn):nullptr);
}

void UFPSMeleeLightningComponent::ConfigureLocalProfile(UColdSteelStatusModel* LocalProfile)
{
    // Possession may come after component BeginPlay. Attaching a saved profile
    // can also call ApplyColdSteelProfile without an inventory change broadcast.
    const auto* Pawn=Cast<APawn>(GetOwner());
    if(LocalProfile&&(!Pawn||!Pawn->IsLocallyControlled()||LocalProfile!=ColdSteelAuthority::ForPawn(Pawn)))return;
    if(Profile.Get()!=LocalProfile||(!LocalProfile&&ProfileChanged.IsValid()))
    {
        if(auto* Previous=Profile.Get())Previous->OnChanged.Remove(ProfileChanged);
        ProfileChanged.Reset();
        Profile=LocalProfile;
        VisualItem.Reset();
        VisualDataHash=0;
        bBladeEnabled=false;
        if(!bEMRailBarrelEnabled)ClearBlade();
        if(LocalProfile)ProfileChanged=LocalProfile->OnChanged.AddUObject(this,&ThisClass::RefreshEquipment);
    }
    if(LocalProfile)RefreshEquipment();
    else SetComponentTickEnabled(bEMRailBarrelEnabled||!Waves.IsEmpty());
}

bool UFPSMeleeLightningComponent::IsEnemy(AActor* Target,AActor* Owner)
{
    if(!IsValid(Target)||Target==Owner||Target->IsActorBeingDestroyed()||!Target->CanBeDamaged()
        ||Target->ActorHasTag(TEXT("Friendly"))||Target->ActorHasTag(TEXT("Companion"))||Target->ActorHasTag(TEXT("Player"))||Target->ActorHasTag(TEXT("Wildlife"))
        ||RangedAttackQuery::IsFriendlyUnit(Owner,Target))return false;
    if(const auto* Pawn=Cast<APawn>(Target);Pawn&&Pawn->IsPlayerControlled())return false;
    const auto* Combat=Target->FindComponentByClass<UMonsterCombatComponent>();
    return Combat&&!Combat->IsDead();
}

void UFPSMeleeLightningComponent::QueueDischarge(const FHitResult& Hit,float RadiusCM,int32 MinimumLevel,const FLightningCast& RuneSource)
{
    const auto* Pawn=Cast<APawn>(GetOwner());auto* M=ColdSteelAuthority::ForPawn(Pawn);
    if(!M||!Pawn||!Pawn->HasAuthority()||!Pawn->IsPlayerControlled()||RadiusCM<=0.f||MinimumLevel<=0)return;
    // Called only after a confirmed melee hit. The original victim may already be dead.
    FWave Wave;Wave.Chain=MakeShared<FChain>();Wave.Chain->Radius=RadiusCM;
    Wave.Chain->Spell=M->LightningStats(FMath::Max(MinimumLevel,M->LightningProgress().Level),true,false);
    auto& Spell=Wave.Chain->Spell;
    Spell.OverloadStun+=(RuneSource.bEchoRune?.25f:0.f)-(Spell.bEchoRune?.25f:0.f);
    Spell.bEchoRune=RuneSource.bEchoRune;Spell.OverloadRetainedStacks=RuneSource.OverloadRetainedStacks;
    Spell.RuneElectrifyChance=RuneSource.RuneElectrifyChance;
    Spell.bLeiXiPommel=RuneSource.bLeiXiPommel;
    Wave.Origin=Hit.GetActor();Wave.Start=IsValid(Hit.GetActor())?Hit.GetActor()->GetActorLocation():FVector(Hit.ImpactPoint);Wave.bRandomFirst=true;
    if(Hit.GetActor())Wave.Chain->Visited.Add(Hit.GetActor());
    Wave.Due=GetWorld()->GetTimeSeconds();Waves.Add(MoveTemp(Wave));SetComponentTickEnabled(true);
    // Damage waits until the melee transaction has unwound. No nested weapon
    // mastery/armor procs, and no manipulation of the active spell's snapshot.
}

void UFPSMeleeLightningComponent::QueueRandomLightning(const FVector& Center,float RadiusCM,const FLightningCast& Spell,int32 Bolts)
{
    const auto* Pawn=Cast<APawn>(GetOwner());
    if(!Pawn||!Pawn->HasAuthority()||!Pawn->IsPlayerControlled()||RadiusCM<=0.f||!GetWorld())return;
    for(int32 I=0;I<Bolts;++I)
    {
        FWave Wave;Wave.Chain=MakeShared<FChain>();Wave.Chain->Radius=RadiusCM;
        Wave.Chain->Spell=Spell;Wave.Chain->bSkillChain=true;
        Wave.Start=Center;Wave.bRandomFirst=true;Wave.Due=GetWorld()->GetTimeSeconds();
        Waves.Add(MoveTemp(Wave));
    }
    SetComponentTickEnabled(!Waves.IsEmpty()||bBladeEnabled);
}

void UFPSMeleeLightningComponent::Gather(const FWave& Wave,TArray<AActor*>& Out) const
{
    const float Radius=Wave.bOverload?Wave.Chain->Spell.OverloadRange:
        Wave.Chain->bSkillChain&&Wave.Depth>0?Wave.Chain->Spell.ChainRange:Wave.Chain->Radius;
    if(Radius<=0.f)return;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ElectrifiedMeleeTargets),false,GetOwner());
    if(Wave.Origin.IsValid())Query.AddIgnoredActor(Wave.Origin.Get());
    TArray<FOverlapResult> Overlaps;
    GetWorld()->OverlapMultiByObjectType(Overlaps,Wave.Start,FQuat::Identity,
        FCollisionObjectQueryParams(FCollisionObjectQueryParams::AllDynamicObjects),FCollisionShape::MakeSphere(Radius),Query);
    FFPSAttackQuery Sight(SCENE_QUERY_STAT(ElectrifiedMeleeSight),true,GetOwner());
    if(Wave.Origin.IsValid())Sight.AddIgnoredActor(Wave.Origin.Get());
    for(const auto& Previous:Wave.Chain->Visited)if(Previous.IsValid())Sight.AddIgnoredActor(Previous.Get());
    // Body geometry does not hide other fan-out targets; level geometry does.
    TSet<AActor*> Seen;
    for(const auto& Hit:Overlaps)if(AActor* Target=Hit.GetActor())
    {
        if(Seen.Contains(Target))continue;
        Seen.Add(Target);
        // The overlap also contains doors, ice walls and other dynamic cover.
        if(!Target->FindComponentByClass<UMonsterCombatComponent>())continue;
        Sight.AddIgnoredActor(Target);
        if(!Wave.Chain->Visited.Contains(Target)&&IsEnemy(Target,GetOwner())
            &&FVector::DistSquared(Wave.Start,Target->GetActorLocation())<=FMath::Square(Radius))Out.Add(Target);
    }
    Out.RemoveAll([&](AActor* Target)
    {
        return !MagicOcclusion::HasExposure(GetWorld(),Target,Wave.Start,Sight,GetOwner());
    });
}

void UFPSMeleeLightningComponent::ProcessWave(const FWave& Wave)
{
    auto* Pawn=Cast<APawn>(GetOwner());auto* M=ColdSteelAuthority::ForPawn(Pawn);if(!M||!Pawn||!Pawn->HasAuthority()||!Wave.Chain)return;
    ColdSteelAuthority::FScope Scope(M);
    TArray<AActor*> Targets;Gather(Wave,Targets);
    if(Wave.bRandomFirst&&!Targets.IsEmpty())
    {AActor* Chosen=Targets[FMath::RandHelper(Targets.Num())];Targets.Reset();Targets.Add(Chosen);}
    else if(Wave.Chain->bSkillChain&&!Wave.bOverload&&!Targets.IsEmpty())
    {
        AActor* Nearest=Targets[0];
        for(auto* Target:Targets)
            if(FVector::DistSquared(Wave.Start,Target->GetActorLocation())<FVector::DistSquared(Wave.Start,Nearest->GetActorLocation()))Nearest=Target;
        Targets.Reset();Targets.Add(Nearest);
    }
    const auto& Spell=Wave.Chain->Spell;
    const float Damage=Wave.bOverload?Spell.OverloadDamage:
        FMath::FloorToFloat(Spell.Damage*FMath::Pow(1.f-Spell.ChainDecay,Wave.Depth));
    if(Damage<=0.f)return;
    FLightningRewards Rewards;
    for(AActor* Target:Targets)
    {
        if(!IsEnemy(Target,Pawn)||Wave.Chain->Visited.Contains(Target))continue;
        Wave.Chain->Visited.Add(Target);
        const FVector End=Target->GetActorLocation();
        ShowArc(Wave.Start,End,Spell,Wave.bOverload);
        // Automatic enchants grant normal kill rewards, but do not train the
        // active lightning skill or turn its saved level into the enchant floor.
        bool Killed=false;
        if(!M->ApplyLightningHit(Pawn,Target,Wave.Start,Spell,Damage,Rewards,false,nullptr,nullptr,0.f,&Killed))continue;
        auto* Combat=IsValid(Target)?Target->FindComponentByClass<UMonsterCombatComponent>():nullptr;
        FWave Next;Next.Chain=Wave.Chain;Next.Origin=Target;Next.Start=End;
        Next.Depth=Wave.Depth+1;Next.Due=GetWorld()->GetTimeSeconds()+.06;
        // Coil follows the lightning skill's target count, chain range and decay.
        // It is separate from the existing enchant's overload-only continuation.
        if(Wave.Chain->bSkillChain&&!Wave.bOverload&&Next.Depth<Spell.Count)Waves.Add(Next);
        if(Killed){if(!Wave.Chain->bSkillChain)Waves.Add(MoveTemp(Next));continue;}
        if(!Combat)continue;
        if(auto* Electric=Pawn->FindComponentByClass<UFPSElectricMagicComponent>())
            Electric->TryTriggerStormResonance(Target);
        auto* Status=UCombatStatusFormula::GetOrAdd(Target);
        if(Status->IsImmune())continue;
        if(!Wave.bOverload){Combat->ReceiveStun(Pawn,Spell.StunSeconds,0);Status->AddStun(Spell.StunSeconds);}
        if(Status->AddElectrified(ThunderHammerRunes::Stacks(Spell,Wave.bOverload?1:Spell.ElectrifyStacks),Spell.ElectrifyDuration,
            Spell.OverloadStacks,Spell.ElectricBonusPerStack,Spell.OverloadRetainedStacks))
        {
            Combat->ReceiveStun(Pawn,Spell.OverloadStun,0);Status->AddStun(Spell.OverloadStun);
            Next.bOverload=true;Waves.Add(MoveTemp(Next));
        }
    }
    if(!Rewards.KillRewards.IsEmpty())M->FinishLightningCast(Rewards);
}

void UFPSMeleeLightningComponent::ShowArc(const FVector& Start,const FVector& End,const FLightningCast& Spell,bool bOverload)
{
    // The server publishes the arc even while its own cosmetic assets load.
    // Observers resolve their Niagara asset independently from the replicated arc.
    if(!ChainSystem&&!GetOwner()->HasAuthority())return;
    WorldArcs.RemoveAll([](const auto& Arc){return !Arc.IsValid();});
    // A cosmetic budget only: every eligible enemy still receives damage.
    if(WorldArcs.Num()>=32){if(auto* Old=WorldArcs[0].Get())Old->Destroy();WorldArcs.RemoveAt(0);}
    FActorSpawnParameters Params;Params.Owner=GetOwner();Params.Instigator=Cast<APawn>(GetOwner());
    Params.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if(auto* Arc=GetWorld()->SpawnActor<AFPSLightningArc>(Start,FRotator::ZeroRotator,Params))
    {
        auto Visual=Spell;if(bOverload){Visual.Duration=.3f;Visual.Fade=.2f;}
        Arc->InitializeArc(ChainSystem,Start,End,Visual,bOverload?.48f:.80f,false,68.f);WorldArcs.Add(Arc);
    }
}

void UFPSMeleeLightningComponent::RequestBladeVisuals()
{
    // Keep the spell and the original fine forks independent. A completed
    // streamable handle is not proof that its requested objects resolved.
    const double Now=GetWorld()->GetTimeSeconds();
    auto& Stream=UAssetManager::GetStreamableManager();
    if(!MeleeBladeSystem||!ChainSystem)
    {
        if(MeleeLoadHandle&&(MeleeLoadHandle->HasLoadCompleted()||MeleeLoadHandle->WasCanceled()))
        {
            MeleeBladeSystem=MeleeBladeAsset.Get();
            ChainSystem=ChainAsset.Get();
            MeleeLoadHandle.Reset();
        }
        if(!MeleeLoadHandle&&Now>=NextBladeLoadAttempt)
        {
            if(!MeleeBladeSystem)MeleeBladeSystem=MeleeBladeAsset.Get();
            if(!ChainSystem)ChainSystem=ChainAsset.Get();
            if(!MeleeBladeSystem||!ChainSystem)
            {
                NextBladeLoadAttempt=Now+1.;
                MeleeLoadHandle=Stream.RequestAsyncLoad(
                    TArray<FSoftObjectPath>{MeleeBladeAsset.ToSoftObjectPath(),ChainAsset.ToSoftObjectPath()},
                    FStreamableDelegate());
            }
        }
    }
    if(!OrbitMesh||!OrbitMaterial)
    {
        if(FragmentLoadHandle&&(FragmentLoadHandle->HasLoadCompleted()||FragmentLoadHandle->WasCanceled()))
        {
            OrbitMesh=OrbitMeshAsset.Get();
            OrbitMaterial=OrbitMaterialAsset.Get();
            FragmentLoadHandle.Reset();
        }
        if(!FragmentLoadHandle&&Now>=NextFragmentLoadAttempt)
        {
            if(!OrbitMesh)OrbitMesh=OrbitMeshAsset.Get();
            if(!OrbitMaterial)OrbitMaterial=OrbitMaterialAsset.Get();
            if(!OrbitMesh||!OrbitMaterial)
            {
                NextFragmentLoadAttempt=Now+1.;
                FragmentLoadHandle=Stream.RequestAsyncLoad(
                    TArray<FSoftObjectPath>{OrbitMeshAsset.ToSoftObjectPath(),OrbitMaterialAsset.ToSoftObjectPath()},
                    FStreamableDelegate());
            }
        }
    }
}

void UFPSMeleeLightningComponent::EnsureVisualAssetsLoaded()
{
    if(IsDedicatedServerLightning(this))return;
    if(bBladeEnabled)RequestBladeVisuals();
    // The A762 barrel and elemental arrows still use the shared ribbon system.
    if(!bEMRailBarrelEnabled||LoadHandle.IsValid()||BladeSystem)return;
    LoadHandle=UAssetManager::GetStreamableManager().RequestAsyncLoad(
        TArray<FSoftObjectPath>{ChainAsset.ToSoftObjectPath(),BladeAsset.ToSoftObjectPath(),OrbitMeshAsset.ToSoftObjectPath(),OrbitMaterialAsset.ToSoftObjectPath()},
        FStreamableDelegate::CreateWeakLambda(this,[this]()
        {
            ChainSystem=ChainAsset.Get();BladeSystem=BladeAsset.Get();
            OrbitMesh=OrbitMeshAsset.Get();OrbitMaterial=OrbitMaterialAsset.Get();
        }));
}

void UFPSMeleeLightningComponent::NotifyWorldWeaponChanged()
{
    if(IsDedicatedServerLightning(this)||!GetOwner())return;
    bool bHasEMRail=false;
    if(const auto* Char=Cast<AFPSGAMECharacter>(GetOwner()))
    {
        if(Char->IsLocallyControlled()&&Char->bInventoryWeaponReady&&A762EMRail::InstalledOn(Char->AKMViewmodel))
            bHasEMRail=true;
        else if(Char->IsLocallyControlled()&&BladeAnchor&&BladeAnchor->GetAttachParent()==Char->AKMViewmodel&&!bBladeEnabled)
            ClearBlade();
    }
    if(!bHasEMRail)
    {
        if(const auto* Body=GetOwner()->FindComponentByClass<UFPSPlayerBodyComponent>())
        {
            TArray<FFPSWeatherWeaponMesh> WorldMeshes;
            Body->GetWeatherWeaponMeshes(WorldMeshes,true);
            for(const auto& Entry:WorldMeshes)
                if(const auto* Skel=Cast<USkeletalMeshComponent>(Entry.Mesh);Skel&&Skel->IsVisible()&&A762EMRail::InstalledOn(Skel))
                {bHasEMRail=true;break;}
        }
    }
    bEMRailBarrelEnabled=bHasEMRail;
    if(bEMRailBarrelEnabled)EnsureVisualAssetsLoaded();
    else if(!bBladeEnabled)ClearBlade();
    SetComponentTickEnabled(bBladeEnabled||bEMRailBarrelEnabled||!Waves.IsEmpty());
}

void UFPSMeleeLightningComponent::RefreshEquipment()
{
    auto* M=Profile.Get();if(!M)return;
    const auto* Item=M->ActiveProductionTool();if(!Item)Item=M->ActiveKukriWeapon();
    const FString Id=Item?Item->InstanceId:FString();const uint32 Hash=Item?GetTypeHash(Item->Data):0;
    if(Id==VisualItem&&Hash==VisualDataHash)
    {
        if(bBladeEnabled)
        {
            if(!IsComponentTickEnabled())SetComponentTickEnabled(true);
        }
        else NotifyWorldWeaponChanged();
        return;
    }
    VisualItem=Id;VisualDataHash=Hash;bBladeEnabled=false;bEMRailBarrelEnabled=false;ClearBlade();
    bShortBlade=Item&&(Item->Definition==TEXT("ue_kukri")||Item->Definition==TEXT("ue_crystal_dagger"));
    if(Item&&ColdSteelInventory::IsMeleeWeapon(*Item))
        if(const auto* E=GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>())
            bBladeEnabled=E->Effect(*Item,TEXT("electrifiedMelee"))>0.
                &&E->Effect(*Item,TEXT("electrifiedRadiusM"))>0.&&E->Effect(*Item,TEXT("electrifiedMinLevel"))>0.;
    if(Item&&Item->Definition==A762EMRail::Weapon)
        if(const auto* G=GetWorld()->GetGameInstance()->GetSubsystem<UGunsmithSystem>())
            bEMRailBarrelEnabled=G->Installed(*Item).FindRef(A762EMRail::Slot)==A762EMRail::Id;
    if(bBladeEnabled||bEMRailBarrelEnabled)EnsureVisualAssetsLoaded();
    SetComponentTickEnabled(bBladeEnabled||bEMRailBarrelEnabled||!Waves.IsEmpty());
}

void UFPSMeleeLightningComponent::TickBlade(float Delta)
{
    if((!bBladeEnabled&&!bEMRailBarrelEnabled)||IsDedicatedServerLightning(this))return;
    USceneComponent* Parent=nullptr;FName Socket=NAME_None;
    FTransform LocalFrame;float Length=0.f;bool bVisible=false;
    bool bUsingEMRail=false;
    bool bOwnerOnly=true;

    if(bBladeEnabled)
    {
        if(!MeleeBladeSystem||!ChainSystem||!OrbitMesh||!OrbitMaterial)RequestBladeVisuals();
        if(!CachedTool.IsValid()&&GetOwner())CachedTool=GetOwner()->FindComponentByClass<UProductionToolComponent>();
        if(!CachedSword.IsValid()&&GetOwner())CachedSword=GetOwner()->FindComponentByClass<URuneSwordComponent>();
        if(bShortBlade)
        {
            if(!CachedKnife.IsValid())CachedKnife=GetOwner()->FindComponentByClass<UKukriWeaponComponent>();
            if(const auto* Knife=CachedKnife.Get();Knife&&Knife->IsEquipped())
            {
                auto* Blade=Knife->WeaponMesh(Knife->IsLoneOffhand());
                if(Blade&&Blade->IsVisible()&&!Blade->bHiddenInGame&&Blade->GetStaticMesh())
                {
                    const FBox Bounds=Blade->GetStaticMesh()->GetBoundingBox();
                    const FTransform& Weapon=Blade->GetComponentTransform();
                    FVector Base=Bounds.GetCenter();Base.Z=Bounds.Min.Z;
                    const FVector Axis=Weapon.TransformVector(FVector(0,0,Bounds.GetSize().Z));
                    Length=Axis.Size();
                    if(Length>1.f)
                    {
                        const FTransform Frame(FRotationMatrix::MakeFromXZ(Axis,Weapon.GetUnitAxis(EAxis::X)).ToQuat(),
                            Weapon.TransformPosition(Base));
                        LocalFrame=Frame.GetRelativeTransform(Weapon);
                        Parent=Blade;bVisible=true;
                    }
                }
            }
        }
        else if(const auto* Tool=CachedTool.Get();Tool&&Tool->IsEquipped())
            bVisible=Tool->GetEnchantmentBladeAttachment(Parent,Socket,LocalFrame,Length);
        else if(const auto* Sword=CachedSword.Get())
            bVisible=Sword->GetEnchantmentBladeAttachment(Parent,Socket,LocalFrame,Length);
    }
    if(!bVisible&&bEMRailBarrelEnabled)
    {
        const auto* Char=Cast<AFPSGAMECharacter>(GetOwner());
        const auto* Body=GetOwner()->FindComponentByClass<UFPSPlayerBodyComponent>();
        const bool bLocalFirstPerson=Char&&Char->IsLocallyControlled()&&!(Body&&Body->IsThirdPersonViewEnabled());
        if(bLocalFirstPerson)
        {
            // Keep ADS iron sights & optics 100% crisp: smoothly clear barrel arcs while aiming down sights.
            if(Char->bInventoryWeaponReady&&Char->GetWeaponADSFactor()<=0.35f)
            {
                bVisible=A762EMRail::GetBarrelLightningAttachment(Char->AKMViewmodel,Parent,Socket,LocalFrame,Length);
                bUsingEMRail=bVisible;
                bOwnerOnly=true;
            }
        }
        else if(Body)
        {
            TArray<FFPSWeatherWeaponMesh> WorldMeshes;
            Body->GetWeatherWeaponMeshes(WorldMeshes,true);
            for(const auto& Entry:WorldMeshes)
            {
                if(const auto* Skel=Cast<USkeletalMeshComponent>(Entry.Mesh))
                    if(A762EMRail::GetBarrelLightningAttachment(Skel,Parent,Socket,LocalFrame,Length))
                    {
                        bVisible=true;
                        bUsingEMRail=true;
                        bOwnerOnly=false;
                        break;
                    }
            }
        }
    }

    if(!bVisible||!IsValid(Parent)){ClearBlade();return;}
    // The same modular component can swap meshes during a refit. Retire the
    // previous blade's live arcs immediately, including those already fading.
    const auto* BladeParent=bUsingEMRail?nullptr:Cast<UStaticMeshComponent>(Parent);
    UStaticMesh* CurrentBlade=BladeParent?BladeParent->GetStaticMesh():nullptr;
    if(BladeAnchor&&(BladeAnchor->GetAttachParent()!=Parent||BladeAnchor->GetAttachSocketName()!=Socket
        ||AnchoredBladeMesh.Get()!=CurrentBlade||bBladeOwnerOnly!=bOwnerOnly||(BladeLight!=nullptr)!=bUsingEMRail))ClearBlade();
    bBladeOwnerOnly=bOwnerOnly;
    if(!BladeAnchor)
    {
        AnchoredBladeMesh=CurrentBlade;
        BladeAnchor=NewObject<USceneComponent>(GetOwner());
        BladeAnchor->SetMobility(EComponentMobility::Movable);
        BladeAnchor->ComponentTags.AddUnique(TEXT("WeaponTransientFX"));
        BladeAnchor->SetupAttachment(Parent,Socket);
        BladeAnchor->SetRelativeTransform(LocalFrame);
        GetOwner()->AddInstanceComponent(BladeAnchor);BladeAnchor->RegisterComponent();
    }
    else BladeAnchor->SetRelativeTransform(LocalFrame);
    if(bUsingEMRail&&!BladeLight)
    {
        BladeLight=NewObject<UPointLightComponent>(GetOwner());
        BladeLight->SetMobility(EComponentMobility::Movable);
        BladeLight->SetCastShadows(false);
        BladeLight->SetIntensityUnits(ELightUnits::Lumens);
        BladeLight->SetUseInverseSquaredFalloff(true);
        BladeLight->SetSourceRadius(4.f);
        BladeLight->SetIndirectLightingIntensity(0.f);
        BladeLight->SetVolumetricScatteringIntensity(0.f);
        BladeLight->SetIntensity(0.f);
        BladeLight->SetVisibility(false);
        BladeLight->ComponentTags.AddUnique(TEXT("WeaponTransientFX"));
        BladeLight->SetupAttachment(BladeAnchor);
        GetOwner()->AddInstanceComponent(BladeLight);
        BladeLight->RegisterComponent();
        CachedBladeLightColor=FLinearColor(-1.f,-1.f,-1.f,1.f);
        CachedBladeLightRadius=-1.f;
        CachedBladeLightLength=-1.f;
        CachedBladeLightLumens=-1.f;
    }
    BladeAge+=Delta;
    if(!bUsingEMRail)
    {
        // Keep the prior display during streaming and for tools without a blade
        // contact map. Never draw the old full-length arc over the surface lanes.
        if(BladeSurfaceDischarge::Update(SurfaceDischarge,*this,*BladeAnchor,CurrentBlade,MeleeBladeSystem,BladeAge,Length))
        {
            if(!BladeArcs.IsEmpty()||!OrbitPaths.IsEmpty()||!BladeRings.IsEmpty())ClearFreeArcs();
            return;
        }
        // The V3 material carries its original secondary stroke, tapered
        // forks and independent flash gaps even during cold Niagara startup.
        UpdateFragments(Length,FMath::Clamp(Length*.06f,3.2f,6.5f),true);
        if(!MeleeBladeSystem||(OrbitPaths.IsEmpty()&&!MeleeBladeSystem->IsReadyToRun()))return;
        UpdateSpellOrbits(Length);
        if(!BladeAnchor)return;
    }
    UNiagaraSystem* ActiveSystem=bUsingEMRail?BladeSystem.Get():MeleeBladeSystem.Get();
    if(ActiveSystem)
    {
        BladeArcs.RemoveAll([](const auto& Arc){return !Arc.IsValid();});
        BladeCountdown-=Delta;
        if(BladeCountdown<=0.f)
        {
            BladeCountdown=bUsingEMRail?CosmeticRandom.FRandRange(.11f,.18f):CosmeticRandom.FRandRange(.095f,.15f);
            FActorSpawnParameters Params;Params.Owner=GetOwner();Params.Instigator=Cast<APawn>(GetOwner());
            Params.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
            if(auto* Arc=GetWorld()->SpawnActor<AFPSLightningArc>(BladeAnchor->GetComponentLocation(),BladeAnchor->GetComponentRotation(),Params))
            {
                Arc->AddTickPrerequisiteComponent(this);
                if(bUsingEMRail)
                    Arc->InitializeBladeArc(ActiveSystem,BladeAnchor,Length,CosmeticRandom.RandRange(1,MAX_int32),bOwnerOnly,2.65f,FLinearColor(.18f,.78f,1.f),0.f);
                else
                {
                    Arc->InitializeBladeArc(ActiveSystem,BladeAnchor,Length,CosmeticRandom.RandRange(1,MAX_int32));
                    // The older ribbons fade out without stacking their point lights.
                    for(auto& Previous:BladeArcs)if(Previous.IsValid())Previous->SetBladeLightVisible(false);
                }
                BladeArcs.Add(Arc);
            }
        }
    }
    if(!bUsingEMRail)return;
    UpdateFragments(Length,2.65f,bOwnerOnly);
    if(BladeLight)
    {
        const FLinearColor DesiredColor(.18f,.78f,1.f);
        constexpr float DesiredRadius=95.f;
        constexpr float BaseLumens=36.f;
        if(!CachedBladeLightColor.Equals(DesiredColor,1e-3f))
        {
            CachedBladeLightColor=DesiredColor;
            BladeLight->SetLightColor(DesiredColor);
        }
        if(!FMath::IsNearlyEqual(CachedBladeLightRadius,DesiredRadius,.5f))
        {
            CachedBladeLightRadius=DesiredRadius;
            BladeLight->SetAttenuationRadius(DesiredRadius);
        }
        if(!FMath::IsNearlyEqual(CachedBladeLightLength,Length,.5f))
        {
            CachedBladeLightLength=Length;
            BladeLight->SetSourceLength(FMath::Min(60.f,Length*.55f));
            BladeLight->SetRelativeLocation(FVector(Length*.48f,0.f,3.f));
            BladeLight->SetRelativeRotation(FRotator(90.f,0.f,0.f));
        }
        const float Factor=!BladeArcs.IsEmpty()&&BladeArcs.Last().IsValid()?BladeArcs.Last()->BladeLightFactor():0.f;
        const float Lumens=BaseLumens*Factor;
        const bool bShouldLight=Lumens>.05f;
        if(bShouldLight)
        {
            if(FMath::Abs(Lumens-CachedBladeLightLumens)>.15f)
            {
                BladeLight->SetIntensity(Lumens);
                CachedBladeLightLumens=Lumens;
            }
            if(!BladeLight->IsVisible())BladeLight->SetVisibility(true);
        }
        else if(BladeLight->IsVisible()||CachedBladeLightLumens>0.f)
        {
            BladeLight->SetIntensity(0.f);
            BladeLight->SetVisibility(false);
            CachedBladeLightLumens=0.f;
        }
    }
}

void UFPSMeleeLightningComponent::UpdateSpellOrbits(float Length)
{
    if(!BladeAnchor||!MeleeBladeSystem)return;
    // The magic ribbons share the three V3 fragment frames. Each has a
    // local spline but does not create a separate light or gameplay actor.
    if(OrbitPaths.IsEmpty())
    {
        for(int32 I=0;I<BladeLightningMagic::OrbitCount;++I)
        {
            auto* Path=NewObject<USplineComponent>(GetOwner());
            Path->SetMobility(EComponentMobility::Movable);
            Path->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Path->SetGenerateOverlapEvents(false);
            Path->SetCanEverAffectNavigation(false);
            Path->ComponentTags.AddUnique(TEXT("WeaponTransientFX"));
            Path->SetupAttachment(BladeAnchor);
            GetOwner()->AddInstanceComponent(Path);
            Path->RegisterComponent();

            auto* Bolt=NewObject<UNiagaraComponent>(GetOwner());
            Bolt->SetAutoActivate(false);
            Bolt->SetCastShadow(false);
            Bolt->bReceivesDecals=false;
            Bolt->bVisibleInRayTracing=false;
            Bolt->bAffectDynamicIndirectLighting=false;
            Bolt->bAffectDistanceFieldLighting=false;
            Bolt->ComponentTags.AddUnique(TEXT("WeaponTransientFX"));
            Bolt->SetupAttachment(Path);
            GetOwner()->AddInstanceComponent(Bolt);
            Bolt->RegisterComponent();
            // The long strike carries the spell's Detail sparks; short orbits
            // keep its two live ribbons without multiplying near-camera sprites.
            BladeLightningMagic::Bind(*Bolt,MeleeBladeSystem,*Path,*BladeAnchor,.010f,false);
            Bolt->AddTickPrerequisiteComponent(this);
            OrbitPaths.Add(Path);
            OrbitBolts.Add(Bolt);
            OrbitCycles.Add(INDEX_NONE);
        }
    }
    const float Radius=FMath::Clamp(Length*.06f,3.2f,6.5f);
    const float Flash=!BladeArcs.IsEmpty()&&BladeArcs.Last().IsValid()?BladeArcs.Last()->BladeFlash():0.f;
    for(int32 I=0;I<OrbitPaths.Num();++I)
    {
        auto* Path=OrbitPaths[I].Get();
        auto* Bolt=OrbitBolts[I].Get();
        if(!IsValid(Path)||!IsValid(Bolt)){ClearBlade();return;}
        Path->SetRelativeTransform(BladeLightningMagic::Orbit(BladeAge,Length,I));

        // Preserve V3's staggered pulse clock and travel. Re-strike the same
        // component every fourth pulse, never rebuild a spline on every frame.
        const float Speed=I==1?-.23f:.27f+I*.035f;
        const float Clock=BladeAge*(11.f+FMath::Abs(Speed)*7.f)+I*(7.f/3.f);
        const int32 Cycle=FMath::FloorToInt(Clock*.25f);
        if(OrbitCycles[I]!=Cycle)
        {
            OrbitCycles[I]=Cycle;
            FRandomStream Random(7919*(I+1)+Cycle);
            const float R=Radius*(I==1?1.05f:.98f);
            BladeLightningMagic::BuildBolt(*Path,Random,-.075f*R,.075f*R,R,0.f,FMath::DegreesToRadians(110.f));
            BladeLightningMagic::Strike(*Bolt,*Path);
        }
        // Leave breaks between short flashes so the fine V3 forks can read.
        const float RandomPulse=FMath::Frac(FMath::Sin(FMath::FloorToFloat(Clock)*31.17f+I*(79.3f/3.f))*43758.5453f);
        const float Decay=FMath::Lerp(3.2f,5.1f,RandomPulse);
        const float Pulse=RandomPulse<BladeLightningMagic::Fine::SingleFlashChance?0.f:
            .12f+.88f*FMath::Pow(2.f,-FMath::Frac(Clock)*Decay);
        Bolt->SetVariableFloat(TEXT("User._Brightness"),BladeLightningMagic::Brightness*Pulse*(1.f+.7f*Flash));
    }
}

void UFPSMeleeLightningComponent::UpdateFragments(float Length,float Radius,bool bOwnerOnly)
{
    if(!BladeAnchor||!OrbitMesh||!OrbitMaterial)return;
    // Three reusable open, forked electric fragments. Geometry and MIDs are
    // created only on equip; shader gaps and staggered travel break up the orbit.
    if(BladeRings.IsEmpty())
        for(int32 I=0;I<3;++I)
        {
            auto* Ring=NewObject<UStaticMeshComponent>(GetOwner());
            Ring->SetMobility(EComponentMobility::Movable);
            Ring->SetStaticMesh(OrbitMesh);
            Ring->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Ring->SetGenerateOverlapEvents(false);Ring->SetCanEverAffectNavigation(false);
            Ring->SetCastShadow(false);Ring->SetReceivesDecals(false);
            Ring->SetVisibleInRayTracing(false);Ring->bAffectDynamicIndirectLighting=false;Ring->bAffectDistanceFieldLighting=false;
            Ring->ComponentTags.AddUnique(TEXT("WeaponTransientFX"));Ring->SetOnlyOwnerSee(bOwnerOnly);
            if(bOwnerOnly&&!BladeLight)
                if(const auto* Parent=Cast<UPrimitiveComponent>(BladeAnchor->GetAttachParent()))
                    Ring->SetFirstPersonPrimitiveType(Parent->FirstPersonPrimitiveType);
            Ring->SetupAttachment(BladeAnchor);
            GetOwner()->AddInstanceComponent(Ring);Ring->RegisterComponent();
            auto* Material=UMaterialInstanceDynamic::Create(OrbitMaterial,Ring);
            Material->SetScalarParameterValue(TEXT("Phase"),I/3.f);
            Material->SetScalarParameterValue(TEXT("Speed"),I==1?-.23f:.27f+I*.035f);
            Ring->SetMaterial(0,Material);BladeRings.Add(Ring);
        }
    const float Flash=!BladeArcs.IsEmpty()&&BladeArcs.Last().IsValid()?BladeArcs.Last()->BladeFlash():0.f;
    for(int32 I=0;I<BladeRings.Num();++I)
    {
        // Authored fragments occupy only part of a 10 cm radius orbit. They
        // cannot form a solid hoop, even at the brightest instant.
        const float Scale=Radius*(I==1?1.05f:.98f)/10.f;
        FTransform Orbit=BladeLightningMagic::Orbit(BladeAge,Length,I);
        Orbit.SetScale3D(FVector(Scale));
        BladeRings[I]->SetRelativeTransform(Orbit);
        if(auto* Material=Cast<UMaterialInstanceDynamic>(BladeRings[I]->GetMaterial(0)))
            Material->SetScalarParameterValue(TEXT("Flash"),Flash);
    }
}

void UFPSMeleeLightningComponent::ClearFreeArcs()
{
    for(auto& Arc:BladeArcs)if(Arc.IsValid())Arc->Destroy();BladeArcs.Reset();
    for(auto& Bolt:OrbitBolts)if(IsValid(Bolt))
    {
        Bolt->DeactivateImmediate();
        GetOwner()->RemoveInstanceComponent(Bolt);
        Bolt->DestroyComponent();
    }
    for(auto& Path:OrbitPaths)if(IsValid(Path))
    {
        GetOwner()->RemoveInstanceComponent(Path);
        Path->DestroyComponent();
    }
    OrbitBolts.Reset();OrbitPaths.Reset();OrbitCycles.Reset();
    for(auto& Ring:BladeRings)if(IsValid(Ring)){GetOwner()->RemoveInstanceComponent(Ring);Ring->DestroyComponent();}BladeRings.Reset();
}

void UFPSMeleeLightningComponent::ClearBlade()
{
    BladeSurfaceDischarge::Clear(SurfaceDischarge);
    ClearFreeArcs();
    if(BladeLight){GetOwner()->RemoveInstanceComponent(BladeLight);BladeLight->DestroyComponent();BladeLight=nullptr;}
    CachedBladeLightColor=FLinearColor(-1.f,-1.f,-1.f,1.f);CachedBladeLightRadius=-1.f;CachedBladeLightLength=-1.f;CachedBladeLightLumens=-1.f;
    if(BladeAnchor){GetOwner()->RemoveInstanceComponent(BladeAnchor);BladeAnchor->DestroyComponent();BladeAnchor=nullptr;}
    AnchoredBladeMesh.Reset();
    BladeCountdown=0.f;BladeAge=0.f;
}

void UFPSMeleeLightningComponent::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick)
{
    Super::TickComponent(Delta,Type,Tick);
    if(!CachedHealth.IsValid()&&GetOwner())CachedHealth=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();
    if(const auto* Health=CachedHealth.Get();Health&&Health->IsDead())
    {Waves.Reset();ClearBlade();return;}
    // Move pending work out before processing: a kill may append a new wave.
    TArray<FWave> Ready=MoveTemp(Waves);Waves.Reset();
    for(const auto& Wave:Ready)
        if(Wave.Due<=GetWorld()->GetTimeSeconds())ProcessWave(Wave);else Waves.Add(Wave);
    TickBlade(Delta);
    SetComponentTickEnabled(bBladeEnabled||bEMRailBarrelEnabled||!Waves.IsEmpty());
}

void UFPSMeleeLightningComponent::EndPlay(EEndPlayReason::Type Reason)
{
    if(auto* Pawn=Cast<APawn>(GetOwner()))
        Pawn->ReceiveControllerChangedDelegate.RemoveDynamic(this,&ThisClass::PossessionChanged);
    if(auto* M=Profile.Get())M->OnChanged.Remove(ProfileChanged);
    if(FragmentLoadHandle)FragmentLoadHandle->CancelHandle();
    FragmentLoadHandle.Reset();
    if(MeleeLoadHandle)MeleeLoadHandle->CancelHandle();
    MeleeLoadHandle.Reset();
    if(LoadHandle)LoadHandle->CancelHandle();LoadHandle.Reset();
    Waves.Reset();ClearBlade();for(auto& Arc:WorldArcs)if(Arc.IsValid())Arc->Destroy();WorldArcs.Reset();
    Super::EndPlay(Reason);
}
