#include "M249TacticalSeat.h"
#include "M249WeaponAssets.h"
#include "RailLockAssets.h"
#include "TacticalDeviceVariants.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"

namespace M249TacticalSeat
{
    // Review_R1/seat.json, measured after levelling the canted M249 root.
    // The rail is already right-handed. Its local zero is the crown center.
    static const FVector CrownMM(-34.,337.5,71.25);
    static const FQuat SightFrame(FVector::RightVector,FMath::DegreesToRadians(-5.0));

    FVector AnchorCM()
    {
        return SightFrame.RotateVector(CrownMM)*.1;
    }

    FString DevicePath(const FString& Kind)
    {
        // The tested complete devices are QJB-201's R3 left-frame meshes.
        // Reuse only that geometry, never its weapon-specific placement.
        return TacticalDeviceVariants::IsDevice(Kind)
            ?RailLockAssets::Mesh(TEXT("LMG201"),0,false,Kind):FString();
    }

    FTransform Mount(const FString& Kind)
    {
        const FVector OriginMM=Kind==TEXT("flashlight")?FVector(24.549669,307.03,62.006):
            Kind==TEXT("laser")?FVector(34.099639,292.04,69.998):FVector(33.549639,286.85,69.998);
        // A proper half-turn, not a mirror. Both sockets rotate with the device.
        const FQuat Orientation=SightFrame*FQuat(FVector::RightVector,UE_DOUBLE_PI);
        const FVector Center=SightFrame.RotateVector(CrownMM+FVector(-.001,0.,0.));
        return FTransform(Orientation,(Center-Orientation.RotateVector(OriginMM))*.001,FVector(.01));
    }

    void SetRail(USkeletalMeshComponent* Host,bool bInstall)
    {
        if(!IsValid(Host))return;
        UStaticMeshComponent* Rail=nullptr;
        for(USceneComponent* Child:Host->GetAttachChildren())
        {
            if(IsValid(Child)&&Child->ComponentHasTag(RailTag))
            {
                Rail=Cast<UStaticMeshComponent>(Child);
                break;
            }
        }
        if(!bInstall||!M249WeaponAssets::Matches(Host)||!Host->GetOwner())
        {
            if(Rail)Rail->DestroyComponent();
            return;
        }
        if(!Rail)
        {
            UStaticMesh* Asset=LoadObject<UStaticMesh>(nullptr,RailPath);
            if(!Asset)return;
            Rail=NewObject<UStaticMeshComponent>(Host->GetOwner(),NAME_None,RF_Transient);
            Rail->ComponentTags.Add(RailTag);
            Rail->SetupAttachment(Host,TEXT("WPN_root"));
            Rail->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Rail->SetGenerateOverlapEvents(false);
            Rail->SetCanEverAffectNavigation(false);
            Rail->SetCastShadow(false);
            Rail->SetVisibleInRayTracing(false);
            Rail->bReceivesDecals=false;
            Rail->bAffectDynamicIndirectLighting=false;
            Rail->bAffectDistanceFieldLighting=false;
            Rail->SetStaticMesh(Asset);
            Rail->SetRelativeTransform(FTransform(SightFrame,AnchorCM()*.01,FVector(.01)));
            Rail->RegisterComponent();
        }
        Rail->SetOnlyOwnerSee(Host->bOnlyOwnerSee);
        Rail->SetOwnerNoSee(Host->bOwnerNoSee);
        Rail->SetFirstPersonPrimitiveType(Host->FirstPersonPrimitiveType);
    }
}
