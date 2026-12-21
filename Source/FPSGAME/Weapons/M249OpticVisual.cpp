#include "../FPSGAMECharacter.h"
#include "M249OpticAssets.h"
#include "M249OpticCoordinates.h"
#include "M249WeaponAssets.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Rendering/SkeletalMeshRenderData.h"

void AFPSGAMECharacter::SetM249Optic(const FString& Variant)
{
    if(!AKMViewmodel||!AKMViewmodel->GetSkeletalMeshAsset())return;
    const bool Enabled=bInventoryWeaponReady&&M249OpticAssets::Supports(Variant);
    auto Remove=[](TObjectPtr<UStaticMeshComponent>& Part){if(Part){Part->DestroyComponent();Part=nullptr;}};
    const FString Moving=M249OpticAssets::MovingPart(Variant);
    UStaticMesh* Body=Enabled?LoadObject<UStaticMesh>(nullptr,*M249OpticAssets::MeshPath(Variant)):nullptr;
    UStaticMesh* Ring=Enabled&&!Moving.IsEmpty()?LoadObject<UStaticMesh>(nullptr,*M249OpticAssets::MeshPath(Moving)):nullptr;
    UStaticMesh* Seat=Enabled&&M249OpticAssets::NeedsRail(Variant)?LoadObject<UStaticMesh>(nullptr,M249OpticAssets::Rail):nullptr;
    if(Enabled&&(!Body||(!Moving.IsEmpty()&&!Ring)||(M249OpticAssets::NeedsRail(Variant)&&!Seat)))
    {UE_LOG(LogTemp,Error,TEXT("M249 missing fitted optic assembly %s"),*Variant);return;}
    // Factory M249 uses its rail-mounted FN M249 SAW rear aperture iron sight (M249_Factory_RearIron)
    // on the exposed flat Picatinny rail; equipping any custom optic reveals the cantilever M249_OpticRiser
    // and hides the rear iron sight so all 7 fitted optics retain exact seat alignment.
    M249WeaponAssets::ApplyOpticSections(AKMViewmodel, Enabled);
    if(!Enabled)
    {
        Remove(LPVORing);Remove(HolographicOptic);Remove(AKMOpticBridge);
        if(bHolographicOptic)bSightCalibrated=false;
        bHolographicOptic=false;OpticVariant.Reset();return;
    }
    const bool Changed=!bHolographicOptic||OpticVariant!=Variant||!HolographicOptic||HolographicOptic->GetStaticMesh()!=Body;
    auto Configure=[&](TObjectPtr<UStaticMeshComponent>& Part,UStaticMesh* Asset,USceneComponent* Parent,FName Socket,const FTransform& Transform)
    {
        if(!Part){Part=NewObject<UStaticMeshComponent>(this);Part->SetupAttachment(Parent,Socket);Part->RegisterComponent();}
        else Part->AttachToComponent(Parent,FAttachmentTransformRules::KeepRelativeTransform,Socket);
        if(Part->GetStaticMesh()!=Asset)Part->EmptyOverrideMaterials();
        Part->SetStaticMesh(Asset);Part->SetRelativeTransform(Transform);
        Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);Part->SetCastShadow(false);Part->bReceivesDecals=false;
        Part->SetVisibleInRayTracing(false);Part->SetAffectDistanceFieldLighting(false);Part->SetAffectDynamicIndirectLighting(false);
        Part->SetOnlyOwnerSee(AKMViewmodel->bOnlyOwnerSee);Part->SetFirstPersonPrimitiveType(AKMViewmodel->FirstPersonPrimitiveType);
        Part->SetVisibility(AKMViewmodel->IsVisible());Part->SetHiddenInGame(AKMViewmodel->bHiddenInGame);
    };
    HolographicMount=M249OpticCoordinates::Mount(Variant);
    Configure(HolographicOptic,Body,AKMViewmodel,TEXT("PKM_Cover"),HolographicMount);
    if(Seat)Configure(AKMOpticBridge,Seat,AKMViewmodel,TEXT("PKM_Cover"),M249OpticCoordinates::RailMount());
    else Remove(AKMOpticBridge);
    if(Changed){LPVOMagnification=DisplayedLPVOMagnification=1.f;ThermalZoomIndex=0;bSightCalibrated=false;}
    if(Ring)
    {
        const bool Thermal=Variant==TEXT("thermal_scope");
        Configure(LPVORing,Ring,HolographicOptic,Thermal?TEXT("ZoomPivot"):TEXT("ZoomRing"),
            Thermal?FTransform(FRotator(-70.f*ThermalZoomIndex,0,0)):FTransform(FRotator(0,0,(DisplayedLPVOMagnification-1.f)*24.f)));
    }
    else Remove(LPVORing);
    bHolographicOptic=true;OpticVariant=Variant;
}
