#include "BelltailCloseoutAuditCommandlet.h"
#include "../Monsters/BelltailSerpentLord.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/WorldSettings.h"
#include "Misc/ScopeExit.h"

namespace
{
	void PoseMesh(USkeletalMeshComponent* Mesh)
	{
		Mesh->TickAnimation(0.f, false);
		Mesh->RefreshBoneTransforms();
		Mesh->UpdateKinematicBonesToAnim(Mesh->GetComponentSpaceTransforms(),
			ETeleportType::TeleportPhysics, false, EAllowKinematicDeferral::DisallowDeferral);
	}

	FHitResult Contact(AActor* Actor, const FVector& Point)
	{
		FHitResult Hit(Actor, nullptr, Point, FVector::UpVector);
		Hit.ImpactPoint = Hit.Location = Hit.TraceEnd = Point;
		Hit.TraceStart = Point - FVector(0, 0, 45);
		Hit.bBlockingHit = true;
		return Hit;
	}
}

int32 UBelltailCloseoutAuditCommandlet::Main(const FString& Params)
{
	int32 Passed = 0, Failed = 0;
	auto Check = [&](const TCHAR* Label, bool OK)
	{
		if (OK) ++Passed; else ++Failed;
		UE_LOG(LogTemp, Display, TEXT("BELLTAIL_CLOSEOUT %s %s"), OK ? TEXT("PASS") : TEXT("FAIL"), Label);
	};
	const auto Settings = UWorld::InitializationValues().AllowAudioPlayback(false).CreatePhysicsScene(true)
		.RequiresHitProxies(false).CreateNavigation(false).CreateAISystem(true)
		.ShouldSimulatePhysics(false).SetTransactional(false);
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("BelltailCloseoutAudit"), nullptr, true,
		ERHIFeatureLevel::Num, &Settings);
	if (!World) return 2;
	FWorldContext& Context = GEngine->CreateNewWorldContext(EWorldType::Game);
	Context.OwningGameInstance = NewObject<UGameInstance>(GEngine);
	World->SetGameInstance(Context.OwningGameInstance);
	Context.SetCurrentWorld(World);
	ON_SCOPE_EXIT
	{
		World->DestroyWorld(false);
		GEngine->DestroyWorldContext(World);
	};
	World->GetWorldSettings()->DefaultGameMode = AGameModeBase::StaticClass();
	FURL URL;
	URL.AddOption(TEXT("game=/Script/Engine.GameModeBase"));
	if (!World->SetGameMode(URL)) return 2;
	World->InitializeActorsForPlay(URL);
	World->TimeSeconds = 500.;
	auto ClockNow = [World]()
	{
		const auto* GS = World->GetGameState();
		return GS ? GS->GetServerWorldTimeSeconds() : World->GetTimeSeconds();
	};

	FActorSpawnParameters Spawn;
	Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Spawn.CustomPreSpawnInitialization = [](AActor* Actor)
	{
		CastChecked<ACharacter>(Actor)->AutoPossessAI = EAutoPossessAI::Disabled;
	};
	auto* Lord = World->SpawnActor<ABelltailSerpentLord>(ABelltailSerpentLord::StaticClass(),
		FVector(0, 0, 150), FRotator::ZeroRotator, Spawn);
	if (!Lord)
	{
		Check(TEXT("spawned"), false);
		return 2;
	}
	auto* Mesh = Lord->GetMesh();
	auto* Combat = Lord->FindComponentByClass<UMonsterCombatComponent>();
	auto* Skin = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Monsters/BelltailSerpent/SK_BelltailSerpent.SK_BelltailSerpent"));
	auto* Idle = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/BelltailSerpent/Animations/A_Belltail_Idle.A_Belltail_Idle"));
	Check(TEXT("assets_and_combat_loaded"), Skin && Idle && Combat && Mesh);
	if (!Skin || !Idle || !Combat || !Mesh) return 2;

	Mesh->SetAnimationMode(EAnimationMode::AnimationSingleNode);
	Mesh->SetSkeletalMesh(Skin);
	Mesh->PlayAnimation(Idle, false);
	Mesh->SetPosition(Idle->GetPlayLength() * .4f, false);
	PoseMesh(Mesh);
	Combat->InitializeNetworkHitHistory();
	Combat->CaptureNetworkHitPose();
	const double Start = ClockNow();
	const FVector OldTail = (Mesh->GetSocketLocation(TEXT("tail_05")) + Mesh->GetSocketLocation(TEXT("tail_06"))) * .5;
	const FVector OldJaw = Mesh->GetSocketLocation(TEXT("jaw"));

	// Rewind endpoints bracket the source pose. Either clock is sampled again
	// after the serpent translates and turns away by more than its body width.
	World->TimeSeconds += .2;
	Lord->SetActorLocationAndRotation(FVector(360, 0, 150), FRotator(0, 140, 0), false, nullptr, ETeleportType::TeleportPhysics);
	PoseMesh(Mesh);
	Combat->CaptureNetworkHitPose();
	const FVector NewTail = (Mesh->GetSocketLocation(TEXT("tail_05")) + Mesh->GetSocketLocation(TEXT("tail_06"))) * .5;
	const FVector NewJaw = Mesh->GetSocketLocation(TEXT("jaw"));
	UE_LOG(LogTemp, Display, TEXT("BELLTAIL_CLOSEOUT clock=%.3f world=%.3f tail_cm=%.1f jaw_cm=%.1f"),
		Start, World->TimeSeconds, FVector::Dist(OldTail, NewTail), FVector::Dist(OldJaw, NewJaw));

	auto BodyPoint = Contact(Lord, OldTail);
	const bool bBody = Combat->ResolveNetworkHit(BodyPoint, Start);
	Check(TEXT("historical_body_accepted_noncritical"), bBody && BodyPoint.BoneName.IsNone() && BodyPoint.Component == Mesh);
	auto HeadPoint = Contact(Lord, OldJaw);
	const bool bHead = Combat->ResolveNetworkHit(HeadPoint, Start);
	Check(TEXT("historical_jaw_keeps_critical"), bHead && HeadPoint.BoneName == FName(TEXT("head")) && Lord->IsWeakpointHit(HeadPoint));
	auto Claimed = Contact(Lord, OldTail);
	Claimed.BoneName = TEXT("tail_06");
	const bool bClaim = Combat->ResolveNetworkHit(Claimed, Start);
	Check(TEXT("body_claim_downgraded_after_pose_change"), bClaim && Claimed.BoneName.IsNone() && !Lord->IsWeakpointHit(Claimed));
	auto StaleBody = Contact(Lord, NewTail);
	Check(TEXT("moved_body_point_rejected_at_old_time"), !Combat->ResolveNetworkHit(StaleBody, Start));
	auto StaleHead = Contact(Lord, NewJaw);
	Check(TEXT("moved_jaw_point_rejected_at_old_time"), !Combat->ResolveNetworkHit(StaleHead, Start));
	auto OffBody = Contact(Lord, OldTail + FVector(0, 0, 420));
	Check(TEXT("off_body_point_rejected"), !Combat->ResolveNetworkHit(OffBody, Start));

	UE_LOG(LogTemp, Display, TEXT("BELLTAIL_CLOSEOUT_RESULT passed=%d failed=%d runtime_map=false"), Passed, Failed);
	return Failed ? 3 : 0;
}
