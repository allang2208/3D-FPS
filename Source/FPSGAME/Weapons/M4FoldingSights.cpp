#include "LMG201WeaponAssets.h"
#include "../FPSGAMECharacter.h"
#include "A762WeaponAssets.h"
#include "LegendaryIronSightAssets.h"
#include "M4FrostArcane.h"
#include "QBZ191Obsidian.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"

namespace M4Sights
{
    bool UsesLegacyM4Heads(const USkeletalMesh* Mesh)
    {
        return Mesh && Mesh->GetPathName() == M4FrostArcane::FactoryMeshPath;
    }
    // Generated from the actual source mesh in folding-sights.json. Component-space cm.
    const FVector Hinges[]={{4.81653735,-17.89975911,1.09246466},{4.81410958,-49.31282997,1.17446287}};
    const FVector Axis=FVector(-.99619466,0,-.08715604).GetSafeNormal();
    const float Angles[]={-90.f,90.f};
}
void AFPSGAMECharacter::InitializeFoldingSights()
{
    for(auto Head:FoldingSightHeads)Head->DestroyComponent();
    FoldingSightHeads.Reset();FoldingSightMounts.Reset();FoldingSightAxes.Reset();FoldingSightAngles.Reset();
    const auto* WeaponMesh=AKMViewmodel->GetSkeletalMeshAsset();
    // Profile application can hide the retained rifle before its sights are created.
    const bool bShowSights=bInventoryWeaponReady&&AKMViewmodel->IsVisible()&&!AKMViewmodel->bHiddenInGame;
    if (const LegendaryIronSights::FSpec* LegSpec = LegendaryIronSights::FindForHost(AKMViewmodel))
    {
        for (int32 I = 0; I < 2; ++I)
        {
            const TCHAR* MeshPath = (I == 0) ? LegSpec->RearMeshPath : LegSpec->FrontMeshPath;
            auto* Part = LoadObject<UStaticMesh>(nullptr, MeshPath);
            if (!Part)
            {
                UE_LOG(LogTemp, Error, TEXT("WEAPON_FOLDING: missing legendary iron sight %s"), MeshPath);
                continue;
            }
            auto* Head = NewObject<UStaticMeshComponent>(this, NAME_None, RF_Transient);
            Head->SetStaticMesh(Part);
            Head->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Head->SetGenerateOverlapEvents(false);
            Head->SetCanEverAffectNavigation(false);
            Head->SetCastShadow(false);
            Head->bCastDynamicShadow = false;
            Head->bCastStaticShadow = false;
            Head->bReceivesDecals = false;
            Head->SetVisibleInRayTracing(false);
            Head->bAffectDistanceFieldLighting = false;
            Head->bAffectDynamicIndirectLighting = false;
            Head->SetVisibility(bShowSights && (!LegSpec->bHideOnOptic || !bHolographicOptic));
            Head->SetOnlyOwnerSee(AKMViewmodel->bOnlyOwnerSee);
            Head->SetOwnerNoSee(AKMViewmodel->bOwnerNoSee);
            Head->SetFirstPersonPrimitiveType(AKMViewmodel->FirstPersonPrimitiveType);
            Head->SetupAttachment(AKMViewmodel, TEXT("WPN_root"));
            Head->RegisterComponent();
            const FTransform Mount(FQuat::Identity, LegSpec->Hinges[I], FVector(0.01f));
            Head->SetRelativeTransform(Mount);
            FoldingSightHeads.Add(Head);
            FoldingSightMounts.Add(Mount);
            FoldingSightAxes.Add(FVector::ForwardVector);
            FoldingSightAngles.Add(LegSpec->FoldAngles[I]);
        }
        UpdateFoldingSights(0.f);
        return;
    }
    if (A762WeaponAssets::Matches(AKMViewmodel) || LMG201WeaponAssets::Matches(AKMViewmodel))
    {
        for (int32 I=0;I<2;++I)
        {
            auto* Part=LoadObject<UStaticMesh>(nullptr,*(LMG201WeaponAssets::Matches(AKMViewmodel)?LMG201WeaponAssets::SightPath(I):A762WeaponAssets::SightPath(I)));
            if (!Part) continue;
            auto* Head=NewObject<UStaticMeshComponent>(this);
            Head->SetStaticMesh(Part);Head->SetCollisionEnabled(ECollisionEnabled::NoCollision);Head->SetCastShadow(false);Head->bReceivesDecals=false;
            Head->SetVisibility(bShowSights);
            Head->SetOnlyOwnerSee(AKMViewmodel->bOnlyOwnerSee);Head->SetOwnerNoSee(AKMViewmodel->bOwnerNoSee);
            Head->SetupAttachment(AKMViewmodel,TEXT("WPN_root"));Head->RegisterComponent();
            const FTransform Mount(FQuat::Identity,LMG201WeaponAssets::Matches(AKMViewmodel)?LMG201WeaponAssets::SightHinges[I]:A762WeaponAssets::SightHinges[I],FVector(.01f));
            Head->SetRelativeTransform(Mount);FoldingSightHeads.Add(Head);FoldingSightMounts.Add(Mount);
            FoldingSightAxes.Add(FVector::ForwardVector);FoldingSightAngles.Add(I==0?-90.f:90.f);
        }
        UpdateFoldingSights(0.f);return;
    }
    // SVCh's RealFoldingSights mesh already contains its sight pair. A name
    // substring is not a contract for attaching the independent M4 heads.
    if(!WeaponMesh||(!bUseQBZ191&&!M4Sights::UsesLegacyM4Heads(WeaponMesh)))return;
    const auto& Ref=WeaponMesh->GetRefSkeleton();FTransform Root=FTransform::Identity;
    for(int32 I=Ref.FindBoneIndex(TEXT("WPN_root"));I!=INDEX_NONE;I=Ref.GetParentIndex(I))Root=Root*Ref.GetRefBonePose()[I];
    for(int32 I=0;I<2;++I)
    {
        const FString Name=bUseQBZ191?(I==0?TEXT("SM_QBZ191_RearSight"):TEXT("SM_QBZ191_FrontSight")):(I==0?TEXT("SM_M4_RearSight"):TEXT("SM_M4_FrontSight"));
        const FString Directory=bUseQBZ191?TEXT("/Game/Weapons/QBZ191/Attachments20260913/"):TEXT("/Game/Weapons/M4FoldingSights/");
        const FString AssetPath=QBZ191Argent::On(AKMViewmodel)?QBZ191Argent::Path(I==0?TEXT("Rear"):TEXT("Front")):
            QBZ191Obsidian::On(AKMViewmodel)
            ?QBZ191Obsidian::Path(I==0?TEXT("Rear"):TEXT("Front")):Directory+Name+TEXT(".")+Name;
        auto* Part=LoadObject<UStaticMesh>(nullptr,*AssetPath);
        if(!Part){UE_LOG(LogTemp,Error,TEXT("WEAPON_FOLDING: missing %s"),*Name);continue;}
        auto* Head=NewObject<UStaticMeshComponent>(this);
        Head->SetStaticMesh(Part);Head->SetCollisionEnabled(ECollisionEnabled::NoCollision);Head->SetCastShadow(false);Head->bReceivesDecals=false;
        Head->SetVisibility(bShowSights);
        Head->SetOnlyOwnerSee(AKMViewmodel->bOnlyOwnerSee);Head->SetOwnerNoSee(AKMViewmodel->bOwnerNoSee);
        Head->SetupAttachment(AKMViewmodel,TEXT("WPN_root"));Head->RegisterComponent();
        // QBZ head vertices are centimetres relative to their own hinge in the
        // WPN_root frame. That private bone uses metres, as do its optic mounts.
        const FTransform Mount=bUseQBZ191
            ?FTransform(FQuat::Identity,QBZ191Argent::On(AKMViewmodel)?QBZ191Argent::Hinge(I==0):FVector(.000688f,I==0?-.009231f:.343514f,.1000f),FVector(.01f))
            :FTransform(FQuat::Identity,M4Sights::Hinges[I]).GetRelativeTransform(Root);
        Head->SetRelativeTransform(Mount);FoldingSightHeads.Add(Head);FoldingSightMounts.Add(Mount);
        FoldingSightAxes.Add(bUseQBZ191?FVector::ForwardVector:M4Sights::Axis);
        // Fold outward, away from the shared optic saddle: rear to stock,
        // front to muzzle. Blender's Y reflection reverses the author angles.
        FoldingSightAngles.Add(bUseQBZ191?(I==0?90.f:-90.f):M4Sights::Angles[I]);
    }
    UpdateFoldingSights(0.f);
}
void AFPSGAMECharacter::UpdateFoldingSights(float /*DeltaSeconds*/)
{
    if(FoldingSightHeads.IsEmpty())return;
    const LegendaryIronSights::FSpec* LegSpec = LegendaryIronSights::FindForHost(AKMViewmodel);
    const bool bUsesIndependentHeads = LegSpec != nullptr || bUseQBZ191 || M4Sights::UsesLegacyM4Heads(AKMViewmodel->GetSkeletalMeshAsset())
        || A762WeaponAssets::Matches(AKMViewmodel) || LMG201WeaponAssets::Matches(AKMViewmodel);
    if(!bUsesIndependentHeads)
    {
        // Also remove heads already created on the retained SVCh instance.
        for(auto Head:FoldingSightHeads)Head->DestroyComponent();
        FoldingSightHeads.Reset();FoldingSightMounts.Reset();FoldingSightAxes.Reset();FoldingSightAngles.Reset();
        SightFoldAlpha=0.f;
        return;
    }
    // Independent components must follow the rifle's current presentation state.
    const bool bHideForOptic = LegSpec && LegSpec->bHideOnOptic && bHolographicOptic;
    const bool bShowSights = bInventoryWeaponReady && AKMViewmodel->IsVisible() && !AKMViewmodel->bHiddenInGame && !bHideForOptic;
    for(auto Head:FoldingSightHeads)Head->SetVisibility(bShowSights);
    if(FoldingSightHeads.Num()!=2)return;
    // Folding is an attachment state, including when rebuilding a switched weapon.
    SightFoldAlpha=bHolographicOptic?1.f:0.f;
    const float AppliedAlpha = bHideForOptic ? 0.f : SightFoldAlpha;
    for(int32 I=0;I<2;++I)
    {
        FTransform Pose=FoldingSightMounts[I];
        Pose.SetRotation(Pose.GetRotation()*FQuat(FoldingSightAxes[I],FMath::DegreesToRadians(FoldingSightAngles[I]*AppliedAlpha)));
        FoldingSightHeads[I]->SetRelativeTransform(Pose);
    }
}
bool AFPSGAMECharacter::ValidateFoldingSights(bool bFolded) const
{
    if(FoldingSightHeads.Num()!=2||!FMath::IsNearlyEqual(SightFoldAlpha,bFolded?1.f:0.f,.001f))return false;
    for(int32 I=0;I<2;++I)
    {
        const auto* Head=FoldingSightHeads[I].Get();if(!Head||!Head->IsVisible())return false;
        const FTransform Root=AKMViewmodel->GetSocketTransform(TEXT("WPN_root"));
        FTransform Expected=FoldingSightMounts[I];
        Expected.SetRotation(Expected.GetRotation()*FQuat(FoldingSightAxes[I],FMath::DegreesToRadians(bFolded?FoldingSightAngles[I]:0.f)));
        Expected=Expected*Root;
        if(!Head->GetComponentLocation().Equals(Expected.GetLocation(),.02f)||Head->GetComponentQuat().AngularDistance(Expected.GetRotation())>.002f)return false;
    }
    return true;
}
