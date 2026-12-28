#include "DesertEagleFerro.h"
#include "GunsmithSystem.h"
#include "../UI/ColdSteelItemReadCache.h"
#include "Serialization/JsonSerializer.h"
#include "Animation/MorphTarget.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace DesertEagleFerro
{
    static const FName Optic(TEXT("Seat_Optic"));
    static const FName Muzzle(TEXT("Seat_Muzzle"));
    static const FName Tactical(TEXT("Seat_Tactical"));
    static const FName Shell(TEXT("M_DE50_Ferro_Shell"));

    bool IsMesh(const USkeletalMesh* Mesh)
    {
        return Mesh && Mesh->GetMaterials().ContainsByPredicate([](const FSkeletalMaterial& Mat) { return Mat.MaterialSlotName == Shell; });
    }

    bool InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith)
    {
        return Item.Definition == Weapon && Gunsmith && Gunsmith->Installed(Item).FindRef(Slot) == Id;
    }

    bool SingleSelected(const FColdSteelItem& Item)
    {
        if (Item.Definition != Weapon) return false;
        const auto Data = ColdSteelItemData::Read(Item.Data);
        bool bSingle = false;
        return Data && Data->TryGetBoolField(ModeKey, bSingle) && bSingle;
    }

    bool SetSingle(FColdSteelItem& Item, bool bSingle)
    {
        if (Item.Definition != Weapon) return false;
        TSharedPtr<FJsonObject> Data;
        if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data), Data) || !Data) return false;
        if (bSingle) Data->SetBoolField(ModeKey, true);
        else Data->RemoveField(ModeKey);
        FString Json;
        if (!FJsonSerializer::Serialize(Data.ToSharedRef(), TJsonWriterFactory<TCHAR,TCondensedJsonPrintPolicy<TCHAR>>::Create(&Json))) return false;
        Item.Data = MoveTemp(Json);
        return true;
    }

    void ApplySingleStats(FGunsmithStats& Stats)
    {
        // Damage stays at the unconverted one-round panel until launch (as for pellets).
        Stats.bSemiAutoOnly = true;
        Stats.FirearmCriticalDamageBonus += .50;
        Stats.Interval *= SingleInterval;
        Stats.BurstDelay *= SingleInterval;
        Stats.Range *= SingleRange;
        Stats.RecoilMultiplier *= SingleRecoil;
        Stats.Handling.MultiplyRecoil(SingleRecoil);
        Stats.Recoil = Stats.Handling.RecoilIndex;
    }

    FString ModeHint(bool bSingle, int32 HandIndex, bool bSelectable, bool bAuto)
    {
        const TCHAR* Label = bSingle ? TEXT("手炮") : !bSelectable ? TEXT("霰弹")
            : bAuto ? TEXT("霰弹·自动") : TEXT("霰弹·半自动");
        return FString(Label) + (HandIndex == 1 ? TEXT(" · H") : TEXT(" · V"));
    }

    void ResetSeats(USkeletalMeshComponent* Host)
    {
        if (!Host || !IsMesh(Host->GetSkeletalMeshAsset())) return;
        for (const FName Seat : {Optic, Muzzle, Tactical})
            Host->SetMorphTarget(Seat, 0.f);
    }

    uint8 SeatMask(const USkeletalMeshComponent* Source)
    {
        if (!Source || !IsMesh(Source->GetSkeletalMeshAsset())) return 0;
        return (Source->GetMorphTarget(Optic) > .5f ? 1 : 0)
            | (Source->GetMorphTarget(Muzzle) > .5f ? 2 : 0)
            | (Source->GetMorphTarget(Tactical) > .5f ? 4 : 0);
    }

    void CopyFit(const USkeletalMeshComponent* Source, USkinnedMeshComponent* Target)
    {
        if (!Source || !Target || Source->GetSkinnedAsset() != Target->GetSkinnedAsset()) return;
        ApplySeatMask(Target, SeatMask(Source));
    }

    void ApplySeatMask(USkinnedMeshComponent* Target, uint8 Mask)
    {
        const auto* Mesh = Target ? Cast<USkeletalMesh>(Target->GetSkinnedAsset()) : nullptr;
        if (!IsMesh(Mesh)) return;
        // Poseable pickups and world meshes with animation disabled also need the render weights.
        auto* Skeletal = Cast<USkeletalMeshComponent>(Target);
        const auto& Shapes = Mesh->GetMorphTargets();
        Target->MorphTargetWeights.SetNumZeroed(Shapes.Num());
        for (int32 Index = 0; Index < Shapes.Num(); ++Index)
        {
            auto* Shape = Shapes[Index].Get();
            if (!Shape) continue;
            const FName Name = Shape->GetFName();
            if (Name != Optic && Name != Muzzle && Name != Tactical) continue;
            const float Weight = (Mask & (Name == Optic ? 1 : Name == Muzzle ? 2 : 4)) ? 1.f : 0.f;
            if (Skeletal) Skeletal->SetMorphTarget(Name, Weight);
            Target->MorphTargetWeights[Index] = Weight;
            if (Weight > 0.f) Target->ActiveMorphTargets.Add(Shape, Index);
            else Target->ActiveMorphTargets.Remove(Shape);
        }
        Target->MarkRenderDynamicDataDirty();
    }

    void ApplyFit(USkeletalMeshComponent* Host, const TMap<FString,FString>& Parts)
    {
        auto* Mesh = Host ? Host->GetSkeletalMeshAsset() : nullptr;
        if (!IsMesh(Mesh)) return;
        const auto Active = [&Parts](const TCHAR* Key)
        {
            const auto* Value = Parts.Find(Key);
            return Value && !Value->IsEmpty() && *Value != TEXT("false") && *Value != TEXT("none");
        };
        const auto SetSeat = [Host](FName Name, bool bOn)
        {
            const float Weight = bOn ? 1.f : 0.f;
            if (Host->GetMorphTarget(Name) != Weight) Host->SetMorphTarget(Name, Weight);
        };
        SetSeat(Optic, Active(TEXT("optic")));
        SetSeat(Muzzle, Active(TEXT("muzzle")));
        SetSeat(Tactical, Active(TEXT("tactical")) || Active(TEXT("tactical_secondary")));

        // The precision insert has the shell UVs. Swapping the finish leaves its outline intact.
        const int32 Index = Host->GetMaterialIndex(Shell);
        if (Index == INDEX_NONE) return;
        const FString Grip = Parts.FindRef(TEXT("reargrip"));
        const TCHAR* Path = Grip == GripId ? Inset :
            Grip == TEXT("pistol_grip_diamond") ? Diamond :
            Grip == TEXT("pistol_grip_quickdot") ? QuickDot :
            Grip == TEXT("pistol_grip_granular") ? nullptr : BaseGrip;
        UMaterialInterface* Default = Mesh->GetMaterials()[Index].MaterialInterface;
        auto* Current = Host->GetMaterial(Index);
        auto* Dynamic = Cast<UMaterialInstanceDynamic>(Current);
        UMaterialInterface* Base = Dynamic ? Dynamic->Parent.Get() : Current;
        if (Path ? (Base && Base->GetPathName() == Path) : Base == Default) return;
        UMaterialInterface* Finish = Path ? LoadObject<UMaterialInterface>(nullptr, Path) : Default;
        if (!Finish) return;
        if (Dynamic)
        {
            auto* Updated = UMaterialInstanceDynamic::Create(Finish, Host);
            Updated->CopyParameterOverrides(Dynamic);
            Finish = Updated;
        }
        Host->SetMaterial(Index, Finish);
    }
}
