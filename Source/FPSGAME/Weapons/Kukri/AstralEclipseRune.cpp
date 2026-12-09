#include "AstralEclipseRune.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"

namespace AstralEclipseRune
{
const FName HolderTag(TEXT("HasAstralBladeMotes"));
}

namespace
{
const FName EffectTag(TEXT("AstralBladeMotesFX"));

UInstancedStaticMeshComponent* FindMotes(const UPrimitiveComponent* Blade)
{
    if(!Blade||!Blade->ComponentHasTag(AstralEclipseRune::HolderTag))return nullptr;
    for(const TObjectPtr<USceneComponent>& Child:Blade->GetAttachChildren())
        if(auto* ISM=Cast<UInstancedStaticMeshComponent>(Child.Get());ISM&&ISM->ComponentHasTag(EffectTag))return ISM;
    return nullptr;
}
}

UPrimitiveComponent* AstralEclipseRune::FindBladeMotes(const UPrimitiveComponent* Blade)
{
    return FindMotes(Blade);
}

void AstralEclipseRune::MatchVisibility(const UPrimitiveComponent* Blade)
{
    if(auto* ISM=FindMotes(Blade))
    {
        ISM->SetOnlyOwnerSee(Blade->bOnlyOwnerSee);
        ISM->SetOwnerNoSee(Blade->bOwnerNoSee);
        if(ISM->FirstPersonPrimitiveType!=Blade->FirstPersonPrimitiveType)
            ISM->SetFirstPersonPrimitiveType(Blade->FirstPersonPrimitiveType);
        ISM->SetVisibility(Blade->IsVisible());
        ISM->SetHiddenInGame(Blade->bHiddenInGame);
    }
}

bool AstralEclipseRune::HasAstralMaterial(const UStaticMeshComponent* Blade)
{
    if(!Blade)return false;
    const auto Matches=[](const UStaticMeshComponent* Comp)
    {
        if(!Comp)return false;
        if(const UStaticMesh* Mesh=Comp->GetStaticMesh();Mesh&&Mesh->GetPathName().Contains(TEXT("AstralEclipse")))
            return true;
        for(int32 I=0;I<Comp->GetNumMaterials();++I)
            if(const auto* Mat=Comp->GetMaterial(I);Mat&&Mat->GetPathName().Contains(TEXT("AstralEclipse")))
                return true;
        return false;
    };
    if(Matches(Blade))return true;
    for(const TObjectPtr<USceneComponent>& Child:Blade->GetAttachChildren())
    {
        if(!Child||Child->ComponentHasTag(EffectTag))continue;
        if(const auto* ChildMesh=Cast<UStaticMeshComponent>(Child.Get());Matches(ChildMesh))
            return true;
    }
    return false;
}

void AstralEclipseRune::ClearBladeMotes(UStaticMeshComponent* Blade)
{
    if(!Blade)return;
    Blade->ComponentTags.Remove(HolderTag);
    TArray<USceneComponent*> ToDestroy;
    for(const TObjectPtr<USceneComponent>& Child:Blade->GetAttachChildren())
        if(Child&&Child->ComponentHasTag(EffectTag))ToDestroy.Add(Child.Get());
    for(USceneComponent* Child:ToDestroy)
    {
        if(auto* Owner=Child->GetOwner())Owner->RemoveInstanceComponent(Child);
        Child->DestroyComponent();
    }
}

void AstralEclipseRune::RefreshBladeMotes(UStaticMeshComponent* Blade)
{
    RefreshBladeMotes(Blade,HasAstralMaterial(Blade));
}

void AstralEclipseRune::RefreshBladeMotes(UStaticMeshComponent* Blade,bool bActive)
{
    if(!Blade)return;
    if(!bActive){ClearBladeMotes(Blade);return;}
    auto* World=Blade->GetWorld();
    if(!World||!Blade->IsRegistered()||World->GetNetMode()==NM_DedicatedServer)return;
    Blade->ComponentTags.AddUnique(HolderTag);
    if(FindMotes(Blade)){MatchVisibility(Blade);return;}
    auto* Mesh=LoadObject<UStaticMesh>(nullptr,ShardNeedleMesh);
    auto* Material=LoadObject<UMaterialInterface>(nullptr,BladeMotesMaterial);
    if(!Mesh||!Material)return;
    auto* ISM=NewObject<UInstancedStaticMeshComponent>(Blade,NAME_None,RF_Transient);
    if(auto* Owner=Blade->GetOwner())Owner->AddInstanceComponent(ISM);
    ISM->SetMobility(EComponentMobility::Movable);
    ISM->SetupAttachment(Blade);
    ISM->ComponentTags.Add(EffectTag);
    ISM->SetStaticMesh(Mesh);
    ISM->SetMaterial(0,Material);
    ISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    ISM->SetGenerateOverlapEvents(false);
    ISM->SetCanEverAffectNavigation(false);
    ISM->SetCastShadow(false);
    ISM->SetReceivesDecals(false);
    ISM->bVisibleInRayTracing=false;
    ISM->bAffectDistanceFieldLighting=false;
    ISM->SetCullDistances(0,2600);
    ISM->SetBoundsScale(4.f);
    ISM->SetOnlyOwnerSee(Blade->bOnlyOwnerSee);
    ISM->SetOwnerNoSee(Blade->bOwnerNoSee);
    ISM->FirstPersonPrimitiveType=Blade->FirstPersonPrimitiveType;
    ISM->SetVisibility(Blade->IsVisible());
    ISM->SetHiddenInGame(Blade->bHiddenInGame);
    ISM->NumCustomDataFloats=2;
    ISM->RegisterComponentWithWorld(World);

    // Seed 14 drifting micro prism motes along the crystal dagger blade spine and cheeks.
    constexpr int32 Count=14;
    for(int32 I=0;I<Count;++I)
    {
        const float U=(float(I)+0.5f)/float(Count);
        const float Side=(I&1)?1.f:-1.f;
        const float Z=9.0f+16.5f*U;
        const float X=Side*(0.65f+0.45f*FMath::Sin(U*PI));
        const float Y=Side*(0.55f+0.25f*((I%3)-1));
        const FRotator Rot(12.f*Side,35.f*float(I),Side*(18.f+12.f*U));
        const float Scl=0.011f+0.006f*FMath::Sin(U*PI);
        const int32 Idx=ISM->AddInstance(FTransform(Rot,FVector(X,Y,Z),FVector(Scl,Scl,Scl*1.5f)));
        ISM->SetCustomDataValue(Idx,0,U,false);
        ISM->SetCustomDataValue(Idx,1,0.35f+0.65f*float(I%3)*0.5f,false);
    }
    ISM->MarkRenderStateDirty();
}
