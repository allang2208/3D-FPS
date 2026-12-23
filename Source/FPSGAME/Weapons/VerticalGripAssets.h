#pragma once
#include "CoreMinimal.h"
#include "AKMBodyExterior.h"
#include "AKMRedRidge.h"
#include "ASH12DirectFit.h"
#include "M16DirectFit.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"

namespace VerticalGripAssets
{
    inline constexpr const TCHAR* Root = TEXT("/Game/Weapons/VerticalGrips_20261220");

    inline constexpr const TCHAR* VGRKeys[] = {
        TEXT("M4"),       TEXT("AKM"),      TEXT("AKM_BF"),   TEXT("HK416"),
        TEXT("A762"),     TEXT("ASH12"),    TEXT("ASH12_G1"), TEXT("ASH12_G2"),
        TEXT("M16_R3_0"), TEXT("M16_R3_1"), TEXT("M16_R3_2"), TEXT("SVD"),
        TEXT("M249"),     TEXT("PKM"),      TEXT("LMG201"),   TEXT("Super90"),
        TEXT("M870"),     TEXT("Saiga12K"), TEXT("RSH12"),
    };

    inline constexpr const TCHAR* SVFKeys[] = {
        TEXT("M4"),       TEXT("AKM"),      TEXT("AKM_BF"),   TEXT("HK416"),
        TEXT("A762"),     TEXT("ASH12_G1"), TEXT("ASH12_G2"), TEXT("M16_R3_0"),
        TEXT("M16_R3_1"), TEXT("M16_R3_2"), TEXT("SVD"),      TEXT("M249"),
        TEXT("PKM"),      TEXT("LMG201"),   TEXT("Super90"),  TEXT("M870"),
        TEXT("Saiga12K"), TEXT("RSH12"),
    };

    inline bool IsVerticalVariant(const FString& Variant)
    {
        return Variant == TEXT("vertical_foregrip") || Variant == TEXT("tactical_vertical_foregrip");
    }

    inline bool IsTactical(const FString& Variant)
    {
        return Variant == TEXT("tactical_vertical_foregrip") || Variant == TEXT("tactical_vertical");
    }

    inline FString MeshPathByKey(bool bTactical, const TCHAR* Key)
    {
        return FString::Printf(TEXT("/Game/Weapons/VerticalGrips_20261220/Meshes/%s_%s"),
            bTactical ? TEXT("SM_SVF4K") : TEXT("SM_VGR90S"), Key);
    }

    inline const TCHAR* KeyForDefinitionAndBody(bool bTactical, const FString& Definition, const FString& Body)
    {
        if (Definition == TEXT("ue_m4a1") || Definition == TEXT("ue_qbz191")) return TEXT("M4");
        if (Definition == TEXT("ue_akm")) return (Body == AKMBlackFalcon::Id || Body == AKMRedRidge::Id) ? TEXT("AKM_BF") : TEXT("AKM");
        if (Definition == TEXT("ue_hk416")) return TEXT("HK416");
        if (Definition == TEXT("ue_a762")) return TEXT("A762");
        if (Definition == TEXT("ue_ash12"))
        {
            const int32 Idx = ASH12DirectFit::BodyIndex(Body);
            if (Idx == 1) return TEXT("ASH12_G1");
            if (Idx == 2) return TEXT("ASH12_G2");
            return bTactical ? TEXT("M4") : TEXT("ASH12");
        }
        if (Definition == TEXT("ue_m16a2"))
        {
            const int32 Idx = M16DirectFit::BodyIndex(Body);
            return Idx == 1 ? TEXT("M16_R3_1") : Idx == 2 ? TEXT("M16_R3_2") : TEXT("M16_R3_0");
        }
        if (Definition == TEXT("ue_svd") || Definition == TEXT("ue_svch")) return TEXT("SVD");
        if (Definition == TEXT("ue_m249")) return TEXT("M249");
        if (Definition == TEXT("ue_pkm_lowpoly")) return TEXT("PKM");
        if (Definition == TEXT("ue_lmg201")) return TEXT("LMG201");
        if (Definition == TEXT("ue_super90")) return TEXT("Super90");
        if (Definition == TEXT("ue_m870")) return TEXT("M870");
        if (Definition == TEXT("ue_saiga12k")) return TEXT("Saiga12K");
        if (Definition == TEXT("ue_rsh12")) return TEXT("RSH12");
        return nullptr;
    }

    inline const TCHAR* KeyForDefinitionAndHost(bool bTactical, const FString& Definition, const USkeletalMeshComponent* Host)
    {
        if (Definition == TEXT("ue_akm"))
            return (AKMBlackFalcon::InstalledOn(Host) || AKMRedRidge::InstalledOn(Host)) ? TEXT("AKM_BF") : TEXT("AKM");
        if (Definition == TEXT("ue_ash12"))
        {
            const int32 Idx = ASH12DirectFit::BodyIndex(Host);
            if (Idx == 1) return TEXT("ASH12_G1");
            if (Idx == 2) return TEXT("ASH12_G2");
            return bTactical ? TEXT("M4") : TEXT("ASH12");
        }
        if (Definition == TEXT("ue_m16a2"))
        {
            const int32 Idx = M16DirectFit::BodyIndex(Host);
            return Idx == 1 ? TEXT("M16_R3_1") : Idx == 2 ? TEXT("M16_R3_2") : TEXT("M16_R3_0");
        }
        return KeyForDefinitionAndBody(bTactical, Definition, FString());
    }

    inline FString MeshPath(const FString& Variant, const FString& Definition, const FString& Body)
    {
        const bool bTac = IsTactical(Variant);
        const TCHAR* Key = KeyForDefinitionAndBody(bTac, Definition, Body);
        return Key ? MeshPathByKey(bTac, Key) : FString();
    }

    inline void Seat(UStaticMeshComponent* Grip, const FString& Variant, const FString& Definition, const USkeletalMeshComponent* Host)
    {
        if (!Host || !Host->GetSkeletalMeshAsset() || !Grip || !Grip->IsVisible() || !Grip->GetStaticMesh())
            return;
        if (!IsVerticalVariant(Variant))
            return;
        const bool bTac = IsTactical(Variant);
        const TCHAR* Key = KeyForDefinitionAndHost(bTac, Definition, Host);
        if (!Key)
            return;
        const FString TargetName = FString::Printf(TEXT("%s_%s"), bTac ? TEXT("SM_SVF4K") : TEXT("SM_VGR90S"), Key);
        if (Grip->GetStaticMesh()->GetFName() == FName(*TargetName))
            return;
        if (UStaticMesh* Model = LoadObject<UStaticMesh>(nullptr, *MeshPathByKey(bTac, Key)))
        {
            Grip->EmptyOverrideMaterials();
            Grip->SetStaticMesh(Model);
        }
    }
}
