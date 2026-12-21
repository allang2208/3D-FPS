#include "VexHeavySuppressorComponent.h"
#include "SuppressorAssets.h"
#include "GunsmithSystem.h"
#include "../FPSGAMECharacter.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Engine/GameInstance.h"
#include "Net/UnrealNetwork.h"

UVexHeavySuppressorComponent::UVexHeavySuppressorComponent()
{
    PrimaryComponentTick.bCanEverTick = false;
    SetIsReplicatedByDefault(true);
}

void UVexHeavySuppressorComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME_CONDITION(UVexHeavySuppressorComponent, State, COND_OwnerOnly);
}

bool UVexHeavySuppressorComponent::IsValidKillVictim(const AActor* Victim, const AActor* Owner)
{
    if (!Victim || Victim == Owner)
        return false;
    if (Victim->ActorHasTag(TEXT("Friendly")) || Victim->ActorHasTag(TEXT("NPC"))
        || Victim->ActorHasTag(TEXT("PlayerAlly")) || Victim->ActorHasTag(TEXT("Companion")))
        return false;
    return true;
}

bool UVexHeavySuppressorComponent::HasStoredInstance(const FString& WeaponInstance) const
{
    return !WeaponInstance.IsEmpty()
        && (State.ArmedInstanceA == WeaponInstance || State.ArmedInstanceB == WeaponInstance);
}

bool UVexHeavySuppressorComponent::RemoveStoredInstance(const FString& WeaponInstance)
{
    if (WeaponInstance.IsEmpty()) return false;
    if (State.ArmedInstanceA == WeaponInstance)
    {
        State.ArmedInstanceA = MoveTemp(State.ArmedInstanceB);
        State.ArmedInstanceB.Reset();
        return true;
    }
    if (State.ArmedInstanceB == WeaponInstance)
    {
        State.ArmedInstanceB.Reset();
        return true;
    }
    return false;
}

void UVexHeavySuppressorComponent::OnRep_State()
{
    if (LocalConsumedRevision != State.Revision)
    {
        LocalConsumedInstanceA.Reset();
        LocalConsumedInstanceB.Reset();
        LocalConsumedRevision = State.Revision;
    }
}

void UVexHeavySuppressorComponent::ArmOnKillAuthority(const FString& WeaponInstance, AActor* Victim)
{
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->HasAuthority() || WeaponInstance.IsEmpty())
        return;
    if (Victim && !IsValidKillVictim(Victim, Owner))
        return;
    if (const auto* Health = Owner->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead())
        return;

    // Verify on authoritative profile that this exact weapon instance currently equips VEX-30M Heavy.
    const auto* Character = Cast<AFPSGAMECharacter>(Owner);
    const UColdSteelStatusModel* Model = Character ? ColdSteelAuthority::ForPawn(Character) : nullptr;
    const UGunsmithSystem* Gunsmith = Owner->GetGameInstance() ? Owner->GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;
    if (!Model || !Gunsmith)
        return;
    const FColdSteelItem* Item = Model->FindItem(WeaponInstance);
    if (!Item || Gunsmith->Installed(*Item).FindRef(TEXT("muzzle")) != SuppressorAssets::VexHeavyId)
        return;

    if (HasStoredInstance(WeaponInstance))
        return;

    if (State.ArmedInstanceA.IsEmpty())
        State.ArmedInstanceA = WeaponInstance;
    else if (State.ArmedInstanceB.IsEmpty())
        State.ArmedInstanceB = WeaponInstance;
    else
    {
        State.ArmedInstanceA = MoveTemp(State.ArmedInstanceB);
        State.ArmedInstanceB = WeaponInstance;
    }
    ++State.Revision;
    Owner->ForceNetUpdate();
}

void UVexHeavySuppressorComponent::NotifyKillAuthority(AActor* Victim)
{
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->HasAuthority() || !IsValidKillVictim(Victim, Owner))
        return;
    if (const auto* Health = Owner->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead())
        return;
    const auto* Character = Cast<AFPSGAMECharacter>(Owner);
    const UColdSteelStatusModel* Model = Character ? ColdSteelAuthority::ForPawn(Character) : nullptr;
    const UGunsmithSystem* Gunsmith = Owner->GetGameInstance() ? Owner->GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;
    if (!Model || !Gunsmith)
        return;

    if (Model->ActiveProductionTool())
        return;

    const FColdSteelItem* Main = Model->Equipped();
    const FColdSteelItem* ActiveGun = Main ? Main : Model->Equipped(Model->ActiveOffhandSlot());
    if (ActiveGun && Gunsmith->Installed(*ActiveGun).FindRef(TEXT("muzzle")) == SuppressorAssets::VexHeavyId)
    {
        ArmOnKillAuthority(ActiveGun->InstanceId, Victim);
    }
}

bool UVexHeavySuppressorComponent::ConsumeEmpoweredShotAuthority(const FString& WeaponInstance)
{
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->HasAuthority() || WeaponInstance.IsEmpty())
        return false;
    if (!RemoveStoredInstance(WeaponInstance))
        return false;

    ++State.Revision;
    Owner->ForceNetUpdate();
    return true;
}

void UVexHeavySuppressorComponent::PredictConsumeLocal(const FString& WeaponInstance)
{
    if (WeaponInstance.IsEmpty())
        return;
    if (GetOwner() && GetOwner()->HasAuthority())
        return;
    if (LocalConsumedRevision != State.Revision)
    {
        LocalConsumedInstanceA.Reset();
        LocalConsumedInstanceB.Reset();
        LocalConsumedRevision = State.Revision;
    }
    if (LocalConsumedInstanceA != WeaponInstance && LocalConsumedInstanceB != WeaponInstance)
    {
        if (LocalConsumedInstanceA.IsEmpty()) LocalConsumedInstanceA = WeaponInstance;
        else LocalConsumedInstanceB = WeaponInstance;
    }
}

void UVexHeavySuppressorComponent::HandleOwnerDeath()
{
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->HasAuthority())
        return;
    if (State.ArmedInstanceA.IsEmpty() && State.ArmedInstanceB.IsEmpty())
        return;
    State.ArmedInstanceA.Reset();
    State.ArmedInstanceB.Reset();
    ++State.Revision;
    Owner->ForceNetUpdate();
}

void UVexHeavySuppressorComponent::Configure(const UColdSteelStatusModel* InProfile)
{
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->HasAuthority() || !InProfile)
        return;
    const UGunsmithSystem* Gunsmith = Owner->GetGameInstance() ? Owner->GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;
    if (!Gunsmith)
        return;

    auto StillValid = [&](const FString& Inst) -> bool
    {
        if (Inst.IsEmpty()) return false;
        const FColdSteelItem* Item = InProfile->FindItem(Inst);
        return Item && Gunsmith->Installed(*Item).FindRef(TEXT("muzzle")) == SuppressorAssets::VexHeavyId;
    };

    bool bChanged = false;
    if (!State.ArmedInstanceB.IsEmpty() && !StillValid(State.ArmedInstanceB))
    {
        State.ArmedInstanceB.Reset();
        bChanged = true;
    }
    if (!State.ArmedInstanceA.IsEmpty() && !StillValid(State.ArmedInstanceA))
    {
        State.ArmedInstanceA = MoveTemp(State.ArmedInstanceB);
        State.ArmedInstanceB.Reset();
        bChanged = true;
    }
    if (bChanged)
    {
        ++State.Revision;
        Owner->ForceNetUpdate();
    }
}

bool UVexHeavySuppressorComponent::IsArmed(const FString& WeaponInstance) const
{
    if (!HasStoredInstance(WeaponInstance))
        return false;
    if (GetOwner() && !GetOwner()->HasAuthority() && LocalConsumedRevision == State.Revision)
    {
        if (LocalConsumedInstanceA == WeaponInstance || LocalConsumedInstanceB == WeaponInstance)
            return false;
    }
    return true;
}
