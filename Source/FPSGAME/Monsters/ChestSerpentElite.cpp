#include "ChestSerpentElite.h"
#include "MonsterMeleeFootwork.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Weapons/Throwables/ThrowableTypes.h"
#include "Engine/StaticMesh.h"
#include "NiagaraSystem.h"
#include "MonsterAIController.h"
#include "FatZombieAnimInstance.h"
#include "FPSCombatHealthComponent.h"
#include "HumanoidKnockdownComponent.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterCombatTuning.h"
#include "../Movement/EntityBodyContact.h"
#include "MonsterTargeting.h"
#include "SecurityHatComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/FPSIceWall.h"
#include "../Skills/IceWallCombat.h"
#include "../Skills/MagicOcclusion.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "Animation/AnimSequence.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace ChestSerpentAssets
{
constexpr TCHAR RevealPath[] = TEXT("/Game/Monsters/MineZombies/ChestSerpent/Animations/A_ChestSerpent_Reveal.A_ChestSerpent_Reveal");
constexpr TCHAR RevealSmokePath[] = TEXT("/Game/Weapons/GunplayFX/NS_FPS_MuzzleSmokeShotV15.NS_FPS_MuzzleSmokeShotV15");
constexpr TCHAR ClosedPath[] = TEXT("/Game/Monsters/MineZombies/ChestSerpent/Meshes/SM_ChestSerpent_Disguise.SM_ChestSerpent_Disguise");
constexpr TCHAR GoldBeaconPillarPath[] = TEXT("/Game/Dungeons/UniversalEvents/VFX/SM_DungeonEvent_GoldPillar.SM_DungeonEvent_GoldPillar");
constexpr TCHAR SlamPath[] = TEXT("/Game/Monsters/MineZombies/ChestSerpent/Animations/A_ChestSerpent_GroundSlam.A_ChestSerpent_GroundSlam");
constexpr TCHAR SealPath[] = TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_GuardHit.S_SupportBeam_GuardHit");
constexpr TCHAR SwingPath[] = TEXT("/Game/Monsters/IncineratorBossM66/NetworkAudioV19/S_M66_SweepSwing_V19.S_M66_SweepSwing_V19");
constexpr TCHAR ImpactPath[] = TEXT("/Game/Monsters/ChainWatcher/Audio/SW_ChainWatcher_GroundSlam_Impact.SW_ChainWatcher_GroundSlam_Impact");
constexpr TCHAR MeshPath[]          = TEXT("/Game/Monsters/MineZombies/ChestSerpent/Meshes/SK_ChestSerpent.SK_ChestSerpent");
constexpr TCHAR IdleAnimPath[]      = TEXT("/Game/Monsters/MineZombies/ChestSerpent/Animations/A_ChestSerpent_Idle.A_ChestSerpent_Idle");
constexpr TCHAR SlitherAnimPath[]   = TEXT("/Game/Monsters/MineZombies/ChestSerpent/Animations/A_ChestSerpent_Slither.A_ChestSerpent_Slither");
constexpr TCHAR JawBiteAnimPath[]   = TEXT("/Game/Monsters/MineZombies/ChestSerpent/Animations/A_ChestSerpent_JawBite.A_ChestSerpent_JawBite");
constexpr TCHAR LungeBiteAnimPath[] = TEXT("/Game/Monsters/MineZombies/ChestSerpent/Animations/A_ChestSerpent_LungeBite.A_ChestSerpent_LungeBite");
constexpr TCHAR TailSweepAnimPath[] = TEXT("/Game/Monsters/MineZombies/ChestSerpent/Animations/A_ChestSerpent_TailSweep.A_ChestSerpent_TailSweep");
constexpr TCHAR HitAnimPath[]       = TEXT("/Game/Monsters/MineZombies/ChestSerpent/Animations/A_ChestSerpent_Hit.A_ChestSerpent_Hit");
constexpr TCHAR StaggerAnimPath[]   = TEXT("/Game/Monsters/MineZombies/ChestSerpent/Animations/A_ChestSerpent_Stagger.A_ChestSerpent_Stagger");
constexpr TCHAR DeathAnimPath[]     = TEXT("/Game/Monsters/MineZombies/ChestSerpent/Animations/A_ChestSerpent_Death.A_ChestSerpent_Death");

// Existing cooked heavy impact & whip audio reused for crisp chest-jaw slam/crunch without extra package bloat
constexpr TCHAR JawSnapAudioPath[]   = TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_FistSlam.S_SupportBeam_FistSlam");
constexpr TCHAR JawCrunchAudioPath[] = TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_Break.S_SupportBeam_Break");
constexpr TCHAR TailWhipAudioPath[]  = TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_Sweep.S_SupportBeam_Sweep");
constexpr TCHAR DeathAudioPath[]     = TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_Death.S_SupportBeam_Death");

constexpr TCHAR MatChestPath[]  = TEXT("/Game/Monsters/MineZombies/ChestSerpent/Materials/M_ChestSerpent_Chest.M_ChestSerpent_Chest");
constexpr TCHAR MatScalePath[]  = TEXT("/Game/Monsters/MineZombies/ChestSerpent/Materials/M_ChestSerpent_Scale.M_ChestSerpent_Scale");
constexpr TCHAR MatOralPath[]   = TEXT("/Game/Monsters/MineZombies/ChestSerpent/Materials/M_ChestSerpent_OralFlesh.M_ChestSerpent_OralFlesh");
constexpr TCHAR MatRootPath[]   = TEXT("/Game/Monsters/MineZombies/ChestSerpent/Materials/M_ChestSerpent_ParasiticRoot.M_ChestSerpent_ParasiticRoot");
} // namespace ChestSerpentAssets

AChestSerpentElite::AChestSerpentElite(const FObjectInitializer& ObjectInitializer) : Super(ObjectInitializer)
{
	// 190 cm tall cobra-raised mimic chest front, 64 cm capsule radius fits dungeon corridors & navmesh cleanly
	GetCapsuleComponent()->InitCapsuleSize(64.f, 88.f);
	BareSkullCapsuleRadius = 64.f;
	BareSkullCapsuleHalfHeight = 88.f;
	if (auto* MonsterMove = Cast<UMonsterCharacterMovementComponent>(GetCharacterMovement()))
	{
		// Lock to HandBrain (62x204) NavProfile so 64 cm capsule never jumps to 125x300 SpiralPillarM14!
		MonsterMove->ConfigureWideBodyStairs(62.f, 204.f);
	}

	Tags.Remove(TEXT("MinerZombie"));
	Tags.Add(TEXT("ChestSerpent"));
	Tags.Add(TEXT("KnockdownImmune"));

	// Lv11 Lord 「宝箱蛇」 stats (HedgeMaze +50%~100% over MineCavern)
	Level = 11;
	Rank = EMonsterRank::Lord;
    DisguiseChest=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("DisguiseChest"));
    DisguiseChest->SetupAttachment(GetCapsuleComponent());
    DisguiseChest->SetCanEverAffectNavigation(false);
    DisguiseChest->SetMobility(EComponentMobility::Movable);
    DisguiseChest->SetCollisionObjectType(ECC_Pawn);
    DisguiseChest->SetCollisionResponseToAllChannels(ECR_Block);
    DisguiseChest->SetCollisionResponseToChannel(ECC_Pawn,ECR_Ignore);
    DisguiseChest->SetCollisionResponseToChannel(ECC_Camera,ECR_Ignore);
    DisguiseChest->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    DisguiseChest->SetGenerateOverlapEvents(false);
    DisguiseChest->SetVisibleInRayTracing(false);
    DisguiseChest->bAffectDistanceFieldLighting = false;
    DisguiseChest->bReceivesDecals = false;
    DisguiseChest->SetCullDistance(5800.f);
    DisguiseChest->SetHiddenInGame(true);
	MaxHealth = Health = 7400.f;
	AttackDamage = 140.f; // V16.4: JawBite 1.20x=168; TailSweep 1.10x=154; LungeBite 1.45x=203; GroundSlam 1.65x=231
	WalkSpeed = 260.f;
	AnimationWalkSpeed = 230.f;
	AggroRadius = 2100.f;
	LeashRadius = 4000.f;
	AttackRange = JawBiteTriggerRange / MonsterCombatTuning::AttackDistanceScale;
	MeleeReachGraceCM = 35.f;
	ContactTime = 0.42f;
	ContactEnd = 0.54f;
	SwingSoundTime = 0.36f;
	RecoveryTime = 0.68f;
	CorpseSeconds = 16.f;
	ExperienceReward = 880;

	// Non-humanoid mimic serpent: no bipedal hard hat, no humanoid ragdoll/knockdown (uses authored collapse clip)
	bHelmetBlocksFirstHeadshot = false;
	bDeathRagdoll = false;
	if (Knockdown) Knockdown->bEnabled = false;
	if (Combat) Combat->DizzyPlayRate = 1.0f;

	GetCharacterMovement()->RotationRate = FRotator(0.f, 400.f, 0.f);
	ArcPathing.ArcStrength = 0.14f;
	AnimationBlendSeconds = 0.14f;

	MinerBodyMaterial = nullptr;
	MinerHeadMaterial = nullptr;
	MinerHandMaterial = nullptr;
	EmergeClip = nullptr;
	AttackSound = nullptr;

	if (GetMesh()) GetMesh()->SetReceivesDecals(false);

	// Disable inherited bipedal miner props & headlamp (zero point/spot lights per ue5-lighting-workflow!)
	if (MinerHelmet)
	{
		MinerHelmet->SetStaticMesh(nullptr);
		MinerHelmet->bEnableHelmetHitbox = false;
		MinerHelmet->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		MinerHelmet->SetVisibility(false);
		MinerHelmet->SetHiddenInGame(true);
	}
	if (HeadlampLight)
	{
		HeadlampLight->SetIntensity(0.f);
		HeadlampLight->SetVisibility(false);
		HeadlampLight->SetComponentTickEnabled(false);
	}
	if (PrimaryWeaponMesh)
	{
		PrimaryWeaponMesh->SetStaticMesh(nullptr);
		PrimaryWeaponMesh->SetVisibility(false);
		PrimaryWeaponMesh->SetHiddenInGame(true);
	}

	IdleVoiceVolume = 0.30f;
	IdleVoicePitchMin = 0.70f;
	IdleVoicePitchMax = 0.80f;
	IdleVoiceFalloffCM = 900.f;
	StepStrideDistanceCM = 140.f;
	StepSoundVolume = 0.18f;
	if (BodyVoice)
	{
		BodyVoice->VolumeMultiplier = IdleVoiceVolume;
		BodyVoice->AttenuationOverrides.FalloffDistance = IdleVoiceFalloffCM;
	}

	ConfigureEquipmentLights();
}

void AChestSerpentElite::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/AI/BP_MonsterAIController.BP_MonsterAIController_C")));
	Out.AddUnique(FSoftObjectPath(ChestSerpentAssets::MeshPath));
    Out.AddUnique(FSoftObjectPath(ChestSerpentAssets::ClosedPath));
    Out.AddUnique(FSoftObjectPath(ChestSerpentAssets::RevealPath));
    if (bIncludeVisuals)
    {
        Out.AddUnique(FSoftObjectPath(ChestSerpentAssets::RevealSmokePath));
        Out.AddUnique(FSoftObjectPath(ChestSerpentAssets::GoldBeaconPillarPath));
    }
    Out.AddUnique(FSoftObjectPath(ChestSerpentAssets::SlamPath));
	Out.AddUnique(FSoftObjectPath(ChestSerpentAssets::IdleAnimPath));
	Out.AddUnique(FSoftObjectPath(ChestSerpentAssets::SlitherAnimPath));
	Out.AddUnique(FSoftObjectPath(ChestSerpentAssets::JawBiteAnimPath));
	Out.AddUnique(FSoftObjectPath(ChestSerpentAssets::LungeBiteAnimPath));
	Out.AddUnique(FSoftObjectPath(ChestSerpentAssets::TailSweepAnimPath));
	Out.AddUnique(FSoftObjectPath(ChestSerpentAssets::HitAnimPath));
	Out.AddUnique(FSoftObjectPath(ChestSerpentAssets::StaggerAnimPath));
	Out.AddUnique(FSoftObjectPath(ChestSerpentAssets::DeathAnimPath));
	if (bIncludeVisuals)
	{
		for (const TCHAR* P : {ChestSerpentAssets::SealPath, ChestSerpentAssets::SwingPath, ChestSerpentAssets::ImpactPath,
            ThrowableAssets::MeshShockRingDisc, ThrowableAssets::MeshSmokePlume, ThrowableAssets::MeshDebrisChunk,
            ThrowableAssets::MatGroundMistRing, ThrowableAssets::MatBillowSmoke, ThrowableAssets::MatDebrisChunk})
            Out.AddUnique(FSoftObjectPath(P));
        Out.AddUnique(FSoftObjectPath(ChestSerpentAssets::MatChestPath));
		Out.AddUnique(FSoftObjectPath(ChestSerpentAssets::MatScalePath));
		Out.AddUnique(FSoftObjectPath(ChestSerpentAssets::MatOralPath));
		Out.AddUnique(FSoftObjectPath(ChestSerpentAssets::MatRootPath));
		Out.AddUnique(FSoftObjectPath(ChestSerpentAssets::JawSnapAudioPath));
		Out.AddUnique(FSoftObjectPath(ChestSerpentAssets::JawCrunchAudioPath));
		Out.AddUnique(FSoftObjectPath(ChestSerpentAssets::TailWhipAudioPath));
		Out.AddUnique(FSoftObjectPath(ChestSerpentAssets::DeathAudioPath));
	}
}

void AChestSerpentElite::EnsureAssetsLoaded()
{
	if (bMinerAssetsLoaded && VisualMesh && IdleClip && WalkClip && JawBiteClip && DeathClip) return;
	EnsureCommonMinerAudioAndAI();

	auto LoadMesh = [](const TCHAR* Path) { return Cast<USkeletalMesh>(FSoftObjectPath(Path).TryLoad()); };
	auto LoadAnim = [](const TCHAR* Path) { return Cast<UAnimSequence>(FSoftObjectPath(Path).TryLoad()); };
	auto LoadSfx  = [](const TCHAR* Path) { return Cast<USoundBase>(FSoftObjectPath(Path).TryLoad()); };

	DisguiseChest->SetStaticMesh(Cast<UStaticMesh>(FSoftObjectPath(ChestSerpentAssets::ClosedPath).TryLoad()));
    GroundSlamClip=LoadAnim(ChestSerpentAssets::SlamPath);
    EmergeClip=LoadAnim(ChestSerpentAssets::RevealPath);
    if (GetNetMode()!=NM_DedicatedServer)
        RevealSmoke=Cast<UNiagaraSystem>(FSoftObjectPath(ChestSerpentAssets::RevealSmokePath).TryLoad());
    VisualMesh      = LoadMesh(ChestSerpentAssets::MeshPath);
	IdleClip        = LoadAnim(ChestSerpentAssets::IdleAnimPath);
	WalkClip        = LoadAnim(ChestSerpentAssets::SlitherAnimPath);
	JawBiteClip     = LoadAnim(ChestSerpentAssets::JawBiteAnimPath);
	LungeBiteClip   = LoadAnim(ChestSerpentAssets::LungeBiteAnimPath);
	TailSweepClip   = LoadAnim(ChestSerpentAssets::TailSweepAnimPath);
	AttackClip      = JawBiteClip;
	HitReactionClip = LoadAnim(ChestSerpentAssets::HitAnimPath);
	StaggerClip     = LoadAnim(ChestSerpentAssets::StaggerAnimPath);
	DeathClip       = LoadAnim(ChestSerpentAssets::DeathAnimPath);

	IdleVariants.Reset();
	WalkVariants.Reset();
	AttackVariants.Reset();
	HitVariants.Reset();
	StaggerVariants.Reset();
	DeathVariants.Reset();
	if (IdleClip) IdleVariants.Add(IdleClip);
	if (WalkClip) WalkVariants.Add(WalkClip);
	if (JawBiteClip) AttackVariants.Add(JawBiteClip);
	if (HitReactionClip) HitVariants.Add(HitReactionClip);
	if (StaggerClip) StaggerVariants.Add(StaggerClip);
	if (DeathClip) DeathVariants.Add(DeathClip);

	if (GetNetMode() != NM_DedicatedServer)
	{
		SlamSealSound=LoadSfx(ChestSerpentAssets::SealPath);
        SlamSwingSound=LoadSfx(ChestSerpentAssets::SwingPath);
        SlamImpactSound=LoadSfx(ChestSerpentAssets::ImpactPath);
        JawSnapSound       = LoadSfx(ChestSerpentAssets::JawSnapAudioPath);
		JawCrunchSound     = LoadSfx(ChestSerpentAssets::JawCrunchAudioPath);
		TailWhipSound      = LoadSfx(ChestSerpentAssets::TailWhipAudioPath);
		DeathCollapseSound = LoadSfx(ChestSerpentAssets::DeathAudioPath);
		SwingAttackSound   = JawSnapSound;
	}

	bMinerAssetsLoaded = (VisualMesh != nullptr);
}

void AChestSerpentElite::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AChestSerpentElite, bRevealed);
	DOREPLIFETIME(AChestSerpentElite, bShowEventBeaconWhileDisguised);
	DOREPLIFETIME(AChestSerpentElite, AttackCue);
}

void AChestSerpentElite::AlignVisual()
{
	// Do NOT call Super::AlignVisual() — SK_ChestSerpent owns 4 dedicated material slots!
	if (!VisualMesh || !GetMesh()) return;
	GetMesh()->SetSkeletalMeshAsset(VisualMesh);
	// Derive exact authored forward vector from ref skeleton (chest_lower -> tongue_01) -> 0.00 deg flush with Actor +X!
	float MeshYaw = -90.f;
	FTransform LowerT, TongueT;
	if (GetMeshRefBoneTransform(VisualMesh, TEXT("chest_lower"), LowerT) &&
		GetMeshRefBoneTransform(VisualMesh, TEXT("tongue_01"), TongueT))
	{
		const FVector RefFwd = (TongueT.GetLocation() - LowerT.GetLocation()).GetSafeNormal2D();
		if (!RefFwd.IsNearlyZero())
		{
			MeshYaw = -RefFwd.Rotation().Yaw;
		}
	}
	GetMesh()->SetRelativeRotation(FRotator(0.f, MeshYaw, 0.f));
	const FBoxSphereBounds Bounds = VisualMesh->GetBounds();
	const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight() : 88.f;
	GetMesh()->SetRelativeLocation(FVector(0.f, 0.f, -HalfH - (Bounds.Origin.Z - Bounds.BoxExtent.Z) - 1.8f));
}

void AChestSerpentElite::AttachEquipment()
{
	// Non-humanoid ChestSerpent uses no bipedal helmet or handheld weapon meshes.
}

void AChestSerpentElite::ConfigureEquipmentLights()
{
	if (HeadlampLight)
	{
		HeadlampLight->SetIntensity(0.f);
		HeadlampLight->SetVisibility(false);
		HeadlampLight->SetComponentTickEnabled(false);
	}
}

void AChestSerpentElite::UpdateEquipmentVisuals(float DeltaSeconds)
{
	// Zero point/spot lights on ChestSerpent.
}

void AChestSerpentElite::ReleaseEquipmentOnDeath()
{
	bPrimaryWeaponDropped = true;
}

void AChestSerpentElite::BeginPlay()
{
    Rank=EMonsterRank::Lord;
    EnsureAssetsLoaded();
    Super::BeginPlay();
    AlignVisual();
    if (HasAuthority() && !DisguiseChest->GetStaticMesh()) Reveal(nullptr);
    SyncDisguise();
	if (AttackCue.Serial && !HasAuthority())OnRep_AttackCue();
    if (!IsDisguised() && !IsEmerging() && State==ENurseState::Idle && GetMesh() && IdleClip)
	{
		StartStateAnimation(IdleClip, true);
	}
}

void AChestSerpentElite::EndPlay(const EEndPlayReason::Type Reason)
{
	Super::EndPlay(Reason);
}

void AChestSerpentElite::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

    if (IsEmerging())
    {
        bNeedRevealReconcile=true;
        // AMinerZombie drives the replicated time and stops movement; keep the
        // articulated hitboxes in that same pose on the dedicated server too.
        if (GetNetMode()==NM_DedicatedServer)
        {
            if (auto* Player=GetBlendedAnimation()) Player->SetCombatTime(EmergeElapsed);
        }
        else StepRevealCues(EmergeElapsed);
        return;
    }

    if(bNeedRevealReconcile&&!IsDisguised())
    {
        bNeedRevealReconcile=false;
        // The inherited emergence callback skips attacks. Their state and cue
        // can both reach a client before the emergence flag clears.
        if(!HasAuthority()&&State==ENurseState::Attack&&AttackCue.Serial)
            if(auto* Anim=GetBlendedAnimation();Anim&&Anim->ActiveClip!=GetClipForKind(ActiveAttackKind))
                StartStateAnimation(GetClipForKind(ActiveAttackKind),false);
    }

    // Track target cleanly during JawBite / LungeBite anticipation wind-up so the jaws aim squarely at the prey!
	if (HasAuthority() && State == ENurseState::Attack && LockedAttackTarget.IsValid())
	{
		const float WindupEnd = ActiveAttackKind==EChestSerpentAttackKind::GroundSlam ? .42f :
            (ActiveAttackKind==EChestSerpentAttackKind::LungeBite ? .36f : .30f);
		if (ActiveAttackTime <= WindupEnd)
		{
			const FVector AimPt = VillageDefenseCombat::Aim(LockedAttackTarget.Get(), GetActorLocation());
			FaceAimPoint(AimPt, DeltaSeconds, 460.f);
			FVector Dir = (AimPt - GetActorLocation()).GetSafeNormal2D();
			if (!Dir.IsNearlyZero()) LockedLungeDir = Dir;
		}
	}
}

void AChestSerpentElite::FaceAimPoint(const FVector& WorldPoint, float DeltaSeconds, float TurnRateDeg)
{
	const FVector Delta = WorldPoint - GetActorLocation();
	if (Delta.SizeSquared2D() < 16.f) return;
	const float DesiredYaw = Delta.Rotation().Yaw;
	const float NewYaw = FMath::FixedTurn(GetActorRotation().Yaw, DesiredYaw, TurnRateDeg * DeltaSeconds);
	SetActorRotation(FRotator(0.f, NewYaw, 0.f));
}

bool AChestSerpentElite::HasSerpentSight(const APawn* Victim) const
{
	if (!IsValid(Victim) || !GetWorld()) return false;
	const FVector SelfLoc = GetActorLocation();
	const FVector TargetLoc = VillageDefenseCombat::Aim(const_cast<APawn*>(Victim), SelfLoc);
	if (FMath::Abs(TargetLoc.Z - SelfLoc.Z) > 155.f) return false;

	FCollisionQueryParams Query(SCENE_QUERY_STAT(ChestSerpentSight), false, this);
	Query.AddIgnoredActor(Victim);
    if(const APawn* Body=MonsterTargeting::ContactBody(Victim))Query.AddIgnoredActor(Body);
	FHitResult BlockHit;
	// Dual-height sightline from lower chest neck (+65 cm) and raised mimic maw (+125 cm)
	const bool bLowClear  = !MagicOcclusion::TraceBlocker(GetWorld(), SelfLoc + FVector(0.f, 0.f, 65.f),  TargetLoc + FVector(0.f, 0.f, 45.f), Query, BlockHit, this);
	const bool bHighClear = !MagicOcclusion::TraceBlocker(GetWorld(), SelfLoc + FVector(0.f, 0.f, 125.f), TargetLoc + FVector(0.f, 0.f, 60.f), Query, BlockHit, this);
	return bLowClear || bHighClear;
}

bool AChestSerpentElite::CanJawBiteTarget(APawn* Victim) const
{
	if (!IsValid(Victim)) return false;
	const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
	const float Dist2D = FVector::Dist2D(Aim, GetActorLocation());
	return Dist2D <= JawBiteTriggerRange && FMath::Abs(Aim.Z - GetActorLocation().Z) <= 150.f && HasSerpentSight(Victim);
}

bool AChestSerpentElite::CanLungeBiteTarget(APawn* Victim) const
{
	if (!IsValid(Victim) || !GetWorld() || GetWorld()->GetTimeSeconds() < NextLungeBiteAt) return false;
	const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
	const float Dist2D = FVector::Dist2D(Aim, GetActorLocation());
	return Dist2D >= LungeBiteMinRange && Dist2D <= LungeBiteMaxRange
		&& FMath::Abs(Aim.Z - GetActorLocation().Z) <= 150.f
		&& HasSerpentSight(Victim);
}

bool AChestSerpentElite::CanTailSweepTarget(APawn* Victim) const
{
	if (!IsValid(Victim) || !GetWorld() || GetWorld()->GetTimeSeconds() < NextTailSweepAt) return false;
	if (IceWallCombat::BlockingWall(this, Victim, TailSweepRange)) return true;
	const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
	const float Dist2D = FVector::Dist2D(Aim, GetActorLocation());
	return Dist2D <= TailSweepRange && FMath::Abs(Aim.Z - GetActorLocation().Z) <= 145.f && HasSerpentSight(Victim);
}

bool AChestSerpentElite::CanAttackTarget(APawn* Victim) const
{
	if (IsDisguised() || IsEmerging() || !IsValid(Victim) || (State != ENurseState::Idle && State != ENurseState::Chase)) return false;
	if (!AttackCooldownReady()) return false;
	return CanJawBiteTarget(Victim) || CanLungeBiteTarget(Victim) || CanTailSweepTarget(Victim) || CanGroundSlam(Victim);
}

float AChestSerpentElite::CombatStoppingRange() const
{
	// Stop squarely inside signature JawBite reach (~215 cm) so chest snap-bite connects cleanly!
	return FMath::Max(160.f, JawBiteTriggerRange - 60.f);
}

UAnimSequence* AChestSerpentElite::GetClipForKind(EChestSerpentAttackKind Kind) const
{
	switch (Kind)
	{
	case EChestSerpentAttackKind::GroundSlam: return GroundSlamClip.Get();
	case EChestSerpentAttackKind::LungeBite: return LungeBiteClip ? LungeBiteClip.Get() : JawBiteClip.Get();
	case EChestSerpentAttackKind::TailSweep: return TailSweepClip ? TailSweepClip.Get() : JawBiteClip.Get();
	default:                                 return JawBiteClip.Get();
	}
}

bool AChestSerpentElite::PrepareAttack(APawn* Victim)
{
	if (!HasAuthority() || !CanAttackTarget(Victim) || !GetWorld()) return false;
	EnsureAssetsLoaded();

	const double Now = GetWorld()->GetTimeSeconds();
	const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
	const float Dist2D = FVector::Dist2D(Aim, GetActorLocation());

	// Keep lunges for the gap. A bite opens a slam opportunity; do not starve the tail counter.
    EChestSerpentAttackKind Chosen = EChestSerpentAttackKind::JawBite;
	if (CanLungeBiteTarget(Victim))
	{
		Chosen = EChestSerpentAttackKind::LungeBite;
		NextLungeBiteAt = Now + LungeBiteCooldown;
		ConsecutiveJawBites = 0;
	}
	else if (CanTailSweepTarget(Victim) && ConsecutiveJawBites >= 2)
	{
		Chosen = EChestSerpentAttackKind::TailSweep;
		NextTailSweepAt = Now + TailSweepCooldown;
		ConsecutiveJawBites = 0;
	}
	else if ((ConsecutiveJawBites>0 || !CanJawBiteTarget(Victim)) && CanGroundSlam(Victim))
    {
        Chosen=EChestSerpentAttackKind::GroundSlam;
        NextSlamAt=Now+SlamCooldown;
    }
    else if (CanJawBiteTarget(Victim))
	{
		Chosen = EChestSerpentAttackKind::JawBite;
		++ConsecutiveJawBites;
	}
	else if (CanTailSweepTarget(Victim))
	{
		Chosen = EChestSerpentAttackKind::TailSweep;
		NextTailSweepAt = Now + TailSweepCooldown;
		ConsecutiveJawBites = 0;
	}
	else
	{
		return false;
	}

	LockedAttackTarget = Victim;
	ActiveAttackKind = Chosen;
	AttackClip = GetClipForKind(Chosen);
	bMinerMeleeConsumed = true; // Suppress parent AMinerZombie::Tick rotation so ChestSerpent owns windup tracking exclusively!
	bActiveAttackHitDone = false;
	bActiveAttackAudioPlayed = false;
	ActiveLungeAppliedCM = 0.f;
	ActiveAttackTime = 0.f;

	FVector Dir = (Aim - GetActorLocation()).GetSafeNormal2D();
	if (Dir.IsNearlyZero()) Dir = GetActorForwardVector().GetSafeNormal2D();
	LockedLungeDir = Dir;
	ActiveLungeTargetCM = (Chosen == EChestSerpentAttackKind::LungeBite)
		? FMath::Clamp(Dist2D - 110.f, 70.f, 185.f)
		: Chosen==EChestSerpentAttackKind::JawBite ? FMath::Clamp(Dist2D - 135.f, 0.f, 45.f) : 0.f;

	AttackCue.Serial = static_cast<uint8>(AttackCue.Serial + 1);
	if (AttackCue.Serial == 0) AttackCue.Serial = 1;
	AttackCue.Kind = Chosen;
	AttackCue.StartServerTime = CurrentSyncedServerTime();
	HandledCueSerial = AttackCue.Serial;
    HandledCueStart=AttackCue.StartServerTime;
	ForceNetUpdate();
	return true;
}

void AChestSerpentElite::OnRep_AttackCue()
{
	if ((!HasActorBegunPlay()&&!IsActorBeginningPlay()) || AttackCue.Serial==0 ||
        (AttackCue.Serial==HandledCueSerial&&AttackCue.StartServerTime==HandledCueStart))return;
    HandledCueStart=AttackCue.StartServerTime;
	HandledCueSerial = AttackCue.Serial;
	ActiveAttackKind = AttackCue.Kind;
	EnsureAssetsLoaded();
	AttackClip = GetClipForKind(ActiveAttackKind);
	if (State == ENurseState::Attack && GetNetMode() != NM_DedicatedServer && AttackClip)
	{
		StartStateAnimation(AttackClip, false);
	}
}

float AChestSerpentElite::GetAttackDuration() const
{
	if (const UAnimSequence* Clip = GetClipForKind(ActiveAttackKind))
	{
		const float Len = Clip->GetPlayLength();
		if (Len > 0.1f) return Len;
	}
	switch (ActiveAttackKind)
	{
	case EChestSerpentAttackKind::GroundSlam: return 1.65f;
	case EChestSerpentAttackKind::LungeBite: return 1.30f;
	case EChestSerpentAttackKind::TailSweep: return 1.25f;
	default:                                 return 1.15f;
	}
}

void AChestSerpentElite::StartStateAnimation(UAnimSequence* Clip, bool bLoop)
{
    if (IsDisguised() || IsEmerging() || !GetMesh())return;
    // The authoritative collision follows the hinged lid and spine even on a headless server.
	UAnimSequence* Resolved = Clip;
	if (State == ENurseState::Attack)
	{
		Resolved = GetClipForKind(ActiveAttackKind);
	}
	else if (State == ENurseState::Chase && WalkClip)
	{
		Resolved = WalkClip;
	}
	else if (State == ENurseState::Idle && IdleClip)
	{
		Resolved = IdleClip;
	}
	if (!Resolved) return;

	if (UFatZombieAnimInstance* Anim = GetBlendedAnimation())
	{
		const bool bCombatClock = (State == ENurseState::Attack);
		Anim->TransitionTo(Resolved, bLoop, bCombatClock, AnimationBlendSeconds);
        if (bCombatClock && !HasAuthority() && AttackCue.Serial && AttackCue.StartServerTime>=0.)
            Anim->SetCombatTime(FMath::Clamp(float(CurrentSyncedServerTime()-AttackCue.StartServerTime),0.f,GetAttackDuration()));
	}
}

void AChestSerpentElite::SetAttackAnimationTime(float Seconds)
{
	if (!HasAuthority() && AttackCue.Serial && AttackCue.StartServerTime>=0.)
        Seconds=FMath::Clamp(float(CurrentSyncedServerTime()-AttackCue.StartServerTime),0.f,GetAttackDuration());
    ActiveAttackTime = Seconds;
    if (ActiveAttackKind==EChestSerpentAttackKind::GroundSlam && State==ENurseState::Attack)
        PlaySlamWindup(Seconds);
    if (!IsDisguised()&&!IsEmerging())
    {
        if(UFatZombieAnimInstance* Anim=GetBlendedAnimation())
        {
            if(!HasAuthority()&&State==ENurseState::Attack&&AttackCue.Serial&&
                Anim->ActiveClip!=GetClipForKind(ActiveAttackKind))
                StartStateAnimation(GetClipForKind(ActiveAttackKind),false);
            Anim->SetCombatTime(Seconds);
        }
    }

	// Smooth swept forward strike lunge on server during lunge phase (zero wall/player tunneling!)
	if (HasAuthority() && ActiveLungeTargetCM > 2.f && ActiveAttackKind != EChestSerpentAttackKind::TailSweep)
	{
		const float LungeStart = (ActiveAttackKind == EChestSerpentAttackKind::LungeBite) ? 0.36f : 0.30f;
		const float LungeEnd   = (ActiveAttackKind == EChestSerpentAttackKind::LungeBite) ? 0.56f : 0.44f;
		const float Alpha = FMath::SmoothStep(LungeStart, LungeEnd, Seconds);
		const float DesiredCM = ActiveLungeTargetCM * Alpha;
		float StepCM = FMath::Max(0.f, DesiredCM - ActiveLungeAppliedCM);
		if (const auto* ContactSub = GetWorld() ? GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr)
		{
			StepCM = ContactSub->ClampMeleeLungeDelta(this, LockedAttackTarget.Get(), LockedLungeDir, StepCM, 8.f);
		}
		if (StepCM > 0.25f)
		{
			FHitResult SweepHit;
			AddActorWorldOffset(LockedLungeDir * StepCM, true, &SweepHit);
			ActiveLungeAppliedCM = DesiredCM;
		}
	}
}

void AChestSerpentElite::ProcessAttackContact(float Previous, float Current)
{
	if (!HasAuthority()) return;

	if (ActiveAttackKind==EChestSerpentAttackKind::GroundSlam)
    {
        // Keep the last half second planted, including floor sampling.
        if (!bActiveAttackHitDone && State==ENurseState::Attack)
            MonsterMeleeSpacing::Beat(this, LockedAttackTarget.Get(), Previous, Current, .37f, MonsterMeleeSpacing::EStep::Assist);
        if (!bActiveAttackHitDone && State==ENurseState::Attack && Current>=.80f)
        {
            bActiveAttackHitDone=true;
            ExecuteGroundSlam();
        }
        return;
    }

    // Fire sound cue right at the jaw snap / tail whip peak (replicated via Unreliable Multicast, zero server cost!)
	const float AudioTime = (ActiveAttackKind == EChestSerpentAttackKind::LungeBite) ? 0.50f
		: (ActiveAttackKind == EChestSerpentAttackKind::TailSweep) ? 0.44f : 0.41f;
	if (!bActiveAttackAudioPlayed && Current >= AudioTime)
	{
		bActiveAttackAudioPlayed = true;
		const FVector MawLoc = GetMesh() && GetMesh()->DoesSocketExist(TEXT("chest_lower"))
			? GetMesh()->GetSocketLocation(TEXT("chest_lower"))
			: (GetActorLocation() + GetActorForwardVector() * 90.f + FVector(0.f, 0.f, 95.f));
		MulticastAttackCueFX(ActiveAttackKind, MawLoc, CurrentSyncedServerTime(), AttackCue.Serial);
	}

	// Authoritative hit registration at exact jaw-slam / tail-sweep peak!
	const float HitTime = (ActiveAttackKind == EChestSerpentAttackKind::LungeBite) ? 0.53f
		: (ActiveAttackKind == EChestSerpentAttackKind::TailSweep) ? 0.50f : 0.44f;
	const float StepEnd = ActiveAttackKind==EChestSerpentAttackKind::TailSweep ? .38f : HitTime;
	MonsterMeleeSpacing::Beat(this, LockedAttackTarget.Get(), Previous, Current, StepEnd, MonsterMeleeSpacing::EStep::Assist);
	if (!bActiveAttackHitDone && Current >= HitTime)
	{
		bActiveAttackHitDone = true;
		if (ActiveAttackKind == EChestSerpentAttackKind::TailSweep)
		{
			ExecuteTailSweepDamage();
		}
		else
		{
			ExecuteJawBiteDamage(ActiveAttackKind == EChestSerpentAttackKind::LungeBite);
		}
	}
}

void AChestSerpentElite::ExecuteJawBiteDamage(bool bIsLunge)
{
	if (!HasAuthority() || !GetWorld()) return;
	const FVector SelfLoc = GetActorLocation();
	const FVector Fwd = GetActorForwardVector().GetSafeNormal2D();
	const float ReachCM = bIsLunge ? (JawBiteReachCM + 40.f) : JawBiteReachCM;
	const float DmgMult = bIsLunge ? LungeBiteDamageMultiplier : JawBiteDamageMultiplier;
	const float BiteDamage = AttackDamage * DmgMult;
	const float HalfConeCos = FMath::Cos(FMath::DegreesToRadians(58.f));

	// Shatter blocking player IceWalls directly in the snapping chest jaws!
	{
		TArray<FOverlapResult> WallOvs;
		FCollisionQueryParams WQ(SCENE_QUERY_STAT(ChestSerpentBiteWalls), false, this);
		FCollisionObjectQueryParams WObj;
		WObj.AddObjectTypesToQuery(ECC_WorldDynamic);
		WObj.AddObjectTypesToQuery(ECC_WorldStatic);
		const FVector BiteCenter = SelfLoc + Fwd * (ReachCM * 0.55f) + FVector(0.f, 0.f, 60.f);
		if (GetWorld()->OverlapMultiByObjectType(WallOvs, BiteCenter, FQuat::Identity, WObj, FCollisionShape::MakeSphere(130.f), WQ))
		{
			TSet<TWeakObjectPtr<AFPSIceWall>> HitWalls;
			for (const FOverlapResult& Ov : WallOvs)
			{
				if (auto* Wall = Cast<AFPSIceWall>(Ov.GetActor()); Wall && Wall->IsSolid() && !HitWalls.Contains(Wall))
				{
					HitWalls.Add(Wall);
					FHitResult Hit(Wall, Cast<UPrimitiveComponent>(Wall->GetRootComponent()), Wall->GetActorLocation(), -Fwd);
					UGameplayStatics::ApplyPointDamage(Wall, BiteDamage, Fwd, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());
				}
			}
		}
	}

	TArray<APawn*> Opponents;
	MonsterTargeting::GatherAreaOpponents(GetWorld(), SelfLoc, ReachCM + 90.f, Opponents);

	FCollisionQueryParams OccQuery(SCENE_QUERY_STAT(ChestSerpentBiteOcc), false, this);
	for (APawn* Opp : Opponents)
		if(IsValid(Opp))
        {
            OccQuery.AddIgnoredActor(Opp);
            if(const APawn* Body=MonsterTargeting::ContactBody(Opp))OccQuery.AddIgnoredActor(Body);
        }

	for (APawn* Candidate : Opponents)
	{
		if (!IsValid(Candidate) || Candidate == this || !Candidate->CanBeDamaged()) continue;
		if (!MonsterTargeting::IsLivingOpponent(Candidate)) continue;

		const APawn* Body = MonsterTargeting::ContactBody(Candidate);
		float BodyR = 0.f, BodyHH = 0.f;
		if (Body) Body->GetSimpleCollisionCylinder(BodyR, BodyHH);
		const FVector BodyLoc = Body ? Body->GetActorLocation() : Candidate->GetActorLocation();
		if (FMath::Abs(BodyLoc.Z - SelfLoc.Z) > 155.f) continue;

		const float Dist2D = FMath::Max(0.f, FVector::Dist2D(BodyLoc, SelfLoc) - BodyR);
		float EffectiveJawReach = ReachCM;
		float EnvelopeGap = Dist2D;
		if (const auto* ContactSub = GetWorld()->GetSubsystem<UEntityContactSubsystem>())
		{
			float MonsterExt = 0.f, TargetR = 0.f;
			EnvelopeGap = ContactSub->ComputeEnvelopeSurfaceGap(this, Candidate, &MonsterExt, &TargetR);
			EffectiveJawReach = FMath::Max(ReachCM, MonsterExt + (bIsLunge ? 165.f : 135.f));
		}
		if (Dist2D > EffectiveJawReach) continue;

		const FVector ToTarget = (BodyLoc - SelfLoc).GetSafeNormal2D();
		if (EnvelopeGap > 55.f && FVector::DotProduct(Fwd, ToTarget) < HalfConeCos) continue;

		FHitResult BlockHit;
		if (MagicOcclusion::TraceBlocker(GetWorld(), SelfLoc + FVector(0.f, 0.f, 85.f), BodyLoc + FVector(0.f, 0.f, 35.f), OccQuery, BlockHit, this))
			continue;

		const FVector PushDir = ToTarget.IsNearlyZero() ? Fwd : ToTarget;
		const auto* Vitals = Candidate->FindComponentByClass<UFPSCombatHealthComponent>();
		const float HpBefore = Vitals ? Vitals->Health : 0.f;
		FHitResult Hit(Candidate, Cast<UPrimitiveComponent>(Candidate->GetRootComponent()), BodyLoc, -PushDir);
		const float Applied = UGameplayStatics::ApplyPointDamage(
			Candidate, BiteDamage, PushDir, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());

		const bool bLanded = IsValid(Candidate) && (IsValid(Vitals) ? (!Vitals->IsDead() && Vitals->Health < HpBefore) : (Applied > 0.f));
		if (IsValid(Candidate) && bLanded && !MonsterTargeting::IsDownedArtisan(Candidate) && !CombatControl::IsImmune(Candidate))
		{
			if (auto* VictimChar = Cast<ACharacter>(Candidate))
			{
				const float KbSpd = bIsLunge ? 520.f : 430.f;
				const float KbLift = bIsLunge ? 160.f : 120.f;
				VictimChar->LaunchCharacter(PushDir * KbSpd + FVector(0.f, 0.f, KbLift), false, false);
			}
			if (bIsLunge && LungeBiteStunSeconds > 0.f)
			{
				if (auto* Status = UCombatStatusFormula::GetOrAdd(Candidate))
					Status->AddStun(LungeBiteStunSeconds);
			}
		}
		if (State != ENurseState::Attack) break;
	}
}

void AChestSerpentElite::ExecuteTailSweepDamage()
{
	if (!HasAuthority() || !GetWorld()) return;
	const FVector SelfLoc = GetActorLocation();
	const FVector Fwd = GetActorForwardVector().GetSafeNormal2D();
	const float SweepRadius = TailSweepRange + 25.f;
	const float SweepDmg = AttackDamage * TailSweepDamageMultiplier;
	const float HalfArcCos = FMath::Cos(FMath::DegreesToRadians(115.f)); // Wide 230 deg frontal-flank tail sweep!

	TArray<APawn*> Opponents;
	MonsterTargeting::GatherAreaOpponents(GetWorld(), SelfLoc, SweepRadius + 90.f, Opponents);

	FCollisionQueryParams OccQuery(SCENE_QUERY_STAT(ChestSerpentTailOcc), false, this);
	for (APawn* Opp : Opponents)
		if(IsValid(Opp))
        {
            OccQuery.AddIgnoredActor(Opp);
            if(const APawn* Body=MonsterTargeting::ContactBody(Opp))OccQuery.AddIgnoredActor(Body);
        }

	for (APawn* Candidate : Opponents)
	{
		if (!IsValid(Candidate) || Candidate == this || !Candidate->CanBeDamaged()) continue;
		if (!MonsterTargeting::IsLivingOpponent(Candidate)) continue;

		const APawn* Body = MonsterTargeting::ContactBody(Candidate);
		float BodyR = 0.f, BodyHH = 0.f;
		if (Body) Body->GetSimpleCollisionCylinder(BodyR, BodyHH);
		const FVector BodyLoc = Body ? Body->GetActorLocation() : Candidate->GetActorLocation();
		if (FMath::Abs(BodyLoc.Z - SelfLoc.Z) > 145.f) continue;

		const float Dist2D = FMath::Max(0.f, FVector::Dist2D(BodyLoc, SelfLoc) - BodyR);
		float EffectiveSweepRadius = SweepRadius;
		float EnvelopeGap = Dist2D;
		if (const auto* ContactSub = GetWorld()->GetSubsystem<UEntityContactSubsystem>())
		{
			float MonsterExt = 0.f, TargetR = 0.f;
			EnvelopeGap = ContactSub->ComputeEnvelopeSurfaceGap(this, Candidate, &MonsterExt, &TargetR);
			EffectiveSweepRadius = FMath::Max(SweepRadius, MonsterExt + 165.f);
		}
		if (Dist2D > EffectiveSweepRadius) continue;

		const FVector ToTarget = (BodyLoc - SelfLoc).GetSafeNormal2D();
		if (EnvelopeGap > 65.f && FVector::DotProduct(Fwd, ToTarget) < HalfArcCos) continue;

		FHitResult BlockHit;
		if (MagicOcclusion::TraceBlocker(GetWorld(), SelfLoc + FVector(0.f, 0.f, 50.f), BodyLoc + FVector(0.f, 0.f, 35.f), OccQuery, BlockHit, this))
			continue;

		const FVector PushDir = ToTarget.IsNearlyZero() ? Fwd : ToTarget;
		const auto* Vitals = Candidate->FindComponentByClass<UFPSCombatHealthComponent>();
		const float HpBefore = Vitals ? Vitals->Health : 0.f;
		FHitResult Hit(Candidate, Cast<UPrimitiveComponent>(Candidate->GetRootComponent()), BodyLoc, -PushDir);
		const float Applied = UGameplayStatics::ApplyPointDamage(
			Candidate, SweepDmg, PushDir, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());

		const bool bLanded = IsValid(Candidate) && (IsValid(Vitals) ? (!Vitals->IsDead() && Vitals->Health < HpBefore) : (Applied > 0.f));
		if (IsValid(Candidate) && bLanded && !MonsterTargeting::IsDownedArtisan(Candidate) && !CombatControl::IsImmune(Candidate))
		{
			if (auto* VictimChar = Cast<ACharacter>(Candidate))
			{
				VictimChar->LaunchCharacter(PushDir * 560.f + FVector(0.f, 0.f, 150.f), false, false);
			}
		}
		if (State != ENurseState::Attack) break;
	}
    // The targeting branch explicitly selects tail sweep against a blocking
    // ice wall. Resolve the wall after protected players so the breaking hit
    // cannot also leak through the newly opened path.
    if(State==ENurseState::Attack&&LockedAttackTarget.IsValid())
        IceWallCombat::ApplyMelee(this,LockedAttackTarget.Get(),SweepRadius,SweepDmg,HalfArcCos);
}

void AChestSerpentElite::MulticastAttackCueFX_Implementation(EChestSerpentAttackKind Kind, FVector_NetQuantize Origin, double ServerTime, uint8 Serial)
{
    if(GetNetMode()==NM_DedicatedServer||!GetWorld()||State==ENurseState::Dead||
       ServerTime<LastBiteOrSweepSound||(ServerTime==LastBiteOrSweepSound&&Serial==LastBiteOrSweepSerial)||
       (AttackCue.StartServerTime>ServerTime&&AttackCue.Serial!=Serial)||CurrentSyncedServerTime()-ServerTime>.30)return;
    LastBiteOrSweepSound=ServerTime;
    LastBiteOrSweepSerial=Serial;
	EnsureAssetsLoaded();
	USoundAttenuation* Att = GetCachedSoundAttenuation(1350.f);
	if (Kind == EChestSerpentAttackKind::TailSweep)
	{
		if (TailWhipSound)
			UGameplayStatics::PlaySoundAtLocation(this, TailWhipSound, Origin, 0.90f, FMath::FRandRange(0.86f, 0.96f), 0.f, Att);
	}
	else
	{
		// Layered heavy iron-chest lid slam + bone jaw crunch!
		const float Vol = (Kind == EChestSerpentAttackKind::LungeBite) ? 1.05f : 0.92f;
		if (JawSnapSound)
			UGameplayStatics::PlaySoundAtLocation(this, JawSnapSound, Origin, Vol, FMath::FRandRange(1.06f, 1.18f), 0.f, Att);
		if (JawCrunchSound)
			UGameplayStatics::PlaySoundAtLocation(this, JawCrunchSound, Origin, Vol * 0.72f, FMath::FRandRange(0.92f, 1.04f), 0.f, Att);
	}
}

void AChestSerpentElite::StartHitPresentation(UAnimSequence* Clip, float Duration)
{
	if (GetNetMode() == NM_DedicatedServer) return;
	UAnimSequence* Resolved = Clip ? Clip : HitReactionClip.Get();
	if (Resolved && GetBlendedAnimation())
	{
		GetBlendedAnimation()->BeginHitReaction(Resolved, IncomingHitDirection, false, 0.08f);
	}
}

void AChestSerpentElite::StartDeathPresentation()
{
    if (HasAuthority() && bEmerging)
    {
        bEmerging=false;
        if(Combat) Combat->SetReactionLock(false);
    }
    SyncDisguise();
    if(GetMesh()) GetMesh()->SetBoundsScale(1.f);
	ReleaseEquipmentOnDeath();
	if (USkeletalMeshComponent* BodyMesh = GetMesh())
	{
		BodyMesh->SetSimulatePhysics(false);
		BodyMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
	if (GetNetMode() == NM_DedicatedServer) return;
	EnsureAssetsLoaded();
	if (DeathClip)
	{
		if (UFatZombieAnimInstance* Anim = GetBlendedAnimation())
		{
			Anim->TransitionTo(DeathClip, false, false, 0.12f);
		}
	}
	if (!bDeathAudioPlayed && DeathCollapseSound && GetWorld())
	{
		bDeathAudioPlayed = true;
		UGameplayStatics::PlaySoundAtLocation(this, DeathCollapseSound, GetActorLocation(), 0.88f, 0.85f, 0.f, GetCachedSoundAttenuation(1300.f));
	}
}
