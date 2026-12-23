#pragma once
#include "CoreMinimal.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "QBZ191Mounts.inl"
#include "TacticalSuppressorAssets.h"
#include "QBZ191Obsidian.h"
#include "MuzzleBrakeAssets.h"
#include "SuppressorAssets.h"
#include "LPVO1to6XAssets.h"

namespace QBZ191Attachments
{
inline constexpr const TCHAR* SkeletonMesh=TEXT("/Game/Weapons/QBZ191/Skeleton20261218/SM_QBZ191_Skeleton_R2.SM_QBZ191_Skeleton_R2");
inline FString MeshPath(const FString& Key)
{
    if(Key==TEXT("lpvo_1_6x"))return LPVO1to6XAssets::MeshPath(TEXT("ue_qbz191"));
    if(Key==TEXT("lpvo_ring"))return LPVO1to6XAssets::RingPath();
    if(Key==TEXT("skeleton"))return SkeletonMesh;
    if(Key==QBZ191Argent::Stock||Key==QBZ191Argent::Grip)return QBZ191Argent::PartPath(Key,false);
    if(QBZ191Obsidian::IsStock(Key)||Key==QBZ191Obsidian::Magazine)
        return QBZ191Obsidian::PartPath(Key,false);
    if(MuzzleBrakeAssets::IsUpgradedKey(Key))return MuzzleBrakeAssets::MeshPathForFamily(TEXT("QBZ191"),Key);
    if(SuppressorAssets::IsUpgradedKey(Key))return SuppressorAssets::MeshPathForFamily(TEXT("QBZ191"),Key);
    if(Key==TEXT("core_stock"))return TEXT("/Game/Weapons/CoreStock20260914/Meshy0914005605/QBZ191/SM_CoreStock");
    if(Key==TEXT("tactical_telescopic"))return TEXT("/Game/Weapons/TacticalTelescopicStock20260914/QBZ191/SM_TacticalTelescopicStock");
    if(Key==TEXT("qr_performance"))return TEXT("/Game/Weapons/QRPerformanceStock/Meshy20260913/QBZ191/SM_PerformanceStock");
    if(Key==TEXT("angled"))return TEXT("/Game/Weapons/ResonanceGrip_20261220/Meshes/SM_HRX8M_QBZ191");
    return TEXT("/Game/Weapons/QBZ191/Attachments20260913/SM_QBZ191_")+Key;
}
inline UStaticMeshComponent* ConfigureFitted(AActor* Owner,USkeletalMeshComponent* Rifle,UStaticMeshComponent* Part,const FString& Key,bool Enabled,const TCHAR* Bone=TEXT("WPN_root"))
{
    if(Part)Part->SetVisibility(false);
    if(!Enabled)return Part;
    const FString Package=Key==QBZ191Argent::Crown?QBZ191Argent::PartPath(Key,QBZ191Argent::On(Rifle)):
        Key==QBZ191Obsidian::Crown?QBZ191Obsidian::PartPath(Key,QBZ191Obsidian::On(Rifle)):MeshPath(Key);
    auto* Mesh=LoadObject<UStaticMesh>(nullptr,*Package);if(!Mesh)return Part;
    if(!Part){Part=NewObject<UStaticMeshComponent>(Owner);Part->SetupAttachment(Rifle,Bone);Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);Part->SetCastShadow(false);Part->bReceivesDecals=false;Part->RegisterComponent();}
    if(Part->GetStaticMesh()!=Mesh)Part->EmptyOverrideMaterials();
    if(Part->GetAttachParent()!=Rifle||Part->GetAttachSocketName()!=FName(Bone))
        Part->AttachToComponent(Rifle,FAttachmentTransformRules::KeepRelativeTransform,Bone);
    Part->SetOnlyOwnerSee(Rifle->bOnlyOwnerSee);Part->SetOwnerNoSee(Rifle->bOwnerNoSee);
    Part->SetFirstPersonPrimitiveType(Rifle->FirstPersonPrimitiveType);
    Part->SetStaticMesh(Mesh);Part->SetRelativeTransform(FTransform(FQuat::Identity,FVector::ZeroVector,FVector(.01f)));Part->SetVisibility(true);return Part;
}
inline FString AnimationPath(const TCHAR* Family,const TCHAR* Clip)
{
    const FString Kind=FCString::Strcmp(Clip,TEXT("equip"))==0?TEXT("equip_charge"):Clip;
    const TCHAR* Revision=(Kind.Contains(TEXT("reload")) || Kind==TEXT("equip_charge"))?TEXT("Attachments20260913"):TEXT("Refined20260913");
    return FString::Printf(TEXT("/Game/Weapons/QBZ191/%s/Animations/%s/A_QBZ191_%s_%s"),Revision,Family,Family,*Kind);
}
inline FTransform OpticMount(const FString& Variant)
{
    // Source rail crown, in the private QBZ bone's metre frame. Shared optical
    // meshes are centimetres, with X forward and their saddle at Z=0.
    const float Along=Variant==TEXT("lpvo_1_6x")?.09f:Variant==TEXT("prism_scope_2x")?.06f:.08f;
    return FTransform(FQuat(FVector::UpVector,PI*.5f),FVector(.000688f,Along,.096473f),FVector(.01f));
}
// Contact_R1. Adjust from the base transform each time, including on a body
// switch with the same grip. The upright grips share a pose, not a saddle height.
inline FTransform GripMount(const USkeletalMeshComponent* Rifle,const FString& Key)
{
    struct FGripOffsets { double Angled, Prism, Vertical, Tactical, Canted; };
    static const FGripOffsets Factory{0.345009, 0.011015, 0.808171, -1.413816, 0.808171};
    static const FGripOffsets Carbon{-5.726804, -6.060095, -6.569708, -10.247626, -6.569708};
    static const FGripOffsets Argent{-15.103871, -15.436005, -13.952241, -15.446107, -13.952233};
    const bool bArgent=QBZ191Argent::On(Rifle);
    const bool bCarbon=QBZ191Obsidian::On(Rifle);
    const FGripOffsets& Row=bArgent?Argent:bCarbon?Carbon:Factory;
    const double Delta=Key==TEXT("angled")?Row.Angled:Key==TEXT("prism")?Row.Prism:
        Key==TEXT("tactical_vertical")?Row.Tactical:Key==TEXT("canted")?Row.Canted:Row.Vertical;
    FTransform Seat=QBZ191Mounts::Underbarrel(Key);
    // The long Resonance saddle needs both ends on the flat, clear of the end collars.
    const double Along=Key!=TEXT("angled")||bArgent?0.:(bCarbon?6.:-7.5);
    Seat.AddToTranslation(FVector(0,Along*.001,Delta*.001));
    return Seat;
}
inline UStaticMeshComponent* Configure(AActor* Owner,USkeletalMeshComponent* Rifle,UStaticMeshComponent* Part,const TCHAR* Family,bool Enabled)
{
    if(Part)Part->SetVisibility(false);
    if(!Enabled)return Part;
    const FString Key(Family);
    auto* Mesh=LoadObject<UStaticMesh>(nullptr,*MeshPath(Key));if(!Mesh)return Part;
    if(!Part){Part=NewObject<UStaticMeshComponent>(Owner);Part->SetupAttachment(Rifle,TEXT("WPN_root"));Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);Part->SetCastShadow(false);Part->bReceivesDecals=false;Part->RegisterComponent();}
    const FTransform Display=GripMount(Rifle,Key);
    Part->SetStaticMesh(Mesh);Part->SetRelativeTransform(Display);Part->SetVisibility(true);return Part;
}
}
