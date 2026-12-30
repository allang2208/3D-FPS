#include "LMG201WeaponAssets.h"
#include "M24Attachments.h"
#include "M249WeaponAssets.h"
#include "HK416WeaponAssets.h"
#include "HK416Attachments.h"
#include "CommonHK416Parts.h"
#include "KVScopeAssets.h"
#include "RSH12OpticAssets.h"
#include "M870OpticAssets.h"
#include "Super90OpticAssets.h"
#include "Saiga12KAttachments.h"
#include "../FPSGAMECharacter.h"
#include "PistolDualWieldComponent.h"
#include "Bow/BowWeaponComponent.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "A762Attachments.h"
#include "SVDAttachments.h"
#include "SVCHWeaponAssets.h"
#include "PKMAttachments.h"
#include "WeaponBipodDeploymentComponent.h"
#include "PSO1AttachmentAssets.h"
#include "M16Attachments.h"
#include "A762WeaponAssets.h"
#include "AKMAttachmentVisual.h"
#include "AKMRedRidge.h"
#include "AKMBodyExterior.h"
#include "Misc/ScopeExit.h"
#include "ASH12WeaponAssets.h"
#include "QBZ191Attachments.h"
#include "M1911WeaponAssets.h"
#include "PanoramicRedDotAssets.h"
#include "PrismScope2XAssets.h"
#include "HolographicOpticAssets.h"
#include "DesertEagleFerro.h"
#include "LPVO1to6XAssets.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshSocket.h"
#include "Engine/SkeletalMesh.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/PlayerController.h"

void AFPSGAMECharacter::SetGunsmithOptic(bool bHolographic)
{
    SetGunsmithOpticVariant(bHolographic?TEXT("holographic"):TEXT("false"));
}
void AFPSGAMECharacter::SetGunsmithOpticVariant(const FString& Variant)
{
    auto* RidgeRail = ActiveInventoryWeaponDefinition == AKMRedRidge::Weapon
        ? AKMRedRidge::RailExterior(AKMViewmodel) : nullptr;
    static const FName RidgeOpticTag(TEXT("AKM.RedRidgeRailOptic"));
    const bool bChangingSeat = ActiveInventoryWeaponDefinition == AKMRedRidge::Weapon && bHolographicOptic &&
        HolographicOptic && HolographicOptic->ComponentHasTag(RidgeOpticTag) != (RidgeRail != nullptr);
    const bool bRetainZoom = bChangingSeat && OpticVariant == Variant;
    const float PreviousZoom = LPVOMagnification, PreviousDisplayZoom = DisplayedLPVOMagnification;
    const int32 PreviousThermalIndex = ThermalZoomIndex;
    if (bChangingSeat && !Variant.IsEmpty() && Variant != TEXT("false") && Variant != TEXT("none"))
        SetGunsmithOpticVariant(TEXT("false"));
    // Shared optics substitute their mesh after fitting a host optic. Read the
    // actual installed variant at completion, including on nested installations.
    ON_SCOPE_EXIT
    {
        if (bHolographicOptic && OpticVariant == TEXT("panoramic_red_dot"))
            PanoramicRedDotAssets::Seat(HolographicOptic.Get(), ActiveInventoryWeaponDefinition);
        else if (bHolographicOptic && OpticVariant == TEXT("prism_scope_2x"))
            PrismScope2XAssets::Seat(HolographicOptic.Get(), ActiveInventoryWeaponDefinition);
        else if (bHolographicOptic && OpticVariant == TEXT("holographic"))
            HolographicOpticAssets::Seat(HolographicOptic.Get(), ActiveInventoryWeaponDefinition, RidgeRail != nullptr, AKMViewmodel.Get());
        if (bHolographicOptic && ActiveInventoryWeaponDefinition == DesertEagleFerro::Weapon && HolographicOptic)
            DesertEagleFerro::ApplyOpticSaddleFinish(HolographicOptic.Get(), AKMViewmodel.Get());
        if (ActiveInventoryWeaponDefinition != AKMRedRidge::Weapon) return;
        if (RidgeRail) AKMRedRidge::SetIronSightPose(RidgeRail, bHolographicOptic);
        if (AKMBlackFalcon::InstalledOn(AKMViewmodel) && AKMBlackFalcon::SetFactorySightPose(AKMViewmodel,!bHolographicOptic))
            bSightCalibrated=false;
        UpdateFoldingSights(0.f);
        if (!HolographicOptic) return;
        if (bHolographicOptic && RidgeRail)
        {
            HolographicOptic->ComponentTags.AddUnique(RidgeOpticTag);
            HolographicMount = AKMRedRidge::OpticMount(RidgeRail, OpticVariant);
            HolographicOptic->SetRelativeTransform(HolographicMount);
        }
        else HolographicOptic->ComponentTags.Remove(RidgeOpticTag);
        if (bRetainZoom && bHolographicOptic && Variant == OpticVariant)
        {
            LPVOMagnification = PreviousZoom;
            DisplayedLPVOMagnification = PreviousDisplayZoom;
            ThermalZoomIndex = PreviousThermalIndex;
            if (LPVORing && HasThermalScope()) LPVORing->SetRelativeRotation(FRotator(-70.f*ThermalZoomIndex,0,0));
            if (LPVORing && Variant==TEXT("lpvo_1_6x")) LPVORing->SetRelativeRotation(FRotator(0,0,(PreviousDisplayZoom-1.f)*24.f));
        }
    };
    if(IsM24Weapon()){SetM24Optic(Variant);return;}
    if(M249WeaponAssets::Matches(AKMViewmodel)){SetM249Optic(Variant);return;}
    if (SVCHWeaponAssets::Matches(AKMViewmodel))
        SVCHWeaponAssets::FactorySights(AKMViewmodel, !bInventoryWeaponReady || Variant.IsEmpty() || Variant == TEXT("false") || Variant == TEXT("none"));
    if(Variant==KVScopeAssets::Id)
    {

        if(!bInventoryWeaponReady||!KVScopeAssets::Supports(ActiveInventoryWeaponDefinition))
        {SetGunsmithOpticVariant(TEXT("false"));return;}
        if(OpticVariant==KVScopeAssets::Id&&bHolographicOptic&&HolographicOptic&&HolographicOptic->GetStaticMesh())
        {
            HolographicOptic->SetVisibility(true);
            return;
        }
        auto* Body=LoadObject<UStaticMesh>(nullptr,*KVScopeAssets::MeshPath(ActiveInventoryWeaponDefinition));
        const FString SeatPath=KVScopeAssets::SeatPath(ActiveInventoryWeaponDefinition);
        auto* Seat=SeatPath.IsEmpty()?nullptr:LoadObject<UStaticMesh>(nullptr,*SeatPath);
        if(!Body||(!SeatPath.IsEmpty()&&!Seat))
        {UE_LOG(LogTemp,Error,TEXT("KV scope missing fitted assets for %s"),*ActiveInventoryWeaponDefinition);return;}
        // Keep the host's rail parent, factory-sight visibility and side bridge.
        // This includes PKM_Cover and the SVD/AKM bridge lifecycles.
        const TCHAR* HostOptic = IsRSH12Weapon() ? TEXT("prism_scope_2x") : TEXT("lpvo_1_6x");
        SetGunsmithOpticVariant(HostOptic);
        if(!bHolographicOptic||OpticVariant!=HostOptic||!HolographicOptic)return;
        if(LPVORing){LPVORing->DestroyComponent();LPVORing=nullptr;}
        HolographicOptic->EmptyOverrideMaterials();HolographicOptic->SetStaticMesh(Body);
        if(Seat)
        {
            const FTransform Rail=IsRSH12Weapon()?RSH12OpticAssets::RailMount():
                IsM870Weapon()?M870OpticAssets::RailMount(AKMViewmodel):
                IsSuper90Weapon()?Super90OpticAssets::RailMount(AKMViewmodel):Saiga12KAttachments::RailMount();
            // Center both original feet on the extended rail. Its crown is 8 mm up.
            HolographicMount=FTransform(FVector(-2.975f,0,.8f))*Rail;
            if(!AKMOpticBridge)
            {
                AKMOpticBridge=NewObject<UStaticMeshComponent>(this);
                AKMOpticBridge->SetupAttachment(AKMViewmodel,TEXT("WPN_root"));
                AKMOpticBridge->RegisterComponent();
            }
            AKMOpticBridge->EmptyOverrideMaterials();AKMOpticBridge->SetStaticMesh(Seat);
            AKMOpticBridge->SetCollisionEnabled(ECollisionEnabled::NoCollision);AKMOpticBridge->SetCastShadow(false);AKMOpticBridge->bReceivesDecals=false;
            AKMOpticBridge->SetVisibleInRayTracing(false);AKMOpticBridge->SetAffectDistanceFieldLighting(false);AKMOpticBridge->SetAffectDynamicIndirectLighting(false);
            AKMOpticBridge->SetOnlyOwnerSee(AKMViewmodel->bOnlyOwnerSee);AKMOpticBridge->SetFirstPersonPrimitiveType(AKMViewmodel->FirstPersonPrimitiveType);
            AKMOpticBridge->AttachToComponent(AKMViewmodel,FAttachmentTransformRules::KeepRelativeTransform,TEXT("WPN_root"));
            AKMOpticBridge->SetRelativeTransform(Rail);AKMOpticBridge->SetVisibility(true);
        }
        HolographicOptic->SetRelativeTransform(HolographicMount);
        HolographicOptic->SetOnlyOwnerSee(AKMViewmodel->bOnlyOwnerSee);HolographicOptic->SetFirstPersonPrimitiveType(AKMViewmodel->FirstPersonPrimitiveType);
        LPVOMagnification=DisplayedLPVOMagnification=1.f;
        OpticVariant=KVScopeAssets::Id;bSightCalibrated=false;
        return;
    }
    if(Variant==TEXT("thermal_scope")){SetThermalOptic();return;}
    if(Variant==LPVO1to6XAssets::Id&&!LPVO1to6XAssets::SupportsWeapon(ActiveInventoryWeaponDefinition)){SetGunsmithOpticVariant(TEXT("false"));return;}
    if(HasThermalScope()&&LPVORing){LPVORing->DestroyComponent();LPVORing=nullptr;}
    if (IsSaiga12KWeapon()) { SetSaiga12KOptic(Variant); return; }
    if (IsM870Weapon()) { SetM870Optic(Variant); return; }
    if (IsSuper90Weapon()) { SetSuper90Optic(Variant); return; }
    if (IsRSH12Weapon()) { SetRSH12Optic(Variant); return; }
    if (Variant == CommonHK416Parts::Optic)
    {
        if (!bInventoryWeaponReady || !EOTech552Assets::SupportsWeapon(ActiveInventoryWeaponDefinition)) { SetGunsmithOpticVariant(TEXT("false")); return; }
        if (OpticVariant == Variant && bHolographicOptic && HolographicOptic && HolographicOptic->GetStaticMesh())
        {
            HolographicOptic->SetVisibility(true);
            if (IsHK416Weapon()) HK416Attachments::FactorySections(AKMViewmodel,TEXT("FactorySights"),false);
            return;
        }
        auto* EOTHMesh = LoadObject<UStaticMesh>(nullptr, *CommonHK416Parts::MeshPath(ActiveInventoryWeaponDefinition, Variant));
        if (!EOTHMesh) { UE_LOG(LogTemp, Error, TEXT("EOTH: missing fitted optic for %s"), *ActiveInventoryWeaponDefinition); return; }
        // Reuse the host's accepted attachment bone, rail, folding-sight and
        // factory-section rules. Only the independent optical assembly changes.
        SetGunsmithOpticVariant(CommonHK416Parts::OpticInterface(ActiveInventoryWeaponDefinition));
        if (!bHolographicOptic || !HolographicOptic) return;
        HolographicOptic->EmptyOverrideMaterials();
        HolographicOptic->SetStaticMesh(EOTHMesh);
        OpticVariant = Variant; LPVOMagnification = 1.f; bSightCalibrated = false;
        return;
    }
    if (IsHK416Weapon())
    {
        const bool Enabled=bInventoryWeaponReady&&(Variant==TEXT("holographic")||Variant==TEXT("panoramic_red_dot")||Variant==TEXT("prism_scope_2x")||Variant==TEXT("lpvo_1_6x"));
        HolographicOptic=HK416Attachments::Configure(this,AKMViewmodel,HolographicOptic,Variant,Enabled);
        // The fixed front/rear sights are a separate skinned section. Apply
        // the same state for held weapons, gunsmith drafts, icons and pickups.
        HK416Attachments::FactorySections(AKMViewmodel,TEXT("FactorySights"),!Enabled);
        if (AKMOpticBridge) AKMOpticBridge->SetVisibility(false);
        if (LPVORing) LPVORing->SetVisibility(false);
        if (bHolographicOptic!=Enabled||OpticVariant!=Variant) bSightCalibrated=false;
        if (OpticVariant!=Variant) LPVOMagnification=1.f;
        bHolographicOptic=Enabled;OpticVariant=Enabled?Variant:FString();
        if (HolographicOptic) HolographicMount=HolographicOptic->GetRelativeTransform();
        if (Enabled&&Variant==TEXT("lpvo_1_6x"))
        {
            LPVORing=HK416Attachments::Configure(this,AKMViewmodel,LPVORing,TEXT("lpvo_ring"),true);
            if (LPVORing)
            {
                LPVORing->AttachToComponent(HolographicOptic,FAttachmentTransformRules::KeepRelativeTransform,TEXT("ZoomRing"));
                LPVORing->SetRelativeTransform(FTransform(FRotator(0,0,(LPVOMagnification-1.f)*24.f)));
            }
        }
        return;
    }

    const bool bSVD=SVDWeaponAssets::Matches(AKMViewmodel);
    if(bSVD)
    {
        const bool Modern=bInventoryWeaponReady&&(Variant==TEXT("holographic")||Variant==TEXT("panoramic_red_dot")||Variant==TEXT("prism_scope_2x")||Variant==TEXT("lpvo_1_6x"));
        SVDAttachments::FactorySections(AKMViewmodel,TEXT("Scope"),!Modern);
        AKMOpticBridge=SVDAttachments::Configure(this,AKMViewmodel,AKMOpticBridge,TEXT("optic_bridge"),Modern);
    }
    const bool bPKM=PKMLowpolyWeaponAssets::Matches(AKMViewmodel);
    PKMAttachments::ConfigureRail(this,AKMViewmodel,bInventoryWeaponReady&&(Variant==TEXT("holographic")||Variant==TEXT("panoramic_red_dot")||Variant==TEXT("prism_scope_2x")||Variant==TEXT("lpvo_1_6x")||Variant==PSO1AttachmentAssets::Variant));
    if(Variant==PSO1AttachmentAssets::Variant)
    {
        if(!PSO1AttachmentAssets::Supports(ActiveInventoryWeaponDefinition))
        {
            SetGunsmithOpticVariant(TEXT("false"));return;
        }
        const bool Enabled=bInventoryWeaponReady;
        // PKM's fitted PSO now follows the same convention as its red dot / prism / LPVO:
        // the mesh seats on its own local z=0 plane, is placed by the shared
        // PKMAttachments::OpticMount and hangs on PKM_Cover, so the lid's animation
        // carries it. AKM/A762 keep the receiver-root mount from PSO1AttachmentAssets.
        const bool bPKMPSO=ActiveInventoryWeaponDefinition==PKMLowpolyWeaponAssets::Definition;
        const FName PSOBone=bPKMPSO?FName(TEXT("PKM_Cover")):FName(TEXT("WPN_root"));
        const FTransform PSOMount=bPKMPSO?PKMAttachments::OpticMount(PSO1AttachmentAssets::Variant):PSO1AttachmentAssets::Mount();
        if(Enabled)
        {
            const FString PSOPath=RidgeRail
                ? AKMRedRidge::RailPSO1Path
                : PSO1AttachmentAssets::MeshPath(ActiveInventoryWeaponDefinition);
            auto* PSOMesh=LoadObject<UStaticMesh>(nullptr,*PSOPath);
            if(!PSOMesh){UE_LOG(LogTemp,Error,TEXT("PSO1: missing fitted optic for %s"),*ActiveInventoryWeaponDefinition);return;}
            if(!HolographicOptic)
            {
                HolographicOptic=NewObject<UStaticMeshComponent>(this,TEXT("PSO1Optic"));
                HolographicOptic->SetupAttachment(AKMViewmodel,PSOBone);
                HolographicOptic->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                HolographicOptic->SetCastShadow(false);HolographicOptic->bReceivesDecals=false;
                HolographicOptic->SetVisibleInRayTracing(false);HolographicOptic->SetAffectDistanceFieldLighting(false);HolographicOptic->SetAffectDynamicIndirectLighting(false);
                HolographicOptic->RegisterComponent();
            }
            HolographicOptic->EmptyOverrideMaterials();HolographicOptic->SetStaticMesh(PSOMesh);
            HolographicOptic->AttachToComponent(AKMViewmodel,FAttachmentTransformRules::KeepRelativeTransform,PSOBone);
            HolographicMount=PSOMount;
            HolographicOptic->SetRelativeTransform(HolographicMount);
        }
        if(AKMOpticBridge)AKMOpticBridge->SetVisibility(false);
        if(LPVORing)LPVORing->SetVisibility(false);
        if(bHolographicOptic!=Enabled||OpticVariant!=Variant)bSightCalibrated=false;
        bHolographicOptic=Enabled;OpticVariant=Enabled?Variant:FString();
        if(HolographicOptic)HolographicOptic->SetVisibility(Enabled);
        UpdateFoldingSights(0.f);return;
    }
    if (bUseDanWesson715) { SetDanWesson715Optic(Variant); return; }
    if (bUseM1911) { SetM1911Optic(Variant); return; }
    const bool LPVO=Variant==TEXT("lpvo_1_6x");
    const bool Panoramic=Variant==TEXT("panoramic_red_dot");
    const bool Scope2X=Variant==TEXT("prism_scope_2x");
    bool bHolographic=Variant==TEXT("holographic")||Panoramic||Scope2X||LPVO;
    if(LPVORing&&!LPVO)LPVORing->SetVisibility(false);
    if (bSVD || A762WeaponAssets::Matches(AKMViewmodel) || bPKM || LMG201WeaponAssets::Matches(AKMViewmodel))
    {
        bHolographic=bHolographic&&bInventoryWeaponReady;
        if (bHolographic)
        {
            const TCHAR* Name=LPVO?TEXT("SM_LPVO1to6X"):Scope2X?TEXT("SM_PrismScope2X"):Panoramic?TEXT("SM_PanoramicRedDot"):TEXT("SM_M4_Holographic");
            auto* Optic=LoadObject<UStaticMesh>(nullptr,*(bSVD?SVDAttachments::MeshPath(Variant):bPKM?PKMAttachments::MeshPath(Variant):LMG201WeaponAssets::Matches(AKMViewmodel)?LMG201WeaponAssets::AttachmentPath(Variant):A762Attachments::MeshPath(Variant)));
            if (!Optic) return;
            if (!HolographicOptic)
            {
                HolographicOptic=NewObject<UStaticMeshComponent>(this,TEXT("A762Optic"));
                HolographicOptic->SetupAttachment(AKMViewmodel,bPKM?TEXT("PKM_Cover"):TEXT("WPN_root"));
                HolographicOptic->SetCollisionEnabled(ECollisionEnabled::NoCollision);HolographicOptic->SetCastShadow(false);HolographicOptic->bReceivesDecals=false;HolographicOptic->SetVisibleInRayTracing(false);HolographicOptic->SetAffectDistanceFieldLighting(false);HolographicOptic->SetAffectDynamicIndirectLighting(false);HolographicOptic->RegisterComponent();
            }
            HolographicOptic->EmptyOverrideMaterials();HolographicOptic->SetStaticMesh(Optic);
            HolographicMount=bSVD?SVDAttachments::OpticMount(Variant):bPKM?PKMAttachments::OpticMount(Variant):LMG201WeaponAssets::Matches(AKMViewmodel)?LMG201WeaponAssets::OpticMount(Variant):A762Attachments::OpticMount(Variant);
            // 201 optics sit on its fixed rear receiver rail, behind the short
            // feed cover. Reparenting them to that cover makes them float when
            // it opens; PKM's rail is part of its lid and keeps its own parent.
            HolographicOptic->AttachToComponent(AKMViewmodel,FAttachmentTransformRules::KeepRelativeTransform,bPKM?TEXT("PKM_Cover"):TEXT("WPN_root"));
            HolographicOptic->SetRelativeTransform(HolographicMount);
        }
        if (bHolographicOptic!=bHolographic || OpticVariant!=Variant) bSightCalibrated=false;
        if (OpticVariant!=Variant) LPVOMagnification=1.f;
        bHolographicOptic=bHolographic;OpticVariant=bHolographic?Variant:FString();
        if (HolographicOptic) HolographicOptic->SetVisibility(bHolographic);
        if (LPVO&&bHolographic)
        {
            auto* RingMesh=LoadObject<UStaticMesh>(nullptr,*(bSVD?SVDAttachments::MeshPath(TEXT("lpvo_ring")):bPKM?PKMAttachments::MeshPath(TEXT("lpvo_ring")):LMG201WeaponAssets::Matches(AKMViewmodel)?LMG201WeaponAssets::AttachmentPath(TEXT("lpvo_ring")):A762Attachments::MeshPath(TEXT("lpvo_ring"))));
            if (RingMesh)
            {
                if(!LPVORing)LPVORing=NewObject<UStaticMeshComponent>(this);LPVORing->EmptyOverrideMaterials();LPVORing->SetStaticMesh(RingMesh);LPVORing->SetCollisionEnabled(ECollisionEnabled::NoCollision);LPVORing->SetCastShadow(false);LPVORing->bReceivesDecals=false;LPVORing->SetVisibleInRayTracing(false);LPVORing->SetAffectDistanceFieldLighting(false);LPVORing->SetAffectDynamicIndirectLighting(false);
                if(!LPVORing->IsRegistered()){LPVORing->SetupAttachment(HolographicOptic);LPVORing->RegisterComponent();}LPVORing->SetRelativeLocation(FVector(-7.1f,0,4.f));
            }
        }
        if (LPVORing){LPVORing->SetVisibility(LPVO&&bHolographic);LPVORing->SetRelativeRotation(FRotator(0,0,(LPVOMagnification-1.f)*24.f));}
        UpdateFoldingSights(0.f);return;
    }
    if(AKMSoviet::Matches(AKMViewmodel)){
        bHolographic=bHolographic&&bInventoryWeaponReady;
        const bool Modern=bHolographic&&(Panoramic||Scope2X||LPVO||RidgeRail);
        if(Modern){
            const FString PathStr=LPVO?LPVO1to6XAssets::MeshPath(TEXT("ue_akm")):FString(Scope2X?TEXT("/Game/Weapons/AKMIntegration/SovietFab/OpticSteel/SM_PrismScope2X"):Panoramic?TEXT("/Game/Weapons/AKMIntegration/SovietFab/OpticSteel/SM_PanoramicRedDot"):AKMRedRidge::RailHolographicPath);
            auto* AKMOpticMesh=LoadObject<UStaticMesh>(nullptr,*PathStr);
            auto* Bridge=RidgeRail?nullptr:LoadObject<UStaticMesh>(nullptr,*(TEXT("/Game/Weapons/AKMIntegration/SovietFab/Optics/SM_AKM_Mount_")+Variant));
            if(!AKMOpticMesh||(!RidgeRail&&!Bridge)){UE_LOG(LogTemp,Error,TEXT("AKM_OPTIC missing model or bridge for %s"),*Variant);return;}
            auto MakePart=[&](UStaticMeshComponent* Part){if(!Part){Part=NewObject<UStaticMeshComponent>(this);Part->SetupAttachment(AKMViewmodel,TEXT("WPN_root"));Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);Part->SetCastShadow(false);Part->bReceivesDecals=false;Part->SetVisibleInRayTracing(false);Part->SetAffectDistanceFieldLighting(false);Part->SetAffectDynamicIndirectLighting(false);Part->RegisterComponent();}return Part;};
            HolographicOptic=MakePart(HolographicOptic);HolographicOptic->EmptyOverrideMaterials();HolographicOptic->SetStaticMesh(AKMOpticMesh);
            HolographicMount=FTransform(FQuat(FVector::UpVector,PI*.5f),FVector(.0008f,LPVO?.16f:Scope2X?.105f:.06f,.113f),FVector(.01f));
            HolographicOptic->SetRelativeTransform(HolographicMount);
            if(Bridge){AKMOpticBridge=MakePart(AKMOpticBridge);AKMOpticBridge->SetStaticMesh(Bridge);AKMOpticBridge->SetRelativeTransform(FTransform(FQuat::Identity,FVector::ZeroVector,FVector(.01f)));}
        }else{
            HolographicOptic=AKMAttachment::Configure(this,AKMViewmodel,HolographicOptic,TEXT("optic"),bHolographic);
            HolographicMount=FTransform(FQuat::Identity,FVector::ZeroVector,FVector(.01f));
        }
        if(AKMOpticBridge){const bool bShowBridge=Modern&&!RidgeRail;AKMOpticBridge->SetVisibility(bShowBridge);if(!bShowBridge)AKMOpticBridge->SetStaticMesh(nullptr);}
        if(bHolographicOptic!=bHolographic||OpticVariant!=Variant)bSightCalibrated=false;
        if(OpticVariant!=Variant)LPVOMagnification=1.f;
        bHolographicOptic=bHolographic;OpticVariant=bHolographic?Variant:FString();
        if(LPVO&&bHolographic&&(!LPVORing||!LPVORing->GetStaticMesh())){
            auto* RingMesh=LoadObject<UStaticMesh>(nullptr,*LPVO1to6XAssets::RingPath());
            if(RingMesh){
                if(!LPVORing){LPVORing=NewObject<UStaticMeshComponent>(this);LPVORing->SetCollisionEnabled(ECollisionEnabled::NoCollision);LPVORing->SetCastShadow(false);LPVORing->bReceivesDecals=false;LPVORing->SetVisibleInRayTracing(false);LPVORing->SetAffectDistanceFieldLighting(false);LPVORing->SetAffectDynamicIndirectLighting(false);LPVORing->SetupAttachment(HolographicOptic);LPVORing->RegisterComponent();LPVORing->SetRelativeLocation(FVector(-7.1f,0,4.f));}
                LPVORing->SetStaticMesh(RingMesh);
            }
        }
        if(LPVORing){const bool bShowRing=LPVO&&bHolographic;LPVORing->SetVisibility(bShowRing);if(!bShowRing)LPVORing->SetStaticMesh(nullptr);LPVORing->SetRelativeRotation(FRotator(0,0,(LPVOMagnification-1.f)*24.f));}
        if(HolographicOptic)HolographicOptic->SetVisibility(bHolographic);
        UpdateFoldingSights(0.f);
        return;
    }
    bHolographic = bHolographic && bUsingM4Infima && bInventoryWeaponReady;
    if(bHolographic && (!HolographicOptic || OpticVariant!=Variant || bUseQBZ191))
    {
        const FString MeshPath=LPVO?LPVO1to6XAssets::MeshPath(ActiveInventoryWeaponDefinition):FString(Scope2X?TEXT("/Game/Weapons/AttachmentFinish20260913/M4/Meshes/SM_PrismScope2X"):(Panoramic?TEXT("/Game/Weapons/AttachmentFinish20260913/M4/Meshes/SM_PanoramicRedDot"):TEXT("/Game/Weapons/AttachmentFinish20260913/M4/Meshes/SM_M4_Holographic")));
        const FString SelectedMeshPath = bUseM16 ? M16Attachments::MeshPath(Variant) : bUseASH12 ? ASH12WeaponAssets::OpticMeshPath(Variant)
            : bUseQBZ191 ? QBZ191Attachments::MeshPath(Variant) : MeshPath;
        auto* OpticMesh=LoadObject<UStaticMesh>(nullptr,*SelectedMeshPath);
        if(!OpticMesh){UE_LOG(LogTemp,Error,TEXT("M4_HOLO: missing optic mesh"));return;}
        if(!HolographicOptic){
        HolographicOptic=NewObject<UStaticMeshComponent>(this,TEXT("M4HolographicOptic"));
        HolographicOptic->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        HolographicOptic->SetCastShadow(false);HolographicOptic->bReceivesDecals=false;
        HolographicOptic->SetVisibleInRayTracing(false);HolographicOptic->SetAffectDistanceFieldLighting(false);HolographicOptic->SetAffectDynamicIndirectLighting(false);
        HolographicOptic->SetupAttachment(AKMViewmodel,TEXT("WPN_root"));
        HolographicOptic->RegisterComponent();
        }
        if(HolographicOptic->GetStaticMesh()!=OpticMesh)HolographicOptic->EmptyOverrideMaterials();
        HolographicOptic->SetStaticMesh(OpticMesh);
        const auto& Ref=AKMViewmodel->GetSkeletalMeshAsset()->GetRefSkeleton();
        auto Bone=[&](const TCHAR* Name){FTransform T=FTransform::Identity;for(int32 I=Ref.FindBoneIndex(Name);I!=INDEX_NONE;I=Ref.GetParentIndex(I))T=T*Ref.GetRefBonePose()[I];return T;};
        const auto Root=Bone(TEXT("WPN_root"));const auto Rear=Bone(TEXT("WPN_RearSight"));const auto Front=Bone(TEXT("WPN_FrontSight"));
        const bool bSVCH = SVCHWeaponAssets::Matches(AKMViewmodel);
        const FVector SightRear = bSVCH ? Root.TransformPosition(SVCHWeaponAssets::RearSight) : Rear.GetLocation();
        const FVector SightFront = bSVCH ? Root.TransformPosition(SVCHWeaponAssets::FrontSight) : Front.GetLocation();
        const FVector Axis=(SightFront-SightRear).GetSafeNormal();
        // The source weapon is canted in the bind pose. Its authored sight frame,
        // not component/world Z, defines the rail normal for a rigid attachment.
        const FVector RailUp=bSVCH ? Root.TransformVectorNoScale(SVCHWeaponAssets::SightUp).GetSafeNormal() : Rear.GetRotation().RotateVector(FVector::UpVector);
        const FQuat Rotation=FRotationMatrix::MakeFromXZ(Axis,RailUp).ToQuat();
        // The 3.2 cm saddle drop belongs to the M4/QBZ marker height: their rear
        // sight marker sits above the rail. The ASH-12's markers are measured on
        // the rail crown itself, so its saddle goes straight on it.
        const float RailDrop=bSVCH?SVCHWeaponAssets::SightHeightAboveRailCM:bUseASH12?ASH12WeaponAssets::OpticRailDrop:3.2f;
        const float Along=bSVCH?SVCHWeaponAssets::OpticAlongCM:bUseASH12?ASH12WeaponAssets::OpticAlongCM(Variant):8.f;
        const FTransform Mount(Rotation,SightRear+Axis*Along-RailUp*RailDrop,FVector::OneVector);
        HolographicMount=bUseM16?M16Attachments::OpticMount():bUseQBZ191?QBZ191Attachments::OpticMount(Variant):Mount.GetRelativeTransform(Root);
        if(QBZ191Argent::On(AKMViewmodel))HolographicMount.AddToTranslation(FVector(0,0,Variant==TEXT("holographic")?-.000914:-.001234));
        else if(QBZ191Obsidian::On(AKMViewmodel))HolographicMount.AddToTranslation(FVector(0,0,-.00022));
        HolographicOptic->SetRelativeTransform(HolographicMount);
    }
    if(bHolographicOptic!=bHolographic || OpticVariant!=Variant)bSightCalibrated=false;
    bHolographicOptic=bHolographic;
    if(OpticVariant!=Variant)LPVOMagnification=1.f;
    OpticVariant=bHolographic?Variant:FString();
    UpdateFoldingSights(0.f);
    if(LPVO&&bHolographic&&!LPVORing){
        const FString RingMeshPath = LPVO1to6XAssets::RingPath();
        auto* RingMesh=LoadObject<UStaticMesh>(nullptr,*RingMeshPath);
        if(RingMesh){LPVORing=NewObject<UStaticMeshComponent>(this,TEXT("LPVOMagnificationRing"));LPVORing->SetStaticMesh(RingMesh);LPVORing->SetCollisionEnabled(ECollisionEnabled::NoCollision);LPVORing->SetCastShadow(false);LPVORing->bReceivesDecals=false;LPVORing->SetVisibleInRayTracing(false);LPVORing->SetAffectDistanceFieldLighting(false);LPVORing->SetAffectDynamicIndirectLighting(false);LPVORing->SetupAttachment(HolographicOptic);LPVORing->RegisterComponent();LPVORing->SetRelativeLocation(FVector(-7.1f,0,4.f));}
    }
    if(LPVORing){LPVORing->SetVisibility(LPVO&&bHolographic);LPVORing->SetRelativeRotation(FRotator(0,0,(LPVOMagnification-1.f)*24.f));}
    if(HolographicOptic)HolographicOptic->SetVisibility(bHolographic);
}
FVector AFPSGAMECharacter::HolographicAimPoint() const
{
    return HolographicOptic?HolographicOptic->GetComponentTransform().TransformPosition(OpticLocalAimPoint()):FVector::ZeroVector;
}
FVector AFPSGAMECharacter::OpticLocalAimPoint() const
{
    if(HasM24FactoryScope()&&HolographicOptic&&HolographicOptic->GetStaticMesh())
    {
        const UStaticMesh* OpticMesh=HolographicOptic->GetStaticMesh();
        const auto* Main=OpticMesh->FindSocket(TEXT("SightRear"));
        const auto* Upper=OpticMesh->FindSocket(TEXT("TopSightRear"));
        if(Main&&Upper)return FMath::Lerp(Main->RelativeLocation,Upper->RelativeLocation,GetM24UpperSightAlpha());
    }
    if ((OpticVariant == TEXT("panoramic_red_dot") || OpticVariant == TEXT("prism_scope_2x") || OpticVariant == TEXT("holographic") || OpticVariant == TEXT("lpvo_1_6x"))
        && HolographicOptic && HolographicOptic->GetStaticMesh())
        if (const auto* Center = HolographicOptic->GetStaticMesh()->FindSocket(TEXT("SightRear")))
            return Center->RelativeLocation;
    if ((IsM24Weapon()||M249WeaponAssets::Matches(AKMViewmodel)||HasThermalScope()||OpticVariant==KVScopeAssets::Id)&&HolographicOptic&&HolographicOptic->GetStaticMesh())
        if(const auto* Center=HolographicOptic->GetStaticMesh()->FindSocket(TEXT("SightRear")))return Center->RelativeLocation;
    if (IsPitViperWeapon() && HolographicOptic && HolographicOptic->GetStaticMesh())
        if (const auto* Center = HolographicOptic->GetStaticMesh()->FindSocket(TEXT("AimCenter")))
            return Center->RelativeLocation;
    if ((IsSaiga12KWeapon() || IsM870Weapon() || IsSuper90Weapon() || IsHK416Weapon() || IsRSH12Weapon() || OpticVariant == CommonHK416Parts::Optic) && HolographicOptic && HolographicOptic->GetStaticMesh())
        if (const auto* Center = HolographicOptic->GetStaticMesh()->FindSocket(TEXT("SightRear")))
            return Center->RelativeLocation;
    if ((bUseDanWesson715 || OpticVariant==PSO1AttachmentAssets::Variant) && HolographicOptic && HolographicOptic->GetStaticMesh())
        if (const auto* Center = HolographicOptic->GetStaticMesh()->FindSocket(TEXT("AimCenter")))
            return Center->RelativeLocation;
    if(bUseM1911)return OpticVariant==TEXT("panoramic_red_dot")
        ?FVector(2.125f,0,3.25f)*M1911WeaponAssets::PanoramicBodyScale
        :FVector(-.653782f,0,5.175324f)*M1911WeaponAssets::HolographicBodyScale;
    if(AKMSoviet::Matches(AKMViewmodel)&&OpticVariant==TEXT("holographic"))
    {
        if (!AKMRedRidge::RailExterior(AKMViewmodel)) return AKMAttachment::HoloPointCM;
        if (HolographicOptic && HolographicOptic->GetStaticMesh())
            if (const auto* Center=HolographicOptic->GetStaticMesh()->FindSocket(TEXT("SightRear")))
                return Center->RelativeLocation;
    }
    if(OpticVariant==TEXT("lpvo_1_6x"))return FVector(-12.15f,0,4.f);
    if(OpticVariant==TEXT("prism_scope_2x"))return FVector(-6.15f,0,4.f);
    return OpticVariant==TEXT("panoramic_red_dot")?FVector(2.125f,0,3.25f):FVector(-.653782f,0,5.175324f);
}
float AFPSGAMECharacter::EffectiveADSVerticalFOV() const
{
    // The M24's 6x image is now inside its captured lens. The surrounding
    // scene uses the same normal ADS framing as its upper 1x sight.
    if(UsesPhysicalScope())return ADSVerticalFieldOfView;
    return FMath::RadiansToDegrees(2.f*FMath::Atan(FMath::Tan(FMath::DegreesToRadians(ADSVerticalFieldOfView)*.5f)/GetDisplayedOpticMagnification()));
}
bool AFPSGAMECharacter::ValidateGunsmithSight(float& PixelError) const
{
    PixelError=MAX_flt;if(!HolographicOptic||!HolographicOptic->IsVisible())return false;
    const auto* PC=Cast<APlayerController>(GetController());if(!PC)return false;
    FVector2D Point;int32 W,H;PC->GetViewportSize(W,H);
    if(!PC->ProjectWorldLocationToScreen(HolographicAimPoint(),Point))return false;
    PixelError=FVector2D::Distance(Point,FVector2D(W*.5,H*.5));
    return PixelError<2.f;
}
bool AFPSGAMECharacter::ValidateHolographicShot() const
{
    if(GetScopePresentationAlpha()>.5f)return bHolographicOptic&&WeaponADSFactor>.98f&&FVector::DotProduct(ComputeShotDirection(),FirstPersonCamera->GetForwardVector())>.99999f;
    return bHolographicOptic&&WeaponADSFactor>.98f&&FVector::DotProduct(ComputeShotDirection(),(HolographicAimPoint()-FirstPersonCamera->GetComponentLocation()).GetSafeNormal())>.99999f;
}
bool AFPSGAMECharacter::MeasureHolographicOrientation(float& ScreenRollDegrees,float& RailErrorDegrees) const
{
    ScreenRollDegrees=RailErrorDegrees=180.f;
    if(!bHolographicOptic||!HolographicOptic)return false;
    const FVector OpticUp=HolographicOptic->GetUpVector();
    const FVector RailUp=AKMViewmodel->GetSocketTransform(AKMSoviet::Matches(AKMViewmodel)?TEXT("WPN_root"):TEXT("WPN_RearSight")).GetRotation().RotateVector(FVector::UpVector);
    RailErrorDegrees=FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(OpticUp,RailUp),-1.0,1.0)));
    const auto* PC=Cast<APlayerController>(GetController());if(!PC)return false;
    FVector2D Center,Top;
    if(!PC->ProjectWorldLocationToScreen(HolographicAimPoint(),Center)||!PC->ProjectWorldLocationToScreen(HolographicAimPoint()+OpticUp*2.f,Top))return false;
    const FVector2D Delta=Top-Center;
    ScreenRollDegrees=FMath::RadiansToDegrees(FMath::Atan2(Delta.X,-Delta.Y));
    return true;
}

void AFPSGAMECharacter::SetLPVOMagnification(float Value)
{
    if(OpticVariant!=TEXT("lpvo_1_6x"))return;
    LPVOMagnification=FMath::Clamp(Value,1.f,6.f);
    if(!IsAiming())DisplayedLPVOMagnification=LPVOMagnification;
    if(LPVORing)LPVORing->SetRelativeRotation(FRotator(0,0,(DisplayedLPVOMagnification-1.f)*24.f));
}
bool AFPSGAMECharacter::AdjustOpticMagnification(float Delta)
{
    if(Bow && Bow->IsEquipped())return Bow->AdjustScopeMagnification(Delta);
    if(HasM24FactoryScope()&&IsAiming())
    {
        if(!FMath::IsNearlyZero(Delta))LPVOMagnification=Delta>0.f?6.f:1.f;
        // Consume the wheel even at an endpoint, so it cannot also switch weapons.
        return true;
    }
    if(OpticVariant==KVScopeAssets::Id&&IsAiming())
    {
        // Reuse the selected optic value without rotating elevation/windage drums.
        LPVOMagnification=KVScopeAssets::StepMagnification(LPVOMagnification,Delta);
        return true;
    }
    if(HasThermalScope()&&IsAiming())
    {
        if(!FMath::IsNearlyZero(Delta))ThermalZoomIndex=uint8(FMath::Clamp(int32(ThermalZoomIndex)+(Delta>0?1:-1),0,2));
        if(LPVORing)LPVORing->SetRelativeRotation(FRotator(-70.f*ThermalZoomIndex,0,0));
        return true;
    }
    if(OpticVariant!=TEXT("lpvo_1_6x")||!IsAiming())return false;
    SetLPVOMagnification(LPVOMagnification+Delta);return true;
}

float AFPSGAMECharacter::GetScopePresentationAlpha() const
{
    // Peakwatch shares the owner-local lens capture. Other bow sights retain
    // their existing presentation; this alpha never hides the combat HUD.
    if(Bow && Bow->IsEquipped())return Bow->PhysicalScopeAlpha();
    const bool bMountedReload = BipodDeployment && BipodDeployment->KeepsMountDuringReload();
    if(!HasPhysicalScopeOptic()||!bInventoryWeaponReady||IsTraversing()||(!bMountedReload&&(IsM24Weapon()?IsWeaponBusyForAim():IsWeaponBusy())))return 0.f;
    const float ScopeWeight=HasM24FactoryScope()?FMath::SmoothStep(.35f,.90f,1.f-GetM24UpperSightAlpha()):1.f;
    const float ReloadScopeMask=bMountedReload?(1.f-BipodDeployment->MountedReloadFramingWeight()):1.f;
    return FMath::SmoothStep(.65f,.98f,CameraADSFactor)*ScopeWeight*ReloadScopeMask;
}

// Seconds since the last shot, or a large value so callers can treat it as
// "no recent shot". Presentation only - the firing path itself is untouched.
float AFPSGAMECharacter::GetLastShotAgeSeconds() const
{
    if(!GetWorld()||LastShotWorldTime<0.0)return 1.e6f;
    return static_cast<float>(FMath::Max(0.0,GetWorld()->GetTimeSeconds()-LastShotWorldTime));
}

// 0..1 deterministic per-shot variation (flash lean/elongation) without storing
// extra state: the shot clock already identifies a shot uniquely.
float AFPSGAMECharacter::GetLastShotSeed() const
{
    if(LastShotWorldTime<0.0)return 0.f;
    const double Value=FMath::Sin(LastShotWorldTime*12.9898)*43758.5453;
    return static_cast<float>(Value-FMath::FloorToDouble(Value));
}

void AFPSGAMECharacter::UpdateScopePresentation()
{
    UpdateScopeLensMaterial();
    UpdateThermalPresentation();
    // M24 renders into its original ocular glass. Its gun, hands and scope
    // remain physical, including their existing recoil and action motion.
    const bool bScopeHidesViewmodel=!UsesPhysicalScope()&&GetScopePresentationAlpha()>.5f;
    if(!bScopeHidesViewmodel&&ScopeHiddenParts.IsEmpty())return;
    const auto* Body=FindComponentByClass<UFPSPlayerBodyComponent>();
    const bool bThirdPerson=Body&&Body->IsThirdPersonViewEnabled();
    // Owner-only hiding preserves attachment visibility and other world views.
    if(bScopeHidesViewmodel){
        USkeletalMeshComponent* SightRig=IsLoneLeftHandRig()?DualPistols->Hand(1).Mesh.Get():AKMViewmodel.Get();
        TArray<USceneComponent*> Parts;SightRig->GetChildrenComponents(true,Parts);Parts.Add(SightRig);
        for(auto* Part:Parts)if(auto* Primitive=Cast<UPrimitiveComponent>(Part)){
            // Track a scope request even when third person already hides the part,
            // so switching back to first person cannot reveal it inside the scope.
            if(!Primitive->bOwnerNoSee||bThirdPerson)ScopeHiddenParts.AddUnique(Primitive);
            if(!Primitive->bOwnerNoSee)Primitive->SetOwnerNoSee(true);
        }
    }else{
        // Releasing the scope must not undo the third-person camera's hide request.
        for(const auto& Part:ScopeHiddenParts)
            if(Part.IsValid()&&Part->bOwnerNoSee!=bThirdPerson)Part->SetOwnerNoSee(bThirdPerson);
        ScopeHiddenParts.Reset();
    }
}
