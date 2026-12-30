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
#include "AKMBoxTracks.inl"
#include "M4A1MW19Assets.h"
#include "AKMMW19Assets.h"
#include "LMG201MW19Assets.h"
#include "Saiga12KMagazineAssets.h"
#include "Saiga12KAttachments.h"
#include "Saiga12KWeaponAssets.h"
#include "WeaponMagazineDrop.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "Animation/AnimSequence.h"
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
    if(KnockoutDrum)KnockoutDrum->SetVisibility(false);
    // Keep M4A1 / HK416 / QBZ-191 30-rd vs 40-rd extended reload clips synced on hot-swap & replication.
    if (M4A1MW19Assets::SupportsDefinition(ActiveInventoryWeaponDefinition) && UsesMW19RifleMotion())
    {
        const bool bExtReloadClip = M4A1MW19Assets::IsExtendedBoxMagazineId(Id);
        if (UAnimSequence* R = LoadObject<UAnimSequence>(nullptr, *M4A1MW19Assets::AnimationPath(ActiveInventoryWeaponDefinition, TEXT("reload"), bExtReloadClip)))
            ReloadAnimation = R;
        if (UAnimSequence* RE = LoadObject<UAnimSequence>(nullptr, *M4A1MW19Assets::AnimationPath(ActiveInventoryWeaponDefinition, TEXT("reload_empty"), bExtReloadClip)))
            ReloadEmptyAnimation = RE;
    }
    if(M249WeaponAssets::Matches(AKMViewmodel))
    {
        LargeDrum=M249SideMagazine::Configure(this,AKMViewmodel,LargeDrum,Id,bInventoryWeaponReady&&M249SideMagazine::Supports(Id));
        MagazineAttachmentId=LargeDrum?Id:FString();
        bDrumVisual=bDrumReleasedDuringReload=bDrumMagazineHidden=false;
        if(LargeDrum)DrumMount=LargeDrum->GetRelativeTransform();
        PKMLowpolyWeaponAssets::SetSections(AKMViewmodel,IsReloading(),bPendingEmptyReload,
            IsReloading()?ReloadSourceTime(WeaponStateElapsed):0.f,MagazineAmmo,!HasM249SideMagazine());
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
                    LargeDrum->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                    LargeDrum->SetCastShadow(false);
                    LargeDrum->bReceivesDecals=false;
                    LargeDrum->SetCanEverAffectNavigation(false);
                    LargeDrum->bVisibleInRayTracing=false;
                    LargeDrum->bAffectDistanceFieldLighting=false;
                    LargeDrum->bAffectDynamicIndirectLighting=false;
                    LargeDrum->RegisterComponent();
                }
                else LargeDrum->AttachToComponent(AKMViewmodel,FAttachmentTransformRules::KeepRelativeTransform,TEXT("WPN_SOCKET_Magazine"));
                if(LargeDrum->GetStaticMesh()!=Asset)LargeDrum->EmptyOverrideMaterials();
                LargeDrum->SetStaticMesh(Asset);
                // The authoring source already contains the factory neck's
                // exact position in this magazine bone's reference frame.
                DrumMount=FTransform(FQuat::Identity,FVector::ZeroVector,FVector(.01f));
                LargeDrum->SetRelativeTransform(DrumMount);
                LargeDrum->SetFirstPersonPrimitiveType(AKMViewmodel->FirstPersonPrimitiveType);
                LargeDrum->SetOnlyOwnerSee(AKMViewmodel->bOnlyOwnerSee);
                LargeDrum->SetOwnerNoSee(AKMViewmodel->bOwnerNoSee);
                LargeDrum->SetBoundsScale(5.0f);
                bDrumVisual=true;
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
            LargeDrum->SetVisibleInRayTracing(false);LargeDrum->SetAffectDistanceFieldLighting(false);LargeDrum->SetAffectDynamicIndirectLighting(false);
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
    if (bExtMag && LargeDrum && AKMMW19Assets::SupportsDefinition(ActiveInventoryWeaponDefinition))
    {
        if (LargeDrum->GetAttachParent()!=AKMViewmodel || LargeDrum->GetAttachSocketName()!=TEXT("WPN_SOCKET_Magazine"))
            LargeDrum->AttachToComponent(AKMViewmodel,FAttachmentTransformRules::KeepRelativeTransform,TEXT("WPN_SOCKET_Magazine"));
        LargeDrum->SetFirstPersonPrimitiveType(AKMViewmodel->FirstPersonPrimitiveType);
        LargeDrum->SetOnlyOwnerSee(AKMViewmodel->bOnlyOwnerSee);
        LargeDrum->SetOwnerNoSee(AKMViewmodel->bOwnerNoSee);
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

void AFPSGAMECharacter::SpawnDroppedMagazineFromComponent(
    UStaticMesh* InMagMesh,
    const FTransform& VisualWorldTransform,
    const UMeshComponent* MaterialSource,
    bool bCopyBySlotName,
    float MassKg,
    const FVector& CameraLinearVel,
    const FVector& CameraAngularDeg)
{
    if (GetNetMode() == NM_DedicatedServer || !IsLocallyControlled() || !InMagMesh || !FirstPersonCamera)
    {
        return;
    }
    FTransform SpawnXform = VisualWorldTransform;
    const FVector CamLoc = FirstPersonCamera->GetComponentLocation();
    const FVector CamF = FirstPersonCamera->GetForwardVector();
    const FVector CamR = FirstPersonCamera->GetRightVector();
    const FVector CamU = FirstPersonCamera->GetUpVector();
    // Guard against rare frame hitches where a reload clip already snapped the mag bone offscreen/underground
    if (FVector::DistSquared(SpawnXform.GetLocation(), CamLoc) > FMath::Square(85.f))
    {
        SpawnXform.SetLocation(CamLoc + CamF * 34.f + CamR * -8.f + CamU * -24.f);
    }
    const FVector WorldLin = GetVelocity() + CamF * CameraLinearVel.X + CamR * CameraLinearVel.Y + CamU * CameraLinearVel.Z;
    const FVector WorldAng = CamF * CameraAngularDeg.X + CamR * CameraAngularDeg.Y + CamU * CameraAngularDeg.Z;
    WeaponMagazineDrop::SpawnPhysicalMagazine(
        GetWorld(), this, DroppedMagazines, InMagMesh, SpawnXform, MaterialSource, bCopyBySlotName, MassKg, WorldLin, WorldAng);
}

void AFPSGAMECharacter::UpdateUniversalMagazineDrop()
{
    // IsReloading() also reports either independent hand. Never sample the
    // dormant single-gun clock while the dual component owns both releases.
    if (HasOffhandPistol() || !IsReloading() || bReloadCycleOnly || !bInventoryWeaponReady || IsLoneOffhandPistol())
    {
        bMagazineDroppedThisReload = false;
        return;
    }
    if (GetNetMode() == NM_DedicatedServer || !IsLocallyControlled() || !AKMViewmodel || !FirstPersonCamera || bMagazineDroppedThisReload)
    {
        return;
    }
    // These two-hand clips retain the outgoing magazine. This matches the
    // world presentation even if the player changes camera mid-reload.
    if (IsPitViperWeapon() || (IsDesertEagleWeapon() && !bPendingEmptyReload))return;
    // Single/dual 3rd-person pistol drops are owned by FPSPlayerBodyPistolMagazine; prevent duplicate in 3P view.
    if (IsPistolWeapon())
    {
        if (const auto* Body = FindComponentByClass<UFPSPlayerBodyComponent>(); Body && Body->IsThirdPersonViewEnabled())
        {
            return;
        }
    }
    // All 8 R5 large-drum weapons (LMG201, AKM, A762, Saiga-12K, M4A1, HK416, QBZ-191, M16A2):
    //   - Empty drum reload drops knocked-out spent drum at f44 in UpdateDrumDropVisual() with KnockoutDrum on hand_l.
    //   - Tactical drum reload retains LargeDrum in hand and drops its residual drum offscreen here at f56!
    const bool bR5TacticalDrum = bDrumVisual && !bPendingEmptyReload && (UsesMW19AKMMotion()
        || LMG201MW19Assets::SupportsDefinition(ActiveInventoryWeaponDefinition) || UsesM16Motion()
        || M4A1MW19Assets::SupportsDefinition(ActiveInventoryWeaponDefinition));
    if (bDrumVisual && !bR5TacticalDrum)
    {
        return;
    }

    const float ClipLen = ActiveActionAnimation ? ActiveActionAnimation->GetPlayLength() : 0.f;
    const auto Prof = WeaponMagazineDrop::ResolveProfile(
        ActiveInventoryWeaponDefinition,
        MagazineAttachmentId,
        bPendingEmptyReload,
        bDrumVisual,
        HasLMG201ClothBox(),
        HasM249SideMagazine(),
        UsesMW19RifleMotion(),
        UsesMW19AKMMotion(),
        ClipLen,
        false,
        0);
    if (!Prof.bSupported)
    {
        return;
    }

    const float SourceTime = ReloadSourceTime(WeaponStateElapsed);
    if (SourceTime < Prof.ReleaseSourceSeconds)
    {
        return;
    }

    bMagazineDroppedThisReload = true;

    UStaticMesh* DropMesh = nullptr;
    FTransform VisualXform = FTransform::Identity;
    const UMeshComponent* MaterialSource = nullptr;
    bool bCopyBySlotName = false;

    const bool bUseAttachedLargeDrum = LargeDrum && LargeDrum->GetStaticMesh() && !HasLMG201ClothBox()
        && (bR5TacticalDrum
            || HasM249SideMagazine()
            || (SVCHWeaponAssets::Matches(AKMViewmodel) && SVCHMagazineAssets::IsFitted(LargeDrum))
            || (!MagazineAttachmentId.IsEmpty() && LargeDrum->IsVisible()));

    if (bUseAttachedLargeDrum)
    {
        DropMesh = LargeDrum->GetStaticMesh();
        VisualXform = LargeDrum->GetComponentTransform();
        MaterialSource = LargeDrum;
        bCopyBySlotName = false;
    }
    else
    {
        const TCHAR* FactoryPath = WeaponMagazineDrop::FactoryDropMeshPath(ActiveInventoryWeaponDefinition, HasLMG201ClothBox());
        DropMesh = FactoryPath ? LoadObject<UStaticMesh>(nullptr, FactoryPath) : nullptr;
        if (DropMesh)
        {
            const FName MagBone = WeaponMagazineDrop::FactoryDropBoneName(ActiveInventoryWeaponDefinition, HasLMG201ClothBox());
            const FTransform BoneWorld = AKMViewmodel->GetSocketTransform(MagBone, RTS_World);
            VisualXform = FTransform(BoneWorld.GetRotation(), BoneWorld.GetLocation(), FVector::OneVector);
            MaterialSource = AKMViewmodel;
            bCopyBySlotName = true;
        }
    }

    if (DropMesh)
    {
        SpawnDroppedMagazineFromComponent(
            DropMesh, VisualXform, MaterialSource, bCopyBySlotName,
            Prof.MassKg, Prof.CameraLinearVel, Prof.CameraAngularDeg);
    }
}

namespace RifleMagazineHandoff
{
    // Photo07 carries one fixed palm-space grip per box. The empty and
    // tactical tracks meet it at different times but share the pickup pose.
    static FTransform SaigaMagazineMount(bool bExtended)
    {
        return bExtended ? FTransform(FQuat(0.5843590985,0.6450327947,0.2396454247,0.4301478911),FVector(0.1112308172,-0.0577429202,-0.0137822680),FVector(.01))
                         : FTransform(FQuat(0.5748621886,0.6515437386,0.2410560948,0.4323380391),FVector(0.1037999040,-0.0541858173,-0.0045947471),FVector(.01));
    }

    // UpdateActionPose advances the evaluator clock before the skeletal mesh
    // refreshes its sockets. Sample the clip directly, even if the render tick
    // crossed both the release and the off-screen parking frame.
    static bool Sample(const UAnimSequence& Clip, const USkeletalMeshComponent& Weapon,
        const FTransform& Mount, const UStaticMesh& Magazine, float Release, float SourceNow,
        float RuntimeLength, FTransform& Visual, FVector& Velocity, FVector& Spin, bool bImpact=false)
    {
        const USkeletalMesh* Mesh=Weapon.GetSkeletalMeshAsset();
        const USkeleton* Skel=Clip.GetSkeleton();
        if (!Mesh || !Skel || Skel!=Mesh->GetSkeleton()) return false;
        const FReferenceSkeleton& Ref=Mesh->GetRefSkeleton();
        const FReferenceSkeleton& SkelRef=Skel->GetReferenceSkeleton();
        const int32 Bone=Ref.FindBoneIndex(TEXT("WPN_SOCKET_Magazine"));
        if (Bone==INDEX_NONE) return false;

        constexpr double Step=1./60.;
        const double At=FMath::Clamp(double(SourceNow),double(Release),double(Release)+0.5*Step);
        if (At+Step>Clip.GetPlayLength()) return false;
        const FTransform ToWorld=Weapon.GetComponentTransform();
        const auto PoseAt=[&](double Seconds)
        {
            const FAnimExtractContext Time(Seconds,false);
            FTransform Transform=FTransform::Identity;
            for (int32 I=Bone; I!=INDEX_NONE; I=Ref.GetParentIndex(I))
            {
                const int32 SkelIdx=SkelRef.FindBoneIndex(Ref.GetBoneName(I));
                const int32 TrackIdx=(SkelIdx!=INDEX_NONE) ? SkelIdx : I;
                FTransform Local;
                Clip.GetBoneTransform(Local,FSkeletonPoseBoneIndex(TrackIdx),Time,false);
                Transform=Transform*Local;
            }
            return Mount*Transform*ToWorld;
        };
        Visual=PoseAt(At);
        // Never differentiate across the swap to a different magazine. The
        // knock-out supplies its own impulse when the spent shell is seated.
        if (bImpact) return !Visual.ContainsNaN() && Visual.GetScale3D().GetAbsMin()>UE_SMALL_NUMBER;
        const FTransform Prev=PoseAt(At-Step);
        const FTransform Next=PoseAt(At+Step);
        const FVector Pivot=Magazine.GetBounds().Origin;
        const double Rate=Clip.GetPlayLength()/FMath::Max(.01f,RuntimeLength);
        const double InvDelta=Rate/(2.*Step);
        // The attached meshes have an off-centre bind-space origin. Chaos
        // starts at the bounds centre, so differentiate that same point.
        const FVector Linear=(Next.TransformPosition(Pivot)-Prev.TransformPosition(Pivot))*InvDelta;
        FQuat Delta=(Next.GetRotation()*Prev.GetRotation().Inverse()).GetNormalized();
        Delta.EnforceShortestArcWith(FQuat::Identity);
        const FVector Angular=Delta.ToRotationVector()*(InvDelta*180./PI);
        if (!Linear.ContainsNaN() && !Angular.ContainsNaN() && Linear.SizeSquared()>FMath::Square(25.))
        {
            Velocity=Linear.GetClampedToMaxSize(850.);
            Spin=Angular.GetClampedToMaxSize(1800.);
        }
        return !Visual.ContainsNaN() && Visual.GetScale3D().GetAbsMin()>UE_SMALL_NUMBER;
    }

    static void SetFactoryVisible(USkeletalMeshComponent& Weapon, bool bM16, bool bShow)
    {
        const USkeletalMesh* Mesh=Weapon.GetSkeletalMeshAsset();
        const auto* Render=Mesh ? Mesh->GetResourceForRendering() : nullptr;
        if (!Render) return;
        static const FName Slot(TEXT("M_M16_Magazine"));
        for (int32 L=0; L<Render->LODRenderData.Num(); ++L)
        {
            const auto& Sections=Render->LODRenderData[L].RenderSections;
            for (int32 S=0; S<Sections.Num(); ++S)
            {
                const int32 M=Sections[S].MaterialIndex;
                if (!Mesh->GetMaterials().IsValidIndex(M)) continue;
                // Same section filter as the factory/attachment swap, including legendary bodies.
                const FName MaterialName=Mesh->GetMaterials()[M].MaterialSlotName;
                if (bM16 ? MaterialName==Slot : MaterialName.ToString().Contains(TEXT("Magazine")))
                    Weapon.ShowMaterialSection(M,S,bShow,L);
            }
        }
    }
}

void AFPSGAMECharacter::UpdateDrumDropVisual()
{
    // The original skeleton has one magazine socket. Carry the incoming mesh in
    // hand_l until the same full pose is reached on that socket.
    auto ShowIncoming=[this](UStaticMesh* IncomingMesh, UMeshComponent* MaterialOwner, bool bBySlot, const FTransform& Mount, FName SocketName = TEXT("hand_l"))
    {
        if (!IncomingMesh || !MaterialOwner) return;
        if(!KnockoutDrum)
        {
            KnockoutDrum=NewObject<UStaticMeshComponent>(this,TEXT("AKMKnockoutDrum"));
            KnockoutDrum->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            KnockoutDrum->SetCastShadow(false);
            KnockoutDrum->bReceivesDecals=false;
            KnockoutDrum->SetVisibleInRayTracing(false);
            KnockoutDrum->bAffectDistanceFieldLighting=false;
            KnockoutDrum->ComponentTags.AddUnique(TEXT("WeaponReloadProp"));
            KnockoutDrum->ComponentTags.AddUnique(TEXT("WeaponTransientFX"));
            KnockoutDrum->SetupAttachment(AKMViewmodel,SocketName);
            KnockoutDrum->RegisterComponent();
        }
        else if(KnockoutDrum->GetAttachParent()!=AKMViewmodel||KnockoutDrum->GetAttachSocketName()!=SocketName)
        {
            KnockoutDrum->AttachToComponent(AKMViewmodel,FAttachmentTransformRules::KeepRelativeTransform,SocketName);
        }
        if(KnockoutDrum->GetStaticMesh()!=IncomingMesh)
        {
            KnockoutDrum->EmptyOverrideMaterials();
            KnockoutDrum->SetStaticMesh(IncomingMesh);
        }
        for(int32 I=0;I<IncomingMesh->GetStaticMaterials().Num();++I)
        {
            const int32 SourceSlot=bBySlot?MaterialOwner->GetMaterialIndex(IncomingMesh->GetStaticMaterials()[I].MaterialSlotName):I;
            if (SourceSlot!=INDEX_NONE && KnockoutDrum->GetMaterial(I)!=MaterialOwner->GetMaterial(SourceSlot))
                KnockoutDrum->SetMaterial(I,MaterialOwner->GetMaterial(SourceSlot));
        }
        KnockoutDrum->SetFirstPersonPrimitiveType(AKMViewmodel->FirstPersonPrimitiveType);
        KnockoutDrum->SetOnlyOwnerSee(AKMViewmodel->bOnlyOwnerSee);
        KnockoutDrum->SetOwnerNoSee(AKMViewmodel->bOwnerNoSee);
        KnockoutDrum->SetRelativeTransform(Mount);
        if (!KnockoutDrum->IsVisible()) KnockoutDrum->SetVisibility(true);
    };
    const bool bSaigaBox = IsSaiga12KWeapon() && !bDrumInstalled && !bDrumVisual;
    const bool bAKBox = AKMMW19Assets::SupportsDefinition(ActiveInventoryWeaponDefinition)
        && !bDrumInstalled && !bDrumVisual && (MagazineAttachmentId.IsEmpty() || MagazineAttachmentId==TEXT("ext_mag"));
    // Box/extended/polymer/energy magazine handoff branch: ALL 4 M4-family rifles (M4A1, HK416, QBZ-191, M16A2)
    // share RifleMagazineHandoff on BOTH tactical (f32..f39) and empty (f24..f31) reloads; all 8 large-drum
    // weapons flow through the unified R5 drum handler below.
    const bool bHandoff = (IsReloading() || bDrumMagazineHidden) && !bDrumVisual
        && (bAKBox || bSaigaBox || UsesM16Motion() || M4A1MW19Assets::SupportsDefinition(ActiveInventoryWeaponDefinition));
    if (bHandoff && AKMViewmodel && bInventoryWeaponReady && FirstPersonCamera)
    {
        // One owner for all three magazine sizes. Never run the generic
        // magazine or the old early drum release on top of this branch.
        const bool bActive=IsReloading() && !bReloadCycleOnly && ActiveActionAnimation;
        const bool bPolymer=bUseQBZ191 && PolymerMagazine::IsOption(MagazineAttachmentId);
        const bool bSaigaExt=bSaigaBox && MagazineAttachmentId==Saiga12KMagazineAssets::Part;
        const bool bAttached=bSaigaExt || bDrumVisual || MagazineAttachmentId==TEXT("ext_mag") || bPolymer
            || M4EnergyAccelerator::IsEnergyMagazineId(MagazineAttachmentId);
        if (bPolymer && LargeDrum) PolymerMagazine::Show(LargeDrum,MagazineAmmo);
        const float Time=bActive ? ReloadSourceTime(WeaponStateElapsed) : 0.f;
        const auto Profile=WeaponMagazineDrop::ResolveProfile(ActiveInventoryWeaponDefinition,
            MagazineAttachmentId,bPendingEmptyReload,bDrumVisual,false,false,true,bAKBox,
            bActive ? ActiveActionAnimation->GetPlayLength() : 0.f);
        if (!bActive || Time<Profile.ReleaseSourceSeconds)
        {
            bMagazineDroppedThisReload=false;
            bDrumReleasedDuringReload=false;
        }
        else if (!bMagazineDroppedThisReload && IsLocallyControlled() && GetNetMode()!=NM_DedicatedServer)
        {
            bMagazineDroppedThisReload=true;
            bDrumReleasedDuringReload=false;
            UStaticMesh* Mag=nullptr;
            if (bAttached)
            {
                if (LargeDrum) Mag=LargeDrum->GetStaticMesh();
            }
            else if (const TCHAR* Path=WeaponMagazineDrop::FactoryDropMeshPath(ActiveInventoryWeaponDefinition))
                Mag=LoadObject<UStaticMesh>(nullptr,Path);
            if (Mag)
            {
                // The factory static mesh is exported in unscaled bone cm.
                // Some attachments use the full inverse bind, others are bone-local.
                // Reuse the installed mount so the centre and spin axes agree.
                const FTransform Mount=bAttached ? LargeDrum->GetRelativeTransform() :
                    FTransform(FQuat::Identity,FVector::ZeroVector,FVector(.01));
                FTransform Visual;
                FVector Velocity=FirstPersonCamera->GetComponentQuat().RotateVector(Profile.CameraLinearVel);
                FVector Spin=FirstPersonCamera->GetComponentQuat().RotateVector(Profile.CameraAngularDeg);
                if (RifleMagazineHandoff::Sample(*ActiveActionAnimation,*AKMViewmodel,Mount,*Mag,
                    (bAKBox || bSaigaBox) && bPendingEmptyReload ? 43.f/60.f : Profile.ReleaseSourceSeconds,
                    (bAKBox || bSaigaBox) ? 0.f : Time,WeaponStateDuration,Visual,Velocity,Spin,(bAKBox || bSaigaBox) && bPendingEmptyReload))
                {
                    const UMeshComponent* Source=bAttached ? static_cast<UMeshComponent*>(LargeDrum.Get())
                                                         : static_cast<UMeshComponent*>(AKMViewmodel.Get());
                    if (AActor* Dropped=WeaponMagazineDrop::SpawnPhysicalMagazine(GetWorld(),this,DroppedMagazines,
                        Mag,Visual,Source,!bAttached,Profile.MassKg,GetVelocity()+Velocity,Spin))
                    {
                        bDrumReleasedDuringReload=true;
                        // The QBZ window uses per-component round data. Freeze
                        // the old count before the replacement is brought up.
                        if (bPolymer)
                            if (auto* Loose=Dropped->FindComponentByClass<UStaticMeshComponent>())
                                PolymerMagazine::CopyCount(LargeDrum.Get(),Loose);
                        if (bDrumVisual)
                        {
                            LastDroppedDrum=Dropped;
                            LastDrumDropStart=Visual.TransformPosition(Mag->GetBounds().Origin);
                            ++DrumDropCount;
                        }
                    }
                }
            }
        }
        // Hide only after a successful transfer. The replacement must not be
        // visible while its socket is moving between the two parked poses.
        const float PickupFrame=bAKBox ? AKMBoxTracks::Pickup(bPendingEmptyReload) : bSaigaBox ? (bPendingEmptyReload ? 47.f : 55.f) : bDrumVisual
            ? (bPendingEmptyReload ? M4A1MW19Assets::DrumEmptyPickupFrame : M4A1MW19Assets::DrumPickupFrame)
            : (bPendingEmptyReload ? 31.f : 39.f);
        if (bAKBox || bSaigaBox)
        {
            const float BeginFrame=bAKBox ? AKMBoxTracks::Begin(bPendingEmptyReload) : 16.f;
            const bool bCarry=bActive && IsLocallyControlled() && GetNetMode()!=NM_DedicatedServer
                && AKMViewmodel->IsVisible() && !AKMViewmodel->bHiddenInGame
                && Time>=BeginFrame/60.f && Time<PickupFrame/60.f;
            if (bCarry)
            {
                UStaticMesh* Incoming=nullptr;
                if (bAttached && LargeDrum) Incoming=LargeDrum->GetStaticMesh();
                else if (const TCHAR* Asset=WeaponMagazineDrop::FactoryDropMeshPath(ActiveInventoryWeaponDefinition))
                {
                    if (KnockoutDrum) Incoming=KnockoutDrum->GetStaticMesh();
                    if (!Incoming || Incoming->GetPathName()!=Asset)
                        Incoming=LoadObject<UStaticMesh>(nullptr,Asset);
                }
                // The AK clips collapse mag_b -> mag_a onto one animated socket.
                // Keep mag_a on its independent root-relative track until that blend ends.
                const FTransform Mount=bAttached && LargeDrum ? LargeDrum->GetRelativeTransform()
                    : FTransform(FQuat::Identity,FVector::ZeroVector,FVector(.01));
                ShowIncoming(Incoming,bAttached ? static_cast<UMeshComponent*>(LargeDrum.Get())
                    : static_cast<UMeshComponent*>(AKMViewmodel.Get()),!bAttached,
                    bAKBox ? Mount*AKMBoxTracks::SocketAt(bPendingEmptyReload,Time*60.f)
                           : RifleMagazineHandoff::SaigaMagazineMount(bSaigaExt),
                    bAKBox ? TEXT("WPN_root") : TEXT("hand_l"));
            }
            else if (KnockoutDrum && KnockoutDrum->IsVisible()) KnockoutDrum->SetVisibility(false);
        }
        // A missing cosmetic physics actor must not expose the socket crossing
        // through the held magazine. Restore it even after an interrupted reload.
        const bool bAKTransferred=bAKBox && Time>=Profile.ReleaseSourceSeconds && KnockoutDrum && KnockoutDrum->IsVisible();
        const bool bHide=bActive && (bDrumReleasedDuringReload || bAKTransferred) && Time<PickupFrame/60.f;
        if (bAttached)
        {
            const bool bShow=!bHide && (!bPolymer || (AKMViewmodel->IsVisible() && !AKMViewmodel->bHiddenInGame));
            if (LargeDrum && LargeDrum->IsVisible()!=bShow) LargeDrum->SetVisibility(bShow);
        }
        else if (bSaigaBox && bDrumMagazineHidden!=bHide)
            Saiga12KAttachments::FactorySection(AKMViewmodel,TEXT("Saiga12K_Magazine"),!bHide);
        else if (bDrumMagazineHidden!=bHide)
            RifleMagazineHandoff::SetFactoryVisible(*AKMViewmodel,UsesM16Motion(),!bHide);
        bDrumMagazineHidden=bHide;
        return;
    }
    auto UpdateDrumState = [this,&ShowIncoming]()
    {
    auto HideKnockoutDrum=[this](){if(KnockoutDrum)KnockoutDrum->SetVisibility(false);};
    if(!LargeDrum){HideKnockoutDrum();return;}
    if(PolymerMagazine::IsOption(MagazineAttachmentId))
    {
        HideKnockoutDrum();
        const bool Visible=bInventoryWeaponReady&&AKMViewmodel&&AKMViewmodel->IsVisible()&&!AKMViewmodel->bHiddenInGame;
        if(LargeDrum->IsVisible()!=Visible)LargeDrum->SetVisibility(Visible);
        PolymerMagazine::Show(LargeDrum,MagazineAmmo);
        return;
    }
    if(HasM249SideMagazine())
    {
        HideKnockoutDrum();
        const float Source=IsReloading()?ReloadSourceTime(WeaponStateElapsed):0.f;
        const float HideBegin=bPendingEmptyReload?M249SideMagazine::EmptyHiddenBegin:M249SideMagazine::HiddenBegin;
        const float HideEnd=bPendingEmptyReload?M249SideMagazine::EmptyHiddenEnd:M249SideMagazine::HiddenEnd;
        const bool Parked=IsReloading()&&Source>=HideBegin&&Source<HideEnd;
        LargeDrum->SetVisibility(bInventoryWeaponReady&&AKMViewmodel->IsVisible()&&!Parked);
        bDrumReleasedDuringReload=bDrumMagazineHidden=false;
        return;
    }
    if(IsM24Weapon())
    {
        HideKnockoutDrum();
        bDrumReleasedDuringReload=bDrumMagazineHidden=false;
        LargeDrum->SetVisibility(bInventoryWeaponReady&&AKMViewmodel->IsVisible()&&MagazineAttachmentId==M24Attachments::ExtendedMagazine);
        return;
    }
    // The lone pistol's magazine belongs to its left rig. The retained main
    // attachment must not be re-enabled by the generic ext_mag branch below.
    if(IsLoneOffhandPistol())
    {
        HideKnockoutDrum();
        LargeDrum->SetVisibility(false);
        bDrumReleasedDuringReload=bDrumMagazineHidden=false;
        return;
    }
    if (SVCHWeaponAssets::Matches(AKMViewmodel))
    {
        HideKnockoutDrum();
        // Standard and extended shells both ride the accepted magazine-bone
        // reload. The empty attachment ID must not hide the standard shell.
        bDrumReleasedDuringReload = bDrumMagazineHidden = false;
        LargeDrum->SetVisibility(bInventoryWeaponReady && AKMViewmodel->IsVisible() && SVCHMagazineAssets::IsFitted(LargeDrum));
        return;
    }
    if(IsSaiga12KWeapon()&&MagazineAttachmentId==Saiga12KMagazineAssets::Part)
    {
        HideKnockoutDrum();
        bDrumReleasedDuringReload=false;bDrumMagazineHidden=false;
        LargeDrum->SetVisibility(bInventoryWeaponReady);return;
    }
    if((IsSuper90Weapon()&&MagazineAttachmentId==Super90TubeMagazineAssets::Part)
        ||(IsM870Weapon()&&MagazineAttachmentId==M870TubeMagazineAssets::Part))
    {
        HideKnockoutDrum();
        bDrumReleasedDuringReload=false;bDrumMagazineHidden=false;
        LargeDrum->SetVisibility(bInventoryWeaponReady);return;
    }
    if(MagazineAttachmentId==TEXT("ext_mag")||MagazineAttachmentId==ASH12Eclipse::LongMagazine||ASH12Eclipse::IsRoseMagazine(MagazineAttachmentId)||M4EnergyAccelerator::IsEnergyMagazineId(MagazineAttachmentId)||MagazineAttachmentId==G18WeaponAssets::Drum50Id)
    {
        HideKnockoutDrum();
        // The universal magazine is socket-bound and rides the authored
        // reload path; no drum drop choreography.
        bDrumReleasedDuringReload=false;bDrumMagazineHidden=false;
        LargeDrum->SetVisibility(true);return;
    }
    if(!bDrumInstalled||!IsReloading())
    {
        HideKnockoutDrum();
        bDrumReleasedDuringReload=false;bDrumMagazineHidden=false;
        LargeDrum->SetVisibility(bDrumVisual);return;
    }
    const float Frame=ReloadSourceTime(WeaponStateElapsed)*60.0f;
    // AKM skips the hand-pull: release from the seated socket at source frame
    // 36 / 120 Hz, while the left hand travels outside the drum to its pickup.
    const bool NativeFreeDrop=AKMSoviet::Matches(AKMViewmodel)||IsSaiga12KWeapon()||A762WeaponAssets::Matches(AKMViewmodel)||LMG201WeaponAssets::Matches(AKMViewmodel);
    const bool bMW19AKM=UsesMW19AKMMotion();
    const float Release=bMW19AKM
        ?(bPendingEmptyReload?AKMMW19Assets::DrumEmptyReleaseFrame:AKMMW19Assets::DrumReleaseFrame)
        :UsesMW19RifleMotion()
        ?(bPendingEmptyReload?M4A1MW19Assets::DrumEmptyReleaseFrame:M4A1MW19Assets::DrumReleaseFrame)
        :(bUseQBZ191?36.f:NativeFreeDrop?18.f:(bPendingEmptyReload?14.0f:18.0f));
    const float Pickup=bMW19AKM
        ?(bPendingEmptyReload?AKMMW19Assets::DrumEmptyPickupFrame:AKMMW19Assets::DrumPickupFrame)
        :UsesMW19RifleMotion()
        ?(bPendingEmptyReload?M4A1MW19Assets::DrumEmptyPickupFrame:M4A1MW19Assets::DrumPickupFrame)
        :(bUseQBZ191?49.f:NativeFreeDrop?56.f:(bPendingEmptyReload?31.0f:36.0f));
    // MW19 AKM/A762 empty drum reload: show the incoming fresh drum in hand_l during f24..f45
    // so it visibly strikes and knocks out the old seated drum at f44 with a 0.000 mm handoff to LargeDrum at f45!
    const bool bShowKnockoutDrum=bMW19AKM&&bPendingEmptyReload&&bDrumVisual&&LargeDrum->GetStaticMesh()
        &&AKMViewmodel&&AKMViewmodel->IsVisible()&&!AKMViewmodel->bHiddenInGame
        &&Frame>=AKMMW19Assets::DrumEmptyKnockoutStartFrame&&Frame<Pickup;
    if (bShowKnockoutDrum)
        ShowIncoming(LargeDrum->GetStaticMesh(),LargeDrum.Get(),false,
            IsSaiga12KWeapon() ? Saiga12KWeaponAssets::IncomingDrum()
                : AKMMW19Assets::KnockoutDrumRelativeTransform(ActiveInventoryWeaponDefinition));
    else
        HideKnockoutDrum();
    if(Frame>=Release&&!bDrumReleasedDuringReload&&!bReloadCycleOnly)
    {
        bDrumReleasedDuringReload=true;
        bMagazineDroppedThisReload=true;
        if(GetNetMode()!=NM_DedicatedServer&&LargeDrum->GetStaticMesh()&&FirstPersonCamera)
        {
            const FVector Center=LargeDrum->Bounds.Origin;
            const bool bAKMDrum=NativeFreeDrop && !bMW19AKM;
            const bool bMW19Drum=UsesMW19RifleMotion() && !bMW19AKM;
            // Physical release trajectories measured directly from authored 60 Hz animation tangents:
            // - MW19 AKM/A762 (f44 knock-out): fresh drum strikes old drum FORWARD-UPWARD-OUTWARD (matches R1 f52).
            // - MW19 M4A1/HK416/QBZ191 (f28/f29 whip): rifle rolls outward-RIGHT (+260 cm/s R, +88 cm/s F), so Newton's
            //   1st law centrifugal fling launches the drum OUTWARD-RIGHT & FORWARD with matching outward roll tumble!
            const FVector WorldLin = bMW19AKM
                ? GetVelocity()+FirstPersonCamera->GetForwardVector()*175.f+FirstPersonCamera->GetRightVector()*-30.f+FirstPersonCamera->GetUpVector()*95.f
                : bAKMDrum ? GetVelocity()+FVector(0,0,-20.f)
                : bMW19Drum ? GetVelocity()+FirstPersonCamera->GetRightVector()*205.f+FirstPersonCamera->GetForwardVector()*82.f+FirstPersonCamera->GetUpVector()*18.f
                : GetVelocity()+FirstPersonCamera->GetRightVector()*-180.f+FirstPersonCamera->GetForwardVector()*65.f+FVector(0,0,-110.f);
            const FVector WorldAng = bMW19AKM
                ? FirstPersonCamera->GetForwardVector()*-320.f+FirstPersonCamera->GetRightVector()*-480.f+FirstPersonCamera->GetUpVector()*160.f
                : bAKMDrum ? FirstPersonCamera->GetRightVector()*12.f
                : bMW19Drum ? FirstPersonCamera->GetForwardVector()*340.f+FirstPersonCamera->GetRightVector()*-110.f+FirstPersonCamera->GetUpVector()*75.f
                : FirstPersonCamera->GetForwardVector()*140.0f+FirstPersonCamera->GetRightVector()*60.0f;
            FTransform Released=LargeDrum->GetComponentTransform();
            if (IsSaiga12KWeapon() && ActiveActionAnimation && AKMViewmodel)
            {
                FTransform AtImpact;
                FVector IgnoredSpeed,IgnoredSpin;
                const float Contact=Release/60.f;
                if (RifleMagazineHandoff::Sample(*ActiveActionAnimation,*AKMViewmodel,LargeDrum->GetRelativeTransform(),
                    *LargeDrum->GetStaticMesh(),Contact,Contact,WeaponStateDuration,AtImpact,IgnoredSpeed,IgnoredSpin,true))
                    Released=AtImpact;
            }
            if(AActor* Dropped = WeaponMagazineDrop::SpawnPhysicalMagazine(
                GetWorld(), this, DroppedMagazines, LargeDrum->GetStaticMesh(),
                Released, LargeDrum, false, 2.5f, WorldLin, WorldAng))
            {
                LastDroppedDrum=Dropped;LastDrumDropStart=Center;
                ++DrumDropCount;UE_LOG(LogTemp,Display,TEXT("DRUM_DROP: released frame=%.2f count=%d"),Frame,DrumDropCount);
            }
        }
    }
    bDrumMagazineHidden=bDrumReleasedDuringReload&&Frame<Pickup;
    LargeDrum->SetVisibility(bDrumVisual&&!bDrumMagazineHidden);
    };
    UpdateDrumState();
    UpdateUniversalMagazineDrop();
}
