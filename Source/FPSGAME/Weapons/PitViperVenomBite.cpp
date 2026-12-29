#include "PitViperVenomBite.h"

#include "PitViper2011WeaponAssets.h"
#include "GunsmithSystem.h"
#include "WeaponPresentationMaterials.h"
#include "../Characters/FPSModularOutfitComponent.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "GameFramework/Actor.h"
#include "Rendering/SkeletalMeshRenderData.h"

namespace PitViperVenomBite
{
    const TCHAR* Single(const FString& Body)
    {
        return Body==VectorId ? VectorMeshPath : Body == Id ? MeshPath : PitViper2011WeaponAssets::MeshPath;
    }

    const TCHAR* Hand(int32 Side, bool bMW19, bool bLone, bool bPairSprint, bool bMixed,const FString& Body)
    {
        if(Body==VectorId)
        {
            if (bLone) return VectorMeshPath;
            if (bMW19) return Side
                ? TEXT("/Game/Weapons/PitViper2011/VectorCalibration_R4/SK_DEB01_akimbo_l.SK_DEB01_akimbo_l")
                : TEXT("/Game/Weapons/PitViper2011/VectorCalibration_R4/SK_DEB01_akimbo_r.SK_DEB01_akimbo_r");
            if (Side && (bPairSprint || bMixed))
                return TEXT("/Game/Weapons/PitViper2011/VectorCalibration_R4/SK_DEB01_mixed_l.SK_DEB01_mixed_l");
            if (!Side && bPairSprint)
                return TEXT("/Game/Weapons/PitViper2011/VectorCalibration_R4/SK_DEB01_pairsprint_r.SK_DEB01_pairsprint_r");
            return Side
                ? TEXT("/Game/Weapons/PitViper2011/VectorCalibration_R4/SK_DEB01_dual_l.SK_DEB01_dual_l")
                : TEXT("/Game/Weapons/PitViper2011/VectorCalibration_R4/SK_DEB01_dual_r.SK_DEB01_dual_r");
        }
        if (bLone) return MeshPath;
        if (bMW19) return Side
            ? TEXT("/Game/Weapons/PitViper2011/VenomBite_R5/SK_VB05_akimbo_l.SK_VB05_akimbo_l")
            : TEXT("/Game/Weapons/PitViper2011/VenomBite_R5/SK_VB05_akimbo_r.SK_VB05_akimbo_r");
        if (Side && (bPairSprint || bMixed))
            return TEXT("/Game/Weapons/PitViper2011/VenomBite_R5/SK_VB05_mixed_l.SK_VB05_mixed_l");
        if (!Side && bPairSprint)
            return TEXT("/Game/Weapons/PitViper2011/VenomBite_R5/SK_VB05_pairsprint_r.SK_VB05_pairsprint_r");
        return Side
            ? TEXT("/Game/Weapons/PitViper2011/VenomBite_R5/SK_VB05_dual_l.SK_VB05_dual_l")
            : TEXT("/Game/Weapons/PitViper2011/VenomBite_R5/SK_VB05_dual_r.SK_VB05_dual_r");
    }

    FString Receiver(const FColdSteelItem& Item,const UGunsmithSystem* Catalog)
    {
        return Item.Definition==Weapon && Catalog ? Catalog->Installed(Item).FindRef(Slot) : FString();
    }
    bool IsVector(const USkeletalMesh* Mesh)
    {
        if(!Mesh)return false;
        static const FName Rigs[]={TEXT("SK_DEB01_single"),TEXT("SK_DEB01_dual_l"),TEXT("SK_DEB01_dual_r"),
            TEXT("SK_DEB01_mixed_l"),TEXT("SK_DEB01_pairsprint_r"),TEXT("SK_DEB01_akimbo_l"),TEXT("SK_DEB01_akimbo_r")};
        for(FName Name:Rigs)if(Mesh->GetFName()==Name)return true;
        return false;
    }
    bool MatchesBody(const USkeletalMesh* Mesh,const FString& Body)
    {
        return Mesh && (Body==VectorId ? IsVector(Mesh) : Body==Id ? IsMesh(Mesh) : !IsVector(Mesh)&&!IsMesh(Mesh));
    }
    bool LongOn(const USkeletalMeshComponent* Host)
    {
        return Host && (IsVector(Host->GetSkeletalMeshAsset()) || On(Host));
    }
    float MuzzleShift(const USkeletalMeshComponent* Host,bool bSI)
    {
        // DEB keeps the white nose and only hides the decorative face when SI is fitted.
        if(Host && IsVector(Host->GetSkeletalMeshAsset()))return bSI?4.0891f:VectorCrownShift;
        return On(Host)?(bSI?FrontHousingShift:CrownShift):0.f;
    }

    bool InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Catalog)
    {
        return Item.Definition == Weapon && Catalog && Catalog->Installed(Item).FindRef(Slot) == Id;
    }

    bool IsMesh(const USkeletalMesh* Mesh)
    {
        if (!Mesh) return false;
        static const FName Rigs[] = {TEXT("SK_VB05_single"), TEXT("SK_VB05_dual_l"), TEXT("SK_VB05_dual_r"),
            TEXT("SK_VB05_mixed_l"), TEXT("SK_VB05_pairsprint_r"), TEXT("SK_VB05_akimbo_l"), TEXT("SK_VB05_akimbo_r")};
        for (FName Rig : Rigs)
            if (Mesh->GetFName() == Rig) return true;
        return false;
    }

    bool On(const USkeletalMeshComponent* Host)
    {
        return Host && IsMesh(Host->GetSkeletalMeshAsset());
    }

    bool IronPoints(const USkeletalMeshComponent* Host, FVector& Rear, FVector& Front)
    {
        if (!LongOn(Host)) return false;
        // The new fibre stays on the factory sight axis. Derive the unit conversion from this
        // host's actual bind pose so left-primary and MW19 don't assume the same root scale.
        const auto& Ref=Host->GetSkeletalMeshAsset()->GetRefSkeleton();
        auto Pose=[&Ref](FName Bone)
        {
            FTransform Transform=FTransform::Identity;
            for(int32 I=Ref.FindBoneIndex(Bone);I!=INDEX_NONE;I=Ref.GetParentIndex(I))
                Transform=Transform*Ref.GetRefBonePose()[I];
            return Transform;
        };
        const FTransform Root=Pose(TEXT("WPN_root"));
        Rear=Root.InverseTransformPosition(Pose(TEXT("WPN_RearSight")).GetLocation());
        Front=Root.InverseTransformPosition(Pose(TEXT("WPN_FrontSight")).GetLocation());
        const double Span=IsVector(Host->GetSkeletalMeshAsset())?138.9055:131.4055;
        Front=Rear+(Front-Rear)*((Span+54.707)/(103.778+54.707));
        return true;
    }

    bool Apply(USkeletalMeshComponent* Host, const FString& Body)
    {
        const USkeletalMesh* Current = Host ? Host->GetSkeletalMeshAsset() : nullptr;
        if (!Current || MatchesBody(Current,Body)) return false;
        const FString Path = Current->GetPathName();
        // Single and the shared left-primary rig only. Dual hands select their native rig at load time.
        if (Path != MeshPath && Path != VectorMeshPath && Path != PitViper2011WeaponAssets::MeshPath) return false;
        if (Path == Single(Body)) return false;
        return SwapRig(Host,Single(Body));
    }

    bool SwapRig(USkeletalMeshComponent* Host, const TCHAR* Target)
    {
        const auto* Current=Host ? Host->GetSkeletalMeshAsset() : nullptr;
        if (!Current || !Target || !PitViper2011WeaponAssets::Matches(Host)) return false;
        USkeletalMesh* Next = LoadObject<USkeletalMesh>(nullptr, Target);
        if (!Next || Next->GetSkeleton() != Current->GetSkeleton()) return false;

        TMap<FName,UMaterialInterface*> Arms;
        const auto& Materials = Current->GetMaterials();
        for (int32 I=0; I<Materials.Num(); ++I)
            if (WeaponPresentationMaterials::IsArmSection(Materials[I]) && Host->OverrideMaterials.IsValidIndex(I) && Host->OverrideMaterials[I])
                Arms.Add(Materials[I].MaterialSlotName, Host->OverrideMaterials[I]);
        Host->EmptyOverrideMaterials();
        Host->SetSkinnedAssetAndUpdate(Next, false);
        // Section indices differ between receivers. The caller rebuilds all attachment masks below this swap.
        for (int32 L=0; L<Next->GetLODNum(); ++L) Host->ShowAllMaterialSections(L);
        for (int32 I=0; I<Next->GetMaterials().Num(); ++I)
            if (auto* Saved = Arms.Find(Next->GetMaterials()[I].MaterialSlotName)) Host->SetMaterial(I,*Saved);
        if (Host->bOnlyOwnerSee && Host->GetOwner())
            if (auto* Outfit = Host->GetOwner()->FindComponentByClass<UFPSModularOutfitComponent>())
                Outfit->RefreshSources(true);
        return true;
    }

    void ShowGrip(USkeletalMeshComponent* Host, bool bShow)
    {
        if (!LongOn(Host)) return;
        const auto* Mesh = Host->GetSkeletalMeshAsset();
        const auto* Render = Mesh->GetResourceForRendering();
        if (!Render) return;
        const int32 M = Host->GetMaterialIndex(FName(IsVector(Mesh)?VectorGripSlot:GripSlot));
        if (M == INDEX_NONE) return;
        for (int32 L=0; L<Render->LODRenderData.Num(); ++L)
        {
            const auto& Sections=Render->LODRenderData[L].RenderSections;
            for (int32 S=0; S<Sections.Num(); ++S)
                if (Sections[S].MaterialIndex==M) Host->ShowMaterialSection(M,S,bShow,L);
        }
    }
}
