#include "AKMRedRidge.h"
#include "AKMBodyExterior.h"
#include "AKMSovietCalibration.h"
#include "WeaponPresentationMaterials.h"
#include "../Characters/FPSModularOutfitComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMeshSocket.h"
#include "Engine/StaticMesh.h"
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

UStaticMeshComponent* AKMRedRidge::RailExterior(const USkeletalMeshComponent* Host)
{
    auto* Exterior = FindExterior(Host);
    return Exterior && Exterior->DoesSocketExist(OpticSeatSocket) ? Exterior : nullptr;
}

bool AKMRedRidge::RaisedIronPoints(const USkeletalMeshComponent* Host, FVector& Rear, FVector& Front)
{
    const auto* Exterior = FindExterior(Host);
    if (!Exterior || !Exterior->GetStaticMesh() || Exterior->GetStaticMesh()->GetPathName() != MeshPath)
        return false;
    // R19_InspectionGeometry: midpoint of the two rear shoulder top edges,
    // and midpoint of the highest edge of the front central graphite crest.
    const FTransform& ToRoot = Exterior->GetRelativeTransform();
    Rear = ToRoot.TransformPosition(FVector(.08, 18.779249, 12.292254));
    Front = ToRoot.TransformPosition(FVector(.08, 76.095819, 12.247146));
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
    else if (Variant == TEXT("lpvo_1_6x")) FootOffset.X = 1.4;
    else if (Variant == TEXT("eoth_holographic")) FootOffset = FVector(-2.6, 0., .389772);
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
        Seat = Exterior->GetSocketTransform(LowerSeatSocket, RTS_Component).GetLocation();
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
        const FVector LegacySeat(.08, Exterior->GetStaticMesh()->GetBoundingBox().Max.Y, 5.5135);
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
    return Host && (AKMBlackFalcon::RaisedIronPoints(Host->GetSkinnedAsset(),Rear,Front)
        || AKMRedRidge::RaisedIronPoints(Host,Rear,Front));
}

bool AKMBlackFalcon::SetFactorySightPose(USkeletalMeshComponent* Host, bool bRaised)
{
    auto* Current=Host ? Host->GetSkeletalMeshAsset() : nullptr;
    if (!Current || Current->GetPathName()!=(bRaised ? FactoryMeshPath : RaisedMeshPath)) return false;
    auto* Next=LoadObject<USkeletalMesh>(nullptr,bRaised ? RaisedMeshPath : FactoryMeshPath);
    if (!Next || Next->GetSkeleton()!=Current->GetSkeleton()) return false;
    // Preserve ONLY 1P arm overrides and hidden material sections by MaterialSlotName across the sight-pose swap.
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
    if (const auto* Render=Current->GetResourceForRendering())
    {
        HiddenSlotsByLOD.SetNum(Render->LODRenderData.Num());
        for (int32 L=0;L<Render->LODRenderData.Num();++L)
        {
            const auto& Sections=Render->LODRenderData[L].RenderSections;
            for (int32 S=0;S<Sections.Num();++S)
            {
                const int32 MatIdx=Sections[S].MaterialIndex;
                if (CurrentMaterials.IsValidIndex(MatIdx) && !Host->IsMaterialSectionShown(MatIdx,L))
                {
                    if (Host->bOnlyOwnerSee && WeaponPresentationMaterials::IsArmSection(CurrentMaterials[MatIdx]))
                        continue;
                    HiddenSlotsByLOD[L].Add(CurrentMaterials[MatIdx].MaterialSlotName);
                }
            }
        }
    }
    Host->EmptyOverrideMaterials();
    Host->SetSkinnedAssetAndUpdate(Next,false);
    for (int32 L=0;L<Next->GetLODNum();++L) Host->ShowAllMaterialSections(L);
    const TArray<FSkeletalMaterial>& NextMaterials = Next->GetMaterials();
    for (int32 M = 0; M < NextMaterials.Num(); ++M)
    {
        if (UMaterialInterface* const* SavedArm = PreservedArmOverrides.Find(NextMaterials[M].MaterialSlotName))
            Host->SetMaterial(M, *SavedArm);
    }
    if (const auto* NextRender=Next->GetResourceForRendering())
    {
        for (int32 L=0;L<NextRender->LODRenderData.Num();++L)
        {
            const TSet<FName>* Hidden = HiddenSlotsByLOD.IsValidIndex(L)
                ? &HiddenSlotsByLOD[L]
                : (HiddenSlotsByLOD.Num() > 0 ? &HiddenSlotsByLOD[0] : nullptr);
            if (!Hidden || Hidden->IsEmpty()) continue;
            const auto& Sections=NextRender->LODRenderData[L].RenderSections;
            for (int32 S=0;S<Sections.Num();++S)
            {
                const int32 MatIdx=Sections[S].MaterialIndex;
                if (NextMaterials.IsValidIndex(MatIdx) && Hidden->Contains(NextMaterials[MatIdx].MaterialSlotName))
                    Host->ShowMaterialSection(MatIdx,S,false,L);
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

void AKMBodyExterior::Apply(USkeletalMeshComponent* Host, const FString& Body)
{
    if (!Host)
        return;

    const bool RedRidge = Body == AKMRedRidge::Id;
    const bool BlackFalcon = Body == AKMBlackFalcon::Id;
    if (!BlackFalcon) AKMBlackFalcon::SetFactorySightPose(Host,false);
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
        Stale->DestroyComponent();
    if (KeptExterior)
        return;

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
}
