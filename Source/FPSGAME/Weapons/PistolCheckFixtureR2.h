#pragma once
#include "../UI/ColdSteelStatusModel.h"
#include "DualAkimboMW19Assets.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"

namespace PistolCheckR2
{
    template<class Profile>
    inline int64 Reserve(const Profile& State,const FString& Id)
    {
        if constexpr (requires { State.CarriedAmmo(Id); }) return State.CarriedAmmo(Id);
        else return State.AmmoPouch.FindRef(Id);
    }

    template<class Profile>
    inline void ClearFixtureReserve(Profile& State)
    {
        State.AmmoPouch.Reset();
        if constexpr (requires { State.CarriedAmmo(FString()); }) State.AmmoPouchVersion=2;
        else State.AmmoPouchVersion=1;
    }

    // Insert outside the item loop. The inventory operation may reallocate the item array.
    inline bool SeedReserves(UColdSteelStatusModel* Model,FColdSteelProfile& S,int32 Count)
    {
        ClearFixtureReserve(S);
        TSet<FString> Groups;
        for (const auto& Item : S.Items)
            if (ColdSteelInventory::IsDualPistol(Item)) Groups.Add(Model->AmmoGroupFor(Item));
        TSet<FString> Filled;
        for (const auto& Type : Model->AmmoCatalog())
        {
            if (!Type.Enabled || !Groups.Contains(Type.Group) || Filled.Contains(Type.Id)) continue;
            if (Reserve(S,Type.Id)!=0 || !Model->AddAmmoToState(S,Type.Id,Count) ||
                Reserve(S,Type.Id)!=Count) return false;
            Filled.Add(Type.Id);
        }
        for (const auto& Item : S.Items)
            if (ColdSteelInventory::IsDualPistol(Item) && !Filled.Contains(Model->AmmoDefinitionFor(Item))) return false;
        return !Groups.IsEmpty() && !Filled.IsEmpty();
    }

    // Count the actual case actors owned by this pawn. The legacy body array is no longer populated.
    inline TArray<TWeakObjectPtr<AActor>> CaseActors(AActor* Owner)
    {
        TArray<TWeakObjectPtr<AActor>> Found;
        if (!IsValid(Owner) || !Owner->GetWorld()) return Found;
        for (TActorIterator<AActor> It(Owner->GetWorld()); It; ++It)
        {
            AActor* A=*It;
            if (!IsValid(A) || A->GetOwner()!=Owner || !A->HasAnyFlags(RF_Transient)) continue;
            const auto* Shape=Cast<UBoxComponent>(A->GetRootComponent());
            if (!Shape || Shape->GetFName()!=TEXT("CaseBody")) continue;
            const auto* Part=A->FindComponentByClass<UStaticMeshComponent>();
            if (!Part || Part->GetAttachParent()!=Shape || !Part->GetStaticMesh()) continue;
            const FString Path=Part->GetStaticMesh()->GetPathName();
            if (Path.StartsWith(TEXT("/Game/Weapons/DualRevolverReload20261022/")) &&
                (Path.Contains(TEXT("_Case_")) || Path.Contains(TEXT("_Live_")))) Found.Add(A);
        }
        return Found;
    }

    struct FContact { float Release, Appear, Seat; };
    inline FContact Timing(int32 Side,bool Revolver,bool Speed,bool Empty)
    {
        if (Revolver)
        {
            const float Seat=Speed ? DualAkimboMW19Assets::RevolverSpeedSeatSource :
                DualAkimboMW19Assets::RevolverSingleSeatSource(Side,0);
            return {DualAkimboMW19Assets::RevolverEjectSource(Side),Speed?100.f/60.f:Seat-.36f,Seat};
        }
        const float Release=DualAkimboMW19Assets::MagDropReleaseSource(Side);
        const float Seat=DualAkimboMW19Assets::ReloadStages(Side,Empty).Insert;
        return {Release,FMath::Max(Release+.1f,Seat-.30f),Seat};
    }
}
