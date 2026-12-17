#include "TacticalDeviceComponent.h"
#include "Throwables/FPSThrowableComponent.h"
#include "../WorldGeneration/VillageOilCarry.h"
#include "TacticalDeviceVariants.h"
#include "HK416WeaponAssets.h"
#include "HK416Attachments.h"
#include "HK416SilentHunter.h"
#include "HK416HeavyHydraulic.h"
#include "G18WeaponAssets.h"
#include "PitViper2011WeaponAssets.h"
#include "LMG201Attachments.h"
#include "A762Attachments.h"
#include "SVDAttachments.h"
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

FTransform ASH12TacticalMount(const USkeletalMeshComponent* Mesh,bool OppositeSide)
{
    const auto& Ref=Mesh->GetSkeletalMeshAsset()->GetRefSkeleton();
    auto Bone=[&Ref](const TCHAR* Name)
    {
        FTransform Pose=FTransform::Identity;
        for(int32 I=Ref.FindBoneIndex(Name);I!=INDEX_NONE;I=Ref.GetParentIndex(I))
            Pose=Pose*Ref.GetRefBonePose()[I];
        return Pose;
    };
    const FTransform Root=Bone(TEXT("WPN_root")),Rear=Bone(TEXT("WPN_RearSight"));
    const FVector Forward=(Bone(TEXT("WPN_FrontSight")).GetLocation()-Rear.GetLocation()).GetSafeNormal();
    const FQuat Rotation=FRotationMatrix::MakeFromXZ(Forward,Rear.GetRotation().GetAxisZ()).ToQuat();
    // Local mesh is centimetres, +X forward, +Y outboard. Rotate around the
    // barrel to put the existing clamp on the left rail without mirroring or
    // scaling the body. The location is measured in the upright sight frame.
    const FQuat SideRotation=OppositeSide?Rotation:Rotation*FQuat(FVector::ForwardVector,PI);
    const FTransform Mount(SideRotation,Rear.GetLocation()+Rotation.RotateVector(FVector(29.5f,OppositeSide?3.19f:-3.19f,-8.25f)));
    return Mount.GetRelativeTransform(Root);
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
    else if(Family==TEXT("QBZ191"))Pivot=FVector(.084883f,0,6.999806f);
    else if(Family==TEXT("M16"))Pivot=FVector(-.003821f,0,9.154936f);
    else if(Family==TEXT("A762"))Pivot=FVector(.056531f,0,6.199731f);
    else if(Family==TEXT("SVD"))Pivot=FVector(.003636f,0,5.699731f);
    else if(Family==TEXT("PKM"))Pivot=FVector(-.003824f,0,6.985000f);
    else if(Family==TEXT("LMG201"))Pivot=FVector(.080003f,0,4.585000f);
    else if(Family==TEXT("HK416"))Pivot=FVector(5.025823f,0,-.547877f);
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
    const double PadY=Kind==TacticalDeviceVariants::BlessedLaser?31.24774:Flashlight?31.90261:31.97367;
    const FVector Pad(2.2937,PadY,Flashlight?7.60058:7.59994);
    const FMatrix Axes(FVector(0.,0.,-1.),FVector(0.,1.,0.),FVector(1.,0.,0.),FVector::ZeroVector);
    constexpr double ContactGap=.002;
    const double RailFaceZ=(M16DawnVerdict::InstalledOn(Rifle)||M16AstralOrrery::InstalledOn(Rifle))?M16AstralOrrery::BottomRailFaceZCM:6.32;
    const FVector Seat(-.003821,44.5,RailFaceZ-ContactGap);
    const FQuat Rotation=Axes.ToQuat();
    return FTransform(Rotation,(Seat-Rotation.RotateVector(Pad))*.01,FVector(.01));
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

/**
 * 光束方向：取武器自身的瞄具轴线，而不是战术件网格的 Emitter->AimGuide 插座。
 *
 * 实测（见 SourceAssets/PKMLowpolyLaserBug20260922）：步枪族 TacticalDevices20260913 的
 * 两个插座沿武器本地 +Y（横向）排布，而枪管是 +X，于是 Emitter->AimGuide 给出的是与枪管
 * 垂直的方向。ASH 文档要求"Emitter / AimGuide 沿枪口前向"，ASH 自己又额外旋转了挂载网格，
 * 所以插座方向与网格旋转互相耦合、各家不一致。
 * 改用前/后瞄具轴线后，方向与 ComputeShotDirection/瞄具标定同一权威，
 * 此轴用于手电与非射击姿态；准备就绪的镭射另行向真实瞄准落点归零。
 */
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
void UTacticalDeviceComponent::HideEffects()
{
    bLaserSampleValid=false;
    ResetLaserAim();
    if(Dot)Dot->SetVisibility(false);
    if(Beam)Beam->SetVisibility(false);
    if(Light)Light->SetVisibility(false);
}
void UTacticalDeviceComponent::ResetLaserAim()
{
    LaserAimBlend=0.f;
}
void UTacticalDeviceComponent::SetPresentationHidden(bool Hidden)
{
    bPresentationHidden=Hidden;if(Body)Body->SetVisibility(!Hidden && IsComponentTickEnabled());if(Hidden)HideEffects();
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
    if(bWorldPresentation||Part!=Body||!IsComponentTickEnabled())return false;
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
    const bool Active=Rifle&&Device&&Device->GetStaticMesh();SetComponentTickEnabled(Active);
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
    const FString Variant=TacticalDeviceVariants::MeshVariant(RequestedVariant);
    // A new attachment or weapon must not inherit the previous one's alignment.
    ResetLaserAim();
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
    const bool bSilentHunterBlocked=HK416SilentHunter::InstalledOn(Rifle)||HK416HeavyHydraulic::InstalledOn(Rifle);
    const bool Active=!bSilentHunterBlocked&&Enabled&&Rifle&&Rifle->GetSkeletalMeshAsset()&&(Variant==TEXT("laser")||Variant==TEXT("flashlight"));
    SetComponentTickEnabled(Active);
    if(!Active)
    {
        // Match S12K's installed-only attachment manifest after removing a
        // tactical module. Temporary aiming/animation hiding happens elsewhere.
        if((Family==TEXT("Saiga12K")||Family==TEXT("M24")||Family==TEXT("AKM")||Family==TEXT("M16")||bSilentHunterBlocked)&&Body)Body->SetStaticMesh(nullptr);
        return;
    }
    const bool RSH=Family==TEXT("RSH12");
    // Super90's WPN_root up axis is not the gun's up axis. Projecting its sight
    // line onto that plane sends the hip beam down; the fitted sockets encode
    // the actual barrel axis and follow the same native root through all poses.
    bUseAuthoredEmitterAxis=RSH||Family==TEXT("Super90")||Family==TEXT("M870")||Family==TEXT("Saiga12K")||Family==TEXT("M24");
    const bool Revolver=Family==TEXT("DanWesson715");
    const bool PitViper=Family==TEXT("PitViper2011");
    const bool Pistol=Family==TEXT("M1911")||Family==TEXT("G18")||PitViper||Revolver||RSH;
    const bool ASH=Family==TEXT("ASH12");
    const bool Super90=Family==TEXT("Super90");
    const bool M870=Family==TEXT("M870");
    const bool Saiga=Family==TEXT("Saiga12K");
    const bool M24=Family==TEXT("M24");
    // The modern AKM chassis and M16A2 underside rail both mount clean flat-Picatinny
    // M4 DualFit clamps (zero barrel wrap-around rings) on dedicated lower rail seats.
    const bool AKMModern=Family==TEXT("AKM")&&AKMBlackFalcon::InstalledOn(Rifle);
    const bool M16BottomRail=Family==TEXT("M16");
    const FString MeshFamily=(AKMModern||M16BottomRail)?FString(AKMBlackFalcon::TacticalMeshFamily):Family;
    const FString Path=!Pistol?TacticalDeviceVariants::FittedMeshPath(MeshFamily,Kind,M16BottomRail?false:OppositeSide)
        :Kind==TacticalDeviceVariants::BlessedLaser?TacticalDeviceVariants::BlessedMeshPath(Family)
        :RSH?RSH12TacticalAssets::MeshPath(Variant):PitViper?PitViper2011WeaponAssets::AttachmentPath(Variant)
        :Family==TEXT("G18")?G18WeaponAssets::AttachmentPath(Variant):Revolver?DanWesson715WeaponAssets::AttachmentPath(Variant)
        :FString::Printf(TEXT("/Game/Weapons/M1911/CompactFit20260913/%s/SM_TacticalDevice"),*Variant);
    if(!Body)
    {
        Body=NewObject<UStaticMeshComponent>(GetOwner());
        Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);Body->SetCastShadow(false);Body->bReceivesDecals=false;
        Body->SetupAttachment(Rifle,TEXT("WPN_root"));Body->RegisterComponent();
        AddTickPrerequisiteComponent(Rifle);
    }
    if(AssetPath!=Path||!Body->GetStaticMesh())
    {
        Body->EmptyOverrideMaterials();
        Body->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,*Path));AssetPath=Path;
    }
    if(!M24&&!Super90&&!M870&&!Saiga&&Kind!=TacticalDeviceVariants::BlessedLaser&&Family!=TEXT("HK416")&&!Pistol&&!ASH&&Family!=TEXT("LMG201")&&Family!=TEXT("SVD")&&Family!=TEXT("PKM")&&Family!=TEXT("A762")&&Variant==TEXT("laser"))
    {
        const FString OpticalPath=FString::Printf(TEXT("/Game/Weapons/TacticalDevices20260913/%s/laser/M_%s_laser_Body_OpticalV2"),*MeshFamily,*MeshFamily);
        if(auto* Optical=LoadObject<UMaterialInterface>(nullptr,*OpticalPath))
        {
            const int32 Slot=Body->GetMaterialIndex(TEXT("M_Tactical_laser"));
            if(Slot!=INDEX_NONE)Body->SetMaterial(Slot,Optical);
        }
    }
    if(!M24&&!Super90&&!M870&&!Saiga&&Family!=TEXT("HK416")&&!Pistol&&!ASH&&Family!=TEXT("LMG201")&&Family!=TEXT("SVD")&&Family!=TEXT("PKM")&&Family!=TEXT("A762")&&Variant==TEXT("flashlight"))
    {
        const FString MaterialPath=FString::Printf(TEXT("/Game/Weapons/TacticalDevices20260913/HunyuanV3/%s/flashlight/M_%s_flashlight_Body_MetalTail"),*MeshFamily,*MeshFamily);
        if(auto* MetalTail=LoadObject<UMaterialInterface>(nullptr,*MaterialPath))
        {
            const int32 Slot=Body->GetMaterialIndex(TEXT("M_Tactical_flashlight"));
            if(Slot!=INDEX_NONE)Body->SetMaterial(Slot,MetalTail);
        }
    }
    // Reused components inherit the current host, including when leaving RSH.
    if(!bWorldPresentation)Body->AttachToComponent(Rifle,FAttachmentTransformRules::KeepRelativeTransform,TEXT("WPN_root"));
    Body->SetOnlyOwnerSee(Rifle->bOnlyOwnerSee);
    Body->SetFirstPersonPrimitiveType(Rifle->FirstPersonPrimitiveType);
    FTransform Mount=AKMModern?AKMModernChassisMount(Kind,OppositeSide):M16BottomRail?M16BottomRailMount(Kind,Rifle):M24?M24Attachments::Mount(Rifle):M870?M870TacticalAssets::Mount(Rifle):Super90?Super90TacticalMount(Rifle):RSH?RSH12TacticalAssets::Mount():Family==TEXT("HK416")?HK416Attachments::ReferenceMount(Rifle):ASH?ASH12TacticalMount(Rifle,OppositeSide):Pistol?PistolTacticalMount(Rifle,PitViper):FTransform(FQuat::Identity,FVector::ZeroVector,FVector(.01f));
    if(OppositeSide&&!AKMModern&&!M16BottomRail&&!M24&&!ASH&&!Pistol&&!Super90&&!M870&&!Saiga)Mount=OppositeTacticalMount(Family,Mount);
    if(!bWorldPresentation)Body->SetRelativeTransform(Mount);
    Body->SetVisibility(!bPresentationHidden&&Body->GetStaticMesh()!=nullptr);
    InitializeEffects();
}
void UTacticalDeviceComponent::InitializeEffects()
{
    auto MakeEffect=[&](const TCHAR* Name,const TCHAR* Mesh,const TCHAR* Material)
    {
        auto* C=NewObject<UStaticMeshComponent>(GetOwner());
        C->SetMobility(EComponentMobility::Movable);
        C->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,Mesh));C->SetMaterial(0,LoadObject<UMaterialInterface>(nullptr,Material));
        // These tiny projected effects should not seed cached indirect lighting.
        C->SetAffectDynamicIndirectLighting(false);C->SetAffectDistanceFieldLighting(false);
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
}
void UTacticalDeviceComponent::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Function)
{
    Super::TickComponent(Delta,Type,Function);
    // Keep visible primitives registered between frames so their previous
    // transforms survive for velocity/temporal reconstruction. Visibility is
    // resolved once below, or cleared immediately by an inactive/occluded path.
    if(bPresentationHidden){HideEffects();return;}
    const auto* C=Cast<AFPSGAMECharacter>(GetOwner());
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
    if(!C||C->IsHidden()||!Host||!Host->IsVisible()||Host->bHiddenInGame||!Body||!Body->IsVisible()||Body->bHiddenInGame||!Body->GetStaticMesh()){HideEffects();return;}
    if(!bWorldPresentation&&(!C->GetController()||!C->FirstPersonCamera||!C->IsLocallyControlled()||(!C->HasInventoryWeapon()&&!C->HasOffhandPistol())||C->IsTraversing())){HideEffects();return;}
    if(!bWorldPresentation)if(auto* GI=C->GetGameInstance())if(auto* G=GI->GetSubsystem<UGunsmithSystem>();G&&G->IsOpen()){HideEffects();return;}
    USkeletalMeshComponent* VisibleHost=Host;
    UStaticMeshComponent* VisibleDevice=Body;
    const auto* WorldBody=C->FindComponentByClass<UFPSPlayerBodyComponent>();
    // Remote flashlights return before ResolveLaserSample and have no active
    // local consumable executor. Gate all world effects on the shared body state.
    if(bWorldPresentation&&WorldBody&&WorldBody->ConsumableStowsTacticalEffects(WorldRigIndex))
    {HideEffects();return;}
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
    const bool bFollowM24Action=NativeRay&&C->IsM24Weapon()&&(C->IsReloading()||C->IsRevolverFireActionPlaying());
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
    if((!bWorldPresentation||Kind==TEXT("flashlight"))
        &&GetWorld()->LineTraceSingleByChannel(Hit,Eye,Origin,ECC_Visibility,Params)){HideEffects();return;}
    if(Kind==TEXT("flashlight"))
    {
        Dot->SetVisibility(false);Beam->SetVisibility(false);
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
    Light->SetVisibility(false);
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
    // Hip lasers zero to the same deterministic centre as the reticle and
    // projectile spread. Never call ComputeShotDirection here: hip shots sample
    // randomness, which would make a supposedly steady laser wander every tick.
    // Observers reuse the owner's final endpoint (including physical occlusion),
    // indexed by the replicated equipment manifest, instead of tracing a new aim.
    FFPSBodyLaserSample WorldSample;
    if(bWorldPresentation&&(!WorldBody||!WorldBody->ResolveLaserSample(WorldRigIndex,WorldPartIndex,WorldSchema,WorldSample)))
    {HideEffects();return;}
    bool Ready=!bFollowM24Action&&!bWorldPresentation&&!C->IsSprinting()&&!C->IsDodging()
        &&!C->IsDoorPushActive()&&C->NearWallAlpha<.01f;
    if(Ready&&C->HasOffhandPistol())
    {
        // A reloading left gun must not disable the independently firing right
        // gun's laser (or a staff's independently usable pistol).
        Ready=false;
        for(int32 Side=C->DualPistols->IsOffhandOnly()?1:0;Side<2;++Side)
        {
            const auto& Hand=C->DualPistols->Hand(Side);
            if(Hand.Mesh!=Host)continue;
            const bool Firing=Hand.Action&&(Hand.Action==Hand.Clips.FindRef(TEXT("fire"))
                ||Hand.Action==Hand.Clips.FindRef(TEXT("fire_last")));
            Ready=!Hand.Reloading&&Hand.Sprint<.01f&&(!Hand.Action||Firing)
                &&(Side!=1||!C->IsCastBlockingLeftHandAction());
            break;
        }
    }
    else if(Ready)
    {
        // Keep single weapons continuously zeroed across Hip<->ADS transitions
        // (matching pistols), so slow-ADS weapons like PKM never whip onto the
        // hip-offset optic or swing to the un-zeroed barrel mid-raise.
        // Hand-deployed bipod unfolding/folding (M24/M249) temporarily releases
        // zero so the beam follows the physical barrel while the left hand moves.
        // M870 pumping blocks another shot, but its established ADS gate keeps
        // aiming active. The laser uses that same gate throughout the pump.
        const bool bHandDeployingBipod=C->BipodDeployment&&C->BipodDeployment->IsHandDeploying();
        Ready=C->GetWeaponState()==EAKMWeaponState::Idle&&!C->IsWeaponBusyForAim()
            &&!bHandDeployingBipod&&FMath::SmoothStep(0.f,1.f,C->SprintPoseFactor)<.01f;
    }
    if(bFollowM24Action)ResetLaserAim();
    else LaserAimBlend=LaserConvergeSeconds>KINDA_SMALL_NUMBER
        ?FMath::FInterpConstantTo(LaserAimBlend,Ready?1.f:0.f,Delta,1.f/LaserConvergeSeconds)
        :(Ready?1.f:0.f);
    if(LaserAimBlend>0.f&&TacticalDeviceVariants::IsLaser(Kind))
    {
        const FVector Sight=C->ComputeLaserAimDirection();
        FVector Target=Eye+Sight*Range;
        if(GetWorld()->LineTraceSingleByChannel(Hit,Eye,Target,ECC_Visibility,Params))Target=Hit.ImpactPoint;
        const FVector ToTarget=Target-Origin;
        // Near-emitter surfaces (e.g. cover lip or parapet just ahead of PKM's
        // +58.8 cm emitter) would bend the ray sharply across the optic. Ease
        // convergence by both forward clearance and deviation from the barrel.
        const float ForwardDist=FVector::DotProduct(ToTarget,Sight);
        const float DistWeight=FMath::SmoothStep(20.f,75.f,ForwardDist);
        if(DistWeight>UE_SMALL_NUMBER&&!ToTarget.IsNearlyZero())
        {
            const FVector Converged=ToTarget.GetSafeNormal();
            const float AngleWeight=FMath::SmoothStep(.75f,.92f,static_cast<float>(FVector::DotProduct(Direction,Converged)));
            const float Blend=LaserAimBlend*LaserAimBlend*(3.f-2.f*LaserAimBlend)*DistWeight*AngleWeight;
            Direction=FMath::Lerp(Direction,Converged,Blend).GetSafeNormal();
        }
    }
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
    const FString Family=IsM24Weapon()?TEXT("M24"):IsSaiga12KWeapon()?TEXT("Saiga12K"):IsM870Weapon()?TEXT("M870"):IsSuper90Weapon()?TEXT("Super90"):IsRSH12Weapon()?TEXT("RSH12"):IsHK416Weapon()?TEXT("HK416"):IsPitViperWeapon()?TEXT("PitViper2011"):IsG18Weapon()?TEXT("G18"):LMG201WeaponAssets::Matches(AKMViewmodel)?TEXT("LMG201"):SVDWeaponAssets::Matches(AKMViewmodel)?TEXT("SVD"):PKMLowpolyWeaponAssets::Matches(AKMViewmodel)?TEXT("PKM"):A762WeaponAssets::Matches(AKMViewmodel)?TEXT("A762"):bUseM16?TEXT("M16"):bUseASH12?TEXT("ASH12"):bUseDanWesson715?TEXT("DanWesson715"):bUseM1911?TEXT("M1911"):bUseQBZ191?TEXT("QBZ191"):AKMSoviet::Matches(AKMViewmodel)?TEXT("AKM"):TEXT("M4");
    auto ConfigureSlot=[&](TObjectPtr<UTacticalDeviceComponent>& Device,const FString& Id,bool Opposite)
    {
        if(!Device)
        {
            if(!TacticalDeviceVariants::IsLaser(Id)&&Id!=TEXT("flashlight"))return;
            Device=NewObject<UTacticalDeviceComponent>(this,Opposite?TEXT("SecondaryTacticalDevice"):TEXT("TacticalDevice"));
            Device->RegisterComponent();
        }
        // Each installed device emits independently. Laser priority only affects
        // the numeric modifiers resolved by UGunsmithSystem::Calculate.
        const bool MountReady=(!IsM24Weapon()||(PrismHandstop&&PrismHandstop->GetStaticMesh()))
            &&(!AKMSoviet::Matches(AKMViewmodel)||AKMBlackFalcon::InstalledOn(AKMViewmodel))
            &&!HK416SilentHunter::InstalledOn(AKMViewmodel)
            &&!HK416HeavyHydraulic::InstalledOn(AKMViewmodel);
        Device->Configure(Family,Id,AKMViewmodel,bInventoryWeaponReady&&MountReady,Opposite);
    };
    ConfigureSlot(TacticalDevice,Variant,false);
    ConfigureSlot(SecondaryTacticalDevice,Secondary,true);
}
