#include "AKMRedRidge.h"
#include "AKMBodyExterior.h"
#include "AKMSovietCalibration.h"
#include "WeaponPresentationMaterials.h"
#include "../Characters/FPSModularOutfitComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMeshSocket.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"

const TCHAR* const AKMBlackFalcon::MeshPath=TEXT("/Game/Weapons/AKMBlackFalcon/R3/SM_AKM_BlackFalcon_Exterior.SM_AKM_BlackFalcon_Exterior");
#include "Rendering/SkeletalMeshRenderData.h"

namespace
{
const FName ExteriorTag(TEXT("AKM.RedRidge"));
const FName BlackFalconTag(TEXT("AKM.BlackFalcon"));
const FName MuzzleSeatSocket(TEXT("RR_VisualMuzzleSeat"));
const FName OpticSeatSocket(TEXT("RR_VisualOpticSeat"));
const FName LowerSeatSocket(TEXT("RR_VisualLowerRail"));
const FName CoreRotorSocket(AKMRedRidge::RotorSocketName);

UStaticMeshComponent* FindExterior(const USkeletalMeshComponent* Host, FName Tag=ExteriorTag)
{
    if (Host)
        for (USceneComponent* Child : Host->GetAttachChildren())
            if (IsValid(Child) && Child->ComponentHasTag(Tag))
                return Cast<UStaticMeshComponent>(Child);
    return nullptr;
}
}

bool AKMRedRidge::InstalledOn(const USkeletalMeshComponent* Host)
{
    return FindExterior(Host) != nullptr;
}

bool AKMRedRidge::IsExteriorMeshPath(const FString& Path)
{
    return Path == MeshPath || Path == FoldedMeshPath;
}

UStaticMeshComponent* AKMRedRidge::RailExterior(const USkeletalMeshComponent* Host)
{
    auto* Exterior = FindExterior(Host);
    return Exterior && Exterior->DoesSocketExist(OpticSeatSocket) ? Exterior : nullptr;
}

UStaticMeshComponent* AKMRedRidge::FindRotor(const UStaticMeshComponent* Exterior)
{
    if (!Exterior)
        return nullptr;
    for (USceneComponent* Child : Exterior->GetAttachChildren())
        if (IsValid(Child) && Child->ComponentHasTag(RotorTag))
            return Cast<UStaticMeshComponent>(Child);
    return nullptr;
}

UStaticMeshComponent* AKMRedRidge::EnsureRotorAttached(UStaticMeshComponent* Exterior, bool bFirstPerson)
{
    if (!IsValid(Exterior) || !Exterior->GetOwner() || IsRunningDedicatedServer())
        return nullptr;
    if (const UWorld* W = Exterior->GetWorld(); W && W->GetNetMode() == NM_DedicatedServer)
        return nullptr;
    if (UStaticMeshComponent* Existing = FindRotor(Exterior))
        return Existing;

    UStaticMesh* RotorMesh = LoadObject<UStaticMesh>(nullptr, RotorMeshPath);
    if (!RotorMesh)
        return nullptr;

    UStaticMeshComponent* Rotor = NewObject<UStaticMeshComponent>(Exterior->GetOwner(), NAME_None, RF_Transient);
    Rotor->SetupAttachment(Exterior);
    Rotor->ComponentTags.AddUnique(RotorTag);
    Rotor->SetStaticMesh(RotorMesh);
    Rotor->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Rotor->SetGenerateOverlapEvents(false);
    Rotor->SetCanEverAffectNavigation(false);
    Rotor->SetCastShadow(false);
    Rotor->bCastDynamicShadow = false;
    Rotor->bCastStaticShadow = false;
    Rotor->SetOnlyOwnerSee(bFirstPerson ? Exterior->bOnlyOwnerSee : false);
    Rotor->SetOwnerNoSee(Exterior->bOwnerNoSee);
    Rotor->SetFirstPersonPrimitiveType(Exterior->FirstPersonPrimitiveType);
    Rotor->SetVisibleInRayTracing(false);
    Rotor->bAffectDynamicIndirectLighting = false;
    Rotor->bAffectDistanceFieldLighting = false;
    Rotor->bReceivesDecals = false;
    Rotor->bUseAttachParentBound = false;
    Rotor->RegisterComponent();

    const FVector RotorOffset = Exterior->DoesSocketExist(CoreRotorSocket)
        ? Exterior->GetSocketTransform(CoreRotorSocket, RTS_Component).GetLocation()
        : FVector(0.08, 2.35, 4.95);
    Rotor->SetRelativeTransform(FTransform(FQuat::Identity, RotorOffset, FVector::OneVector));
    return Rotor;
}

bool AKMRedRidge::RaisedIronPoints(const USkeletalMeshComponent* Host, FVector& Rear, FVector& Front)
{
    const auto* Exterior = FindExterior(Host);
    if (!Exterior || !Exterior->GetStaticMesh() || Exterior->GetStaticMesh()->GetPathName() != MeshPath)
        return false;
    // R25 V5 Ember Railgun coaxial CNC ghost-ring & dorsal hooded O-ring front post
    // in WPN_root cm space (coaxial Z=10.95 cm, Y_rear=-2.90 cm flush on rail, Y_front=38.50 cm).
    const FTransform& ToRoot = Exterior->GetRelativeTransform();
    Rear = ToRoot.TransformPosition(FVector(.08, -2.90, 10.95));
    Front = ToRoot.TransformPosition(FVector(.08, 38.50, 10.95));
    return true;
}

void AKMRedRidge::SetIronSightPose(UStaticMeshComponent* Exterior, bool bFolded)
{
    const TCHAR* Path = bFolded ? FoldedMeshPath : MeshPath;
    const UStaticMesh* Current = Exterior->GetStaticMesh();
    if (Current && Current->GetPathName() == Path)
        return;
    if (auto* Mesh = LoadObject<UStaticMesh>(nullptr, Path))
        Exterior->SetStaticMesh(Mesh);
}

FTransform AKMRedRidge::OpticMount(const UStaticMeshComponent* Exterior, const FString& Variant)
{
    // The existing optical assets use different origins relative to their visible feet.
    FVector FootOffset = FVector::ZeroVector;
    if (Variant == TEXT("holographic")) FootOffset = FVector(2.26, 0., -.010648);
    else if (Variant == TEXT("eoth_holographic")) FootOffset = FVector(-2.284, 0., 0.);
    else if (Variant == TEXT("kv_scope_4x")) FootOffset = FVector(-2.975, 0., .682355);
    else if (Variant == TEXT("thermal_scope")) FootOffset.Z = .217320;
    const FQuat OpticalFrame(FVector::UpVector, UE_HALF_PI);
    const FVector Seat = Exterior->GetSocketTransform(OpticSeatSocket, RTS_Component).GetLocation();
    return FTransform(OpticalFrame, Seat + OpticalFrame.RotateVector(FootOffset)) * Exterior->GetRelativeTransform();
}

void AKMRedRidge::FitForegrip(const USkeletalMeshComponent* Host, UStaticMeshComponent* Grip)
{
    if (!Grip || !Grip->IsVisible() || !Grip->GetStaticMesh())
        return;
    const auto* Exterior = FindExterior(Host);
    FVector Seat = FVector::ZeroVector;
    if (Exterior && Exterior->DoesSocketExist(LowerSeatSocket))
    {
        Seat = Exterior->GetSocketTransform(LowerSeatSocket, RTS_Component).GetLocation();
        const FString MeshName = Grip->GetStaticMesh()->GetName();
        const bool bRailClamped = MeshName == TEXT("SM_KAG45M_AKM_BF")
            || MeshName == TEXT("SM_VGR90S_AKM_BF")
            || MeshName == TEXT("SM_SVF4K_AKM_BF")
            || MeshName == TEXT("SM_PRX7H_AKM_BF");
        // Adapter-free *_AKM_BF clamps author their rail mating face at LowerRailFaceZ (0.76 cm)
        // with clamp jaws wrapping upward onto the rail; seat that mating face flush onto
        // RR_VisualLowerRail (1.12 cm). Flat-top SM_HRX8M_AKM engages +0.24 cm into the rail teeth.
        const double Datum = bRailClamped
            ? AKMBlackFalcon::LowerRailFaceZ
            : Grip->GetStaticMesh()->GetBoundingBox().Max.Z;
        if (!bRailClamped)
            Seat.Z += 0.24;
        FVector Location = Grip->GetRelativeLocation();
        Location.Z = Exterior->GetRelativeTransform().TransformPosition(Seat).Z - Datum * Grip->GetRelativeScale3D().Z;
        Grip->SetRelativeLocation(Location);
        return;
    }
    else if ((Exterior = FindExterior(Host, BlackFalconTag)) != nullptr)
    {
        // Dedicated Black Falcon rail grips (SM_AKM_BF_*) already have their handguard
        // adapter stripped and clamp directly onto LowerRailFaceZ. Seat shared flat-top
        // grips (e.g. SM_ResonanceGrip) flush onto LowerRailFaceZ here.
        if (Grip->GetStaticMesh()->GetName().StartsWith(TEXT("SM_AKM_BF_"))
            || Grip->GetStaticMesh()->GetName() == TEXT("SM_KAG45M_AKM_BF")
            || Grip->GetStaticMesh()->GetName() == TEXT("SM_VGR90S_AKM_BF")
            || Grip->GetStaticMesh()->GetName() == TEXT("SM_SVF4K_AKM_BF")
            || Grip->GetStaticMesh()->GetName() == TEXT("SM_PRX7H_AKM_BF"))
            return;
        Seat = FVector(.08, 31., AKMBlackFalcon::LowerRailFaceZ);
    }
    else
        return;
    // The crown top rests on the common pad/rail. Lateral and
    // longitudinal hand-contact positions are baked into each fitted mesh.
    const double Crown = Grip->GetStaticMesh()->GetBoundingBox().Max.Z;
    FVector Location = Grip->GetRelativeLocation();
    Location.Z = Exterior->GetRelativeTransform().TransformPosition(Seat).Z - Crown * Grip->GetRelativeScale3D().Z;
    Grip->SetRelativeLocation(Location);
}

bool AKMRedRidge::VisualMuzzleSeat(const USkeletalMeshComponent* Host, FVector& OutWorldPosition)
{
    const auto* Exterior = FindExterior(Host);
    if (!Exterior || !Exterior->GetStaticMesh())
        return false;
    if (Exterior->DoesSocketExist(MuzzleSeatSocket))
        OutWorldPosition = Exterior->GetSocketLocation(MuzzleSeatSocket);
    else
    {
        // R14 used the same end face but predated the authored visual socket.
        const FVector LegacySeat(.08, Exterior->GetStaticMesh()->GetBoundingBox().Max.Y, 4.26);
        OutWorldPosition = Exterior->GetComponentTransform().TransformPosition(LegacySeat);
    }
    return true;
}

void AKMRedRidge::Apply(USkeletalMeshComponent* Host, const FString& Body)
{
    AKMBodyExterior::Apply(Host, Body);
}

bool AKMBlackFalcon::InstalledOn(const USkeletalMeshComponent* Host)
{
    return FindExterior(Host, BlackFalconTag) != nullptr;
}

bool AKMBlackFalcon::RaisedIronPoints(const USkinnedAsset* Asset, FVector& Rear, FVector& Front)
{
    static const FName RaisedName(TEXT("SK_AKM_BlackFalcon_FactoryIrons"));
    if (!Asset || Asset->GetFName()!=RaisedName) return false;
    static const FName FrontName(FrontSightSocket), RearName(RearSightSocket), Root(TEXT("WPN_root"));
    const auto* FrontSocket=Asset->FindSocket(FrontName);
    const auto* RearSocket=FrontSocket ? Asset->FindSocket(RearName) : nullptr;
    if (!RearSocket || FrontSocket->BoneName!=Root || RearSocket->BoneName!=Root) return false;
    Front=FrontSocket->RelativeLocation;
    Rear=RearSocket->RelativeLocation;
    return true;
}

bool AKMBodyExterior::RaisedIronPoints(const USkeletalMeshComponent* Host, FVector& Rear, FVector& Front)
{
    if (!Host)
        return false;
    // AEGIS-74MC (Black Falcon) R7 rail-clamped CNC iron sights (coaxial Z=12.05 cm, 48.3 cm radius).
    if (const auto* Falcon = FindExterior(Host, BlackFalconTag))
    {
        const FTransform& ToRoot = Falcon->GetRelativeTransform();
        Rear = ToRoot.TransformPosition(FVector(0.08, -3.80, 12.05));
        Front = ToRoot.TransformPosition(FVector(0.08, 44.50, 12.05));
        return true;
    }
    return AKMBlackFalcon::RaisedIronPoints(Host->GetSkinnedAsset(), Rear, Front)
        || AKMRedRidge::RaisedIronPoints(Host, Rear, Front);
}

namespace
{
bool SwapAKMSkeletalBase(USkeletalMeshComponent* Host, const TCHAR* TargetPath)
{
    auto* Current = Host ? Host->GetSkeletalMeshAsset() : nullptr;
    if (!Current || !TargetPath || Current->GetPathName() == TargetPath)
        return false;
    auto* Next = LoadObject<USkeletalMesh>(nullptr, TargetPath);
    if (!Next || Next->GetSkeleton() != Current->GetSkeleton())
        return false;

    // Preserve ONLY 1P arm overrides and hidden material sections by MaterialSlotName across the base swap.
    TMap<FName, UMaterialInterface*> PreservedArmOverrides;
    const TArray<FSkeletalMaterial>& CurrentMaterials = Current->GetMaterials();
    for (int32 M = 0; M < CurrentMaterials.Num(); ++M)
    {
        if (WeaponPresentationMaterials::IsArmSection(CurrentMaterials[M])
            && Host->OverrideMaterials.IsValidIndex(M) && Host->OverrideMaterials[M] != nullptr)
        {
            PreservedArmOverrides.Add(CurrentMaterials[M].MaterialSlotName, Host->OverrideMaterials[M]);
        }
    }
    TArray<TSet<FName>> HiddenSlotsByLOD;
    if (const auto* Render = Current->GetResourceForRendering())
    {
        HiddenSlotsByLOD.SetNum(Render->LODRenderData.Num());
        for (int32 L = 0; L < Render->LODRenderData.Num(); ++L)
        {
            const auto& Sections = Render->LODRenderData[L].RenderSections;
            for (int32 S = 0; S < Sections.Num(); ++S)
            {
                const int32 MatIdx = Sections[S].MaterialIndex;
                if (CurrentMaterials.IsValidIndex(MatIdx) && !Host->IsMaterialSectionShown(MatIdx, L))
                {
                    if (Host->bOnlyOwnerSee && WeaponPresentationMaterials::IsArmSection(CurrentMaterials[MatIdx]))
                        continue;
                    HiddenSlotsByLOD[L].Add(CurrentMaterials[MatIdx].MaterialSlotName);
                }
            }
        }
    }
    Host->EmptyOverrideMaterials();
    Host->SetSkinnedAssetAndUpdate(Next, false);
    for (int32 L = 0; L < Next->GetLODNum(); ++L)
        Host->ShowAllMaterialSections(L);
    const TArray<FSkeletalMaterial>& NextMaterials = Next->GetMaterials();
    for (int32 M = 0; M < NextMaterials.Num(); ++M)
    {
        if (UMaterialInterface* const* SavedArm = PreservedArmOverrides.Find(NextMaterials[M].MaterialSlotName))
            Host->SetMaterial(M, *SavedArm);
    }
    if (const auto* NextRender = Next->GetResourceForRendering())
    {
        for (int32 L = 0; L < NextRender->LODRenderData.Num(); ++L)
        {
            const TSet<FName>* Hidden = HiddenSlotsByLOD.IsValidIndex(L)
                ? &HiddenSlotsByLOD[L]
                : (HiddenSlotsByLOD.Num() > 0 ? &HiddenSlotsByLOD[0] : nullptr);
            if (!Hidden || Hidden->IsEmpty())
                continue;
            const auto& Sections = NextRender->LODRenderData[L].RenderSections;
            for (int32 S = 0; S < Sections.Num(); ++S)
            {
                const int32 MatIdx = Sections[S].MaterialIndex;
                if (NextMaterials.IsValidIndex(MatIdx) && Hidden->Contains(NextMaterials[MatIdx].MaterialSlotName))
                    Host->ShowMaterialSection(MatIdx, S, false, L);
            }
        }
    }
    Host->RefreshBoneTransforms();
    Host->UpdateChildTransforms();
    if (Host->bOnlyOwnerSee)
        if (AActor* Owner = Host->GetOwner())
            if (auto* Outfit = Owner->FindComponentByClass<UFPSModularOutfitComponent>())
                Outfit->RefreshSources(true);
    return true;
}
}

bool AKMBlackFalcon::SetFactorySightPose(USkeletalMeshComponent* Host, bool /*bRaised*/)
{
    // AEGIS-74MC R7 uses the clean-rail skeletal base (RaisedMeshPath, old Soviet rear tangent leaf
    // & front sight trimmed off) together with modular CNC Picatinny iron sights.
    if (!Host || !InstalledOn(Host))
        return false;
    return SwapAKMSkeletalBase(Host, RaisedMeshPath);
}

void AKMBodyExterior::Apply(USkeletalMeshComponent* Host, const FString& Body)
{
    if (!Host)
        return;

    const bool RedRidge = Body == AKMRedRidge::Id;
    const bool BlackFalcon = Body == AKMBlackFalcon::Id;
    if (AKMSoviet::Matches(Host))
    {
        if (RedRidge)
            SwapAKMSkeletalBase(Host, AKMRedRidge::TrimmedBaseMeshPath);
        else if (BlackFalcon)
            SwapAKMSkeletalBase(Host, AKMBlackFalcon::RaisedMeshPath);
        else if (Host->GetSkeletalMeshAsset()
            && (Host->GetSkeletalMeshAsset()->GetPathName() == AKMRedRidge::TrimmedBaseMeshPath
                || Host->GetSkeletalMeshAsset()->GetPathName() == AKMBlackFalcon::RaisedMeshPath))
            SwapAKMSkeletalBase(Host, AKMBlackFalcon::FactoryMeshPath);
    }
    const FName WantedTag = RedRidge ? ExteriorTag : BlackFalcon ? BlackFalconTag : NAME_None;
    // Sweep every attach child so no duplicate or stale RedRidge/BlackFalcon shell can ever coexist.
    UStaticMeshComponent* KeptExterior = nullptr;
    TArray<UStaticMeshComponent*> StaleExteriors;
    for (USceneComponent* Child : Host->GetAttachChildren())
    {
        auto* StaticChild = Cast<UStaticMeshComponent>(Child);
        if (!IsValid(StaticChild)) continue;
        if (!StaticChild->ComponentHasTag(ExteriorTag) && !StaticChild->ComponentHasTag(BlackFalconTag)) continue;
        if (!KeptExterior && !WantedTag.IsNone() && StaticChild->ComponentHasTag(WantedTag) && AKMSoviet::Matches(Host))
            KeptExterior = StaticChild;
        else
            StaleExteriors.Add(StaticChild);
    }
    for (UStaticMeshComponent* Stale : StaleExteriors)
    {
        if (UStaticMeshComponent* StaleRotor = AKMRedRidge::FindRotor(Stale))
            StaleRotor->DestroyComponent();
        Stale->DestroyComponent();
    }
    if (KeptExterior)
    {
        if (RedRidge)
            AKMRedRidge::EnsureRotorAttached(KeptExterior, Host->bOnlyOwnerSee);
        return;
    }

    if (WantedTag.IsNone() || !AKMSoviet::Matches(Host))
        return;
    UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, RedRidge ? AKMRedRidge::MeshPath : AKMBlackFalcon::MeshPath);
    if (!Mesh)
        return;

    UStaticMeshComponent* Exterior = NewObject<UStaticMeshComponent>(Host->GetOwner(), NAME_None, RF_Transient);
    Exterior->SetupAttachment(Host, TEXT("WPN_root"));
    Exterior->ComponentTags.Add(WantedTag);
    Exterior->SetStaticMesh(Mesh);
    Exterior->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Exterior->SetGenerateOverlapEvents(false);
    Exterior->SetCastShadow(false);
    Exterior->SetOnlyOwnerSee(Host->bOnlyOwnerSee);
    Exterior->SetOwnerNoSee(Host->bOwnerNoSee);
    Exterior->SetFirstPersonPrimitiveType(Host->FirstPersonPrimitiveType);
    Exterior->SetVisibleInRayTracing(false);
    Exterior->bAffectDynamicIndirectLighting = false;
    Exterior->bAffectDistanceFieldLighting = false;
    Exterior->bReceivesDecals = false;
    Exterior->RegisterComponent();
    // The exterior is authored in UE centimetres, like other AKM attachment meshes.
    // Cancel the FBX bone scale only; the character's own world scale is inherited.
    const FVector RootScale = Host->GetSocketTransform(TEXT("WPN_root"), RTS_Component).GetScale3D();
    Exterior->SetRelativeTransform(FTransform(FQuat::Identity, FVector::ZeroVector,
        FTransform::GetSafeScaleReciprocal(RootScale)));
    if (RedRidge)
        AKMRedRidge::EnsureRotorAttached(Exterior, Host->bOnlyOwnerSee);
}
