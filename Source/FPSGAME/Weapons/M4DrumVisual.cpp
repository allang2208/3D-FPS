#include "HK416Attachments.h"
#include "PolymerMagazine.h"
#include "HK416WeaponAssets.h"
#include "../FPSGAMECharacter.h"
#include "A762Attachments.h"
#include "M16Attachments.h"
#include "A762WeaponAssets.h"
#include "AKMAttachmentVisual.h"
#include "QBZ191Attachments.h"
#include "ASH12WeaponAssets.h"
#include "ASH12Eclipse.h"
#include "SVDAttachments.h"
#include "SVCHMagazineAssets.h"
#include "M1911MagazineVisual.h"
#include "G18WeaponAssets.h"
#include "LMG201WeaponAssets.h"
#include "Super90TubeMagazineAssets.h"
#include "M870TubeMagazineAssets.h"
#include "M24Attachments.h"
#include "M249SideMagazine.h"
#include "M249WeaponAssets.h"
#include "PKMLowpolyWeaponAssets.h"
#include "M4EnergyAccelerator.h"
#include "Saiga12KMagazineAssets.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Camera/CameraComponent.h"

void AFPSGAMECharacter::UpdateGunsmithCapture(USceneCaptureComponent2D* Capture,bool bAim)
{
    if(!Capture)return;
    Capture->ShowOnlyComponents.Reset();Capture->ShowOnlyComponent(AKMViewmodel);
    TArray<USceneComponent*> CapturedChildren;AKMViewmodel->GetChildrenComponents(true,CapturedChildren);
    for(auto* Child:CapturedChildren)if(auto* Primitive=Cast<UPrimitiveComponent>(Child))
    {
        // Outfit followers and transient VFX meshes (e.g. EM-Rail barrel orbit arcs, BigBlind pulse)
        // share the weapon hierarchy, but are not static gun parts.
        bool bOutfit=false;
        bool bTransientFX=false;
        for(auto* Branch=Child;Branch&&Branch!=AKMViewmodel;Branch=Branch->GetAttachParent())
        {
            if(Branch->ComponentHasTag(TEXT("ModularOutfit"))){bOutfit=true;break;}
            if(Branch->ComponentHasTag(TEXT("WeaponTransientFX"))){bTransientFX=true;break;}
        }
        if(!bTransientFX&&(bAim||!bOutfit))Capture->ShowOnlyComponent(Primitive);
    }
    const auto CameraTransform=FirstPersonCamera->GetComponentTransform();
    Capture->SetWorldTransform(CameraTransform);
    if(!bAim)Capture->SetWorldLocation(CameraTransform.TransformPosition(FVector(-10,-20,-2)));
    Capture->FOVAngle=bAim?FirstPersonCamera->FieldOfView:65.f;
}
#include "Components/BoxComponent.h"
#include "Camera/CameraComponent.h"
#include "Engine/World.h"

void AFPSGAMECharacter::SetGunsmithInspection(bool bInspect)
{
    bGunsmithInspection=bInspect&&(bUsingM4Infima||AKMSoviet::Matches(AKMViewmodel)||A762WeaponAssets::Matches(AKMViewmodel)||LMG201WeaponAssets::Matches(AKMViewmodel));
    // Arm masking belongs to the studio copy. Changing the live sections here
    // also overrides the outfit component's ownership when leaving inspection.
}

bool AFPSGAMECharacter::HasLMG201ClothBox() const
{
    return LMG201WeaponAssets::Matches(AKMViewmodel)&&MagazineAttachmentId==LMG201WeaponAssets::ClothBoxId;
}

void AFPSGAMECharacter::SetGunsmithMagazineAttachment(const FString& Id)
{
    if(M249WeaponAssets::Matches(AKMViewmodel))
    {
        LargeDrum=M249SideMagazine::Configure(this,AKMViewmodel,LargeDrum,Id,bInventoryWeaponReady&&M249SideMagazine::Supports(Id));
        MagazineAttachmentId=LargeDrum?Id:FString();
        bDrumVisual=bDrumReleasedDuringReload=bDrumMagazineHidden=false;
        if(LargeDrum)DrumMount=LargeDrum->GetRelativeTransform();
        PKMLowpolyWeaponAssets::SetSections(AKMViewmodel,false,false,0.f,MagazineAmmo,!HasM249SideMagazine());
        return;
    }
    M249SideMagazine::RemovePort(this);
    if(IsM24Weapon())
    {
        const bool Extended=bInventoryWeaponReady&&Id==M24Attachments::ExtendedMagazine;
        LargeDrum=M24Attachments::Configure(this,AKMViewmodel,LargeDrum,Id,Extended);
        const bool Present=Extended&&LargeDrum&&LargeDrum->GetStaticMesh()
            &&LargeDrum->GetStaticMesh()->GetPathName().StartsWith(M24Attachments::MeshPath(Id));
        MagazineAttachmentId=Present?Id:FString();
        bDrumVisual=bDrumReleasedDuringReload=bDrumMagazineHidden=false;
        M24Attachments::FactoryMagazineSections(AKMViewmodel,!Present);
        if(LargeDrum){DrumMount=LargeDrum->GetRelativeTransform();LargeDrum->SetVisibility(Present&&AKMViewmodel->IsVisible());}
        return;
    }
    if (SVCHWeaponAssets::Matches(AKMViewmodel))
    {
        const bool Extended = Id == TEXT("ext_mag");
        LargeDrum = SVCHMagazineAssets::Configure(this, AKMViewmodel, LargeDrum, Extended, bInventoryWeaponReady);
        MagazineAttachmentId = Extended && bInventoryWeaponReady && SVCHMagazineAssets::IsFitted(LargeDrum) ? Id : FString();
        bDrumVisual = bDrumReleasedDuringReload = bDrumMagazineHidden = false;
        if (LargeDrum) DrumMount = LargeDrum->GetRelativeTransform();
        return;
    }
    if(IsSaiga12KWeapon())
    {
        const bool Drum=bInventoryWeaponReady&&Id==Saiga12KMagazineAssets::DrumPart;
        const bool Extended=bInventoryWeaponReady&&Id==Saiga12KMagazineAssets::Part;
        if(MagazineAttachmentId!=Id||!Drum)bDrumReleasedDuringReload=bDrumMagazineHidden=false;
        LargeDrum=Saiga12KMagazineAssets::Configure(this,AKMViewmodel,LargeDrum,
            Id,Drum||Extended);
        const bool Present=(Drum||Extended)&&LargeDrum&&LargeDrum->GetStaticMesh()&&LargeDrum->IsVisible();
        MagazineAttachmentId=Present?Id:FString();
        bDrumVisual=Drum&&Present;
        if(LargeDrum)DrumMount=LargeDrum->GetRelativeTransform();
        if(LargeDrum)LargeDrum->SetVisibility(Present&&(!Drum||!bDrumMagazineHidden));
        return;
    }
    if(IsM870Weapon())
    {
        LargeDrum=M870TubeMagazineAssets::Configure(this,AKMViewmodel,LargeDrum,
            bInventoryWeaponReady&&Id==M870TubeMagazineAssets::Part);
        MagazineAttachmentId=LargeDrum&&LargeDrum->IsVisible()?Id:FString();
        bDrumVisual=false;bDrumReleasedDuringReload=false;bDrumMagazineHidden=false;
        if(LargeDrum)DrumMount=LargeDrum->GetRelativeTransform();
        return;
    }
    if(IsSuper90Weapon())
    {
        LargeDrum=Super90TubeMagazineAssets::Configure(this,AKMViewmodel,LargeDrum,
            bInventoryWeaponReady&&Id==Super90TubeMagazineAssets::Part);
        MagazineAttachmentId=LargeDrum&&LargeDrum->IsVisible()?Id:FString();
        bDrumVisual=false;bDrumReleasedDuringReload=false;bDrumMagazineHidden=false;
        if(LargeDrum)DrumMount=LargeDrum->GetRelativeTransform();
        // The magazine and muzzle slots retain independent IDs and stats.
        // Refresh only the fitted exterior when this tube is installed/removed.
        SetGunsmithMuzzle(MuzzleVariant);
        return;
    }
    if (IsHK416Weapon())
    {
        const bool Drum=Id==TEXT("large_drum")&&bInventoryWeaponReady;
        const bool Ext=Id==TEXT("ext_mag")&&bInventoryWeaponReady;
        const FString NextId=(Drum||Ext)?Id:FString();
        if(MagazineAttachmentId!=NextId||!Drum)bDrumReleasedDuringReload=bDrumMagazineHidden=false;
        MagazineAttachmentId=NextId;
        LargeDrum=HK416Attachments::Configure(this,AKMViewmodel,LargeDrum,Id,Drum||Ext,TEXT("WPN_SOCKET_Magazine"));
        const bool Present=(Drum||Ext)&&LargeDrum&&LargeDrum->GetStaticMesh()&&LargeDrum->IsVisible();
        bDrumVisual=Drum&&Present;
        if(LargeDrum){DrumMount=LargeDrum->GetRelativeTransform();LargeDrum->SetVisibility(Present&&!bDrumMagazineHidden);}
        HK416Attachments::FactorySections(AKMViewmodel,TEXT("Magazine"),!Present);
        return;
    }
    const bool b201=LMG201WeaponAssets::Matches(AKMViewmodel);
    if((b201||bUseQBZ191)&&bInventoryWeaponReady&&PolymerMagazine::IsOption(Id))
    {
        UStaticMeshComponent* Display=LargeDrum.Get();
        if(PolymerMagazine::Attach(this,AKMViewmodel,Display,b201,Id==PolymerMagazine::Extended,MagazineAmmo))
        {
            LargeDrum=Display;
            DrumMount=Display->GetRelativeTransform();
            bDrumVisual=bDrumReleasedDuringReload=bDrumMagazineHidden=false;
            MagazineAttachmentId=Id;
            if(b201)
            {
                LMG201FeedVisibility=INDEX_NONE;
                LMG201WeaponAssets::SetMagazineSections(AKMViewmodel,LMG201FeedVisibility,false,false,false,0.f,0,true);
            }
            return;
        }
    }
    if(b201)
    {
        const bool Drum=Id==TEXT("large_drum")&&bInventoryWeaponReady;
        const FString NextId=Id==LMG201WeaponAssets::ClothBoxId||Drum?Id:FString();
        const bool Changed=MagazineAttachmentId!=NextId || (Drum&&(!LargeDrum||!LargeDrum->GetStaticMesh()
            ||!LargeDrum->GetStaticMesh()->GetPathName().StartsWith(LMG201WeaponAssets::DrumMeshPath)));
        // Ammo/profile refreshes may reapply the same option during a reload.
        // Retain the release latch so committing ammo cannot drop a second drum.
        if(Changed||!Drum)bDrumReleasedDuringReload=bDrumMagazineHidden=false;
        bDrumVisual=false;
        MagazineAttachmentId=NextId;
        if(Drum)
        {
            auto* Asset=LoadObject<UStaticMesh>(nullptr,LMG201WeaponAssets::DrumMeshPath);
            if(Asset)
            {
                if(!LargeDrum)
                {
                    LargeDrum=NewObject<UStaticMeshComponent>(this,TEXT("LMG201LargeDrum"));
                    LargeDrum->SetupAttachment(AKMViewmodel,TEXT("WPN_SOCKET_Magazine"));
                    LargeDrum->SetCollisionEnabled(ECollisionEnabled::NoCollision);LargeDrum->SetCastShadow(false);
                    LargeDrum->bReceivesDecals=false;LargeDrum->RegisterComponent();
                }
                else LargeDrum->AttachToComponent(AKMViewmodel,FAttachmentTransformRules::KeepRelativeTransform,TEXT("WPN_SOCKET_Magazine"));
                if(LargeDrum->GetStaticMesh()!=Asset)LargeDrum->EmptyOverrideMaterials();
                LargeDrum->SetStaticMesh(Asset);
                // The authoring source already contains the factory neck's
                // exact position in this magazine bone's reference frame.
                DrumMount=FTransform(FQuat::Identity,FVector::ZeroVector,FVector(.01f));
                LargeDrum->SetRelativeTransform(DrumMount);bDrumVisual=true;
            }
            else UE_LOG(LogTemp,Error,TEXT("LMG201_DRUM: missing mesh"));
        }
        if(LargeDrum)LargeDrum->SetVisibility(bDrumVisual&&!bDrumMagazineHidden);
        LMG201FeedVisibility=INDEX_NONE;
        LMG201WeaponAssets::SetMagazineSections(AKMViewmodel,LMG201FeedVisibility,HasLMG201ClothBox(),false,false,0.f,1,bDrumVisual);
        return;
    }
    bool bDrum=Id==TEXT("large_drum");
    const bool bEclipseLong=Id==ASH12Eclipse::LongMagazine && ASH12Eclipse::InstalledOn(AKMViewmodel);
    const bool bRoseCell=ASH12Eclipse::IsRoseMagazine(Id) && ASH12Eclipse::RoseOn(AKMViewmodel);
    bool bExtMag=Id==TEXT("ext_mag")||bEclipseLong||bRoseCell;
    const bool bEnergyBody=bUsingM4Infima && M4EnergyAccelerator::InstalledOn(AKMViewmodel);
    const bool bEnergyMag=bUsingM4Infima && (M4EnergyAccelerator::IsEnergyMagazineId(Id) || (bEnergyBody && (Id.IsEmpty() || Id==TEXT("false"))));
    const FString ResolvedEnergyMagId = Id==M4EnergyAccelerator::ExtMagazineId ? FString(M4EnergyAccelerator::ExtMagazineId) : FString(M4EnergyAccelerator::MagazineId);
    if (IsPistolWeapon())
    {
        const bool PistolMagazine=bExtMag||(IsG18Weapon()&&Id==G18WeaponAssets::Drum50Id);
        bDrumVisual = false;
        bDrumReleasedDuringReload = bDrumMagazineHidden = false;
        LargeDrum = M1911MagazineVisual::Configure(this, AKMViewmodel, LargeDrum,
            bUseM1911 && PistolMagazine && bInventoryWeaponReady,Id);
        MagazineAttachmentId = bUseM1911 && PistolMagazine && LargeDrum && LargeDrum->IsVisible() ? Id : FString();
        if (LargeDrum) DrumMount = LargeDrum->GetRelativeTransform();
        return;
    }
    const bool A762=A762WeaponAssets::Matches(AKMViewmodel);
    const bool bSVD=SVDWeaponAssets::Matches(AKMViewmodel);
    if(bSVD)bDrum=false;
    const bool bRifle=bUsingM4Infima||AKMSoviet::Matches(AKMViewmodel)||bUseQBZ191||A762||bSVD||bEclipseLong||bRoseCell;
    MagazineAttachmentId=(bDrum||bExtMag||bEnergyMag)&&bRifle&&bInventoryWeaponReady?(bEnergyMag?ResolvedEnergyMagId:Id):FString();
    // Preserve the historical drum gating exactly; the universal extended
    // magazine uses each rifle's own factory-derived mesh.
    bDrum=bDrum&&!bEnergyBody&&(bUsingM4Infima||AKMSoviet::Matches(AKMViewmodel)||A762)&&bInventoryWeaponReady;
    bExtMag=MagazineAttachmentId==TEXT("ext_mag")||MagazineAttachmentId==ASH12Eclipse::LongMagazine||ASH12Eclipse::IsRoseMagazine(MagazineAttachmentId)||M4EnergyAccelerator::IsEnergyMagazineId(MagazineAttachmentId);
    auto* WeaponMesh=AKMViewmodel->GetSkeletalMeshAsset();if(!WeaponMesh)return;
    if(A762&&(bDrum||bExtMag)){
        LargeDrum=A762Attachments::Configure(this,AKMViewmodel,LargeDrum,bDrum?TEXT("drum"):TEXT("ext_mag"),true,TEXT("WPN_SOCKET_Magazine"));
        DrumMount=FTransform(FQuat::Identity,FVector::ZeroVector,FVector(.01f));
    }
    if(bUseQBZ191&&bDrum){
        LargeDrum=QBZ191Attachments::ConfigureFitted(this,AKMViewmodel,LargeDrum,TEXT("drum"),true,TEXT("WPN_SOCKET_Magazine"));
        DrumMount=FTransform(FQuat::Identity,FVector::ZeroVector,FVector(.01f));
    }
    if(AKMSoviet::Matches(AKMViewmodel)&&bDrum){
        LargeDrum=AKMAttachment::Configure(this,AKMViewmodel,LargeDrum,TEXT("drum"),true,TEXT("WPN_SOCKET_Magazine"));
        DrumMount=FTransform(FQuat::Identity,FVector::ZeroVector,FVector(.01f));
    }
    // AKM already configured its own socket-space drum above. Do not replace
    // that mesh/contact frame with the M4's mesh-space drum afterward.
    if(bDrum&&!A762&&!bUseQBZ191&&!AKMSoviet::Matches(AKMViewmodel))
    {
        auto* Asset=LoadObject<UStaticMesh>(nullptr,bUseM16?*M16Attachments::MeshPath(TEXT("large_drum")):TEXT("/Game/Weapons/AttachmentFinish20260913/M4/Meshes/SM_M4_LargeDrum"));
        if(!Asset){UE_LOG(LogTemp,Error,TEXT("M4_DRUM: missing mesh"));return;}
        // Always re-apply the drum mesh: the shared component may still hold
        // the extended-magazine mesh after switching options in one session.
        if(!LargeDrum)
        {
            LargeDrum=NewObject<UStaticMeshComponent>(this,TEXT("M4LargeDrum"));
            LargeDrum->SetCollisionEnabled(ECollisionEnabled::NoCollision);LargeDrum->SetCastShadow(false);LargeDrum->bReceivesDecals=false;
            LargeDrum->SetupAttachment(AKMViewmodel,TEXT("WPN_SOCKET_Magazine"));LargeDrum->RegisterComponent();
        }
        if(LargeDrum->GetStaticMesh()!=Asset)LargeDrum->EmptyOverrideMaterials();
        LargeDrum->SetStaticMesh(Asset);
        const auto& Ref=WeaponMesh->GetRefSkeleton();FTransform Bone=FTransform::Identity;
        for(int32 I=Ref.FindBoneIndex(TEXT("WPN_SOCKET_Magazine"));I!=INDEX_NONE;I=Ref.GetParentIndex(I))Bone=Bone*Ref.GetRefBonePose()[I];
        DrumMount=FTransform::Identity.GetRelativeTransform(Bone);LargeDrum->SetRelativeTransform(DrumMount);
    }
    if(bExtMag&&!A762)
    {
        // Each rifle takes its own factory magazine shape, so each gets its own
        // asset: QBZ-191 polymer, M4 PMAG (or Energy Accel Mag / ExtMag), AKM stamped steel.
        const bool bIsEnergyMag=M4EnergyAccelerator::IsEnergyMagazineId(MagazineAttachmentId);
        auto* Asset=LoadObject<UStaticMesh>(nullptr,bIsEnergyMag?M4EnergyAccelerator::ResolveMagazineMeshPath(MagazineAttachmentId):bSVD?*SVDAttachments::MeshPath(TEXT("ext_mag")):bUseM16?*M16Attachments::MeshPath(TEXT("ext_mag")):bUseASH12
            ?(bRoseCell?(Id==ASH12Eclipse::RoseLong?ASH12Eclipse::RoseLongPath:ASH12Eclipse::RoseStandardPath):
              bEclipseLong?ASH12Eclipse::LongMesh:ASH12WeaponAssets::ExtendedMagazineMeshPath)
            :bUseQBZ191
            ?TEXT("/Game/Weapons/ExtMagRemodel20260919/SM_ExtMag_QBZ40_Remodel.SM_ExtMag_QBZ40_Remodel")
            :AKMSoviet::Matches(AKMViewmodel)
                ?TEXT("/Game/Weapons/ExtMagContinuity20260919/SM_ExtMag_AKM40_Continuous.SM_ExtMag_AKM40_Continuous")
                :TEXT("/Game/Weapons/M4GridUnified20260919/SM_M4_ExtMag40_Grid.SM_M4_ExtMag40_Grid"));
        if(!Asset){UE_LOG(LogTemp,Error,TEXT("EXT_MAG: missing mesh"));return;}
        if(!LargeDrum)
        {
            LargeDrum=NewObject<UStaticMeshComponent>(this,TEXT("GunsmithExtMag"));
            LargeDrum->SetCollisionEnabled(ECollisionEnabled::NoCollision);LargeDrum->SetCastShadow(false);LargeDrum->bReceivesDecals=false;
            LargeDrum->SetupAttachment(AKMViewmodel,TEXT("WPN_SOCKET_Magazine"));LargeDrum->RegisterComponent();
        }
        if(LargeDrum->GetStaticMesh()!=Asset)LargeDrum->EmptyOverrideMaterials();
        LargeDrum->SetStaticMesh(Asset);
        // ExtMagPattern20260919 preserves each factory magazine's mesh-space
        // upper shell and feed section, extending only the lower body. The
        // factory magazine is skinned 100% to WPN_SOCKET_Magazine, so retain
        // its bind-chain inverse for the replacement throughout the reload.
        // Use the drum's own accumulation verbatim: it is the only seat formula
        // in this file that has been verified in game. A parent-first product of
        // the same ref poses (the "textbook" socket transform) reads differently
        // here and buried the magazine inside the receiver instead of the well,
        // so both are logged for comparison.
        const auto& Ref=WeaponMesh->GetRefSkeleton();
        TArray<int32> MagChain;
        FTransform Bone=FTransform::Identity;
        for(int32 I=Ref.FindBoneIndex(TEXT("WPN_SOCKET_Magazine"));I!=INDEX_NONE;I=Ref.GetParentIndex(I)){MagChain.Add(I);Bone=Bone*Ref.GetRefBonePose()[I];}
        FTransform ParentFirst=FTransform::Identity;
        for(int32 K=MagChain.Num()-1;K>=0;--K)ParentFirst=ParentFirst*Ref.GetRefBonePose()[MagChain[K]];
        // All three magazines are authored in their own rifle's mesh frame: each
        // part is that rifle's factory magazine lengthened in place, so the
        // accepted mounting (the socket chain inverse, the same one the accepted
        // large drum uses) seats the magazine exactly where the factory magazine
        // sits and lets it ride the same bone through the reload. The AKM used to
        // be authored in the socket frame instead, which put it about 35 cm
        // outside the well in game (logged as frame=socket in that round).
        if(bRoseCell || bEclipseLong)
        {
            LargeDrum->AttachToComponent(AKMViewmodel,FAttachmentTransformRules::KeepRelativeTransform,TEXT("WPN_SOCKET_Magazine"));
            LargeDrum->SetFirstPersonPrimitiveType(AKMViewmodel->FirstPersonPrimitiveType);
            LargeDrum->SetOnlyOwnerSee(AKMViewmodel->bOnlyOwnerSee);
            LargeDrum->SetOwnerNoSee(AKMViewmodel->bOwnerNoSee);
        }
        LargeDrum->SetRelativeTransform(FTransform::Identity.GetRelativeTransform(Bone));
        const FBoxSphereBounds SeatBounds=Asset->GetBounds().TransformBy(LargeDrum->GetComponentTransform());
        UE_LOG(LogTemp,Display,TEXT("EXT_MAG: attached id=%s mesh=%s frame=%s rel_loc=%s rel_scale=%s bind_scale=%s seat_t=%s parentfirst_t=%s world_loc=%s world_extent=%s parent=%s parent_loc=%s weapon_loc=%s socket_ok=%d skel=%s"),
            *MagazineAttachmentId,*Asset->GetName(),TEXT("weapon"),
            *LargeDrum->GetRelativeLocation().ToString(),*LargeDrum->GetRelativeScale3D().ToString(),
            *Bone.GetScale3D().ToString(),*Bone.GetLocation().ToString(),*ParentFirst.GetLocation().ToString(),
            *LargeDrum->GetComponentLocation().ToString(),*SeatBounds.BoxExtent.ToString(),
            LargeDrum->GetAttachParent()?*LargeDrum->GetAttachParent()->GetName():TEXT("none"),
            LargeDrum->GetAttachParent()?*LargeDrum->GetAttachParent()->GetComponentLocation().ToString():TEXT("-"),
            *AKMViewmodel->GetComponentLocation().ToString(),
            AKMViewmodel->DoesSocketExist(TEXT("WPN_SOCKET_Magazine"))?1:0,
            WeaponMesh?*WeaponMesh->GetName():TEXT("none"));
        DrumMount=LargeDrum->GetRelativeTransform();
    }
    bDrumVisual=bDrum;if(LargeDrum){LargeDrum->SetVisibility(bDrum||bExtMag);if(AKMSoviet::Matches(AKMViewmodel)&&!(bDrum||bExtMag))LargeDrum->SetStaticMesh(nullptr);}
    // Hide the complete original magazine, preserving the receiver and all skin weights.
    if(const auto* Render=WeaponMesh->GetResourceForRendering())
        for(int32 L=0;L<Render->LODRenderData.Num();++L)
            for(int32 S=0;S<Render->LODRenderData[L].RenderSections.Num();++S)
            {
                const int32 M=Render->LODRenderData[L].RenderSections[S].MaterialIndex;
                // SVD's factory interior and rolled floorplate share this
                // separately named slot; remove the entire factory assembly.
                if(WeaponMesh->GetMaterials().IsValidIndex(M)&&(bUseM16?WeaponMesh->GetMaterials()[M].MaterialSlotName==TEXT("M_M16_Magazine"):WeaponMesh->GetMaterials()[M].MaterialSlotName.ToString().Contains(TEXT("Magazine"))||(bSVD&&WeaponMesh->GetMaterials()[M].MaterialSlotName==TEXT("SVD_InterfaceSteel"))))
                    AKMViewmodel->ShowMaterialSection(M,S,!(bDrum||bExtMag) ||
                        (bEclipseLong && WeaponMesh->GetMaterials()[M].MaterialSlotName==TEXT("M_ASH12_Magazine_Base")),L);
            }
}
bool AFPSGAMECharacter::ValidateDrumAttachment() const
{
    if(!bDrumVisual||!LargeDrum||LargeDrum->IsVisible()==bDrumMagazineHidden)return false;
    const auto Expected=DrumMount*AKMViewmodel->GetSocketTransform(TEXT("WPN_SOCKET_Magazine"));
    if(!LargeDrum->GetComponentScale().Equals(Expected.GetScale3D(),.002f)||!LargeDrum->GetComponentScale().Equals(FVector::OneVector,.005f))return false;
    if(!LargeDrum->GetComponentLocation().Equals(Expected.GetLocation(),.02f)||LargeDrum->GetComponentQuat().AngularDistance(Expected.GetRotation())>.002f)return false;
    const auto* WeaponMesh=AKMViewmodel->GetSkeletalMeshAsset();bool Found=false;
    for(int32 M=0;M<WeaponMesh->GetMaterials().Num();++M)
        if(WeaponMesh->GetMaterials()[M].MaterialSlotName.ToString().Contains(TEXT("Magazine")))
        {Found=true;if(!AKMViewmodel->IsMaterialSectionShown(M,0))continue;return false;}
    return Found;
}

void AFPSGAMECharacter::UpdateDrumDropVisual()
{
    if(!LargeDrum)return;
    if(PolymerMagazine::IsOption(MagazineAttachmentId))
    {
        const bool Visible=bInventoryWeaponReady&&AKMViewmodel&&AKMViewmodel->IsVisible()&&!AKMViewmodel->bHiddenInGame;
        if(LargeDrum->IsVisible()!=Visible)LargeDrum->SetVisibility(Visible);
        PolymerMagazine::Show(LargeDrum,MagazineAmmo);
        return;
    }
    if(HasM249SideMagazine())
    {
        const float Source=IsReloading()?ReloadSourceTime(WeaponStateElapsed):0.f;
        const bool Parked=IsReloading()&&Source>=M249SideMagazine::HiddenBegin&&Source<M249SideMagazine::HiddenEnd;
        LargeDrum->SetVisibility(bInventoryWeaponReady&&AKMViewmodel->IsVisible()&&!Parked);
        bDrumReleasedDuringReload=bDrumMagazineHidden=false;
        return;
    }
    if(IsM24Weapon())
    {
        bDrumReleasedDuringReload=bDrumMagazineHidden=false;
        LargeDrum->SetVisibility(bInventoryWeaponReady&&AKMViewmodel->IsVisible()&&MagazineAttachmentId==M24Attachments::ExtendedMagazine);
        return;
    }
    // The lone pistol's magazine belongs to its left rig. The retained main
    // attachment must not be re-enabled by the generic ext_mag branch below.
    if(IsLoneOffhandPistol())
    {
        LargeDrum->SetVisibility(false);
        bDrumReleasedDuringReload=bDrumMagazineHidden=false;
        return;
    }
    if (SVCHWeaponAssets::Matches(AKMViewmodel))
    {
        // Standard and extended shells both ride the accepted magazine-bone
        // reload. The empty attachment ID must not hide the standard shell.
        bDrumReleasedDuringReload = bDrumMagazineHidden = false;
        LargeDrum->SetVisibility(bInventoryWeaponReady && AKMViewmodel->IsVisible() && SVCHMagazineAssets::IsFitted(LargeDrum));
        return;
    }
    if(IsSaiga12KWeapon()&&MagazineAttachmentId==Saiga12KMagazineAssets::Part)
    {
        bDrumReleasedDuringReload=false;bDrumMagazineHidden=false;
        LargeDrum->SetVisibility(bInventoryWeaponReady);return;
    }
    if((IsSuper90Weapon()&&MagazineAttachmentId==Super90TubeMagazineAssets::Part)
        ||(IsM870Weapon()&&MagazineAttachmentId==M870TubeMagazineAssets::Part))
    {
        bDrumReleasedDuringReload=false;bDrumMagazineHidden=false;
        LargeDrum->SetVisibility(bInventoryWeaponReady);return;
    }
    if(MagazineAttachmentId==TEXT("ext_mag")||MagazineAttachmentId==ASH12Eclipse::LongMagazine||ASH12Eclipse::IsRoseMagazine(MagazineAttachmentId)||M4EnergyAccelerator::IsEnergyMagazineId(MagazineAttachmentId)||MagazineAttachmentId==G18WeaponAssets::Drum50Id)
    {
        // The universal magazine is socket-bound and rides the authored
        // reload path; no drum drop choreography.
        bDrumReleasedDuringReload=false;bDrumMagazineHidden=false;
        LargeDrum->SetVisibility(true);return;
    }
    if(!bDrumInstalled||!IsReloading())
    {
        bDrumReleasedDuringReload=false;bDrumMagazineHidden=false;
        LargeDrum->SetVisibility(bDrumVisual);return;
    }
    const float Frame=ReloadSourceTime(WeaponStateElapsed)*60.0f;
    // AKM skips the hand-pull: release from the seated socket at source frame
    // 36 / 120 Hz, while the left hand travels outside the drum to its pickup.
    const bool NativeFreeDrop=AKMSoviet::Matches(AKMViewmodel)||IsSaiga12KWeapon()||A762WeaponAssets::Matches(AKMViewmodel)||LMG201WeaponAssets::Matches(AKMViewmodel);
    const float Release=bUseQBZ191?36.f:NativeFreeDrop?18.f:(bPendingEmptyReload?14.0f:18.0f);
    const float Pickup=bUseQBZ191?49.f:NativeFreeDrop?56.f:(bPendingEmptyReload?31.0f:36.0f);
    if(Frame>=Release&&!bDrumReleasedDuringReload)
    {
        bDrumReleasedDuringReload=true;
        FActorSpawnParameters Params;Params.Owner=this;Params.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        const FVector Center=LargeDrum->Bounds.Origin;
        if(auto* Dropped=GetWorld()->SpawnActor<AActor>(AActor::StaticClass(),Center,FRotator::ZeroRotator,Params))
        {
            auto* Body=NewObject<UBoxComponent>(Dropped,TEXT("DrumDropBody"));Dropped->SetRootComponent(Body);Body->SetBoxExtent(LargeDrum->GetStaticMesh()->GetBounds().BoxExtent*LargeDrum->GetComponentScale().GetAbs());
            Body->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);Body->SetCollisionObjectType(ECC_PhysicsBody);Body->SetCollisionResponseToAllChannels(ECR_Ignore);Body->SetCollisionResponseToChannel(ECC_WorldStatic,ECR_Block);Body->RegisterComponent();Body->SetWorldLocationAndRotation(Center,LargeDrum->GetComponentQuat());
            auto* Visual=NewObject<UStaticMeshComponent>(Dropped,TEXT("DroppedDrumMesh"));Visual->SetStaticMesh(LargeDrum->GetStaticMesh());Visual->SetCollisionEnabled(ECollisionEnabled::NoCollision);Visual->SetCastShadow(true);Visual->SetupAttachment(Body);Visual->RegisterComponent();Visual->SetWorldTransform(LargeDrum->GetComponentTransform());
            Body->SetSimulatePhysics(true);Body->SetMassOverrideInKg(NAME_None,2.5f,true);
            const bool bAKMDrum=NativeFreeDrop;
            Body->SetPhysicsLinearVelocity(bAKMDrum?GetVelocity()+FVector(0,0,-20.f):
                GetVelocity()+FirstPersonCamera->GetRightVector()*-180.f+FirstPersonCamera->GetForwardVector()*65.f+FVector(0,0,-110.f));
            Body->SetPhysicsAngularVelocityInDegrees(bAKMDrum?FirstPersonCamera->GetRightVector()*12.f:
                FirstPersonCamera->GetForwardVector()*140.0f+FirstPersonCamera->GetRightVector()*60.0f);Dropped->SetLifeSpan(8);
            LastDroppedDrum=Dropped;LastDrumDropStart=Center;
            ++DrumDropCount;UE_LOG(LogTemp,Display,TEXT("DRUM_DROP: released frame=%.2f count=%d"),Frame,DrumDropCount);
        }
    }
    bDrumMagazineHidden=bDrumReleasedDuringReload&&Frame<Pickup;
    LargeDrum->SetVisibility(bDrumVisual&&!bDrumMagazineHidden);
}
