#include "BlueCrystalSeveredHand.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "../Movement/EntityBodyContact.h"
#include "BlueCrystalKnight.h"
#include "MonsterCombatComponent.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "MonsterPursuitLimits.h"
#include "MonsterToughnessProfiles.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Skills/FPSIceSpikeVolley.h"
#include "../Skills/MagicOcclusion.h"
#include "Engine/DamageEvents.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "HAL/IConsoleManager.h"
#include "Engine/StaticMesh.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#if WITH_EDITOR
#include "AssetRegistry/AssetRegistryModule.h"
#endif
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Particles/ParticleSystem.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"

namespace SeveredHandAssets
{
    const TCHAR* MeshPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/SeveredHand/Meshes/SK_BlueCrystalSeveredHand.SK_BlueCrystalSeveredHand");
    const TCHAR* IdleAnimPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/SeveredHand/Animations/A_SeveredHand_Idle.A_SeveredHand_Idle");
    const TCHAR* PunchAnimPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/SeveredHand/Animations/A_SeveredHand_Punch.A_SeveredHand_Punch");
    const TCHAR* HitAnimPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/SeveredHand/Animations/A_SeveredHand_Hit.A_SeveredHand_Hit");
    const TCHAR* StaggerAnimPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/SeveredHand/Animations/A_SeveredHand_Stagger.A_SeveredHand_Stagger");
    const TCHAR* DeathAnimPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/SeveredHand/Animations/A_SeveredHand_Death.A_SeveredHand_Death");
    const TCHAR* CrystalMatPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Materials/M_BlueCrystalKnight_Crystal.M_BlueCrystalKnight_Crystal");
    const TCHAR* AuraMoteMatPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Materials/M_BlueCrystalKnight_AuraMote.M_BlueCrystalKnight_AuraMote");
    const TCHAR* ShardMeshPath = TEXT("/Game/Skills/IceSpike/SM_IceShard.SM_IceShard");
    const TCHAR* ImpactParticlePath = TEXT("/Game/Skills/IceSpike/P_IceSpikeImpact.P_IceSpikeImpact");
    const TCHAR* ImpactSoundPath = TEXT("/Game/Skills/IceSpike/S_IceImpact.S_IceImpact");
    const TCHAR* SwingSoundPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Audio/S_Anna_SeveredHandPunch.S_Anna_SeveredHandPunch");
    const TCHAR* SwingAttenPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Audio/ATT_Anna_HandPunch_3D.ATT_Anna_HandPunch_3D");
}

ABlueCrystalSeveredHand::ABlueCrystalSeveredHand()
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = true;
    SetReplicateMovement(true);
    SetNetUpdateFrequency(40.f);
    SetMinNetUpdateFrequency(4.f);
    SetNetCullDistanceSquared(FMath::Square(6500.f));
    AutoPossessAI = EAutoPossessAI::Disabled;
    bUseControllerRotationYaw = false;
    Tags.AddUnique(TEXT("BlueCrystalSeveredHand"));

    // Tight flying-navigation capsule ONLY (never blocks firearm ECC_Visibility traces — bullets hit exact animated mesh bones!).
    GetCapsuleComponent()->InitCapsuleSize(20.f, 20.f);
    GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
    GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);

    if (auto* Move = GetCharacterMovement())
    {
        Move->DefaultLandMovementMode = MOVE_Flying;
        Move->SetMovementMode(MOVE_Flying);
        Move->MaxFlySpeed = HoverMoveSpeed;
        Move->BrakingDecelerationFlying = 1400.f;
        Move->GravityScale = 0.f;
        Move->bOrientRotationToMovement = false;
    }

    if (auto* M = GetMesh())
    {
        // Hand FBX faces +X directly; center at capsule middle (+25% scale!)
        M->SetRelativeLocation(FVector(0.f, 0.f, 0.f));
        M->SetRelativeRotation(FRotator(0.f, 0.f, 0.f));
        M->SetRelativeScale3D(FVector(1.25f));
        M->SetCollisionProfileName(TEXT("CharacterMesh"));
        M->SetCollisionObjectType(ECC_Pawn);
        M->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
        M->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
        M->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
        M->bEnableUpdateRateOptimizations = true;
        M->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    }

    Combat = CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("Combat"));
    CreateDefaultSubobject<UCombatStatusFormula>(TEXT("CombatStatus"));
    CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));

    HandAuraLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("HandAuraLight"));
    HandAuraLight->SetupAttachment(RootComponent);
    HandAuraLight->SetUseInverseSquaredFalloff(false);
    HandAuraLight->SetIntensityUnits(ELightUnits::Unitless);
    HandAuraLight->SetLightFalloffExponent(7.5f);
    HandAuraLight->SetAttenuationRadius(350.f);
    HandAuraLight->SetIntensity(1.45f);
    HandAuraLight->SetLightColor(FLinearColor(0.14f, 0.56f, 1.0f));
    HandAuraLight->SetSourceRadius(20.f);
    HandAuraLight->SetSoftSourceRadius(40.f);
    HandAuraLight->SetSpecularScale(0.22f);
    HandAuraLight->SetInverseExposureBlend(0.76f);
    HandAuraLight->SetCastShadows(false);
    HandAuraLight->SetCastVolumetricShadow(false);
    HandAuraLight->SetVolumetricScatteringIntensity(0.f);
    HandAuraLight->MaxDrawDistance = 3200.f;
    HandAuraLight->MaxDistanceFadeRange = 600.f;

    HandMotesISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("HandMotesISM"));
    HandMotesISM->SetupAttachment(RootComponent);
    HandMotesISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    HandMotesISM->SetCanEverAffectNavigation(false);
    HandMotesISM->SetCastShadow(false);
    HandMotesISM->SetVisibleInRayTracing(false);
    HandMotesISM->bAffectDynamicIndirectLighting = false;
    HandMotesISM->bAffectDistanceFieldLighting = false;
    HandMotesISM->bReceivesDecals = false;
    HandMotesISM->SetCullDistances(2200, 3200);
}

void ABlueCrystalSeveredHand::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
    Out.AddUnique(FSoftObjectPath(SeveredHandAssets::MeshPath));
    Out.AddUnique(FSoftObjectPath(SeveredHandAssets::IdleAnimPath));
    Out.AddUnique(FSoftObjectPath(SeveredHandAssets::PunchAnimPath));
    Out.AddUnique(FSoftObjectPath(SeveredHandAssets::HitAnimPath));
    Out.AddUnique(FSoftObjectPath(SeveredHandAssets::StaggerAnimPath));
    Out.AddUnique(FSoftObjectPath(SeveredHandAssets::DeathAnimPath));
    if (bIncludeVisuals)
    {
        Out.AddUnique(FSoftObjectPath(SeveredHandAssets::CrystalMatPath));
        Out.AddUnique(FSoftObjectPath(SeveredHandAssets::AuraMoteMatPath));
        Out.AddUnique(FSoftObjectPath(SeveredHandAssets::ShardMeshPath));
        Out.AddUnique(FSoftObjectPath(SeveredHandAssets::ImpactParticlePath));
        Out.AddUnique(FSoftObjectPath(SeveredHandAssets::ImpactSoundPath));
        Out.AddUnique(FSoftObjectPath(SeveredHandAssets::SwingSoundPath));
        Out.AddUnique(FSoftObjectPath(SeveredHandAssets::SwingAttenPath));
    }
}

void ABlueCrystalSeveredHand::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ABlueCrystalSeveredHand, Health);
    DOREPLIFETIME(ABlueCrystalSeveredHand, State);
    DOREPLIFETIME(ABlueCrystalSeveredHand, NetPunchCue);
    DOREPLIFETIME(ABlueCrystalSeveredHand, HitReactionSerial);
}

void ABlueCrystalSeveredHand::EnsureAssetsLoaded()
{
    if (!HandMesh) HandMesh = LoadObject<USkeletalMesh>(nullptr, SeveredHandAssets::MeshPath);
    if (!IdleClip) IdleClip = LoadObject<UAnimSequence>(nullptr, SeveredHandAssets::IdleAnimPath);
    if (!PunchClip) PunchClip = LoadObject<UAnimSequence>(nullptr, SeveredHandAssets::PunchAnimPath);
    if (!HitClip) HitClip = LoadObject<UAnimSequence>(nullptr, SeveredHandAssets::HitAnimPath);
    if (!StaggerClip) StaggerClip = LoadObject<UAnimSequence>(nullptr, SeveredHandAssets::StaggerAnimPath);
    if (!DeathClip) DeathClip = LoadObject<UAnimSequence>(nullptr, SeveredHandAssets::DeathAnimPath);
    if (GetNetMode() != NM_DedicatedServer)
    {
        if (!PunchSwingSound) PunchSwingSound = LoadObject<USoundBase>(nullptr, SeveredHandAssets::SwingSoundPath);
        if (!PunchSwingAttenuation) PunchSwingAttenuation = LoadObject<USoundAttenuation>(nullptr, SeveredHandAssets::SwingAttenPath);
        if (!PunchHitSound) PunchHitSound = LoadObject<USoundBase>(nullptr, SeveredHandAssets::ImpactSoundPath);
        if (!CachedImpactParticle) CachedImpactParticle = LoadObject<UParticleSystem>(nullptr, SeveredHandAssets::ImpactParticlePath);
        if (!CachedShardMesh) CachedShardMesh = LoadObject<UStaticMesh>(nullptr, SeveredHandAssets::ShardMeshPath);
        if (!CachedCrystalMat) CachedCrystalMat = LoadObject<UMaterialInterface>(nullptr, SeveredHandAssets::CrystalMatPath);
    }
    if (auto* M = GetMesh(); M && HandMesh && M->GetSkeletalMeshAsset() != HandMesh)
    {
        M->SetSkeletalMeshAsset(HandMesh);
    }
}

void ABlueCrystalSeveredHand::BeginPlay()
{
    Super::BeginPlay();
    StandaloneHome = GetActorLocation();
    EnsureAssetsLoaded();
    if (auto* M = GetMesh())
    {
        M->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
        if (HasAuthority())
        {
            // Keep authoritative bone hitboxes fresh on server/DedicatedServer for exact ballistic traces!
            M->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        }
    }
    InitHandAuraVFXLocal();
    MaxHealth = FMath::Max(1.f, MaxHealth * float(MonsterCoreStats::HealthMultiplier()));
    if (HasAuthority())
    {
        Health = MaxHealth;
    }
    if (Combat)
    {
        Combat->HitClip = HitClip;
        Combat->DizzyClip = StaggerClip;
        Combat->RegisterInterruptHandler([this](float Seconds)
        {
            EnterStaggered(Seconds);
        });
        if (HasAuthority())
        {
            MonsterToughnessProfiles::Apply(this, Rank);
        }
    }
    if (auto* Move = GetCharacterMovement())
    {
        Move->SetMovementMode(MOVE_Flying);
        Move->MaxFlySpeed = HoverMoveSpeed;
    }
    // Reconcile replicated state cleanly for late-joining clients (never overwrite Dead/Staggered/Punch with Idle!).
    if (State == ESeveredHandState::Dead)
    {
        GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        if (auto* M = GetMesh())
        {
            M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            if (GetNetMode() == NM_DedicatedServer) M->SetComponentTickEnabled(false);
            else M->SetVisibility(false, true);
        }
        if (HandAuraLight) { HandAuraLight->SetIntensity(0.f); HandAuraLight->SetVisibility(false, true); }
        if (HandMotesISM) { HandMotesISM->SetVisibility(false, true); }
    }
    else if (State == ESeveredHandState::Staggered) { PlayHandClip(StaggerClip, true, 1.f); }
    else if (State == ESeveredHandState::HitReaction) { PlayHandClip(HitClip, false, 1.f); }
    else if (State == ESeveredHandState::Punch) { PlayHandClip(PunchClip, false, 1.f); }
    else if (State == ESeveredHandState::AirToss) { PlayHandClip(IdleClip, true, 1.35f); }
    else { PlayHandClip(IdleClip, true, 1.f); }
}

void ABlueCrystalSeveredHand::EndPlay(const EEndPlayReason::Type Reason)
{
    // (Optional questline ally registry omitted until BrokenDaggerQuest publishes.)
    if (UWorld* World = GetWorld())
    {
        World->GetTimerManager().ClearTimer(ShatterBurstTimer);
    }
    Super::EndPlay(Reason);
}

void ABlueCrystalSeveredHand::InitializeFromKnight(ABlueCrystalKnight* InOwnerKnight, APawn* InitialTarget)
{
    OwnerKnight = InOwnerKnight;
    CurrentTarget = InitialTarget;
    TargetMemoryUntil = InitialTarget ? GetWorld()->GetTimeSeconds()+12. : -1.;
    if (InOwnerKnight && InOwnerKnight->ActorHasTag(TEXT("DevelopmentSpawned")))
    {
        Tags.AddUnique(TEXT("DevelopmentSpawned"));
    }
    if (InOwnerKnight && InOwnerKnight->ActorHasTag(TEXT("Friendly")))
    {
        Tags.AddUnique(TEXT("Friendly"));
        Tags.AddUnique(TEXT("PlayerAlly"));
        // (Optional questline ally registry omitted until BrokenDaggerQuest publishes.)
    }
}

void ABlueCrystalSeveredHand::LaunchFromSkyThrow(const FVector& InTossVelocity, float InArcDuration)
{
    if (!HasAuthority() || IsDead()) return;
    State = ESeveredHandState::AirToss;
    AirTossVelocity = InTossVelocity;
    AirTossElapsed = 0.f;
    AirTossDuration = FMath::Max(0.25f, InArcDuration);
    PunchCooldownRemaining = FMath::Max(PunchCooldownRemaining, AirTossDuration + 0.55f);
    PlayHandClip(IdleClip, true, 1.35f);
    ForceNetUpdate();
}

void ABlueCrystalSeveredHand::ShatterWithOwner()
{
    if (!HasAuthority() || IsDead()) return;
    Health = 0.f;
    EnterDeath();
}

void ABlueCrystalSeveredHand::PlayHandClip(UAnimSequence* Clip, bool bLoop, float PlayRate)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    auto* M = GetMesh();
    if (!M || !Clip) return;
    M->SetAnimationMode(EAnimationMode::AnimationSingleNode);
    M->PlayAnimation(Clip, bLoop);
    M->SetPlayRate(PlayRate);
}

APawn* ABlueCrystalSeveredHand::ResolveCombatTarget()
{
    UWorld* World = GetWorld();
    if (!World) return nullptr;
    const double Now = World->GetTimeSeconds();
    const auto* Knight = OwnerKnight.Get();
    const FVector Anchor = Knight ? Knight->GetActorLocation() : StandaloneHome;
    const FVector Here = GetActorLocation();
    const FMonsterPursuitLimits Limits(4200.f,false);
    const bool bAllyMode = ActorHasTag(TEXT("Friendly"));
    // A hit cannot redirect a committed punch during the wind-up.
    if (State == ESeveredHandState::Punch)
        return (bAllyMode || MonsterTargeting::CanAcquireOpponent(CurrentTarget.Get())) ? CurrentTarget.Get() : nullptr;
    if (FVector::DistSquared(Here,Anchor) > FMath::Square(Limits.OuterRadius)) return nullptr;
    auto Eligible = [&](APawn* P, bool Retain)
    {
        if (!IsValid(P) || P == this || P == Knight || P->IsActorBeingDestroyed()) return false;
        const float Bound = Retain ? Limits.OuterRadius : Limits.Radius;
        if (FVector::DistSquared(P->GetActorLocation(),Anchor)>FMath::Square(Bound)) return false;
        if (bAllyMode)
        {
            const auto* MC = P->FindComponentByClass<UMonsterCombatComponent>();
            return MC && !MC->IsDead() && !P->ActorHasTag(TEXT("Friendly"));
        }
        if (!MonsterTargeting::CanAcquireOpponent(P)) return false;
        const auto* Status = P->FindComponentByClass<UCombatStatusFormula>();
        return !Status || !Status->IsImmune();
    };
    // All acquisition paths use the knight as anchor. Her explicit order
    // wins, but a returning hand remembers a hit even during recovery.
    constexpr float DiscoveryRange = 2600.f;
    if (Knight && Eligible(Knight->GetActiveCombatTarget(),false))
    {
        TargetMemoryUntil = Now + 12.;
        return Knight->GetActiveCombatTarget();
    }
    // An expired knight order must not become permanent through-wall tracking.
    if (APawn* Tracked = CurrentTarget.Get(); Eligible(Tracked,true))
    {
        if (!bAllyMode && State == ESeveredHandState::Hover)
        {
            APawn* Next = Combat->Threat.Challenger(this,Tracked,true,[&](APawn* P,bool Hit)
            {
                if (!Eligible(P,Hit)) return false;
                const FVector Point = MonsterTargeting::ContactBody(P)->GetActorLocation();
                const float Range = Hit ? FMonsterPursuitLimits::RetentionRadius(DiscoveryRange,DiscoveryRange) : DiscoveryRange;
                return FVector::DistSquared(Here,Point)<=FMath::Square(Range) && MonsterSpellAim::ClearSegment(this,P,Here,Point);
            });
            if (Next)
            {
                TargetMemoryUntil = Now + 12.;
                return Next;
            }
        }
        if (Now >= NextTargetScanAt)
        {
            NextTargetScanAt = Now + .1;
            const FVector Point = MonsterTargeting::ContactBody(Tracked)->GetActorLocation();
            const float Retention = FMonsterPursuitLimits::RetentionRadius(DiscoveryRange,DiscoveryRange);
            if (FVector::DistSquared(Here,Point) <= FMath::Square(Retention) &&
                MonsterSpellAim::ClearSegment(this,Tracked,Here,Point))
                TargetMemoryUntil = Now + 12.;
        }
        if (Now < TargetMemoryUntil) return Tracked;
        NextTargetScanAt = 0.;
    }
    if (Now < AttackerUntil && Eligible(RecentAttacker.Get(),true))
    {
        TargetMemoryUntil = AttackerUntil;
        if (APawn* Strongest = Combat->Threat.BestAttacker(this,[&](APawn* P){return Eligible(P,true);})) return Strongest;
        return RecentAttacker.Get();
    }
    if (Now < NextTargetScanAt) return nullptr;
    NextTargetScanAt = Now + .1;
    APawn* Best = nullptr;
    double BestDistSq = FMath::Square(DiscoveryRange);
    auto Consider = [&](APawn* P)
    {
        if (!Eligible(P,false)) return;
        const FVector Aim = MonsterTargeting::ContactBody(P)->GetActorLocation();
        const double D2 = FVector::DistSquared(Here,Aim);
        if (D2 <= BestDistSq && MonsterSpellAim::ClearSegment(this,P,Here,Aim))
        {
            BestDistSq = D2;
            Best = P;
        }
    };
    if (bAllyMode)
    {
        TArray<APawn*> Nearby;
        MonsterTargeting::GatherNearbyHostiles(this,DiscoveryRange,Nearby);
        for (APawn* P : Nearby) Consider(P);
    }
    else
    {
        TArray<APawn*> Nearby;
        MonsterTargeting::GatherAreaOpponents(World,Here,DiscoveryRange,Nearby);
        for (APawn* P : Nearby) Consider(P);
    }
    if (Best) TargetMemoryUntil = Now + 12.;
    return Best;
}

float ABlueCrystalSeveredHand::TakeDamage(float Damage, const FDamageEvent& Event, AController* InstigatorCtrl, AActor* Causer)
{
    if (!HasAuthority() || IsDead() || Damage <= 0.f) return 0.f;
    const bool bAllyMode = ActorHasTag(TEXT("Friendly"));
    if (Causer == OwnerKnight.Get()) return 0.f;
    if (bAllyMode)
    {
        const APawn* AttackerPawn = InstigatorCtrl ? InstigatorCtrl->GetPawn().Get() : Cast<APawn>(Causer);
        if ((AttackerPawn && AttackerPawn->IsPlayerControlled()) || (Causer && Causer->ActorHasTag(TEXT("Friendly"))))
            return 0.f;
    }
    else
    {
        if (Causer && Causer->FindComponentByClass<UMonsterCombatComponent>() != nullptr && !Causer->ActorHasTag(TEXT("Friendly")))
            return 0.f;
    }

    float EffectiveDamage = Damage;
    if (UDevelopmentTuningSubsystem::ShouldOneHitKill(this, InstigatorCtrl, Causer))
    {
        EffectiveDamage = Health + 10.f;
    }
    else
    {
        EffectiveDamage = CombatFormulaRuntime::MitigateMonster(
            this, Damage, Event.DamageTypeClass ? Event.DamageTypeClass->GetDefaultObject<UDamageType>() : nullptr, Causer);
    }
    if (EffectiveDamage <= 0.f) return 0.f;

    const float Applied = FMath::Min(Health, EffectiveDamage);
    Health = FMath::Max(0.f, Health - Applied);
    APawn* Source = MonsterTargeting::DamageSourcePawn(InstigatorCtrl,Causer);
    if (Health > 0.f && !bAllyMode && MonsterTargeting::CanAcquireOpponent(Source))
    {
        RecentAttacker = Source;
        AttackerUntil = GetWorld()->GetTimeSeconds()+12.;
        if (CurrentTarget.Get() == Source) TargetMemoryUntil = AttackerUntil;
        NextTargetScanAt = 0.;
    }
    if (Combat) Combat->ReceiveHit(Applied, Source, MonsterToughness::FormOf(Event.DamageTypeClass));
    if (Health <= 0.f)
    {
        EnterDeath();
        if (!bAllyMode)
        {
            ColdSteelSkills::NotifyKillByOwner(GetGameInstance(), InstigatorCtrl, this);
            ColdSteelSkills::AwardKillByOwner(GetGameInstance(), InstigatorCtrl, this, ExperienceReward);
        }
    }
    else if (State != ESeveredHandState::Staggered && State != ESeveredHandState::Punch && State != ESeveredHandState::AirToss && HitReactionCooldownRemaining <= 0.f)
    {
        EnterHitReaction();
    }
    ForceNetUpdate();
    return Applied;
}

void ABlueCrystalSeveredHand::EnterHitReaction()
{
    if (!HasAuthority() || IsDead() || State == ESeveredHandState::Staggered) return;
    State = ESeveredHandState::HitReaction;
    HitReactionRemaining = FMath::Max(0.25f, HitReactionDuration);
    HitReactionCooldownRemaining = FMath::Max(HitReactionRemaining + 0.25f, HitReactionCooldown);
    ++HitReactionSerial;
    LastSeenHitSerial = HitReactionSerial;
    PlayHandClip(HitClip, false, 1.f);
    // Crisp recoil nudge away from facing direction
    AddActorWorldOffset(-GetActorForwardVector().GetSafeNormal() * 18.f, true);
    ForceNetUpdate();
}

void ABlueCrystalSeveredHand::EnterStaggered(float DurationSeconds)
{
    if (!HasAuthority() || IsDead()) return;
    State = ESeveredHandState::Staggered;
    PunchElapsed = 0.f;
    LocalPunchAudioElapsed = -1.f;
    bLocalPunchAudioPlayed = false;
    PunchHitActors.Reset();
    HitReactionRemaining = 0.f;
    StaggerRemaining = FMath::Max(0.85f, DurationSeconds > 0.f ? DurationSeconds : DefaultStaggerDuration);
    PunchCooldownRemaining = FMath::Max(PunchCooldownRemaining, 0.75f);
    PlayHandClip(StaggerClip, true, 1.f);
    ForceNetUpdate();
}

void ABlueCrystalSeveredHand::EnterDeath()
{
    if (State == ESeveredHandState::Dead) return;
    State = ESeveredHandState::Dead;
    LocalPunchAudioElapsed = -1.f;
    bLocalPunchAudioPlayed = false;
    GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    if (auto* M = GetMesh()) M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    if (HandAuraLight) { HandAuraLight->SetIntensity(0.f); HandAuraLight->SetVisibility(false, true); }
    if (HandMotesISM) { HandMotesISM->SetVisibility(false, true); }
    if (auto* Move = GetCharacterMovement()) Move->StopMovementImmediately();
    if (GetNetMode() == NM_DedicatedServer && GetMesh()) GetMesh()->SetComponentTickEnabled(false);
    PlayHandClip(DeathClip, false, 1.f);
    if (HasAuthority())
    {
        MulticastShatterDeath(GetActorLocation());
        ForceNetUpdate();
        SetLifeSpan(1.45f);
    }
}

void ABlueCrystalSeveredHand::OnRep_State()
{
    if (State == ESeveredHandState::Dead)
    {
        GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        if (auto* M = GetMesh()) M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        if (HandAuraLight) { HandAuraLight->SetIntensity(0.f); HandAuraLight->SetVisibility(false, true); }
        if (HandMotesISM) { HandMotesISM->SetVisibility(false, true); }
        PlayHandClip(DeathClip, false, 1.f);
        SpawnShatterVFXLocal();
    }
    else if (State == ESeveredHandState::Staggered)
    {
        PlayHandClip(StaggerClip, true, 1.f);
    }
    else if (State == ESeveredHandState::HitReaction)
    {
        PlayHandClip(HitClip, false, 1.f);
    }
    else if (State == ESeveredHandState::AirToss)
    {
        PlayHandClip(IdleClip, true, 1.35f);
    }
    else if (State == ESeveredHandState::Hover)
    {
        PlayHandClip(IdleClip, true, 1.f);
    }
}

void ABlueCrystalSeveredHand::OnRep_HitReaction()
{
    if (HitReactionSerial == LastSeenHitSerial || State == ESeveredHandState::Dead || State == ESeveredHandState::Staggered) return;
    LastSeenHitSerial = HitReactionSerial;
    PlayHandClip(HitClip, false, 1.f);
}

void ABlueCrystalSeveredHand::OnRep_PunchCue()
{
    if (NetPunchCue.Serial == LastSeenPunchSerial || State == ESeveredHandState::Dead) return;
    LastSeenPunchSerial = NetPunchCue.Serial;
    PlayHandClip(PunchClip, false, 1.f);
    // Sync mastered S_Anna_SeveredHandPunch (0.36s, peak @ 0.174s) to fire @ 0.18s -> peak lands dead-on 0.354s punch launch/impact!
    float Elapsed = 0.f;
    if (NetPunchCue.StartServerTime > 0.0 && GetWorld())
    {
        const auto* GS = GetWorld()->GetGameState();
        const double ServerNow = GS ? GS->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
        Elapsed = FMath::Max(0.f, float(ServerNow - NetPunchCue.StartServerTime));
    }
    LocalPunchAudioElapsed = Elapsed;
    bLocalPunchAudioPlayed = (Elapsed > 0.25f);
}

void ABlueCrystalSeveredHand::MulticastPunchHitFX_Implementation(FVector_NetQuantize HitPos, FVector_NetQuantizeNormal HitNormal)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    UWorld* World = GetWorld();
    if (!World) return;
    if (auto* Fluid = World->GetSubsystem<UFluidPresentationSubsystem>())
    {
        Fluid->EmitColdImpact(HitPos, HitNormal);
    }
    if (CachedImpactParticle)
    {
        UGameplayStatics::SpawnEmitterAtLocation(World, CachedImpactParticle, HitPos, HitNormal.Rotation(), FVector(0.85f), true, EPSCPoolMethod::AutoRelease);
    }
    if (PunchHitSound)
    {
        ColdSteelSpatialAudio::PlayAtLocation(World, PunchHitSound, HitPos, EColdSteelAudioTier::SkillAndMagic, 0.85f, 0.92f);
    }
}

void ABlueCrystalSeveredHand::MulticastAirIgniteFX_Implementation(FVector_NetQuantize Pos)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    UWorld* World = GetWorld();
    if (!World) return;
    if (auto* Fluid = World->GetSubsystem<UFluidPresentationSubsystem>())
    {
        Fluid->EmitColdImpact(Pos, FVector::UpVector);
    }
    if (PunchHitSound)
    {
        UGameplayStatics::PlaySoundAtLocation(this, PunchHitSound, Pos, 0.85f, 1.15f, 0.f, PunchSwingAttenuation);
    }
}

void ABlueCrystalSeveredHand::MulticastShatterDeath_Implementation(FVector_NetQuantize Pos)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    SpawnShatterVFXLocal();
}

void ABlueCrystalSeveredHand::SpawnShatterVFXLocal()
{
    if (bDeathVFXPlayed || GetNetMode() == NM_DedicatedServer) return;
    bDeathVFXPlayed = true;
    UWorld* World = GetWorld();
    if (!World) return;
    const FVector Pos = GetActorLocation();
    // Initial arcane destabilization crack flash at t=0.0s (while A_SeveredHand_Death convulses & plunges!)
    if (auto* Fluid = World->GetSubsystem<UFluidPresentationSubsystem>())
    {
        Fluid->EmitColdImpact(Pos, FVector::UpVector);
    }
    if (PunchHitSound)
    {
        ColdSteelSpatialAudio::PlayAtLocation(this, PunchHitSound, Pos, EColdSteelAudioTier::SkillAndMagic, 0.92f, 0.96f);
    }
    // Delayed crystal shatter explosion right when the tumbling hand hits peak crash @ 0.72s!
    TWeakObjectPtr<ABlueCrystalSeveredHand> WeakSelf(this);
    World->GetTimerManager().SetTimer(ShatterBurstTimer, [WeakSelf]()
    {
        ABlueCrystalSeveredHand* Self = WeakSelf.Get();
        if (!Self || !Self->GetWorld()) return;
        const FVector CrashPos = Self->GetActorLocation() + FVector(0.f, 0.f, -52.f);
        if (auto* Fluid = Self->GetWorld()->GetSubsystem<UFluidPresentationSubsystem>())
        {
            Fluid->EmitColdImpact(CrashPos, FVector::UpVector);
        }
        if (Self->CachedShardMesh && Self->CachedCrystalMat)
        {
            if (auto* Frags = Self->GetWorld()->SpawnActor<AFPSIceSpikeFragments>(CrashPos, FRotator::ZeroRotator))
            {
                Frags->Setup(Self->CachedShardMesh, Self->CachedCrystalMat, FVector::UpVector);
            }
        }
        if (Self->PunchHitSound)
        {
            ColdSteelSpatialAudio::PlayAtLocation(Self, Self->PunchHitSound, CrashPos, EColdSteelAudioTier::SkillAndMagic, 1.05f, 0.74f);
        }
        if (auto* M = Self->GetMesh())
        {
            M->SetVisibility(false, true);
        }
    }, 0.72f, false);
}

void ABlueCrystalSeveredHand::ExecutePunchImpact()
{
    if (!HasAuthority()) return;
    UWorld* World = GetWorld();
    if (!World) return;

    const FVector Fwd = GetActorForwardVector().GetSafeNormal();
    const FVector Start = GetActorLocation();
    const FVector End = Start + Fwd * PunchHitRange;

    FCollisionQueryParams Query(SCENE_QUERY_STAT(SeveredHandPunch), false, this);
    if (OwnerKnight.IsValid()) Query.AddIgnoredActor(OwnerKnight.Get());

    TArray<FHitResult> Hits;
    World->SweepMultiByChannel(Hits, Start, End, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeSphere(70.f), Query);

    const bool bAllyMode = ActorHasTag(TEXT("Friendly"));
    for (const FHitResult& H : Hits)
    {
        AActor* Victim = H.GetActor();
        if (!Victim || Victim == OwnerKnight.Get() || PunchHitActors.Contains(Victim)) continue;
        if (bAllyMode)
        {
            const auto* MC = Victim->FindComponentByClass<UMonsterCombatComponent>();
            if (!MC || MC->IsDead() || Victim->ActorHasTag(TEXT("Friendly"))) continue;
        }
        else
        {
            // Never hit fellow hostile monsters
            if (Victim->FindComponentByClass<UMonsterCombatComponent>() != nullptr && !Victim->ActorHasTag(TEXT("Friendly"))) continue;
        }

        // Prevent the wide 70 cm sweep sphere from clipping victims behind thin walls, pillar edges, or IceWalls!
        {
            FCollisionQueryParams OccQ(SCENE_QUERY_STAT(SeveredHandPunchOcc), false, this);
            if (OwnerKnight.IsValid()) OccQ.AddIgnoredActor(OwnerKnight.Get());
            OccQ.AddIgnoredActor(Victim);
            FHitResult BlockHit;
            if (MagicOcclusion::TraceBlocker(World, Start, Victim->GetActorLocation() + FVector(0.f, 0.f, 20.f), OccQ, BlockHit, this))
            {
                continue;
            }
        }

        PunchHitActors.Add(Victim);
        const FVector ImpactPt = H.ImpactPoint.IsNearlyZero() ? Victim->GetActorLocation() : FVector(H.ImpactPoint);
        const FVector ImpactNrm = H.ImpactNormal.IsNearlyZero() ? -Fwd : FVector(H.ImpactNormal);

        // Deal punch damage (UStatusMagicDamage already scales with Magic Vulnerability downstream!)
        const float Applied = UGameplayStatics::ApplyDamage(Victim, PunchDamage, GetController(), this, UStatusMagicDamage::StaticClass());
        if (Applied <= 0.f) continue;

        // Core signature mechanic: +1 stack of Magic Vulnerability (魔力易伤) lasting 5.0s, UNLIMITED STACKING!
        if (auto* Status = UCombatStatusFormula::GetOrAdd(Victim))
        {
            Status->AddMagicVulnerabilityUncapped(1, MagicVulnerabilityDuration);
        }

        MulticastPunchHitFX(ImpactPt, ImpactNrm);
    }
}

void ABlueCrystalSeveredHand::TickServerAI(float DeltaSeconds)
{
    // Automatically shatter if Owner Anna has died
    if (OwnerKnight.IsValid() && OwnerKnight->IsDead())
    {
        ShatterWithOwner();
        return;
    }

    APawn* Target = ResolveCombatTarget();
    if (Target != CurrentTarget.Get()) FlySteerMemory.Reset();
    CurrentTarget = Target;
    PunchCooldownRemaining = FMath::Max(0.f, PunchCooldownRemaining - DeltaSeconds);
    HitReactionCooldownRemaining = FMath::Max(0.f, HitReactionCooldownRemaining - DeltaSeconds);

    if (State == ESeveredHandState::AirToss)
    {
        AirTossElapsed += DeltaSeconds;
        // Parabolic upward toss launched from Anna's right hand -> spins through the air -> ignites levitation!
        AirTossVelocity.Z -= 540.f * DeltaSeconds;
        AddActorWorldOffset(AirTossVelocity * DeltaSeconds, true);
        if (AirTossElapsed < AirTossDuration * 0.78f)
        {
            AddActorLocalRotation(FRotator(340.f * DeltaSeconds, 95.f * DeltaSeconds, 420.f * DeltaSeconds));
        }
        else
        {
            const FRotator LevelRot(0.f, GetActorRotation().Yaw, 0.f);
            SetActorRotation(FMath::RInterpTo(GetActorRotation(), LevelRot, DeltaSeconds, 14.f));
        }
        if (AirTossElapsed >= AirTossDuration)
        {
            SetActorRotation(FRotator(0.f, GetActorRotation().Yaw, 0.f));
            State = ESeveredHandState::Hover;
            PlayHandClip(IdleClip, true, 1.f);
            MulticastAirIgniteFX(GetActorLocation());
            ForceNetUpdate();
        }
        return;
    }

    if (State == ESeveredHandState::Staggered)
    {
        StaggerRemaining -= DeltaSeconds;
        // Combat->IsControlled() reads this same Staggered state. Waiting for
        // it to clear here deadlocks the hand. Only independent effects extend it.
        if (StaggerRemaining <= 0.f)
        {
            const auto* Status = FindComponentByClass<UCombatStatusFormula>();
            if ((Combat && Combat->StunSecondsRemaining() > 0.f) ||
                (Status && (Status->IsFrozen() || Status->IsPetrified() || Status->IsStunned()))) return;
            State = ESeveredHandState::Hover;
            if (Combat) Combat->FinishReaction();
            StaggerRemaining = 0.f;
            PlayHandClip(IdleClip, true, 1.f);
            ForceNetUpdate();
        }
        return;
    }

    if (State == ESeveredHandState::HitReaction)
    {
        HitReactionRemaining -= DeltaSeconds;
        if (HitReactionRemaining <= 0.f)
        {
            State = ESeveredHandState::Hover;
            HitReactionRemaining = 0.f;
            PlayHandClip(IdleClip, true, 1.f);
            ForceNetUpdate();
        }
        return;
    }

    if (State == ESeveredHandState::Punch)
    {
        PunchElapsed += DeltaSeconds;
        // Track predicted target intercept during punch wind-up (0..0.30s) so strafing targets are cleanly cut off!
        if (Target && PunchElapsed < 0.30f)
        {
            const FVector LeadPt = MonsterSpellAim::InterceptPoint2D(
                this, Target, GetActorLocation(), 1050.f, FMath::Max(0.f, 0.34f - PunchElapsed), 420.f, 280.f, 0.85f);
            const FVector AimVec = (FVector(LeadPt.X, LeadPt.Y, Target->GetActorLocation().Z + 42.f) - GetActorLocation());
            const FVector AimDir2D = FVector(AimVec.X, AimVec.Y, 0.f).GetSafeNormal();
            if (!AimDir2D.IsNearlyZero())
            {
                const FRotator AimRot(FMath::Clamp(AimVec.Rotation().Pitch, -24.f, 24.f), AimDir2D.Rotation().Yaw, 0.f);
                SetActorRotation(FMath::RInterpTo(GetActorRotation(), AimRot, DeltaSeconds, 13.f));
            }
        }
        // High-impact supersonic corkscrew punch lunge during 0.32s..0.46s matching +25% scaled A_SeveredHand_Punch!
        const float PunchSlice = FMath::Min(PunchElapsed,.46f) - FMath::Max(PunchElapsed-DeltaSeconds,.32f);
        if (!bPunchLungeBlocked && PunchSlice > 0.f)
        {
            const auto* Status = Combat->ResolveStatusComponent();
            const float Rate = !Status ? 1.f : (Status->BlocksMovement() ? 0.f : FMath::Clamp(Status->MovementMultiplier(),0.f,1.f));
            FVector LungeStep = GetActorForwardVector().GetSafeNormal() * (1050.f * PunchSlice * Rate);
            if (const auto* Body=GetWorld()->GetSubsystem<UEntityContactSubsystem>())
                LungeStep=Body->LimitAttackStep(this,LungeStep);
            FHitResult LungeHit;
            AddActorWorldOffset(LungeStep, true, &LungeHit);
            if (LungeHit.bBlockingHit && (!LungeHit.GetActor() || !LungeHit.GetActor()->IsA<APawn>()))
            {
                bPunchLungeBlocked = true;
            }
        }
        if (!bPunchLungeBlocked && PunchElapsed >= 0.36f && PunchElapsed-DeltaSeconds < 0.52f)
        {
            ExecutePunchImpact();
        }
        if (PunchElapsed >= 1.07f)
        {
            State = ESeveredHandState::Hover;
            PunchElapsed = 0.f;
            PunchCooldownRemaining = PunchCooldown;
            PlayHandClip(IdleClip, true, 1.f);
            ForceNetUpdate();
        }
        return;
    }

    if (const auto* Status = FindComponentByClass<UCombatStatusFormula>();
        Status && (Status->IsFrozen() || Status->IsPetrified()))
    {
        return;
    }

    if (!Target)
    {
        // Return toward owner knight if out of combat / leashed
        if (const ABlueCrystalKnight* K = OwnerKnight.Get(); K || !ActorHasTag(TEXT("Friendly")))
        {
            const FVector HomePt = K ? K->GetActorLocation() + FVector(0.f, 0.f, 125.f) : StandaloneHome;
            if (FVector::Dist(GetActorLocation(), HomePt) > 420.f)
            {
                const FVector ReturnDir = (HomePt - GetActorLocation()).GetSafeNormal();
                const double NowSec = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
                const FVector Steer = MonsterContextSteering::ComputeFlyingSteeringDir3D(this, ReturnDir, nullptr, FlySteerMemory, NowSec);
                AddActorWorldOffset((Steer.IsNearlyZero() ? ReturnDir : Steer) * (HoverMoveSpeed * 0.85f * DeltaSeconds), true);
            }
        }
        return;
    }

    const FVector MyLoc = GetActorLocation();
    const FVector RawTargetChest = Target->GetActorLocation() + FVector(0.f, 0.f, 42.f);
    const float Dist = FVector::Dist(MyLoc, RawTargetChest);
    const FVector PredictedChase = MonsterSpellAim::PredictTargetPosition(this, Target, 0.32f, 220.f, 0.78f);
    const FVector TargetChest(PredictedChase.X, PredictedChase.Y, RawTargetChest.Z);
    FVector ToTarget = TargetChest - MyLoc;
    const FVector Dir2D = FVector(ToTarget.X, ToTarget.Y, 0.f).GetSafeNormal();

    if (!Dir2D.IsNearlyZero())
    {
        const FRotator DesiredRot(FMath::Clamp(ToTarget.Rotation().Pitch, -24.f, 24.f), Dir2D.Rotation().Yaw, 0.f);
        SetActorRotation(FMath::RInterpTo(GetActorRotation(), DesiredRot, DeltaSeconds, 9.5f));
    }

    // Desired floating altitude: clear the ground smoothly while hovering near player chest height
    float TargetZ = RawTargetChest.Z + FMath::Sin(HoverClock * 3.1f) * 14.f;
    FHitResult Ground;
    FCollisionQueryParams GQuery(SCENE_QUERY_STAT(SeveredHandGround), false, this);
    if (GetWorld()->LineTraceSingleByChannel(Ground, MyLoc + FVector(0, 0, 80.f), MyLoc - FVector(0, 0, 420.f), ECC_WorldStatic, GQuery))
    {
        TargetZ = FMath::Max(TargetZ, Ground.ImpactPoint.Z + HoverHeightAboveGround * 0.72f);
    }

    if (Dist <= PunchTriggerRange && PunchCooldownRemaining <= 0.f
        && MonsterSpellAim::ClearSegment(this, Target, MyLoc, RawTargetChest))
    {
        // Lock initial punch direction onto predicted 2D intercept point!
        const FVector PunchLead = MonsterSpellAim::InterceptPoint2D(this, Target, MyLoc, 1050.f, 0.34f, 420.f, 280.f, 0.85f);
        const FVector PunchDirVec = (FVector(PunchLead.X, PunchLead.Y, RawTargetChest.Z) - MyLoc).GetSafeNormal();
        const FVector PunchDir2D = FVector(PunchDirVec.X, PunchDirVec.Y, 0.f).GetSafeNormal();
        if (!PunchDir2D.IsNearlyZero())
        {
            SetActorRotation(FRotator(FMath::Clamp(PunchDirVec.Rotation().Pitch, -24.f, 24.f), PunchDir2D.Rotation().Yaw, 0.f));
        }

        State = ESeveredHandState::Punch;
        PunchElapsed = 0.f;
        bPunchHitDelivered = false;
        bPunchLungeBlocked = false;
        PunchHitActors.Reset();
        ++NetPunchCue.Serial;
        NetPunchCue.PunchDir = !PunchDir2D.IsNearlyZero() ? PunchDir2D : (!Dir2D.IsNearlyZero() ? Dir2D : GetActorForwardVector());
        const auto* GS = GetWorld()->GetGameState();
        NetPunchCue.StartServerTime = GS ? GS->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
        LastSeenPunchSerial = NetPunchCue.Serial;
        PlayHandClip(PunchClip, false, 1.f);
        LocalPunchAudioElapsed = 0.f;
        bLocalPunchAudioPlayed = false;
        ForceNetUpdate();
        return;
    }

    // Glide briskly around cave pillars/walls via 3D Context Steering + wall-tangent slide (zero corner jamming!)
    const float DesiredRange = PunchTriggerRange * 0.78f;
    FVector DesiredMoveDir = FVector::ZeroVector;
    if (Dist > DesiredRange)
    {
        DesiredMoveDir = (FVector(TargetChest.X, TargetChest.Y, TargetZ) - MyLoc).GetSafeNormal();
    }
    else
    {
        // Menacing orbital weave while PunchCooldown ticks down
        const FVector Tangent = FVector::CrossProduct(FVector::UpVector, Dir2D).GetSafeNormal();
        DesiredMoveDir = (Tangent * 0.75f + FVector(0.f, 0.f, FMath::Clamp((TargetZ - MyLoc.Z) * 0.02f, -0.35f, 0.35f))).GetSafeNormal();
    }
    const double NowSec = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
    const FVector SteerDir = MonsterContextSteering::ComputeFlyingSteeringDir3D(
        this, DesiredMoveDir, Target, FlySteerMemory, NowSec);
    FVector NewVel = (SteerDir.IsNearlyZero() ? DesiredMoveDir : SteerDir) * HoverMoveSpeed;
    // Blend gentle altitude tracking when not actively climbing over an obstacle
    if (FMath::Abs(SteerDir.Z) < 0.25f)
    {
        NewVel.Z = FMath::Clamp((TargetZ - MyLoc.Z) * 4.2f, -340.f, 340.f);
    }
    FHitResult MoveHit;
    const auto* Contacts=GetWorld()->GetSubsystem<UEntityContactSubsystem>();
    const FVector Drive=Contacts?Contacts->LimitAttackStep(this,NewVel*DeltaSeconds):NewVel*DeltaSeconds;
    AddActorWorldOffset(Drive, true, &MoveHit);
    if (MoveHit.bBlockingHit && MoveHit.Time < 0.95f)
    {
        FlySteerMemory.NextSteerEvalAt = 0.0;
        const FVector Remain = Drive * (1.f - MoveHit.Time);
        const FVector Slide = FVector::VectorPlaneProject(Remain, MoveHit.ImpactNormal);
        if (!Slide.IsNearlyZero())
        {
            AddActorWorldOffset(Contacts?Contacts->LimitAttackStep(this,Slide):Slide, true);
        }
    }
}

void ABlueCrystalSeveredHand::InitHandAuraVFXLocal()
{
    if (GetNetMode() == NM_DedicatedServer)
    {
        if (HandAuraLight) { HandAuraLight->SetVisibility(false, true); HandAuraLight->SetIntensity(0.f); }
        if (HandMotesISM) { HandMotesISM->SetVisibility(false, true); }
        return;
    }
    if (bHandAuraInit) return;
    bHandAuraInit = true;
    if (HandMotesISM)
    {
        if (UStaticMesh* ShardSM = LoadObject<UStaticMesh>(nullptr, SeveredHandAssets::ShardMeshPath))
        {
            HandMotesISM->SetStaticMesh(ShardSM);
        }
        if (UMaterialInterface* MoteMat = LoadObject<UMaterialInterface>(nullptr, SeveredHandAssets::AuraMoteMatPath))
        {
            HandMotesISM->SetMaterial(0, MoteMat);
        }
        HandMotesISM->ClearInstances();
        for (int32 i = 0; i < 14; ++i)
        {
            HandMotesISM->AddInstance(FTransform(FRotator::ZeroRotator, FVector::ZeroVector, FVector(0.01f)), false);
        }
    }
}

void ABlueCrystalSeveredHand::TickHandAuraVFXLocal(float DeltaSeconds)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    static IConsoleVariable* CVarAura = IConsoleManager::Get().FindConsoleVariable(TEXT("fps.BlueCrystalKnight.CrystalAuraVFX"));
    const bool bEnable = (!CVarAura || CVarAura->GetInt() != 0) && (State != ESeveredHandState::Dead);
    if (!bEnable)
    {
        if (HandAuraLight && HandAuraLight->IsVisible()) HandAuraLight->SetVisibility(false, true);
        if (HandMotesISM && HandMotesISM->IsVisible()) HandMotesISM->SetVisibility(false, true);
        return;
    }
    if (HandAuraLight && !HandAuraLight->IsVisible()) HandAuraLight->SetVisibility(true, true);
    if (HandMotesISM && !HandMotesISM->IsVisible()) HandMotesISM->SetVisibility(true, true);

    const float Breath = 0.82f + 0.18f * FMath::Sin(HoverClock * 2.6f);
    const float PunchBoost = (State == ESeveredHandState::Punch) ? 1.65f : ((State == ESeveredHandState::AirToss) ? 1.55f : 1.0f);
    if (HandAuraLight)
    {
        HandAuraLight->SetIntensity(1.35f * Breath * PunchBoost);
    }

    if (HandMotesISM && GetMesh() && GetMesh()->WasRecentlyRendered(0.25f))
    {
        const int32 Count = HandMotesISM->GetInstanceCount();
        const FVector Origin = GetActorLocation();
        const FVector Back = -GetActorForwardVector();
        for (int32 i = 0; i < Count; ++i)
        {
            const float Seed = float(i) * 1.6180339f;
            const float Cycle = 1.6f + FMath::Fmod(Seed * 0.57f, 1.1f);
            const float Life = FMath::Fmod(HoverClock * (State == ESeveredHandState::Punch ? 1.7f : 1.0f) / Cycle + FMath::Frac(Seed * 2.91f), 1.0f);
            const float Ang = Seed * 6.28318f + Life * 3.8f * ((i & 1) ? 1.f : -1.f);
            const float Rad = 15.f + 18.f * Life;
            const float WakeBack = (State == ESeveredHandState::Punch ? 72.f : 32.f) * Life;
            const FVector WorldPos = Origin + Back * WakeBack + FVector(FMath::Cos(Ang) * Rad, FMath::Sin(Ang) * Rad, FMath::Sin(Life * PI) * 22.f - 5.f);
            const float Env = FMath::Sin(Life * PI);
            const float BaseS = (0.075f + 0.060f * FMath::Frac(Seed * 3.7f)) * (0.9f + 0.25f * PunchBoost);
            const float S = FMath::Max(0.001f, BaseS * Env);
            const FRotator Rot(Life * 210.f + Seed * 60.f, Ang * 57.2958f, Seed * 110.f);
            HandMotesISM->UpdateInstanceTransform(i, FTransform(Rot, WorldPos, FVector(S, S, S * 1.75f)), true, false, true);
        }
        HandMotesISM->MarkRenderStateDirty();
    }
}

void ABlueCrystalSeveredHand::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    HoverClock += DeltaSeconds;

    if (State == ESeveredHandState::Dead) return;
    if (HasAuthority())
    {
        TickServerAI(DeltaSeconds);
    }
    if (GetNetMode() != NM_DedicatedServer && LocalPunchAudioElapsed >= 0.f)
    {
        LocalPunchAudioElapsed += DeltaSeconds;
        if (!bLocalPunchAudioPlayed && LocalPunchAudioElapsed >= 0.18f)
        {
            bLocalPunchAudioPlayed = true;
            if (PunchSwingSound)
            {
                UGameplayStatics::PlaySoundAtLocation(
                    this, PunchSwingSound, GetActorLocation(), 1.05f, FMath::FRandRange(0.96f, 1.04f), 0.f, PunchSwingAttenuation);
            }
        }
        if (LocalPunchAudioElapsed >= 1.05f || State != ESeveredHandState::Punch)
        {
            LocalPunchAudioElapsed = -1.f;
            bLocalPunchAudioPlayed = false;
        }
    }
    TickHandAuraVFXLocal(DeltaSeconds);
}

bool ABlueCrystalSeveredHand::PrepareHandPhysics(USkeletalMesh* InMesh, bool bApply)
{
#if WITH_EDITOR
    if (!InMesh) return false;
    const FReferenceSkeleton& Ref = InMesh->GetRefSkeleton();
    TArray<FTransform> Frames = Ref.GetRefBonePose();
    for (int32 I = 0; I < Frames.Num(); ++I)
    {
        if (Ref.GetParentIndex(I) >= 0)
        {
            Frames[I] = Frames[I] * Frames[Ref.GetParentIndex(I)];
        }
    }

    const FString PkgPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/SeveredHand/Meshes/SK_BlueCrystalSeveredHand_PhysicsAsset");
    UPackage* Pkg = CreatePackage(*PkgPath);
    if (!Pkg) return false;
    Pkg->FullyLoad();

    UPhysicsAsset* PA = FindObject<UPhysicsAsset>(Pkg, TEXT("SK_BlueCrystalSeveredHand_PhysicsAsset"));
    if (!PA)
    {
        PA = NewObject<UPhysicsAsset>(Pkg, TEXT("SK_BlueCrystalSeveredHand_PhysicsAsset"), RF_Public | RF_Standalone | RF_Transactional);
    }
    if (!PA) return false;

    PA->Modify();
    PA->SkeletalBodySetups.Reset();
    PA->ConstraintSetup.Reset();

    auto AddTightCapsule = [&](FName BoneName, const FVector& WorldA, const FVector& WorldB, float RadiusCM)
    {
        const int32 BIdx = Ref.FindBoneIndex(BoneName);
        if (BIdx == INDEX_NONE) return;
        const FTransform& BoneT = Frames[BIdx];
        const FVector Delta = WorldB - WorldA;
        const float Len = Delta.Size();
        const FVector Dir = (Len > KINDA_SMALL_NUMBER) ? (Delta / Len) : FVector::UpVector;
        const FVector MidWorld = 0.5f * (WorldA + WorldB);
        const FQuat WorldRot = FRotationMatrix::MakeFromZ(Dir).ToQuat();
        const FTransform LocalT = FTransform(WorldRot, MidWorld).GetRelativeTransform(BoneT);
        const float ScaleInv = 1.f / FMath::Max(0.01f, float(BoneT.GetScale3D().GetAbsMax()));

        auto* Body = NewObject<USkeletalBodySetup>(PA, NAME_None, RF_Transactional);
        Body->BoneName = BoneName;
        Body->CollisionTraceFlag = CTF_UseSimpleAsComplex;
        Body->PhysicsType = PhysType_Kinematic;
        Body->bConsiderForBounds = true;
        Body->CollisionReponse = EBodyCollisionResponse::BodyCollision_Enabled;
        Body->DefaultInstance.SetCollisionProfileName(TEXT("CharacterMesh"));
        Body->DefaultInstance.SetObjectType(ECC_Pawn);
        Body->DefaultInstance.SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
        Body->DefaultInstance.SetResponseToChannel(ECC_Visibility, ECR_Block);
        Body->DefaultInstance.SetResponseToChannel(ECC_Camera, ECR_Ignore);
        Body->DefaultInstance.SetResponseToChannel(ECC_Pawn, ECR_Ignore);

        FKSphylElem Sphyl;
        Sphyl.Center = LocalT.GetLocation();
        Sphyl.Rotation = LocalT.GetRotation().Rotator();
        Sphyl.Radius = RadiusCM * ScaleInv;
        Sphyl.Length = FMath::Max(0.5f, Len) * ScaleInv;
        Body->AggGeom.SphylElems.Add(Sphyl);
        Body->InvalidatePhysicsData();
        Body->CreatePhysicsMeshes();

        PA->SkeletalBodySetups.Add(Body);
    };

    // Exact silhouette-matched hit capsules in unscaled SK_BlueCrystalSeveredHand cm space (auto-scaled 1.25x by GetMesh()):
    // Forearm core X in [-24..+2], palm wrist X in [+2..+11], plus 5 slim articulated claw finger capsules!
    AddTightCapsule(TEXT("arm_core"), FVector(-22.5f, 0.f, 0.5f), FVector(2.0f, 0.f, 0.5f), 7.6f);
    AddTightCapsule(TEXT("wrist"),    FVector(3.0f,   0.f, 0.5f), FVector(11.0f, 0.f, 0.6f), 6.0f);

    const TCHAR* Fingers[] = { TEXT("thumb"), TEXT("index"), TEXT("middle"), TEXT("ring"), TEXT("pinky") };
    for (const TCHAR* F : Fingers)
    {
        const FName B01(*FString::Printf(TEXT("%s_01"), F));
        const FName B02(*FString::Printf(TEXT("%s_02"), F));
        const FName B03(*FString::Printf(TEXT("%s_03"), F));
        const int32 I1 = Ref.FindBoneIndex(B01);
        const int32 I2 = Ref.FindBoneIndex(B02);
        const int32 I3 = Ref.FindBoneIndex(B03);
        if (I1 != INDEX_NONE && I2 != INDEX_NONE && I3 != INDEX_NONE)
        {
            const FVector P1 = Frames[I1].GetLocation();
            const FVector P3 = Frames[I3].GetLocation();
            const FVector Tip = P3 + (P3 - P1).GetSafeNormal() * 4.2f;
            const float Rad = (FCString::Strcmp(F, TEXT("thumb")) == 0) ? 2.6f : 2.3f;
            AddTightCapsule(B02, P1, Tip, Rad);
        }
    }

    PA->UpdateBodySetupIndexMap();
    PA->UpdateBoundsBodiesArray();
    PA->SetPreviewMesh(InMesh, false);
    PA->MarkPackageDirty();
    FAssetRegistryModule::AssetCreated(PA);

    if (bApply)
    {
        InMesh->Modify();
        InMesh->SetPhysicsAsset(PA);
        InMesh->SetEnablePerPolyCollision(false);
        InMesh->MarkPackageDirty();
    }

    UE_LOG(LogTemp, Display, TEXT("SEVERED_HAND_PHYSICS_PREPARED bodies=%d mesh=%s"), PA->SkeletalBodySetups.Num(), *InMesh->GetPathName());
    return PA->SkeletalBodySetups.Num() >= 7;
#else
    return false;
#endif
}
