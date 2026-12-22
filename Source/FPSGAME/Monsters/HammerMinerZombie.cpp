#include "HammerMinerZombie.h"
#include "FatZombieAnimInstance.h"
#include "MonsterCombatTuning.h"
#include "MonsterTargeting.h"
#include "SecurityHatComponent.h"
#include "../Movement/EntityBodyContact.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "Animation/AnimSequence.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"

AHammerMinerZombie::AHammerMinerZombie(const FObjectInitializer& ObjectInitializer) : Super(ObjectInitializer)
{
    Tags.Remove(TEXT("MinerZombie"));
    Tags.Add(TEXT("HammerMinerZombie"));

    // Lv4 Normal close-quarters flanking brawler: shorter reach, faster step, crisp light-light-heavy cadence.
    Level = 4;
    Rank = EMonsterRank::Normal;
    MaxHealth = Health = 180.f;
    AttackDamage = 14.f;
    BaseAttackDamage = 14.f;
    WalkSpeed = 255.f;
    BaseWalkSpeed = 255.f;
    AnimationWalkSpeed = 135.f;
    AggroRadius = 1800.f;
    LeashRadius = 3600.f;
    // 158 * 1.5 = 237 cm (trigger 227 cm), +22 cm grace = 259 cm (-56 cm vs Pickaxe, -28.5 cm vs LanternMiner).
    AttackRange = 158.f;
    MeleeReachGraceCM = 22.f;
    ContactTime = LightContactTime;
    ContactEnd = LightContactEnd;
    SwingSoundTime = LightSwingSoundTime;
    RecoveryTime = LightRecoveryTime;
    MeleeKnockbackSpeed = LightKnockbackSpeed;
    MeleeKnockbackLift = LightKnockbackLift;
    PrimaryWeaponForwardTiltDeg = 50.f;
    ExperienceReward = 255;

    // Distinct flanking arc & nimble close-in turning so Hammer Miners fan around Pickaxe Miners!
    ArcPathing.ArcStrength = 0.42f;
    GetCharacterMovement()->RotationRate = FRotator(0.f, 520.f, 0.f);
    AttackSound = nullptr;
}

void AHammerMinerZombie::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
    AMinerZombie::GatherSharedBasePaths(Out, bIncludeVisuals);
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Idle.A_MinerZombie_Idle")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Idle_B.A_MinerZombie_Idle_B")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Idle_C.A_MinerZombie_Idle_C")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Walk.A_MinerZombie_Walk")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Walk_B.A_MinerZombie_Walk_B")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Walk_C.A_MinerZombie_Walk_C")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Emerge.A_MinerZombie_Emerge")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_HammerMiner_Attack.A_HammerMiner_Attack")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_HammerMiner_Attack_B.A_HammerMiner_Attack_B")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Animations/A_HammerMiner_Attack_C.A_HammerMiner_Attack_C")));
    if (bIncludeVisuals)
    {
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Props/SM_MinerShortHammer.SM_MinerShortHammer")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Body.M_MinerZombie_Body")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Head.M_MinerZombie_Head")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Hand.M_MinerZombie_Hand")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Audio/S_MinerZombie_Walk.S_MinerZombie_Walk")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_Slam.S_LanternMiner_Slam")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Audio/S_MinerZombie_Death.S_MinerZombie_Death")));
    }
}

void AHammerMinerZombie::EnsureAssetsLoaded()
{
    if (bMinerAssetsLoaded || HasAnyFlags(RF_ClassDefaultObject)) return;
    bMinerAssetsLoaded = true;

    EnsureCommonMinerAudioAndAI();
    EnsureMinerSharedBodyAndBaseClips();

    auto AddIfValid = [](TArray<TObjectPtr<UAnimSequence>>& Pool, UAnimSequence* Seq) { if (Seq) Pool.AddUnique(Seq); };
    if (!IdleClip)
    {
        UAnimSequence* Idle = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Idle.A_MinerZombie_Idle"));
        UAnimSequence* IdleB = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Idle_B.A_MinerZombie_Idle_B"));
        UAnimSequence* IdleC = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Idle_C.A_MinerZombie_Idle_C"));
        IdleClip = Idle;
        IdleVariants.Reset();
        AddIfValid(IdleVariants, Idle); AddIfValid(IdleVariants, IdleB); AddIfValid(IdleVariants, IdleC);
    }
    if (!WalkClip)
    {
        UAnimSequence* Walk = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Walk.A_MinerZombie_Walk"));
        UAnimSequence* WalkB = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Walk_B.A_MinerZombie_Walk_B"));
        UAnimSequence* WalkC = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Walk_C.A_MinerZombie_Walk_C"));
        WalkClip = Walk;
        WalkVariants.Reset();
        AddIfValid(WalkVariants, Walk); AddIfValid(WalkVariants, WalkB); AddIfValid(WalkVariants, WalkC);
    }
    if (!EmergeClip)
    {
        EmergeClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Emerge.A_MinerZombie_Emerge"));
    }

    // Bespoke 60fps short-hammer attacks: Light (Overhead + Diagonal Hook) and Heavy 3rd-hit (Crushing Slam).
    if (LightAttackVariants.IsEmpty())
    {
        UAnimSequence* LightA = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_HammerMiner_Attack.A_HammerMiner_Attack"));
        UAnimSequence* LightB = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_HammerMiner_Attack_B.A_HammerMiner_Attack_B"));
        AddIfValid(LightAttackVariants, LightA);
        AddIfValid(LightAttackVariants, LightB);
    }
    if (!HeavyAttackClip)
    {
        HeavyAttackClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/MineZombies/Animations/A_HammerMiner_Attack_C.A_HammerMiner_Attack_C"));
    }
    if (!AttackClip)
    {
        AttackClip = !LightAttackVariants.IsEmpty() ? LightAttackVariants[0].Get() : HeavyAttackClip.Get();
    }
    AttackVariants.Reset();
    for (const auto& LightClip : LightAttackVariants) AddIfValid(AttackVariants, LightClip.Get());
    AddIfValid(AttackVariants, HeavyAttackClip.Get());

    if (GetNetMode() != NM_DedicatedServer)
    {
        if (PrimaryWeaponMesh && !PrimaryWeaponMesh->GetStaticMesh())
        {
            if (UStaticMesh* HammerMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Monsters/MineZombies/Props/SM_MinerShortHammer.SM_MinerShortHammer")))
            {
                PrimaryWeaponMesh->SetStaticMesh(HammerMesh);
            }
        }
        if (!MinerBodyMaterial)
            MinerBodyMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Body.M_MinerZombie_Body"));
        if (!MinerHeadMaterial)
            MinerHeadMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Head.M_MinerZombie_Head"));
        if (!MinerHandMaterial)
            MinerHandMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Hand.M_MinerZombie_Hand"));
        if (!SwingAttackSound)
            SwingAttackSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_Slam.S_LanternMiner_Slam"));
        if (!NurseDeathSound)
            NurseDeathSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/MineZombies/Audio/S_MinerZombie_Death.S_MinerZombie_Death"));
        if (!StepSoundA)
        {
            if (USoundBase* Step = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/MineZombies/Audio/S_MinerZombie_Walk.S_MinerZombie_Walk")))
            {
                StepSoundA = Step;
                StepSoundB = Step;
            }
        }
    }

    AlignVisual();
    AttachEquipment();
}

void AHammerMinerZombie::BeginPlay()
{
    // Capture unboosted base stats BEFORE Super::BeginPlay() so late-joining clients whose SecurityHatComponent
    // fires OnRep_Dropped() during Super::BeginPlay() never pollute BaseWalkSpeed with the boosted speed!
    BaseWalkSpeed = WalkSpeed;
    BaseAttackDamage = AttackDamage;
    bBaseStatsCaptured = true;

    Super::BeginPlay();

    // Ensure late-joiners reflect already-dropped helmet frenzy & in-flight attack swing cue cleanly.
    if (MinerHelmet && MinerHelmet->IsDropped() && !bHelmetLostFrenzyApplied)
        OnHelmetDetachedStateChanged(true);
    if (!HasAuthority() && SwingCue.Serial != 0)
        OnRep_SwingCue();
}

void AHammerMinerZombie::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AHammerMinerZombie, SwingCue);
}

void AHammerMinerZombie::OnHelmetDetachedStateChanged(bool bDetached)
{
    Super::OnHelmetDetachedStateChanged(bDetached);
    if (bDetached && !bHelmetLostFrenzyApplied && State != ENurseState::Dead)
    {
        bHelmetLostFrenzyApplied = true;
        const float Mul = FMath::Max(1.f, HelmetLostSpeedMultiplier);
        WalkSpeed = (bBaseStatsCaptured ? BaseWalkSpeed : WalkSpeed) * Mul;
        if (UCharacterMovementComponent* Move = GetCharacterMovement())
        {
            Move->MaxWalkSpeed *= Mul;
        }
    }
}

float AHammerMinerZombie::MinerCombatStoppingRange() const
{
    if (APawn* TargetPawn = CombatTarget(); IsValid(TargetPawn) && !HasMeleeSight(TargetPawn))
        return 60.f;
    const float BaseDist = MonsterCombatTuning::AttackDistance(AttackRange);
    // Aggressive brawler spacing: press even tighter between swings so player cannot passively backpedal out of reach.
    return AttackCooldownReady() ? FMath::Max(60.f, BaseDist - 25.f) : FMath::Max(60.f, BaseDist - 95.f);
}

void AHammerMinerZombie::ApplySwingProfile(bool bHeavy, uint8 VariantIndex)
{
    bCurrentSwingHeavy = bHeavy;
    ActiveLungeAppliedCM = 0.f;

    const float BaseDmg = bBaseStatsCaptured ? BaseAttackDamage : AttackDamage;
    AttackDamage = bHeavy ? FMath::Max(1.f, FMath::RoundToFloat(BaseDmg * HeavySwingDamageMultiplier)) : BaseDmg;
    ContactTime = bHeavy ? HeavyContactTime : LightContactTime;
    ContactEnd = bHeavy ? HeavyContactEnd : LightContactEnd;
    SwingSoundTime = bHeavy ? HeavySwingSoundTime : LightSwingSoundTime;
    RecoveryTime = bHeavy ? HeavyRecoveryTime : LightRecoveryTime;
    MeleeKnockbackSpeed = bHeavy ? HeavyKnockbackSpeed : LightKnockbackSpeed;
    MeleeKnockbackLift = bHeavy ? HeavyKnockbackLift : LightKnockbackLift;

    if (bHeavy)
    {
        ActiveSwingPitchMin = 0.82f;
        ActiveSwingPitchMax = 0.88f;
        ActiveSwingVolume = 1.18f;
        AttackClip = HeavyAttackClip ? HeavyAttackClip.Get()
            : (!LightAttackVariants.IsEmpty() ? LightAttackVariants[0].Get() : AttackClip.Get());
    }
    else
    {
        ActiveSwingPitchMin = 1.06f;
        ActiveSwingPitchMax = 1.14f;
        ActiveSwingVolume = 0.96f;
        AttackClip = (LightAttackVariants.IsValidIndex(VariantIndex) && LightAttackVariants[VariantIndex])
            ? LightAttackVariants[VariantIndex].Get()
            : (!LightAttackVariants.IsEmpty() ? LightAttackVariants[0].Get() : HeavyAttackClip.Get());
    }
}

bool AHammerMinerZombie::PrepareAttack(APawn* Victim)
{
    if (!HasAuthority() || !CanMinerAttackTarget(Victim)) return false;

    const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
    if (LastAttackStartWorldTime > 0.0 && (Now - LastAttackStartWorldTime) > double(ComboResetSeconds))
    {
        ConsecutiveSwingCount = 0;
    }
    LastAttackStartWorldTime = Now;

    ++ConsecutiveSwingCount;
    const int32 Stride = FMath::Max(1, HeavyComboStride);
    const bool bDoHeavy = (ConsecutiveSwingCount >= Stride) && (HeavyAttackClip != nullptr);
    if (bDoHeavy)
    {
        ConsecutiveSwingCount = 0;
    }

    uint8 VarIdx = 0;
    if (!bDoHeavy && LightAttackVariants.Num() > 1)
    {
        // Alternate crisp Overhead <-> Diagonal Hook cleanly so consecutive light strikes always look dynamic!
        VarIdx = (LastLightVariantIndex < uint8(LightAttackVariants.Num()))
            ? static_cast<uint8>((LastLightVariantIndex + 1) % LightAttackVariants.Num())
            : static_cast<uint8>(FMath::RandRange(0, LightAttackVariants.Num() - 1));
        LastLightVariantIndex = VarIdx;
    }

    ApplySwingProfile(bDoHeavy, VarIdx);

    SwingCue.Serial = static_cast<uint8>(SwingCue.Serial + 1);
    if (SwingCue.Serial == 0) SwingCue.Serial = 1;
    SwingCue.VariantIndex = VarIdx;
    SwingCue.bHeavy = bDoHeavy;
    HandledSwingSerial = SwingCue.Serial;
    ForceNetUpdate();
    return true;
}

void AHammerMinerZombie::OnRep_SwingCue()
{
    if (HasAuthority() || SwingCue.Serial == HandledSwingSerial) return;
    HandledSwingSerial = SwingCue.Serial;
    const float PrevAttackTime = ActiveAttackTime;
    const bool bAlreadyPlayedSfx = bSwingSoundPlayed;
    ApplySwingProfile(SwingCue.bHeavy, SwingCue.VariantIndex);
    // Parent OnRep_State(Attack) can arrive before child OnRep_SwingCue(): swap clip in-place without
    // losing current combat time or double-playing the swing whoosh on high-RTT clients!
    if (State == ENurseState::Attack && AttackClip)
    {
        bSwingSoundPlayed = bAlreadyPlayedSfx;
        if (auto* Animation = GetBlendedAnimation())
        {
            Animation->TransitionTo(AttackClip, false, true, AnimationBlendSeconds);
            if (PrevAttackTime > 0.f)
                Animation->SetCombatTime(FMath::Min(PrevAttackTime, AttackClip->GetPlayLength()));
        }
    }
}

void AHammerMinerZombie::StartStateAnimation(UAnimSequence* Clip, bool bLoop)
{
    if (State != ENurseState::Attack)
    {
        if (bBaseStatsCaptured)
            AttackDamage = BaseAttackDamage;
        if (State == ENurseState::Stagger || State == ENurseState::Dead)
        {
            // Player parry, toughness break, or death resets the 3-hit combo cleanly!
            ConsecutiveSwingCount = 0;
            bCurrentSwingHeavy = false;
        }
    }
    if (State == ENurseState::Attack)
    {
        ActiveLungeAppliedCM = 0.f;
        // Bypass AMinerZombie's random AttackVariants pick so replicated Light/Heavy cue always stays 1:1 synced!
        bMinerMeleeConsumed = false;
        bSwingSoundPlayed = false;
        ActiveAttackTime = 0.f;
        UAnimSequence* Chosen = AttackClip ? AttackClip.Get() : Clip;
        if (auto* Animation = GetBlendedAnimation(); Animation && Chosen)
        {
            Animation->TransitionTo(Chosen, false, true, AnimationBlendSeconds);
        }
        return;
    }
    Super::StartStateAnimation(Clip, bLoop);
}

void AHammerMinerZombie::SetAttackAnimationTime(float Seconds)
{
    // Play pitch-differentiated hammer whoosh/slam audio before Super so Super does not duplicate!
    if (State == ENurseState::Attack && !bSwingSoundPlayed && Seconds >= SwingSoundTime)
    {
        bSwingSoundPlayed = true;
        if (GetNetMode() != NM_DedicatedServer && SwingAttackSound)
        {
            const float Pitch = FMath::FRandRange(ActiveSwingPitchMin, ActiveSwingPitchMax);
            UGameplayStatics::PlaySoundAtLocation(
                this, SwingAttackSound, GetActorLocation() + FVector(0.f, 0.f, 125.f),
                ActiveSwingVolume, Pitch, 0.f, GetCachedSoundAttenuation(1500.f));
        }
    }

    // Crisp authority-side swept forward step-lunge during windup so short-hammer swings close the last ~28-36 cm cleanly!
    if (HasAuthority() && State == ENurseState::Attack && !bMinerMeleeConsumed &&
        Seconds > StrikeLungeStartTime && StrikeLungeEndTime > StrikeLungeStartTime)
    {
        const float TotalLunge = bCurrentSwingHeavy ? HeavyLungeDistanceCM : LightLungeDistanceCM;
        const float Alpha = FMath::Clamp((Seconds - StrikeLungeStartTime) / (StrikeLungeEndTime - StrikeLungeStartTime), 0.f, 1.f);
        const float SmoothAlpha = Alpha * Alpha * (3.f - 2.f * Alpha);
        const float DesiredLunge = TotalLunge * SmoothAlpha;
        const float StepDelta = DesiredLunge - ActiveLungeAppliedCM;
        if (StepDelta > 0.25f)
        {
            APawn* Victim = CombatTarget();
            bool bHasRoom = true;
            FVector StepDir = GetActorForwardVector().GetSafeNormal2D();
            if (IsValid(Victim))
            {
                const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
                const FVector ToVictim = Aim - GetActorLocation();
                const float Dist2D = ToVictim.Size2D();
                bHasRoom = (Dist2D > 105.f);
                if (Dist2D > 16.f) StepDir = ToVictim.GetSafeNormal2D();
            }
            if (bHasRoom && !StepDir.IsNearlyZero())
            {
                float ClampedStep = StepDelta;
                if (IsValid(Victim) && GetWorld())
                {
                    if (const auto* ContactSub = GetWorld()->GetSubsystem<UEntityContactSubsystem>())
                    {
                        ClampedStep = ContactSub->ClampMeleeLungeDelta(this, Victim, StepDir, StepDelta, 14.f);
                    }
                }
                if (ClampedStep > 0.1f)
                {
                    FHitResult SweepHit;
                    AddActorWorldOffset(StepDir * ClampedStep, true, &SweepHit);
                }
            }
            ActiveLungeAppliedCM = DesiredLunge;
        }
    }

    Super::SetAttackAnimationTime(Seconds);
}

void AHammerMinerZombie::StartHitPresentation(UAnimSequence* Clip, float Duration)
{
    ActiveLungeAppliedCM = 0.f;
    Super::StartHitPresentation(Clip, Duration);
}
