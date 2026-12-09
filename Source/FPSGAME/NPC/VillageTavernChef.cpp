#include "VillageTavernChef.h"
#include "ResidentConversation.h"
#include "TavernChefAnimInstance.h"
#include "VillageArtisanAppearance.h"
#include "VillageResidentDetail.h"
#include "../UI/ResidentHighlightSubsystem.h"
#include "../WorldGeneration/HillsTavernCookingStation.h"
#include "../WorldGeneration/HillsTavernInterior.h"

#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"

namespace
{
const FSoftObjectPath ChefMeshPath(TEXT("/Game/Characters/VillageChefNPC20261207/SK_VillageChef_R1.SK_VillageChef_R1"));
const FSoftObjectPath ChefArmsCrossedPath(TEXT("/Game/Characters/VillageChefNPC20261207/Animations/A_Chef_ArmsCrossedLook.A_Chef_ArmsCrossedLook"));
const FSoftObjectPath ChefApproveNodPath(TEXT("/Game/Characters/VillageChefNPC20261207/Animations/A_Chef_ApproveNod.A_Chef_ApproveNod"));
const FSoftObjectPath ChefKitchenStrollPath(TEXT("/Game/Characters/VillageChefNPC20261207/Animations/A_Chef_KitchenStroll.A_Chef_KitchenStroll"));

static int32 GTavernChefMinLOD = 1;
static FAutoConsoleVariableRef CVarTavernChefMinLOD(
	TEXT("fps.Tavern.ChefMinLOD"),
	GTavernChefMinLOD,
	TEXT("Minimum skeletal LOD for Tavern Chef body (1 = balanced ~43% LOD1 [default], 0 = full LOD0)."),
	ECVF_Default);

struct FChefPatrolStation
{
	FVector LocalPos;
	float LocalYaw;
	float DwellSec;
	int32 ActionEven;   // 0 = ArmsCrossedLook, 1 = ApproveNod
	int32 ActionOdd;
	float ActionStartOffsetSec;
	float ActionDurationSec;
};

// Verified obstacle-free 1F East Kitchen inspection circuit inside HallRoadR3 open floor X in [308,442], Y in [455,560], Z=-1.5.
// All 3 stations remain clear of East-wall AHillsTavernCookingStation (561, 455), North-wall WashStand (308, 772),
// Pantry (499, 782), Hearth (615, 79), and stay <= 256 cm from the workbench (inside 380 cm talk reach).
static const FChefPatrolStation GKitchenStations[3] = {
	// S0: North-West Kitchen Survey (home spawn) -> proud arms-crossed kitchen & doorway survey
	{ FVector(415.0, 560.0, -1.5), -145.f, 12.2f, 0, 0, 2.6f, 6.0f },
	// S1: East-Wall Cooking Workbench Front -> faces East (+X) directly at carving board & simmering stockpot, nods approvingly
	{ FVector(442.0, 455.0, -1.5),    0.f,  9.6f, 1, 1, 2.4f, 3.6f },
	// S2: West Kitchen / Passing Window Center -> surveys taproom pass-through & kitchen aisle (alternates ArmsCrossed & ApproveNod)
	{ FVector(308.0, 495.0, -1.5),  -80.f, 12.0f, 0, 1, 2.6f, 6.0f },
};

constexpr float PatrolStrollAvgSpeedCmS = 92.f;
constexpr float PatrolPivotSec = 0.55f;
constexpr float CatchUpSpeedCmS = 112.f;

struct FChefPatrolSample
{
	FVector LocalPos = FVector::ZeroVector;
	float LocalYaw = -135.f;
	float WalkAlpha = 0.f;
	float WalkSpeedCmS = 0.f;
	int32 ActionIndex = INDEX_NONE;
	float ActionTime = 0.f;
	float ActionAlpha = 0.f;
};

double GetChefSyncTime(const UWorld* World)
{
	if (!World) return 0.0;
	if (const AGameStateBase* GS = World->GetGameState())
	{
		return FMath::Max(GS->GetServerWorldTimeSeconds(), 0.0);
	}
	return FMath::Max(World->GetTimeSeconds(), 0.0);
}

// Smoothstep s(u) = 3u^2 - 2u^3, derivative ds/du = 6u(1-u) -> exact ground velocity for zero foot slide!
FORCEINLINE float SmoothStep01(float U)
{
	U = FMath::Clamp(U, 0.f, 1.f);
	return U * U * (3.f - 2.f * U);
}

FORCEINLINE float SmoothStepDeriv01(float U)
{
	U = FMath::Clamp(U, 0.f, 1.f);
	return 6.f * U * (1.f - U);
}

FChefPatrolSample EvaluateKitchenPatrol(double ServerTimeSec)
{
	// Compute exact leg travel durations from station geometry
	float WalkDur[3];
	float LegTotal[3];
	double CycleTotal = 0.0;
	for (int32 I = 0; I < 3; ++I)
	{
		const int32 Next = (I + 1) % 3;
		const float Dist = static_cast<float>(FVector::Dist2D(GKitchenStations[I].LocalPos, GKitchenStations[Next].LocalPos));
		WalkDur[I] = FMath::Max(Dist / PatrolStrollAvgSpeedCmS, 1.15f);
		LegTotal[I] = GKitchenStations[I].DwellSec + PatrolPivotSec + WalkDur[I] + PatrolPivotSec;
		CycleTotal += static_cast<double>(LegTotal[I]);
	}

	const double SafeTime = FMath::Max(ServerTimeSec, 0.0);
	const int64 CycleIdx = FMath::FloorToInt64(SafeTime / CycleTotal);
	float T = static_cast<float>(SafeTime - static_cast<double>(CycleIdx) * CycleTotal);

	int32 Leg = 0;
	while (Leg < 2 && T >= LegTotal[Leg])
	{
		T -= LegTotal[Leg];
		++Leg;
	}

	const FChefPatrolStation& Cur = GKitchenStations[Leg];
	const FChefPatrolStation& Nxt = GKitchenStations[(Leg + 1) % 3];
	const FVector Delta = Nxt.LocalPos - Cur.LocalPos;
	const float Dist = static_cast<float>(Delta.Size2D());
	const float TravelYaw = static_cast<float>(FMath::RadiansToDegrees(FMath::Atan2(Delta.Y, Delta.X)));

	FChefPatrolSample Out;
	// Phase 1: Dwell at current station (perform ArmsCrossedLook or ApproveNod cleanly centered in dwell)
	if (T < Cur.DwellSec)
	{
		Out.LocalPos = Cur.LocalPos;
		Out.LocalYaw = Cur.LocalYaw;
		Out.WalkAlpha = 0.f;
		Out.WalkSpeedCmS = 0.f;

		const int32 ChosenAction = ((CycleIdx & 1LL) == 0LL) ? Cur.ActionEven : Cur.ActionOdd;
		const float ClipLen = (ChosenAction == 0) ? 6.0f : 3.6f;
		const float LocalActT = T - Cur.ActionStartOffsetSec;
		if (LocalActT >= 0.f && LocalActT <= ClipLen)
		{
			Out.ActionIndex = ChosenAction;
			Out.ActionTime = LocalActT;
			Out.ActionAlpha = 1.f;
		}
		return Out;
	}
	T -= Cur.DwellSec;

	// Phase 2: Depart pivot toward travel heading (subtle stepping feet avoid stiff statue rotation)
	if (T < PatrolPivotSec)
	{
		const float U = T / PatrolPivotSec;
		const float YawDiff = FMath::FindDeltaAngleDegrees(Cur.LocalYaw, TravelYaw);
		Out.LocalPos = Cur.LocalPos;
		Out.LocalYaw = Cur.LocalYaw + YawDiff * SmoothStep01(U);
		const float TurnIntensity = FMath::Clamp(FMath::Abs(YawDiff) / 65.f, 0.f, 1.f);
		Out.WalkAlpha = FMath::Sin(PI * U) * 0.42f * TurnIntensity;
		Out.WalkSpeedCmS = FMath::Lerp(38.f, 70.f, TurnIntensity);
		return Out;
	}
	T -= PatrolPivotSec;

	// Phase 3: Unhurried inspection stroll along open kitchen floor (exact analytical velocity -> zero foot slide!)
	if (T < WalkDur[Leg])
	{
		const float U = T / WalkDur[Leg];
		const float S = SmoothStep01(U);
		const float InstSpeed = (Dist / WalkDur[Leg]) * SmoothStepDeriv01(U);
		Out.LocalPos = FMath::Lerp(Cur.LocalPos, Nxt.LocalPos, S);
		Out.LocalYaw = TravelYaw;
		// Keep walk pose full through middle of stride, easing cleanly at departure & arrival
		const float EdgeRamp = FMath::Min(FMath::Clamp(U / 0.16f, 0.f, 1.f), FMath::Clamp((1.f - U) / 0.18f, 0.f, 1.f));
		Out.WalkAlpha = FMath::Max(EdgeRamp, 0.35f);
		Out.WalkSpeedCmS = FMath::Clamp(InstSpeed, 42.f, 155.f);
		return Out;
	}
	T -= WalkDur[Leg];

	// Phase 4: Arrive pivot into station inspection heading
	{
		const float U = FMath::Clamp(T / PatrolPivotSec, 0.f, 1.f);
		const float YawDiff = FMath::FindDeltaAngleDegrees(TravelYaw, Nxt.LocalYaw);
		Out.LocalPos = Nxt.LocalPos;
		Out.LocalYaw = TravelYaw + YawDiff * SmoothStep01(U);
		const float TurnIntensity = FMath::Clamp(FMath::Abs(YawDiff) / 65.f, 0.f, 1.f);
		Out.WalkAlpha = FMath::Sin(PI * U) * 0.42f * TurnIntensity;
		Out.WalkSpeedCmS = FMath::Lerp(38.f, 70.f, TurnIntensity);
		return Out;
	}
}

FChefPatrolSample EvaluateStationarySchedule(double ServerTimeSec)
{
	// Pre-refit shell or standalone preview fallback: cycle ArmsCrossedLook & ApproveNod smoothly in place
	constexpr double PeriodSec = 14.0;
	const double SafeTime = FMath::Max(ServerTimeSec, 0.0);
	const int64 CycleIdx = FMath::FloorToInt64(SafeTime / PeriodSec);
	const float LocalT = static_cast<float>(SafeTime - static_cast<double>(CycleIdx) * PeriodSec);

	FChefPatrolSample Out;
	const int32 ActionIdx = ((CycleIdx & 1LL) == 0LL) ? 0 : 1;
	const float ClipLen = (ActionIdx == 0) ? 6.0f : 3.6f;
	const float ActT = LocalT - 2.5f;
	if (ActT >= 0.f && ActT <= ClipLen)
	{
		Out.ActionIndex = ActionIdx;
		Out.ActionTime = ActT;
		Out.ActionAlpha = 1.f;
	}
	return Out;
}

void ApplyChefDetailVisibilityAndTick(const bool bActive, USkeletalMeshComponent* Body)
{
	if (!Body) return;
	const bool bHasMesh = (Body->GetSkeletalMeshAsset() != nullptr);
	Body->SetVisibility(bActive);
	Body->SetHiddenInGame(!bActive);
	Body->bPauseAnims = !bActive;
	Body->SetComponentTickEnabled(bActive && bHasMesh);
	if (bActive && bHasMesh && Body->IsRegistered() && !Body->IsRunningParallelEvaluation())
	{
		Body->TickAnimation(0.0f, false);
		Body->RefreshBoneTransforms();
		Body->UpdateComponentToWorld();
	}
}
} // namespace

FTransform AVillageTavernChef::GetStandingTransform(const AActor& TavernShell)
{
	// Stands in the Tavern 1F East Kitchen beside the East-wall AHillsTavernCookingStation (HallRoadR3 (561, 455, -2.0)):
	// post-refit S0 (415, 560, -1.5, yaw=-145) / pre-refit (475, 243, -1.5, yaw=-135), facing Southwest toward the kitchen doorway
	// and players approaching the workbench, with full clearance from relocated North-wall WashStand (308, 772), Pantry (499, 782),
	// Hearth (615, 79), and the open East-wall workbench aisle.
	const bool bRefit = TavernShell.ActorHasTag(TEXT("VillageTavern.HallRoadR3"));
	const FVector Standing = bRefit ? FVector(415., 560., -1.5) : FVector(475., 243., -1.5);
	const float LocalYaw = bRefit ? -145.f : -135.f;
	return FTransform(FRotator(0., LocalYaw, 0.), Standing) * TavernShell.GetActorTransform();
}

AVillageTavernChef::AVillageTavernChef()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = true;
	bReplicates = true;
	SetReplicateMovement(false);
	SetNetUpdateFrequency(1.f);
	SetMinNetUpdateFrequency(0.5f);
	SetCanBeDamaged(false);
	Tags.Append({
		TEXT("NPC"),
		TEXT("Friendly"),
		TEXT("VillageTavernChef"),
		TEXT("VillageResident.NoRayTracing"),
		TEXT("VillageResident.AlwaysURO"),
	});

	auto* Feet = CreateDefaultSubobject<USceneComponent>(TEXT("StandingPoint"));
	SetRootComponent(Feet);

	auto* Capsule = CreateDefaultSubobject<UCapsuleComponent>(TEXT("StandingCapsule"));
	Capsule->SetupAttachment(Feet);
	Capsule->InitCapsuleSize(32.f, 91.f);
	Capsule->SetRelativeLocation(FVector(0., 0., 91.));
	Capsule->SetCollisionObjectType(ECC_WorldDynamic);
	Capsule->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Capsule->SetCollisionResponseToAllChannels(ECR_Ignore);
	Capsule->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
	Capsule->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	Capsule->SetGenerateOverlapEvents(false);
	Capsule->SetCanEverAffectNavigation(false);

	Body = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("TavernChefBody"));
	Body->SetupAttachment(Feet);
	// Imported R4 body faces mesh +Y; rotate -90 deg so actor +X faces forward cleanly.
	Body->SetRelativeRotation(FRotator(0., FResidentConversationFacing::RestYaw, 0.));
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Body->SetGenerateOverlapEvents(false);
	Body->SetCanEverAffectNavigation(false);
	Body->SetReceivesDecals(false);
	Body->SetVisibleInRayTracing(false);
	Body->SetCastShadow(false);
	Body->bAffectDistanceFieldLighting = false;
	Body->bComponentUseFixedSkelBounds = true;
	Body->bEnableUpdateRateOptimizations = true;
	Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	Body->LDMaxDrawDistance = 2400.f;
}

void AVillageTavernChef::TryBindTavernShell()
{
	if (bShellChecked) return;
	UWorld* World = GetWorld();
	if (!World) return;

	const FVector MyLoc = GetActorLocation();
	AActor* BestShell = nullptr;
	double BestDistSq = FMath::Square(1600.0);
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		AActor* Cand = *It;
		if (!IsValid(Cand) || !Cand->ActorHasTag(TEXT("VillageTavern.Site"))) continue;
		const double DistSq = FVector::DistSquared(MyLoc, Cand->GetActorLocation());
		if (DistSq < BestDistSq)
		{
			BestDistSq = DistSq;
			BestShell = Cand;
		}
	}

	if (BestShell)
	{
		bShellChecked = true;
		TavernShellTransform = BestShell->GetActorTransform();
		bPatrolEnabled = BestShell->ActorHasTag(TEXT("VillageTavern.HallRoadR3"));
	}
	else if (++ShellBindRetries >= 6)
	{
		bShellChecked = true;
		bPatrolEnabled = false;
	}
}

void AVillageTavernChef::SnapToLivePatrolSchedule()
{
	if (!bPatrolEnabled) return;
	const double ServerTime = GetChefSyncTime(GetWorld());
	const FChefPatrolSample Sample = EvaluateKitchenPatrol(ServerTime);
	const FTransform WorldTf = FTransform(FRotator(0., Sample.LocalYaw, 0.), Sample.LocalPos) * TavernShellTransform;
	SetActorLocationAndRotation(WorldTf.GetLocation(), WorldTf.GetRotation().Rotator(), false, nullptr, ETeleportType::TeleportPhysics);
	bCatchingUpToPatrol = false;
	if (UTavernChefAnimInstance* Anim = ChefAnim.Get())
	{
		Anim->SetPatrolMotion(Sample.WalkAlpha, Sample.WalkSpeedCmS, Sample.ActionIndex, Sample.ActionTime, Sample.ActionAlpha);
	}
}

void AVillageTavernChef::BeginPlay()
{
	Super::BeginPlay();
	UResidentHighlightSubsystem::RegisterShopkeeper(*this);
	TryBindTavernShell();

	if (GetNetMode() == NM_DedicatedServer)
	{
		Body->SetVisibility(false);
		Body->SetComponentTickEnabled(false);
		if (bPatrolEnabled || !bShellChecked)
		{
			// Lightweight 4 Hz deterministic position update keeps server CanReach() synced with all clients!
			SetActorTickInterval(0.25f);
			SetActorTickEnabled(true);
			if (bPatrolEnabled)
			{
				SnapToLivePatrolSchedule();
			}
		}
		else
		{
			SetActorTickEnabled(false);
		}
		return;
	}

	if (bPatrolEnabled)
	{
		SnapToLivePatrolSchedule();
	}

	UVillageResidentDetail::Attach(
		*this,
		TArray<FSoftObjectPath>{
			ChefMeshPath,
			VillageArtisanAssets::StandingBreath,
			ChefArmsCrossedPath,
			ChefApproveNodPath,
			ChefKitchenStrollPath,
		},
		FStreamableDelegate::CreateUObject(this, &AVillageTavernChef::ApplyAppearance),
		{Body.Get()},
		FSimpleDelegate::CreateUObject(this, &AVillageTavernChef::ReleaseAppearance));
}

void AVillageTavernChef::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (!bShellChecked)
	{
		ShellBindCooldown -= FMath::Max(DeltaSeconds, 0.f);
		if (ShellBindCooldown <= 0.f)
		{
			ShellBindCooldown = 0.5f;
			TryBindTavernShell();
			if (bPatrolEnabled)
			{
				SnapToLivePatrolSchedule();
			}
		}
	}

	const double ServerTime = GetChefSyncTime(GetWorld());

	// Dedicated server only updates authoritative world transform along the deterministic patrol circuit.
	if (GetNetMode() == NM_DedicatedServer)
	{
		if (bPatrolEnabled)
		{
			// Freeze patrol while any player is actively conversing so CanAcceptArtisanTask/InReach stays stable!
			if (HasActiveAuthorityTalker())
			{
				return;
			}
			const FChefPatrolSample Sample = EvaluateKitchenPatrol(ServerTime);
			const FTransform WorldTf = FTransform(FRotator(0., Sample.LocalYaw, 0.), Sample.LocalPos) * TavernShellTransform;
			SetActorLocationAndRotation(WorldTf.GetLocation(), WorldTf.GetRotation().Rotator(), false, nullptr, ETeleportType::TeleportPhysics);
		}
		else if (bShellChecked)
		{
			SetActorTickEnabled(false);
		}
		return;
	}

	UTavernChefAnimInstance* Anim = ChefAnim.Get();
	if (Anim && Anim->bPreviewOverride)
	{
		return;
	}

	// Stationary fallback (pre-refit shell or standalone preview)
	if (!bPatrolEnabled)
	{
		if (Anim)
		{
			const FChefPatrolSample Stationary = EvaluateStationarySchedule(ServerTime);
			Anim->SetPatrolMotion(0.f, 0.f, Stationary.ActionIndex, Stationary.ActionTime, Stationary.ActionAlpha);
		}
		return;
	}

	// Conversation active (local player OR remote client on listen server): freeze patrol smoothly in place
	const APlayerController* ConvPC = LocalConversationPlayer.Get();
	const bool bLocalConv = ConvPC && ConvPC->IsLocalController() && ConvPC->GetPawn() && ConvPC->GetWorld() == GetWorld();
	const bool bInConversation = bLocalConv || (HasAuthority() && HasActiveAuthorityTalker());
	if (bInConversation)
	{
		bCatchingUpToPatrol = true;
		PostConversationDelaySec = 1.25f;
		if (Anim)
		{
			Anim->SetPatrolMotion(0.f, 0.f, INDEX_NONE, 0.f, 0.f);
		}
		return;
	}

	// Wait politely after conversation closes AND until Body has finished its foot-planted turn back to RestYaw
	if (PostConversationDelaySec > 0.f || (Anim && Anim->bBodyTurnedForConversation))
	{
		PostConversationDelaySec = FMath::Max(PostConversationDelaySec - FMath::Max(DeltaSeconds, 0.f), 0.f);
		if (Anim)
		{
			Anim->SetPatrolMotion(0.f, 0.f, INDEX_NONE, 0.f, 0.f);
		}
		return;
	}

	const FChefPatrolSample TargetSample = EvaluateKitchenPatrol(ServerTime);
	const FTransform TargetWorldTf = FTransform(FRotator(0., TargetSample.LocalYaw, 0.), TargetSample.LocalPos) * TavernShellTransform;
	const FVector TargetLoc = TargetWorldTf.GetLocation();
	const float TargetYaw = TargetWorldTf.GetRotation().Rotator().Yaw;

	// If returning from a local conversation pause, stroll smoothly at CatchUpSpeedCmS back onto the live schedule (zero teleport, zero foot slide!)
	if (bCatchingUpToPatrol)
	{
		const FVector CurLoc = GetActorLocation();
		const FVector ToTarget = TargetLoc - CurLoc;
		const double Dist2D = ToTarget.Size2D();
		const float CurYaw = GetActorRotation().Yaw;
		if (Dist2D > 6.0)
		{
			const float StepDist = FMath::Min(static_cast<float>(Dist2D), CatchUpSpeedCmS * FMath::Max(DeltaSeconds, 0.f));
			const FVector Dir2D = FVector(ToTarget.X, ToTarget.Y, 0.0).GetSafeNormal();
			const FVector NewLoc(CurLoc.X + Dir2D.X * StepDist, CurLoc.Y + Dir2D.Y * StepDist, TargetLoc.Z);
			const float MoveYaw = static_cast<float>(FMath::RadiansToDegrees(FMath::Atan2(Dir2D.Y, Dir2D.X)));
			const float NewYaw = FMath::FixedTurn(CurYaw, MoveYaw, 240.f * FMath::Max(DeltaSeconds, 0.f));
			SetActorLocationAndRotation(NewLoc, FRotator(0., NewYaw, 0.), false, nullptr, ETeleportType::TeleportPhysics);
			if (Anim)
			{
				const float SlowDown = FMath::Clamp(static_cast<float>(Dist2D) / 35.f, 0.35f, 1.f);
				Anim->SetPatrolMotion(SlowDown, CatchUpSpeedCmS * SlowDown, INDEX_NONE, 0.f, 0.f);
			}
			return;
		}
		const float YawErr = FMath::Abs(FMath::FindDeltaAngleDegrees(CurYaw, TargetYaw));
		if (YawErr > 3.f)
		{
			const float NewYaw = FMath::FixedTurn(CurYaw, TargetYaw, 180.f * FMath::Max(DeltaSeconds, 0.f));
			SetActorLocationAndRotation(TargetLoc, FRotator(0., NewYaw, 0.), false, nullptr, ETeleportType::TeleportPhysics);
			if (Anim)
			{
				Anim->SetPatrolMotion(0.32f, 52.f, INDEX_NONE, 0.f, 0.f);
			}
			return;
		}
		bCatchingUpToPatrol = false;
	}

	SetActorLocationAndRotation(TargetLoc, FRotator(0., TargetYaw, 0.), false, nullptr, ETeleportType::TeleportPhysics);
	if (Anim)
	{
		Anim->SetPatrolMotion(
			TargetSample.WalkAlpha,
			TargetSample.WalkSpeedCmS,
			TargetSample.ActionIndex,
			TargetSample.ActionTime,
			TargetSample.ActionAlpha);
	}
}

void AVillageTavernChef::ReleaseAppearance()
{
	if (UTavernChefAnimInstance* Anim = ChefAnim.Get())
	{
		// Clear hard animation references so sequences & skeleton can be GC'd cleanly when leaving the village.
		Anim->SetClips(nullptr, nullptr, nullptr, nullptr);
		Anim->ConversationPlayer.Reset();
	}
	ChefAnim.Reset();
	if (Body)
	{
		Body->SetAnimInstanceClass(nullptr);
		Body->SetRelativeRotation(FRotator(0., FResidentConversationFacing::RestYaw, 0.));
		Body->bPauseAnims = true;
		Body->SetComponentTickEnabled(false);
	}
}

void AVillageTavernChef::ApplyAppearance()
{
	if (GetNetMode() == NM_DedicatedServer) return;

	auto* Mesh = Cast<USkeletalMesh>(ChefMeshPath.ResolveObject());
	auto* Idle = Cast<UAnimSequence>(VillageArtisanAssets::StandingBreath.ResolveObject());
	if (!Mesh || !Idle)
	{
		UE_LOG(LogTemp, Error, TEXT("Village tavern chef could not load mesh %s or idle %s (mesh=%d idle=%d)"),
			*ChefMeshPath.ToString(), *VillageArtisanAssets::StandingBreath.ToString(), Mesh != nullptr, Idle != nullptr);
		return;
	}

	auto* ArmsCrossed = Cast<UAnimSequence>(ChefArmsCrossedPath.ResolveObject());
	auto* ApproveNod = Cast<UAnimSequence>(ChefApproveNodPath.ResolveObject());
	auto* KitchenStroll = Cast<UAnimSequence>(ChefKitchenStrollPath.ResolveObject());

	Body->SetSkeletalMeshAsset(Mesh);
	Body->OverrideMinLOD(FMath::Clamp(GTavernChefMinLOD, 0, FMath::Max(0, Mesh->GetLODNum() - 1)));
	Body->SetVisibleInRayTracing(false);
	Body->SetCastShadow(false);
	Body->SetAnimationMode(EAnimationMode::AnimationBlueprint);
	Body->SetAnimInstanceClass(UTavernChefAnimInstance::StaticClass());
	Body->InitAnim(true);

	if (auto* Anim = Cast<UTavernChefAnimInstance>(Body->GetAnimInstance()))
	{
		Anim->SetClips(Idle, ArmsCrossed, ApproveNod, KitchenStroll);
		Anim->ConversationPlayer = LocalConversationPlayer;
		Anim->ResyncToServerClock();
		ChefAnim = Anim;
	}

	if (bPatrolEnabled && !LocalConversationPlayer.IsValid() && !(HasAuthority() && HasActiveAuthorityTalker()))
	{
		SnapToLivePatrolSchedule();
	}
	SetActorTickEnabled(bDetailActive);
	ApplyChefDetailVisibilityAndTick(bDetailActive, Body.Get());
}

void AVillageTavernChef::SetPerformanceDetailActive(bool bActive)
{
	if (GetNetMode() == NM_DedicatedServer) return;
	const bool bHasMesh = (Body && Body->GetSkeletalMeshAsset() != nullptr);
	const bool bInSync = !bHasMesh || (Body->IsComponentTickEnabled() == bActive && Body->IsVisible() == bActive && Body->bPauseAnims == !bActive && IsActorTickEnabled() == bActive);
	if (bDetailActive == bActive && bInSync)
	{
		return;
	}
	const bool bWakingUp = bActive && (!bDetailActive || (Body && Body->bPauseAnims));
	bDetailActive = bActive;
	SetActorTickEnabled(bDetailActive);
	if (bWakingUp)
	{
		if (UTavernChefAnimInstance* Anim = ChefAnim.Get())
		{
			Anim->ResyncToServerClock();
		}
		if (bPatrolEnabled && !LocalConversationPlayer.IsValid() && !(HasAuthority() && HasActiveAuthorityTalker()))
		{
			SnapToLivePatrolSchedule();
		}
	}
	ApplyChefDetailVisibilityAndTick(bDetailActive, Body.Get());
}

bool AVillageTavernChef::CanServe(const APawn* Pawn) const
{
	return ResidentConversation::CanReach(Pawn, this);
}

void AVillageTavernChef::SetLocalConversation(APlayerController* Player)
{
	if (Player && !Player->IsLocalController()) return;
	LocalConversationPlayer = Player;
	if (UTavernChefAnimInstance* Anim = ChefAnim.Get())
	{
		Anim->ConversationPlayer = LocalConversationPlayer;
	}
}

void AVillageTavernChef::SetConversationParticipant(APlayerController* Player, bool bTalking)
{
	if (!HasAuthority()) return;
	if (!Player)
	{
		if (!bTalking)
		{
			for (auto It = AuthorityTalkers.CreateIterator(); It; ++It)
			{
				if (!It->IsValid()) It.RemoveCurrent();
			}
		}
		return;
	}
	if (bTalking) AuthorityTalkers.Add(Player);
	else AuthorityTalkers.Remove(Player);
}

bool AVillageTavernChef::HasActiveAuthorityTalker() const
{
	const UWorld* World = GetWorld();
	for (const TWeakObjectPtr<APlayerController>& WeakPC : AuthorityTalkers)
	{
		const APlayerController* PC = WeakPC.Get();
		if (PC && PC->GetWorld() == World && IsValid(PC->GetPawn()))
		{
			return true;
		}
	}
	return false;
}

AHillsTavernCookingStation* AVillageTavernChef::FindNearbyCookingStation() const
{
	UWorld* World = GetWorld();
	if (!World) return nullptr;
	AHillsTavernCookingStation* Best = nullptr;
	double BestDistSq = FMath::Square(600.0);
	const FVector MyLoc = GetActorLocation();
	for (TActorIterator<AHillsTavernCookingStation> It(World); It; ++It)
	{
		AHillsTavernCookingStation* Station = *It;
		if (!IsValid(Station) || !Station->IsSceneStationAvailable()) continue;
		const double DistSq = FVector::DistSquared(MyLoc, Station->GetActorLocation());
		if (DistSq < BestDistSq)
		{
			BestDistSq = DistSq;
			Best = Station;
		}
	}
	return Best;
}

void AVillageTavernChef::RefreshPreviewAppearance()
{
	if (GetNetMode() == NM_DedicatedServer) return;
	ChefMeshPath.TryLoad();
	VillageArtisanAssets::StandingBreath.TryLoad();
	ChefArmsCrossedPath.TryLoad();
	ChefApproveNodPath.TryLoad();
	ChefKitchenStrollPath.TryLoad();
	bDetailActive = true;
	ApplyAppearance();
}

void AVillageTavernChef::SetPreviewPose(int32 ClipIndex, float TimeSeconds)
{
	if (!Body || !Body->GetSkeletalMeshAsset()) return;
	if (UTavernChefAnimInstance* Anim = Cast<UTavernChefAnimInstance>(Body->GetAnimInstance()))
	{
		Anim->SetPreviewPose(ClipIndex, TimeSeconds);
	}
	Body->bPauseAnims = false;
	Body->TickAnimation(0.0f, false);
	Body->RefreshBoneTransforms();
	Body->UpdateComponentToWorld();
}
