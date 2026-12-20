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
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "MonsterTargeting.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Dungeons/HedgeMazeDungeonGenerator.h"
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
    Level = 7;
    MaxHealth = Health = 900.f;
    AttackDamage = 42.f;
    ExperienceReward = 0;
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
    if (GetNetMode() != NM_DedicatedServer)
    {
        ThreadMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/MineZombies/ShadowWidow/Dial/M_SW_Filament02.M_SW_Filament02"));
        ShadowMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/MineZombies/ShadowWidow/Dial/M_SW_Penumbra02.M_SW_Penumbra02"));
        TorchMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/MineZombies/ShadowWidow/Dial/M_SW_TwinFire03.M_SW_TwinFire03"));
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
    return true;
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

void AShadowWidowLord::Tick(float DeltaSeconds)
{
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
    else if (GetNetMode() != NM_DedicatedServer)
    {
        if (Dial.bCinder) HideSundial();
        else UpdateSundial();
    }
    UpdateKnot();
    TickPlate(DeltaSeconds);
    if (GetNetMode() != NM_DedicatedServer)
    {
        UpdateCharge();
        UpdateRitualSound();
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

void AShadowWidowLord::StartDeathPresentation()
{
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

#include "ShadowSundial.inl"
#include "ShadowSuture.inl"
#include "ShadowVeil.inl"
#include "ShadowCinder.inl"
#include "ShadowRitualSound.inl"
#include "ShadowPlate.inl"
