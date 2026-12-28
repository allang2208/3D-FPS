#include "OverUnder725Foregrip.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"

UStaticMeshComponent* OverUnder725::MountGrip(AActor* Owner,USkeletalMeshComponent* Gun,
    UStaticMeshComponent* Existing,const FString& Option,bool bSelected)
{
    const auto* Asset=Gun?Gun->GetSkeletalMeshAsset():nullptr;
    const FString Path=bSelected?GripPath(Option):FString();
    const int32 Anchor=Asset?Asset->GetRefSkeleton().FindBoneIndex(ForearmBone):INDEX_NONE;
    UStaticMesh* Model=(Anchor!=INDEX_NONE&&!Path.IsEmpty())?LoadObject<UStaticMesh>(nullptr,*Path):nullptr;
    if(!Model)
    {
        if(Existing)Existing->DestroyComponent();
        return nullptr;
    }
    const FReferenceSkeleton& Ref=Asset->GetRefSkeleton();
    FTransform Joint=FTransform::Identity;
    for(int32 I=Anchor;I!=INDEX_NONE;I=Ref.GetParentIndex(I))
        Joint=Joint*Ref.GetRefBonePose()[I];
    // The rail, saddle and accessory share one static mesh in the 725 bind frame.
    // Invert the FBX parent scale once. The moving forearm carries the assembly.
    if(!Existing)
    {
        Existing=NewObject<UStaticMeshComponent>(Owner);
        Owner->AddInstanceComponent(Existing);
        Existing->SetupAttachment(Gun,ForearmBone);
        Existing->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Existing->SetCastShadow(false);
        Existing->bReceivesDecals=false;
        Existing->SetVisibleInRayTracing(false);
        Existing->SetAffectDistanceFieldLighting(false);
        Existing->SetAffectDynamicIndirectLighting(false);
        Existing->RegisterComponent();
    }
    Existing->ComponentTags.Remove(TEXT("LMGStabilityGrip"));
    Existing->AttachToComponent(Gun,FAttachmentTransformRules::KeepRelativeTransform,ForearmBone);
    Existing->SetOnlyOwnerSee(Gun->bOnlyOwnerSee);
    Existing->SetFirstPersonPrimitiveType(Gun->FirstPersonPrimitiveType);
    if(Existing->GetStaticMesh()!=Model)Existing->EmptyOverrideMaterials();
    Existing->SetStaticMesh(Model);
    Existing->SetRelativeTransform(FTransform::Identity.GetRelativeTransform(Joint));
    Existing->SetVisibility(true);
    return Existing;
}
