#include "TacticalDeviceComponent.h"
#include "Throwables/FPSThrowableComponent.h"
#include "../WorldGeneration/VillageOilCarry.h"
#include "TacticalDeviceVariants.h"
#include "RedLaserAssets.h"
#include "OverUnder725Fittings.h"
#include "RailLockAssets.h"
#include "ASH12DirectFit.h"
#include "M4EnergyAccelerator.h"
#include "M4FrostArcane.h"
#include "HK416WeaponAssets.h"
#include "HK416Attachments.h"
#include "HK416SilentHunter.h"
#include "HK416SilentHunterPulseComponent.h"
#include "HK416HeavyHydraulic.h"
#include "QBZ191Obsidian.h"
#include "G18WeaponAssets.h"
#include "PitViper2011WeaponAssets.h"
#include "LMG201Attachments.h"
#include "M249TacticalSeat.h"
#include "M249WeaponAssets.h"
#include "A762Attachments.h"
#include "A762Amethyst.h"
#include "A762EMRail.h"
#include "SVDAttachments.h"
#include "SVCHWeaponAssets.h"
#include "PKMAttachments.h"
#include "WeaponBipodDeploymentComponent.h"
#include "../FPSGAMECharacter.h"
#include "PistolDualWieldComponent.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Items/FPSPotionUseComponent.h"
#include "M16Attachments.h"
#include "M16DawnVerdict.h"
#include "M16AstralOrrery.h"
#include "M24Attachments.h"
#include "AKMSovietCalibration.h"
#include "AKMRedRidge.h"
#include "AKMBodyExterior.h"
#include "GunsmithSystem.h"
#include "DanWesson715WeaponAssets.h"
#include "RSH12TacticalAssets.h"
#include "Engine/GameInstance.h"
#include "GameFramework/PlayerController.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Camera/CameraComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshSocket.h"
#include "Engine/SkeletalMesh.h"
#include "Materials/MaterialInterface.h"
#include "Engine/World.h"

namespace
{
bool ConsumableStowsTacticalEffects(const AActor* Owner,const USkeletalMeshComponent* Host)
{
    const auto* Use=Owner?Owner->FindComponentByClass<UFPSPotionUseComponent>():nullptr;
    if(!Use||!Use->IsStowingOffhand())return false;
    if(Use->IsTwoHanded())return true;
    // One-hand food/drinks stow only the equipped left pistol. Compare the
    // actual rig so the right gun and both of its tactical slots stay independent.
    const auto* Player=Cast<AFPSGAMECharacter>(Owner);
    return Player&&Player->HasOffhandPistol()&&Player->DualPistols->Hand(1).Mesh==Host;
}



FTransform Super90TacticalMount(const USkeletalMeshComponent* Mesh)
{
    const auto& Ref=Mesh->GetSkeletalMeshAsset()->GetRefSkeleton();
    FTransform Root=FTransform::Identity;
    for(int32 I=Ref.FindBoneIndex(TEXT("WPN_root"));I!=INDEX_NONE;I=Ref.GetParentIndex(I))Root=Root*Ref.GetRefBonePose()[I];
    const FQuat Forward=FRotationMatrix::MakeFromXZ(FVector(0,-1,0),FVector::UpVector).ToQuat();
    // Canonical underside assembly: +X follows the barrel, +Z faces the host.
    // The fitted bearing sits ahead of the foregrip; source emitter is the origin.
    const FTransform Seat(Forward,FVector(0,-32.f,-84.f));
    return Seat.GetRelativeTransform(Root);
}

FTransform OppositeTacticalMount(const FString& Family,const FTransform& Original)
{
    // Centimetres in each fitted mesh's authored frame. Pivots use paired host
    // surfaces, not an assumed origin or a negative mesh scale.
    // Source: SourceAssets/DualTactical20261008/authoring.json.
    FVector Pivot(-.015049f,0,7.799936f);
    if(Family==TEXT("AKM"))Pivot=FVector(.080003f,0,5.699731f);
    else if(Family==TEXT("M16"))Pivot=FVector(-.003821f,0,9.154936f);
    else if(Family==TEXT("A762"))Pivot=FVector(.056531f,0,6.199731f);
    else if(Family==TEXT("SVD"))Pivot=FVector(.003636f,0,5.699731f);
    else if(Family==TEXT("PKM"))Pivot=FVector(-.003824f,0,6.985000f);
    else if(Family==TEXT("LMG201"))Pivot=FVector(.080003f,0,4.585000f);
    const FQuat Turn(FVector::RightVector,PI);
    return FTransform(Turn,Pivot-Turn.RotateVector(Pivot))*Original;
}

/**
 * AKM modern chassis (black_falcon_chassis, R5 shell): flat picatinny rails take the
 * M4 DualFit clamps. Each clamp's flat bearing face (M4 mesh x=2.2937, facing -X)
 * is seated on a rail tooth face in the AKM WPN_root art frame (cm). Forward (+Y)
 * is preserved, so Emitter->AimGuide stays parallel to the bore after the turn.
 * Primary: lower rail (face z=.76), clamp centre y=43, ahead of every AKM foregrip
 * (they end at y<=35.75). Secondary: right/-X rail (face x=-3.09, z=4.10), y=42.
 * Pad centres per kind come from the saved DualFit meshes; side 2 pads sit 0.4 cm
 * higher. Check: Work/AKMModernChassis20261204/fit_check.py (0 crossings).
 */
FTransform AKMModernChassisMount(const FString& Kind,bool RightRail)
{
    const bool Flashlight=Kind==TEXT("flashlight");
    const double PadY=Kind==TacticalDeviceVariants::BlessedLaser?31.24774:Flashlight?31.90261:31.97367;
    const FVector Pad(2.2937,PadY,(Flashlight?7.60058:7.59994)+(RightRail?.4:0.));
    // Rows are the images of the clamp mesh axes: a proper rotation about the bore,
    // never a mirror. Lower: clamp -X -> +Z (up into the rail). Right: -X -> +X.
    const FMatrix Axes=RightRail
        ?FMatrix(FVector(-1.,0.,0.),FVector(0.,1.,0.),FVector(0.,0.,-1.),FVector::ZeroVector)
        :FMatrix(FVector(0.,0.,-1.),FVector(0.,1.,0.),FVector(1.,0.,0.),FVector::ZeroVector);
    constexpr double ContactGap=.002;
    const FVector Seat=RightRail
        ?FVector(AKMBlackFalcon::RightRailFaceX-ContactGap,42.,AKMBlackFalcon::RightRailCenterZ)
        :FVector(.08,43.,AKMBlackFalcon::LowerRailFaceZ-ContactGap);
    const FQuat Rotation=Axes.ToQuat();
    // Same positive 0.01 scale as the factory DualFit mounts (WPN_root carries 100x).
    return FTransform(Rotation,(Seat-Rotation.RotateVector(Pad))*.01,FVector(.01));
}

/**
 * M16A2 single underside Picatinny tactical mount (factory & Dawn Verdict):
 * replaces legacy round-handguard barrel-wrap clamp rings with clean M4 DualFit
 * rail clamps seated flush on the bottom rail ahead of every M16 foregrip
 * (foregrips end at Y<=34.86 cm; device centres at Y=44.5 cm, clearing front cap at 54 cm).
 * Clamp -X bearing face turns to +Z (up into bottom rail); +Y forward is preserved
 * (proper rotation det=+1, never mirrored) so Emitter->AimGuide stays parallel to the bore.
 */
FTransform M16BottomRailMount(const FString& Kind,const USkeletalMeshComponent* Rifle)
{
    const bool Flashlight=Kind==TEXT("flashlight");
    const double PadY=(Kind==TacticalDeviceVariants::BlessedLaser||Kind==SecondaryShield::Id)?31.24774:Flashlight?31.90261:31.97367;
    const FVector Pad(2.2937,PadY,Flashlight?7.60058:7.59994);
    const FMatrix Axes(FVector(0.,0.,-1.),FVector(0.,1.,0.),FVector(1.,0.,0.),FVector::ZeroVector);
    constexpr double ContactGap=.002;
    const double RailFaceZ=(M16DawnVerdict::InstalledOn(Rifle)||M16AstralOrrery::InstalledOn(Rifle))?M16AstralOrrery::BottomRailFaceZCM:6.32;
    const FVector Seat(-.003821,44.5,RailFaceZ-ContactGap);
    const FQuat Rotation=Axes.ToQuat();
    return FTransform(Rotation,(Seat-Rotation.RotateVector(Pad))*.01,FVector(.01));
}

// Fitted FBXs include the clamp and both optical sockets. Solve one rigid transform
// per seat so the lens, beam and geometry stay in the same frame, including F6.
struct FDeviceSeatOffsets
{
    FVector Red;
    FVector Blessed;
    FVector Light;

    const FVector& ForKind(const FString& Id) const
    {
        return Id==TEXT("flashlight")?Light:Id==TacticalDeviceVariants::BlessedLaser?Blessed:Red;
    }
};

// A762 Contact R1. WPN_root art millimetres, read from the final UE rail and
// clamp geometry. A roll about the bore keeps the lens and guide together.
FTransform A762TacticalMount(const USkeletalMeshComponent* Rifle,const FString& Kind,bool Secondary)
{
    static const FDeviceSeatOffsets Factory1{{1.403688, 9.963272, -10.508053}, {1.215574, 15.158279, -10.388052}, {6.560191, -5.027008, -3.006006}};
    static const FDeviceSeatOffsets Factory2{{-0.283688, 9.963272, 128.508053}, {-0.095574, 15.158279, 128.388052}, {-5.440191, -5.027008, 121.006006}};
    static const FDeviceSeatOffsets EM1{{0.473688, 126.363272, -20.508053}, {0.540567, 131.558279, -20.388052}, {5.630191, 111.372992, -16.406006}};
    static const FDeviceSeatOffsets EM2{{0.646312, 126.363272, 118.508053}, {0.579433, 131.558279, 118.388052}, {-4.510191, 111.372992, 107.606006}};
    static const FDeviceSeatOffsets Crystal{{-68.948053, 132.963272, 56.156236}, {-68.828052, 138.158279, 56.344350}, {-61.446006, 117.972992, 50.999732}};
    const bool bBottom=A762Amethyst::InstalledOn(Rifle);
    const bool bEM=A762EMRail::InstalledOn(Rifle);
    const auto& Row=bBottom?Crystal:bEM?(Secondary?EM2:EM1):(Secondary?Factory2:Factory1);
    const double Roll=bBottom?UE_DOUBLE_HALF_PI:Secondary?UE_DOUBLE_PI:0.;
    return FTransform(FQuat(FVector::RightVector,Roll),Row.ForKind(Kind)*.001,FVector(.01));
}

// QBZ191 uses the same flat laser shoes across all five stations. The light
// keeps its left and right housings. All offsets are in the WPN_root art frame.
FTransform QBZ191TacticalMount(const USkeletalMeshComponent* Rifle,const FString& Kind,bool Secondary)
{
    static const FDeviceSeatOffsets Factory1{{-4.421717, 48.413269, -6.388058}, {-4.583238, 53.598145, -6.268055}, {3.804023, 51.423035, -6.880001}};
    static const FDeviceSeatOffsets Factory2{{5.196620, 48.413269, 132.628052}, {5.358139, 53.598145, 132.508057}, {-3.029132, 47.422974, 133.119995}};
    static const FDeviceSeatOffsets Carbon1{{0.293587, 48.463257, 9.641945}, {0.105469, 53.648132, 9.761948}, {8.450073, 51.473022, 9.150002}};
    static const FDeviceSeatOffsets Carbon2{{1.082412, 48.463257, 148.658051}, {1.270532, 53.648132, 148.538055}, {-7.074070, 47.472961, 149.149994}};
    static const FDeviceSeatOffsets Argent{{-68.820053, 148.463257, 53.256418}, {-68.700050, 154.148132, 53.444537}, {-69.311996, 149.973022, 45.099934}};
    const bool bBridge=QBZ191Argent::On(Rifle);
    const bool bCarbon=QBZ191Obsidian::On(Rifle);
    const FDeviceSeatOffsets& Row=bBridge?Argent:bCarbon?(Secondary?Carbon2:Carbon1):(Secondary?Factory2:Factory1);
    const double Roll=bBridge?UE_DOUBLE_HALF_PI:Secondary?UE_DOUBLE_PI:0.;
    return FTransform(FQuat(FVector::RightVector,Roll),Row.ForKind(Kind)*.001,FVector(.01));
}

// QJB-201 Contact R1 Dual-Side 5-Slot CNC MIL-STD-1913 Rails on V7 Forward Nose Shroud.
// Pure 180-deg roll about rail axis (0.80, 420.50, 36.50) mm keeps lens & emitter handedness intact.
FTransform LMG201TacticalMount(bool Secondary)
{
    return FTransform(FQuat(FVector::RightVector,Secondary?UE_DOUBLE_PI:0.),FVector(.0008,.4205,.0365),FVector(.01));
}

// AKM 3-body Direct R3 tactical stations (WPN_root art mm -> WPN_root 100x m, positive 0.01 scale):
// Body 0 (Factory AKM) : Right 3 o'clock CNC Figure-8 Barrel+Gas Clamp (-18.0, 402.0, 63.0) mm, roll=PI
// Body 1 (Fire Lance)  : Forward Lower CNC 5-slot rail (0.8, 432.0, -1.0) mm, roll=+PI/2
// Body 2 (Black Falcon): Slot 1 Lower rail (0.8, 430.0, 7.6) mm roll=+PI/2; Slot 2 Right rail (-30.9, 420.0, 41.0) mm roll=PI
FTransform AKMTacticalMount(const USkeletalMeshComponent* Rifle, bool Secondary)
{
    const bool bFalcon = AKMBlackFalcon::InstalledOn(Rifle);
    const bool bFireLance = !bFalcon && AKMRedRidge::InstalledOn(Rifle);
    if (bFalcon)
    {
        return Secondary
            ? FTransform(FQuat(FVector::RightVector, UE_DOUBLE_PI),      FVector(-.0309, .4200, .0410), FVector(.01))
            : FTransform(FQuat(FVector::RightVector, UE_DOUBLE_HALF_PI), FVector( .0008, .4300, .0076), FVector(.01));
    }
    if (bFireLance)
        return FTransform(FQuat(FVector::RightVector, UE_DOUBLE_HALF_PI), FVector(.0008, .4320, -.0010), FVector(.01));
    return FTransform(FQuat(FVector::RightVector, UE_DOUBLE_PI), FVector(-.0180, .4020, .0630), FVector(.01));
}

FTransform HK416TacticalMount(const USkeletalMeshComponent* Rifle,const FString& Kind,bool Secondary)
{
    // Orthogonal fitting to the active receiver, expressed in the FBX bind space
    // (mm, converted to cm before HK416Attachments::ReferenceMount).
    static const FDeviceSeatOffsets Primary{{-0.053984,0.000000,0.095659},{-0.043681,0.000000,-0.003822},{0.000745,0.000000,0.000065}};
    static const FDeviceSeatOffsets Opposite{{100.570259,0.000000,-11.053215},{100.560133,0.000000,-10.953719},{100.628722,0.000000,-10.947718}};
    static const FDeviceSeatOffsets Hunter{{2.549304,47.899986,2.300997},{2.555014,47.899987,2.201115},{2.567062,62.229985,2.202185}};
    static const FDeviceSeatOffsets Hydraulic{{73.842422,-61.099808,27.794536},{73.742538,-61.099805,27.788857},{73.743607,-46.769843,27.776783}};
    const bool bBottom=HK416HeavyHydraulic::InstalledOn(Rifle);
    const FDeviceSeatOffsets& Seat=bBottom?Hydraulic:HK416SilentHunter::InstalledOn(Rifle)?Hunter:Secondary?Opposite:Primary;
    const double Roll=bBottom?UE_DOUBLE_HALF_PI:Secondary?UE_DOUBLE_PI:0.;
    return FTransform(FQuat(FVector::RightVector,Roll),Seat.ForKind(Kind)*.1)*HK416Attachments::ReferenceMount(Rifle);
}

// One M4 tactical slot, presented on the right. All coordinates are offsets
// in the positive-scale WPN_root authoring frame, in millimetres. The source
// meshes contain their own lens and seat offsets. Rotate the whole assembly
// about the barrel so its two optical sockets move together.
FTransform M4RightTacticalMount(const USkeletalMeshComponent* Rifle,const FString& Kind)
{
    // R6 low mesh and both original rail captures, Tools/Weapons/HK416TacticalSeat_20261219.
    static const FDeviceSeatOffsets Factory{{0.713523,7.960000,149.310000},{-0.277101,13.150000,149.690000},{-3.381110,7.770000,146.410000}};
    static const FDeviceSeatOffsets Frost{{0.929222,6.460000,149.310000},{-0.054928,11.650000,149.190000},{-3.152605,4.670000,145.810000}};
    static const FDeviceSeatOffsets Energy{{-1.911582,-23.456000,149.310000},{-3.048595,-19.157000,150.500000},{-6.518159,-22.446000,145.810000}};
    const FDeviceSeatOffsets& Row=M4FrostArcane::InstalledOn(Rifle)?Frost:M4EnergyAccelerator::InstalledOn(Rifle)?Energy:Factory;
    const FVector& Offset=Row.ForKind(Kind);
    // WPN_root has 100x FBX scaling. Convert mm to cm, then cancel the 100x once.
    return FTransform(FQuat(FVector::RightVector,PI),Offset*.001,FVector(.01));
}

FTransform PistolTacticalMount(const USkeletalMeshComponent* Mesh, bool CanonicalForward)
{
    const auto& Ref=Mesh->GetSkeletalMeshAsset()->GetRefSkeleton();
    auto Bone=[&Ref](const TCHAR* Name)
    {
        FTransform Pose=FTransform::Identity;
        for(int32 I=Ref.FindBoneIndex(Name);I!=INDEX_NONE;I=Ref.GetParentIndex(I))
            Pose=Pose*Ref.GetRefBonePose()[I];
        return Pose;
    };
    const FTransform Root=Bone(TEXT("WPN_root"));
    const FVector Up=Root.GetRotation().GetAxisZ();
    const FVector Forward=FVector::VectorPlaneProject(
        Bone(TEXT("WPN_FrontSight")).GetLocation()-Bone(TEXT("WPN_RearSight")).GetLocation(),Up).GetSafeNormal();
    // The fitted FBX is in centimetres, with +Y along the barrel and +Z up.
    // Resolve the skeletal bone frame without inheriting the rifles' metre scale.
    const FQuat SourceFrame=CanonicalForward?FQuat::Identity:FRotationMatrix::MakeFromXZ(FVector::RightVector,FVector::UpVector).ToQuat();
    const FTransform Mount(FRotationMatrix::MakeFromXZ(Forward,Up).ToQuat()*SourceFrame.Inverse(),Root.GetLocation());
    return Mount.GetRelativeTransform(Root);
}

// Resolve pistol definitions from the configured Family rather than the owner's
// main-hand ActiveInventoryWeaponDefinition: dual-wield and offhand left meshes
// (SK_Dual_*_l, Left/SK_*_Manny, Mixed20261218/SK_Dual_PitViper2011_l) are not
// listed in RedLaserSeats.inl, so falling back to the main-hand weapon would
// mount the right gun's fitted device on the left pistol (90 deg off-axis and
// misaligned in mixed pairs, or legacy/missing with DE50/staff/melee).
FString DefinitionForTacticalFamily(const FString& Family, const AFPSGAMECharacter* Player)
{
    if (Family == TEXT("M1911"))        return TEXT("ue_m1911");
    if (Family == TEXT("PitViper2011")) return TEXT("ue_pit_viper2011");
    if (Family == TEXT("G18"))          return TEXT("ue_g18");
    if (Family == TEXT("DanWesson715")) return TEXT("ue_dan_wesson715");
    if (Family == TEXT("RSH12"))        return TEXT("ue_rsh12");
    return Player ? Player->ActiveInventoryWeaponDefinition : FString();
}

// Legacy lights and devices with non-axial sockets use the weapon's local sight axis.
// It is a physical direction, never a ray from the player's camera to the reticle.
bool WeaponForwardAxis(const USkeletalMeshComponent* Mesh,FVector& OutRootForward)
{
    if(!Mesh||!Mesh->GetSkeletalMeshAsset())return false;
    const auto& Ref=Mesh->GetSkeletalMeshAsset()->GetRefSkeleton();
    if(Ref.FindBoneIndex(TEXT("WPN_FrontSight"))==INDEX_NONE)return false;
    if(Ref.FindBoneIndex(TEXT("WPN_RearSight"))==INDEX_NONE)return false;
    USkeletalMeshComponent* Mutable=const_cast<USkeletalMeshComponent*>(Mesh);
    const FVector Front=Mutable->GetSocketLocation(TEXT("WPN_FrontSight"));
    const FVector Rear=Mutable->GetSocketLocation(TEXT("WPN_RearSight"));
    // FRotator has no axis accessors; go through the quaternion.
    const FQuat Root=Mutable->GetSocketRotation(TEXT("WPN_root")).Quaternion();
    const FVector Axis=FVector::VectorPlaneProject(Front-Rear,Root.GetUpVector());
    if(Axis.IsNearlyZero())return false;
    // Report in the weapon root's own frame; the caller rotates it to world space
    // with that bone's socket rotation.
    OutRootForward=Root.Inverse().RotateVector(Axis.GetSafeNormal());
    return true;
}
}

UTacticalDeviceComponent::UTacticalDeviceComponent()
{
    PrimaryComponentTick.bCanEverTick=true;
    PrimaryComponentTick.bStartWithTickEnabled=false;
    PrimaryComponentTick.TickGroup=TG_PostUpdateWork;
}
UStaticMeshComponent* UTacticalDeviceComponent::GetBodyMesh() const
{
    return Body.Get();
}
void UTacticalDeviceComponent::HideEffects()
{
    bLaserSampleValid=false;
    if(Dot)Dot->SetVisibility(false);
    if(Beam)Beam->SetVisibility(false);
    if(Light)Light->SetVisibility(false);
}
void UTacticalDeviceComponent::SetPresentationHidden(bool Hidden)
{
    bPresentationHidden=Hidden;
    if(Body)Body->SetVisibility(!Hidden && Body->GetStaticMesh()!=nullptr);
    if(Hidden)HideEffects();
}
void UTacticalDeviceComponent::CollectFirstPersonEffectPrimitives(TArray<UPrimitiveComponent*>& Out) const
{
    if(bWorldPresentation)return;
    if(IsValid(Body))Out.AddUnique(Body.Get());
    if(IsValid(Dot))Out.AddUnique(Dot.Get());
    if(IsValid(Beam))Out.AddUnique(Beam.Get());
}
bool UTacticalDeviceComponent::DescribePart(const UStaticMeshComponent* Part,FName& Variant,bool& bAuthoredAxis) const
{
    // Dedicated servers still need the equipped mesh in the authoritative manifest.
    if(bWorldPresentation||!Part||Part!=Body||!Part->GetStaticMesh()||!TacticalDeviceVariants::IsDevice(Kind))return false;
    Variant=FName(*Kind);bAuthoredAxis=bUseAuthoredEmitterAxis;return true;
}
bool UTacticalDeviceComponent::ReadLaserSample(FFPSBodyLaserSample& Out) const
{
    if(bWorldPresentation||bPresentationHidden||!bLaserSampleValid||!IsComponentTickEnabled()
        ||ConsumableStowsTacticalEffects(GetOwner(),Host)||UVillageOilCarry::IsStowingEquipment(GetOwner())
        ||UFPSThrowableComponent::IsStowingEquipment(GetOwner())
        ||!GetWorld()||GetWorld()->GetTimeSeconds()-LaserSampleAt>.15)return false;
    Out.End=LaserSampleEnd;Out.Normal=LaserSampleNormal;Out.bDot=bLaserSampleDot;return true;
}
void UTacticalDeviceComponent::ConfigureWorld(const FString& Variant,USkeletalMeshComponent* Rifle,UStaticMeshComponent* Device,
    bool bAuthoredAxis,uint8 RigIndex,uint8 PartIndex,uint32 Schema)
{
    HideEffects();bWorldPresentation=true;Body=Device;Host=Rifle;Kind=Variant;
    bUseAuthoredEmitterAxis=bAuthoredAxis;WorldRigIndex=RigIndex;WorldPartIndex=PartIndex;WorldSchema=Schema;
    const bool Active=GetNetMode()!=NM_DedicatedServer&&Rifle&&Device&&Device->GetStaticMesh();SetComponentTickEnabled(Active);
    if(!Active)return;
    // The world manifest already owns the correct mesh, fit and visibility.
    // Configure effects only; never replace it with a Super90 attachment.
    if(auto* WorldBody=GetOwner()->FindComponentByClass<UFPSPlayerBodyComponent>())
    {
        AddTickPrerequisiteComponent(WorldBody);
        if(auto* WorldMesh=WorldBody->GetBodyMesh())AddTickPrerequisiteComponent(WorldMesh);
    }
    if(auto* Bipod=GetOwner()->FindComponentByClass<UWeaponBipodDeploymentComponent>())
        AddTickPrerequisiteComponent(Bipod);
    AddTickPrerequisiteComponent(Rifle);
    InitializeEffects();
}
void UTacticalDeviceComponent::Configure(const FString& Family,const FString& RequestedVariant,USkeletalMeshComponent* Rifle,bool Enabled,bool OppositeSide)
{
    HideEffects();Kind=RequestedVariant;Host=Rifle;
    if(Body)Body->ComponentTags.Remove(SecondaryShield::DeviceTag);
    const FString Variant=TacticalDeviceVariants::MeshVariant(RequestedVariant);
    // The world body publishes its posed weapon after the first-person rig.
    // Read the emitter only after that pose and its attached parts are current.
    if(auto* WorldBody=GetOwner()->FindComponentByClass<UFPSPlayerBodyComponent>())
    {
        AddTickPrerequisiteComponent(WorldBody);
        if(auto* WorldMesh=WorldBody->GetBodyMesh())AddTickPrerequisiteComponent(WorldMesh);
    }
    if(auto* Bipod=GetOwner()->FindComponentByClass<UWeaponBipodDeploymentComponent>())
        AddTickPrerequisiteComponent(Bipod);
    if(Body)Body->SetVisibility(false);
    const bool bHKSingle=HK416SilentHunter::InstalledOn(Rifle)||HK416HeavyHydraulic::InstalledOn(Rifle);
    const bool bM4SingleRail=M4FrostArcane::Matches(Rifle);
    const bool bQBZ=Family==TEXT("QBZ191");
    const bool bA762=Family==TEXT("A762");
    const bool bLMG201=Family==TEXT("LMG201");
    const bool bM249=Family==TEXT("M249");
    const bool bAKM=Family==TEXT("AKM");
    const bool bAKMSingle=bAKM&&!AKMBlackFalcon::InstalledOn(Rifle);
    const bool bOverUnder=Family==TEXT("725") && OverUnder725::Matches(Rifle);
    const bool bSingle=bOverUnder||bM249||bM4SingleRail||bHKSingle||bAKMSingle||Family==TEXT("M16")||(bQBZ&&QBZ191Argent::On(Rifle))||(bA762&&A762Amethyst::InstalledOn(Rifle));
    const bool bGenerator=Kind==SecondaryShield::Id;
    const bool Active=(!bOverUnder||!OverUnder725::DevicePath(Kind).IsEmpty())&&!(bSingle&&OppositeSide)&&Enabled&&Rifle&&Rifle->GetSkeletalMeshAsset()&&TacticalDeviceVariants::IsDevice(Variant);
    // A generator is a passive mesh. Its charge is driven by the replicated shield,
    // with no independent beam tick, laser sample, light or line trace.
    SetComponentTickEnabled(Active&&!bGenerator&&GetNetMode()!=NM_DedicatedServer);
    if(!Active)
    {
        // Retired parts cannot contribute to the source schema. Temporary aim,
        // traversal and offhand hiding never use this unequip branch.
        if(Body)
        {
            Body->EmptyOverrideMaterials();
            Body->SetStaticMesh(nullptr);
            AssetPath.Reset();
        }
        return;
    }
    const bool RSH=Family==TEXT("RSH12");
    // Super90's WPN_root up axis is not the gun's up axis. Projecting its sight
    // line onto that plane sends the hip beam down; the fitted sockets encode
    // the actual barrel axis and follow the same native root through all poses.
    bUseAuthoredEmitterAxis=bOverUnder||RSH||Family==TEXT("Super90")||Family==TEXT("M870")||Family==TEXT("Saiga12K")||Family==TEXT("M24");
    const bool Revolver=Family==TEXT("DanWesson715");
    const bool PitViper=Family==TEXT("PitViper2011");
    const bool Pistol=Family==TEXT("M1911")||Family==TEXT("G18")||PitViper||Revolver||RSH;
    const bool ASH=Family==TEXT("ASH12");
    const bool Super90=Family==TEXT("Super90");
    const bool M870=Family==TEXT("M870");
    const bool Saiga=Family==TEXT("Saiga12K");
    const bool M24=Family==TEXT("M24");
    // These families have a complete one-piece device per seat. Resolve
    // against the shown mesh, including studio previews and dropped weapons.
    const bool bHK416=Family==TEXT("HK416");
    FString DirectPath;
    FName DirectPivotName=NAME_None;
    FTransform StationFrame=FTransform::Identity;
    if(bM249)
    {
        DirectPath=M249TacticalSeat::DevicePath(Kind);
        StationFrame=M249TacticalSeat::Mount(Kind);
    }
    else if(bOverUnder)
    {
        DirectPath=OverUnder725::DevicePath(Kind);
        StationFrame=OverUnder725::SeatFrame(Rifle);
    }
    else if(bM4SingleRail)
    {
        const int32 Index=M4FrostArcane::InstalledOn(Rifle)?1:M4EnergyAccelerator::InstalledOn(Rifle)?2:0;
        DirectPath=RailLockAssets::Mesh(TEXT("M4"),Index,false,Kind);
        DirectPivotName=RailLockAssets::PivotKey(TEXT("M4"),Index,false,Kind);
        StationFrame=M4RightTacticalMount(Rifle,TEXT("laser"));
    }
    else if(bHK416)
    {
        const int32 Index=HK416SilentHunter::InstalledOn(Rifle)?1:HK416HeavyHydraulic::InstalledOn(Rifle)?2:0;
        DirectPath=RailLockAssets::Mesh(TEXT("HK416"),Index,OppositeSide,Kind);
        DirectPivotName=RailLockAssets::PivotKey(TEXT("HK416"),Index,OppositeSide,Kind);
        StationFrame=HK416TacticalMount(Rifle,TEXT("laser"),OppositeSide);
    }
    else if(bQBZ)
    {
        const int32 Index=QBZ191Argent::On(Rifle)?2:QBZ191Obsidian::On(Rifle)?1:0;
        DirectPath=RailLockAssets::Mesh(TEXT("QBZ191"),Index,OppositeSide,Kind);
        DirectPivotName=RailLockAssets::PivotKey(TEXT("QBZ191"),Index,OppositeSide,Kind);
        StationFrame=QBZ191TacticalMount(Rifle,TEXT("laser"),OppositeSide);
    }
    else if(bA762)
    {
        const int32 Index=A762Amethyst::InstalledOn(Rifle)?2:A762EMRail::InstalledOn(Rifle)?1:0;
        DirectPath=RailLockAssets::Mesh(TEXT("A762"),Index,OppositeSide,Kind);
        DirectPivotName=RailLockAssets::PivotKey(TEXT("A762"),Index,OppositeSide,Kind);
        StationFrame=A762TacticalMount(Rifle,TEXT("laser"),OppositeSide);
    }
    else if(bLMG201)
    {
        DirectPath=RailLockAssets::Mesh(TEXT("LMG201"),0,OppositeSide,Kind);
        DirectPivotName=RailLockAssets::PivotKey(TEXT("LMG201"),0,OppositeSide,Kind);
        StationFrame=LMG201TacticalMount(OppositeSide);
    }
    else if(bAKM)
    {
        const int32 AkmIdx=AKMBlackFalcon::InstalledOn(Rifle)?2:AKMRedRidge::InstalledOn(Rifle)?1:0;
        DirectPath=RailLockAssets::Mesh(TEXT("AKM"),AkmIdx,OppositeSide,Kind);
        DirectPivotName=RailLockAssets::PivotKey(TEXT("AKM"),AkmIdx,OppositeSide,Kind);
        StationFrame=AKMTacticalMount(Rifle,OppositeSide);
    }
    else if(ASH)
    {
        const int32 AshIdx=ASH12DirectFit::BodyIndex(Rifle);
        DirectPath=RailLockAssets::Mesh(TEXT("ASH12"),AshIdx,OppositeSide,Kind);
        DirectPivotName=RailLockAssets::PivotKey(TEXT("ASH12"),AshIdx,OppositeSide,Kind);
        StationFrame=ASH12DirectFit::SightFrame(Rifle);
    }
    const bool AKMModern=Family==TEXT("AKM")&&AKMBlackFalcon::InstalledOn(Rifle);
    const bool M16BottomRail=Family==TEXT("M16");
    const FString MeshFamily=(AKMModern||M16BottomRail)?FString(AKMBlackFalcon::TacticalMeshFamily):Family;
    // Use the unmodified option ID: MeshVariant normalizes blessed_laser to laser
    // for shared behaviour, but the fitted BL-01 uses its own shoe and sockets.
    const AFPSGAMECharacter* Player=Cast<AFPSGAMECharacter>(GetOwner());
    const FString FallbackDefinition=DefinitionForTacticalFamily(Family,Player);
    const FString FittedLaser=!DirectPath.IsEmpty()?FString():bGenerator
        ? (M16BottomRail?SecondaryShield::Direct(TEXT("M16"),M16DirectFit::BodyIndex(Rifle),false)
            :SecondaryShield::Fitted(SVCHWeaponAssets::Matches(Rifle)?FString(TEXT("SVCH")):Family,OppositeSide))
        :AKMModern
        ?RedLaserAssets::ForParts(TEXT("ue_akm"),AKMBlackFalcon::Id,OppositeSide,Kind)
        :Family==TEXT("HK416")?RedLaserAssets::ForParts(HK416SilentHunter::Weapon,TEXT("false"),OppositeSide,Kind)
        :RedLaserAssets::ForMesh(Rifle,FallbackDefinition,OppositeSide,Kind);
    bUseAuthoredEmitterAxis|=!FittedLaser.IsEmpty()||!DirectPath.IsEmpty();
    if(bGenerator&&DirectPath.IsEmpty()&&FittedLaser.IsEmpty())
    {
        if(Body){Body->EmptyOverrideMaterials();Body->SetStaticMesh(nullptr);AssetPath.Reset();}
        return;
    }
    const FString Path=!DirectPath.IsEmpty()?DirectPath:!FittedLaser.IsEmpty()?FittedLaser
        :!Pistol?TacticalDeviceVariants::FittedMeshPath(MeshFamily,Kind,M16BottomRail?false:OppositeSide)
        :Kind==TacticalDeviceVariants::BlessedLaser?TacticalDeviceVariants::BlessedMeshPath(Family)
        :RSH?RSH12TacticalAssets::MeshPath(Variant):PitViper?PitViper2011WeaponAssets::AttachmentPath(Variant)
        :Family==TEXT("G18")?G18WeaponAssets::AttachmentPath(Variant):Revolver?DanWesson715WeaponAssets::AttachmentPath(Variant)
        :FString::Printf(TEXT("/Game/Weapons/M1911/CompactFit20260913/%s/SM_TacticalDevice"),*Variant);
    if(!Body)
    {
        Body=NewObject<UStaticMeshComponent>(GetOwner());
        Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);Body->SetCastShadow(false);Body->bReceivesDecals=false;
        Body->SetAffectDynamicIndirectLighting(false);Body->SetAffectDistanceFieldLighting(false);
        Body->SetVisibleInRayTracing(false); // The world-body copy owns reflections.
        Body->SetupAttachment(Rifle,bOverUnder?OverUnder725::BarrelJoint:FName(TEXT("WPN_root")));Body->RegisterComponent();
        AddTickPrerequisiteComponent(Rifle);
    }
    if(AssetPath!=Path||!Body->GetStaticMesh())
    {
        Body->EmptyOverrideMaterials();
        Body->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,*Path));AssetPath=Path;
    }
    if(DirectPath.IsEmpty()&&FittedLaser.IsEmpty()&&!M24&&!Super90&&!M870&&!Saiga&&Kind!=TacticalDeviceVariants::BlessedLaser&&Family!=TEXT("HK416")&&!Pistol&&!ASH&&Family!=TEXT("LMG201")&&Family!=TEXT("SVD")&&Family!=TEXT("PKM")&&Family!=TEXT("A762")&&Variant==TEXT("laser"))
    {
        const FString OpticalPath=FString::Printf(TEXT("/Game/Weapons/TacticalDevices20260913/%s/laser/M_%s_laser_Body_OpticalV2"),*MeshFamily,*MeshFamily);
        if(auto* Optical=LoadObject<UMaterialInterface>(nullptr,*OpticalPath))
        {
            const int32 Slot=Body->GetMaterialIndex(TEXT("M_Tactical_laser"));
            if(Slot!=INDEX_NONE)Body->SetMaterial(Slot,Optical);
        }
    }
    if(DirectPath.IsEmpty()&&FittedLaser.IsEmpty()&&!M24&&!Super90&&!M870&&!Saiga&&Family!=TEXT("HK416")&&!Pistol&&!ASH&&Family!=TEXT("LMG201")&&Family!=TEXT("SVD")&&Family!=TEXT("PKM")&&Family!=TEXT("A762")&&Variant==TEXT("flashlight"))
    {
        const FString MaterialPath=FString::Printf(TEXT("/Game/Weapons/TacticalDevices20260913/HunyuanV3/%s/flashlight/M_%s_flashlight_Body_MetalTail"),*MeshFamily,*MeshFamily);
        if(auto* MetalTail=LoadObject<UMaterialInterface>(nullptr,*MaterialPath))
        {
            const int32 Slot=Body->GetMaterialIndex(TEXT("M_Tactical_flashlight"));
            if(Slot!=INDEX_NONE)Body->SetMaterial(Slot,MetalTail);
        }
    }
    // Reused components inherit the current host, including when leaving RSH.
    if(!bWorldPresentation)Body->AttachToComponent(Rifle,FAttachmentTransformRules::KeepRelativeTransform,bOverUnder?OverUnder725::BarrelJoint:FName(TEXT("WPN_root")));
    Body->SetOnlyOwnerSee(Rifle->bOnlyOwnerSee);
    Body->SetFirstPersonPrimitiveType(Rifle->FirstPersonPrimitiveType);
    FTransform Mount=AKMModern?AKMModernChassisMount(Kind,OppositeSide):M16BottomRail?M16BottomRailMount(Kind,Rifle):M24?M24Attachments::Mount(Rifle):M870?M870TacticalAssets::Mount(Rifle):Super90?Super90TacticalMount(Rifle):RSH?RSH12TacticalAssets::Mount():bHK416?HK416TacticalMount(Rifle,Kind,OppositeSide):ASH?StationFrame:Pistol?PistolTacticalMount(Rifle,PitViper||DesertEagle):FTransform(FQuat::Identity,FVector::ZeroVector,FVector(.01f));
    if(bM4SingleRail)
        Mount=M4RightTacticalMount(Rifle,Kind);
    else if(bA762)
        Mount=A762TacticalMount(Rifle,Kind,OppositeSide);
    else if(bQBZ)
        Mount=QBZ191TacticalMount(Rifle,Kind,OppositeSide);
    else if(bLMG201)
        Mount=LMG201TacticalMount(OppositeSide);
    else if(OppositeSide&&!bHK416&&!AKMModern&&!M16BottomRail&&!M24&&!ASH&&!Pistol&&!Super90&&!M870&&!Saiga)
    {
        // SVCh has its own mesh, but retains the SVD skeleton's side-rail pivot.
        // The M4 fallback rotates the second device around a point 21 mm too high.
        const bool bSVChDevice=TacticalDeviceVariants::IsDevice(Kind)&&SVCHWeaponAssets::Matches(Rifle);
        Mount=OppositeTacticalMount(bSVChDevice?FString(TEXT("SVD")):Family,Mount);
    }
    if(!bWorldPresentation)
    {
        if(bM249||bOverUnder)
        {
            // Use the baked slot origin exactly once.
            Mount=StationFrame;
        }
        else if(!DirectPath.IsEmpty() && Body->GetStaticMesh())
        {
            static const TMap<FName,FVector> NativePivotMM={
#include "RailLockOffsets.inl"
#include "ASH12DirectFit.inl"
            };
            const FName PivotLookup=DirectPivotName.IsNone()?Body->GetStaticMesh()->GetFName():DirectPivotName;
            if(const FVector* Pivot=NativePivotMM.Find(PivotLookup))
            {
                // HK's source frame is reflected fore/aft and pitched five degrees.
                // Two rigid rotations preserve the lens, screw and guide handedness.
                FQuat Axes=bHK416
                    ? FQuat(FVector::RightVector,FMath::DegreesToRadians(-5.0))*FQuat(FVector::ForwardVector,UE_DOUBLE_PI)
                    : FQuat::Identity;
                if(ASH)
                {
                    // RL/BL/FL bake the Roseline under-rail turn during the UE merge.
                    // SD-01 uses the original unrotated cast, including its two sockets.
                    const double Roll=OppositeSide && !ASH12Eclipse::RoseOn(Rifle)?UE_DOUBLE_PI:0.;
                    Axes=FQuat(FVector::UpVector,-UE_DOUBLE_HALF_PI)*FQuat(FVector::RightVector,Roll);
                    if(bGenerator&&OppositeSide&&ASH12Eclipse::RoseOn(Rifle))
                        Axes=Axes*FRotator(-90.,0.,0.).Quaternion();
                }
                Mount=FTransform(Axes,*Pivot*.1)*StationFrame;
            }
        }
        Body->SetRelativeTransform(Mount);
    }
    Body->SetVisibility(!bPresentationHidden&&Body->GetStaticMesh()!=nullptr);
    if(bGenerator)
    {
        if(Body->GetStaticMesh())Body->ComponentTags.AddUnique(SecondaryShield::DeviceTag);
        return;
    }
    // A prior possession may have populated the other laser material. Refresh that
    // cache on a kind change, but never allocate local FX on a remote authority pawn.
    const auto* LocalPawn=Cast<AFPSGAMECharacter>(GetOwner());
    if(GetNetMode()!=NM_DedicatedServer && ((LocalPawn&&LocalPawn->IsLocallyControlled())
        || (Dot&&Beam&&TacticalDeviceVariants::IsLaser(Kind))))InitializeEffects();
}
void UTacticalDeviceComponent::InitializeEffects()
{
    if(GetNetMode()==NM_DedicatedServer||Kind==SecondaryShield::Id)return;
    if(Kind==TEXT("flashlight"))
    {
        if(!Light)
        {
            Light=NewObject<USpotLightComponent>(GetOwner());
            Light->SetMobility(EComponentMobility::Movable);Light->SetIntensityUnits(ELightUnits::Lumens);Light->SetIntensity(850.f);
            Light->SetAttenuationRadius(4000.f);Light->SetInnerConeAngle(9.f);Light->SetOuterConeAngle(30.f);
            Light->SetSourceRadius(.6f);Light->SetSoftSourceRadius(.9f);
            // Only local player flashlights cast dynamic VSM shadows; remote 3P teammates
            // stay unshadowed to avoid N-player shadow storms (matching WorldStaffLight).
            Light->SetLightColor(FLinearColor(1.f,.97f,.91f));Light->SetCastShadows(!bWorldPresentation);Light->SetVisibility(false);Light->RegisterComponent();
        }
        return;
    }
    auto MakeEffect=[&](const TCHAR* Name,const TCHAR* Mesh,const TCHAR* Material)
    {
        auto* C=NewObject<UStaticMeshComponent>(GetOwner());
        C->SetMobility(EComponentMobility::Movable);
        C->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,Mesh));C->SetMaterial(0,LoadObject<UMaterialInterface>(nullptr,Material));
        // These tiny projected effects should not seed cached indirect lighting.
        C->SetAffectDynamicIndirectLighting(false);C->SetAffectDistanceFieldLighting(false);
        C->SetVisibleInRayTracing(false);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);C->SetCastShadow(false);C->bReceivesDecals=false;C->SetVisibility(false);C->RegisterComponent();return C;
    };
    if(!Dot)Dot=MakeEffect(TEXT("TacticalLaserDot"),TEXT("/Engine/BasicShapes/Sphere"),TEXT("/Game/Weapons/ScopeOptics20260927/M_ScopeAwareLaserDot"));
    if(!Beam)Beam=MakeEffect(TEXT("TacticalLaserBeam"),TEXT("/Engine/BasicShapes/Cylinder"),TEXT("/Game/Weapons/ScopeOptics20260927/M_ScopeAwareLaserBeam"));
    // Shared, immutable materials; cache per component instead of loading or
    // creating material instances during Tick. Swapping back restores red.
    if(Kind==TacticalDeviceVariants::BlessedLaser)
    {
        if(!BlessedDotMaterial)BlessedDotMaterial=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Weapons/TacticalDevices20260913/BlessedLaser20261006/M_BlessedLaserDot"));
        if(!BlessedBeamMaterial)BlessedBeamMaterial=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Weapons/TacticalDevices20260913/BlessedLaser20261006/M_BlessedLaserBeam"));
        Dot->SetMaterial(0,BlessedDotMaterial);Beam->SetMaterial(0,BlessedBeamMaterial);
    }
    else
    {
        if(!RedDotMaterial)RedDotMaterial=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Weapons/ScopeOptics20260927/M_ScopeAwareLaserDot"));
        if(!RedBeamMaterial)RedBeamMaterial=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Weapons/ScopeOptics20260927/M_ScopeAwareLaserBeam"));
        Dot->SetMaterial(0,RedDotMaterial);Beam->SetMaterial(0,RedBeamMaterial);
    }

}
void UTacticalDeviceComponent::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Function)
{
    Super::TickComponent(Delta,Type,Function);
    // Keep visible primitives registered between frames so their previous
    // transforms survive for velocity/temporal reconstruction. Visibility is
    // resolved once below, or cleared immediately by an inactive/occluded path.
    if(bPresentationHidden){HideEffects();return;}
    const auto* C=Cast<AFPSGAMECharacter>(GetOwner());
    if(!C||(!bWorldPresentation&&!C->IsLocallyControlled())){HideEffects();return;}
    // Food/drinks lower the offhand pistol or, for two-hand food, the whole rig.
    // Beam/dot/light are independent world primitives and do not inherit it.
    // Keep the configured switch state; normal emission resumes after recovery.
    if(ConsumableStowsTacticalEffects(C,Host)||UVillageOilCarry::IsStowingEquipment(C)||UFPSThrowableComponent::IsStowingEquipment(C)){HideEffects();return;}
    // Workbench views hide the pawn through PlayerController::HiddenActors, which
    // does not change AActor::IsHidden(). Beam/dot/light are independent world
    // primitives, so they must be hidden explicitly or a gold laser stays drawn
    // across the alchemy table (and the other first-person workbenches).
    if(const auto* PC=C?C->GetController<APlayerController>():nullptr;PC&&PC->HiddenActors.Contains(C)){HideEffects();return;}
    // Preview and dropped-weapon rigs keep geometry, never illuminate the live world.
    if(C->IsHidden()||!Host||!Host->IsVisible()||Host->bHiddenInGame||!Body||!Body->IsVisible()||Body->bHiddenInGame||!Body->GetStaticMesh()){HideEffects();return;}
    // Independent light and beam primitives do not inherit the mesh's cloak MID.
    if(HK416SilentHunter::InstalledOn(Host)&&UHK416SilentHunterPulseComponent::IsStealthedActor(C)){HideEffects();return;}
    if(!bWorldPresentation&&(!C->GetController()||!C->FirstPersonCamera||(!C->HasInventoryWeapon()&&!C->HasOffhandPistol())||C->IsTraversing())){HideEffects();return;}
    if(!bWorldPresentation)if(auto* GI=C->GetGameInstance())if(auto* G=GI->GetSubsystem<UGunsmithSystem>();G&&G->IsOpen()){HideEffects();return;}
    USkeletalMeshComponent* VisibleHost=Host;
    UStaticMeshComponent* VisibleDevice=Body;
    const auto* WorldBody=C->FindComponentByClass<UFPSPlayerBodyComponent>();
    // Remote flashlights return before ResolveLaserSample and have no active
    // local consumable executor. Gate all world effects on the shared body state.
    if(bWorldPresentation)
    {
        if(!WorldBody||WorldBody->IsWorkstationIdle()||WorldBody->ConsumableStowsTacticalEffects(WorldRigIndex))
        {HideEffects();return;}
        const auto& State=WorldBody->CurrentBodyState();
        if(State.Action==EFPSBodyAction::Dead||State.Motion==EFPSBodyMotion::Vault||State.Motion==EFPSBodyMotion::Mantle)
        {HideEffects();return;}
    }
    const bool ThirdPerson=bWorldPresentation||(WorldBody&&WorldBody->IsThirdPersonViewEnabled());
    if(ThirdPerson&&!bWorldPresentation&&!WorldBody->ResolveWorldWeaponPart(Host,Body,VisibleHost,VisibleDevice))
    {HideEffects();return;}
    if(ThirdPerson)VisibleHost->UpdateChildTransforms();
    if(!VisibleDevice->DoesSocketExist(TEXT("Emitter"))){HideEffects();return;}
    // F6 changes only the visible emitter, not the gameplay ray or shared dot.
    const bool NativeRay=!bWorldPresentation&&TacticalDeviceVariants::IsLaser(Kind);
    auto* RayDevice=NativeRay?Body.Get():VisibleDevice;
    auto* RayHost=NativeRay?Host.Get():VisibleHost;
    // M24 stays in ADS during its shot/bolt clip. The laser follows the fitted
    // rail through both magazine reloads and that clip, even while aim is allowed.
    const bool bFollowM24Action=NativeRay&&(C->IsM24Weapon()||OverUnder725::Matches(RayHost))&&(C->IsReloading()||C->IsRevolverFireActionPlaying());
    FTransform PosedDeviceWorld;
    if(bFollowM24Action)PosedDeviceWorld=RayDevice->GetRelativeTransform()*RayHost->GetSocketTransform(RayDevice->GetAttachSocketName());
    const auto RaySocket=[&](FName Socket)
    {
        if(bFollowM24Action)
            if(const auto* MountSocket=RayDevice->GetStaticMesh()->FindSocket(Socket))
                return PosedDeviceWorld.TransformPosition(MountSocket->RelativeLocation);
        return RayDevice->GetSocketLocation(Socket);
    };
    const FVector Origin=RaySocket(TEXT("Emitter"));
    const FVector RenderOrigin=VisibleDevice==RayDevice?Origin:VisibleDevice->GetSocketLocation(TEXT("Emitter"));
    FVector LocalForward;
    FVector Direction;
    if(bUseAuthoredEmitterAxis && RayDevice->DoesSocketExist(TEXT("AimGuide")))
        Direction=(RaySocket(TEXT("AimGuide"))-Origin).GetSafeNormal();
    else if(WeaponForwardAxis(RayHost,LocalForward))
        Direction=RayHost->GetSocketRotation(TEXT("WPN_root")).RotateVector(LocalForward);
    else if(RayDevice->DoesSocketExist(TEXT("AimGuide")))
        Direction=(RaySocket(TEXT("AimGuide"))-Origin).GetSafeNormal();
    else
        {HideEffects();return;}
    FCollisionQueryParams Params(SCENE_QUERY_STAT(TacticalDevice),true,C);FHitResult Hit;
    FVector Eye=bWorldPresentation?C->GetPawnViewLocation():C->FirstPersonCamera->GetComponentLocation();
    // An emitter clipping through a wall must not light or lase the far side.
    if(Direction.IsNearlyZero()||Direction.ContainsNaN()||Origin.ContainsNaN()){HideEffects();return;}
    if((!bWorldPresentation||Kind==TEXT("flashlight"))
        &&GetWorld()->LineTraceSingleByChannel(Hit,Eye,Origin,ECC_Visibility,Params)){HideEffects();return;}
    if(Kind==TEXT("flashlight"))
    {
        // Possession can complete after the equipment was configured.
        if(!Light)InitializeEffects();
        if(!Light)return;
        // Soften the near-wall hotspot while preserving full output at range.
        FHitResult NearHit;
        float Brightness=850.f;
        if(GetWorld()->LineTraceSingleByChannel(NearHit,Origin,Origin+Direction*150.f,ECC_Visibility,Params))
        {
            if(NearHit.bStartPenetrating){HideEffects();return;}
            const float Blend=FMath::SmoothStep(15.f,150.f,NearHit.Distance);
            Brightness=FMath::Lerp(85.f,850.f,Blend);
        }
        Light->SetIntensity(FMath::FInterpTo(Light->Intensity,Brightness,Delta,10.f));
        Light->SetWorldLocationAndRotation(Origin,Direction.Rotation());Light->SetVisibility(true);return;
    }
    if(!Dot||!Beam)InitializeEffects();
    if(!Dot||!Beam)return;
    constexpr float Range=8000.f;
    // The beam and surface spot are independent world primitives, so hiding
    // the viewmodel for LPVO/PSO does not hide them. Fade the near-eye beam out
    // with the actual optical overlay and reduce spot emission before bloom.
    // Primitive data is instance-local; the shared material and hipfire
    // appearance remain unchanged. No new trace or per-frame material load.
    const auto* PC=Cast<APlayerController>(C->GetController());
    const float ScopeAlpha=!ThirdPerson&&PC&&!PC->bShowMouseCursor?C->GetScopePresentationAlpha():0.f;
    Dot->SetCustomPrimitiveDataFloat(0,ScopeAlpha);
    Beam->SetCustomPrimitiveDataFloat(0,ScopeAlpha);
    // The emitter follows the posed gun even across ADS, recoil and cover edges.
    // Only its own trace can shorten the ray. A near/far change under the camera
    // reticle must never change the beam direction. Observers reuse the owner's hit.
    FFPSBodyLaserSample WorldSample;
    if(bWorldPresentation&&(!WorldBody||!WorldBody->ResolveLaserSample(WorldRigIndex,WorldPartIndex,WorldSchema,WorldSample)))
    {HideEffects();return;}
    bool bShowDot=false;
    FVector Normal=FVector::UpVector;
    FVector End=Origin+Direction*Range;
    if(bWorldPresentation)
    {
        End=WorldSample.End;Normal=WorldSample.Normal;bShowDot=WorldSample.bDot;
    }
    else if(GetWorld()->LineTraceSingleByChannel(Hit,Origin,End,ECC_Visibility,Params))
    {
        End=Hit.ImpactPoint;
        Normal=Hit.ImpactNormal.GetSafeNormal();
        // A volumetric sphere can protrude through thin receivers or walls.
        // Keep the entire shallow spot on the struck side of the surface.
        const FVector Spot=End+Normal*.03f;
        FHitResult Occlusion;
        bShowDot=!Hit.bStartPenetrating&&FVector::DotProduct(Normal,Eye-End)>0.f&&
            !GetWorld()->LineTraceSingleByChannel(Occlusion,Eye,Spot,ECC_Visibility,Params);
    }
    if(bShowDot)
    {
        const FVector Spot=End+Normal*.03f;
        float Diameter=1.6f;
        if(ScopeAlpha>0.f)
        {
            // Keep the real hit, parallax and depth test. Only cap its
            // visual diameter (0.3% of view height, about 3.2 px at 1080p)
            // so a close surface at 6x cannot cover the etched reticle.
            // Use this frame's camera FOV, including smooth zoom/recoil.
            const float Depth=FVector::DotProduct(Spot-Eye,C->FirstPersonCamera->GetForwardVector());
            if(Depth<=0.f){HideEffects();return;}
            const float TanHalfVFOV=FMath::Tan(FMath::DegreesToRadians(C->FirstPersonCamera->FieldOfView)*.5f)
                /FMath::Max(.01f,C->FirstPersonCamera->AspectRatio);
            const float CappedDiameter=FMath::Min(Diameter,2.f*Depth*TanHalfVFOV*.003f);
            Diameter=FMath::Lerp(Diameter,CappedDiameter,ScopeAlpha);
        }
        Dot->SetWorldTransform(FTransform(FRotationMatrix::MakeFromZ(Normal).ToQuat(),Spot,
            FVector(Diameter/100.f,Diameter/100.f,FMath::Min(.0004f,Diameter/100.f))));
    }
    Dot->SetVisibility(bShowDot);
    if(!bWorldPresentation)
    {
        bLaserSampleValid=true;LaserSampleAt=GetWorld()->GetTimeSeconds();
        LaserSampleEnd=End;LaserSampleNormal=Normal;bLaserSampleDot=bShowDot;
    }
    // Clip a differently positioned world/F6 beam at its own obstruction, but
    // never replace the shared surface spot with a second observer-only hit.
    FVector BeamEnd=End;
    if((bWorldPresentation||(NativeRay&&ThirdPerson))
        &&GetWorld()->LineTraceSingleByChannel(Hit,RenderOrigin,End,ECC_Visibility,Params))BeamEnd=Hit.ImpactPoint;
    const float Length=FVector::Distance(RenderOrigin,BeamEnd);
    const bool bShowBeam=Length>.1f&&ScopeAlpha<1.f;
    if(bShowBeam)
    {
        // Physical centimetres keep the subtle flowing threads the same size
        // as the ray shortens at walls; GPU time drives motion without CPU particles.
        if(Kind==TacticalDeviceVariants::BlessedLaser)Beam->SetCustomPrimitiveDataFloat(1,Length);
        Beam->SetWorldTransform(FTransform(FRotationMatrix::MakeFromZ(BeamEnd-RenderOrigin).ToQuat(),(RenderOrigin+BeamEnd)*.5f,
            FVector(.004f,.004f,Length/100.f)));
    }
    Beam->SetVisibility(bShowBeam);
}
void UTacticalDeviceComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    HideEffects();
    if(!bWorldPresentation&&Body)Body->DestroyComponent();
    for(auto* C:{Dot.Get(),Beam.Get()})if(C)C->DestroyComponent();
    if(Light)Light->DestroyComponent();
    Super::EndPlay(Reason);
}
void AFPSGAMECharacter::SetGunsmithTactical(const FString& Variant,const FString& SecondaryVariant)
{
    const FString Secondary=TacticalDeviceVariants::SupportsSecondary(ActiveInventoryWeaponDefinition)?SecondaryVariant:FString();
    const bool bBridge=(bUseQBZ191&&QBZ191Argent::On(AKMViewmodel))||A762Amethyst::InstalledOn(AKMViewmodel)
        ||HK416SilentHunter::InstalledOn(AKMViewmodel)||HK416HeavyHydraulic::InstalledOn(AKMViewmodel)
        ||(AKMSoviet::Matches(AKMViewmodel)&&!AKMBlackFalcon::InstalledOn(AKMViewmodel));
    const FString Family=OverUnder725::Matches(AKMViewmodel.Get())?TEXT("725"):M249WeaponAssets::Matches(AKMViewmodel)?TEXT("M249"):IsM24Weapon()?TEXT("M24"):IsSaiga12KWeapon()?TEXT("Saiga12K"):IsM870Weapon()?TEXT("M870"):IsSuper90Weapon()?TEXT("Super90"):IsRSH12Weapon()?TEXT("RSH12"):IsHK416Weapon()?TEXT("HK416"):IsPitViperWeapon()?TEXT("PitViper2011"):IsG18Weapon()?TEXT("G18"):LMG201WeaponAssets::Matches(AKMViewmodel)?TEXT("LMG201"):SVDWeaponAssets::Matches(AKMViewmodel)?TEXT("SVD"):PKMLowpolyWeaponAssets::Matches(AKMViewmodel)?TEXT("PKM"):A762WeaponAssets::Matches(AKMViewmodel)?TEXT("A762"):bUseM16?TEXT("M16"):bUseASH12?TEXT("ASH12"):bUseDanWesson715?TEXT("DanWesson715"):bUseM1911?TEXT("M1911"):bUseQBZ191?TEXT("QBZ191"):AKMSoviet::Matches(AKMViewmodel)?TEXT("AKM"):TEXT("M4");
    auto ConfigureSlot=[&](TObjectPtr<UTacticalDeviceComponent>& Device,const FString& Id,bool Opposite)
    {
        if(!Device)
        {
            if(!TacticalDeviceVariants::IsDevice(Id))return;
            Device=NewObject<UTacticalDeviceComponent>(this,Opposite?TEXT("SecondaryTacticalDevice"):TEXT("TacticalDevice"));
            Device->RegisterComponent();
        }
        // Each installed device emits independently. Laser priority only affects
        // the numeric modifiers resolved by UGunsmithSystem::Calculate.
        const bool MountReady=(!IsM24Weapon()||(PrismHandstop&&PrismHandstop->GetStaticMesh()))
            &&(!Opposite||(!HK416SilentHunter::InstalledOn(AKMViewmodel)&&!HK416HeavyHydraulic::InstalledOn(AKMViewmodel)));
        Device->Configure(Family,Id,AKMViewmodel,bInventoryWeaponReady&&MountReady,Opposite);
    };
    const bool bMoveSecondary=bBridge&&!TacticalDeviceVariants::IsDevice(Variant)&&TacticalDeviceVariants::IsDevice(Secondary);
    ConfigureSlot(TacticalDevice,bMoveSecondary?Secondary:Variant,false);
    ConfigureSlot(SecondaryTacticalDevice,bBridge?FString():Secondary,true);
}
