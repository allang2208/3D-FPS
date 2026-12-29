#pragma once

#include "CoreMinimal.h"
#include "OverUnder725Assets.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"

namespace OverUnder725
{
inline const FName BarrelJoint(TEXT("tag_barrel_attach"));
inline bool Matches(const USkinnedMeshComponent* Host)
{
    return Host && Host->GetSkinnedAsset() && IsMesh(Host->GetSkinnedAsset()->GetPathName());
}

// A break-action has no magazine socket. Use the two muzzle centres as the
// vertical reference and remove the bead's rise from the longitudinal axis.
inline void PresentationFrame(const USkinnedMeshComponent& Host, ERelativeTransformSpace Space,
                              FVector& Pivot,FVector& Forward,FVector& Up)
{
    auto At=[&](FName Bone) {return Host.GetSocketTransform(Bone,Space).GetLocation();};
    const FTransform Joint=Host.GetSocketTransform(BarrelJoint,Space);
    Pivot=Joint.GetLocation();
    const FVector High=At(TEXT("WPN_SOCKET_Muzzle"));
    Up=Host.DoesSocketExist(TEXT("MuzzleLower")) ? (High-At(TEXT("MuzzleLower"))).GetSafeNormal() : FVector::ZeroVector;
    if(Up.IsNearlyZero())Up=Joint.GetRotation().GetUpVector();
    Forward=FVector::VectorPlaneProject(High-Pivot,Up).GetSafeNormal();
    if(Forward.IsNearlyZero())Forward=-Joint.GetRotation().GetForwardVector();
}

// In the R6 import the barrel's forward is local -X. FBX skeleton scale is
// inherited once. The authored offsets and the rigid prop files use UE cm.
inline FTransform SeatFrame(const USkeletalMeshComponent* Host)
{
    const FReferenceSkeleton& Ref=Host->GetSkeletalMeshAsset()->GetRefSkeleton();
    FTransform Joint=FTransform::Identity;
    for(int32 I=Ref.FindBoneIndex(BarrelJoint);I!=INDEX_NONE;I=Ref.GetParentIndex(I))
        Joint=Joint*Ref.GetRefBonePose()[I];
    return FTransform(FRotationMatrix::MakeFromXZ(-FVector::RightVector,FVector::UpVector).ToQuat(),Joint.GetLocation()).GetRelativeTransform(Joint);
}

inline FString PartPath(const TCHAR* Name)
{
    return FString::Printf(TEXT("%s/Fittings/Meshes/SM_725_%s"),Root,Name);
}
inline FString DevicePath(const FString& IdValue)
{
    if(IdValue==TEXT("flashlight"))return PartPath(TEXT("FL01"));
    if(IdValue==TEXT("laser"))return PartPath(TEXT("RL01"));
    if(IdValue==TEXT("blessed_laser"))return PartPath(TEXT("BL01"));
    if(IdValue==TEXT("secondary_shield"))return PartPath(TEXT("SD01"));
    return {};
}
struct FOptic
{
    FString Body,Base,Control;
    FName ControlSocket;
    FVector LocalCM=FVector::ZeroVector;
};
FOptic Optic(const FString& Variant);
}
