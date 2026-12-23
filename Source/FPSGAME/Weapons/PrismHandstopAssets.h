#pragma once
#include "CoreMinimal.h"
#include "AKMBodyExterior.h"
#include "AKMRedRidge.h"
#include "ASH12DirectFit.h"
#include "M16DirectFit.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"

namespace PrismHandstopAssets
{
    inline constexpr const TCHAR* Root = TEXT("/Game/Weapons/PrismHandstop_20261220");
    inline constexpr const TCHAR* MaterialPath = TEXT("/Game/Weapons/PrismHandstop_20261220/Materials/M_PRX7H_PrismHandstop");

    inline constexpr const TCHAR* AllKeys[] = {
        TEXT("M4"),       TEXT("AKM"),      TEXT("AKM_BF"),   TEXT("HK416"),
        TEXT("A762"),     TEXT("ASH12"),    TEXT("ASH12_G1"), TEXT("ASH12_G2"),
        TEXT("M16_R3_0"), TEXT("M16_R3_1"), TEXT("M16_R3_2"), TEXT("SVD"),
        TEXT("M249"),     TEXT("PKM"),      TEXT("LMG201"),   TEXT("Super90"),
        TEXT("M870"),     TEXT("Saiga12K"), TEXT("RSH12"),
    };

    inline FString MeshPathByKey(const TCHAR* Key)
    {
        return FString::Printf(TEXT("/Game/Weapons/PrismHandstop_20261220/Meshes/SM_PRX7H_%s"), Key);
    }

    inline const TCHAR* KeyForDefinitionAndBody(const FString& Definition, const FString& Body)
    {
        if (Definition == TEXT("ue_m4a1") || Definition == TEXT("ue_qbz191")) return TEXT("M4");
        if (Definition == TEXT("ue_akm")) return (Body == AKMBlackFalcon::Id || Body == AKMRedRidge::Id) ? TEXT("AKM_BF") : TEXT("AKM");
        if (Definition == TEXT("ue_hk416")) return TEXT("HK416");
        if (Definition == TEXT("ue_a762")) return TEXT("A762");
        if (Definition == TEXT("ue_ash12"))
        {
            const int32 Idx = ASH12DirectFit::BodyIndex(Body);
            return Idx == 1 ? TEXT("ASH12_G1") : Idx == 2 ? TEXT("ASH12_G2") : TEXT("ASH12");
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

    inline const TCHAR* KeyForDefinitionAndHost(const FString& Definition, const USkeletalMeshComponent* Host)
    {
        if (Definition == TEXT("ue_akm"))
            return (AKMBlackFalcon::InstalledOn(Host) || AKMRedRidge::InstalledOn(Host)) ? TEXT("AKM_BF") : TEXT("AKM");
        if (Definition == TEXT("ue_ash12"))
        {
            const int32 Idx = ASH12DirectFit::BodyIndex(Host);
            return Idx == 1 ? TEXT("ASH12_G1") : Idx == 2 ? TEXT("ASH12_G2") : TEXT("ASH12");
        }
        if (Definition == TEXT("ue_m16a2"))
        {
            const int32 Idx = M16DirectFit::BodyIndex(Host);
            return Idx == 1 ? TEXT("M16_R3_1") : Idx == 2 ? TEXT("M16_R3_2") : TEXT("M16_R3_0");
        }
        return KeyForDefinitionAndBody(Definition, FString());
    }

    inline FString MeshPath(const FString& Definition, const FString& Body)
    {
        const TCHAR* Key = KeyForDefinitionAndBody(Definition, Body);
        return Key ? MeshPathByKey(Key) : FString();
    }

    inline void Seat(UStaticMeshComponent* Grip, const FString& Definition, const USkeletalMeshComponent* Host)
    {
        if (!Host || !Host->GetSkeletalMeshAsset() || !Grip || !Grip->IsVisible() || !Grip->GetStaticMesh())
            return;
        const TCHAR* Key = KeyForDefinitionAndHost(Definition, Host);
        if (!Key)
            return;
        const FString TargetName = FString::Printf(TEXT("SM_PRX7H_%s"), Key);
        if (Grip->GetStaticMesh()->GetFName() == FName(*TargetName))
            return;
        if (UStaticMesh* Model = LoadObject<UStaticMesh>(nullptr, *MeshPathByKey(Key)))
        {
            Grip->EmptyOverrideMaterials();
            Grip->SetStaticMesh(Model);
        }
    }
}
