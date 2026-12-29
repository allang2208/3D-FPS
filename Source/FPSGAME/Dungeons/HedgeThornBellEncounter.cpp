#include "HedgeThornBell.h"
#include "HedgeMazeDungeonGenerator.h"
#include "DungeonRoomSubsystem.h"
#include "DungeonSpawnAudio.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Combat/CombatStatusFormula.h"
#include "../FPSGAMECharacter.h"
#include "../Monsters/BelltailSerpentLord.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/MonsterAIController.h"
#include "../Monsters/MonsterTargeting.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "TimerManager.h"

bool AHedgeThornBell::IsArenaPlayer(const APawn* Pawn, const FBox& Bounds)
{
	return IsValid(Pawn) && Pawn->IsPlayerControlled() && Pawn->IsA<AFPSGAMECharacter>() &&
		Bounds.IsInsideOrOn(Pawn->GetActorLocation()) && MonsterTargeting::IsLivingOpponent(Pawn) &&
		(!UDungeonRoomSubsystem::Supports(Pawn->GetWorld()) || UDungeonRoomSubsystem::IsDungeonPawn(Pawn));
}

void AHedgeThornBell::EndPlay(const EEndPlayReason::Type Reason)
{
	GetWorldTimerManager().ClearTimer(EncounterTimer);
	if (HasAuthority())
	{
		if (ABelltailSerpentLord* Snake = Lord.Get()) Snake->Destroy();
		if (auto* Maze = Cast<AHedgeMazeDungeonGenerator>(GetOwner()); bSealed && IsValid(Maze) &&
			!Maze->IsActorBeingDestroyed() && Reason == EEndPlayReason::Destroyed)
			Maze->UnlockRoomAfterEncounter(TEXT("T4"), true);
	}
	Super::EndPlay(Reason);
}

void AHedgeThornBell::PollEncounter()
{
	auto* Maze = Cast<AHedgeMazeDungeonGenerator>(GetOwner());
	if (!HasAuthority() || !IsValid(Maze) || !Maze->IsMapLayoutReady()) return;
	const FName Room(TEXT("T4"));
	UWorld* World = GetWorld();
	const double Now = World->GetTimeSeconds();
	if (!Arena.IsValid)
	{
		const auto* Plaza = Maze->GetMapRooms().FindByPredicate([this](const FMineCavernMapRoom& R)
		{
			return R.Code == TEXT("T4") && R.WorldBounds.IsInsideOrOn(GetActorLocation());
		});
		if (!Plaza) return;
		Arena = Plaza->WorldBounds;
	}
	if (!bSealed && (Now < RetryAt || Maze->IsRoomEncounterLocked(Room))) return;
	const FBox Entry = bSealed ? Arena : Arena.ExpandBy(FVector(-170.,-170.,0.));
	APawn* Visitor = nullptr;
	for (auto It = World->GetPlayerControllerIterator(); It; ++It)
	{
		auto* PC = It->Get();
		APawn* Candidate = PC ? PC->GetPawn() : nullptr;
		if (IsArenaPlayer(Candidate, Entry)) { Visitor = Candidate; break; }
	}
	if (bSealed)
	{
		auto* Snake = Lord.Get();
		if (Snake && Snake->IsMonsterDead()) bCleared = true;
		if (Snake && !bCleared)
		{
			auto* AI = Cast<AMonsterAIController>(Snake->GetController());
			if (Visitor && AI)
			{
				ResetAt = Now + 8.;
				if (!IsArenaPlayer(AI->GetEncounterTarget(), Arena)) AI->SetSharedEncounterTarget(Visitor,Arena);
				return;
			}
			if (Now < ResetAt) return;
			Snake->Destroy();
			Lord.Reset();
		}
		if (!Maze->UnlockRoomAfterEncounter(Room, false) && Maze->IsRoomEncounterLocked(Room)) return;
		bSealed = false;
		RetryAt = Now + 2.;
		if (bCleared) GetWorldTimerManager().ClearTimer(EncounterTimer);
		return;
	}
	if (!Visitor) return;
	RetryAt = Now + 1.;
	// Prefer E_Elite on the slab apron. Keep the opening between the pillars clear.
	// The shared generator exposes room bounds but no cached spawn anchors.
	// Orbit the bell court within the room footprint; spawn collisions choose
	// the first clear floor candidate.
	const FVector BellGround = GetActorLocation();
	const FVector Preferred = BellGround + SwingDirection() * 580.;
	TArray<FVector> Grounds{Preferred, BellGround - SwingDirection() * 580.};
	const FVector Center(Arena.GetCenter().X, Arena.GetCenter().Y, BellGround.Z);
	const FVector Extent = Arena.GetExtent();
	for (const FVector2D& F : {FVector2D(-.55, -.55), FVector2D(.55, -.55),
		FVector2D(-.55, .55), FVector2D(.55, .55), FVector2D::ZeroVector})
		Grounds.AddUnique(Center + FVector(Extent.X * F.X, Extent.Y * F.Y, 0.));
	Grounds.Sort([Preferred](const FVector& A, const FVector& B)
	{
		return FVector::DistSquared2D(A,Preferred) < FVector::DistSquared2D(B,Preferred);
	});
	for (const FVector& Ground : Grounds)
	{
		if (!Entry.IsInsideOrOn(Ground) || FVector::Dist2D(Ground,GetActorLocation()) < 420. ||
			FVector::Dist2D(Ground,Visitor->GetActorLocation()) < 360.) continue;
		FActorSpawnParameters Params;
		Params.OverrideLevel = Maze->GetLevel();
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButDontSpawnIfColliding;
		const FRotator Facing = (Visitor->GetActorLocation() - Ground).GetSafeNormal2D().Rotation();
		auto* Snake = World->SpawnActor<ABelltailSerpentLord>(ABelltailSerpentLord::StaticClass(), Ground + FVector(0,0,108), Facing, Params);
		if (!Snake) continue;
		if (!Snake->GetController()) Snake->SpawnDefaultController();
		auto* AI = Cast<AMonsterAIController>(Snake->GetController());
		if (!AI || !Maze->LockRoomForEncounter(Room, false))
		{
			Snake->Destroy();
			return;
		}
		Lord = Snake;
		bSealed = true;
		ResetAt = Now + 8.;
		Snake->BindBell(this, Arena);
		AI->SetSharedEncounterTarget(Visitor,Arena);
		DungeonSpawnAudio::BroadcastMonsterSpawn(World, Ground);
		return;
	}
}

bool AHedgeThornBell::StrikeWithTail(ABelltailSerpentLord* Source, const FVector& Contact, const FVector& Direction, float Seconds)
{
	if (!HasAuthority() || !bSealed || bCleared || !IsValid(Source) || Lord.Get() != Source ||
		Source->IsMonsterDead() || Source->IsMonsterControlled() || !Shell->GetStaticMesh() ||
		Contact.ContainsNaN() || Direction.ContainsNaN()) return false;
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now-LastHit < .09 || Now-LastSound < .46) return false;
	// Sample the posed bronze, not the bounding box (which includes the two side ornaments).
	const FVector Local = Shell->GetComponentTransform().InverseTransformPosition(Contact);
	const double Side = Direction | SwingDirection();
	const double Across = bAlongY ? Local.Y : Local.X;
	const double Along = bAlongY ? -Local.X : Local.Y;
	if (FMath::Abs(Side) < .995 || FMath::Abs(Across) > 18. || FMath::Abs(Local.Z + 123.4) > 22. ||
		FMath::Abs(Along * Side + 80.) > 11.) return false;
	// The shell uses its triangle mesh for collision. Confirm bronze under the ridge even when
	// another player has set the pendulum in motion during the telegraph.
	FHitResult Bronze;
	FCollisionQueryParams Query(SCENE_QUERY_STAT(BelltailBronze), true, Source);
	if (!Shell->LineTraceComponent(Bronze, Contact - Direction * 12., Contact + Direction * 12., Query)) return false;
	ApplyImpact(true, Direction, 1.);
	for (auto It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		auto* PC = It->Get();
		APawn* Pawn = PC ? PC->GetPawn() : nullptr;
		if (!IsArenaPlayer(Pawn, Arena) || CombatControl::IsImmune(Pawn)) continue;
		if (const auto* HP = Pawn->FindComponentByClass<UFPSCombatHealthComponent>(); HP && HP->IsInvulnerable()) continue;
		if (auto* Status = UCombatStatusFormula::GetOrAdd(Pawn)) Status->AddSlow(Seconds, .5f);
	}
	return true;
}
