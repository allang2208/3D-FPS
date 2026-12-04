#include "VillageTavernBard.h"
#include "ResidentConversation.h"
#include "VillageResidentDetail.h"

#include "Animation/AnimSequence.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Components/CapsuleComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "HAL/IConsoleManager.h"

namespace
{
// Unified Meshy 7.1 Candidate A head + 6-ring seamless bare-neck collar graft + calibrated arm/hand skin
// + Renaissance doublet/poet-shirt outfit on the 1.0x teenage Bard skeleton (zero MetaHuman/Groom overhead).
const FSoftObjectPath BardBodyMeshPath(TEXT("/Game/WorldGeneration/VillageTavern/BardMeshy/SK_TavernBard_Meshy.SK_TavernBard_Meshy"));
const FSoftObjectPath BardPlayAnimPath(TEXT("/Game/WorldGeneration/VillageTavern/BardMeshy/A_TavernBard_PlayLute_Loop.A_TavernBard_PlayLute_Loop"));
const FSoftObjectPath BardLuteMeshPath(TEXT("/Game/WorldGeneration/VillageTavern/Bard/SM_TavernBard_Lute.SM_TavernBard_Lute"));

static int32 GTavernBardMinLOD = 1;
static FAutoConsoleVariableRef CVarTavernBardMinLOD(
	TEXT("fps.Tavern.BardMinLOD"),
	GTavernBardMinLOD,
	TEXT("Minimum skeletal LOD for unified Meshy Tavern Bard mesh (1 = ~84k verts -51% skinning cost matching Keeper [default], 0 = full 172k LOD0)."),
	ECVF_Default);

constexpr float BardMaxDrawDistCm = 2200.f;

// Uniform 1.11x enlargement of the 1.0x teenage Bard rig (~182 cm tall including swept hair volume,
// preserving 0.000 mm hand-to-lute & floor contact and exact spine_04 lute cradle alignment).
constexpr float BardBodyUniformScale = 1.11f;

FTransform ComputeRefBoneCompTransform(const FReferenceSkeleton& RefSkel, int32 BoneIdx)
{
	FTransform Out = FTransform::Identity;
	const TArray<FTransform>& RefPose = RefSkel.GetRefBonePose();
	while (BoneIdx != INDEX_NONE && RefPose.IsValidIndex(BoneIdx))
	{
		Out = Out * RefPose[BoneIdx];
		BoneIdx = RefSkel.GetParentIndex(BoneIdx);
	}
	return Out;
}

void ApplyBardDetailVisibilityAndTick(
	const bool bActive,
	USkeletalMeshComponent* Body,
	UStaticMeshComponent* Lute,
	const UWorld* World)
{
	const bool bHasBody = (Body && Body->GetSkeletalMeshAsset() != nullptr);

	if (Body)
	{
		Body->SetVisibility(bActive);
		Body->SetHiddenInGame(!bActive);
		Body->bPauseAnims = !bActive;
		Body->SetComponentTickEnabled(bActive && bHasBody);
		if (bActive && bHasBody)
		{
			if (auto* PlayAnim = Cast<UAnimSequence>(BardPlayAnimPath.ResolveObject()))
			{
				UAnimSingleNodeInstance* SingleNode = Body->GetSingleNodeInstance();
				if (Body->GetAnimationMode() != EAnimationMode::AnimationSingleNode || !SingleNode || SingleNode->GetCurrentAsset() != PlayAnim)
				{
					Body->PlayAnimation(PlayAnim, true);
				}
				else if (!Body->IsPlaying())
				{
					Body->Play(true);
				}
				if (const AGameStateBase* State = World ? World->GetGameState() : nullptr;
					State && PlayAnim->GetPlayLength() > 0.f)
				{
					const double ServerTime = FMath::Max(0.0, State->GetServerWorldTimeSeconds());
					const float SyncPos = static_cast<float>(FMath::Fmod(ServerTime, double(PlayAnim->GetPlayLength())));
					Body->SetPosition(SyncPos, false);
				}
				Body->SetPlayRate(1.0f);
			}
			if (Body->IsRegistered() && !Body->IsRunningParallelEvaluation())
			{
				Body->TickAnimation(0.0f, false);
				Body->RefreshBoneTransforms();
				Body->UpdateComponentToWorld();
			}
		}
	}
	if (Lute)
	{
		Lute->SetVisibility(bActive);
		Lute->SetHiddenInGame(!bActive);
	}
}
} // namespace

AVillageTavernBard::AVillageTavernBard()
{
	bReplicates = true;
	SetReplicateMovement(false);
	SetNetUpdateFrequency(1.f);
	SetMinNetUpdateFrequency(0.5f);
	SetCanBeDamaged(false);
	Tags.Append({TEXT("NPC"), TEXT("Friendly"), TEXT("VillageTavernBard"), TEXT("VillageResident.NoRayTracing"), TEXT("VillageResident.AlwaysURO")});

	auto* Feet = CreateDefaultSubobject<USceneComponent>(TEXT("StandingPoint"));
	SetRootComponent(Feet);

	auto* Capsule = CreateDefaultSubobject<UCapsuleComponent>(TEXT("StandingCapsule"));
	Capsule->SetupAttachment(Feet);
	Capsule->InitCapsuleSize(26.f, 88.f);
	Capsule->SetRelativeLocation(FVector(0., 0., 88.));
	Capsule->SetCollisionObjectType(ECC_WorldDynamic);
	Capsule->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Capsule->SetCollisionResponseToAllChannels(ECR_Ignore);
	Capsule->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
	Capsule->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	Capsule->SetGenerateOverlapEvents(false);
	Capsule->SetCanEverAffectNavigation(false);

	Body = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("TavernBardBody"));
	Body->SetupAttachment(Feet);
	// Imported unified skeletal mesh is grounded at soles and faces mesh +Y; actor forward is +X.
	Body->SetRelativeRotation(FRotator(0., FResidentConversationFacing::RestYaw, 0.));
	Body->SetRelativeScale3D(FVector(BardBodyUniformScale));
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Body->SetGenerateOverlapEvents(false);
	Body->SetCanEverAffectNavigation(false);
	Body->SetReceivesDecals(false);
	Body->SetVisibleInRayTracing(false);
	Body->SetCastShadow(false);
	Body->bComponentUseFixedSkelBounds = true;
	Body->LDMaxDrawDistance = BardMaxDrawDistCm;
	Body->bEnableUpdateRateOptimizations = true;
	Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;

	// Legacy Head slot left null (zero component allocation); unified SK_TavernBard_Meshy carries the Meshy head.
	Head = nullptr;

	Lute = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("TavernBardLute"));
	Lute->SetupAttachment(Body);
	Lute->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Lute->SetGenerateOverlapEvents(false);
	Lute->SetCanEverAffectNavigation(false);
	Lute->SetReceivesDecals(false);
	Lute->SetVisibleInRayTracing(false);
	Lute->SetCastShadow(false);
	Lute->bAffectDistanceFieldLighting = false;
	Lute->LDMaxDrawDistance = BardMaxDrawDistCm;
}

void AVillageTavernBard::BeginPlay()
{
	Super::BeginPlay();

	// Dedicated server never loads visual skeletal meshes, animations, or held lute.
	if (GetNetMode() == NM_DedicatedServer)
	{
		Body->SetVisibility(false);
		Body->SetComponentTickEnabled(false);
		Lute->SetVisibility(false);
		Lute->SetComponentTickEnabled(false);
		return;
	}

	TArray<FSoftObjectPath> PreloadPaths{
		BardBodyMeshPath,
		BardPlayAnimPath,
		BardLuteMeshPath,
	};
	UVillageResidentDetail::Attach(
		*this,
		MoveTemp(PreloadPaths),
		FStreamableDelegate::CreateUObject(this, &AVillageTavernBard::ApplyAppearance),
		{Body.Get()},
		FSimpleDelegate::CreateUObject(this, &AVillageTavernBard::ReleaseAppearance));
}

void AVillageTavernBard::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	ClearHeadGrooms();
	Super::EndPlay(EndPlayReason);
}

void AVillageTavernBard::ReleaseAppearance()
{
	ClearHeadGrooms();
	if (Lute)
	{
		Lute->SetStaticMesh(nullptr);
	}
	if (Body)
	{
		// Clear hard animation references so A_TavernBard_PlayLute_Loop & skeleton can be GC'd upon leaving the village!
		Body->Stop();
		Body->SetAnimation(nullptr);
		Body->AnimationData.AnimToPlay = nullptr;
		Body->bPauseAnims = true;
		Body->SetComponentTickEnabled(false);
	}
}

void AVillageTavernBard::SetPerformanceDetailActive(bool bActive)
{
	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	const bool bHasBody = (Body && Body->GetSkeletalMeshAsset() != nullptr);
	const bool bBodyInSync = !bHasBody || (Body->IsComponentTickEnabled() == bActive && Body->IsVisible() == bActive && (!bActive || Body->IsPlaying()));
	if (bDetailActive == bActive && bBodyInSync)
	{
		return;
	}
	bDetailActive = bActive;
	ApplyBardDetailVisibilityAndTick(bDetailActive, Body.Get(), Lute.Get(), GetWorld());
}

void AVillageTavernBard::ClearHeadGrooms()
{
	HeadGrooms.Reset();
}

void AVillageTavernBard::ApplyAppearance()
{
	if (GetNetMode() == NM_DedicatedServer) return;

	auto* BodySK = Cast<USkeletalMesh>(BardBodyMeshPath.ResolveObject());
	auto* PlayAnim = Cast<UAnimSequence>(BardPlayAnimPath.ResolveObject());
	auto* LuteSM = Cast<UStaticMesh>(BardLuteMeshPath.ResolveObject());
	if (!BodySK || !PlayAnim || !LuteSM)
	{
		UE_LOG(LogTemp, Error,
			TEXT("TAVERN_BARD missing unified Meshy asset (body=%d anim=%d lute=%d)"),
			BodySK != nullptr, PlayAnim != nullptr, LuteSM != nullptr);
		return;
	}

	ClearHeadGrooms();

	// 1. Bind unified Meshy Bard body+head & multiplayer server-time-synced 60fps lute loop
	Body->SetSkeletalMeshAsset(BodySK);
	Body->OverrideMinLOD(FMath::Clamp(GTavernBardMinLOD, 0, FMath::Max(0, BodySK->GetLODNum() - 1)));
	Body->SetVisibleInRayTracing(false);
	Body->SetCastShadow(false);
	float PlayPos = 0.f;
	if (const AGameStateBase* State = GetWorld() ? GetWorld()->GetGameState() : nullptr;
		State && PlayAnim->GetPlayLength() > 0.f)
	{
		const double ServerTime = FMath::Max(0.0, State->GetServerWorldTimeSeconds());
		PlayPos = static_cast<float>(FMath::Fmod(ServerTime, double(PlayAnim->GetPlayLength())));
	}
	Body->AnimationData.AnimToPlay = PlayAnim;
	Body->AnimationData.bSavedLooping = true;
	Body->AnimationData.bSavedPlaying = true;
	Body->AnimationData.SavedPosition = PlayPos;
	Body->AnimationData.SavedPlayRate = 1.0f;
	Body->SetAnimationMode(EAnimationMode::AnimationSingleNode);
	Body->InitAnim(true);
	Body->PlayAnimation(PlayAnim, true);
	Body->SetPlayRate(1.0f);

	// 2. Anchor Renaissance lute rigidly onto spine_04 via exact ref-pose component transform
	//    (calibrated in assemble_bard_and_anim.py / assemble_bard_meshy.py -> lute_bind_ue)
	Lute->SetStaticMesh(LuteSM);
	const int32 Spine04Idx = BodySK->GetRefSkeleton().FindBoneIndex(TEXT("spine_04"));
	if (Spine04Idx != INDEX_NONE)
	{
		const FMatrix LuteBindMat(
			FPlane(0.885648, 0.156068, 0.437344, 0.0),
			FPlane(-0.228928, 0.966165, 0.118813, 0.0),
			FPlane(-0.404004, -0.205347, 0.891411, 0.0),
			FPlane(1.6, 23.2, 104.5, 1.0));
		const FTransform Spine04RefComp = ComputeRefBoneCompTransform(BodySK->GetRefSkeleton(), Spine04Idx);
		const FTransform LuteRelToSpine04 = FTransform(LuteBindMat).GetRelativeTransform(Spine04RefComp);
		Lute->AttachToComponent(Body, FAttachmentTransformRules::KeepRelativeTransform, TEXT("spine_04"));
		Lute->SetRelativeTransform(LuteRelToSpine04);
	}

	// Synchronize visibility, tick state, & active server-clock lute playback in one pass.
	ApplyBardDetailVisibilityAndTick(bDetailActive, Body.Get(), Lute.Get(), GetWorld());
}

void AVillageTavernBard::RefreshPreviewAppearance()
{
	if (GetNetMode() == NM_DedicatedServer) return;
	BardBodyMeshPath.TryLoad();
	BardPlayAnimPath.TryLoad();
	BardLuteMeshPath.TryLoad();
	ApplyAppearance();
}

void AVillageTavernBard::SetPreviewAnimTime(float TimeSeconds)
{
	if (!Body || !Body->GetSkeletalMeshAsset()) return;
	Body->SetPosition(TimeSeconds, false);
	Body->TickAnimation(0.0f, false);
	Body->RefreshBoneTransforms();
	Body->UpdateComponentToWorld();
}
