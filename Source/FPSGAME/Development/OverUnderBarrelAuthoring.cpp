#include "OverUnderBarrelAuthoring.h"
#include "../Weapons/OverUnder725Assets.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkeletalMeshSocket.h"

bool UOverUnderBarrelAuthoring::FitShortBarrel(USkeletalMesh* Mesh, float ShiftCm)
{
#if WITH_EDITOR
    if (!IsRunningCommandlet() || !Mesh ||
        (Mesh->GetPathName()!=OverUnder725::ShortMeshPath && Mesh->GetPathName()!=OverUnder725::ShortCarrier) ||
        !FMath::IsFinite(ShiftCm) || ShiftCm<=0.f) return false;

    // The 34 shared actions key the original helper bones. Override their socket
    // lookups on the short mesh alone and follow the animated hinge directly.
    const FReferenceSkeleton& Ref=Mesh->GetRefSkeleton();
    const FName Joint(TEXT("tag_barrel_attach"));
    auto RefWorld=[&Ref](FName Name)
    {
        FTransform At=FTransform::Identity;
        for (int32 I=Ref.FindBoneIndex(Name); I!=INDEX_NONE; I=Ref.GetParentIndex(I))
            At=At*Ref.GetRefBonePose()[I];
        return At;
    };
    if (Ref.FindBoneIndex(Joint)==INDEX_NONE) return false;
    const FTransform Base=RefWorld(Joint);
    auto& Sockets=Mesh->GetMeshOnlySocketList();
    Mesh->Modify();
    for (FName Name : { FName(TEXT("WPN_SOCKET_Muzzle")), FName(TEXT("MuzzleLower")),
                        FName(TEXT("WPN_FrontSight")), FName(TEXT("AimGuide")) })
    {
        if (Ref.FindBoneIndex(Name)==INDEX_NONE) return false;
        FTransform Target=RefWorld(Name);
        Target.AddToTranslation(FVector::RightVector*ShiftCm);
        const FTransform Relative=Target.GetRelativeTransform(Base);
        USkeletalMeshSocket* Socket=nullptr;
        for (const auto& Existing : Sockets)
            if (Existing && Existing->SocketName==Name) { Socket=Existing.Get(); break; }
        if (!Socket)
        {
            Socket=NewObject<USkeletalMeshSocket>(Mesh,NAME_None,RF_Transactional);
            Sockets.Add(Socket);
        }
        Socket->SocketName=Name;
        Socket->BoneName=Joint;
        Socket->RelativeLocation=Relative.GetLocation();
        Socket->RelativeRotation=Relative.Rotator();
        Socket->RelativeScale=Relative.GetScale3D();
        Socket->bForceAlwaysAnimated=true;
    }
    Mesh->RebuildSocketMap();
    Mesh->MarkPackageDirty();
    return true;
#else
    return false;
#endif
}
