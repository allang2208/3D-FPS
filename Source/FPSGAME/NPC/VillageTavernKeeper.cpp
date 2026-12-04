#include "VillageTavernKeeper.h"
#include "ResidentConversation.h"
#include "TavernKeeperAnimInstance.h"
#include "../NPC/VillageResidentDetail.h"
#include "../UI/ResidentHighlightSubsystem.h"

#include "Animation/AnimSequence.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "../WorldGeneration/TemperateHillsWorld.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"

namespace
{
const FSoftObjectPath KeeperMesh(TEXT("/Game/Characters/VillageTavernKeeper/SK_TavernKeeper.SK_TavernKeeper"));
const FSoftObjectPath KeeperIdle(TEXT("/Game/Characters/VillageTavernKeeper/A_TavernKeeper_Idle.A_TavernKeeper_Idle"));
const FSoftObjectPath KeeperWipeCounter(TEXT("/Game/Characters/VillageTavernKeeper/A_TavernKeeper_WipeCounter.A_TavernKeeper_WipeCounter"));
const FSoftObjectPath KeeperHandsOnHips(TEXT("/Game/Characters/VillageTavernKeeper/A_TavernKeeper_HandsOnHips.A_TavernKeeper_HandsOnHips"));
const FSoftObjectPath KeeperListenBard(TEXT("/Game/Characters/VillageTavernKeeper/A_TavernKeeper_ListenBard.A_TavernKeeper_ListenBard"));
const FSoftObjectPath KeeperWarmWelcome(TEXT("/Game/Characters/VillageTavernKeeper/A_TavernKeeper_WarmWelcome.A_TavernKeeper_WarmWelcome"));

static int32 GTavernKeeperMinLOD = 1;
static FAutoConsoleVariableRef CVarTavernKeeperMinLOD(
	TEXT("fps.Tavern.KeeperMinLOD"),
	GTavernKeeperMinLOD,
	TEXT("Minimum skeletal LOD for Tavern Keeper body (1 = ~33.3k verts [default], 0 = full 60.4k LOD0)."),
	ECVF_Default);

// In the keeper's frame the 260 x 72 cm counter is centred 85 cm in front of her.
constexpr double GuestEdge = 85. + 36.;
constexpr double CounterHalfLength = 130.;

void ApplyKeeperDetailVisibilityAndTick(const bool bActive, USkeletalMeshComponent* Body)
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

AVillageTavernKeeper::AVillageTavernKeeper()
{
	bReplicates = true;
	SetReplicateMovement(false);
	SetNetUpdateFrequency(1.f);
	SetMinNetUpdateFrequency(0.5f);
	SetCanBeDamaged(false);
	Tags.Append({TEXT("NPC"), TEXT("Friendly"), TEXT("VillageTavernKeeper"), TEXT("VillageResident.NoRayTracing"), TEXT("VillageResident.AlwaysURO")});
	auto* Feet = CreateDefaultSubobject<USceneComponent>(TEXT("StandingPoint"));
	SetRootComponent(Feet);

	auto* Capsule = CreateDefaultSubobject<UCapsuleComponent>(TEXT("StandingCapsule"));
	Capsule->SetupAttachment(Feet);
	Capsule->InitCapsuleSize(28.f, 84.f);
	Capsule->SetRelativeLocation(FVector(0., 0., 84.));
	Capsule->SetCollisionObjectType(ECC_WorldDynamic);
	Capsule->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Capsule->SetCollisionResponseToAllChannels(ECR_Ignore);
	Capsule->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
	Capsule->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	Capsule->SetGenerateOverlapEvents(false);
	Capsule->SetCanEverAffectNavigation(false);

	auto* ServiceTarget = CreateDefaultSubobject<UBoxComponent>(TEXT("CounterTalkTarget"));
	ServiceTarget->SetupAttachment(Feet);
	ServiceTarget->SetRelativeLocation(FVector(GuestEdge + 2., 0., 119.));
	ServiceTarget->InitBoxExtent(FVector(3., CounterHalfLength - 4., 47.));
	ServiceTarget->SetCollisionObjectType(ECC_WorldDynamic);
	ServiceTarget->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	ServiceTarget->SetCollisionResponseToAllChannels(ECR_Ignore);
	ServiceTarget->SetCollisionResponseToChannel(ECC_Visibility, ECR_Overlap);
	ServiceTarget->SetGenerateOverlapEvents(false);
	ServiceTarget->SetCanEverAffectNavigation(false);

	Body = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("TavernKeeperBody"));
	Body->SetupAttachment(Feet);
	// The imported body is grounded at the soles and faces mesh +Y. The counter marker faces actor +X.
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

void AVillageTavernKeeper::BeginPlay()
{
	Super::BeginPlay();
	UResidentHighlightSubsystem::RegisterShopkeeper(*this);
	if (GetNetMode() == NM_DedicatedServer)
	{
		Body->SetVisibility(false);
		Body->SetComponentTickEnabled(false);
		return;
	}

	UVillageResidentDetail::Attach(
		*this,
		TArray<FSoftObjectPath>{
			KeeperMesh,
			KeeperIdle,
			KeeperWipeCounter,
			KeeperHandsOnHips,
			KeeperListenBard,
			KeeperWarmWelcome,
		},
		FStreamableDelegate::CreateUObject(this, &AVillageTavernKeeper::ApplyAppearance),
		{Body.Get()},
		FSimpleDelegate::CreateUObject(this, &AVillageTavernKeeper::ReleaseAppearance));
}

void AVillageTavernKeeper::ReleaseAppearance()
{
	if (UTavernKeeperAnimInstance* Anim = KeeperAnim.Get())
	{
		// Clear hard animation references so all 5 sequences & skeleton can be GC'd upon leaving the village.
		Anim->SetClips(nullptr, {}, INDEX_NONE);
		Anim->ConversationPlayer.Reset();
	}
	KeeperAnim.Reset();
	if (Body)
	{
		Body->SetAnimInstanceClass(nullptr);
		Body->SetRelativeRotation(FRotator(0., FResidentConversationFacing::RestYaw, 0.));
		Body->bPauseAnims = true;
		Body->SetComponentTickEnabled(false);
	}
}

void AVillageTavernKeeper::ApplyAppearance()
{
	if (GetNetMode() == NM_DedicatedServer) return;

	auto* Mesh = Cast<USkeletalMesh>(KeeperMesh.ResolveObject());
	auto* Idle = Cast<UAnimSequence>(KeeperIdle.ResolveObject());
	if (!Mesh || !Idle)
	{
		UE_LOG(LogTemp, Error, TEXT("Tavern keeper could not load mesh %s or idle %s (mesh=%d idle=%d)"),
			*KeeperMesh.ToString(), *KeeperIdle.ToString(), Mesh != nullptr, Idle != nullptr);
		return;
	}

	TArray<UAnimSequence*> RandomClips;
	int32 ListenBardIdx = INDEX_NONE;
	const FSoftObjectPath ActionPaths[] = {
		KeeperWipeCounter,
		KeeperHandsOnHips,
		KeeperListenBard,
		KeeperWarmWelcome,
	};
	for (int32 I = 0; I < UE_ARRAY_COUNT(ActionPaths); ++I)
	{
		if (auto* Clip = Cast<UAnimSequence>(ActionPaths[I].ResolveObject()))
		{
			if (I == 2)
			{
				ListenBardIdx = RandomClips.Num();
			}
			RandomClips.Add(Clip);
		}
	}

	Body->SetSkeletalMeshAsset(Mesh);
	Body->OverrideMinLOD(FMath::Clamp(GTavernKeeperMinLOD, 0, FMath::Max(0, Mesh->GetLODNum() - 1)));
	Body->SetVisibleInRayTracing(false);
	Body->SetCastShadow(false);
	Body->SetAnimationMode(EAnimationMode::AnimationBlueprint);
	Body->SetAnimInstanceClass(UTavernKeeperAnimInstance::StaticClass());
	Body->InitAnim(true);

	if (auto* Anim = Cast<UTavernKeeperAnimInstance>(Body->GetAnimInstance()))
	{
		Anim->SetClips(Idle, RandomClips, ListenBardIdx);
		Anim->ConversationPlayer = LocalConversationPlayer;
		Anim->ResyncToServerClock();
		KeeperAnim = Anim;
	}

	// Idempotently sync tick & visibility regardless of whether SetPerformanceDetailActive fired before streaming finished.
	ApplyKeeperDetailVisibilityAndTick(bDetailActive, Body.Get());
}

void AVillageTavernKeeper::SetPerformanceDetailActive(bool bActive)
{
	if (GetNetMode() == NM_DedicatedServer) return;
	const bool bHasMesh = (Body && Body->GetSkeletalMeshAsset() != nullptr);
	const bool bInSync = !bHasMesh || (Body->IsComponentTickEnabled() == bActive && Body->IsVisible() == bActive && Body->bPauseAnims == !bActive);
	if (bDetailActive == bActive && bInSync)
	{
		return;
	}
	const bool bWakingUp = bActive && (!bDetailActive || (Body && Body->bPauseAnims));
	bDetailActive = bActive;
	if (bWakingUp)
	{
		if (UTavernKeeperAnimInstance* Anim = KeeperAnim.Get())
		{
			Anim->ResyncToServerClock();
		}
	}
	ApplyKeeperDetailVisibilityAndTick(bDetailActive, Body.Get());
}

bool AVillageTavernKeeper::GetCounterTalkPoint(const APawn& Guest, FVector& Point) const
{
	FVector Feet = Guest.GetActorLocation();
	if (const auto* Capsule = Guest.FindComponentByClass<UCapsuleComponent>())
		Feet = Capsule->GetComponentLocation() - FVector::UpVector * Capsule->GetScaledCapsuleHalfHeight();
	const FTransform& Frame = GetActorTransform();
	const FVector Local = Frame.InverseTransformPosition(Feet);
	if (Local.X < GuestEdge || Local.X > GuestEdge + 140. || FMath::Abs(Local.Y) > CounterHalfLength
		|| Local.Z < -45. || Local.Z > 55.)
		return false;

	Point = Frame.TransformPosition(FVector(0., 0., 153.));
	return true;
}

bool AVillageTavernKeeper::CanServe(const APawn* Pawn) const
{
	return ResidentConversation::CanReach(Pawn, this);
}

void AVillageTavernKeeper::SetLocalConversation(APlayerController* Player)
{
	if (Player && !Player->IsLocalController()) return;
	LocalConversationPlayer = Player;
	if (UTavernKeeperAnimInstance* Anim = KeeperAnim.Get())
	{
		Anim->ConversationPlayer = LocalConversationPlayer;
	}
}

void AVillageTavernKeeper::RefreshPreviewAppearance()
{
	if (GetNetMode() == NM_DedicatedServer) return;
	KeeperMesh.TryLoad();
	KeeperIdle.TryLoad();
	KeeperWipeCounter.TryLoad();
	KeeperHandsOnHips.TryLoad();
	KeeperListenBard.TryLoad();
	KeeperWarmWelcome.TryLoad();
	bDetailActive = true;
	ApplyAppearance();
}

void AVillageTavernKeeper::SetPreviewPose(int32 ClipIndex, float TimeSeconds)
{
	if (!Body || !Body->GetSkeletalMeshAsset()) return;
	if (UTavernKeeperAnimInstance* Anim = Cast<UTavernKeeperAnimInstance>(Body->GetAnimInstance()))
	{
		Anim->SetPreviewPose(ClipIndex, TimeSeconds);
	}
	Body->bPauseAnims = false;
	Body->TickAnimation(0.0f, false);
	Body->RefreshBoneTransforms();
	Body->UpdateComponentToWorld();
}
