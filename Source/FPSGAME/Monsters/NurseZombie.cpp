#include "NurseZombie.h"
#include "MonsterMeleeFootwork.h"
#include "DarkHighPriestBoss.h"
#include "MonsterTargeting.h"
#include "../WorldGeneration/HillsNightRaidSubsystem.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "../WorldGeneration/VillageDefenseSection.h"
#include "../WorldGeneration/ChapelShrine.h"
#include "GameFramework/GameStateBase.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "FatZombieAnimInstance.h"
#include "Net/UnrealNetwork.h"
#include "MonsterReactionTiming.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/IceWallCombat.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterIdleBreathingMeshComponent.h"
#include "MonsterCombatComponent.h"
#include "../Movement/EntityBodyContact.h"
#include "HumanoidKnockdownComponent.h"
#include "MonsterCombatTuning.h"
#include "MonsterAIController.h"
#include "FPSCombatHealthComponent.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "Engine/GameInstance.h"
#include "GameFramework/PlayerController.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Animation/Skeleton.h"
#if WITH_EDITOR
#include "Animation/AnimData/IAnimationDataModel.h"
#include "Animation/AnimData/IAnimationDataController.h"
#endif
#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "Engine/DamageEvents.h"
#include "Engine/Engine.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
static TAutoConsoleVariable<float> CVarNurseClothEnableDistCm(
    TEXT("fps.Monsters.NurseClothEnableDistCm"),
    2400.f,
    TEXT("Distance (cm) within which NurseZombie lazily creates/resumes Chaos Cloth simulation when visible (+500 cm hysteresis; <=0 disables distance gating). Dedicated server never simulates cloth."),
    ECVF_Default);

bool UsesFacelessStaffTransitions(const AActor* Actor)
{
    return Actor->ActorHasTag(TEXT("FacelessResearcher")) ||
        Actor->ActorHasTag(TEXT("FacelessReceptionist")) ||
        Actor->ActorHasTag(TEXT("FacelessSecurity")) ||
        Actor->ActorHasTag(TEXT("CargoPorter")) ||
        Actor->ActorHasTag(TEXT("CargoTechnician"));
}
// M-01 humanoid staff share NurseZombie defaults; role tags bias vitals within
// ±20% so each posting reads differently without a per-variant class.
struct FStaffVitalBias { const TCHAR* Tag; float HealthMul, DamageMul, WalkSpeed; };
static const FStaffVitalBias StaffVitalBiases[] =
{
    {TEXT("FacelessSecurity"),     1.16f, 1.18f, 95.f},
    {TEXT("CargoPorter"),          1.12f, 1.14f, 92.f},
    {TEXT("EcologyGardener"),      1.06f, 1.09f, 95.f},
    {TEXT("NightWarden"),          1.02f, 1.05f, 95.f},
    {TEXT("CargoTechnician"),      0.92f, 0.95f, 92.f},
    {TEXT("FacelessResearcher"),   0.84f, 0.86f, 90.f},
    {TEXT("FacelessReceptionist"), 0.80f, 0.82f, 90.f},
};
}
ANurseZombie::ANurseZombie(const FObjectInitializer& ObjectInitializer)
    : Super(ObjectInitializer.SetDefaultSubobjectClass<UMonsterCharacterMovementComponent>(ACharacter::CharacterMovementComponentName)
        .SetDefaultSubobjectClass<UMonsterIdleBreathingMeshComponent>(ACharacter::MeshComponentName))
{
    PrimaryActorTick.bCanEverTick = true;
    Combat=CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("CombatExecution"));CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));
    Knockdown=CreateDefaultSubobject<UHumanoidKnockdownComponent>(TEXT("HumanoidKnockdown"));
    AIControllerClass=AMonsterAIController::StaticClass();AutoPossessAI=EAutoPossessAI::PlacedInWorldOrSpawned;
    GetCapsuleComponent()->InitCapsuleSize(34.f, 92.f);
    GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
    GetMesh()->SetRelativeLocation(FVector(0,0,-92.f));
    GetMesh()->SetRelativeRotation(FRotator(0,-90.f,0));
    GetMesh()->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    GetMesh()->SetCollisionObjectType(ECC_Pawn);
    GetMesh()->SetCollisionResponseToAllChannels(ECR_Ignore);
    GetMesh()->SetCollisionResponseToChannel(ECC_Visibility,ECR_Block);
    GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    // Defer Chaos Cloth actor creation until visibly near a local player (eliminates ~8-15 ms spawn hitch
    // when outdoor zombies spawn while the player is indoors, and keeps dedicated servers cloth-free).
    GetMesh()->bDisableClothSimulation = true;
    bUseControllerRotationYaw = false;
    GetCharacterMovement()->bRunPhysicsWithNoController = true;
    GetCharacterMovement()->bOrientRotationToMovement = true;
    GetCharacterMovement()->RotationRate = FRotator(0,180,0);
    GetCharacterMovement()->MaxStepHeight = 40.f;
    GetCharacterMovement()->bCanWalkOffLedges = false;
    Tags.Add(TEXT("Enemy"));
    Tags.Add(TEXT("NurseZombie"));
    // Shared humanoid voice: quiet breathing loop on the body plus state-edge
    // one-shots. Missing assets degrade silently for deferred imports.
    BodyVoice=CreateDefaultSubobject<UAudioComponent>(TEXT("BodyVoice"));
    BodyVoice->SetupAttachment(GetMesh());BodyVoice->bAutoActivate=false;
    BodyVoice->bOverrideAttenuation=true;BodyVoice->AttenuationOverrides.bAttenuate=true;
    BodyVoice->AttenuationOverrides.bSpatialize=true;BodyVoice->AttenuationOverrides.FalloffDistance=950.f;
    StepVoice=CreateDefaultSubobject<UAudioComponent>(TEXT("StepVoice"));
    StepVoice->SetupAttachment(GetMesh());StepVoice->bAutoActivate=false;
    StepVoice->bOverrideAttenuation=true;StepVoice->AttenuationOverrides.bAttenuate=true;
    StepVoice->AttenuationOverrides.bSpatialize=true;
    StepVoice->AttenuationOverrides.DistanceAlgorithm=EAttenuationDistanceModel::NaturalSound;
    StepVoice->AttenuationOverrides.AttenuationShapeExtents=FVector(100.f,0.f,0.f);
    StepVoice->AttenuationOverrides.FalloffDistance=StepFalloffDistanceCM;
}

void ANurseZombie::GatherSharedHumanoidAudioPaths(TArray<FSoftObjectPath>& Out)
{
    for (const TCHAR* Key : {TEXT("Idle"), TEXT("Chase"), TEXT("Attack"), TEXT("HitA"), TEXT("HitB"), TEXT("Death"), TEXT("StepA"), TEXT("StepB")})
    {
        Out.AddUnique(FSoftObjectPath(FString::Printf(TEXT("/Game/Monsters/Shared/HumanoidAudioV1/S_Humanoid_%s.S_Humanoid_%s"), Key, Key)));
    }
}

void ANurseZombie::EnsureSharedHumanoidAudioLoaded()
{
    if (HasAnyFlags(RF_ClassDefaultObject) || GetNetMode() == NM_DedicatedServer || !UsesSharedHumanoidAudio()) return;
    const bool bIncludeAttack = UsesSharedHumanoidAttackSound()
        && !ActorHasTag(TEXT("MinerZombie")) && !ActorHasTag(TEXT("HammerMinerZombie")) && !ActorHasTag(TEXT("LanternMinerZombie"))
        && !ActorHasTag(TEXT("ForemanZombie")) && !ActorHasTag(TEXT("DemolisherMinerZombie"))
        && !ActorHasTag(TEXT("CrystalCorruptedMiner"))
        && !ActorHasTag(TEXT("SupportBeamBrute")) && !ActorHasTag(TEXT("BlueCrystalOreSpider")) && !ActorHasTag(TEXT("BlueCrystalResearcher"));
    if (ActorHasTag(TEXT("Witch")) || ActorHasTag(TEXT("WitchRebuilt"))) return;
    const struct { const TCHAR* Key; TObjectPtr<USoundBase>* Slot; bool bAllow; } AudioMap[] = {
        {TEXT("Idle"), &NurseIdleSound, true},
        {TEXT("Chase"), &NurseChaseSound, true},
        {TEXT("Attack"), &AttackSound, bIncludeAttack},
        {TEXT("HitA"), &HitSoundA, true},
        {TEXT("HitB"), &HitSoundB, true},
        {TEXT("Death"), &NurseDeathSound, true},
        {TEXT("StepA"), &StepSoundA, true},
        {TEXT("StepB"), &StepSoundB, true}
    };
    for (const auto& Entry : AudioMap)
    {
        if (!Entry.bAllow || *Entry.Slot) continue;
        const FString Path = FString::Printf(TEXT("/Game/Monsters/Shared/HumanoidAudioV1/S_Humanoid_%s.S_Humanoid_%s"), Entry.Key, Entry.Key);
        if (USoundBase* Found = LoadObject<USoundBase>(nullptr, *Path))
        {
            *Entry.Slot = Found;
        }
    }
}

void ANurseZombie::GetMoveToParameters_Implementation(float& ArcStrength, int32& NumMidPoints,
    EAPSArcMidpointMode& MidpointMode, float& LaneOffset) const
{
    MonsterArcPathing::FillMoveParameters(this, ArcPathing, ArcStrength, NumMidPoints, MidpointMode, LaneOffset);
}

void ANurseZombie::FindCustomPath_Implementation(FVector const& StartLocation, FVector const& EndLocation,
    TArray<FVector>& OutPath, float ArcStrength, UWorld* World, bool& bUseCustomPath, bool& bFound) const
{
    MonsterArcPathing::IgnoreCustomPath(StartLocation, EndLocation, OutPath, ArcStrength, World, bUseCustomPath, bFound);
}

void ANurseZombie::PrepareDeferredAllocation()
{
    TInlineComponentArray<UActorComponent*> Components(this);
    for (auto* Component : Components)
        if (Component->bAutoRegister)
        {
            DeferredRegistration.Add(Component);
            Component->bAutoRegister=false;
        }
}

void ANurseZombie::OnConstruction(const FTransform& Transform)
{
    Super::OnConstruction(Transform);
    if (VisualMesh) GetMesh()->SetSkeletalMeshAsset(VisualMesh);
    if (!DeferredRegistration.IsEmpty())
    {
        for (const auto& Component : DeferredRegistration)
            if (Component.IsValid()) Component->bAutoRegister=true;
        DeferredRegistration.Reset();
        // ExecuteConstruction has applied the final transform. Register here,
        // before PostInitializeComponents/BeginPlay, never at the holding origin.
        RegisterAllComponents();
    }
}

void ANurseZombie::BeginPlay()
{
    Super::BeginPlay();
    EnsureSharedHumanoidAudioLoaded();
    SpawnPosition=GetActorLocation();
    // Living-area employees retain donor tags for animation transitions/grounding,
    // but their Blueprint vitals are already final and must not receive the donor's job bias.
    if (!ActorHasTag(TEXT("StaffLivingEmployee")))
        for (const FStaffVitalBias& Bias : StaffVitalBiases)
            if (ActorHasTag(Bias.Tag)) { MaxHealth*=Bias.HealthMul; AttackDamage*=Bias.DamageMul; WalkSpeed=Bias.WalkSpeed; break; }
    // 全局成长层（MonsterCoreStats::HealthMultiplier）：护士/胖子/突变体3/巫婆共用此初始化点。
    if(HasAuthority()){MaxHealth*=static_cast<float>(MonsterCoreStats::HealthMultiplier());
    Health = MaxHealth;}
    if (VisualMesh) GetMesh()->SetSkeletalMeshAsset(VisualMesh);
    if(BodyVoice&&NurseIdleSound)BodyVoice->SetSound(NurseIdleSound);
    GetCharacterMovement()->MaxWalkSpeed = WalkSpeed;
    if (!GetMesh()->GetSkeletalMeshAsset() || !IdleClip || !WalkClip || !AttackClip)
    {
        UE_LOG(LogTemp, Error, TEXT("NURSE_ASSET_MISSING %s"), *GetName());
        SetActorTickEnabled(false);
        return;
    }
    SetState(HasAuthority()?ENurseState::Idle:State);
    if (UWorld* World = GetWorld())
    {
        NextClothCheckAt = static_cast<float>(World->GetTimeSeconds()) + FMath::FRandRange(0.10f, 0.35f);
    }
    UE_LOG(LogTemp, Display, TEXT("NURSE_READY %s location=%s attack=%.3f health=%.1f/%.1f damage=%.1f"), *GetName(), *GetActorLocation().ToString(), AttackClip->GetPlayLength(), Health, MaxHealth, AttackDamage);
}

void ANurseZombie::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);DOREPLIFETIME(ANurseZombie,NetworkStateStarted);
    DOREPLIFETIME(ANurseZombie,Health);DOREPLIFETIME(ANurseZombie,MaxHealth);
    DOREPLIFETIME(ANurseZombie, State);
}
void ANurseZombie::OnRep_State()
{
    // 远端副本：SetState 本身是表现内聚的（动画/移动标志），直接重放。
    if(!HasAuthority()){SetState(State);if(State==ENurseState::Dead){GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);if(auto* ContactSub=GetWorld()?GetWorld()->GetSubsystem<UEntityContactSubsystem>():nullptr)ContactSub->UnregisterEntity(this);StartDeathPresentation();}}
}
void ANurseZombie::SetState(ENurseState NewState)
{
    const ENurseState PrevState = State;
    if(HasAuthority())
    {
        const auto* GS = GetWorld() ? GetWorld()->GetGameState() : nullptr;
        NetworkStateStarted = GS ? GS->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
    }
    State = NewState;
    StateTime = 0.f;
    UAnimSequence* Clip = State == ENurseState::Chase ? WalkClip : State == ENurseState::Attack ? AttackClip : IdleClip;
    if (State != ENurseState::Dead && State != ENurseState::Stagger && Clip)
    {
        StartStateAnimation(Clip,State!=ENurseState::Attack);
    }
    // Replicated state edges carry the one-shots to every endpoint; the loop
    // voice only runs while the zombie is alive (dedi skips audio entirely).
    UpdateVoice();
    const bool bIsDedicated = (GetNetMode()==NM_DedicatedServer)
        || IsRunningDedicatedServer()
        || (GetWorld() && GetWorld()->GetGameInstance() && GetWorld()->GetGameInstance()->IsDedicatedServerInstance());
    if(!bIsDedicated)
    {
        const FVector Mouth=GetActorLocation()+FVector(0,0,120);
        if(State==ENurseState::Chase&&PrevState!=ENurseState::Chase&&NurseChaseSound&&ChaseSoundVolume>KINDA_SMALL_NUMBER)
        {
            const float Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f;
            if(Now - LastChaseSoundTime >= ChaseSoundCooldown)
            {
                LastChaseSoundTime = Now;
                const float Pitch = FMath::FRandRange(ChaseSoundPitchMin, ChaseSoundPitchMax);
                UGameplayStatics::PlaySoundAtLocation(this,NurseChaseSound,Mouth,ChaseSoundVolume,Pitch,0.f,OneShotAttenuation(1600.f));
            }
        }
        else if(State==ENurseState::Attack&&AttackSound)
            UGameplayStatics::PlaySoundAtLocation(this,AttackSound,Mouth,1.f,1.f,0.f,OneShotAttenuation(1400.f));
        else if(State==ENurseState::Stagger)
        {
            if(USoundBase* Hit=(bAudioHitAlt=!bAudioHitAlt)?HitSoundA:HitSoundB)
                UGameplayStatics::PlaySoundAtLocation(this,Hit,Mouth,.85f,1.f,0.f,OneShotAttenuation(1200.f));
        }
        else if(State==ENurseState::Dead&&NurseDeathSound)
            UGameplayStatics::PlaySoundAtLocation(this,NurseDeathSound,Mouth,1.f,1.f,0.f,OneShotAttenuation(1800.f));
    }
    if (State != ENurseState::Chase) GetCharacterMovement()->StopMovementImmediately();
    if (State == ENurseState::Attack) bAttackConsumed = false;
}
USoundAttenuation* ANurseZombie::OneShotAttenuation(float Falloff) const
{
    auto* Attenuation=NewObject<USoundAttenuation>(const_cast<ANurseZombie*>(this));
    Attenuation->Attenuation.bAttenuate=true;Attenuation->Attenuation.bSpatialize=true;
    Attenuation->Attenuation.FalloffDistance=Falloff;return Attenuation;
}
void ANurseZombie::UpdateVoice()
{
    const bool bIsDedicated = (GetNetMode()==NM_DedicatedServer)
        || IsRunningDedicatedServer()
        || (GetWorld() && GetWorld()->GetGameInstance() && GetWorld()->GetGameInstance()->IsDedicatedServerInstance());
    if(bIsDedicated||!BodyVoice)return;
    if(State!=ENurseState::Dead&&BodyVoice->Sound){if(!BodyVoice->IsPlaying())BodyVoice->Play();}
    else
    {
        if(BodyVoice->IsPlaying())BodyVoice->Stop();
        if(StepVoice&&StepVoice->IsPlaying())StepVoice->Stop();
    }
}

void ANurseZombie::StartStateAnimation(UAnimSequence* Clip,bool bLoop)
{
    if (UsesFacelessStaffTransitions(this))
    {
        if (!Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance()))
            GetMesh()->SetAnimInstanceClass(UFatZombieAnimInstance::StaticClass());
        if (auto* Animation = Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance()))
        {
            FMonsterClipTransition Settings;
            Settings.InitialPlayRate = Clip ? Clip->RateScale : 1.f;
            if (bLoop && Clip == WalkClip)
                Settings.InitialPlayRate *= FMath::Clamp(GetVelocity().Size2D()/26.f,.15f,3.5f);
            Settings.bContinueOutgoingLoop = bLoop;
            Animation->TransitionTo(Clip,bLoop,!bLoop,bLoop?.24f:.10f,Settings);
            PresentedClip = Clip;
            return;
        }
    }
    GetMesh()->PlayAnimation(Clip,bLoop);
    PresentedClip = Clip;
    GetMesh()->SetPlayRate(bLoop?1.f:0.f);
}
void ANurseZombie::SetAttackAnimationTime(float Seconds)
{
    if (UsesFacelessStaffTransitions(this))
        if (auto* Animation = Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance()))
        { Animation->SetCombatTime(Seconds); return; }
    GetMesh()->SetPosition(Seconds,false);
}
float ANurseZombie::GetAttackDuration() const { return AttackClip ? AttackClip->GetPlayLength() : 0.f; }
void ANurseZombie::ProcessAttackContact(float Previous, float Current)
{
    const bool LongWindup=ContactTime>=1.f;
    const float LockAt = ContactTime - FMath::Min(LongWindup?.035f:.052f, .12f * ContactTime);
    if (!bAttackConsumed && Previous < LockAt && Target.IsValid() && CanSee(Target.Get()))
        MonsterMeleeSpacing::WindupStep(this, Target.Get(), Previous, Current, LockAt,
            MonsterCombatTuning::AttackDistance(AttackRange) - (LongWindup?54.f:42.f),
            FMath::Min(85.f, 118.f * LockAt), 85.f);
    if (Previous <= ContactEnd && Current >= ContactTime) TryMelee();
}
void ANurseZombie::SetWalkAnimationRate(float Rate)
{
    if (UsesFacelessStaffTransitions(this))
        if (auto* Animation = Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance()))
        { Animation->SetLocomotionRate(Rate*(WalkClip?WalkClip->RateScale:1.f)); return; }
    GetMesh()->SetPlayRate(Rate);
}

void ANurseZombie::StartHitPresentation(UAnimSequence* Clip, float Duration)
{
    if (Clip && UsesFacelessStaffTransitions(this))
    {
        if (!Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance()))
            GetMesh()->SetAnimInstanceClass(UFatZombieAnimInstance::StaticClass());
        if (auto* Animation = Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance()))
        {
            // Repeated hits reuse the player but recapture the visible pose;
            // the reset reaction clock must not revive an older snapshot.
            const float BlendSeconds = Animation->ActiveClip == Clip ? .04f : .07f;
            Animation->TransitionTo(Clip,false,true,BlendSeconds);
            Animation->SetControlledBlendTime(0.f);
            Animation->SetCombatTime(0.f);
            PresentedClip = Clip;
            return;
        }
    }
    // Automatic fire re-issues the same reaction every bullet. PlayAnimation
    // rebuilds the single-node player on each call; restarting the sample time
    // produces the identical pose without that per-bullet animation churn.
    if (Clip && Clip == PresentedClip && GetMesh()->GetAnimationMode()==EAnimationMode::AnimationSingleNode)
    {
        GetMesh()->SetPlayRate(0);
        GetMesh()->SetPosition(0, false);
        return;
    }
    if (Clip)
    {
        GetMesh()->PlayAnimation(Clip, false);
        PresentedClip = Clip;
        GetMesh()->SetPlayRate(0);
        GetMesh()->SetPosition(0, false);
    }
    else
    {
        GetMesh()->SetPlayRate(0);
        UE_LOG(LogTemp, Warning, TEXT("MONSTER_HIT_CLIP_MISSING %s"), *GetName());
    }
}

void ANurseZombie::SetHitPresentationTime(UAnimSequence* Clip, float Elapsed, float Remaining)
{
    if (!Clip) return;
    const float Length=Clip->GetPlayLength();
    const float Time = Combat->IsImmobileReaction() ? FMath::Min(Elapsed,.15f) : !Combat->bStunned ?
        MonsterReactionTiming::StaggerSample(Elapsed,Remaining,Length,.15f,.15f) :
        (Elapsed < .15f ? Elapsed : (Remaining > .4f ? .15f : Length - FMath::Max(0.f, Remaining)));
    if (UsesFacelessStaffTransitions(this))
        if (auto* Animation = Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance()))
        {
            Animation->SetCombatTime(FMath::Clamp(Time,0.f,Length));
            Animation->SetControlledBlendTime(Elapsed);
            return;
        }
    GetMesh()->SetPosition(FMath::Clamp(Time, 0.f, Clip->GetPlayLength()), false);
}

bool ANurseZombie::CanSee(const AActor* Actor) const
{
    if (!IsValid(Actor)) return false;
    FHitResult Hit;
    FCollisionQueryParams Params(SCENE_QUERY_STAT(NurseSight), false, this);
    Params.AddIgnoredActor(Actor);
    Params.AddIgnoredActor(MonsterTargeting::ContactBody(Cast<APawn>(Actor)));
    const FVector Aim=VillageDefenseCombat::Aim(Actor,GetActorLocation());
    return !GetWorld()->LineTraceSingleByChannel(Hit, GetActorLocation()+FVector(0,0,35), Aim, ECC_Visibility, Params);
}

void ANurseZombie::TryMelee()
{
    if (bAttackConsumed || !Target.IsValid() || MonsterTargeting::IsDownedArtisan(Target.Get())) return;
    APawn* Victim=Target.Get();
    if(auto* Wall=VillageDefenseCombat::Blocking(this,Victim))Victim=Wall;
    if(IceWallCombat::ApplyMelee(this,Victim,MonsterCombatTuning::AttackDistance(AttackRange),AttackDamage,.55f))
    {bAttackConsumed=true;return;}
    const FVector Aim=VillageDefenseCombat::Aim(Victim,GetActorLocation());
    const FVector Offset = Aim - GetActorLocation();
    float EffectiveReach = MonsterCombatTuning::AttackDistance(AttackRange);
    float EnvelopeGap = Offset.Size2D();
    if (const auto* ContactSub = GetWorld() ? GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr)
    {
        EffectiveReach = ContactSub->ComputeEnvelopeAwareHitReach(this, Victim, EffectiveReach, 85.f);
        EnvelopeGap = ContactSub->ComputeEnvelopeSurfaceGap(this, Victim);
    }
    if (Offset.Size2D() > EffectiveReach || FMath::Abs(Offset.Z) > 90.f ||
        (EnvelopeGap > 45.f && FVector::DotProduct(GetActorForwardVector(),Offset.GetSafeNormal2D()) < .55f) || !CanSee(Victim)) return;
    bAttackConsumed = true;
    ApplyMeleeDamage(Victim);
    ++SuccessfulHits;
    UE_LOG(LogTemp, Display, TEXT("NURSE_MELEE time=%.3f hit=%d"),StateTime,SuccessfulHits);
}

float ANurseZombie::ApplyMeleeDamage(APawn* Victim)
{
    return UGameplayStatics::ApplyDamage(Victim,AttackDamage,GetController(),this,UEnemyMeleeDamage::StaticClass());
}

void ANurseZombie::UpdateClothSimulationBudget(bool bForce)
{
    const bool bIsDedicated = (GetNetMode() == NM_DedicatedServer)
        || IsRunningDedicatedServer()
        || (GetWorld() && GetWorld()->GetGameInstance() && GetWorld()->GetGameInstance()->IsDedicatedServerInstance());
    USkeletalMeshComponent* MeshComp = GetMesh();
    if (bIsDedicated || !MeshComp)
    {
        return;
    }
    USkeletalMesh* SK = MeshComp->GetSkeletalMeshAsset();
    if (!SK || SK->GetMeshClothingAssets().IsEmpty())
    {
        return;
    }
    UWorld* World = GetWorld();
    if (!World)
    {
        return;
    }
    const float Now = static_cast<float>(World->GetTimeSeconds());
    if (!bForce && Now < NextClothCheckAt)
    {
        return;
    }
    NextClothCheckAt = Now + 0.45f;

    const float EnableDist = CVarNurseClothEnableDistCm.GetValueOnGameThread();
    bool bWantCloth = (State != ENurseState::Dead);
    if (bWantCloth && EnableDist > 0.f)
    {
        const APlayerController* PC = World->GetFirstPlayerController();
        const bool bHasView = (PC != nullptr);
        const FVector ViewLoc = (PC && PC->PlayerCameraManager)
            ? PC->PlayerCameraManager->GetCameraLocation()
            : (PC && PC->GetPawn() ? PC->GetPawn()->GetActorLocation() : FVector::ZeroVector);
        const float Cutoff = (bClothActorsCreated && !bClothSuspended) ? (EnableDist + 500.f) : EnableDist;
        const double DistSq = bHasView ? FVector::DistSquared(GetActorLocation(), ViewLoc) : TNumericLimits<double>::Max();
        const bool bInRange = bHasView && (DistSq <= FMath::Square(static_cast<double>(Cutoff)));
        const bool bRendered = MeshComp->WasRecentlyRendered((!bClothActorsCreated || bClothSuspended) ? 0.5f : 1.5f);
        bWantCloth = bInRange && bRendered;
    }

    if (bWantCloth)
    {
        if (!bClothActorsCreated)
        {
            MeshComp->bDisableClothSimulation = false;
            MeshComp->RecreateClothingActors();
            bClothActorsCreated = true;
            bClothSuspended = false;
        }
        else if (bClothSuspended)
        {
            MeshComp->ResumeClothingSimulation();
            MeshComp->ForceClothNextUpdateTeleportAndReset();
            bClothSuspended = false;
        }
    }
    else if (bClothActorsCreated && !bClothSuspended)
    {
        MeshComp->SuspendClothingSimulation();
        bClothSuspended = true;
    }
}

void ANurseZombie::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    UpdateClothSimulationBudget(false);
    // Shamble steps: single-voice stride-driven on real grounded velocity (zero self-overlap / zero heap churn).
    const bool bIsDedicatedTick = (GetNetMode()==NM_DedicatedServer)
        || IsRunningDedicatedServer()
        || (GetWorld() && GetWorld()->GetGameInstance() && GetWorld()->GetGameInstance()->IsDedicatedServerInstance());
    const float Speed2D = GetVelocity().Size2D();
    const bool bGroundedMove = GetCharacterMovement() && GetCharacterMovement()->IsMovingOnGround() && Speed2D > 25.f;
    if(!bIsDedicatedTick && State==ENurseState::Chase && bGroundedMove && StepSoundVolume > KINDA_SMALL_NUMBER)
    {
        AudioStepClock += DeltaSeconds;
        const float StrideInterval = FMath::Clamp(StepStrideDistanceCM / Speed2D, MinStepIntervalSeconds, 0.95f);
        if(AudioStepClock >= StrideInterval)
        {
            AudioStepClock = 0.f;
            if(USoundBase* Step = (bAudioStepAlt = !bAudioStepAlt) ? StepSoundA : StepSoundB)
            {
                if(StepVoice)
                {
                    if(StepVoice->IsPlaying()) StepVoice->Stop();
                    StepVoice->SetSound(Step);
                    StepVoice->SetVolumeMultiplier(StepSoundVolume);
                    StepVoice->SetPitchMultiplier(FMath::FRandRange(StepPitchMin, StepPitchMax));
                    StepVoice->AttenuationOverrides.FalloffDistance = StepFalloffDistanceCM;
                    StepVoice->Play(0.f);
                }
                else
                {
                    UGameplayStatics::PlaySoundAtLocation(this, Step, GetActorLocation()-FVector(0,0,80),
                        StepSoundVolume, FMath::FRandRange(StepPitchMin, StepPitchMax), 0.f, OneShotAttenuation(StepFalloffDistanceCM));
                }
            }
        }
    }
    else AudioStepClock = 0.f;
    if(!HasAuthority())
    {
        const auto* GS=GetWorld()->GetGameState();const double Now=GS?GS->GetServerWorldTimeSeconds():GetWorld()->GetTimeSeconds();
        StateTime=FMath::Max(0.,Now-NetworkStateStarted);
        if(Knockdown&&Knockdown->IsControlling())return;
        if(State==ENurseState::Attack)SetAttackAnimationTime(FMath::Min(StateTime,GetAttackDuration()));
        else if(State==ENurseState::Chase)SetWalkAnimationRate(FMath::Clamp(GetVelocity().Size2D()/26.f,.15f,3.5f));
        return;
    }
    if (State == ENurseState::Dead || (Knockdown && Knockdown->IsControlling())) return;
    const float Previous = StateTime;
    StateTime += DeltaSeconds;
    Cooldown = FMath::Max(0.f,Cooldown-DeltaSeconds);
    if (State == ENurseState::Stagger)
    {
        if (StateTime >= StaggerSeconds) Combat->FinishReaction();
        return;
    }
    if (State == ENurseState::Attack)
    {
        SetAttackAnimationTime(FMath::Min(StateTime,GetAttackDuration()));
        ProcessAttackContact(Previous, StateTime);
        // ApplyDamage can synchronously parry/kill us. The interrupted attack
        // must not write recovery state after that callback returns.
        if (State != ENurseState::Attack) return;
        if (StateTime >= GetAttackDuration())
        {
            Cooldown = RecoveryTime;
            State=ENurseState::Recovery;StateTime=0;
        }
        return;
    }
    if(State==ENurseState::Chase)SetWalkAnimationRate(FMath::Clamp(GetVelocity().Size2D()/26.f,.15f,3.5f));
}

void ANurseZombie::InterruptAttack(float Seconds)
{
    if (!HasAuthority() || State == ENurseState::Dead) return;
    if (Knockdown && Knockdown->IsControlling()) { Knockdown->ExtendControl(Seconds); return; }
    if (State==ENurseState::Stagger) Seconds=FMath::Max(Seconds,StaggerSeconds-StateTime);
    bAttackConsumed = true;
    StaggerSeconds = FMath::Max(.01f,Seconds);
    Cooldown = FMath::Max(Cooldown,.6f);
    SetState(ENurseState::Stagger);
    Combat->BeginReaction(StaggerSeconds);
}

void ANurseZombie::CancelAttackForLocomotion()
{
    if (!HasAuthority() || (State != ENurseState::Attack && State != ENurseState::Recovery)) return;
    bAttackConsumed = true;
    SetState(ENurseState::Chase);
}

float ANurseZombie::TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer)
{
    if (!HasAuthority() || State == ENurseState::Dead || Damage <= 0.f) return 0.f;
    const bool bExecute=UDevelopmentTuningSubsystem::ShouldOneHitKill(this, EventInstigator, Causer);
    if(bExecute)Damage=Health;
    else Damage=CombatFormulaRuntime::MitigateMonster(this,Damage,Event.DamageTypeClass?Event.DamageTypeClass->GetDefaultObject<UDamageType>():nullptr,Causer);
    if(Damage<=0)return 0.f;
    // Deduct already mitigated damage once, before the humanoid reaction & HP pipeline.
    float WardAbsorption=0.f;
    if(!bExecute)
        if(auto* Priest=Cast<ADarkHighPriestBoss>(this))
        {
            WardAbsorption=Priest->AbsorbMitigated(Damage,Event,EventInstigator,Causer);
            Damage-=WardAbsorption;
            if(WardAbsorption>0.f)
            {
                APawn* Source=MonsterTargeting::DamageSourcePawn(EventInstigator,Causer);
                Combat->Threat.Record(this,Source,WardAbsorption);
                if(Damage<=0.f)
                {
                    if(auto* AI=Cast<AMonsterAIController>(GetController()))AI->RememberDamage(Source);
                    return WardAbsorption;
                }
            }
        }
    const float Before = Health;
    Health = FMath::Max(0.f, Health - Damage);
    const float Applied = Before - Health;
    Super::TakeDamage(Applied,Event,EventInstigator,Causer);
    if (Health > 0.f) Combat->ReceiveHit(Applied,MonsterTargeting::DamageSourcePawn(EventInstigator,Causer),
        MonsterToughness::FormOf(Event.DamageTypeClass));
    else
    {
        SetState(ENurseState::Dead);
        if(auto* AI=Cast<AMonsterAIController>(GetController()))AI->UpdateKnowledge();
        bAttackConsumed = true;
        Target.Reset();
        GetCharacterMovement()->DisableMovement();
        GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        if(auto* ContactSub=GetWorld()?GetWorld()->GetSubsystem<UEntityContactSubsystem>():nullptr)ContactSub->UnregisterEntity(this);
        if (!Knockdown || !Knockdown->OnDeath()) StartDeathPresentation();
        SetLifeSpan(CorpseSeconds);
        UE_LOG(LogTemp, Display, TEXT("NURSE_KILLED %s"),*GetName());
        ColdSteelSkills::NotifyKillByOwner(GetGameInstance(),EventInstigator,this);
        ColdSteelSkills::AwardKillByOwner(GetGameInstance(),EventInstigator,this,ExperienceReward);
        if(ActorHasTag(TEXT("HillsNightRaider")))
            if(auto* Raid=GetWorld()->GetSubsystem<UHillsNightRaidSubsystem>())Raid->Checkpoint();
    }
    const FName Bone = Event.IsOfType(FPointDamageEvent::ClassID)
        ? static_cast<const FPointDamageEvent&>(Event).HitInfo.BoneName : NAME_None;
    // Per-bullet damage reporting belongs to Verbose; the default stream stays
    // readable while an automatic rifle is firing.
    UE_LOG(LogTemp, Verbose, TEXT("MONSTER_DAMAGE target=%s requested=%.2f applied=%.2f health=%.2f->%.2f/%.2f dead=%d bone=%s causer=%s"),
        *GetName(), Damage, Applied, Before, Health, MaxHealth, State == ENurseState::Dead, *Bone.ToString(), *GetNameSafe(Causer));
    return Applied+WardAbsorption;
}

void ANurseZombie::StartDeathPresentation()
{
    UpdateClothSimulationBudget(true);
    if (Knockdown) { Knockdown->StartDeath(); return; }
    GetMesh()->SetCollisionProfileName(TEXT("Ragdoll"));
    GetMesh()->SetCollisionResponseToChannel(ECC_Pawn,ECR_Ignore);
    GetMesh()->SetSimulatePhysics(true);
    GetMesh()->WakeAllRigidBodies();
    GetMesh()->AddImpulse(-GetActorForwardVector()*110.f,TEXT("pelvis"),true);
}

bool ANurseZombie::PrepareInPlaceAnimation(UAnimSequence* Clip)
{
#if WITH_EDITOR
    if (!Clip || !Clip->GetPathName().StartsWith(TEXT("/Game/Monsters/NurseZombie/")) || !Clip->GetSkeleton()) return false;
    const FName Root = Clip->GetSkeleton()->GetReferenceSkeleton().GetBoneName(0);
    TArray<FTransform> Keys;
    Clip->GetDataModel()->GetBoneTrackTransforms(Root, Keys);
    if (Keys.Num()<2) return false;
    const FVector Drift = (Keys.Last().GetTranslation()-Keys[0].GetTranslation())*FVector(1,1,0);
    TArray<FVector> Positions,Scales;
    TArray<FQuat> Rotations;
    for (int32 Index=0;Index<Keys.Num();++Index)
    {
        Positions.Add(Keys[Index].GetTranslation()-Drift*(double(Index)/(Keys.Num()-1)));
        Rotations.Add(Keys[Index].GetRotation());
        Scales.Add(Keys[Index].GetScale3D());
    }
    const bool OK=Clip->GetController().SetBoneTrackKeys(Root,Positions,Rotations,Scales,false);
    UE_LOG(LogTemp,Display,TEXT("NURSE_INPLACE root=%s drift=%s frames=%d success=%d"),*Root.ToString(),*Drift.ToString(),Keys.Num(),OK);
    return OK;
#else
    return false;
#endif
}

bool ANurseZombie::FindTestSpawn(UObject* WorldContextObject,FVector Origin,FRotator Facing,float PreferredDistance,float Side,FVector& Location)
{
    UWorld* World=GEngine->GetWorldFromContextObject(WorldContextObject,EGetWorldErrorMode::ReturnNull);
    if (!World) return false;
    FCollisionQueryParams Params(SCENE_QUERY_STAT(NursePlacement),false);
    for (TActorIterator<ANurseZombie> It(World);It;++It) Params.AddIgnoredActor(*It);
    for (float Distance : {PreferredDistance,350.f,250.f,450.f})
        for (float Yaw : {0.f,30.f,-30.f,60.f,-60.f,90.f,-90.f,180.f})
        {
            const FRotator Rotation(0,Facing.Yaw+Yaw,0);
            const FVector Near=Origin+Rotation.Vector()*Distance+FRotationMatrix(Rotation).GetUnitAxis(EAxis::Y)*Side;
            FHitResult Ground,Wall;
            if (!World->LineTraceSingleByChannel(Ground,Near+FVector(0,0,250),Near-FVector(0,0,600),ECC_Pawn,Params) || Ground.ImpactNormal.Z<.72f) continue;
            const FVector Candidate=Ground.ImpactPoint+FVector(0,0,96.f);
            if (FMath::Abs(Candidate.Z-Origin.Z)>75.f) continue;
            if (World->OverlapBlockingTestByChannel(Candidate,FQuat::Identity,ECC_Pawn,FCollisionShape::MakeCapsule(36.f,92.f),Params)) continue;
            if (World->LineTraceSingleByChannel(Wall,Origin+FVector(0,0,35),Candidate+FVector(0,0,35),ECC_Visibility,Params)) continue;
            // Swept capsule across the clearing avoids placement behind a low wall that sight rays clear.
            if (World->SweepSingleByChannel(Wall,Origin+FVector(0,0,15),Candidate+FVector(0,0,15),FQuat::Identity,ECC_Pawn,FCollisionShape::MakeCapsule(34.f,75.f),Params)) continue;
            Location=Candidate;
            return true;
        }
    return false;
}

