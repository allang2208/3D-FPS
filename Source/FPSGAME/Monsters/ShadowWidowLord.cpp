#include "ShadowWidowLord.h"
#include "../Combat/CombatControlImmunity.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HumanoidKnockdownComponent.h"
#include "MonsterCombatComponent.h"
#include "FatZombieAnimInstance.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "DynamicMesh/DynamicMeshAttributeSet.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "MonsterAIController.h"
#include "Net/UnrealNetwork.h"
#include "MonsterTargeting.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Dungeons/DungeonRoomSubsystem.h"
#include "../Dungeons/HedgeMazeDungeonGenerator.h"
#include "../Survival/FPSSurvivalComponent.h"
#include "../Skills/MagicOcclusion.h"
#include "ShadowSutureGeometry.h"
#include "ShadowContacts.h"
#include "ShadowDialStream.h"
#include "Components/AudioComponent.h"
#include "Components/BoxComponent.h"
#include "../UI/ColdSteelDamageNumberSubsystem.h"
#include "../Combat/RangedAttackQuery.h"
#include "Engine/GameInstance.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "../Skills/FPSFireballProjectile.h"
#include "Components/SphereComponent.h"
#include "Engine/DamageEvents.h"
#include "GameFramework/RootMotionSource.h"
#include "GameFramework/PlayerController.h"

AShadowWidowLord::AShadowWidowLord(const FObjectInitializer& ObjectInitializer)
    : Super(ObjectInitializer)
{
    Tags.Remove(TEXT("NurseZombie"));
    Tags.AddUnique(TEXT("ShadowWidow"));
    Rank = EMonsterRank::Lord;
    Level = 11;
    MaxHealth = Health = 7800.f;
    AttackDamage = 130.f;
    MagicAttack = 114.f;
    ExperienceReward = 920;
    AttackRange = 460.f;
    AggroRadius = 1900.f;
    ContactTime = 84.f / 60.f;
    ContactEnd = ContactTime;
    RecoveryTime = 1.65f;
    WalkSpeed = 175.f;
    GetCapsuleComponent()->InitCapsuleSize(45.f, 113.f);
    GetMesh()->SetRelativeLocation(FVector(0.f, 0.f, -113.f));
    GetMesh()->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
    GetCharacterMovement()->MaxWalkSpeed = WalkSpeed;
    // Use the established humanoid navigation layer while still checking the full
    // physical capsule at spawn and throughout character movement.
    GetCharacterMovement()->SetUpdateNavAgentWithOwnersCollisions(false);
    GetCharacterMovement()->GetNavAgentPropertiesRef().AgentRadius = 34.f;
    GetCharacterMovement()->GetNavAgentPropertiesRef().AgentHeight = 184.f;
    Combat->StaggerDuration = .70f;
    ThreadKnot = CreateDefaultSubobject<USphereComponent>(TEXT("SutureKnot"));
    ThreadKnot->SetupAttachment(GetRootComponent());
    ThreadKnot->InitSphereRadius(13.f);
    ThreadKnot->SetCanEverAffectNavigation(false);
    ThreadKnot->SetGenerateOverlapEvents(false);
    ThreadKnot->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    ThreadKnot->SetCollisionObjectType(ECC_Pawn);
    ThreadKnot->SetCollisionResponseToAllChannels(ECR_Ignore);
    ThreadKnot->SetCollisionResponseToChannel(ECC_Visibility,ECR_Block);
}

bool AShadowWidowLord::PreparePresentation()
{
    if (VisualMesh && IdleClip && WalkClip && AttackClip && SundialClip && SutureClip && VeilClip && CinderClip && DeathSequence && Combat->HitClip && Combat->DizzyClip
        && Knockdown->FallClip && Knockdown->GetUpClip && Knockdown->ProneGetUpClip)
        return true;
    VisualMesh = LoadObject<USkeletalMesh>(nullptr,
        TEXT("/Game/Monsters/MineZombies/ShadowWidow/Meshes/SK_ShadowWidow.SK_ShadowWidow"));
    if (!VisualMesh) return false;
    const auto Clip = [this](const TCHAR* Suffix) -> UAnimSequence*
    {
        const FString Path = FString::Printf(TEXT("/Game/Monsters/MineZombies/ShadowWidow/Animations/A_SW_%s.A_SW_%s"), Suffix, Suffix);
        UAnimSequence* Sequence = LoadObject<UAnimSequence>(nullptr, *Path);
        return Sequence && Sequence->GetSkeleton() == VisualMesh->GetSkeleton() ? Sequence : nullptr;
    };
    IdleClip = Clip(TEXT("Idle"));
    WalkClip = Clip(TEXT("Hover"));
    SundialClip = Clip(TEXT("Dial01"));
    SutureClip = Clip(TEXT("Suture02"));
    VeilClip = Clip(TEXT("Veil03"));
    CinderClip = Clip(TEXT("Cinder04"));
    AttackClip = SundialClip;
    if (!IsWidowDedicatedServer())
    {
        ThreadMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/MineZombies/ShadowWidow/Dial/M_SW_Filament02.M_SW_Filament02"));
        ShadowMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/MineZombies/ShadowWidow/Dial/M_SW_Penumbra02.M_SW_Penumbra02"));
        TorchMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/MineZombies/ShadowWidow/Dial/M_SW_TwinFire03.M_SW_TwinFire03"));
        SacredOverlayMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/MineZombies/ShadowWidow/Materials/M_SW_SacredTealOverlay.M_SW_SacredTealOverlay"));
        if (!ThreadMaterial || !ShadowMaterial) return false;
        LoadRitualAssets();
    }
    DeathSequence = Clip(TEXT("Death"));
    Combat->HitClip = Clip(TEXT("Stagger"));
    Combat->DizzyClip = Clip(TEXT("Dizzy"));
    Knockdown->FallClip = Clip(TEXT("Knockdown"));
    Knockdown->GetUpClip = Clip(TEXT("GetUp"));
    Knockdown->ProneGetUpClip = Clip(TEXT("ProneGetUp"));
    if (!IdleClip || !WalkClip || !AttackClip || !DeathSequence || !Combat->HitClip || !Combat->DizzyClip
        || !Knockdown->FallClip || !Knockdown->GetUpClip || !Knockdown->ProneGetUpClip)
        return false;
    GetMesh()->SetSkeletalMeshAsset(VisualMesh);
    // Spend part of the existing 4.15 s cadence on the authored arm descent.
    RecoveryTime = FMath::Max(.6f, 4.15f - AttackClip->GetPlayLength());
    if (IsSacredVisualMode() && !IsWidowDedicatedServer())
    {
        ApplySacredVisualsLocal(true);
    }
    return true;
}

void AShadowWidowLord::OnConstruction(const FTransform& Transform)
{
    if (!VisualMesh)
    {
        PreparePresentation();
    }
    Super::OnConstruction(Transform);
    if (IsSacredVisualMode() && !IsWidowDedicatedServer())
    {
        ApplySacredVisualsLocal(true);
    }
}

void AShadowWidowLord::PreInitializeComponents()
{
    Super::PreInitializeComponents();
    // Replicas do not pass through the server's deferred F6 spawn.
    if (!PreparePresentation())
        UE_LOG(LogTemp, Error, TEXT("Shadow Widow presentation unavailable on %s"), *GetPathName());
}

void AShadowWidowLord::StartStateAnimation(UAnimSequence* Clip, bool bLoop)
{
    if (!Clip) return;
    auto* MeshComponent = GetMesh();
    if (!Cast<UFatZombieAnimInstance>(MeshComponent->GetAnimInstance()))
        MeshComponent->SetAnimInstanceClass(UFatZombieAnimInstance::StaticClass());
    auto* Player = Cast<UFatZombieAnimInstance>(MeshComponent->GetAnimInstance());
    if (!Player)
    {
        Super::StartStateAnimation(Clip, bLoop);
        return;
    }
    // Recovery and Idle can arrive as separate replicated states. Keep breathing
    // through the second edge rather than starting the loop twice.
    if (bLoop && Player->bLooping && Player->ActiveClip == Clip) return;
    const bool bLeavingCast = Player->ActiveClip == SundialClip || Player->ActiveClip == SutureClip || Player->ActiveClip == VeilClip || Player->ActiveClip == CinderClip;
    const bool bCast = Clip == AttackClip;
    FMonsterClipTransition Settings;
    Settings.bContinueOutgoingLoop = true;
    Settings.InitialPlayRate = Clip->RateScale;
    if (bLeavingCast && Clip == IdleClip) Settings.StartTime = 0.f;
    // The last cast samples already run along the incoming idle. A cut to
    // locomotion needs a longer snapshot fade than this matched transition.
    const float Fade = bCast ? (Clip == CinderClip ? .11f : .19f) : (bLeavingCast && Clip == IdleClip ? .12f : .32f);
    Player->TransitionTo(Clip, bLoop, bCast, Fade, Settings);
}

void AShadowWidowLord::SetAttackAnimationTime(float Seconds)
{
    if(!HasAuthority()&&Dial.Started>=0.&&State==ENurseState::Attack)
    {
        // A late-join snapshot can precede presentation setup on the replica.
        UAnimSequence* Desired=Dial.bCinder?CinderClip.Get():Dial.bVeil?VeilClip.Get():Dial.bSuture?SutureClip.Get():SundialClip.Get();
        const auto* CurrentPlayer=Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance());
        if(Desired&&(Desired!=AttackClip||!CurrentPlayer||CurrentPlayer->ActiveClip!=Desired))
        {
            AttackClip=Desired;
            StartStateAnimation(Desired,false);
        }
    }
    if (!HasAuthority() && Dial.Started >= 0. && AttackClip)
    {
        // Both poses and sound use the same server cue if the inherited state
        // and this cast snapshot arrive in separate packets.
        Seconds=FMath::Clamp(float(RitualAge()),0.f,AttackClip->GetPlayLength());
    }
    if (auto* Player = Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance()))
    {
        if (Player->ActiveClip == AttackClip) Player->SetCombatTime(Seconds);
        return;
    }
    Super::SetAttackAnimationTime(Seconds);
}

#include "ShadowSundial.inl"
#include "ShadowSuture.inl"
#include "ShadowVeil.inl"
#include "ShadowCinder.inl"
#include "ShadowRitualSound.inl"
#include "ShadowPlate.inl"

void AShadowWidowLord::Tick(float DeltaSeconds)
{
    if (bSacredFadingOut)
    {
        HideSundial();
        DisablePlate();
        StopRitualSound();
        if (PalmCharge) PalmCharge->DeactivateImmediate();
        if (SacredAuraLight && SacredAuraLight->IsVisible()) SacredAuraLight->SetVisibility(false);
        if (!IsWidowDedicatedServer())
        {
            TickSacredFadeVisuals(DeltaSeconds);
            UpdateBarrierShatterVisuals(ShadowSundialRuntime::Now(GetWorld()));
        }
        else if (SacredAuraMesh && SacredAuraMesh->IsVisible())
        {
            SacredAuraMesh->SetVisibility(false);
        }
        return;
    }
    if (bPacifiedPeaceful)
    {
        if (HasAuthority())
        {
            if (State != ENurseState::Idle && State != ENurseState::Dead)
            {
                State = ENurseState::Idle;
                StartStateAnimation(IdleClip, true);
            }
            if (Dial.Started >= 0.)
            {
                Dial.Started = -1.;
                Dial.Captive = nullptr;
                LastContacts.Reset();
                Swept.Reset();
                ForceNetUpdate();
            }
        }
        HideSundial();
        DisablePlate();
        StopRitualSound();
        if (PalmCharge) PalmCharge->DeactivateImmediate();
        if (!IsWidowDedicatedServer())
        {
            ApplySacredVisualsLocal(true);
            UpdateSacredAuraVisuals(ShadowSundialRuntime::Now(GetWorld()));
        }
        return;
    }
    const bool bCasting = State == ENurseState::Attack;
    Super::Tick(DeltaSeconds);
    // Shared server combat sets Recovery directly. Clients enter through OnRep_State.
    if (HasAuthority() && bCasting && State == ENurseState::Recovery)
        StartStateAnimation(IdleClip, true);
    if (State != ENurseState::Attack || (Knockdown && Knockdown->IsControlling()))
    {
        if (HasAuthority() && Dial.Started >= 0.)
        {
            Dial.Started = -1.;
            Dial.Captive = nullptr;
            LastContacts.Reset();
            Swept.Reset();
            ForceNetUpdate();
        }
        HideSundial();
    }
    else if (!IsWidowDedicatedServer())
    {
        if (Dial.bCinder) HideSundial();
        else UpdateSundial();
    }
    UpdateKnot();
    if (bPlayerAlly)
    {
        DisablePlate();
        if (HasAuthority())
        {
            TryPulseSanctuaryCalmAuthority();
        }
    }
    else
    {
        TickPlate(DeltaSeconds);
    }
    if (!IsWidowDedicatedServer())
    {
        const double Now = ShadowSundialRuntime::Now(GetWorld());
        UpdateCharge();
        UpdateRitualSound();
        if (IsSacredVisualMode())
        {
            ApplySacredVisualsLocal(true);
            UpdateSacredAuraVisuals(Now);
        }
        else if (bSacredVisualsApplied)
        {
            ApplySacredVisualsLocal(false);
        }
        UpdateBarrierShatterVisuals(Now);
    }
}

void AShadowWidowLord::SetWalkAnimationRate(float)
{
    // Preserve the hover cycle when slowing down, independent of the walking stride rate.
    const float HoverRate = FMath::Clamp(.58f + .42f * GetVelocity().Size2D() / FMath::Max(1.f, WalkSpeed), .58f, 1.35f);
    if (auto* Player = Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance()))
        Player->SetLocomotionRate(HoverRate);
    else
        GetMesh()->SetPlayRate(HoverRate);
}

bool AShadowWidowLord::IsWidowDedicatedServer() const
{
    return (GetNetMode() == NM_DedicatedServer)
        || IsRunningDedicatedServer()
        || (GetWorld() && GetWorld()->GetGameInstance() && GetWorld()->GetGameInstance()->IsDedicatedServerInstance());
}

bool AShadowWidowLord::IsValidSpellVictim(const APawn* Candidate) const
{
    if (!IsValid(Candidate) || Candidate == this || !Candidate->HasActorBegunPlay())
    {
        return false;
    }
    if (!bPlayerAlly)
    {
        return MonsterTargeting::IsLivingOpponent(Candidate) && IsValid(MonsterTargeting::ContactBody(Candidate));
    }
    // PlayerAlly Priestess NEVER targets or harms players, artisans, or friendly units!
    if (Candidate->IsPlayerControlled() || Candidate->ActorHasTag(TEXT("Friendly")) || Candidate->ActorHasTag(TEXT("PlayerAlly")))
    {
        return false;
    }
    if (const APawn* Assigned = AllyBossTarget.Get(); IsValid(Assigned) && Candidate != Assigned)
    {
        const UMonsterCombatComponent* AssignedMC = Assigned->FindComponentByClass<UMonsterCombatComponent>();
        if (AssignedMC && !AssignedMC->IsDead())
        {
            return false;
        }
    }
    const UMonsterCombatComponent* MC = Candidate->FindComponentByClass<UMonsterCombatComponent>();
    return MC && !MC->IsDead();
}

void AShadowWidowLord::GatherSpellAreaVictims(const FVector& Center, float Radius, TArray<APawn*>& Out) const
{
    Out.Reset();
    UWorld* World = GetWorld();
    if (!World) return;
    if (!bPlayerAlly)
    {
        MonsterTargeting::GatherAreaOpponents(World, Center, Radius, Out);
        return;
    }
    const double RadSq = FMath::Square(static_cast<double>(FMath::Max(1.f, Radius)));
    if (APawn* Assigned = AllyBossTarget.Get(); IsValidSpellVictim(Assigned))
    {
        if (FVector::DistSquared(Center, Assigned->GetActorLocation()) <= RadSq + FMath::Square(180.0))
        {
            Out.Add(Assigned);
        }
    }
    for (TActorIterator<APawn> It(World); It; ++It)
    {
        APawn* P = *It;
        if (!IsValidSpellVictim(P)) continue;
        if (FVector::DistSquared(Center, P->GetActorLocation()) <= RadSq + FMath::Square(140.0))
        {
            Out.AddUnique(P);
        }
    }
}

void AShadowWidowLord::SetPacifiedPeacefulAuthority(bool bPeaceful)
{
    if (!HasAuthority())
    {
        return;
    }
    bPacifiedPeaceful = bPeaceful;
    if (bPeaceful)
    {
        bPlayerAlly = false;
        AllyBossTarget.Reset();
        MonsterTargeting::UnregisterPlayerAlly(this);
        Tags.Remove(TEXT("Enemy"));
        Tags.Remove(TEXT("PlayerAlly"));
        Tags.AddUnique(TEXT("Friendly"));
        Tags.AddUnique(TEXT("HedgeMaze.PacifiedPriestess"));
        AggroRadius = 0.f;
        if (State != ENurseState::Dead)
        {
            State = ENurseState::Idle;
        }
        Dial.Started = -1.;
        Dial.Captive = nullptr;
        LastContacts.Reset();
        Swept.Reset();
        if (UCharacterMovementComponent* Move = GetCharacterMovement())
        {
            Move->StopMovementImmediately();
        }
        if (AController* Ctrl = GetController())
        {
            Ctrl->StopMovement();
        }
    }
    OnRep_PacifiedPeaceful();
    if (HasActorBegunPlay())
    {
        ForceNetUpdate();
    }
}

void AShadowWidowLord::OnRep_PacifiedPeaceful()
{
    if (bPacifiedPeaceful)
    {
        Tags.Remove(TEXT("Enemy"));
        Tags.Remove(TEXT("PlayerAlly"));
        MonsterTargeting::UnregisterPlayerAlly(this);
        Tags.AddUnique(TEXT("Friendly"));
        Tags.AddUnique(TEXT("HedgeMaze.PacifiedPriestess"));
        HideSundial();
        DisablePlate();
        StopRitualSound();
        UpdateKnot();
        if (PalmCharge) PalmCharge->DeactivateImmediate();
        if (IdleClip && State != ENurseState::Dead)
        {
            StartStateAnimation(IdleClip, true);
        }
        if (!IsWidowDedicatedServer())
        {
            ApplySacredVisualsLocal(true);
        }
    }
}

void AShadowWidowLord::ConfigureAsTrueBossAllyAuthority(APawn* TargetBoss)
{
    if (!HasAuthority() || State == ENurseState::Dead || bSacredFadingOut)
    {
        return;
    }
    bPacifiedPeaceful = false;
    bPlayerAlly = true;
    AllyBossTarget = TargetBoss;
    ExperienceReward = 0;
    AggroRadius = 4400.f;
    WalkSpeed = 245.f;
    AttackDamage = 175.f;
    MagicAttack = 175.f;
    MaxHealth = 10400.f;
    Health = MaxHealth;
    if (UCharacterMovementComponent* Move = GetCharacterMovement())
    {
        Move->MaxWalkSpeed = WalkSpeed;
    }
    Tags.Remove(TEXT("Enemy"));
    Tags.Remove(TEXT("HedgeMaze.PacifiedPriestess"));
    Tags.AddUnique(TEXT("Friendly"));
    Tags.AddUnique(TEXT("PlayerAlly"));
    Tags.AddUnique(TEXT("HedgeMaze.AllyPriestess"));
    MonsterTargeting::RegisterPlayerAlly(this);
    DisablePlate();
    OnRep_PlayerAlly();
    if (HasActorBegunPlay())
    {
        if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
        {
            if (!AI->bDecisionEnabled) AI->SetDecisionEnabled(true);
            if (IsValid(TargetBoss))
            {
                AI->SetEncounterTarget(TargetBoss);
            }
            AI->UpdateKnowledge();
        }
        ForceNetUpdate();
    }
}

void AShadowWidowLord::OnRep_PlayerAlly()
{
    if (bPlayerAlly && !bSacredFadingOut && State != ENurseState::Dead)
    {
        Tags.Remove(TEXT("Enemy"));
        Tags.AddUnique(TEXT("Friendly"));
        Tags.AddUnique(TEXT("PlayerAlly"));
        Tags.AddUnique(TEXT("HedgeMaze.AllyPriestess"));
        MonsterTargeting::RegisterPlayerAlly(this);
        DisablePlate();
        if (!IsWidowDedicatedServer())
        {
            ApplySacredVisualsLocal(true);
        }
    }
}

void AShadowWidowLord::TriggerBarrierShatterCueAuthority(const FVector& ShatterCenter)
{
    if (!HasAuthority())
    {
        return;
    }
    BarrierShatterOrigin = ShatterCenter;
    BarrierShatterStartedAt = ShadowSundialRuntime::Now(GetWorld());
    OnRep_BarrierShatter();
    ForceNetUpdate();
}

void AShadowWidowLord::OnRep_BarrierShatter()
{
    NextBarrierPaint = 0.0;
    if (!IsWidowDedicatedServer() && BarrierShatterStartedAt >= 0.0)
    {
        UpdateBarrierShatterVisuals(ShadowSundialRuntime::Now(GetWorld()));
    }
}

void AShadowWidowLord::BeginSacredFadeOutAuthority(float DurationSec)
{
    if (!HasAuthority() || bSacredFadingOut || State == ENurseState::Dead)
    {
        return;
    }
    bSacredFadingOut = true;
    SacredFadeDuration = FMath::Max(0.45f, DurationSec);
    SacredFadeStartedAt = ShadowSundialRuntime::Now(GetWorld());
    SacredFadeElapsed = 0.0f;
    AllyBossTarget.Reset();
    Dial.Started = -1.;
    Dial.Captive = nullptr;
    LastContacts.Reset();
    Swept.Reset();
    Tags.Remove(TEXT("PlayerAlly"));
    MonsterTargeting::UnregisterPlayerAlly(this);
    Tags.AddUnique(TEXT("Friendly"));

    SetCanBeDamaged(false);
    SetActorEnableCollision(false);
    GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
    {
        AI->SetDecisionEnabled(false);
        AI->StopMovement();
    }
    if (UCharacterMovementComponent* Move = GetCharacterMovement())
    {
        Move->StopMovementImmediately();
        Move->DisableMovement();
    }
    if (IdleClip)
    {
        StartStateAnimation(IdleClip, true);
    }
    OnRep_SacredFade();
    ForceNetUpdate();
    SetLifeSpan(SacredFadeDuration + 0.45f);
}

void AShadowWidowLord::OnRep_SacredFade()
{
    if (!bSacredFadingOut)
    {
        return;
    }
    Tags.Remove(TEXT("PlayerAlly"));
    MonsterTargeting::UnregisterPlayerAlly(this);
    SetCanBeDamaged(false);
    SetActorEnableCollision(false);
    if (GetCapsuleComponent())
    {
        GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    }
    HideSundial();
    DisablePlate();
    StopRitualSound();
    UpdateKnot();
    if (PalmCharge) PalmCharge->DeactivateImmediate();
    if (!IsWidowDedicatedServer())
    {
        StartSacredFadeVisualsLocal();
    }
}

void AShadowWidowLord::TryPulseSanctuaryCalmAuthority()
{
    if (!HasAuthority() || !bPlayerAlly || bSacredFadingOut || State == ENurseState::Dead)
    {
        return;
    }
    UWorld* World = GetWorld();
    if (!World) return;
    const double Now = ShadowSundialRuntime::Now(World);
    if (Now < SanctuaryPulseReady) return;
    SanctuaryPulseReady = Now + 14.0;

    const bool bRoomWorld = UDungeonRoomSubsystem::Supports(World);
    for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
    {
        APlayerController* PC = It->Get();
        APawn* Pawn = PC ? PC->GetPawn() : nullptr;
        if (!IsValid(Pawn)) continue;
        if (bRoomWorld && !UDungeonRoomSubsystem::IsDungeonPawn(Pawn)) continue;
        if (FVector::Dist2D(Pawn->GetActorLocation(), GetActorLocation()) > 2600.0) continue;
        if (UFPSSurvivalComponent* Survival = Pawn->FindComponentByClass<UFPSSurvivalComponent>())
        {
            Survival->RestoreResources(0.f, 0.f, 8.f);
        }
    }
}

void AShadowWidowLord::ApplySacredVisualsLocal(bool bEnable)
{
    if (IsWidowDedicatedServer() || !GetMesh() || !GetMesh()->GetSkeletalMeshAsset())
    {
        return;
    }
    if (bSacredVisualsApplied == bEnable)
    {
        return;
    }
    bSacredVisualsApplied = bEnable;

    USkeletalMeshComponent* MeshComp = GetMesh();
    if (bEnable)
    {
        // 1) Purify her 3 corrupted blood-tear material slots into her own serene Malachite Jade slots (+0 MB VRAM!)
        static const TCHAR* CrimsonSlots[3] = { TEXT("Tear_WineEdge"), TEXT("Tear_Oxblood"), TEXT("Tear_Ruby") };
        static const TCHAR* JadePaths[3] = {
            TEXT("/Game/Monsters/MineZombies/ShadowWidow/Materials/M_SW_Malachite0.M_SW_Malachite0"),
            TEXT("/Game/Monsters/MineZombies/ShadowWidow/Materials/M_SW_Malachite1.M_SW_Malachite1"),
            TEXT("/Game/Monsters/MineZombies/ShadowWidow/Materials/M_SW_Malachite2.M_SW_Malachite2")
        };
        for (int32 k = 0; k < 3; ++k)
        {
            const int32 SlotIdx = MeshComp->GetMaterialIndex(FName(CrimsonSlots[k]));
            if (SlotIdx != INDEX_NONE)
            {
                if (!SavedCrimsonTearMaterials.Contains(SlotIdx))
                {
                    SavedCrimsonTearMaterials.Add(SlotIdx, MeshComp->GetMaterial(SlotIdx));
                }
                if (UMaterialInterface* JadeMat = LoadObject<UMaterialInterface>(nullptr, JadePaths[k]))
                {
                    MeshComp->SetMaterial(SlotIdx, JadeMat);
                }
            }
        }
        // 2) Apply zero-texture Fresnel Sacred Teal-Cyan Overlay so allies are unmistakable in dim boss arenas!
        if (!SacredOverlayMaterial)
        {
            SacredOverlayMaterial = LoadObject<UMaterialInterface>(nullptr,
                TEXT("/Game/Monsters/MineZombies/ShadowWidow/Materials/M_SW_SacredTealOverlay.M_SW_SacredTealOverlay"));
        }
        if (SacredOverlayMaterial)
        {
            MeshComp->SetOverlayMaterial(SacredOverlayMaterial);
        }
        NextSacredAuraPaint = 0.0;
        UpdateSacredAuraVisuals(ShadowSundialRuntime::Now(GetWorld()));
    }
    else
    {
        MeshComp->SetOverlayMaterial(nullptr);
        for (const auto& Pair : SavedCrimsonTearMaterials)
        {
            if (UMaterialInterface* Orig = Pair.Value.Get())
            {
                MeshComp->SetMaterial(Pair.Key, Orig);
            }
        }
        SavedCrimsonTearMaterials.Reset();
        if (SacredAuraMesh && SacredAuraMesh->IsVisible()) SacredAuraMesh->SetVisibility(false);
        if (SacredAuraLight && SacredAuraLight->IsVisible()) SacredAuraLight->SetVisibility(false);
    }
}

void AShadowWidowLord::UpdateSacredAuraVisuals(double Now)
{
    if (IsWidowDedicatedServer() || !IsSacredVisualMode() || !ThreadMaterial)
    {
        if (SacredAuraMesh && SacredAuraMesh->IsVisible()) SacredAuraMesh->SetVisibility(false);
        if (SacredAuraLight && SacredAuraLight->IsVisible()) SacredAuraLight->SetVisibility(false);
        return;
    }
    FVector Eye = GetActorLocation() - GetActorForwardVector() * 480.0;
    FRotator ViewRot;
    ShadowSundialRuntime::LocalView(GetWorld(), Eye, ViewRot);
    const double Dist = FVector::Dist2D(Eye, GetActorLocation());
    if (Dist > 4200.0)
    {
        if (SacredAuraMesh && SacredAuraMesh->IsVisible()) SacredAuraMesh->SetVisibility(false);
        if (SacredAuraLight && SacredAuraLight->IsVisible()) SacredAuraLight->SetVisibility(false);
        return;
    }
    if (NextSacredAuraPaint > Now && NextSacredAuraPaint - Now < 0.15)
    {
        return;
    }
    NextSacredAuraPaint = Now + (Dist > 2200.0 ? (1.0 / 15.0) : (1.0 / 28.0));

    if (!SacredAuraMesh)
    {
        SacredAuraMesh = ShadowSundialRuntime::MakeMesh(this, ThreadMaterial, 4);
    }
    if (!SacredAuraLight)
    {
        SacredAuraLight = NewObject<UPointLightComponent>(this, TEXT("SacredPriestessLight"));
        AddInstanceComponent(SacredAuraLight);
        SacredAuraLight->SetMobility(EComponentMobility::Movable);
        ShadowSundialRuntime::BudgetLight(SacredAuraLight);
        SacredAuraLight->SetUseInverseSquaredFalloff(false);
        SacredAuraLight->SetIntensityUnits(ELightUnits::Unitless);
        SacredAuraLight->SetLightFalloffExponent(7.0f);
        SacredAuraLight->SetLightColor(FLinearColor(0.14f, 0.96f, 0.84f, 1.f));
        SacredAuraLight->SetAttenuationRadius(360.f);
        SacredAuraLight->SetSourceRadius(24.f);
        SacredAuraLight->RegisterComponent();
    }

    const FVector Anchor = GetActorLocation() - FVector(0.0, 0.0, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
    const float PulseVal = 0.82f + 0.18f * FMath::Sin(static_cast<float>(Now) * 2.4f);
    SacredAuraLight->SetWorldLocation(Anchor + FVector(0.0, 0.0, 148.0));
    SacredAuraLight->SetIntensity((bPlayerAlly ? 4.4f : 3.2f) * PulseVal);
    SacredAuraLight->SetVisibility(true);

    using namespace ShadowDial;
    Pose P{};
    const FVector RelEye = (Eye - Anchor) * 0.01;
    P.eye = { RelEye.X, -RelEye.Y, RelEye.Z };
    ShadowSundialRuntime::FDraw Geo;
    Painter<ShadowSundialRuntime::FDraw> Brush{ Geo, P };

    const C JadeRing{ 0.12, 0.96, 0.84, 0.62 * PulseVal };
    const C JadeHaze{ 0.08, 0.78, 0.74, 0.24 * PulseVal };
    const C MoonIvory{ 0.82, 1.00, 0.95, 0.82 * PulseVal };

    // 1) Serene hovering crown halo above shoulders + subtle floor sanctuary ring
    constexpr int32 Segs = 32;
    const double HaloZ = 1.98 + 0.035 * std::sin(Now * 1.9);
    const double HaloR = 0.42;
    for (int32 I = 0; I < Segs; ++I)
    {
        const double A = 2.0 * Pi * I / Segs + Now * 0.45;
        const double B = 2.0 * Pi * (I + 1) / Segs + Now * 0.45;
        const V L = Polar(A, HaloR, HaloZ);
        const V R = Polar(B, HaloR, HaloZ);
        Brush.Stroke(L, R, 0.012, JadeRing, Silk);
        Brush.Stroke(L, R, 0.045, JadeHaze, Haze);
        if (bPlayerAlly)
        {
            const V FL = Polar(A - Now * 0.8, 0.88, 0.045);
            const V FR = Polar(B - Now * 0.8, 0.88, 0.045);
            Brush.Stroke(FL, FR, 0.016, JadeRing, Silk, true);
            Brush.Stroke(FL, FR, 0.065, JadeHaze, Haze, true);
        }
    }
    // 2) Gentle ascending teal-ivory sanctuary motes drifting up around her robes
    const int32 MoteCount = bPlayerAlly ? 18 : 12;
    for (int32 I = 0; I < MoteCount; ++I)
    {
        const double Phase = Fract(Hash(I + 911) + Now * (0.26 + 0.14 * Hash(I + 317)));
        const double Angle = I * 2.39996 + Now * 0.55;
        const double MoteRadius = 0.34 + 0.44 * Hash(I + 503);
        const double Z = 0.12 + Phase * 2.10;
        const double Alpha = std::sin(Pi * Phase) * 0.86;
        const V Q = Polar(Angle, MoteRadius, Z);
        Brush.Stroke(Q, Q - Up * 0.065, 0.010, C{ MoonIvory.r, MoonIvory.g, MoonIvory.b, Alpha }, Ember);
    }

    if (Geo.Glow.TriangleCount() > 0)
    {
        SacredAuraMesh->SetWorldLocation(Anchor);
        SacredAuraMesh->SetMesh(MoveTemp(Geo.Glow));
        SacredAuraMesh->SetVisibility(true);
    }
    else
    {
        SacredAuraMesh->SetVisibility(false);
    }
}

void AShadowWidowLord::UpdateBarrierShatterVisuals(double Now)
{
    if (IsWidowDedicatedServer() || BarrierShatterStartedAt < 0.0 || !ThreadMaterial)
    {
        if (BarrierShatterMesh && BarrierShatterMesh->IsVisible()) BarrierShatterMesh->SetVisibility(false);
        if (BarrierShatterLight && BarrierShatterLight->IsVisible()) BarrierShatterLight->SetVisibility(false);
        return;
    }
    const double Age = Now - BarrierShatterStartedAt;
    constexpr double Duration = 1.95;
    if (Age < 0.0 || Age > Duration)
    {
        if (BarrierShatterMesh && BarrierShatterMesh->IsVisible()) BarrierShatterMesh->SetVisibility(false);
        if (BarrierShatterLight && BarrierShatterLight->IsVisible()) BarrierShatterLight->SetVisibility(false);
        return;
    }
    // One-shot shatter ritual SFX (never replays on late join past 0.45s!)
    if (BarrierShatterAudioPlayedAt != BarrierShatterStartedAt)
    {
        BarrierShatterAudioPlayedAt = BarrierShatterStartedAt;
        if (Age < 0.45)
        {
            const FVector Origin = BarrierShatterOrigin;
            for (const TCHAR* CueName : { TEXT("Sever"), TEXT("Burst") })
            {
                if (const auto* Cue = RitualSounds.Find(FName(CueName)); Cue && *Cue)
                {
                    UGameplayStatics::PlaySoundAtLocation(this, Cue->Get(), Origin + FVector(0.0, 0.0, 120.0), 1.05f, 0.92f, 0.f, RitualAttenuation);
                }
            }
        }
    }
    if (NextBarrierPaint > Now && NextBarrierPaint - Now < 0.08)
    {
        return;
    }
    NextBarrierPaint = Now + (1.0 / 45.0);

    if (!BarrierShatterMesh)
    {
        BarrierShatterMesh = ShadowSundialRuntime::MakeMesh(this, ThreadMaterial, 5);
    }
    if (!BarrierShatterLight)
    {
        BarrierShatterLight = NewObject<UPointLightComponent>(this, TEXT("BarrierShatterLight"));
        AddInstanceComponent(BarrierShatterLight);
        BarrierShatterLight->SetMobility(EComponentMobility::Movable);
        ShadowSundialRuntime::BudgetLight(BarrierShatterLight);
        BarrierShatterLight->SetUseInverseSquaredFalloff(false);
        BarrierShatterLight->SetIntensityUnits(ELightUnits::Unitless);
        BarrierShatterLight->SetLightFalloffExponent(6.5f);
        BarrierShatterLight->SetLightColor(FLinearColor(0.24f, 0.98f, 0.88f, 1.f));
        BarrierShatterLight->SetAttenuationRadius(1150.f);
        BarrierShatterLight->SetSourceRadius(64.f);
        BarrierShatterLight->RegisterComponent();
    }

    const FVector Anchor = BarrierShatterOrigin;
    FVector Eye = Anchor - FVector(650.0, 0.0, -240.0);
    FRotator ViewRot;
    ShadowSundialRuntime::LocalView(GetWorld(), Eye, ViewRot);

    using namespace ShadowDial;
    Pose P{};
    const FVector RelEye = (Eye - Anchor) * 0.01;
    P.eye = { RelEye.X, -RelEye.Y, RelEye.Z };
    ShadowSundialRuntime::FDraw Geo;
    Painter<ShadowSundialRuntime::FDraw> Brush{ Geo, P };

    const double Expand = Ease(Age, 0.0, 0.72);
    const double Fade = 1.0 - Ease(Age, 0.65, Duration);
    const double RingR = 1.2 + 8.6 * Expand;
    constexpr int32 Segs = 48;
    const C TealCore{ 0.78, 1.00, 0.96, 0.95 * Fade };
    const C TealHalo{ 0.10, 0.94, 0.84, 0.45 * Fade };
    for (int32 I = 0; I < Segs; ++I)
    {
        const double A = 2.0 * Pi * I / Segs;
        const double B = 2.0 * Pi * (I + 1) / Segs;
        const V L = Polar(A, RingR, 0.14);
        const V R = Polar(B, RingR, 0.14);
        Brush.Stroke(L, R, 0.08, TealCore, Silk, true);
        Brush.Stroke(L, R, 0.34, TealHalo, Haze, true);
        // Upper shattered seal crown expanding upward
        const double UpperR = 0.8 + 5.2 * Expand;
        const double UpperZ = 1.65 + 1.85 * Expand;
        Brush.Stroke(Polar(A + Age * 1.4, UpperR, UpperZ), Polar(B + Age * 1.4, UpperR, UpperZ), 0.055, TealCore, Silk);
    }
    // 28 shattering seal shards flying outward from the obelisk ward
    for (int32 I = 0; I < 28; ++I)
    {
        const double Angle = 2.0 * Pi * I / 28.0 + 0.17 * Hash(I + 71);
        const double Speed = 3.2 + 4.4 * Hash(I + 189);
        const double ShardRadius = 0.6 + Age * Speed;
        const double Z = 0.9 + 2.4 * Hash(I + 313) + Age * (1.8 - 1.4 * Age);
        const V Q = Polar(Angle, ShardRadius, FMath::Max(0.1, Z));
        const V Tail = Polar(Angle, FMath::Max(0.2, ShardRadius - 0.38), FMath::Max(0.1, Z - 0.12));
        Brush.Stroke(Q, Tail, 0.036, TealCore, Taper);
    }

    const float FlashPower = static_cast<float>(28.0 * FMath::Sin(FMath::Clamp(Age / 0.55, 0.0, 1.0) * PI) + 14.0 * Fade);
    BarrierShatterLight->SetWorldLocation(Anchor + FVector(0.0, 0.0, 165.0));
    BarrierShatterLight->SetIntensity(FlashPower);
    BarrierShatterLight->SetVisibility(Fade > 0.01);

    if (Geo.Glow.TriangleCount() > 0)
    {
        BarrierShatterMesh->SetWorldLocation(Anchor);
        BarrierShatterMesh->SetMesh(MoveTemp(Geo.Glow));
        BarrierShatterMesh->SetVisibility(true);
    }
    else
    {
        BarrierShatterMesh->SetVisibility(false);
    }
}

void AShadowWidowLord::StartSacredFadeVisualsLocal()
{
    if (bSacredFadeVisualsStarted || IsWidowDedicatedServer() || !GetMesh() || !GetMesh()->GetSkeletalMeshAsset())
    {
        return;
    }
    bSacredFadeVisualsStarted = true;
    SacredFadeMIDs.Reset();
    GetMesh()->SetOverlayMaterial(nullptr);
    if (SacredAuraMesh) SacredAuraMesh->SetVisibility(false);
    if (SacredAuraLight) SacredAuraLight->SetVisibility(false);

    UMaterialInterface* DissolveMaster = LoadObject<UMaterialInterface>(
        nullptr, TEXT("/Game/Dungeons/UniversalEvents/MineEvents/Materials/M_CAV_LostSpellbook_Dissolve.M_CAV_LostSpellbook_Dissolve"));
    USkeletalMeshComponent* MeshComp = GetMesh();
    const int32 NumMats = MeshComp->GetNumMaterials();
    for (int32 Idx = 0; Idx < NumMats; ++Idx)
    {
        UMaterialInterface* OrigMat = MeshComp->GetMaterial(Idx);
        if (!OrigMat) continue;
        UMaterialInstanceDynamic* MID = DissolveMaster
            ? UMaterialInstanceDynamic::Create(DissolveMaster, this)
            : MeshComp->CreateAndSetMaterialInstanceDynamic(Idx);
        if (MID)
        {
            if (DissolveMaster)
            {
                MID->SetScalarParameterValue(TEXT("UseBaseTex"), 0.f);
                MeshComp->SetMaterial(Idx, MID);
            }
            MID->SetScalarParameterValue(TEXT("RescueFade"), 0.f);
            SacredFadeMIDs.Add(MID);
        }
    }

    if (!SacredFadeLight && GetRootComponent())
    {
        SacredFadeLight = NewObject<UPointLightComponent>(this, TEXT("PriestessSacredFadeLight"));
        AddInstanceComponent(SacredFadeLight);
        SacredFadeLight->SetupAttachment(GetRootComponent());
        SacredFadeLight->SetRelativeLocation(FVector(0.f, 0.f, 75.f));
        SacredFadeLight->SetMobility(EComponentMobility::Movable);
        ShadowSundialRuntime::BudgetLight(SacredFadeLight);
        SacredFadeLight->SetUseInverseSquaredFalloff(false);
        SacredFadeLight->SetIntensityUnits(ELightUnits::Unitless);
        SacredFadeLight->SetLightFalloffExponent(7.0f);
        SacredFadeLight->SetIntensity(0.f);
        SacredFadeLight->SetLightColor(FLinearColor(0.22f, 0.96f, 0.86f, 1.f));
        SacredFadeLight->SetAttenuationRadius(460.f);
        SacredFadeLight->RegisterComponent();
    }
    if (const auto* Cue = RitualSounds.Find(TEXT("Thread")); Cue && *Cue)
    {
        UGameplayStatics::PlaySoundAtLocation(this, Cue->Get(), GetActorLocation() + FVector(0.0, 0.0, 110.0), 0.72f, 1.18f, 0.f, RitualAttenuation);
    }
}

void AShadowWidowLord::TickSacredFadeVisuals(float DeltaSeconds)
{
    if (!bSacredFadingOut || IsWidowDedicatedServer())
    {
        return;
    }
    if (!bSacredFadeVisualsStarted)
    {
        StartSacredFadeVisualsLocal();
    }
    if (SacredFadeStartedAt >= 0.0 && GetWorld() && GetWorld()->IsGameWorld())
    {
        SacredFadeElapsed = FMath::Max(0.f, static_cast<float>(ShadowSundialRuntime::Now(GetWorld()) - SacredFadeStartedAt));
    }
    else
    {
        SacredFadeElapsed += FMath::Max(0.f, DeltaSeconds);
    }
    const float RawT = FMath::Clamp(SacredFadeElapsed / FMath::Max(0.45f, SacredFadeDuration), 0.f, 1.f);
    const float Alpha = FMath::SmoothStep(0.f, 1.f, RawT);

    for (const TWeakObjectPtr<UMaterialInstanceDynamic>& WeakMID : SacredFadeMIDs)
    {
        if (UMaterialInstanceDynamic* MID = WeakMID.Get())
        {
            MID->SetScalarParameterValue(TEXT("RescueFade"), Alpha);
        }
    }
    if (Alpha >= 0.50f && GetMesh() && GetMesh()->CastShadow)
    {
        GetMesh()->SetCastShadow(false);
    }
    if (SacredFadeLight)
    {
        const float FadePulse = FMath::Sin(Alpha * PI);
        SacredFadeLight->SetIntensity(6.5f * FadePulse * FadePulse);
        SacredFadeLight->SetVisibility(RawT < 0.99f);
    }
    // Render ascending teal-gold farewell motes during dissolution
    if (RawT < 0.99f && ThreadMaterial)
    {
        if (!SacredAuraMesh) SacredAuraMesh = ShadowSundialRuntime::MakeMesh(this, ThreadMaterial, 4);
        const FVector Anchor = GetActorLocation() - FVector(0.0, 0.0, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
        FVector Eye = Anchor - GetActorForwardVector() * 480.0;
        FRotator ViewRot;
        ShadowSundialRuntime::LocalView(GetWorld(), Eye, ViewRot);
        using namespace ShadowDial;
        Pose P{};
        const FVector RelEye = (Eye - Anchor) * 0.01;
        P.eye = { RelEye.X, -RelEye.Y, RelEye.Z };
        ShadowSundialRuntime::FDraw Geo;
        Painter<ShadowSundialRuntime::FDraw> Brush{ Geo, P };
        const double FadeLife = 1.0 - Alpha;
        for (int32 I = 0; I < 32; ++I)
        {
            const double Rise = FMath::Clamp(Alpha * 1.45 - 0.35 * Hash(I + 41), 0.0, 1.0);
            const double Angle = I * 2.39996 + Alpha * 3.8;
            const double FadeRadius = 0.22 + 0.65 * Hash(I + 211) + 0.55 * Rise;
            const double Z = 0.15 + 1.85 * Hash(I + 607) + 1.55 * Rise;
            const double A = std::sin(Pi * Rise) * FadeLife * 0.95;
            const V Q = Polar(Angle, FadeRadius, Z);
            Brush.Stroke(Q, Q - Up * 0.11, 0.014, C{ 0.56, 1.0, 0.92, A }, Ember);
        }
        SacredAuraMesh->SetWorldLocation(Anchor);
        SacredAuraMesh->SetMesh(MoveTemp(Geo.Glow));
        SacredAuraMesh->SetVisibility(Geo.Glow.TriangleCount() > 0);
    }
    if (RawT >= 0.99f)
    {
        if (GetMesh()) GetMesh()->SetVisibility(false, true);
        if (SacredAuraMesh) SacredAuraMesh->SetVisibility(false);
        if (SacredFadeLight) SacredFadeLight->SetVisibility(false);
    }
}

void AShadowWidowLord::StartDeathPresentation()
{
    if (bPlayerAlly)
    {
        Tags.Remove(TEXT("PlayerAlly"));
        MonsterTargeting::UnregisterPlayerAlly(this);
    }
    ApplySacredVisualsLocal(false);
    HideSundial();
    DisablePlate();
    StopRitualSound();
    UpdateKnot();
    if(PalmCharge)PalmCharge->DeactivateImmediate();
    GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    if (DeathSequence)
    {
        GetMesh()->PlayAnimation(DeathSequence, false);
        GetMesh()->SetPlayRate(1.f);
    }
}
