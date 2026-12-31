#include "BriarHoodShotgunMonster.h"
#include "BriarHoodShotgunTiming.h"
#include "MonsterAIController.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterIdleBreathingMeshComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterCorpseRagdollComponent.h"
#include "FatZombieAnimInstance.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Movement/EntityBodyContact.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Weapons/FPSWeaponFXComponent.h"
#include "../Weapons/OverUnder725Assets.h"
#include "Animation/AnimSequence.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/DamageEvents.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StreamableManager.h"
#include "GameFramework/GameStateBase.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace BriarShotgunAssets
{
    constexpr const TCHAR* Mesh = TEXT("/Game/Monsters/BriarHoodShotgun/SK_BriarHoodShotgun.SK_BriarHoodShotgun");

    // 13 clips aligned 1:1 to ClipIndexFor() (reuses original garden-shears BriarHood Walk & Run locomotion; no stiff crab-step clips)
    constexpr const TCHAR* Motion[] = {
        TEXT("Idle"),
        TEXT("Walk"),
        TEXT("Run"),
        TEXT("Hit"),
        TEXT("Stun"),
        TEXT("Knockdown"),
        TEXT("GetUp"),
        TEXT("Death"),
        TEXT("AimIdle"),
        TEXT("FireSingle"),
        TEXT("FireDouble"),
        TEXT("ReloadEmpty"),
        TEXT("MeleeBash")
    };

    // Reuse BriarHood body/foley sounds (zero new audio VRAM)
    constexpr const TCHAR* BodyAudio[] = {
        TEXT("StepA"), TEXT("StepB"), TEXT("Grunt"), TEXT("Fall"),
        TEXT("Body"), TEXT("Drop"), TEXT("Breath"), TEXT("Contact")
    };

    // Reuse OverUnder725 weapon sounds (zero new audio VRAM)
    constexpr const TCHAR* GunAudio[] = {
        TEXT("shot_1"), TEXT("shot_2"), TEXT("shot_3"), TEXT("shot_4"),
        TEXT("ads_in"), TEXT("ads_out"), TEXT("reload_empty"),
        TEXT("melee_hit_01"), TEXT("melee_miss_01")
    };

    FSoftObjectPath MotionPath(const TCHAR* Id)
    {
        const FString Name = FString(TEXT("A_BriarHoodShotgun_")) + Id;
        return FSoftObjectPath(FString::Printf(TEXT("/Game/Monsters/BriarHoodShotgun/Animations/%s.%s"), *Name, *Name));
    }

    FSoftObjectPath BodyAudioPath(const TCHAR* Id)
    {
        const FString Name = FString(TEXT("S_BriarHood_")) + Id;
        return FSoftObjectPath(FString::Printf(TEXT("/Game/Monsters/BriarHood/Audio/%s.%s"), *Name, *Name));
    }

    FSoftObjectPath GunAudioPath(const TCHAR* Id)
    {
        return FSoftObjectPath(OverUnder725::SoundPath(Id));
    }
}

ABriarHoodShotgunMonster::ABriarHoodShotgunMonster(const FObjectInitializer& Init)
    : Super(Init.SetDefaultSubobjectClass<UMonsterCharacterMovementComponent>(ACharacter::CharacterMovementComponentName)
        .SetDefaultSubobjectClass<UMonsterIdleBreathingMeshComponent>(ACharacter::MeshComponentName))
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = true;
    SetReplicateMovement(true);
    SetNetCullDistanceSquared(FMath::Square(9000.f));

    AIControllerClass = AMonsterAIController::StaticClass();
    AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;

    Combat = CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("CombatExecution"));
    CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));
    WeaponFX = CreateDefaultSubobject<UFPSWeaponFXComponent>(TEXT("ShotgunWeaponFX"));

    Corpse = CreateDefaultSubobject<UMonsterCorpseRagdollComponent>(TEXT("Corpse"));
    Corpse->Rig = EMonsterCorpseRig::Humanoid;
    Corpse->bAllowClientPresentation = true;
    Corpse->bEnableMuscleDecay = true;

    GetCapsuleComponent()->InitCapsuleSize(34.f, 96.f);
    GetMesh()->SetRelativeLocation(FVector(0, 0, -98.15f));
    GetMesh()->SetRelativeRotation(FRotator(0, -90, 0));
    GetMesh()->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    GetMesh()->SetCollisionObjectType(ECC_Pawn);
    GetMesh()->SetCollisionResponseToAllChannels(ECR_Ignore);
    GetMesh()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    GetMesh()->SetAnimInstanceClass(UBriarShotgunAnimInstance::StaticClass());
    GetMesh()->bReceivesDecals = false;
    GetMesh()->bAffectDistanceFieldLighting = false;
    GetMesh()->bVisibleInRayTracing = false;
    GetMesh()->bEnableUpdateRateOptimizations = true;
    GetMesh()->LDMaxDrawDistance = 9500.f;

    bUseControllerRotationYaw = false;
    auto* Move = GetCharacterMovement();
    Move->bOrientRotationToMovement = true;
    Move->RotationRate = FRotator(0, 540, 0);
    Move->MaxWalkSpeed = BriarShotgunTiming::RunSpeed;
    Move->bCanWalkOffLedges = false;
    Move->MaxStepHeight = 40.f;

    Tags.Add(TEXT("Enemy"));
    Tags.Add(TEXT("BriarHoodShotgun"));
    Tags.Add(TEXT("Trait.Humanoid"));
}

void ABriarHoodShotgunMonster::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
    Out.AddUnique(FSoftObjectPath(BriarShotgunAssets::Mesh));
    for (const TCHAR* Id : BriarShotgunAssets::Motion)
    {
        Out.AddUnique(BriarShotgunAssets::MotionPath(Id));
    }
    if (bIncludeVisuals)
    {
        for (const TCHAR* Id : BriarShotgunAssets::BodyAudio)
        {
            Out.AddUnique(BriarShotgunAssets::BodyAudioPath(Id));
        }
        for (const TCHAR* Id : BriarShotgunAssets::GunAudio)
        {
            Out.AddUnique(BriarShotgunAssets::GunAudioPath(Id));
        }
    }
}

void ABriarHoodShotgunMonster::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ABriarHoodShotgunMonster, Health);
    DOREPLIFETIME(ABriarHoodShotgunMonster, MaxHealth);
    DOREPLIFETIME(ABriarHoodShotgunMonster, Cue);
}

double ABriarHoodShotgunMonster::Clock() const
{
    const double Local = GetWorld()->GetTimeSeconds();
    const auto* GS = GetWorld()->GetGameState();
    const double Global = GS ? GS->GetServerWorldTimeSeconds() : Local;
    if (HasAuthority() || ReceivedSampleAt < 0.)
    {
        return Global;
    }
    const double Anchor = Cue.Start + double(Cue.SampleMs) * .001 + FMath::Max(0., Local - ReceivedSampleAt);
    return Global >= Anchor - .04 && Global <= Anchor + .14 ? FMath::Max(Anchor, Global) : Anchor;
}

void ABriarHoodShotgunMonster::BeginPlay()
{
    Home = GetActorLocation();
    if (HasAuthority())
    {
        Health = MaxHealth = FMath::Max(1.f, MaxHealth * float(MonsterCoreStats::HealthMultiplier()));
        AmmoInTube = 2;
        Cue.AmmoInTube = AmmoInTube;
        Cue.Start = Clock();
        StrafeSign = (GetUniqueID() & 1u) ? 1.f : -1.f;
    }
    Super::BeginPlay();

    const UGameInstance* BeginGI = GetGameInstance();
    const bool bIsDedicated = (GetNetMode() == NM_DedicatedServer) || IsRunningDedicatedServer() || (BeginGI && BeginGI->IsDedicatedServerInstance());
    if (WeaponFX && !bIsDedicated)
    {
        WeaponFX->SetWorldGunSuppressed(false);
        WeaponFX->SetWorldGunType(FName(OverUnder725::Id), false, false, FTransform::Identity);
        // bMountedPlayerLook=false gives full 32-slot CapsuleTracer pool (12 single / 24 double pellets)
        // with the exact ue_725 shotgun pellet profile, avoiding the 8-slot village-turret cap.
        WeaponFX->InitializeWorldTracers(false);
        WeaponFX->PrewarmShotFX();
    }

    GetMesh()->AddTickPrerequisiteActor(this);
    TArray<FSoftObjectPath> Assets;
    GatherAssetPaths(Assets, !bIsDedicated);
    Loading = UAssetManager::GetStreamableManager().RequestAsyncLoad(
        Assets,
        FStreamableDelegate::CreateUObject(this, &ABriarHoodShotgunMonster::AssetsReady));
}

void ABriarHoodShotgunMonster::EndPlay(const EEndPlayReason::Type Reason)
{
    if (Loading) Loading->CancelHandle();
    Loading.Reset();
    if (IsValid(ActionVoice)) ActionVoice->Stop();
    if (IsValid(ReloadVoice)) ReloadVoice->Stop();
    if (WeaponFX) WeaponFX->StopEmission();
    if (UEntityContactSubsystem* ContactSub = GetWorld() ? GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr)
    {
        ContactSub->UnregisterEntity(this);
    }
    Super::EndPlay(Reason);
}

void ABriarHoodShotgunMonster::AssetsReady()
{
    if (IsActorBeingDestroyed()) return;
    auto* Skin = Cast<USkeletalMesh>(FSoftObjectPath(BriarShotgunAssets::Mesh).ResolveObject());
    if (!Skin)
    {
        UE_LOG(LogTemp, Error, TEXT("BriarHoodShotgun mesh unavailable: %s"), BriarShotgunAssets::Mesh);
        return;
    }
    Clips.Reset();
    for (const TCHAR* Id : BriarShotgunAssets::Motion)
    {
        Clips.Add(Cast<UAnimSequence>(BriarShotgunAssets::MotionPath(Id).ResolveObject()));
    }
    const UGameInstance* AssetGI = GetGameInstance();
    if (GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer() && !(AssetGI && AssetGI->IsDedicatedServerInstance()))
    {
        for (const TCHAR* Id : BriarShotgunAssets::BodyAudio)
        {
            Waves.Add(FName(Id), Cast<USoundBase>(BriarShotgunAssets::BodyAudioPath(Id).ResolveObject()));
        }
        for (const TCHAR* Id : BriarShotgunAssets::GunAudio)
        {
            Waves.Add(FName(Id), Cast<USoundBase>(BriarShotgunAssets::GunAudioPath(Id).ResolveObject()));
        }
        Attenuation = NewObject<USoundAttenuation>(this);
        Attenuation->Attenuation.bSpatialize = true;
        Attenuation->Attenuation.bAttenuate = true;
        Attenuation->Attenuation.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound;
        Attenuation->Attenuation.AttenuationShapeExtents = FVector(220.f);
        Attenuation->Attenuation.FalloffDistance = 3600.f;
    }

    // Derive forward from actual imported feet, independent of FBX axis conversion.
    const auto& Ref = Skin->GetRefSkeleton();
    TArray<FTransform> Rest = Ref.GetRefBonePose();
    for (int32 I = 0; I < Rest.Num(); ++I)
    {
        if (Ref.GetParentIndex(I) >= 0) Rest[I] *= Rest[Ref.GetParentIndex(I)];
    }
    FVector Forward = FVector::ZeroVector;
    for (const TCHAR* Suffix : {TEXT("_l"), TEXT("_r")})
    {
        const int32 Foot = Ref.FindBoneIndex(FName(*(FString(TEXT("foot")) + Suffix)));
        const int32 Toe = Ref.FindBoneIndex(FName(*(FString(TEXT("ball")) + Suffix)));
        if (Foot != INDEX_NONE && Toe != INDEX_NONE)
        {
            Forward += Rest[Toe].GetLocation() - Rest[Foot].GetLocation();
        }
    }
    if (!Forward.IsNearlyZero())
    {
        GetMesh()->SetRelativeRotation(FRotator(0, -Forward.Rotation().Yaw, 0));
    }
    CacheInitialMeshOffset(GetMesh()->GetRelativeLocation(), GetMesh()->GetRelativeRotation());

    GetMesh()->SetSkeletalMesh(Skin);
    GetMesh()->SetAnimInstanceClass(UBriarShotgunAnimInstance::StaticClass());
    GetMesh()->VisibilityBasedAnimTickOption = HasAuthority()
        ? EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones
        : EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);

    const int32 HitIdx = ClipIndexFor(EBriarShotgunAction::Hit);
    if (Clips.IsValidIndex(HitIdx))
    {
        Combat->HitClip = Clips[HitIdx];
    }
    bLoaded = true;
    Loading.Reset();
    OnRep_Cue();
}

bool ABriarHoodShotgunMonster::Attacking() const
{
    return Cue.Action >= EBriarShotgunAction::AimSingle;
}

bool ABriarHoodShotgunMonster::IsLocomotionAction(EBriarShotgunAction Action) const
{
    return Action <= EBriarShotgunAction::Backpedal;
}

int32 ABriarHoodShotgunMonster::ClipIndexFor(EBriarShotgunAction Action) const
{
    switch (Action)
    {
        case EBriarShotgunAction::Idle:        return 0;
        case EBriarShotgunAction::Walk:        return 1;
        case EBriarShotgunAction::Run:
        case EBriarShotgunAction::StrafeLeft:
        case EBriarShotgunAction::StrafeRight:
        case EBriarShotgunAction::Backpedal:   return 2;
        case EBriarShotgunAction::Hit:         return 3;
        case EBriarShotgunAction::Stun:        return 4;
        case EBriarShotgunAction::Knockdown:   return 5;
        case EBriarShotgunAction::GetUp:       return 6;
        case EBriarShotgunAction::Death:       return 7;
        case EBriarShotgunAction::AimSingle:
        case EBriarShotgunAction::AimDouble:   return 8;
        case EBriarShotgunAction::FireSingle:  return 9;
        case EBriarShotgunAction::FireDouble:  return 10;
        case EBriarShotgunAction::ReloadEmpty: return 11;
        case EBriarShotgunAction::MeleeBash:   return 12;
        default:                               return 0;
    }
}

bool ABriarHoodShotgunMonster::IsMonsterKnockedDown() const
{
    return Cue.Action == EBriarShotgunAction::Knockdown || Cue.Action == EBriarShotgunAction::GetUp;
}

bool ABriarHoodShotgunMonster::IsMonsterControlled() const
{
    if (IsMonsterKnockedDown() || Cue.Action == EBriarShotgunAction::Hit || Cue.Action == EBriarShotgunAction::Stun)
    {
        return true;
    }
    const auto* Status = Combat->ResolveStatusComponent();
    return Combat->StunSecondsRemaining() > 0.f
        || (Status && (Status->IsFrozen() || Status->IsStunned() || Status->IsPetrified()));
}

bool ABriarHoodShotgunMonster::IsMonsterBusy() const
{
    return !bLoaded || Attacking() || IsMonsterDead() || IsMonsterControlled();
}

bool ABriarHoodShotgunMonster::GetMonsterVitals(float& Current, float& Maximum, FText& Name) const
{
    Current = Health;
    Maximum = MaxHealth;
    Name = FText::FromString(TEXT("枯枝兜帽（霰弹枪）"));
    return true;
}

void ABriarHoodShotgunMonster::SetMonsterTarget(APawn* Pawn)
{
    if (Target.Get() != Pawn)
    {
        Steering.Reset();
        ResetTactics(false);
    }
    Target = Pawn;
}

void ABriarHoodShotgunMonster::SetMonsterLocomotion(bool bMoving, bool bReturning)
{
    if (!HasAuthority() || IsMonsterBusy()) return;
    const auto* AI = Cast<AMonsterAIController>(GetController());
    const bool bWandering = AI && AI->IsWandering();
    if (bReturning || bWandering)
    {
        SetCombatFacingState(false);
    }
    GetCharacterMovement()->bOrientRotationToMovement = !Cue.bCombatFacing || bReturning || bWandering;
    const float ActiveRunSpeed = Cue.bReloading ? BriarShotgunTiming::ReloadRunSpeed : BriarShotgunTiming::RunSpeed;
    GetCharacterMovement()->MaxWalkSpeed = (bReturning || bWandering)
        ? BriarShotgunTiming::WalkSpeed
        : ActiveRunSpeed;
    const EBriarShotgunAction Next = bMoving
        ? ((bReturning || bWandering) ? EBriarShotgunAction::Walk : EBriarShotgunAction::Run)
        : EBriarShotgunAction::Idle;
    if (Cue.Action != Next) Enter(Next);
}

void ABriarHoodShotgunMonster::OnMonsterReachedHome()
{
    if (!HasAuthority() || IsMonsterDead()) return;
    Health = MaxHealth;
    AmmoInTube = 2;
    Cue.AmmoInTube = AmmoInTube;
    SetCombatFacingState(false);
    CancelReloadOverlay();
    Target.Reset();
    ResetTactics(false);
    if (!IsMonsterControlled()) Enter(EBriarShotgunAction::Idle);
}

void ABriarHoodShotgunMonster::SetCombatFacingState(bool bEngaged)
{
    if (!HasAuthority()) return;
    if (Cue.bCombatFacing != bEngaged)
    {
        Cue.bCombatFacing = bEngaged;
        ForceNetUpdate();
    }
}

void ABriarHoodShotgunMonster::StartReloadOverlay()
{
    if (!HasAuthority() || IsMonsterDead() || Cue.bReloading || Attacking() || IsMonsterControlled()) return;
    Cue.bReloading = true;
    ++Cue.ReloadSerial;
    Cue.ReloadStart = Clock();
    Cue.AmmoInTube = AmmoInTube;
    PreviousReloadTime = 0.f;
    bReloadRefilled = false;
    ForceNetUpdate();
    OnRep_Cue();
}

void ABriarHoodShotgunMonster::CancelReloadOverlay()
{
    if (!HasAuthority() || !Cue.bReloading) return;
    Cue.bReloading = false;
    Cue.AmmoInTube = AmmoInTube;
    PreviousReloadTime = 0.f;
    ForceNetUpdate();
    OnRep_Cue();
}

void ABriarHoodShotgunMonster::StepReload(float From, float To)
{
    using namespace BriarShotgunTiming;
    const float A = From * Hz;
    const float B = To * Hz;
    if (!bReloadRefilled && (A < float(ReloadLatchFrame) && B >= float(ReloadLatchFrame) || B >= float(ReloadLatchFrame)))
    {
        bReloadRefilled = true;
        AmmoInTube = 2;
        Cue.AmmoInTube = AmmoInTube;
        ForceNetUpdate();
    }
    const int32 ClipIdx = ClipIndexFor(EBriarShotgunAction::ReloadEmpty);
    const float ClipLen = (Clips.IsValidIndex(ClipIdx) && Clips[ClipIdx]) ? Clips[ClipIdx]->GetPlayLength() : 3.62f;
    const float ExitAt = FMath::Min(ClipLen, ReloadMoveExitSeconds);
    if (To >= ExitAt)
    {
        if (!bReloadRefilled)
        {
            bReloadRefilled = true;
            AmmoInTube = 2;
            Cue.AmmoInTube = AmmoInTube;
        }
        Cue.bReloading = false;
        PreviousReloadTime = 0.f;
        if (TacticMode == EBriarShotgunTactic::Sheltered && bHasCoverPair)
        {
            TacticMode = EBriarShotgunTactic::MoveToPeek;
            CoverTransitStartedAt = Clock();
        }
        bWantsPostShotFlank = false;
        NextActionAt = FMath::Min(NextActionAt, Clock() + 0.12);
        ForceNetUpdate();
        OnRep_Cue();
    }
}

void ABriarHoodShotgunMonster::Enter(EBriarShotgunAction Action, bool bFromGround)
{
    if (!HasAuthority() || Cue.Action == EBriarShotgunAction::Death) return;
    const bool bChainingShot =
        (Cue.Action == EBriarShotgunAction::AimSingle && Action == EBriarShotgunAction::FireSingle) ||
        (Cue.Action == EBriarShotgunAction::AimDouble && Action == EBriarShotgunAction::FireDouble);
    if (Attacking() && !bChainingShot)
    {
        StrikeTarget.Reset();
        Steering.Reset();
        GetCharacterMovement()->bOrientRotationToMovement = true;
    }

    // Any full-body action (Hit/Stun/Knockdown/Death/Aim/Fire/MeleeBash) cancels the moving upper-body reload;
    // pure locomotion transitions (Idle <-> Walk <-> Run) preserve Cue.bReloading seamlessly!
    if (Action >= EBriarShotgunAction::Hit && Cue.bReloading)
    {
        Cue.bReloading = false;
        PreviousReloadTime = 0.f;
    }

    Cue.Action = Action;
    Cue.Start = Clock();
    ++Cue.Serial;
    Cue.bAlreadyDown = bFromGround;
    Cue.SampleMs = 0;
    Cue.AmmoInTube = AmmoInTube;
    PreviousTime = 0.f;
    bActionTriggered = false;
    if (!Cue.bReloading)
    {
        bReloadRefilled = false;
    }

    if (Action >= EBriarShotgunAction::Hit)
    {
        if (auto* AI = Cast<AMonsterAIController>(GetController())) AI->StopMovement();
        auto* Move = GetCharacterMovement();
        if (Move->IsMovingOnGround()) Move->StopMovementImmediately();
        Move->bOrientRotationToMovement = false;
    }
    else
    {
        // Keep actor facing target during engaged combat strafing (UnknownHumanoid pattern);
        // only orient toward travel direction when out of combat or rounding blind walls.
        GetCharacterMovement()->bOrientRotationToMovement = !Cue.bCombatFacing;
    }

    if (Action == EBriarShotgunAction::Death)
    {
        Cue.bCombatFacing = false;
        GetCharacterMovement()->DisableMovement();
        GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        if (UEntityContactSubsystem* ContactSub = GetWorld() ? GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr)
        {
            ContactSub->UnregisterEntity(this);
        }
        Target.Reset();
        StrikeTarget.Reset();
        ResetTactics(false);
        if (auto* AI = Cast<AMonsterAIController>(GetController())) AI->UpdateKnowledge();
        SetLifeSpan(32.f);
    }

    ForceNetUpdate();
    OnRep_Cue();
}

void ABriarHoodShotgunMonster::CancelMonsterAttack()
{
    if (HasAuthority() && Attacking()) Enter(EBriarShotgunAction::Idle);
}

void ABriarHoodShotgunMonster::InterruptMonsterAttack(float Seconds)
{
    if (!HasAuthority() || IsMonsterDead()) return;
    if (IsMonsterKnockedDown())
    {
        ExtendMonsterKnockdownControl(Seconds);
        return;
    }
    const auto* Status = Combat->ResolveStatusComponent();
    const bool bStun = Combat->StunSecondsRemaining() > 0.f || (Status && Status->IsStunned());
    ReleaseAt = FMath::Max(ReleaseAt, Clock() + FMath::Max(.12f, Seconds));
    if (bStun && Cue.Action == EBriarShotgunAction::Stun) return;
    Enter(bStun ? EBriarShotgunAction::Stun : EBriarShotgunAction::Hit);
}

void ABriarHoodShotgunMonster::FinishMonsterHitReaction()
{
    if (!HasAuthority() || IsMonsterDead() || Clock() < ReleaseAt) return;
    if (Cue.Action == EBriarShotgunAction::Hit || Cue.Action == EBriarShotgunAction::Stun)
    {
        Enter(EBriarShotgunAction::Idle);
    }
}

bool ABriarHoodShotgunMonster::TryStartMonsterKnockdown(APawn* Attacker, const FVector& VelocityImpulse, float DownSeconds)
{
    if (!HasAuthority() || IsMonsterDead()) return false;
    if (IsMonsterKnockedDown())
    {
        ExtendMonsterKnockdownControl(DownSeconds);
        return true;
    }
    ReleaseAt = Clock() + 1.3 + FMath::Max(0.f, DownSeconds);
    Enter(EBriarShotgunAction::Knockdown);
    if (!VelocityImpulse.IsNearlyZero()) LaunchCharacter(VelocityImpulse, true, true);
    if (auto* AI = Cast<AMonsterAIController>(GetController()); AI && IsValid(Attacker)) AI->RememberDamage(Attacker);
    return true;
}

void ABriarHoodShotgunMonster::ExtendMonsterKnockdownControl(float Seconds)
{
    if (HasAuthority() && IsMonsterKnockedDown())
    {
        ReleaseAt = FMath::Max(ReleaseAt, Clock() + Seconds);
    }
}

void ABriarHoodShotgunMonster::Tick(float Dt)
{
    Super::Tick(Dt);
    if (!bLoaded) return;

    const double Now = Clock();
    const float Age = FMath::Max(0.f, float(Now - Cue.Start));
    if (HasAuthority() && GetNetMode() != NM_Standalone && Cue.Action >= EBriarShotgunAction::Hit
        && Age < 4.5f && Age * 1000.f >= Cue.SampleMs + 200)
    {
        Cue.SampleMs = uint16(FMath::RoundToInt(Age * 1000.f));
    }

    // Dedicated Server late-join death clock retire (DrownedNun pattern):
    // keep ActorTick alive purely until Death clip finishes (mesh tick already stopped), push final SampleMs
    // so late-joining clients land silently on the final corpse pose with zero ghost ragdoll, then retire tick!
    const UGameInstance* TickGI = GetGameInstance();
    const bool bIsDedicatedTick = (GetNetMode() == NM_DedicatedServer) || IsRunningDedicatedServer() || (TickGI && TickGI->IsDedicatedServerInstance());
    if (IsMonsterDead() && bIsDedicatedTick)
    {
        const int32 DeathIdx = ClipIndexFor(EBriarShotgunAction::Death);
        const float DeathLen = (Clips.IsValidIndex(DeathIdx) && Clips[DeathIdx]) ? Clips[DeathIdx]->GetPlayLength() : 2.15f;
        if (Age >= DeathLen + 0.15f)
        {
            Cue.SampleMs = uint16(FMath::Min(65000, FMath::CeilToInt((DeathLen + 0.25f) * 1000.f)));
            ForceNetUpdate();
            GetMesh()->SetComponentTickEnabled(false);
            SetActorTickEnabled(false);
        }
        return;
    }

    if (HasAuthority() && !IsMonsterDead())
    {
        const auto* Status = Combat->ResolveStatusComponent();
        const bool bPinned = Status && (Status->IsFrozen() || Status->IsPetrified());
        const bool bStunned = Combat->StunSecondsRemaining() > 0.f || (Status && Status->IsStunned());

        if (Attacking())
        {
            if (bPinned || bStunned)
            {
                InterruptMonsterAttack(.2f);
            }
            else
            {
                const uint16 Before = Cue.Serial;
                StepAction(PreviousTime, Age, Dt);
                if (Before == Cue.Serial) PreviousTime = Age;
            }
        }
        else if (!bPinned && Now >= ReleaseAt && !bStunned)
        {
            if (Cue.Action == EBriarShotgunAction::Knockdown && !GetCharacterMovement()->IsFalling())
            {
                ReleaseAt = Now + 2.2;
                Enter(EBriarShotgunAction::GetUp);
            }
            else if (Cue.Action == EBriarShotgunAction::GetUp)
            {
                Enter(EBriarShotgunAction::Idle);
            }
            else if (Cue.Action == EBriarShotgunAction::Hit || Cue.Action == EBriarShotgunAction::Stun)
            {
                Combat->FinishReaction();
            }
            else if (Cue.bReloading)
            {
                const float ReloadAge = FMath::Max(0.f, float(Now - Cue.ReloadStart));
                const uint16 ReloadBefore = Cue.ReloadSerial;
                StepReload(PreviousReloadTime, ReloadAge);
                if (Cue.bReloading && ReloadBefore == Cue.ReloadSerial)
                {
                    PreviousReloadTime = ReloadAge;
                }
            }
            else if (AmmoInTube == 0 && GetCharacterMovement()->IsMovingOnGround())
            {
                // Start upper-body moving reload immediately so the hunter keeps flanking/chasing/taking cover while reloading!
                StartReloadOverlay();
            }
        }
        else if (bStunned || bPinned)
        {
            if (Cue.bReloading) CancelReloadOverlay();
            if (bStunned && Cue.Action == EBriarShotgunAction::Hit)
            {
                Enter(EBriarShotgunAction::Stun);
            }
        }
    }

    UpdatePresentation(Dt, FMath::Max(0.f, float(Clock() - Cue.Start)));
}

float ABriarHoodShotgunMonster::TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer)
{
    if (!HasAuthority() || IsMonsterDead() || Damage <= 0.f || !CanBeDamaged()) return 0.f;
    if (UDevelopmentTuningSubsystem::ShouldOneHitKill(this, EventInstigator, Causer))
    {
        Damage = Health;
    }
    else
    {
        Damage = CombatFormulaRuntime::MitigateMonster(
            this,
            Damage,
            Event.DamageTypeClass ? Event.DamageTypeClass->GetDefaultObject<UDamageType>() : nullptr,
            Causer);
    }
    if (Damage <= 0.f) return 0.f;

    const float Applied = FMath::Min(Health, Damage);
    Health -= Applied;
    LastIncomingHitAt = Clock();
    // Taking heavy hits while peeking or reloading urges quick flanking / close cover —
    // never cancels an active chase on a fleeing target!
    if (TacticMode == EBriarShotgunTactic::Peeking && bHasCoverPair && !bTargetFleeing)
    {
        TacticMode = EBriarShotgunTactic::SeekCover;
        CoverTransitStartedAt = LastIncomingHitAt;
    }
    else if (TacticMode == EBriarShotgunTactic::Open && !bTargetFleeing)
    {
        bWantsPostShotFlank = true;
        NextCoverSearchAt = FMath::Min(NextCoverSearchAt, LastIncomingHitAt + 0.45);
    }

    Super::TakeDamage(Applied, Event, EventInstigator, Causer);

    if (Health <= 0.f)
    {
        if (Cue.Action != EBriarShotgunAction::Death)
        {
            const bool bDown = IsMonsterKnockedDown();
            Enter(EBriarShotgunAction::Death, bDown);
            ColdSteelSkills::NotifyKillByOwner(GetGameInstance(), EventInstigator, this);
            ColdSteelSkills::AwardKillByOwner(GetGameInstance(), EventInstigator, this, ExperienceReward);
        }
    }
    else
    {
        Combat->ReceiveHit(
            Applied,
            EventInstigator ? EventInstigator->GetPawn().Get() : Cast<APawn>(Causer),
            MonsterToughness::FormOf(Event.DamageTypeClass));
    }
    return Applied;
}
