#include "StaffVisualFX.h"
#include "StaffAssembly.h"
#include "../../UI/ColdSteelInventoryTypes.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"

namespace ColdSteelStaffVisualFX
{
const FName HolderTag(TEXT("StaffVFXHolder"));

namespace
{
    const TCHAR* ElementVFXMatPath = TEXT("/Game/Weapons/ApprenticeStaff20260927/Upgrade20261204/VFX/M_StaffElementVFX.M_StaffElementVFX");
    const TCHAR* CrownVFXMatPath = TEXT("/Game/Weapons/ApprenticeStaff20260927/Upgrade20261204/VFX/M_StaffCrownResonanceVFX.M_StaffCrownResonanceVFX");
    const TCHAR* PlaneMeshPath = TEXT("/Engine/BasicShapes/Plane.Plane");
    const FName StaffVFXTag(TEXT("StaffVFX"));

    FLinearColor TintForElement(int32 ElementId)
    {
        switch (ElementId)
        {
        case 1: return FLinearColor(0.58f, 0.84f, 1.00f, 1.0f); // Frozen Glacier (Ice)
        case 2: return FLinearColor(1.00f, 0.36f, 0.05f, 1.0f); // Magma Core (Fire)
        case 3: return FLinearColor(0.62f, 0.90f, 0.68f, 1.0f); // Lotus Head (Light / Carved Jade)
        case 4: return FLinearColor(0.64f, 0.72f, 1.00f, 1.0f); // Storm Core (Electric)
        default: return FLinearColor(0.84f, 0.92f, 1.00f, 1.0f); // Default White Quartz
        }
    }

    struct FHeadVFXLayout
    {
        float CenterZ;
        float ZSpan;
        float BaseOrbitCM;
        int32 Count;
        float BaseSizeCM;
    };

    /** Per-head V4.3b/V5 physical envelope layout: particles orbit cleanly outside enlarged crystal/lotus silhouettes. */
    FHeadVFXLayout LayoutForElement(int32 ElementId)
    {
        switch (ElementId)
        {
        case 1: return { 76.8f, 5.8f, 6.2f, 16, 1.55f }; // Frozen Glacier Z=[64.5, 84.6], r~5.25
        case 2: return { 74.8f, 4.4f, 5.8f, 16, 1.45f }; // Magma Core     Z=[68.0, 80.5], r~4.95
        case 3: return { 79.2f, 3.8f, 6.8f, 14, 1.40f }; // Lotus Head     Petals Z=[73.5, 83.4], r~6.35 (clears bronze calyx)
        case 4: return { 75.0f, 5.4f, 6.9f, 16, 1.65f }; // Storm Core V5  Cage Z=[61.9, 83.9], r~7.05 (Option A electrode cage)
        default: return { 77.2f, 5.2f, 5.6f, 12, 1.35f }; // White Quartz  Z=[64.6, 84.3], r~4.80
        }
    }

    int32 ElementFromHeadName(const FString& HeadName)
    {
        if (HeadName.Contains(TEXT("frozen_crystal"))) return 1;
        if (HeadName.Contains(TEXT("magma_core"))) return 2;
        if (HeadName.Contains(TEXT("jade_spirit_crystal"))) return 3;
        if (HeadName.Contains(TEXT("storm_core"))) return 4;
        return 0;
    }

    int32 RequiredElementFromCrownName(const FString& CrownName)
    {
        if (CrownName.Contains(TEXT("spike_crown"))) return 1;
        if (CrownName.Contains(TEXT("heat_crown"))) return 2;
        if (CrownName.Contains(TEXT("wreath_crown"))) return 3;
        if (CrownName.Contains(TEXT("current_crown"))) return 4;
        return -1;
    }

    void WriteCPD(UPrimitiveComponent* Comp, const FVisualState& State, float ChargeLevel)
    {
        if (!Comp) return;
        Comp->SetCustomPrimitiveDataFloat(0, State.Tint.R);
        Comp->SetCustomPrimitiveDataFloat(1, State.Tint.G);
        Comp->SetCustomPrimitiveDataFloat(2, State.Tint.B);
        Comp->SetCustomPrimitiveDataFloat(3, FMath::Clamp(ChargeLevel, 0.f, 1.f));
        Comp->SetCustomPrimitiveDataFloat(4, State.bCrownActive ? 1.f : 0.f);
        Comp->SetCustomPrimitiveDataFloat(5, float(State.ElementId));
    }

    UInstancedStaticMeshComponent* SpawnGPUVFX(
        UStaticMeshComponent* Root,
        UMaterialInterface* Material,
        UStaticMesh* Plane,
        const FVisualState& State,
        float ChargeLevel,
        float CenterZ,
        float ZSpan,
        int32 Count,
        float BaseSizeCM,
        float BaseOrbitCM,
        bool bRegisterOwnerInstance)
    {
        if (!Root || !Material || !Plane || Count <= 0) return nullptr;
        UWorld* World = Root->GetWorld();
        if (!World || World->GetNetMode() == NM_DedicatedServer) return nullptr;

        UObject* Outer = bRegisterOwnerInstance && Root->GetOwner() ? static_cast<UObject*>(Root->GetOwner()) : static_cast<UObject*>(Root);
        auto* ISM = NewObject<UInstancedStaticMeshComponent>(Outer, NAME_None, RF_Transient);
        if (bRegisterOwnerInstance)
            if (AActor* Owner = Root->GetOwner()) Owner->AddInstanceComponent(ISM);

        ISM->ComponentTags.Add(StaffVFXTag);
        ISM->SetupAttachment(Root);
        ISM->SetMobility(EComponentMobility::Movable);
        ISM->SetStaticMesh(Plane);
        ISM->SetMaterial(0, Material);
        ISM->NumCustomDataFloats = 4;
        ISM->SetCastShadow(false);
        ISM->bReceivesDecals = false;
        ISM->bAffectDistanceFieldLighting = false;
        ISM->SetVisibleInRayTracing(false);
        ISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        ISM->SetGenerateOverlapEvents(false);
        ISM->SetCanEverAffectNavigation(false);
        ISM->SetCullDistances(0, 2600);
        ISM->SetBoundsScale(4.0f);

        ISM->SetOnlyOwnerSee(Root->bOnlyOwnerSee);
        ISM->SetOwnerNoSee(Root->bOwnerNoSee);
        if (ISM->FirstPersonPrimitiveType != Root->FirstPersonPrimitiveType)
            ISM->SetFirstPersonPrimitiveType(Root->FirstPersonPrimitiveType);
        ISM->SetVisibility(Root->IsVisible());
        ISM->SetHiddenInGame(Root->bHiddenInGame);

        for (int32 I = 0; I < Count; ++I)
        {
            const float Seed = FMath::Frac(0.17f + I * 0.61803399f);
            const float Phase = FMath::Frac(0.11f + I * 0.41421356f);
            const float SizeCM = BaseSizeCM * (0.74f + 0.52f * Seed);
            const float OrbitCM = BaseOrbitCM * (0.82f + 0.34f * Phase);
            const float LocalZ = CenterZ + (Seed - 0.5f) * 2.0f * ZSpan;
            const int32 Idx = ISM->AddInstance(FTransform(FQuat::Identity, FVector(0.f, 0.f, LocalZ), FVector(0.001f)));
            ISM->SetCustomDataValue(Idx, 0, Seed, false);
            ISM->SetCustomDataValue(Idx, 1, Phase, false);
            ISM->SetCustomDataValue(Idx, 2, SizeCM, false);
            ISM->SetCustomDataValue(Idx, 3, OrbitCM, false);
        }

        WriteCPD(ISM, State, ChargeLevel);
        ISM->RegisterComponentWithWorld(World);
        return ISM;
    }
}

void Gather(TArray<FSoftObjectPath>& Paths)
{
    Paths.AddUnique(FSoftObjectPath(ElementVFXMatPath));
    Paths.AddUnique(FSoftObjectPath(CrownVFXMatPath));
    Paths.AddUnique(FSoftObjectPath(PlaneMeshPath));
}

FVisualState ResolveState(const FColdSteelItem& Item)
{
    FVisualState State;
    const FString HeadPath = ColdSteelInventory::Text(Item, TEXT("staff_part_head_crystal_mesh"));
    const FString CrownPath = ColdSteelInventory::Text(Item, TEXT("staff_part_crown_mesh"));
    State.ElementId = ElementFromHeadName(HeadPath);
    State.Tint = TintForElement(State.ElementId);
    const int32 CrownElem = RequiredElementFromCrownName(CrownPath);
    State.CrownElementId = CrownElem;
    State.bHasCrown = CrownElem >= 0;
    // Scheme A (2026-12-06): Crowns are universal style modifiers free of head-specialty binding -> always active when installed!
    State.bCrownActive = State.bHasCrown;
    State.CrownTint = State.bHasCrown ? TintForElement(CrownElem) : State.Tint;
    return State;
}

FVisualState ResolveFromComponents(const TArray<UStaticMeshComponent*>& Pieces)
{
    FVisualState State;
    int32 ReqElem = -1;
    for (const UStaticMeshComponent* Piece : Pieces)
    {
        if (!Piece || !Piece->GetStaticMesh()) continue;
        const FString Name = Piece->GetStaticMesh()->GetName();
        if (Name.Contains(TEXT("head_crystal")))
            State.ElementId = ElementFromHeadName(Name);
        else if (Name.Contains(TEXT("crown_")))
            ReqElem = RequiredElementFromCrownName(Name);
    }
    State.Tint = TintForElement(State.ElementId);
    State.CrownElementId = ReqElem;
    State.bHasCrown = ReqElem >= 0;
    State.bCrownActive = State.bHasCrown;
    State.CrownTint = State.bHasCrown ? TintForElement(ReqElem) : State.Tint;
    return State;
}

void Clear(UPrimitiveComponent* Root)
{
    if (!Root) return;
    const auto Children = Root->GetAttachChildren();
    for (USceneComponent* Child : Children)
    {
        if (Child && Child->ComponentHasTag(StaffVFXTag))
        {
            if (AActor* Owner = Child->GetOwner()) Owner->RemoveInstanceComponent(Child);
            Child->DestroyComponent();
        }
    }
    Root->ComponentTags.Remove(HolderTag);
}

TArray<UPrimitiveComponent*> VFXComponents(UPrimitiveComponent* Root)
{
    TArray<UPrimitiveComponent*> Result;
    if (!Root) return Result;
    for (USceneComponent* Child : Root->GetAttachChildren())
    {
        if (Child && Child->ComponentHasTag(StaffVFXTag))
            if (auto* Prim = Cast<UPrimitiveComponent>(Child)) Result.Add(Prim);
    }
    return Result;
}

void MatchVisibility(UPrimitiveComponent* Root)
{
    if (!Root || !Root->ComponentHasTag(HolderTag)) return;
    for (UPrimitiveComponent* VFX : VFXComponents(Root))
    {
        VFX->SetOnlyOwnerSee(Root->bOnlyOwnerSee);
        VFX->SetOwnerNoSee(Root->bOwnerNoSee);
        if (VFX->FirstPersonPrimitiveType != Root->FirstPersonPrimitiveType)
            VFX->SetFirstPersonPrimitiveType(Root->FirstPersonPrimitiveType);
        VFX->SetVisibility(Root->IsVisible());
        VFX->SetHiddenInGame(Root->bHiddenInGame);
    }
}

void Apply(UStaticMeshComponent* Root, const FColdSteelItem& Item, float ChargeLevel, bool bAttachParticles)
{
    if (!Root) return;
    const FVisualState State = ResolveState(Item);
    for (UStaticMeshComponent* Comp : ColdSteelStaffAssembly::Components(Root))
        WriteCPD(Comp, State, ChargeLevel);

    Clear(Root);
    if (!bAttachParticles) return;
    UWorld* World = Root->GetWorld();
    if (!World || World->GetNetMode() == NM_DedicatedServer) return;

    auto* Plane = Cast<UStaticMesh>(FSoftObjectPath(PlaneMeshPath).ResolveObject());
    if (!Plane) Plane = LoadObject<UStaticMesh>(nullptr, PlaneMeshPath);
    auto* ElemMat = Cast<UMaterialInterface>(FSoftObjectPath(ElementVFXMatPath).ResolveObject());
    auto* CrownMat = Cast<UMaterialInterface>(FSoftObjectPath(CrownVFXMatPath).ResolveObject());

    bool bSpawned = false;
    if (ElemMat && Plane)
    {
        const FHeadVFXLayout L = LayoutForElement(State.ElementId);
        bSpawned |= SpawnGPUVFX(Root, ElemMat, Plane, State, ChargeLevel, L.CenterZ, L.ZSpan, L.Count, L.BaseSizeCM, L.BaseOrbitCM, false) != nullptr;
    }
    if (State.bHasCrown && State.bCrownActive && CrownMat && Plane)
    {
        FVisualState CrownState = State;
        CrownState.ElementId = State.CrownElementId >= 0 ? State.CrownElementId : State.ElementId;
        CrownState.Tint = State.CrownTint;
        bSpawned |= SpawnGPUVFX(Root, CrownMat, Plane, CrownState, ChargeLevel, 70.5f, 2.4f, 12, 1.20f, 8.6f, false) != nullptr;
    }
    if (bSpawned) Root->ComponentTags.AddUnique(HolderTag);
}

void ApplyWorld(UStaticMeshComponent* Root, const TArray<UStaticMeshComponent*>& Pieces)
{
    if (!Root) return;
    const FVisualState State = ResolveFromComponents(Pieces);
    for (UStaticMeshComponent* Piece : Pieces)
        WriteCPD(Piece, State, 0.f);

    Clear(Root);
    UWorld* World = Root->GetWorld();
    if (!World || World->GetNetMode() == NM_DedicatedServer) return;

    auto* Plane = LoadObject<UStaticMesh>(nullptr, PlaneMeshPath);
    auto* ElemMat = LoadObject<UMaterialInterface>(nullptr, ElementVFXMatPath);
    auto* CrownMat = LoadObject<UMaterialInterface>(nullptr, CrownVFXMatPath);
    bool bSpawned = false;
    if (ElemMat && Plane)
    {
        const FHeadVFXLayout L = LayoutForElement(State.ElementId);
        bSpawned |= SpawnGPUVFX(Root, ElemMat, Plane, State, 0.f, L.CenterZ, L.ZSpan, L.Count, L.BaseSizeCM, L.BaseOrbitCM, true) != nullptr;
    }
    if (State.bHasCrown && State.bCrownActive && CrownMat && Plane)
    {
        FVisualState CrownState = State;
        CrownState.ElementId = State.CrownElementId >= 0 ? State.CrownElementId : State.ElementId;
        CrownState.Tint = State.CrownTint;
        bSpawned |= SpawnGPUVFX(Root, CrownMat, Plane, CrownState, 0.f, 70.5f, 2.4f, 12, 1.20f, 8.6f, true) != nullptr;
    }
    if (bSpawned) Root->ComponentTags.AddUnique(HolderTag);
}

void UpdateCharge(UStaticMeshComponent* Root, float ChargeLevel)
{
    if (!Root) return;
    const float Clamped = FMath::Clamp(ChargeLevel, 0.f, 1.f);
    for (UStaticMeshComponent* Comp : ColdSteelStaffAssembly::Components(Root))
        Comp->SetCustomPrimitiveDataFloat(3, Clamped);
    for (UPrimitiveComponent* VFX : VFXComponents(Root))
        VFX->SetCustomPrimitiveDataFloat(3, Clamped);
}
}
