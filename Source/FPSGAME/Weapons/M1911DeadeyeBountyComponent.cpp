#include "M1911DeadeyeBountyComponent.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "M1911DeadeyeBounty.h"
#include "GunsmithSystem.h"
#include "../FPSGAMECharacter.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/WildlifeAnimal.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Props/FPSPracticeTarget.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/StatusEffectsComponent.h"
#include "Components/SkinnedMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/Pawn.h"
#include "HAL/PlatformTime.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"

namespace
{
	bool IsDedicatedServerDeadeye(const UActorComponent* Comp)
	{
		if (!Comp || Comp->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
			return true;
		const UWorld* W = Comp->GetWorld();
		const UGameInstance* GI = W ? W->GetGameInstance() : nullptr;
		return GI && GI->IsDedicatedServerInstance();
	}

	bool IsDeadeyeMeshPath(const FString& AssetPath)
	{
		return AssetPath == M1911DeadeyeBounty::MeshPath
			|| AssetPath == M1911DeadeyeBounty::LeftMeshPath
			|| AssetPath == M1911DeadeyeBounty::DualRightMeshPath
			|| AssetPath == M1911DeadeyeBounty::DualLeftMeshPath
			|| AssetPath == M1911DeadeyeBounty::DualMW19RightMeshPath
			|| AssetPath == M1911DeadeyeBounty::DualMW19LeftMeshPath;
	}

	int32 FindDeadeyePipsSlot(const USkinnedMeshComponent* Mesh)
	{
		const USkeletalMesh* Skel = Mesh ? Cast<USkeletalMesh>(Mesh->GetSkinnedAsset()) : nullptr;
		if (!Skel)
			return INDEX_NONE;
		const FName Target(M1911DeadeyeBounty::PipsSlotName);
		const TArray<FSkeletalMaterial>& Mats = Skel->GetMaterials();
		for (int32 i = 0; i < Mats.Num(); ++i)
		{
			if (Mats[i].MaterialSlotName == Target)
				return i;
		}
		return INDEX_NONE;
	}

	UMaterialInstanceDynamic* EnsurePipsMID(USkinnedMeshComponent* Mesh, int32 SlotIdx)
	{
		if (!IsValid(Mesh) || SlotIdx == INDEX_NONE)
			return nullptr;
		UMaterialInterface* Cur = Mesh->GetMaterial(SlotIdx);
		if (auto* Existing = Cast<UMaterialInstanceDynamic>(Cur))
			return Existing;
		return Mesh->CreateDynamicMaterialInstance(SlotIdx, Cur);
	}
}

UM1911DeadeyeBountyComponent::UM1911DeadeyeBountyComponent()
{
	SetIsReplicatedByDefault(true);
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false;
	PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
}

void UM1911DeadeyeBountyComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UM1911DeadeyeBountyComponent, State);
}

bool UM1911DeadeyeBountyComponent::IsValidCountedVictim(const AActor* Victim, const AActor* Shooter)
{
	if (!IsValid(Victim) || Victim == Shooter || Victim->IsActorBeingDestroyed())
		return false;
	if (Victim->ActorHasTag(TEXT("Friendly")) || Victim->ActorHasTag(TEXT("Companion")) || Victim->ActorHasTag(TEXT("Player")))
		return false;
	if (Shooter && RangedAttackQuery::IsFriendlyUnit(Shooter, Victim))
		return false;
	if (const auto* Pawn = Cast<APawn>(Victim); Pawn && Pawn->IsPlayerControlled())
		return false;
	if (Victim->FindComponentByClass<UMonsterCombatComponent>() != nullptr)
		return true;
	if (Victim->IsA<AFPSPracticeTarget>())
		return true;
	if (Victim->IsA<AColdSteelAnimal>())
		return true;
	return false;
}

const UColdSteelStatusModel* UM1911DeadeyeBountyComponent::ResolveModel() const
{
	const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
	if (!Char)
		return Profile.Get();
	if (Char->HasAuthority())
	{
		if (const UColdSteelStatusModel* Auth = ColdSteelAuthority::ForPawn(Char))
			return Auth;
		if (const UColdSteelStatusModel* Shadow = Char->GetNetShadowProfile())
			return Shadow;
	}
	if (Profile.IsValid())
		return Profile.Get();
	if (Char->IsLocallyControlled() && Char->GetGameInstance())
		return Char->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
	return nullptr;
}

double UM1911DeadeyeBountyComponent::ServerClock() const
{
	const UWorld* W = GetWorld();
	const AGameStateBase* GS = W ? W->GetGameState() : nullptr;
	return GS ? GS->GetServerWorldTimeSeconds() : (W ? W->GetTimeSeconds() : 0.0);
}

bool UM1911DeadeyeBountyComponent::HasDeadeyeGripOnInstance(const FString& InstanceId) const
{
	if (InstanceId.IsEmpty())
		return false;
	const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
	const UColdSteelStatusModel* Model = ResolveModel();
	const UGunsmithSystem* Gunsmith = (Char && Char->GetGameInstance())
		? Char->GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;
	if (!Model || !Gunsmith || Model->ActiveProductionTool())
		return false;

	auto Matches = [&](const FColdSteelItem* Item) -> bool
	{
		return Item && Item->InstanceId == InstanceId
			&& M1911DeadeyeBounty::HasGripInstalled(Item->Definition, Gunsmith->Installed(*Item));
	};

	const FColdSteelItem* Main = Model->Equipped();
	if (Matches(Main))
		return true;
	const FColdSteelItem* Off = Model->Equipped(Model->ActiveOffhandSlot());
	const bool bOffhandActive = Off && (!Main || ColdSteelInventory::IsDualPistol(*Main));
	return bOffhandActive && Matches(Off);
}

FString UM1911DeadeyeBountyComponent::FindAnyActiveDeadeyeGripInstance() const
{
	const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
	const UColdSteelStatusModel* Model = ResolveModel();
	const UGunsmithSystem* Gunsmith = (Char && Char->GetGameInstance())
		? Char->GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;
	if (!Model || !Gunsmith || Model->ActiveProductionTool())
		return FString();

	auto HasGrip = [&](const FColdSteelItem* Item) -> bool
	{
		return Item && !Item->InstanceId.IsEmpty()
			&& M1911DeadeyeBounty::HasGripInstalled(Item->Definition, Gunsmith->Installed(*Item));
	};

	const FColdSteelItem* Main = Model->Equipped();
	if (HasGrip(Main))
		return Main->InstanceId;
	const FColdSteelItem* Off = Model->Equipped(Model->ActiveOffhandSlot());
	const bool bOffhandActive = Off && (!Main || ColdSteelInventory::IsDualPistol(*Main));
	if (bOffhandActive && HasGrip(Off))
		return Off->InstanceId;
	return FString();
}

void UM1911DeadeyeBountyComponent::CollectActiveDeadeyeHands(TArray<TPair<FString, bool>, TInlineAllocator<2>>& OutHands) const
{
	OutHands.Reset();
	const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
	const UColdSteelStatusModel* Model = ResolveModel();
	const UGunsmithSystem* Gunsmith = (Char && Char->GetGameInstance())
		? Char->GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;
	if (!Model || !Gunsmith || Model->ActiveProductionTool())
		return;

	auto TryAdd = [&](const FColdSteelItem* Item, bool bLeftHand)
	{
		if (!Item || Item->InstanceId.IsEmpty())
			return;
		if (!M1911DeadeyeBounty::InstalledOnItem(*Item, Gunsmith))
			return;
		for (const auto& Existing : OutHands)
		{
			if (Existing.Key == Item->InstanceId)
				return;
		}
		OutHands.Emplace(Item->InstanceId, bLeftHand);
	};

	const FColdSteelItem* Main = Model->Equipped();
	const FColdSteelItem* Off = Model->Equipped(Model->ActiveOffhandSlot());
	const bool bOffhandActive = Off && (!Main || ColdSteelInventory::IsDualPistol(*Main));
	if (bOffhandActive)
		TryAdd(Off, true);
	TryAdd(Main, false);
}

void UM1911DeadeyeBountyComponent::ResolveCanonicalActiveInstances(FString& OutA, FString& OutB) const
{
	OutA.Reset();
	OutB.Reset();
	TArray<TPair<FString, bool>, TInlineAllocator<2>> ActiveHands;
	CollectActiveDeadeyeHands(ActiveHands);
	if (ActiveHands.Num() == 1)
	{
		OutA = ActiveHands[0].Key;
	}
	else if (ActiveHands.Num() >= 2)
	{
		// Canonical lexicographical order prevents false resets if hand order ever shifts.
		if (ActiveHands[0].Key <= ActiveHands[1].Key)
		{
			OutA = ActiveHands[0].Key;
			OutB = ActiveHands[1].Key;
		}
		else
		{
			OutA = ActiveHands[1].Key;
			OutB = ActiveHands[0].Key;
		}
	}
}

bool UM1911DeadeyeBountyComponent::SyncTrackedInstancesAuthority()
{
	FString CanonA, CanonB;
	ResolveCanonicalActiveInstances(CanonA, CanonB);
	if (State.TrackedInstanceA == CanonA && State.TrackedInstanceB == CanonB)
		return false;

	// Any weapon switch, unequip, dual-hand swap, or Deadeye body removal resets the shared progress bar cleanly.
	State.TrackedInstanceA = CanonA;
	State.TrackedInstanceB = CanonB;
	State.Stacks = 0;
	ResetRecentFireSeqs();
	return true;
}

bool UM1911DeadeyeBountyComponent::IsTrackedInstance(const FString& InstanceId) const
{
	return !InstanceId.IsEmpty()
		&& (State.TrackedInstanceA == InstanceId || State.TrackedInstanceB == InstanceId);
}

bool UM1911DeadeyeBountyComponent::HasRecentFireSeq(uint32 FireSequence) const
{
	if (FireSequence == 0)
		return false;
	for (int32 i = 0; i < FireSeqRingSize; ++i)
	{
		if (RecentFireSeqs[i] == FireSequence)
			return true;
	}
	return false;
}

void UM1911DeadeyeBountyComponent::RecordRecentFireSeq(uint32 FireSequence)
{
	if (FireSequence == 0)
		return;
	RecentFireSeqs[RecentFireSeqHead] = FireSequence;
	RecentFireSeqHead = static_cast<uint8>((RecentFireSeqHead + 1) % FireSeqRingSize);
}

void UM1911DeadeyeBountyComponent::ResetRecentFireSeqs()
{
	for (int32 i = 0; i < FireSeqRingSize; ++i)
		RecentFireSeqs[i] = 0;
	RecentFireSeqHead = 0;
}

void UM1911DeadeyeBountyComponent::Configure(const UColdSteelStatusModel* InProfile)
{
	if (InProfile)
		Profile = InProfile;

	// Server-authoritative reset: switching weapons, unequipping/swapping an active M1911, switching to a tool,
	// or removing the Deadeye Bounty body mod immediately resets the shared progress bar to 0.
	if (AActor* Owner = GetOwner(); Owner && Owner->HasAuthority())
	{
		bool bDirty = SyncTrackedInstancesAuthority();

		if ((!State.GripSurgeInstanceId.IsEmpty() || State.GripSurgeEndServerTime > 0.0)
			&& !HasDeadeyeGripOnInstance(State.GripSurgeInstanceId))
		{
			State.GripSurgeEndServerTime = 0.0;
			State.GripSurgeInstanceId.Reset();
			bDirty = true;
		}

		if (bDirty)
		{
			++State.Revision;
			Owner->ForceNetUpdate();
		}
	}

	bPipsCachesDirty = true;
	bReceivedInitialState = true;
	SyncLocalAnimTrackers(false, true);
	if (IsActiveEquipped())
	{
		LoadHUD();
		LoadFinaleAudio();
	}
	UpdatePipsMIDs();
	NotifyStatusTilesIfChanged(true);
	RefreshTickState();
}

void UM1911DeadeyeBountyComponent::EndPlay(const EEndPlayReason::Type Reason)
{
	if (HUDLoad)
		HUDLoad->CancelHandle();
	HUDLoad.Reset();
	HUDMaterialMID = nullptr;

	if (AudioLoad)
		AudioLoad->CancelHandle();
	AudioLoad.Reset();
	TallyCueSound = nullptr;
	FinalePingA = nullptr;
	FinalePingD = nullptr;
	FinalePingA3D = nullptr;
	FinalePingD3D = nullptr;
	PipsCaches.Reset();
	Super::EndPlay(Reason);
}

void UM1911DeadeyeBountyComponent::LoadHUD() const
{
	if (IsDedicatedServerDeadeye(this))
		return;
	const auto* Pawn = Cast<APawn>(GetOwner());
	if (!Pawn || !Pawn->IsLocallyControlled())
		return;
	if (HUDMaterialMID)
		return;

	const FSoftObjectPath CrestPath(HUDMaterialPath);
	if (auto* CrestParent = Cast<UMaterialInterface>(CrestPath.ResolveObject()))
	{
		HUDMaterialMID = UMaterialInstanceDynamic::Create(CrestParent, const_cast<UM1911DeadeyeBountyComponent*>(this));
		return;
	}
	if (HUDLoad && !HUDLoad->HasLoadCompleted())
		return;

	UM1911DeadeyeBountyComponent* MutableThis = const_cast<UM1911DeadeyeBountyComponent*>(this);
	HUDLoad = UAssetManager::GetStreamableManager().RequestAsyncLoad(
		CrestPath,
		FStreamableDelegate::CreateWeakLambda(MutableThis, [MutableThis, CrestPath]()
		{
			if (IsDedicatedServerDeadeye(MutableThis))
				return;
			if (auto* CrestParent = Cast<UMaterialInterface>(CrestPath.ResolveObject()))
			{
				if (!MutableThis->HUDMaterialMID)
					MutableThis->HUDMaterialMID = UMaterialInstanceDynamic::Create(CrestParent, MutableThis);
			}
		}));
}

void UM1911DeadeyeBountyComponent::LoadFinaleAudio() const
{
	if (IsDedicatedServerDeadeye(this))
		return;
	if (TallyCueSound && FinalePingA && FinalePingD && FinalePingA3D && FinalePingD3D)
		return;

	const FSoftObjectPath PathTally(TallyCueSoundPath);
	const FSoftObjectPath PathA(FinalePingASoundPath);
	const FSoftObjectPath PathD(FinalePingDSoundPath);
	const FSoftObjectPath PathA3D(FinalePingA3DSoundPath);
	const FSoftObjectPath PathD3D(FinalePingD3DSoundPath);

	if (!TallyCueSound) TallyCueSound = Cast<USoundBase>(PathTally.ResolveObject());
	if (!FinalePingA)   FinalePingA   = Cast<USoundBase>(PathA.ResolveObject());
	if (!FinalePingD)   FinalePingD   = Cast<USoundBase>(PathD.ResolveObject());
	if (!FinalePingA3D) FinalePingA3D = Cast<USoundBase>(PathA3D.ResolveObject());
	if (!FinalePingD3D) FinalePingD3D = Cast<USoundBase>(PathD3D.ResolveObject());
	if (TallyCueSound && FinalePingA && FinalePingD && FinalePingA3D && FinalePingD3D)
		return;
	if (AudioLoad && !AudioLoad->HasLoadCompleted())
		return;

	UM1911DeadeyeBountyComponent* MutableThis = const_cast<UM1911DeadeyeBountyComponent*>(this);
	AudioLoad = UAssetManager::GetStreamableManager().RequestAsyncLoad(
		TArray<FSoftObjectPath>{PathTally, PathA, PathD, PathA3D, PathD3D},
		FStreamableDelegate::CreateWeakLambda(MutableThis, [MutableThis, PathTally, PathA, PathD, PathA3D, PathD3D]()
		{
			if (IsDedicatedServerDeadeye(MutableThis))
				return;
			if (!MutableThis->TallyCueSound) MutableThis->TallyCueSound = Cast<USoundBase>(PathTally.ResolveObject());
			if (!MutableThis->FinalePingA)   MutableThis->FinalePingA   = Cast<USoundBase>(PathA.ResolveObject());
			if (!MutableThis->FinalePingD)   MutableThis->FinalePingD   = Cast<USoundBase>(PathD.ResolveObject());
			if (!MutableThis->FinalePingA3D) MutableThis->FinalePingA3D = Cast<USoundBase>(PathA3D.ResolveObject());
			if (!MutableThis->FinalePingD3D) MutableThis->FinalePingD3D = Cast<USoundBase>(PathD3D.ResolveObject());
		}));
}

UMaterialInstanceDynamic* UM1911DeadeyeBountyComponent::HUDMaterial(bool /*bLeftHand*/) const
{
	if (IsDedicatedServerDeadeye(this))
		return nullptr;
	const auto* Pawn = Cast<APawn>(GetOwner());
	if (!Pawn || !Pawn->IsLocallyControlled())
		return nullptr;
	if (!HUDMaterialMID)
		LoadHUD();
	return HUDMaterialMID.Get();
}

void UM1911DeadeyeBountyComponent::NotifyWorldWeaponChanged()
{
	bPipsCachesDirty = true;
	UpdatePipsMIDs();
	NotifyStatusTilesIfChanged(false);
	RefreshTickState();
}

void UM1911DeadeyeBountyComponent::HandleOwnerDeath()
{
	AActor* Owner = GetOwner();
	if (!Owner || !Owner->HasAuthority())
		return;
	if (!HasAnyTrackedInstance() && State.Stacks == 0
		&& State.GripSurgeInstanceId.IsEmpty() && State.GripSurgeEndServerTime <= 0.0)
		return;
	State.TrackedInstanceA.Reset();
	State.TrackedInstanceB.Reset();
	State.Stacks = 0;
	State.GripSurgeEndServerTime = 0.0;
	State.GripSurgeInstanceId.Reset();
	ResetRecentFireSeqs();
	++State.Revision;
	Owner->ForceNetUpdate();
	SyncLocalAnimTrackers(false, true);
	UpdatePipsMIDs();
	NotifyStatusTilesIfChanged(true);
	RefreshTickState();
}

void UM1911DeadeyeBountyComponent::AddCritStackAuthority(const FString& WeaponInstance, uint32 FireSequence, AActor* Victim)
{
	AActor* Owner = GetOwner();
	if (!Owner || !Owner->HasAuthority() || WeaponInstance.IsEmpty())
		return;
	if (Victim && !IsValidCountedVictim(Victim, Owner))
		return;
	if (const auto* Health = Owner->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead())
		return;

	// Guard against stale in-flight rounds after weapon swap while ensuring first shot works even before an explicit Configure().
	if (!IsTrackedInstance(WeaponInstance))
	{
		SyncTrackedInstancesAuthority();
		if (!IsTrackedInstance(WeaponInstance))
			return;
	}
	if (HasRecentFireSeq(FireSequence))
		return;
	if (State.Stacks >= FinaleTriggerStacks)
		return;

	RecordRecentFireSeq(FireSequence);
	State.Stacks = static_cast<uint8>(FMath::Min<int32>(int32(State.Stacks) + 1, FinaleTriggerStacks));
	++State.Revision;
	Owner->ForceNetUpdate();

	SyncLocalAnimTrackers(true, false);
	UpdatePipsMIDs();
	NotifyStatusTilesIfChanged(false);
	RefreshTickState();
}

bool UM1911DeadeyeBountyComponent::ConsumeFinaleOnHitAuthority(const FString& WeaponInstance, uint32 FireSequence,
	const FVector& ImpactPoint, bool bWasWeakpoint, AActor* Victim)
{
	AActor* Owner = GetOwner();
	if (!Owner || !Owner->HasAuthority() || WeaponInstance.IsEmpty())
		return false;
	if (Victim && !IsValidCountedVictim(Victim, Owner))
		return false;
	if (!IsTrackedInstance(WeaponInstance))
		return false;
	if (State.Stacks < FinaleTriggerStacks)
		return false;
	if (HasRecentFireSeq(FireSequence))
		return false;

	RecordRecentFireSeq(FireSequence);
	State.Stacks = 0;
	State.FinaleCounter = static_cast<uint8>(State.FinaleCounter + 1);
	State.bLastFinaleWasWeakpoint = bWasWeakpoint;

	FString GripOwnerId;
	if (HasDeadeyeGripOnInstance(WeaponInstance))
		GripOwnerId = WeaponInstance;
	else
		GripOwnerId = FindAnyActiveDeadeyeGripInstance();
	if (!GripOwnerId.IsEmpty())
	{
		State.GripSurgeEndServerTime = ServerClock() + double(GripSurgeDurationSeconds);
		State.GripSurgeInstanceId = GripOwnerId;
	}

	++State.Revision;
	Owner->ForceNetUpdate();

	SyncLocalAnimTrackers(false, false);
	MulticastFinaleCue(ImpactPoint, bWasWeakpoint);
	UpdatePipsMIDs();
	NotifyStatusTilesIfChanged(false);
	RefreshTickState();
	return true;
}

void UM1911DeadeyeBountyComponent::MulticastFinaleCue_Implementation(FVector_NetQuantize ImpactPoint, bool bWasWeakpoint)
{
	if (IsDedicatedServerDeadeye(this))
		return;
	PlayFinaleSound(FVector(ImpactPoint), bWasWeakpoint);
}

int32 UM1911DeadeyeBountyComponent::StacksFor(const FString& WeaponInstance) const
{
	if (!IsTrackedInstance(WeaponInstance))
		return 0;
	return FMath::Clamp<int32>(int32(State.Stacks), 0, FinaleTriggerStacks);
}

bool UM1911DeadeyeBountyComponent::IsFinaleArmedFor(const FString& WeaponInstance) const
{
	return StacksFor(WeaponInstance) >= FinaleTriggerStacks;
}

int32 UM1911DeadeyeBountyComponent::MaxActiveStacks() const
{
	FString CanonA, CanonB;
	ResolveCanonicalActiveInstances(CanonA, CanonB);
	if (CanonA.IsEmpty() || State.TrackedInstanceA != CanonA || State.TrackedInstanceB != CanonB)
		return 0;
	return FMath::Clamp<int32>(int32(State.Stacks), 0, FinaleTriggerStacks);
}

bool UM1911DeadeyeBountyComponent::HasAnyFinaleArmed() const
{
	return MaxActiveStacks() >= FinaleTriggerStacks;
}

bool UM1911DeadeyeBountyComponent::IsActiveEquipped() const
{
	TArray<TPair<FString, bool>, TInlineAllocator<2>> ActiveHands;
	CollectActiveDeadeyeHands(ActiveHands);
	return !ActiveHands.IsEmpty();
}

float UM1911DeadeyeBountyComponent::GripSurgeRemainingSeconds() const
{
	if (State.GripSurgeEndServerTime <= 0.0 || State.GripSurgeInstanceId.IsEmpty())
		return 0.f;
	const double Rem = State.GripSurgeEndServerTime - ServerClock();
	return Rem > 0.0 ? static_cast<float>(Rem) : 0.f;
}

float UM1911DeadeyeBountyComponent::MoveSpeedMultiplierFor(const AActor* Owner)
{
	const auto* Comp = Owner ? Owner->FindComponentByClass<UM1911DeadeyeBountyComponent>() : nullptr;
	return (Comp && Comp->IsGripSurgeActive()) ? GripSurgeMoveSpeedMultiplier : 1.f;
}

float UM1911DeadeyeBountyComponent::RecoilMultiplierFor(const AActor* Owner)
{
	const auto* Comp = Owner ? Owner->FindComponentByClass<UM1911DeadeyeBountyComponent>() : nullptr;
	return (Comp && Comp->IsGripSurgeActive()) ? GripSurgeRecoilMultiplier : 1.f;
}

void UM1911DeadeyeBountyComponent::GetHUDDisplayState(TArray<FM1911DeadeyeHUDHand, TInlineAllocator<2>>& OutHands) const
{
	OutHands.Reset();
	FString CanonA, CanonB;
	ResolveCanonicalActiveInstances(CanonA, CanonB);
	if (CanonA.IsEmpty())
		return;

	// Unified shared progress bar across single-wield, lone left-hand, and dual-wield Deadeye Bounty!
	const bool bMatchesTracked = (State.TrackedInstanceA == CanonA && State.TrackedInstanceB == CanonB);
	const double Now = FPlatformTime::Seconds();
	FM1911DeadeyeHUDHand Hand;
	Hand.Stacks = bMatchesTracked ? FMath::Clamp<int32>(int32(State.Stacks), 0, FinaleTriggerStacks) : 0;
	Hand.bArmed = Hand.Stacks >= FinaleTriggerStacks;
	Hand.bLeftHand = false;
	if (bMatchesTracked)
	{
		Hand.LastLitIndex = SharedAnim.LastLitIndex;
		Hand.IgnitionAge = static_cast<float>(FMath::Max(0.0, Now - SharedAnim.LastLitTime));
		Hand.FinaleAge = static_cast<float>(FMath::Max(0.0, Now - SharedAnim.LastFinaleTime));
		Hand.bFinaleWeakpoint = SharedAnim.bLastFinaleWeakpoint;
	}
	OutHands.Add(Hand);
}

void UM1911DeadeyeBountyComponent::OnRep_State()
{
	const bool bPlayCue = bReceivedInitialState;
	bReceivedInitialState = true;
	if (PipsCaches.IsEmpty())
		bPipsCachesDirty = true;
	if (HasAnyTrackedInstance())
		LoadFinaleAudio();
	SyncLocalAnimTrackers(bPlayCue, !bPlayCue);
	UpdatePipsMIDs();
	NotifyStatusTilesIfChanged(false);
	RefreshTickState();
}

void UM1911DeadeyeBountyComponent::SyncLocalAnimTrackers(bool bPlayLocalTallyCue, bool bSuppressAnim)
{
	if (IsDedicatedServerDeadeye(this))
		return;

	if (!HasAnyTrackedInstance())
	{
		SharedAnim = {};
		return;
	}

	const double Now = FPlatformTime::Seconds();
	const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
	const bool bPlayCue = !bSuppressAnim && bPlayLocalTallyCue && Char && Char->IsLocallyControlled();

	if (State.FinaleCounter != SharedAnim.LastFinaleCounter)
	{
		SharedAnim.LastFinaleCounter = State.FinaleCounter;
		SharedAnim.bLastFinaleWeakpoint = State.bLastFinaleWasWeakpoint;
		if (!bSuppressAnim)
			SharedAnim.LastFinaleTime = Now;
		SharedAnim.LastStacks = State.Stacks;
		SharedAnim.LastLitIndex = FinaleTriggerStacks;
		return;
	}

	if (!bSuppressAnim && State.Stacks > SharedAnim.LastStacks)
	{
		SharedAnim.LastLitIndex = int32(State.Stacks) - 1;
		SharedAnim.LastLitTime = Now;
		if (bPlayCue)
			PlayLocalTallySound(int32(State.Stacks));
	}
	else if (State.Stacks < SharedAnim.LastStacks)
	{
		SharedAnim.LastLitIndex = -1;
		SharedAnim.LastLitTime = -100.0;
	}
	SharedAnim.LastStacks = State.Stacks;
}

void UM1911DeadeyeBountyComponent::PlayLocalTallySound(int32 NewStacks) const
{
	if (IsDedicatedServerDeadeye(this))
		return;
	USoundBase* Cue = TallyCueSound.Get();
	if (!Cue)
	{
		LoadFinaleAudio();
		Cue = LoadObject<USoundBase>(nullptr, TallyCueSoundPath);
		TallyCueSound = Cue;
	}
	if (Cue)
	{
		const bool bArmedNow = NewStacks >= FinaleTriggerStacks;
		const float Vol = bArmedNow ? 0.56f : 0.34f;
		const float Pitch = bArmedNow ? 1.56f : (1.10f + 0.06f * float(FMath::Clamp(NewStacks, 1, FinaleTriggerStacks)));
		UGameplayStatics::PlaySound2D(this, Cue, Vol, Pitch);
	}
}

void UM1911DeadeyeBountyComponent::PlayFinaleSound(const FVector& /*ImpactPoint*/, bool bWasWeakpoint) const
{
	if (IsDedicatedServerDeadeye(this))
		return;
	const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
	const bool bLocal = Char && Char->IsLocallyControlled();

	// Random 50/50 selection between approved Garand-inspired Candidate A & Candidate D with ±1.5% organic pitch variation
	const bool bPickD = FMath::RandBool();
	const float Pitch = FMath::FRandRange(0.985f, 1.015f) * (bWasWeakpoint ? 1.02f : 1.0f);

	if (bLocal)
	{
		USoundBase* Ping = bPickD ? FinalePingD.Get() : FinalePingA.Get();
		if (!Ping)
		{
			LoadFinaleAudio();
			Ping = LoadObject<USoundBase>(nullptr, bPickD ? FinalePingDSoundPath : FinalePingASoundPath);
		}
		if (Ping)
			UGameplayStatics::PlaySound2D(this, Ping, bWasWeakpoint ? 0.96f : 0.86f, Pitch);
	}
	else if (Char)
	{
		USoundBase* Ping3D = bPickD ? FinalePingD3D.Get() : FinalePingA3D.Get();
		if (!Ping3D)
		{
			LoadFinaleAudio();
			Ping3D = LoadObject<USoundBase>(nullptr, bPickD ? FinalePingD3DSoundPath : FinalePingA3DSoundPath);
		}
		if (Ping3D)
		{
			if (USceneComponent* Root = Char->GetRootComponent())
			{
				ColdSteelSpatialAudio::SpawnAttached(Ping3D, Root, EColdSteelAudioTier::BowAndMelee, NAME_None, FVector(0.f, 0.f, 52.f), EAttachLocation::KeepRelativeOffset, true, bWasWeakpoint ? 0.90f : 0.78f, Pitch);
			}
			else
			{
				ColdSteelSpatialAudio::PlayAtLocation(this, Ping3D, Char->GetActorLocation() + FVector(0.f, 0.f, 52.f), EColdSteelAudioTier::BowAndMelee, bWasWeakpoint ? 0.90f : 0.78f, Pitch);
			}
		}
	}
}

void UM1911DeadeyeBountyComponent::RebuildPipsCaches()
{
	PipsCaches.Reset();
	bPipsCachesDirty = false;
	AActor* Owner = GetOwner();
	if (!Owner)
		return;

	TArray<USkinnedMeshComponent*> Skels;
	Owner->GetComponents<USkinnedMeshComponent>(Skels);
	for (USkinnedMeshComponent* Sk : Skels)
	{
		const USkeletalMesh* Asset = IsValid(Sk) ? Cast<USkeletalMesh>(Sk->GetSkinnedAsset()) : nullptr;
		if (!Asset)
			continue;
		const FString AssetPath = Asset->GetPathName();
		if (!IsDeadeyeMeshPath(AssetPath))
			continue;
		const int32 PipsSlot = FindDeadeyePipsSlot(Sk);
		if (PipsSlot == INDEX_NONE)
			continue;
		FPipsMIDCache& Entry = PipsCaches.AddDefaulted_GetRef();
		Entry.Mesh = Sk;
		Entry.Asset = Asset;
		Entry.SlotIdx = PipsSlot;
		Entry.MID = EnsurePipsMID(Sk, PipsSlot);
	}
}

void UM1911DeadeyeBountyComponent::UpdatePipsMIDs()
{
	if (IsDedicatedServerDeadeye(this))
		return;
	AActor* Owner = GetOwner();
	if (!Owner)
		return;

	if (!bPipsCachesDirty)
	{
		for (const FPipsMIDCache& Entry : PipsCaches)
		{
			USkinnedMeshComponent* Sk = Entry.Mesh.Get();
			if (!IsValid(Sk) || Cast<USkeletalMesh>(Sk->GetSkinnedAsset()) != Entry.Asset.Get())
			{
				bPipsCachesDirty = true;
				break;
			}
		}
	}
	if (bPipsCachesDirty)
		RebuildPipsCaches();
	if (PipsCaches.IsEmpty())
		return;

	const auto* Char = Cast<AFPSGAMECharacter>(Owner);
	const float AdsDim = (Char && Char->IsAiming()) ? 1.0f : 0.0f;
	const double Now = FPlatformTime::Seconds();

	// Unified progress bar drives ALL active 1P/Dual/3P Deadeye Bounty gun-body pips in unison
	// (works identically for Host, Owning Client, and remote SimulatedProxy 3P teammates!).
	const bool bHasTracked = HasAnyTrackedInstance();
	const bool bInFinaleBurst = bHasTracked && (Now - SharedAnim.LastFinaleTime) < double(FinaleBurstSeconds);
	const int32 ClampedStacks = bHasTracked ? FMath::Clamp<int32>(int32(State.Stacks), 0, FinaleTriggerStacks) : 0;
	const float Lit = bInFinaleBurst ? float(MaxStacks) : float(ClampedStacks);
	const float Armed = (bInFinaleBurst || ClampedStacks >= FinaleTriggerStacks) ? 1.0f : 0.0f;

	for (FPipsMIDCache& Entry : PipsCaches)
	{
		USkinnedMeshComponent* Sk = Entry.Mesh.Get();
		if (!IsValid(Sk))
			continue;
		UMaterialInstanceDynamic* Mid = Entry.MID.Get();
		if (!Mid || Sk->GetMaterial(Entry.SlotIdx) != Mid)
		{
			Mid = EnsurePipsMID(Sk, Entry.SlotIdx);
			Entry.MID = Mid;
			Entry.LastLit = -1.f;
			Entry.LastArmed = -1.f;
			Entry.LastAdsDim = -1.f;
		}
		if (!Mid)
			continue;

		const float TargetAds = Sk->bOnlyOwnerSee ? AdsDim : 0.0f;

		if (!FMath::IsNearlyEqual(Entry.LastLit, Lit, 1e-3f))
		{
			Mid->SetScalarParameterValue(ParamLit, Lit);
			Entry.LastLit = Lit;
		}
		if (!FMath::IsNearlyEqual(Entry.LastArmed, Armed, 1e-3f))
		{
			Mid->SetScalarParameterValue(ParamArmed, Armed);
			Entry.LastArmed = Armed;
		}
		if (!FMath::IsNearlyEqual(Entry.LastAdsDim, TargetAds, 1e-3f))
		{
			Mid->SetScalarParameterValue(ParamAdsDim, TargetAds);
			Entry.LastAdsDim = TargetAds;
		}
	}
}

void UM1911DeadeyeBountyComponent::NotifyStatusTilesIfChanged(bool bForce)
{
	if (IsDedicatedServerDeadeye(this))
		return;
	auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
	if (!Char || !Char->IsLocallyControlled())
		return;
	const int32 CurStacks = MaxActiveStacks();
	const bool bCurArmed = CurStacks >= FinaleTriggerStacks;
	const bool bCurGripSurge = IsGripSurgeActive();
	const double CurSurgeEnd = bCurGripSurge ? State.GripSurgeEndServerTime : 0.0;
	const bool bSurgeRefreshed = !FMath::IsNearlyEqual(CurSurgeEnd, LastNotifiedGripSurgeEnd, 0.05);
	if (bForce || CurStacks != LastNotifiedStacks || bCurArmed != bLastNotifiedArmed
		|| bCurGripSurge != bLastNotifiedGripSurge || bSurgeRefreshed)
	{
		LastNotifiedStacks = CurStacks;
		bLastNotifiedArmed = bCurArmed;
		bLastNotifiedGripSurge = bCurGripSurge;
		LastNotifiedGripSurgeEnd = CurSurgeEnd;
		UStatusEffectsComponent::Notify(Char);
	}
}

void UM1911DeadeyeBountyComponent::RefreshTickState()
{
	if (IsDedicatedServerDeadeye(this))
	{
		SetComponentTickEnabled(false);
		return;
	}
	const double Now = FPlatformTime::Seconds();
	const bool bAnimActive = (Now - SharedAnim.LastFinaleTime) < double(FinaleBurstSeconds + 0.08f);
	const bool bGripSurgeActive = IsGripSurgeActive() || bLastNotifiedGripSurge;
	const bool bNeedTick = bAnimActive || bGripSurgeActive || (IsActiveEquipped() && State.Stacks > 0);
	SetComponentTickEnabled(bNeedTick);
}

void UM1911DeadeyeBountyComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	UpdatePipsMIDs();
	NotifyStatusTilesIfChanged(false);
	RefreshTickState();
}
