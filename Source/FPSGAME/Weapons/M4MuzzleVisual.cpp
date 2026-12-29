#include "Saiga12KAttachments.h"
#include "MuzzleBrakeAssets.h"
#include "SuppressorAssets.h"
#include "QBZ191HeatComponent.h"
#include "M24Attachments.h"
#include "M249WeaponAssets.h"
#include "LMG201WeaponAssets.h"
#include "HK416WeaponAssets.h"
#include "HK416SilentHunter.h"
#include "HK416HeavyHydraulic.h"
#include "M1911DeadeyeBounty.h"
#include "PitViperVenomBite.h"
#include "M1911SplitBolt.h"
#include "HK416Attachments.h"
#include "CommonHK416Parts.h"
#include "Engine/StaticMeshSocket.h"
#include "../FPSGAMECharacter.h"
#include "A762Attachments.h"
#include "SVDAttachments.h"
#include "SVCHWeaponAssets.h"
#include "PKMAttachments.h"
#include "M16Attachments.h"
#include "A762WeaponAssets.h"
#include "AKMSovietCalibration.h"
#include "AKMRedRidge.h"
#include "Saiga12KWeaponAssets.h"
#include "AKMAttachmentVisual.h"
#include "ASH12WeaponAssets.h"
#include "ASH12Eclipse.h"
#include "M16WeaponAssets.h"
#include "M16AstralOrrery.h"
#include "QBZ191Attachments.h"
#include "TacticalSuppressorAssets.h"
#include "DanWesson715FittedParts.h"
#include "RSH12MuzzleAssets.h"
#include "ShotgunChokeAssets.h"
#include "ShotgunDuckbillAssets.h"
#include "ShotgunBirdcageAssets.h"
#include "ShotgunSuppressorAssets.h"
#include "SniperSuppressorAssets.h"
#include "Super90TubeMagazineAssets.h"
#include "M870TubeMagazineAssets.h"
#include "GunsmithSystem.h"
#include "Engine/GameInstance.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "PistolAudioAssets.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/SkeletalMesh.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Camera/CameraComponent.h"
#include "Sound/SoundBase.h"
#include "LongGunAudio.h"

bool AFPSGAMECharacter::IsMuzzleSuppressed() const
{
    const bool Integrated=(IsHK416Weapon() && bHK416SilentHunterInstalled) || HK416SilentHunter::InstalledOn(AKMViewmodel);
    return (IsRSH12Weapon() && MuzzleVariant==TEXT("rsh12_heavy_suppressor")) ||
        LongGunAudio::IsSuppressed(ActiveInventoryWeaponDefinition,MuzzleVariant,Integrated);
}

namespace
{
const FVector AkmMultiCaliberInlet(.08,57.7,5.08883);

FVector NativeAkmPartLocation(const FString& Variant)
{
    // Direct AKM meshes are registered in the rifle frame. The common mesh
    // also has a local inlet frame on the same .01-scale original mount.
    return Variant==CommonHK416Parts::Suppressor?AkmMultiCaliberInlet*.01:FVector::ZeroVector;
}
}

void AFPSGAMECharacter::SetGunsmithMuzzle(const FString& Variant)
{
    // Restore the stock mount before the shared fitter runs. Some variants reuse
    // their previous transform when the equipped part ID has not changed.
    if (ActiveInventoryWeaponDefinition==AKMRedRidge::Weapon && !MuzzleVariant.IsEmpty() && MuzzleAttachment)
        MuzzleAttachment->SetRelativeLocation(NativeAkmPartLocation(MuzzleVariant));
    // Old previews can still pass the last external part directly, outside Installed().
    if(bUseASH12 && ASH12Eclipse::RoseOn(AKMViewmodel))
    {
        ConfigureMuzzleAttachment(TEXT("false"));
        return;
    }
    ConfigureMuzzleAttachment(Variant);
    // The V5 display offsets come from the same reference pose as the eight Blender collections.
    if(bUseQBZ191 && AKMViewmodel)
    {
        const bool Black=QBZ191Obsidian::On(AKMViewmodel);
        if(MuzzleAttachment)
        {
            if(Black&&!MuzzleVariant.IsEmpty())MuzzleAttachment->ComponentTags.AddUnique(UQBZ191HeatComponent::EndTag);
            else MuzzleAttachment->ComponentTags.Remove(UQBZ191HeatComponent::EndTag);
        }
        if(auto* Heat=FindComponentByClass<UQBZ191HeatComponent>())Heat->RefreshArt();
        const bool Showing=Black&&!MuzzleVariant.IsEmpty()&&MuzzleAttachment&&MuzzleAttachment->GetStaticMesh();
        if(Showing&&Variant!=QBZ191Obsidian::Crown)
            MuzzleAttachment->AddRelativeLocation(FVector(0,QBZ191Obsidian::DisplayOffset(Variant),0));
        if(QBZ191Argent::On(AKMViewmodel) && MuzzleAttachment && !MuzzleVariant.IsEmpty() && MuzzleAttachment->GetStaticMesh())
            MuzzleAttachment->AddRelativeLocation(FVector(0,QBZ191Argent::DisplayOffset(Variant),0));
        QBZ191Obsidian::SetTrim(AKMViewmodel,Showing&&(Variant==TEXT("true")||Variant==TEXT("titanium_brake")||
            Variant==TEXT("tactical_suppressor")||Variant==SuppressorAssets::VexHeavyId||Variant==CommonHK416Parts::Suppressor));
    }

    FVector SeatWorld;
    if (ActiveInventoryWeaponDefinition != AKMRedRidge::Weapon || !AKMRedRidge::VisualMuzzleSeat(AKMViewmodel, SeatWorld))
        return;
    const FTransform Root = AKMViewmodel->GetSocketTransform(TEXT("WPN_root"));
    const FVector SeatInRoot = Root.InverseTransformPosition(SeatWorld);
    if (MuzzleVariant.IsEmpty() || !MuzzleAttachment)
        return;

    // The fitted AKM meshes bake their rear ring into +Y rifle coordinates.
    // The multi-caliber mesh instead has a +X part frame and a separate collar.
    FVector BackFace;
    if (MuzzleVariant == CommonHK416Parts::Suppressor) BackFace = FVector(-.2, 0., 0.);
    else
    {
        double RearY;
        if (MuzzleVariant == TEXT("true")) RearY = 57.2;
        else if (MuzzleVariant == TEXT("tactical_suppressor") || MuzzleVariant == SuppressorAssets::VexHeavyId) RearY = 57.3;
        else if (MuzzleVariant == TEXT("brake")) RearY = 56.7;
        else if (MuzzleVariant == TEXT("titanium_brake")) RearY = 57.5;
        else return;
        BackFace = FVector(.08, RearY, 5.08883);
    }
    // A 0.15 mm overlap keeps the two end polygons from sharing a depth plane.
    const FTransform Mount = MuzzleAttachment->GetRelativeTransform();
    MuzzleAttachment->SetRelativeLocation(SeatInRoot-Mount.TransformVector(BackFace+MuzzleLocalAxis*.015));
}

void AFPSGAMECharacter::ConfigureMuzzleAttachment(const FString& Variant)
{
    if(M249WeaponAssets::Matches(AKMViewmodel)){SetM249Muzzle(Variant);return;}
    if(IsM24Weapon())
    {
        const bool Zhiming=Variant==SniperSuppressorAssets::Zhiming;
        const bool bM24Brake=MuzzleBrakeAssets::IsUpgradedKey(Variant);
        const bool bM24Sup=SuppressorAssets::IsUpgradedKey(Variant);
        const bool Enabled=bInventoryWeaponReady&&(Variant==M24Attachments::Suppressor||Zhiming||bM24Brake||bM24Sup);
        MuzzleAttachment=M24Attachments::Configure(this,AKMViewmodel,MuzzleAttachment,Variant,Enabled);
        MuzzleVariant=Enabled?Variant:FString();
        if(MuzzleAttachment&&MuzzleAttachment->GetStaticMesh())
        {
            if(const auto* Tip=MuzzleAttachment->GetStaticMesh()->FindSocket(TEXT("Muzzle")))MuzzleLocalTip=Tip->RelativeLocation;
            MuzzleLocalAxis=(Zhiming||bM24Brake||bM24Sup)?FVector::ForwardVector:FVector(0,-1,0);
        }
        return;
    }
    if(IsSaiga12KWeapon())
    {
        const bool Enabled=bInventoryWeaponReady&&Saiga12KAttachments::SupportsMuzzle(Variant);
        const FTransform Mount(FRotator(0,90,0),Saiga12KWeaponAssets::Muzzle,FVector(.01f));
        MuzzleAttachment=Saiga12KAttachments::Configure(this,AKMViewmodel,MuzzleAttachment,Variant,Enabled,Mount);
        if(!Enabled||!MuzzleAttachment||!MuzzleAttachment->IsVisible()){MuzzleVariant.Reset();return;}
        MuzzleLocalTip=FVector(
            Variant==ShotgunDuckbillAssets::Part?ShotgunDuckbillAssets::TipCM:
            Variant==ShotgunSuppressorAssets::Part?ShotgunSuppressorAssets::TipCM:
            Variant==ShotgunBirdcageAssets::Part?ShotgunBirdcageAssets::TipCM:ShotgunChokeAssets::TipCM,0,0);
        if(const auto* Tip=MuzzleAttachment->GetStaticMesh()->FindSocket(TEXT("Muzzle")))MuzzleLocalTip=Tip->RelativeLocation;
        MuzzleLocalAxis=FVector::ForwardVector;MuzzleVariant=Variant;return;
    }
    if(IsSuper90Weapon()||IsM870Weapon())
    {
        const bool bM870=IsM870Weapon();
        const bool Birdcage=Variant==ShotgunBirdcageAssets::Part;
        const bool Suppressor=Variant==ShotgunSuppressorAssets::Part;
        const bool Duckbill=Variant==ShotgunDuckbillAssets::Part;
        const bool Enabled=bInventoryWeaponReady&&(Variant==ShotgunChokeAssets::Part||Birdcage||Suppressor||Duckbill);
        if(!Enabled)
        {
            if(MuzzleAttachment){MuzzleAttachment->DestroyComponent();MuzzleAttachment=nullptr;}
            MuzzleVariant.Reset();
            return;
        }
        if(!AKMViewmodel||!AKMViewmodel->GetSkeletalMeshAsset())return;
        const bool ExtendedTube=bM870?(MagazineAttachmentId==M870TubeMagazineAssets::Part):(MagazineAttachmentId==Super90TubeMagazineAssets::Part);
        const TCHAR* PartPath=Duckbill?ShotgunDuckbillAssets::MeshPath:
            Suppressor?(ExtendedTube?(bM870?M870TubeMagazineAssets::SuppressorMeshPath:Super90TubeMagazineAssets::SuppressorMeshPath):ShotgunSuppressorAssets::MeshPath):
            Birdcage?ShotgunBirdcageAssets::MeshPath:
            (ExtendedTube?(bM870?M870TubeMagazineAssets::ChokeMeshPath:Super90TubeMagazineAssets::ChokeMeshPath):ShotgunChokeAssets::MeshPath);
        auto* Part=LoadObject<UStaticMesh>(nullptr,PartPath);
        if(!Part){UE_LOG(LogTemp,Error,TEXT("Shotgun muzzle mesh is unavailable: %s"),*Variant);return;}
        if(!MuzzleAttachment)
        {
            MuzzleAttachment=NewObject<UStaticMeshComponent>(this,TEXT("Super90Muzzle"));
            MuzzleAttachment->SetupAttachment(AKMViewmodel,TEXT("WPN_root"));
            MuzzleAttachment->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            MuzzleAttachment->SetCastShadow(false);
            MuzzleAttachment->bReceivesDecals=false;
            MuzzleAttachment->SetVisibleInRayTracing(false);
            MuzzleAttachment->SetAffectDistanceFieldLighting(false);
            MuzzleAttachment->SetAffectDynamicIndirectLighting(false);
            MuzzleAttachment->SetCullDistance(4500.f);
            MuzzleAttachment->RegisterComponent();
        }
        MuzzleAttachment->EmptyOverrideMaterials();
        MuzzleAttachment->SetStaticMesh(Part);
        MuzzleAttachment->SetOnlyOwnerSee(AKMViewmodel->bOnlyOwnerSee);
        MuzzleAttachment->SetFirstPersonPrimitiveType(AKMViewmodel->FirstPersonPrimitiveType);
        const auto& Ref=AKMViewmodel->GetSkeletalMeshAsset()->GetRefSkeleton();
        FTransform Root=FTransform::Identity;
        for(int32 I=Ref.FindBoneIndex(TEXT("WPN_root"));I!=INDEX_NONE;I=Ref.GetParentIndex(I))
            Root=Root*Ref.GetRefBonePose()[I];
        // Actual upper barrel rim, in native component centimetres. The legacy
        // muzzle marker sits below this rim on Super90 and is not the attachment seat.
        const FVector SeatPos=bM870?M870TubeMagazineAssets::MuzzleSeat:FVector(0,-49.9307f,-74.43155f);
        const FTransform Seat(FRotationMatrix::MakeFromXZ(FVector(0,-1,0),FVector::UpVector).ToQuat(),SeatPos);
        MuzzleAttachment->SetRelativeTransform(Seat.GetRelativeTransform(Root));
        MuzzleAttachment->SetVisibility(true);
        MuzzleLocalTip=FVector(Duckbill?ShotgunDuckbillAssets::TipCM:Suppressor?ShotgunSuppressorAssets::TipCM:
            Birdcage?ShotgunBirdcageAssets::TipCM:ShotgunChokeAssets::TipCM,0,0);
        if(const auto* Tip=Part->FindSocket(TEXT("Muzzle")))MuzzleLocalTip=Tip->RelativeLocation;
        MuzzleLocalAxis=FVector::ForwardVector;
        MuzzleVariant=Variant;
        return;
    }
    // Both long-gun banks are bound at equip. Changing the muzzle selects a bank,
    // never a replacement sample from another receiver.
    if(Variant==SniperSuppressorAssets::Part||Variant==SniperSuppressorAssets::Zhiming)
    {
        if(!SniperSuppressorAssets::Supports(ActiveInventoryWeaponDefinition)||!bInventoryWeaponReady)
        {ConfigureMuzzleAttachment(TEXT("false"));return;}
        const bool Zhiming=Variant==SniperSuppressorAssets::Zhiming;
        auto* Part=LoadObject<UStaticMesh>(nullptr,Zhiming?SniperSuppressorAssets::ZhimingMesh:SniperSuppressorAssets::MeshPath);
        if(!Part||!AKMViewmodel||!AKMViewmodel->GetSkeletalMeshAsset())return;
        if(!MuzzleAttachment)
        {
            MuzzleAttachment=NewObject<UStaticMeshComponent>(this,TEXT("SniperMuzzle"));
            MuzzleAttachment->SetupAttachment(AKMViewmodel,TEXT("WPN_root"));
            MuzzleAttachment->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            MuzzleAttachment->SetCastShadow(false);MuzzleAttachment->bReceivesDecals=false;
            MuzzleAttachment->SetVisibleInRayTracing(false);MuzzleAttachment->SetAffectDistanceFieldLighting(false);MuzzleAttachment->SetAffectDynamicIndirectLighting(false);
            MuzzleAttachment->SetCullDistance(4500.f);
            MuzzleAttachment->RegisterComponent();
        }
        MuzzleAttachment->EmptyOverrideMaterials();MuzzleAttachment->SetStaticMesh(Part);
        MuzzleAttachment->SetOnlyOwnerSee(AKMViewmodel->bOnlyOwnerSee);
        MuzzleAttachment->SetFirstPersonPrimitiveType(AKMViewmodel->FirstPersonPrimitiveType);
        const bool bSVCH=SVCHWeaponAssets::Matches(AKMViewmodel);
        const FVector Forward=FVector::RightVector;
        // Both SK_SVD_ModularStock and SK_SVCH_RealFoldingSights share the same 5.00° rolled WPN_root;
        // SVCHWeaponAssets::SightUp zeroes that roll so both KRS-338H and ZM-762S sit 0.00° upright on both rifles.
        const FVector Up=SVCHWeaponAssets::SightUp;
        // Both SVD and SVCh hide their split factory muzzle section and seat directly onto the bare barrel crown:
        // upgraded KRS-338H (-6.5 mm reflex collar) and ZM-762S (-7.0 mm tapered sleeve) clear SVD's front sight block with zero gap.
        const FVector Seat=bSVCH?SVCHWeaponAssets::MuzzleMount:SVDAttachments::MuzzleMount;
        MuzzleAttachment->SetRelativeTransform(FTransform(FRotationMatrix::MakeFromXZ(Forward,Up).ToQuat(),Seat,FVector(.01f)));
        MuzzleAttachment->SetVisibility(true);
        SVDAttachments::FactorySections(AKMViewmodel,TEXT("FactoryMuzzle"),false);
        SVCHWeaponAssets::FactoryMuzzle(AKMViewmodel,false);
        MuzzleLocalAxis=FVector::ForwardVector;
        MuzzleLocalTip=FVector(Zhiming?SniperSuppressorAssets::ZhimingTipCM:SniperSuppressorAssets::TipCM,0,0);
        if(const auto* Tip=Part->FindSocket(TEXT("Muzzle")))MuzzleLocalTip=Tip->RelativeLocation;
        MuzzleVariant=Variant;
        return;
    }
    if (IsRSH12Weapon())
    {
        const bool Enabled = bInventoryWeaponReady && RSH12MuzzleAssets::Supports(Variant);
        SuppressedFireSound = LoadObject<USoundBase>(nullptr, PistolAudioAssets::Suppressed);
        if (!Enabled)
        {
            if (MuzzleAttachment) { MuzzleAttachment->DestroyComponent(); MuzzleAttachment = nullptr; }
            MuzzleVariant.Reset();
            return;
        }
        if (!AKMViewmodel || !AKMViewmodel->GetSkeletalMeshAsset()) return;
        auto* FittedMuzzleMesh = LoadObject<UStaticMesh>(nullptr, RSH12MuzzleAssets::FittedMeshPath(Variant));
        if (!FittedMuzzleMesh) { UE_LOG(LogTemp, Error, TEXT("RSH12 muzzle asset is missing: %s"), *Variant); return; }
        if (!MuzzleAttachment)
        {
            MuzzleAttachment = NewObject<UStaticMeshComponent>(this, TEXT("RSH12MuzzleAttachment"));
            MuzzleAttachment->SetupAttachment(AKMViewmodel, TEXT("WPN_root"));
            MuzzleAttachment->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            MuzzleAttachment->SetCastShadow(false);
            MuzzleAttachment->bReceivesDecals = false;
            MuzzleAttachment->SetVisibleInRayTracing(false);
            MuzzleAttachment->SetAffectDistanceFieldLighting(false);
            MuzzleAttachment->SetAffectDynamicIndirectLighting(false);
            MuzzleAttachment->SetCullDistance(4500.f);
            MuzzleAttachment->RegisterComponent();
        }
        MuzzleAttachment->EmptyOverrideMaterials();
        MuzzleAttachment->SetStaticMesh(FittedMuzzleMesh);
        MuzzleAttachment->SetOnlyOwnerSee(AKMViewmodel->bOnlyOwnerSee);
        MuzzleAttachment->SetFirstPersonPrimitiveType(AKMViewmodel->FirstPersonPrimitiveType);
        MuzzleAttachment->SetRelativeTransform(RSH12MuzzleAssets::Mount());
        MuzzleAttachment->SetVisibility(true);
        MuzzleLocalTip = FVector(RSH12MuzzleAssets::TipLengthCM(Variant), 0.f, 0.f);
        if (const auto* MuzzleSocket = FittedMuzzleMesh->FindSocket(TEXT("Muzzle")))
            MuzzleLocalTip = MuzzleSocket->RelativeLocation;
        MuzzleLocalAxis = FVector::ForwardVector;
        MuzzleVariant = Variant;
        return;
    }
    if (Variant == CommonHK416Parts::Suppressor)
    {
        const bool bSilentHunterActive = IsHK416Weapon()
            && ((AKMViewmodel && AKMViewmodel->GetSkeletalMeshAsset()) ? HK416SilentHunter::InstalledOn(AKMViewmodel) : bHK416SilentHunterInstalled);
        if (!bInventoryWeaponReady || bSilentHunterActive)
        { ConfigureMuzzleAttachment(TEXT("false")); return; }
        if (!IsHK416Weapon() && !IsPitViperWeapon() && !bUseQBZ191 && MuzzleVariant == Variant && MuzzleAttachment && MuzzleAttachment->GetStaticMesh())
        { MuzzleAttachment->SetVisibility(true); SVCHWeaponAssets::FactoryMuzzle(AKMViewmodel, false); return; }
        auto* SuppressorMesh = LoadObject<UStaticMesh>(nullptr, *CommonHK416Parts::MeshPath(ActiveInventoryWeaponDefinition, Variant));
        if (!SuppressorMesh) { UE_LOG(LogTemp, Error, TEXT("Multi-caliber suppressor: missing fitted part for %s"), *ActiveInventoryWeaponDefinition); return; }
        // The 715 uses its measured +X-forward muzzle interface. Other hosts
        // retain their normal suppressor's barrel parent and factory visibility.
        ConfigureMuzzleAttachment(bUseDanWesson715 ? FString(DanWesson715FittedParts::Brake) : FString(TEXT("true")));
        if (!MuzzleAttachment || !MuzzleAttachment->IsVisible()) return;
        if (!IsHK416Weapon())
        {
            FVector Inlet = FVector::ZeroVector;
            if (AKMSoviet::Matches(AKMViewmodel)) Inlet = AkmMultiCaliberInlet;
            else if (bUseQBZ191) Inlet = FVector(.0759f, 50.0835f, 6.0775f);
            const FTransform Interface(FRotationMatrix::MakeFromXZ(MuzzleLocalAxis, FVector::UpVector).ToQuat(), Inlet);
            MuzzleAttachment->SetRelativeTransform(Interface * MuzzleAttachment->GetRelativeTransform());
        }
        MuzzleAttachment->EmptyOverrideMaterials(); MuzzleAttachment->SetStaticMesh(SuppressorMesh);
        const auto* Tip = SuppressorMesh->FindSocket(TEXT("Muzzle"));
        const auto* Guide = SuppressorMesh->FindSocket(TEXT("AimGuide"));
        if (Tip && Guide)
        {
            MuzzleLocalTip = Tip->RelativeLocation;
            MuzzleLocalAxis = (Guide->RelativeLocation - Tip->RelativeLocation).GetSafeNormal();
        }
        MuzzleVariant = Variant;
        return;
    }
    if (IsHK416Weapon())
    {
        const bool bSilentHunter=(AKMViewmodel && AKMViewmodel->GetSkeletalMeshAsset())?HK416SilentHunter::InstalledOn(AKMViewmodel):bHK416SilentHunterInstalled;
        const bool Enabled=!bSilentHunter&&bInventoryWeaponReady&&(Variant==TEXT("true")||Variant==TEXT("tactical_suppressor")||Variant==SuppressorAssets::VexHeavyId||Variant==TEXT("brake")||Variant==TEXT("titanium_brake"));
        MuzzleAttachment=HK416Attachments::Configure(this,AKMViewmodel,MuzzleAttachment,Variant==TEXT("true")?TEXT("suppressor"):Variant,Enabled);
        HK416Attachments::FactorySections(AKMViewmodel,TEXT("FactoryMuzzle"),!Enabled);
        MuzzleVariant=Enabled?Variant:FString();
        if (Enabled&&MuzzleAttachment&&MuzzleAttachment->GetStaticMesh())
        {
            const auto* Tip=MuzzleAttachment->GetStaticMesh()->FindSocket(TEXT("Muzzle"));
            const auto* Guide=MuzzleAttachment->GetStaticMesh()->FindSocket(TEXT("AimGuide"));
            if (Tip&&Guide) { MuzzleLocalTip=Tip->RelativeLocation;MuzzleLocalAxis=(Guide->RelativeLocation-Tip->RelativeLocation).GetSafeNormal(); }
        }
        return;
    }

    if (bUseDanWesson715)
    {
        MuzzleAttachment = DanWesson715FittedParts::Configure(this, AKMViewmodel,
            MuzzleAttachment, Variant, bInventoryWeaponReady, true);
        MuzzleVariant = MuzzleAttachment && MuzzleAttachment->IsVisible() ? Variant : FString();
        MuzzleLocalAxis = FVector::ForwardVector;
        MuzzleLocalTip = DanWesson715FittedParts::MuzzleTip(MuzzleVariant);
        return;
    }
    if (bUseM1911) { SetM1911Muzzle(Variant); return; }
    const bool bASH12Tactical = bUseASH12 && Variant == TEXT("ash12_tactical_suppressor");
    const bool bASH12Brake = bUseASH12 && Variant == TEXT("ash12_tactical_brake");
    const bool bPKM=PKMLowpolyWeaponAssets::Matches(AKMViewmodel);
    const bool bSVD=SVDWeaponAssets::Matches(AKMViewmodel);
    const bool bLMG201=LMG201WeaponAssets::Matches(AKMViewmodel);
    const bool bVexSupported=SuppressorAssets::IsVexHeavy(Variant);
    const bool Valid=(bUseQBZ191&&(Variant==QBZ191Obsidian::Crown||Variant==QBZ191Argent::Crown))||bASH12Tactical||bASH12Brake||bVexSupported||Variant==TEXT("true")||Variant==TEXT("tactical_suppressor")||Variant==TEXT("brake")||Variant==TEXT("titanium_brake");
    if (bSVD || A762WeaponAssets::Matches(AKMViewmodel) || bPKM || bLMG201)
    {
        const bool Enabled=Valid&&bInventoryWeaponReady;
        if (Enabled)
        {
            const FString Key=Variant==TEXT("true")?TEXT("suppressor"):Variant;
            const FString Path=bSVD?SVDAttachments::MeshPath(Key):bPKM?PKMAttachments::MeshPath(Key):LMG201WeaponAssets::Matches(AKMViewmodel)?LMG201WeaponAssets::AttachmentPath(Key):A762Attachments::MeshPath(Key);
            auto* Part=LoadObject<UStaticMesh>(nullptr,*Path);if (!Part) return;
            if (!MuzzleAttachment)
            {
                MuzzleAttachment=NewObject<UStaticMeshComponent>(this,TEXT("A762Muzzle"));MuzzleAttachment->SetupAttachment(AKMViewmodel,TEXT("WPN_root"));
                MuzzleAttachment->SetCollisionEnabled(ECollisionEnabled::NoCollision);MuzzleAttachment->SetCastShadow(false);MuzzleAttachment->bReceivesDecals=false;
                MuzzleAttachment->SetVisibleInRayTracing(false);MuzzleAttachment->SetAffectDistanceFieldLighting(false);MuzzleAttachment->SetAffectDynamicIndirectLighting(false);
                MuzzleAttachment->RegisterComponent();
            }
            MuzzleAttachment->EmptyOverrideMaterials();MuzzleAttachment->SetStaticMesh(Part);
            // Authored generic muzzle contract: local -Y points to the outlet.
            MuzzleLocalAxis=-FVector::RightVector;
            const double Length=Key==SuppressorAssets::VexHeavyId?20.0:Key==TEXT("tactical_suppressor")?18.62:Key==TEXT("suppressor")?18.6:Key==TEXT("brake")?6.8:7.25;
            MuzzleLocalTip=MuzzleLocalAxis*Length;
            if(const auto* Tip=Part->FindSocket(TEXT("Muzzle")))MuzzleLocalTip=Tip->RelativeLocation;
            MuzzleAttachment->SetRelativeTransform(FTransform(FQuat(FVector::UpVector,PI),bSVD?SVDAttachments::MuzzleMount:bPKM?PKMAttachments::MuzzleMount:LMG201WeaponAssets::Matches(AKMViewmodel)?LMG201WeaponAssets::MuzzleMount:A762WeaponAssets::MuzzleMount,FVector(.01f)));
        }
        if(bSVD)SVDAttachments::FactorySections(AKMViewmodel,TEXT("FactoryMuzzle"),!Enabled);
        MuzzleVariant=Enabled?Variant:FString();if (MuzzleAttachment) MuzzleAttachment->SetVisibility(Enabled);
        if (auto* Rifle=AKMViewmodel->GetSkeletalMeshAsset()) if (const auto* Render=Rifle->GetResourceForRendering())
            for(int32 L=0;L<Render->LODRenderData.Num();++L)for(int32 S=0;S<Render->LODRenderData[L].RenderSections.Num();++S)
            {
                const int32 M=Render->LODRenderData[L].RenderSections[S].MaterialIndex;
                if ((LMG201WeaponAssets::Matches(AKMViewmodel)&&Rifle->GetMaterials()[M].MaterialSlotName.ToString().StartsWith(TEXT("M_LMG201_FactoryMuzzle"))) || Rifle->GetMaterials()[M].MaterialSlotName==TEXT("M_A762_Flash_Hider") || (bPKM&&Rifle->GetMaterials()[M].MaterialSlotName.ToString().Contains(TEXT("__FactoryMuzzle")))) AKMViewmodel->ShowMaterialSection(M,S,!Enabled,L);
            }
        return;
    }
    if(bUseQBZ191){
        const bool Enabled=Valid&&bInventoryWeaponReady;
        const FString Key=Variant==TEXT("true")?TEXT("suppressor"):Variant;
        MuzzleAttachment=QBZ191Attachments::ConfigureFitted(this,AKMViewmodel,MuzzleAttachment,Key,Enabled);
        MuzzleVariant=Enabled?Variant:TEXT("");
        if(Enabled&&MuzzleAttachment){
            const auto Bounds=MuzzleAttachment->GetStaticMesh()->GetBounds();
            MuzzleLocalAxis=FVector::RightVector;
            MuzzleLocalTip=FVector(.0759f,Bounds.Origin.Y+Bounds.BoxExtent.Y,6.0775f);
        }
        if(auto* Rifle=AKMViewmodel->GetSkeletalMeshAsset())if(const auto* Render=Rifle->GetResourceForRendering())
            for(int32 L=0;L<Render->LODRenderData.Num();++L)for(int32 S=0;S<Render->LODRenderData[L].RenderSections.Num();++S){
                const int32 M=Render->LODRenderData[L].RenderSections[S].MaterialIndex;
                if(Rifle->GetMaterials().IsValidIndex(M)&&Rifle->GetMaterials()[M].MaterialSlotName.ToString().Contains(TEXT("Flash_Hider")))AKMViewmodel->ShowMaterialSection(M,S,!Enabled,L);
            }
        return;
    }
    if(AKMSoviet::Matches(AKMViewmodel)){
        const bool Enabled=Valid&&bInventoryWeaponReady;const FString Key=Variant==TEXT("true")?TEXT("suppressor"):Variant;
        MuzzleAttachment=AKMAttachment::Configure(this,AKMViewmodel,MuzzleAttachment,*Key,Enabled);
        MuzzleVariant=Enabled?Variant:TEXT("");
        if(Enabled&&MuzzleAttachment){const auto B=MuzzleAttachment->GetStaticMesh()->GetBounds();MuzzleLocalAxis=FVector::RightVector;MuzzleLocalTip=FVector(AKMSoviet::Muzzle.X*100.f,B.Origin.Y+B.BoxExtent.Y,AKMSoviet::Muzzle.Z*100.f);}
        return;
    }
    const FString Desired=Valid&&bUsingM4Infima&&bInventoryWeaponReady?Variant:TEXT("");
    auto* Rifle=AKMViewmodel->GetSkeletalMeshAsset();if(!Rifle)return;
    const bool bSVCH=SVCHWeaponAssets::Matches(AKMViewmodel);
    if(!Desired.IsEmpty())
    {
        const FString Key=Desired==TEXT("true")?TEXT("suppressor"):Desired;
        const bool bASH12UpgradedBrake=bUseASH12&&MuzzleBrakeAssets::IsUpgradedKey(Key);
        const bool bASH12UpgradedSup=bUseASH12&&SuppressorAssets::IsUpgradedKey(Key);
        const FString Path=bUseM16?M16Attachments::MeshPath(Key):bASH12Tactical?ASH12WeaponAssets::TacticalSuppressorMeshPath:
            bASH12Brake?ASH12WeaponAssets::TacticalBrakeMeshPath:
            bASH12UpgradedBrake?MuzzleBrakeAssets::MeshPathForFamily(TEXT("ASH12"),Key):
            bASH12UpgradedSup?SuppressorAssets::MeshPathForFamily(TEXT("ASH12"),Key):
            MuzzleBrakeAssets::IsUpgradedKey(Key)?MuzzleBrakeAssets::MeshPathForFamily(TEXT("Rifle"),Key):
            SuppressorAssets::IsUpgradedKey(Key)?SuppressorAssets::MeshPathForFamily(TEXT("Rifle"),Key):
            Key==TEXT("tactical_suppressor")?TacticalSuppressorAssets::MeshPath(TEXT("M4")):TEXT("/Game/Weapons/M4MuzzlesV1/SM_M4_")+Key;
        auto* MuzzleMesh=LoadObject<UStaticMesh>(nullptr,*Path);if(!MuzzleMesh){UE_LOG(LogTemp,Error,TEXT("MUZZLE: missing %s"),*Path);return;}
        if(!MuzzleAttachment){MuzzleAttachment=NewObject<UStaticMeshComponent>(this,TEXT("M4MuzzleAttachment"));MuzzleAttachment->SetupAttachment(AKMViewmodel,TEXT("WPN_root"));MuzzleAttachment->SetCollisionEnabled(ECollisionEnabled::NoCollision);MuzzleAttachment->SetCastShadow(false);MuzzleAttachment->bReceivesDecals=false;MuzzleAttachment->SetVisibleInRayTracing(false);MuzzleAttachment->SetAffectDistanceFieldLighting(false);MuzzleAttachment->SetAffectDynamicIndirectLighting(false);MuzzleAttachment->RegisterComponent();}
        if(MuzzleAttachment->GetStaticMesh()!=MuzzleMesh)MuzzleAttachment->EmptyOverrideMaterials();
        MuzzleAttachment->SetStaticMesh(MuzzleMesh);
        const auto B=MuzzleMesh->GetBounds();int32 Axis=0;if(B.BoxExtent.Y>B.BoxExtent.X)Axis=1;if(B.BoxExtent.Z>B.BoxExtent[Axis])Axis=2;
        MuzzleLocalAxis=FVector::ZeroVector;MuzzleLocalAxis[Axis]=B.Origin[Axis]>=0?1.f:-1.f;
        MuzzleLocalTip=MuzzleLocalAxis*(FMath::Abs(B.Origin[Axis])+B.BoxExtent[Axis]);
        if(bASH12Tactical||bASH12Brake||bASH12UpgradedBrake||bASH12UpgradedSup)
        {
            MuzzleLocalAxis=FVector::ForwardVector;
            MuzzleLocalTip=FVector(bASH12UpgradedBrake?MuzzleBrakeAssets::TipLengthCM(TEXT("ue_ash12"),Key):bASH12UpgradedSup?SuppressorAssets::TipLengthCM(TEXT("ue_ash12"),Key):bASH12Brake?ASH12WeaponAssets::TacticalBrakeLengthCM:ASH12WeaponAssets::TacticalSuppressorLengthCM,0.f,0.f);
        }
        if(const auto* Tip=MuzzleMesh->FindSocket(TEXT("Muzzle")))MuzzleLocalTip=Tip->RelativeLocation;
        const auto& Ref=Rifle->GetRefSkeleton();
        auto Bone=[&](const TCHAR* Name){FTransform T=FTransform::Identity;for(int32 I=Ref.FindBoneIndex(Name);I!=INDEX_NONE;I=Ref.GetParentIndex(I))T=T*Ref.GetRefBonePose()[I];return T;};
        const auto Root=Bone(TEXT("WPN_root")),Rear=Bone(TEXT("WPN_RearSight")),Front=Bone(TEXT("WPN_FrontSight")),Muzzle=Bone(TEXT("WPN_SOCKET_Muzzle"));
        const FVector Forward=bSVCH?Root.TransformVectorNoScale(SVCHWeaponAssets::FrontSight-SVCHWeaponAssets::RearSight).GetSafeNormal():bUseM16?Root.GetRotation().GetAxisY():(Front.GetLocation()-Rear.GetLocation()).GetSafeNormal();
        const FVector Up=bSVCH?Root.TransformVectorNoScale(SVCHWeaponAssets::SightUp).GetSafeNormal():bUseM16?Root.GetRotation().GetAxisZ():Rear.GetRotation().GetAxisZ();
        const FQuat SourceFrame=FRotationMatrix::MakeFromXZ(MuzzleLocalAxis,FVector::UpVector).ToQuat();
        const FQuat TargetFrame=FRotationMatrix::MakeFromXZ(Forward,Up).ToQuat();
        // Measured from the current export's factory flash-hider rear rim to its socket.
        const float BackOffset=bUseASH12?ASH12WeaponAssets::MuzzleBackOffset:4.83633f;
        // M16 attachments replace the factory hider at its actual rear bore
        // centre. Astral Orrery's compensator-free square crown sits 3.70 cm ahead.
        const FVector M16MuzzleBase = Bone(M16WeaponAssets::MuzzleMountBone).GetLocation()
            + (M16AstralOrrery::InstalledOn(AKMViewmodel) ? Forward * M16AstralOrrery::MuzzleForwardOffsetCM : FVector::ZeroVector);
        const FVector MountLocation=bSVCH?Root.TransformPosition(SVCHWeaponAssets::MuzzleMount):bUseM16?M16MuzzleBase:Muzzle.GetLocation()-Forward*BackOffset;
        const FTransform Mount(TargetFrame*SourceFrame.Inverse(),MountLocation,FVector::OneVector);
        MuzzleAttachment->SetRelativeTransform(Mount.GetRelativeTransform(Root));
    }
    MuzzleVariant=Desired;if(MuzzleAttachment)MuzzleAttachment->SetVisibility(!Desired.IsEmpty());
    if(const auto* Render=Rifle->GetResourceForRendering())for(int32 L=0;L<Render->LODRenderData.Num();++L)for(int32 S=0;S<Render->LODRenderData[L].RenderSections.Num();++S)
    {
        const int32 M=Render->LODRenderData[L].RenderSections[S].MaterialIndex;
        if(Rifle->GetMaterials().IsValidIndex(M))
        {
            const FString Slot=Rifle->GetMaterials()[M].MaterialSlotName.ToString();
            const bool FactoryMuzzle=bSVCH?Slot==TEXT("SVCH_FactoryMuzzle"):bUseM16?Slot==M16WeaponAssets::MuzzleMaterialSlot:Slot.Contains(TEXT("Flash_Hider"));
            if(FactoryMuzzle)AKMViewmodel->ShowMaterialSection(M,S,Desired.IsEmpty(),L);
        }
    }
}
FTransform AFPSGAMECharacter::GetNativeMuzzleTransform() const { return GetNativeMuzzleTransform(false); }

FTransform AFPSGAMECharacter::GetNativeMuzzleTransform(bool bVisual) const
{
    FVector Position,Forward;
    const USceneComponent* Anchor=nullptr;
    if(!MuzzleVariant.IsEmpty()&&MuzzleAttachment)
    {
        Anchor=MuzzleAttachment;
        Position=Anchor->GetComponentTransform().TransformPosition(MuzzleLocalTip);
        Forward=Anchor->GetComponentQuat().RotateVector(MuzzleLocalAxis);
        if(!bVisual && bUseQBZ191)
        {
            if(MuzzleVariant==QBZ191Obsidian::Crown||MuzzleVariant==QBZ191Argent::Crown)
            {
                Position=AKMViewmodel->GetSocketLocation(TEXT("WPN_SOCKET_Muzzle"));
                Forward=AKMViewmodel->GetSocketQuaternion(TEXT("WPN_SOCKET_Muzzle")).GetAxisY();
                if(FVector::DotProduct(Forward,FirstPersonCamera->GetForwardVector())<0)Forward=-Forward;
            }
            else if(QBZ191Argent::On(AKMViewmodel))
                Position-=AKMViewmodel->GetSocketTransform(TEXT("WPN_root")).TransformVector(FVector(0,QBZ191Argent::DisplayOffset(MuzzleVariant),0));
            else if(QBZ191Obsidian::On(AKMViewmodel))
                Position-=AKMViewmodel->GetSocketTransform(TEXT("WPN_root")).TransformVector(FVector(0,QBZ191Obsidian::DisplayOffset(MuzzleVariant),0));
        }
        // Only the mesh was translated. Keep shot and clearance queries on
        // their original attachment outlet as the animated weapon moves.
        if (!bVisual && ActiveInventoryWeaponDefinition==AKMRedRidge::Weapon && AKMRedRidge::InstalledOn(AKMViewmodel))
        {
            const FVector VisualOffset=Anchor->GetRelativeLocation()-NativeAkmPartLocation(MuzzleVariant);
            Position-=AKMViewmodel->GetSocketTransform(TEXT("WPN_root")).TransformVector(VisualOffset);
        }
    }
    else
    {
        if(IsM24Weapon())Position=M24Attachments::BareMuzzle(AKMViewmodel);
        else if(bUseM16)Position=AKMViewmodel->GetSocketTransform(M16WeaponAssets::MuzzleMountBone).TransformPosition(FVector(0.f,M16WeaponAssets::FactoryMuzzleLengthCM*.01f,0.f));
        else if(IsSaiga12KWeapon())Position=AKMViewmodel->GetSocketTransform(TEXT("WPN_root")).TransformPosition(Saiga12KWeaponAssets::Muzzle);
        else if(AKMSoviet::Matches(AKMViewmodel))
        {
            if(!bVisual || !AKMRedRidge::VisualMuzzleSeat(AKMViewmodel,Position))
                Position=AKMViewmodel->GetSocketTransform(TEXT("WPN_root")).TransformPosition(AKMSoviet::Muzzle);
        }
        // The SVCh carries its own measured muzzle: the shared WPN_SOCKET_Muzzle bone
        // keeps the SVD's baked position.
        else if(SVCHWeaponAssets::Matches(AKMViewmodel))Position=AKMViewmodel->GetSocketTransform(TEXT("WPN_root")).TransformPosition(SVCHWeaponAssets::MuzzlePoint);
        else Position=AKMViewmodel->GetSocketLocation(TEXT("WPN_SOCKET_Muzzle"));
        if(bUseM16)Forward=AKMViewmodel->GetSocketQuaternion(M16WeaponAssets::MuzzleMountBone).GetAxisY();
        else if(IsSaiga12KWeapon())Forward=AKMViewmodel->GetSocketTransform(TEXT("WPN_root")).TransformVectorNoScale(Saiga12KWeaponAssets::Front-Saiga12KWeaponAssets::Rear).GetSafeNormal();
        else if(M249WeaponAssets::Matches(AKMViewmodel))Forward=AKMViewmodel->GetSocketTransform(TEXT("WPN_root")).TransformVectorNoScale(M249WeaponAssets::IronFrontSight-M249WeaponAssets::IronRearSight).GetSafeNormal();
        else if(IsM24Weapon()||IsPistolWeapon()||IsTubeShotgunWeapon())Forward=(AKMViewmodel->GetSocketLocation(TEXT("WPN_FrontSight"))-AKMViewmodel->GetSocketLocation(TEXT("WPN_RearSight"))).GetSafeNormal();
        else if(SVCHWeaponAssets::Matches(AKMViewmodel))Forward=AKMViewmodel->GetSocketTransform(TEXT("WPN_root")).TransformVectorNoScale(SVCHWeaponAssets::FrontSight-SVCHWeaponAssets::RearSight).GetSafeNormal();
        else
        {
            Forward=AKMViewmodel->GetSocketQuaternion(TEXT("WPN_SOCKET_Muzzle")).GetAxisY();
            if(FVector::DotProduct(Forward,FirstPersonCamera->GetForwardVector())<0)Forward=-Forward;
        }
        if(bVisual&&bUseQBZ191&&QBZ191Argent::On(AKMViewmodel))
            Position+=AKMViewmodel->GetSocketTransform(TEXT("WPN_root")).TransformVector(FVector(0,QBZ191Argent::FactoryCapShift,0));
        if(bVisual&&bUseQBZ191&&QBZ191Obsidian::On(AKMViewmodel))
            Position+=AKMViewmodel->GetSocketTransform(TEXT("WPN_root")).TransformVector(FVector(0,QBZ191Obsidian::FactoryCapShift,0));
        // The long RoseLine shell is cosmetic. Follow the authored art frame for FX only.
        if(bVisual && bUseASH12 && ASH12Eclipse::RoseOn(AKMViewmodel))
        {
            const FTransform Rear=AKMViewmodel->GetSocketTransform(TEXT("WPN_RearSight"));
            const FVector Axis=AKMViewmodel->GetSocketLocation(TEXT("WPN_FrontSight"))-Rear.GetLocation();
            if(!Axis.IsNearlyZero())
            {
                const FQuat ArtFrame=FRotationMatrix::MakeFromXZ(Axis,Rear.GetRotation().GetAxisZ()).ToQuat();
                Position=Rear.GetLocation()+ArtFrame.RotateVector(FVector(84.88,-.035,-9.1))*AKMViewmodel->GetComponentScale().GetAbsMax();
                Forward=Axis.GetSafeNormal();
            }
        }
        else if(HK416SilentHunter::InstalledOn(AKMViewmodel))
            Position+=Forward*HK416SilentHunter::MuzzleForwardOffsetCM;
        else if(HK416HeavyHydraulic::InstalledOn(AKMViewmodel))
            Position+=Forward*HK416HeavyHydraulic::MuzzleForwardOffsetCM;
        else if(PitViperVenomBite::LongOn(AKMViewmodel))
            Position+=Forward*PitViperVenomBite::MuzzleShift(AKMViewmodel);
        else if(M1911DeadeyeBounty::InstalledOn(AKMViewmodel))
            Position+=Forward*M1911DeadeyeBounty::MuzzleOffsetCM;
        else if(M1911SplitBolt::InstalledOn(AKMViewmodel))
            Position+=Forward*M1911SplitBolt::OptionBMuzzleOffsetCM;
    }
    return FTransform(Forward.Rotation(),Position);
}
float AFPSGAMECharacter::GetShotgunPelletSpreadMultiplier() const
{
    return IsShotgunWeapon()?ShotgunPelletSpreadMultiplier:1.f;
}
bool AFPSGAMECharacter::HasShotgunDuckbill() const
{
    // Gameplay follows the saved/equipped recipe, including server pawns
    // without loaded cosmetic meshes. Switching/removing the part clears it.
    return IsShotgunWeapon()&&bShotgunDuckbillInstalled;
}
FTransform AFPSGAMECharacter::GetEffectiveMuzzleTransform() const { return GetEffectiveMuzzleTransform(false); }

FTransform AFPSGAMECharacter::GetEffectiveMuzzleTransform(bool bVisual) const
{
    FTransform Frame=GetNativeMuzzleTransform(bVisual);
    const USceneComponent* Anchor=!MuzzleVariant.IsEmpty()?MuzzleAttachment.Get():nullptr;
    if(const auto* Body=FindComponentByClass<UFPSPlayerBodyComponent>();Body&&Body->IsThirdPersonViewEnabled())
    {
        FTransform WorldFrame;
        if(Body->ResolveWorldWeaponFrame(AKMViewmodel,Anchor,Frame,WorldFrame))Frame=WorldFrame;
    }
    return Frame;
}
FVector AFPSGAMECharacter::GetEffectiveMuzzleLocation() const
{return GetEffectiveMuzzleTransform().GetLocation();}
FVector AFPSGAMECharacter::GetEffectiveMuzzleForward() const
{return GetEffectiveMuzzleTransform().GetRotation().GetAxisX();}
