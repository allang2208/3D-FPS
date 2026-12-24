#include "HedgeWhisperStele.h"

#include "../Combat/CombatFormulaRuntime.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundWave.h"

namespace WhisperGarden
{
	bool IsDedicatedServerRuntime(const AActor* Actor)
	{
		if (IsRunningDedicatedServer()) return true;
		if (!Actor) return false;
		if (Actor->GetNetMode() == NM_DedicatedServer) return true;
		if (const UWorld* World = Actor->GetWorld())
		{
			if (const UGameInstance* GI = World->GetGameInstance(); GI && GI->IsDedicatedServerInstance())
			{
				return true;
			}
		}
		return false;
	}

	constexpr double TurnSeconds = 2.8;
	constexpr int32 VentCount = 4;
	constexpr float EmergedStoneZ = 1.f;

	struct FMistPalette
	{
		FLinearColor FogColor;
		FLinearColor ShadowColor;
		FLinearColor TopColor;
		FLinearColor GroundWispTint;
		FLinearColor SmokeTint;
		FLinearColor LightColor;
		float EmissiveIntensity;
	};

	const FMistPalette& PaletteFor(EWhisperSteleMistColor Color)
	{
		// Velvety 3D volumetric mist hues calibrated for dark moonlit WhisperGarden (Scheme A):
		// Density-locked Emissive glows strictly inside real 3D Perlin-Worley cloud puffs (0.0 in empty air!).
		static const FMistPalette Palettes[3] = {
			// Green: 翠疫雾 (仅本区域内怪物每秒 +1% MaxHP)
			{
				FLinearColor(0.11f, 0.80f, 0.32f, 1.f),
				FLinearColor(0.02f, 0.16f, 0.06f, 1.f),
				FLinearColor(0.32f, 0.98f, 0.52f, 1.f),
				FLinearColor(0.14f, 0.86f, 0.36f, 0.34f),
				FLinearColor(0.16f, 0.90f, 0.38f, 0.82f),
				FLinearColor(0.22f, 0.96f, 0.46f, 1.f),
				0.28f
			},
			// Red: 猩红雾 (仅本区域内玩家每秒 -1% MaxHP; 纯正深邃猩红，不偏橘)
			{
				FLinearColor(0.90f, 0.065f, 0.070f, 1.f),
				FLinearColor(0.24f, 0.010f, 0.015f, 1.f),
				FLinearColor(1.00f, 0.14f, 0.12f, 1.f),
				FLinearColor(0.92f, 0.08f, 0.085f, 0.36f),
				FLinearColor(0.94f, 0.10f, 0.10f, 0.84f),
				FLinearColor(1.00f, 0.16f, 0.14f, 1.f),
				0.34f
			},
			// Purple: 紫渊雾 (仅本区域内玩家移速 -25% & 每秒 -0.2 SAN)
			{
				FLinearColor(0.56f, 0.16f, 0.94f, 1.f),
				FLinearColor(0.12f, 0.025f, 0.25f, 1.f),
				FLinearColor(0.78f, 0.36f, 1.00f, 1.f),
				FLinearColor(0.62f, 0.20f, 0.96f, 0.36f),
				FLinearColor(0.66f, 0.22f, 0.96f, 0.84f),
				FLinearColor(0.74f, 0.30f, 1.f, 1.f),
				0.34f
			},
		};
		const int32 Idx = FMath::Clamp(int32(Color), 0, 2);
		return Palettes[Idx];
	}
}

AHedgeWhisperStele::AHedgeWhisperStele()
{
	bReplicates = true;
	SetReplicateMovement(false);
	SetNetUpdateFrequency(12.f);
	SetNetCullDistanceSquared(12000.f * 12000.f);
	SetCanBeDamaged(true);
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = true;

	// Treat as an attackable monster-like construct: hittable by all weapons & spells,
	// shows top HP bar on aim/hit, never grants XP/skill training, immune to knockback/CC.
	Tags.Add(TEXT("Enemy"));
	Tags.Add(TEXT("NoSkillTraining"));
	Tags.Add(TEXT("NoKillRewards"));
	Tags.Add(TEXT("ControlImmune"));
	Tags.Add(TEXT("KnockbackImmune"));
	Tags.Add(TEXT("ParryImmune"));

	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Bearing")));

	// Combat components enabling universal weapon/magic hit settlement & top-of-screen HP bar.
	Combat = CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("CombatExecution"));
	Combat->ToughnessThreshold = 0.f;
	Combat->bAllowSubthresholdStagger = false;
	Combat->SetReactionLock(true);
	CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));

	// Blocking & combat capsule matching the carved stone obelisk shaft (354 cm tall).
	// Use ECC_Pawn object type so all melee/skill Pawn sweeps (1H Kukri/Hatchet/Dagger, Staff/Torch,
	// Shield Bash/Slam/Charge/Throw, Quick Combat, Electrified Chain) hit the stele just like monsters.
	ShaftCollision = CreateDefaultSubobject<UCapsuleComponent>(TEXT("ShaftCollision"));
	ShaftCollision->SetupAttachment(RootComponent);
	ShaftCollision->InitCapsuleSize(56.f, 177.f);
	ShaftCollision->SetRelativeLocation(FVector(0.f, 0.f, 174.f));
	ShaftCollision->SetCollisionProfileName(TEXT("BlockAllDynamic"));
	ShaftCollision->SetCollisionObjectType(ECC_Pawn);
	ShaftCollision->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	ShaftCollision->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
	ShaftCollision->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	ShaftCollision->SetGenerateOverlapEvents(false);
	ShaftCollision->SetCanEverAffectNavigation(true);

	Stone = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Oracle"));
	Stone->SetupAttachment(RootComponent);
	Stone->SetMobility(EComponentMobility::Movable);
	Stone->SetRelativeLocation(FVector(0.f, 0.f, WhisperGarden::EmergedStoneZ));
	Stone->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Stone->SetCanEverAffectNavigation(false);
	Stone->SetVisibleInRayTracing(false);
	Stone->bAffectDistanceFieldLighting = false;
	Stone->SetReceivesDecals(false);
	Stone->SetCullDistance(14500.f);

	Grinding = CreateDefaultSubobject<UAudioComponent>(TEXT("BearingFriction"));
	Grinding->SetupAttachment(RootComponent);
	Grinding->SetAutoActivate(false);
	Grinding->SetRelativeLocation(FVector(0.f, 0.f, 7.f));
	Grinding->bStopWhenOwnerDestroyed = true;
}

FText AHedgeWhisperStele::GetDisplayNameForColor(EWhisperSteleMistColor Color)
{
	switch (Color)
	{
	case EWhisperSteleMistColor::Green:  return FText::FromString(TEXT("翠疫界碑"));
	case EWhisperSteleMistColor::Red:    return FText::FromString(TEXT("猩红界碑"));
	case EWhisperSteleMistColor::Purple: return FText::FromString(TEXT("紫渊界碑"));
	default:                             return FText::FromString(TEXT("低语界碑"));
	}
}

bool AHedgeWhisperStele::GetMonsterVitals(float& OutHealth, float& OutMaxHealth, FText& OutName) const
{
	OutHealth = FMath::Max(0.f, Health);
	OutMaxHealth = FMath::Max(1.f, MaxHealth);
	OutName = GetDisplayNameForColor(MistColor);
	return IsCombatTargetable();
}

int32 AHedgeWhisperStele::ResolveQuadrantIndex(const FVector& WorldPos, const FVector& InArenaCenter)
{
	return ((WorldPos.X >= InArenaCenter.X) ? 2 : 0) | ((WorldPos.Y >= InArenaCenter.Y) ? 1 : 0);
}

EWhisperSteleMistColor AHedgeWhisperStele::PickRandomMistColor(FRandomStream& Stream)
{
	return static_cast<EWhisperSteleMistColor>(Stream.RandRange(0, 2));
}

void AHedgeWhisperStele::RollFourQuadrantRandomColors(FRandomStream& Stream, EWhisperSteleMistColor OutColors[4])
{
	for (int32 I = 0; I < 4; ++I)
	{
		OutColors[I] = PickRandomMistColor(Stream);
	}
	// Anti-monochrome guard: ensure at least 2 distinct mist colors appear across the 4 quadrants.
	if (OutColors[0] == OutColors[1] && OutColors[1] == OutColors[2] && OutColors[2] == OutColors[3])
	{
		const int32 RerollSlot = Stream.RandRange(0, 3);
		const uint8 Shift = uint8(Stream.RandRange(1, 2));
		OutColors[RerollSlot] = static_cast<EWhisperSteleMistColor>((uint8(OutColors[RerollSlot]) + Shift) % 3u);
	}
}

FBox2D AHedgeWhisperStele::GetQuadrantBounds2D() const
{
	const float HalfX = FMath::Max(320.f, float(ArenaHalfExtentWorld.X));
	const float HalfY = FMath::Max(320.f, float(ArenaHalfExtentWorld.Y));
	const FVector2D C(float(ArenaCenterWorld.X), float(ArenaCenterWorld.Y));
	const bool bPosX = (SteleIndex & 2u) != 0;
	const bool bPosY = (SteleIndex & 1u) != 0;
	const FVector2D MinPt(bPosX ? C.X : (C.X - HalfX), bPosY ? C.Y : (C.Y - HalfY));
	const FVector2D MaxPt(bPosX ? (C.X + HalfX) : C.X, bPosY ? (C.Y + HalfY) : C.Y);
	return FBox2D(MinPt, MaxPt);
}

FVector AHedgeWhisperStele::GetQuadrantCenterWorld() const
{
	const FBox2D Q = GetQuadrantBounds2D();
	const FVector2D Mid = Q.GetCenter();
	return FVector(Mid.X, Mid.Y, GetActorLocation().Z);
}

bool AHedgeWhisperStele::IsPointInOwnQuadrant(const FVector& WorldPos) const
{
	if (FVector(ArenaCenterWorld).IsNearlyZero())
	{
		return FVector::DistSquared2D(WorldPos, GetActorLocation()) <= FMath::Square(640.f);
	}
	const FVector Center(ArenaCenterWorld);
	if (ResolveQuadrantIndex(WorldPos, Center) != GetQuadrantIndex())
	{
		return false;
	}
	const FBox2D Q = GetQuadrantBounds2D();
	// Allow tiny 40 cm room-wall border tolerance without crossing X=Center.X or Y=Center.Y divider.
	return WorldPos.X >= (Q.Min.X - ((SteleIndex & 2u) ? 0.f : 40.f))
		&& WorldPos.X <= (Q.Max.X + ((SteleIndex & 2u) ? 40.f : 0.f))
		&& WorldPos.Y >= (Q.Min.Y - ((SteleIndex & 1u) ? 0.f : 40.f))
		&& WorldPos.Y <= (Q.Max.Y + ((SteleIndex & 1u) ? 40.f : 0.f));
}

void AHedgeWhisperStele::ConfigureWhisperSteleAuthority(
	int32 InSteleIndex,
	EWhisperSteleMistColor InitialColor,
	const FVector& InArenaCenter,
	const FVector2D& InArenaHalfExtent)
{
	if (!HasAuthority()) return;
	SteleIndex = uint8(FMath::Clamp(InSteleIndex, 0, 3));
	MistColor = InitialColor;
	ArenaCenterWorld = InArenaCenter;
	ArenaHalfExtentWorld = FVector(FMath::Max(320.f, float(InArenaHalfExtent.X)), FMath::Max(320.f, float(InArenaHalfExtent.Y)), 0.f);
	Health = MaxHealth;
	StelePhase = EWhisperStelePhase::Active;
	const double Now = HasActorBegunPlay() ? Clock() : 0.0;
	PhaseStartTime = Now;
	SpinOriginTime = Now;
	SpinBaseYaw = 0.f;
	bArenaCleared = false;
	UpdateCollisionAndDamageState();
	UpdateServerTickPolicy();
	ForceNetUpdate();
	if (HasActorBegunPlay())
	{
		OnRep_SteleState();
	}
}

void AHedgeWhisperStele::ConfigureForPreview(
	int32 InSteleIndex,
	EWhisperSteleMistColor InitialColor,
	const FVector& InArenaCenter,
	const FVector2D& InArenaHalfExtent)
{
	SteleIndex = uint8(FMath::Clamp(InSteleIndex, 0, 3));
	MistColor = InitialColor;
	ArenaCenterWorld = InArenaCenter;
	ArenaHalfExtentWorld = FVector(FMath::Max(320.f, float(InArenaHalfExtent.X)), FMath::Max(320.f, float(InArenaHalfExtent.Y)), 0.f);
	Health = MaxHealth;
	StelePhase = EWhisperStelePhase::Active;
	bArenaCleared = false;
	bUsePreviewClock = true;
	PreviewPhaseAgeSeconds = 0.f;
	PreviewSpinAgeSeconds = 0.f;
	SpinBaseYaw = 0.f;

	if (Stone && !Stone->GetStaticMesh())
	{
		Stone->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Dungeons/HedgeMaze/WhisperGardenR1/SM_WG_Oracle.SM_WG_Oracle")));
	}
	if (!Smoke)
	{
		Smoke = LoadObject<UNiagaraSystem>(nullptr, TEXT("/Game/Weapons/GunplayFX/NS_FPS_MuzzleSmokeStreamV15.NS_FPS_MuzzleSmokeStreamV15"));
	}
	if (!MistBeaconLight)
	{
		SetUpBreathVisuals();
	}
	if (GroundMistMeshes.IsEmpty())
	{
		SetUpHillsGroundMist();
	}
	RefreshGroundMistPlacement();
	ApplyMistColorToVisuals(MistColor);
	UpdateCollisionAndDamageState();
}

void AHedgeWhisperStele::SetPreviewPhaseAndAge(EWhisperStelePhase InPhase, float PhaseAgeSec, float SpinAgeSec)
{
	bUsePreviewClock = true;
	StelePhase = InPhase;
	PreviewPhaseAgeSeconds = FMath::Max(0.f, PhaseAgeSec);
	PreviewSpinAgeSeconds = FMath::Max(0.f, SpinAgeSec);
	if (InPhase == EWhisperStelePhase::UndergroundRegen)
	{
		const float RegenFrac = FMath::Clamp(PreviewPhaseAgeSeconds / FMath::Max(1.f, UndergroundRegenDurationSeconds), 0.f, 1.f);
		Health = FMath::FloorToFloat(RegenFrac * 20.f) * (MaxHealth * 0.05f);
	}
	else if (InPhase == EWhisperStelePhase::Sinking)
	{
		Health = 0.f;
	}
	else
	{
		Health = MaxHealth;
	}
	UpdateCollisionAndDamageState();
	UpdateSteleVisuals(0.05f, double(PreviewSpinAgeSeconds));
}

void AHedgeWhisperStele::TickPreviewVisuals(float DeltaSeconds)
{
	bUsePreviewClock = true;
	PreviewPhaseAgeSeconds += DeltaSeconds;
	PreviewSpinAgeSeconds += DeltaSeconds;
	UpdateSteleVisuals(DeltaSeconds, double(PreviewSpinAgeSeconds));
}

void AHedgeWhisperStele::SetArenaClearedAuthority(bool bCleared)
{
	if (!HasAuthority() || bArenaCleared == bCleared) return;
	bArenaCleared = bCleared;
	// Keep steles fully attackable, spinning, and mist-emitting even after the T5 boss is defeated.
	UpdateCollisionAndDamageState();
	ForceNetUpdate();
	OnRep_SteleState();
}

void AHedgeWhisperStele::ResetForEncounterAuthority()
{
	if (!HasAuthority()) return;
	const double Now = Clock();
	bArenaCleared = false;
	Health = MaxHealth;
	StelePhase = EWhisperStelePhase::Active;
	PhaseStartTime = Now;
	SpinOriginTime = Now;
	SpinBaseYaw = 0.f;
	FRandomStream ResetRng(int32(uint32(GetUniqueID()) ^ uint32(FMath::Rand()) ^ uint32(SteleIndex * 7919u)));
	MistColor = PickRandomMistColor(ResetRng);
	UpdateCollisionAndDamageState();
	UpdateServerTickPolicy();
	ForceNetUpdate();
	OnRep_SteleState();
}

void AHedgeWhisperStele::BeginPlay()
{
	Super::BeginPlay();
	if (HasAuthority())
	{
		Health = FMath::Clamp(Health, 0.f, MaxHealth);
		if (Health <= 0.f && StelePhase == EWhisperStelePhase::Active)
		{
			Health = MaxHealth;
		}
		if (SpinOriginTime <= 0.0)
		{
			SpinOriginTime = Clock();
		}
		if (PhaseStartTime <= 0.0)
		{
			PhaseStartTime = Clock();
		}
	}

	if (!WhisperGarden::IsDedicatedServerRuntime(this))
	{
		Stone->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Dungeons/HedgeMaze/WhisperGardenR1/SM_WG_Oracle.SM_WG_Oracle")));
		Smoke = LoadObject<UNiagaraSystem>(nullptr, TEXT("/Game/Weapons/GunplayFX/NS_FPS_MuzzleSmokeStreamV15.NS_FPS_MuzzleSmokeStreamV15"));
		Grinding->SetSound(LoadObject<USoundWave>(nullptr, TEXT("/Game/Dungeons/HedgeMaze/WhisperGardenR1/SW_WG_StoneTurn.SW_WG_StoneTurn")));
		FSoundAttenuationSettings Settings;
		Settings.bAttenuate = true;
		Settings.bSpatialize = true;
		Settings.AttenuationShapeExtents = FVector(250.f, 0.f, 0.f);
		Settings.FalloffDistance = 1850.f;
		Grinding->AdjustAttenuation(Settings);

		SetUpBreathVisuals();
		SetUpHillsGroundMist();
	}

	LocalPhaseStartSeconds = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	LocalSpinOriginSeconds = LocalPhaseStartSeconds;
	LastAppliedPhase = StelePhase;
	UpdateCollisionAndDamageState();
	OnRep_SteleState();
	OnRep_Turn();
	UpdateServerTickPolicy();
}

void AHedgeWhisperStele::SetUpBreathVisuals()
{
	const double Heading = GetActorRotation().Yaw;
	const int32 Index = (Heading > 0. ? 2 : 0) + (FMath::Abs(Heading) > 125. ? 1 : 0);
	const float Delay = 1.1f + Index * 2.7f;
	const float Phase = -GetWorld()->GetTimeSeconds() - Delay;
	if (UMaterialInterface* Face = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Dungeons/HedgeMaze/WhisperGardenR3/M_WG3_Oracle.M_WG3_Oracle")))
	{
		if (UMaterialInstanceDynamic* Skin = Stone->CreateDynamicMaterialInstance(0, Face))
		{
			Skin->SetScalarParameterValue(TEXT("WGPhase"), Phase);
		}
	}

	// Carved mouth breath veil following the rotating obelisk face.
	MouthBreathVeil = NewObject<UStaticMeshComponent>(this, TEXT("WhisperMist"));
	MouthBreathVeil->SetupAttachment(Stone);
	MouthBreathVeil->SetMobility(EComponentMobility::Movable);
	MouthBreathVeil->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Dungeons/HedgeMaze/WhisperGardenR3/SM_WG3_Breath.SM_WG3_Breath")));
	MouthBreathVeil->SetRelativeLocation(FVector(63.5, 0., 202.));
	MouthBreathVeil->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	MouthBreathVeil->SetCanEverAffectNavigation(false);
	MouthBreathVeil->SetGenerateOverlapEvents(false);
	MouthBreathVeil->SetCastShadow(false);
	MouthBreathVeil->SetReceivesDecals(false);
	MouthBreathVeil->SetVisibleInRayTracing(false);
	MouthBreathVeil->bAffectDistanceFieldLighting = false;
	MouthBreathVeil->SetCullDistance(3200.f);
	MouthBreathVeil->RegisterComponent();
	if (UMaterialInstanceDynamic* Mist = MouthBreathVeil->CreateDynamicMaterialInstance(0))
	{
		Mist->SetScalarParameterValue(TEXT("WGPhase"), Phase);
	}

	// Continuous colored mist jet pouring from the carved stone mouth as the obelisk rotates!
	if (Smoke)
	{
		MouthMistPlume = NewObject<UNiagaraComponent>(this, TEXT("MouthMistPlume"));
		MouthMistPlume->SetupAttachment(Stone);
		MouthMistPlume->SetRelativeLocation(FVector(64.f, 0.f, 200.f));
		MouthMistPlume->SetRelativeRotation(FRotator(-14.f, 0.f, 0.f));
		MouthMistPlume->SetAutoActivate(false);
		MouthMistPlume->SetAutoDestroy(false);
		MouthMistPlume->SetAsset(Smoke);
		MouthMistPlume->SetCastShadow(false);
		MouthMistPlume->SetCullDistance(4600.f);
		MouthMistPlume->SetReceivesDecals(false);
		MouthMistPlume->SetVisibleInRayTracing(false);
		MouthMistPlume->bAffectDistanceFieldLighting = false;
		MouthMistPlume->SetVariableFloat(TEXT("User.SmokeSpreadScale"), 2.35f);
		MouthMistPlume->SetVariableFloat(TEXT("User.SmokeTailBlend"), 0.22f);
		MouthMistPlume->SetVariableFloat(TEXT("User.SightProtection"), 0.f);
		MouthMistPlume->SetVariableVec3(TEXT("User.SmokeDrift"), FVector(0.f, 0.f, -26.f));
		MouthMistPlume->SetVariableFloat(TEXT("User.SmokeScale"), 0.68f);
		MouthMistPlume->SetVariableFloat(TEXT("User.SmokeForwardSpeed"), 78.f);
		MouthMistPlume->SetVariableFloat(TEXT("User.SpawnRate"), 22.f);
		MouthMistPlume->RegisterComponent();
		MouthMistPlume->Activate(true);
	}

	// Compact non-shadow-casting mouth beacon light (ue5-lighting-workflow k=7.0 tight radius) so
	// players clearly read Green / Red / Purple on the carved statue face & mouth smoke without blowing out the mist!
	MistBeaconLight = NewObject<UPointLightComponent>(this, TEXT("SteleMistBeacon"));
	MistBeaconLight->SetupAttachment(Stone);
	MistBeaconLight->SetMobility(EComponentMobility::Movable);
	MistBeaconLight->SetRelativeLocation(FVector(72.f, 0.f, 206.f));
	MistBeaconLight->SetCastShadows(false);
	MistBeaconLight->bUseInverseSquaredFalloff = false;
	MistBeaconLight->LightFalloffExponent = 7.0f;
	MistBeaconLight->IntensityUnits = ELightUnits::Unitless;
	MistBeaconLight->SetAttenuationRadius(420.f);
	MistBeaconLight->SetIntensity(10.f);
	MistBeaconLight->SetSourceRadius(22.f);
	MistBeaconLight->SetVolumetricScatteringIntensity(0.f);
	MistBeaconLight->MaxDrawDistance = 5200.f;
	MistBeaconLight->MaxDistanceFadeRange = 800.f;
	MistBeaconLight->RegisterComponent();
}

void AHedgeWhisperStele::SetUpHillsGroundMist()
{
	// Scheme A: 100% True 3D Volumetric Ground-Hugging Billowing Mist + Lightweight 3D Swirl Wisps (ZERO 2D floor sheets!):
	//   1) M_WhisperQuadrantVolumeFog (MD_Volume, reuses VT_PerlinWorley_Balanced_Copy + VT_CurlNoise_Copy, +0 MB VRAM):
	//      - Room-scale local 3D clouds (immune to X=29,940 cm WorldPosition*Curl distortion)
	//      - Square-hugging cloud-eroded XY mask covering ALL 4 corners of THIS 1280x1280 cm quadrant right to the roses
	//      - Undulating 3D cloud-top Z profile (Z=-20..+170 cm; billows roll ankle-to-waist with ZERO flat ceiling!)
	//      - Density-locked Emissive (0.0 in empty air & at box boundaries -> silky velvety volumetric glow, ZERO glass cube!)
	//   2) 4 ultra-lightweight 3D ground-drifting Niagara swirl emitters (NS_FPS_MuzzleSmokeStreamV15) gently curling low wisps
	//      across the quadrant in the same rotational sense as the stele.
	UStaticMesh* FogCube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	UMaterialInterface* VolFogMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Dungeons/HedgeMaze/WhisperGardenR3/M_WhisperQuadrantVolumeFog.M_WhisperQuadrantVolumeFog"));
	if (!VolFogMat)
	{
		VolFogMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/WorldGeneration/TemperateHills/MI_ValleyLowFog.MI_ValleyLowFog"));
	}

	if (FogCube && VolFogMat)
	{
		GroundMistMeshes.Reserve(1);
		GroundMistMIDs.Reserve(1);

		UStaticMeshComponent* FogMesh = NewObject<UStaticMeshComponent>(this, TEXT("HillsMistQuadrantVolume"));
		FogMesh->SetupAttachment(RootComponent);
		FogMesh->SetMobility(EComponentMobility::Movable);
		FogMesh->SetStaticMesh(FogCube);
		FogMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		FogMesh->SetCanEverAffectNavigation(false);
		FogMesh->SetGenerateOverlapEvents(false);
		FogMesh->SetCastShadow(false);
		FogMesh->SetReceivesDecals(false);
		FogMesh->SetVisibleInRayTracing(false);
		FogMesh->bAffectDistanceFieldLighting = false;
		FogMesh->SetCullDistance(9500.f);

		UMaterialInstanceDynamic* MID = UMaterialInstanceDynamic::Create(VolFogMat, FogMesh);
		MID->SetScalarParameterValue(TEXT("FogOverallDensity"), 0.f);
		MID->SetScalarParameterValue(TEXT("TimeScale"), 0.036f);
		MID->SetScalarParameterValue(TEXT("CurlAmplitude"), 0.115f);

		FogMesh->SetMaterial(0, MID);
		FogMesh->RegisterComponent();
		FogMesh->SetComponentTickEnabled(false);
		FogMesh->PrecachePSOs();

		GroundMistMeshes.Add(FogMesh);
		GroundMistMIDs.Add(MID);
	}
	else
	{
		UE_LOG(LogTemp, Warning, TEXT("[HedgeWhisperStele] 3D volumetric ground mist asset missing (Cube=%d Mat=%d)."),
			FogCube != nullptr ? 1 : 0, VolFogMat != nullptr ? 1 : 0);
	}

	// Lightweight 3D ground-drifting swirl emitters (4 sub-quadrant slow Mantaflow smoke wisps, ~12 soft puffs total per quadrant)
	if (Smoke)
	{
		QuadrantSwirlEmitters.Reserve(4);
		for (int32 I = 0; I < 4; ++I)
		{
			UNiagaraComponent* Swirl = NewObject<UNiagaraComponent>(this);
			Swirl->SetupAttachment(RootComponent);
			Swirl->SetAutoActivate(false);
			Swirl->SetAutoDestroy(false);
			Swirl->SetAsset(Smoke);
			Swirl->SetCastShadow(false);
			Swirl->SetCullDistance(4800.f);
			Swirl->SetReceivesDecals(false);
			Swirl->SetVisibleInRayTracing(false);
			Swirl->bAffectDistanceFieldLighting = false;
			Swirl->SetVariableFloat(TEXT("User.SmokeSpreadScale"), 3.1f);
			Swirl->SetVariableFloat(TEXT("User.SmokeTailBlend"), 0.42f);
			Swirl->SetVariableFloat(TEXT("User.SightProtection"), 0.f);
			Swirl->SetVariableVec3(TEXT("User.SmokeDrift"), FVector(0.f, 0.f, -4.f));
			Swirl->SetVariableFloat(TEXT("User.SmokeScale"), 1.35f);
			Swirl->SetVariableFloat(TEXT("User.SmokeForwardSpeed"), 30.f);
			Swirl->SetVariableFloat(TEXT("User.SpawnRate"), 0.f);
			Swirl->RegisterComponent();
			QuadrantSwirlEmitters.Add(Swirl);
		}
	}

	RefreshGroundMistPlacement();
}

void AHedgeWhisperStele::RefreshGroundMistPlacement()
{
	const FVector SteleBase = GetActorLocation();
	const FBox2D Quad2D = GetQuadrantBounds2D();
	const FVector2D QuadExtent = Quad2D.GetExtent();
	const FVector2D QuadMid = Quad2D.GetCenter();
	const FVector QuadCenterWorld = FVector(ArenaCenterWorld).IsNearlyZero()
		? SteleBase
		: FVector(QuadMid.X, QuadMid.Y, SteleBase.Z);

	// 1) True 3D Volumetric Ground Fog with seamless cross-quadrant visual mingling:
	//    Gameplay authority (`GetQuadrantBounds2D` / `IsPointInOwnQuadrant`) stays STRICTLY 1280x1280 per quadrant,
	//    while ONLY the 2 inner visual edges extend +220 cm past RoomCenter.X / RoomCenter.Y so adjacent steles'
	//    billowing clouds weave seamlessly into each other across the central cross with ZERO bare stone gap!
	//    The 2 outer edges stay 12 cm inside the perimeter walls/roses so mist never leaks outside the courtyard.
	if (GroundMistMeshes.Num() >= 1 && GroundMistMeshes[0] && GroundMistMeshes[0]->GetStaticMesh())
	{
		const FBoxSphereBounds MeshBounds = GroundMistMeshes[0]->GetStaticMesh()->GetBounds();
		const FVector SafeExtent(
			FMath::Max(1.f, float(MeshBounds.BoxExtent.X)),
			FMath::Max(1.f, float(MeshBounds.BoxExtent.Y)),
			FMath::Max(1.f, float(MeshBounds.BoxExtent.Z)));

		const bool bPosX = (SteleIndex & 2u) != 0;
		const bool bPosY = (SteleIndex & 1u) != 0;
		const bool bHasArena = !FVector(ArenaCenterWorld).IsNearlyZero();
		constexpr double InnerOverlapCm = 220.0;
		constexpr double OuterInsetCm = 12.0;

		const double MinX = bHasArena ? (bPosX ? (Quad2D.Min.X - InnerOverlapCm) : (Quad2D.Min.X + OuterInsetCm)) : (SteleBase.X - 640.0);
		const double MaxX = bHasArena ? (bPosX ? (Quad2D.Max.X - OuterInsetCm) : (Quad2D.Max.X + InnerOverlapCm)) : (SteleBase.X + 640.0);
		const double MinY = bHasArena ? (bPosY ? (Quad2D.Min.Y - InnerOverlapCm) : (Quad2D.Min.Y + OuterInsetCm)) : (SteleBase.Y - 640.0);
		const double MaxY = bHasArena ? (bPosY ? (Quad2D.Max.Y - OuterInsetCm) : (Quad2D.Max.Y + InnerOverlapCm)) : (SteleBase.Y + 640.0);

		const FVector BoxCenter(0.5 * (MinX + MaxX), 0.5 * (MinY + MaxY), SteleBase.Z + 75.0);
		const FVector HalfExt(
			FMath::Max(300.f, float(0.5 * (MaxX - MinX))),
			FMath::Max(300.f, float(0.5 * (MaxY - MinY))),
			95.f);
		const FVector Scale = HalfExt / SafeExtent;

		// Strictly world-axis-aligned (Yaw = 0) so outer edges align flush with the perimeter hedge walls!
		GroundMistMeshes[0]->SetWorldLocationAndRotation(BoxCenter - FVector(MeshBounds.Origin) * Scale, FRotator::ZeroRotator);
		GroundMistMeshes[0]->SetWorldScale3D(Scale);

		if (GroundMistMIDs.IsValidIndex(0) && GroundMistMIDs[0])
		{
			const float SteleLocalX = FMath::Clamp(float((SteleBase.X - BoxCenter.X) / FMath::Max(1.0, MaxX - MinX)), -0.45f, 0.45f);
			const float SteleLocalY = FMath::Clamp(float((SteleBase.Y - BoxCenter.Y) / FMath::Max(1.0, MaxY - MinY)), -0.45f, 0.45f);
			// InnerSign points toward THIS quadrant's inner seam (+1 for -X/-Y quadrants, -1 for +X/+Y quadrants)
			const float InnerSignX = bPosX ? -1.f : 1.f;
			const float InnerSignY = bPosY ? -1.f : 1.f;
			GroundMistMIDs[0]->SetScalarParameterValue(TEXT("FlowSign"), SpinDirectionSign());
			GroundMistMIDs[0]->SetScalarParameterValue(TEXT("PhaseOffset"), float(SteleIndex) * 0.37f);
			GroundMistMIDs[0]->SetScalarParameterValue(TEXT("SteleLocalX"), SteleLocalX);
			GroundMistMIDs[0]->SetScalarParameterValue(TEXT("SteleLocalY"), SteleLocalY);
			GroundMistMIDs[0]->SetScalarParameterValue(TEXT("InnerSignX"), InnerSignX);
			GroundMistMIDs[0]->SetScalarParameterValue(TEXT("InnerSignY"), InnerSignY);
		}
	}

	// 2) Position 4 lightweight 3D swirl wisps around the sub-quadrant corners, tangentially aligned with stele spin!
	if (QuadrantSwirlEmitters.Num() == 4)
	{
		const float OffX = float(QuadExtent.X) * 0.46f;
		const float OffY = float(QuadExtent.Y) * 0.46f;
		const FVector2D CornerDirs[4] = {
			FVector2D(-OffX, -OffY), FVector2D(OffX, -OffY),
			FVector2D(OffX,  OffY),  FVector2D(-OffX, OffY)
		};
		const float Sign = SpinDirectionSign();
		for (int32 I = 0; I < 4; ++I)
		{
			if (UNiagaraComponent* Swirl = QuadrantSwirlEmitters[I].Get())
			{
				const FVector Pos = QuadCenterWorld + FVector(CornerDirs[I].X, CornerDirs[I].Y, 18.f);
				// Tangential clockwise/counter-clockwise flow around quadrant center
				const FVector Tangent(-CornerDirs[I].Y * Sign, CornerDirs[I].X * Sign, 0.f);
				const FRotator Rot(2.f, Tangent.Rotation().Yaw, 0.f);
				Swirl->SetWorldLocationAndRotation(Pos, Rot);
			}
		}
	}
}

void AHedgeWhisperStele::ApplyMistColorToVisuals(EWhisperSteleMistColor Color)
{
	const WhisperGarden::FMistPalette& P = WhisperGarden::PaletteFor(Color);
	for (int32 I = 0; I < GroundMistMIDs.Num(); ++I)
	{
		if (UMaterialInstanceDynamic* MID = GroundMistMIDs[I].Get())
		{
			MID->SetVectorParameterValue(TEXT("FogColor"), P.FogColor);
			MID->SetVectorParameterValue(TEXT("FogShadowColor"), P.ShadowColor);
			MID->SetVectorParameterValue(TEXT("FogTopColor"), P.TopColor);
			MID->SetScalarParameterValue(TEXT("EmissiveIntensity"), P.EmissiveIntensity);
		}
	}
	for (int32 I = 0; I < QuadrantSwirlEmitters.Num(); ++I)
	{
		if (UNiagaraComponent* Swirl = QuadrantSwirlEmitters[I].Get())
		{
			Swirl->SetVariableLinearColor(TEXT("User.Smoke Color"), P.GroundWispTint);
		}
	}
	if (MouthMistPlume)
	{
		MouthMistPlume->SetVariableLinearColor(TEXT("User.Smoke Color"), P.SmokeTint);
	}
	if (MistBeaconLight)
	{
		MistBeaconLight->SetLightColor(P.LightColor);
	}
	LastAppliedColor = Color;
	bMistColorAppliedOnce = true;
	CachedDustTintMode = -1;
}

void AHedgeWhisperStele::UpdateServerTickPolicy()
{
	if (WhisperGarden::IsDedicatedServerRuntime(this))
	{
		// On Dedicated Server, Active steles with no active quarter-turn have zero per-frame work -> 0.00 ms idle tick!
		const bool bNeedsServerTick = (StelePhase != EWhisperStelePhase::Active) || (Turn.Direction != 0);
		SetActorTickEnabled(bNeedsServerTick);
	}
	else
	{
		SetActorTickEnabled(true);
	}
}

void AHedgeWhisperStele::UpdateCollisionAndDamageState()
{
	const bool bSolid = (StelePhase == EWhisperStelePhase::Active || StelePhase == EWhisperStelePhase::Emerging);
	if (ShaftCollision)
	{
		ShaftCollision->SetCollisionEnabled(bSolid ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
		ShaftCollision->SetCanEverAffectNavigation(bSolid);
	}
	if (HasAuthority())
	{
		SetCanBeDamaged(bSolid && Health > 0.f);
	}
}

void AHedgeWhisperStele::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AHedgeWhisperStele, Turn);
	DOREPLIFETIME(AHedgeWhisperStele, Health);
	DOREPLIFETIME(AHedgeWhisperStele, MaxHealth);
	DOREPLIFETIME(AHedgeWhisperStele, MistColor);
	DOREPLIFETIME(AHedgeWhisperStele, StelePhase);
	DOREPLIFETIME(AHedgeWhisperStele, PhaseStartTime);
	DOREPLIFETIME(AHedgeWhisperStele, SpinBaseYaw);
	DOREPLIFETIME(AHedgeWhisperStele, SinkStartZ);
	DOREPLIFETIME(AHedgeWhisperStele, SpinOriginTime);
	DOREPLIFETIME(AHedgeWhisperStele, SteleIndex);
	DOREPLIFETIME(AHedgeWhisperStele, ArenaCenterWorld);
	DOREPLIFETIME(AHedgeWhisperStele, ArenaHalfExtentWorld);
	DOREPLIFETIME(AHedgeWhisperStele, bArenaCleared);
	DOREPLIFETIME(AHedgeWhisperStele, HitSerial);
}

double AHedgeWhisperStele::Clock() const
{
	const UWorld* World = GetWorld();
	const AGameStateBase* GS = World ? World->GetGameState() : nullptr;
	return GS ? GS->GetServerWorldTimeSeconds() : (World ? World->GetTimeSeconds() : 0.0);
}

void AHedgeWhisperStele::TurnQuarter(bool bClockwise)
{
	if (GetNetMode() == NM_Client || !HasAuthority() || !HasActorBegunPlay()) return;
	const double Now = Clock();
	if (Turn.Direction && Now - Turn.StartTime < WhisperGarden::TurnSeconds) return;
	Turn.FromQuarter = (Turn.FromQuarter + Turn.Direction + 4) % 4;
	Turn.Direction = bClockwise ? 1 : -1;
	Turn.StartTime = Now;
	UpdateServerTickPolicy();
	ForceNetUpdate();
	OnRep_Turn();
}

void AHedgeWhisperStele::OnRep_Turn()
{
	if (!HasActorBegunPlay() && !IsActorBeginningPlay()) return;
	if (!Turn.Direction)
	{
		return;
	}
	double Age = FMath::Max(0., Clock() - Turn.StartTime);
	if (GetNetMode() == NM_Client)
	{
		if (Age >= WhisperGarden::TurnSeconds) Age = 0.;
		LocalTurnStartSeconds = GetWorld()->GetTimeSeconds() - Age;
	}
	if (Age < WhisperGarden::TurnSeconds && !WhisperGarden::IsDedicatedServerRuntime(this) && Grinding)
	{
		Grinding->Play(float(Age));
	}
	UpdatePose(Age);
}

void AHedgeWhisperStele::OnRep_SteleState()
{
	if (!HasActorBegunPlay() && !IsActorBeginningPlay()) return;
	UpdateCollisionAndDamageState();

	const double WorldNow = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	const double ServerNow = Clock();
	if (GetNetMode() == NM_Client)
	{
		// Guard against out-of-order zero timestamps before PhaseStartTime / SpinOriginTime replicates!
		const double PhaseAge = (PhaseStartTime > 0.0) ? FMath::Clamp(ServerNow - PhaseStartTime, 0.0, 30.0) : 0.0;
		LocalPhaseStartSeconds = WorldNow - PhaseAge;
		const double SpinAge = (SpinOriginTime > 0.0) ? FMath::Max(0.0, ServerNow - SpinOriginTime) : 0.0;
		LocalSpinOriginSeconds = WorldNow - SpinAge;
	}
	else
	{
		LocalPhaseStartSeconds = PhaseStartTime;
		LocalSpinOriginSeconds = SpinOriginTime;
	}

	if (!WhisperGarden::IsDedicatedServerRuntime(this))
	{
		RefreshGroundMistPlacement();
		if (!bMistColorAppliedOnce || LastAppliedColor != MistColor)
		{
			ApplyMistColorToVisuals(MistColor);
		}
		if (StelePhase != LastAppliedPhase)
		{
			if ((StelePhase == EWhisperStelePhase::Sinking || StelePhase == EWhisperStelePhase::Emerging) && Grinding && PhaseStartTime > 0.0)
			{
				const double PhaseDur = (StelePhase == EWhisperStelePhase::Sinking) ? double(SinkDurationSeconds) : double(EmergeDurationSeconds);
				const double Elapsed = FMath::Max(0.0, ServerNow - PhaseStartTime);
				if (Elapsed < PhaseDur - 0.1)
				{
					Grinding->Play(float(Elapsed));
				}
			}
			LastAppliedPhase = StelePhase;
		}
	}
}

void AHedgeWhisperStele::OnRep_HitSerial()
{
	if (!WhisperGarden::IsDedicatedServerRuntime(this))
	{
		HitFlashAlpha = 1.f;
	}
}

float AHedgeWhisperStele::TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer)
{
	if (!HasAuthority() || !CanBeDamaged() || !IsCombatTargetable())
	{
		return 0.f;
	}
	if (!FMath::IsFinite(Damage) || Damage <= 0.f)
	{
		return 0.f;
	}
	if (Causer == this)
	{
		return 0.f;
	}

	APawn* Attacker = EventInstigator ? EventInstigator->GetPawn() : nullptr;
	if (!Attacker) Attacker = Cast<APawn>(Causer);
	const UDamageType* DamageType = Event.DamageTypeClass ? Event.DamageTypeClass->GetDefaultObject<UDamageType>() : nullptr;
	const float Mitigated = CombatFormulaRuntime::MitigateMonster(this, Damage, DamageType, Attacker);
	if (Mitigated <= 0.f)
	{
		return 0.f;
	}

	const float Applied = FMath::Min(Mitigated, Health);
	Health = FMath::Max(0.f, Health - Applied);
	++HitSerial;
	OnRep_HitSerial();

	if (Combat)
	{
		Combat->ReceiveHit(Applied, Attacker);
	}

	if (Health <= 0.f)
	{
		// Lock exact current Yaw & Z cleanly (even if burst down mid-Emerging!) and sink underground to regenerate!
		const double Now = Clock();
		if (StelePhase == EWhisperStelePhase::Emerging)
		{
			const float EmAlpha = FMath::Clamp(float(FMath::Max(0.0, Now - PhaseStartTime) / FMath::Max(0.1f, EmergeDurationSeconds)), 0.f, 1.f);
			const float EmSmooth = EmAlpha * EmAlpha * (3.f - 2.f * EmAlpha);
			SinkStartZ = FMath::Lerp(WhisperGarden::EmergedStoneZ - SinkDepthCm, WhisperGarden::EmergedStoneZ, EmSmooth);
			SpinBaseYaw = FMath::Fmod(SpinBaseYaw + SpinDirectionSign() * 16.f * (EmAlpha * EmAlpha), 360.f);
		}
		else
		{
			SinkStartZ = WhisperGarden::EmergedStoneZ;
			const double SpinElapsed = FMath::Max(0.0, Now - SpinOriginTime);
			SpinBaseYaw = FMath::Fmod(SpinBaseYaw + SpinDirectionSign() * ContinuousSpinDegPerSec * float(SpinElapsed), 360.f);
		}
		SpinOriginTime = Now;
		StelePhase = EWhisperStelePhase::Sinking;
		PhaseStartTime = Now;
		UpdateCollisionAndDamageState();
		UpdateServerTickPolicy();
		OnRep_SteleState();
		UE_LOG(LogTemp, Display, TEXT("[HedgeWhisperStele] Stele#%u (%s) depleted -> Sinking underground from Z=%.1f for %.1fs recovery."),
			SteleIndex, *GetDisplayNameForColor(MistColor).ToString(), SinkStartZ, UndergroundRegenDurationSeconds);
	}
	else
	{
		Super::TakeDamage(Applied, Event, EventInstigator, Causer);
	}

	ForceNetUpdate();
	return Applied;
}

void AHedgeWhisperStele::UpdateDust(double Yaw, float Speed, bool bUseMistTint)
{
	if (!Smoke) return;
	if (Speed <= 0.f)
	{
		if (CachedDustSpeed > 0.f)
		{
			for (auto& Vent : Vents)
			{
				if (Vent)
				{
					Vent->SetVariableFloat(TEXT("User.SpawnRate"), 0.f);
					Vent->Deactivate();
				}
			}
			CachedDustSpeed = 0.f;
		}
		return;
	}
	const bool bJustCreatedVents = Vents.IsEmpty();
	if (bJustCreatedVents)
	{
		for (int32 I = 0; I < WhisperGarden::VentCount; ++I)
		{
			UNiagaraComponent* Vent = NewObject<UNiagaraComponent>(this);
			Vent->SetupAttachment(RootComponent);
			Vent->SetAutoActivate(false);
			Vent->SetAutoDestroy(false);
			Vent->SetAsset(Smoke);
			Vent->SetCastShadow(false);
			Vent->SetCullDistance(3200.f);
			Vent->SetReceivesDecals(false);
			Vent->SetVisibleInRayTracing(false);
			Vent->bAffectDistanceFieldLighting = false;
			Vent->SetVariableFloat(TEXT("User.SmokeSpreadScale"), 2.35f);
			Vent->SetVariableFloat(TEXT("User.SmokeTailBlend"), 0.18f);
			Vent->SetVariableFloat(TEXT("User.SightProtection"), 0.f);
			Vent->SetVariableVec3(TEXT("User.SmokeDrift"), FVector(2.f, -1.f, 2.f));
			Vent->RegisterComponent();
			Vents.Add(Vent);
		}
	}
	const int8 TintMode = bUseMistTint ? int8(MistColor) : 3;
	const bool bColorDirty = bJustCreatedVents || (TintMode != CachedDustTintMode);
	const bool bSpeedDirty = bJustCreatedVents || (FMath::Abs(Speed - CachedDustSpeed) > 1e-3f);
	const FLinearColor VentColor = bUseMistTint
		? WhisperGarden::PaletteFor(MistColor).SmokeTint
		: FLinearColor(0.64f, 0.52f, 0.37f, 0.48f);
	const float DirSign = Turn.Direction != 0 ? float(Turn.Direction) : SpinDirectionSign();
	for (int32 I = 0; I < Vents.Num(); ++I)
	{
		UNiagaraComponent* Vent = Vents[I].Get();
		if (!Vent) continue;
		const FRotator R(0., GetActorRotation().Yaw + Yaw + I * 90. + 13., 0.);
		Vent->SetWorldLocationAndRotation(
			GetActorLocation() + R.Vector() * 54. + FVector(0., 0., 8.),
			FRotator(4., R.Yaw + DirSign * 34., 0.));
		if (bColorDirty)
		{
			Vent->SetVariableLinearColor(TEXT("User.Smoke Color"), VentColor);
		}
		if (bSpeedDirty)
		{
			Vent->SetVariableFloat(TEXT("User.SmokeScale"), 0.48f + 0.34f * Speed);
			Vent->SetVariableFloat(TEXT("User.SmokeForwardSpeed"), 46.f + 44.f * Speed);
			Vent->SetVariableFloat(TEXT("User.SpawnRate"), Speed * (I % 2 ? 16.f : 22.f));
		}
		if (!Vent->IsActive()) Vent->Activate(true);
	}
	CachedDustTintMode = TintMode;
	CachedDustSpeed = Speed;
}

void AHedgeWhisperStele::UpdatePose(double Age)
{
	const double T = FMath::Clamp(Age / WhisperGarden::TurnSeconds, 0., 1.);
	const double Yaw = 90. * (Turn.FromQuarter + Turn.Direction * T * T * (3. - 2. * T));
	Stone->SetRelativeRotation(FRotator(0., Yaw, 0.));
	UpdateDust(Yaw, float(4. * T * (1. - T)), false);
	if (T >= 1. && HasAuthority() && GetNetMode() != NM_Client && Turn.Direction)
	{
		Turn.FromQuarter = (Turn.FromQuarter + Turn.Direction + 4) % 4;
		Turn.Direction = 0;
		Turn.StartTime = 0.;
		UpdateServerTickPolicy();
		ForceNetUpdate();
	}
}

void AHedgeWhisperStele::UpdateMouthAndGroundMist(float DeltaSeconds, float TargetWeight)
{
	CurrentMistWeight = FMath::FInterpTo(CurrentMistWeight, TargetWeight, DeltaSeconds, TargetWeight > CurrentMistWeight ? 1.8f : 2.8f);
	if (FMath::Abs(CurrentMistWeight - TargetWeight) < 0.004f)
	{
		CurrentMistWeight = TargetWeight;
	}

	const float HitBoost = 1.f + 0.35f * HitFlashAlpha;
	// 1) True 3D Volumetric quadrant fog (M_WhisperQuadrantVolumeFog) — dirty-cached to prevent 120Hz RenderThread churn
	const float Density = FloorMistDensity * CurrentMistWeight;
	if (FMath::Abs(Density - CachedFogDensity) > 1e-3f)
	{
		CachedFogDensity = Density;
		for (int32 I = 0; I < GroundMistMIDs.Num(); ++I)
		{
			if (UMaterialInstanceDynamic* MID = GroundMistMIDs[I].Get())
			{
				MID->SetScalarParameterValue(TEXT("FogOverallDensity"), Density);
				if (GroundMistMeshes.IsValidIndex(I) && GroundMistMeshes[I])
				{
					const bool bVisible = Density > 0.005f;
					if (GroundMistMeshes[I]->IsVisible() != bVisible)
					{
						GroundMistMeshes[I]->SetVisibility(bVisible);
					}
				}
			}
		}
	}

	// 2) Lightweight 3D ground-drifting Niagara swirl wisps
	const bool bEmitSwirl = CurrentMistWeight > 0.04f && LocalMistDensity > 0.01f;
	const float SwirlRate = bEmitSwirl ? (3.2f * LocalMistDensity * CurrentMistWeight) : 0.f;
	if (FMath::Abs(SwirlRate - CachedSwirlRate) > 1e-3f)
	{
		CachedSwirlRate = SwirlRate;
		for (int32 I = 0; I < QuadrantSwirlEmitters.Num(); ++I)
		{
			if (UNiagaraComponent* Swirl = QuadrantSwirlEmitters[I].Get())
			{
				Swirl->SetVariableFloat(TEXT("User.SpawnRate"), SwirlRate);
				if (bEmitSwirl && !Swirl->IsActive()) Swirl->Activate(true);
				else if (!bEmitSwirl && Swirl->IsActive()) Swirl->Deactivate();
			}
		}
	}

	if (MouthMistPlume)
	{
		const bool bEmitMouth = CurrentMistWeight > 0.04f;
		const float MouthRate = bEmitMouth ? (22.f * CurrentMistWeight) : 0.f;
		const float MouthScale = 0.56f + 0.22f * CurrentMistWeight;
		if (FMath::Abs(MouthRate - CachedMouthRate) > 1e-3f || FMath::Abs(MouthScale - CachedMouthScale) > 1e-3f)
		{
			CachedMouthRate = MouthRate;
			CachedMouthScale = MouthScale;
			MouthMistPlume->SetVariableFloat(TEXT("User.SpawnRate"), MouthRate);
			MouthMistPlume->SetVariableFloat(TEXT("User.SmokeScale"), MouthScale);
		}
		if (bEmitMouth && !MouthMistPlume->IsActive()) MouthMistPlume->Activate(true);
		else if (!bEmitMouth && MouthMistPlume->IsActive()) MouthMistPlume->Deactivate();
	}

	if (MouthBreathVeil)
	{
		// M_WG3_Breath uses a hardcoded pale cyan-green shader; show it ONLY on Green steles so
		// Red & Purple steles emit pure color-matched Niagara smoke without a greenish mouth puff!
		const bool bShowBreath = (CurrentMistWeight > 0.05f) && (MistColor == EWhisperSteleMistColor::Green);
		if (MouthBreathVeil->IsVisible() != bShowBreath)
		{
			MouthBreathVeil->SetVisibility(bShowBreath);
		}
	}

	if (MistBeaconLight)
	{
		const float LightInt = 10.f * CurrentMistWeight * HitBoost;
		if (FMath::Abs(LightInt - CachedLightIntensity) > 1e-3f)
		{
			CachedLightIntensity = LightInt;
			MistBeaconLight->SetIntensity(LightInt);
			const bool bShowLight = LightInt > 0.15f;
			if (MistBeaconLight->IsVisible() != bShowLight)
			{
				MistBeaconLight->SetVisibility(bShowLight);
			}
		}
	}
}

void AHedgeWhisperStele::UpdateSteleVisuals(float DeltaSeconds, double Now)
{
	if (!Stone) return;

	const double TimeBase = bUsePreviewClock
		? double(PreviewSpinAgeSeconds)
		: ((GetNetMode() == NM_Client)
			? (GetWorld() ? GetWorld()->GetTimeSeconds() : Now)
			: Now);
	const double PhaseAge = bUsePreviewClock
		? double(PreviewPhaseAgeSeconds)
		: FMath::Max(0.0, TimeBase - (GetNetMode() == NM_Client ? LocalPhaseStartSeconds : PhaseStartTime));
	const double SpinAge = bUsePreviewClock
		? double(PreviewSpinAgeSeconds)
		: FMath::Max(0.0, TimeBase - (GetNetMode() == NM_Client ? LocalSpinOriginSeconds : SpinOriginTime));

	float TargetZ = WhisperGarden::EmergedStoneZ;
	float TargetYaw = SpinBaseYaw;
	float DustSpeed = 0.f;
	bool bDustUseMistTint = true;
	float TargetMistWeight = 0.f;
	float SeismicRumble = 0.f;

	switch (StelePhase)
	{
	case EWhisperStelePhase::Active:
	{
		TargetYaw = FMath::Fmod(SpinBaseYaw + SpinDirectionSign() * ContinuousSpinDegPerSec * float(SpinAge), 360.f);
		TargetZ = WhisperGarden::EmergedStoneZ;
		DustSpeed = 0.42f;
		bDustUseMistTint = true;
		TargetMistWeight = 1.0f;
		break;
	}
	case EWhisperStelePhase::Sinking:
	{
		// Smooth C1 deceleration of rotation + heavy seismic rumble while sinking fully underground!
		const float Alpha = FMath::Clamp(float(PhaseAge / FMath::Max(0.1f, SinkDurationSeconds)), 0.f, 1.f);
		const float Smooth = Alpha * Alpha * (3.f - 2.f * Alpha);
		const float DecelSpin = 12.f * (1.f - FMath::Square(1.f - Alpha));
		TargetZ = FMath::Lerp(SinkStartZ, WhisperGarden::EmergedStoneZ - SinkDepthCm, Smooth);
		TargetYaw = FMath::Fmod(SpinBaseYaw + SpinDirectionSign() * DecelSpin, 360.f);
		DustSpeed = 1.0f - 0.35f * Alpha;
		bDustUseMistTint = false;
		TargetMistWeight = 0.f;
		SeismicRumble = 1.75f * FMath::Sin(Alpha * PI);
		break;
	}
	case EWhisperStelePhase::UndergroundRegen:
	{
		TargetZ = WhisperGarden::EmergedStoneZ - SinkDepthCm;
		TargetYaw = SpinBaseYaw;
		DustSpeed = 0.f;
		bDustUseMistTint = false;
		TargetMistWeight = 0.f;
		break;
	}
	case EWhisperStelePhase::Emerging:
	{
		// Smooth C1 spin-up (exit velocity 32/1.75 ≈ 18°/s matching Active 16°/s!) + seismic emergence rumble!
		const float Alpha = FMath::Clamp(float(PhaseAge / FMath::Max(0.1f, EmergeDurationSeconds)), 0.f, 1.f);
		const float Smooth = Alpha * Alpha * (3.f - 2.f * Alpha);
		const float AccelSpin = 16.f * (Alpha * Alpha);
		TargetZ = FMath::Lerp(WhisperGarden::EmergedStoneZ - SinkDepthCm, WhisperGarden::EmergedStoneZ, Smooth);
		TargetYaw = FMath::Fmod(SpinBaseYaw + SpinDirectionSign() * AccelSpin, 360.f);
		DustSpeed = 0.95f * (1.f - 0.3f * Alpha);
		bDustUseMistTint = true;
		TargetMistWeight = Smooth * 0.85f;
		SeismicRumble = 1.55f * FMath::Sin(Alpha * PI);
		break;
	}
	}

	// Combine weapon hit impact shudder with seismic sink/emerge rumble.
	FVector ShakeOffset = FVector::ZeroVector;
	if (HitFlashAlpha > 0.f)
	{
		HitFlashAlpha = FMath::Max(0.f, HitFlashAlpha - DeltaSeconds * 5.2f);
	}
	const float TotalMag = 3.2f * HitFlashAlpha + SeismicRumble;
	if (TotalMag > 0.01f)
	{
		const float Phase = float(TimeBase * 68.0);
		ShakeOffset = FVector(FMath::Sin(Phase) * TotalMag, FMath::Cos(Phase * 1.37f) * TotalMag, 0.f);
	}

	CurrentSpinYaw = TargetYaw;
	CurrentStoneZ = TargetZ;
	Stone->SetRelativeLocation(FVector(ShakeOffset.X, ShakeOffset.Y, TargetZ));
	Stone->SetRelativeRotation(FRotator(0.f, TargetYaw, 0.f));

	const bool bShowStone = (StelePhase != EWhisperStelePhase::UndergroundRegen);
	if (Stone->IsVisible() != bShowStone)
	{
		Stone->SetVisibility(bShowStone);
	}

	UpdateDust(TargetYaw, DustSpeed, bDustUseMistTint);
	UpdateMouthAndGroundMist(DeltaSeconds, TargetMistWeight);
}

void AHedgeWhisperStele::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const double Now = Clock();

	// Authoritative sink -> underground full-HP regeneration -> re-emerge (random color) state transitions.
	if (HasAuthority())
	{
		const double PhaseAge = FMath::Max(0.0, Now - PhaseStartTime);
		if (StelePhase == EWhisperStelePhase::Sinking && PhaseAge >= SinkDurationSeconds)
		{
			SpinBaseYaw = FMath::Fmod(SpinBaseYaw + SpinDirectionSign() * 12.f, 360.f);
			StelePhase = EWhisperStelePhase::UndergroundRegen;
			PhaseStartTime = Now;
			Health = 0.f;
			UpdateCollisionAndDamageState();
			ForceNetUpdate();
			OnRep_SteleState();
		}
		else if (StelePhase == EWhisperStelePhase::UndergroundRegen)
		{
			const float RegenFrac = FMath::Clamp(float(PhaseAge / FMath::Max(1.f, UndergroundRegenDurationSeconds)), 0.f, 1.f);
			// Quantize replicated Health to 5% increments while invisible underground to avoid 60Hz net churn.
			const float QuantizedHP = FMath::FloorToFloat(RegenFrac * 20.f) * (MaxHealth * 0.05f);
			if (!FMath::IsNearlyEqual(Health, QuantizedHP, 0.1f))
			{
				Health = QuantizedHP;
			}
			if (RegenFrac >= 1.f)
			{
				Health = MaxHealth;
				if (bRandomizeColorOnEmerge)
				{
					FRandomStream EmergeRng(int32(uint32(GetUniqueID()) ^ uint32(FMath::Rand()) ^ uint32(FMath::FloorToInt(Now * 100.0))));
					MistColor = PickRandomMistColor(EmergeRng);
				}
				StelePhase = EWhisperStelePhase::Emerging;
				PhaseStartTime = Now;
				UpdateCollisionAndDamageState();
				ForceNetUpdate();
				OnRep_SteleState();
				UE_LOG(LogTemp, Display, TEXT("[HedgeWhisperStele] Stele#%u full HP recovered -> Emerging as random color %s."),
					SteleIndex, *GetDisplayNameForColor(MistColor).ToString());
			}
		}
		else if (StelePhase == EWhisperStelePhase::Emerging && PhaseAge >= EmergeDurationSeconds)
		{
			SpinBaseYaw = FMath::Fmod(SpinBaseYaw + SpinDirectionSign() * 16.f, 360.f);
			SpinOriginTime = Now;
			StelePhase = EWhisperStelePhase::Active;
			PhaseStartTime = Now;
			UpdateCollisionAndDamageState();
			UpdateServerTickPolicy();
			ForceNetUpdate();
			OnRep_SteleState();
		}
	}

	if (!WhisperGarden::IsDedicatedServerRuntime(this))
	{
		if (Turn.Direction != 0)
		{
			UpdatePose(GetNetMode() == NM_Client
				? GetWorld()->GetTimeSeconds() - LocalTurnStartSeconds
				: Now - Turn.StartTime);
		}
		else
		{
			UpdateSteleVisuals(DeltaSeconds, Now);
		}
	}
	else if (Turn.Direction != 0)
	{
		// Keep legacy authoritative turn completion on dedicated servers if ever triggered.
		UpdatePose(Now - Turn.StartTime);
	}
}
