#include "PolymerMagazine.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/Actor.h"
#include "Rendering/SkeletalMeshRenderData.h"

const TCHAR* PolymerMagazine::MeshPath(bool b201,bool bExtended)
{
    if(b201)return bExtended?
        TEXT("/Game/Weapons/PolymerMagazine191201_20261216/SM_Polymer_201_Long.SM_Polymer_201_Long"):
        TEXT("/Game/Weapons/PolymerMagazine191201_20261216/SM_Polymer_201_Standard.SM_Polymer_201_Standard");
    return bExtended?
        TEXT("/Game/Weapons/PolymerMagazine191201_20261216/SM_Polymer_191_Long.SM_Polymer_191_Long"):
        TEXT("/Game/Weapons/PolymerMagazine191201_20261216/SM_Polymer_191_Standard.SM_Polymer_191_Standard");
}

int32 PolymerMagazine::Capacity(const UStaticMeshComponent* Part)
{
    if(!Part||!Part->GetStaticMesh())return 0;
    static const FName Basic191(TEXT("SM_Polymer_191_Standard")),Long191(TEXT("SM_Polymer_191_Long"));
    static const FName Basic201(TEXT("SM_Polymer_201_Standard")),Long201(TEXT("SM_Polymer_201_Long"));
    const FName Asset=Part->GetStaticMesh()->GetFName();
    if(Asset==Basic191)return 30;
    if(Asset==Long191||Asset==Basic201)return 40;
    return Asset==Long201?50:0;
}

void PolymerMagazine::Show(UStaticMeshComponent* Part,int32 Rounds)
{
    const int32 Limit=Capacity(Part);
    if(!Limit)return;
    // UV1 holds the half-step ordinal of each visible row. Per-primitive data
    // keeps each instance independent, including reused pickup and UI components.
    const float Level=float(FMath::Clamp(Rounds,0,Limit))/64.f;
    const auto& Data=Part->GetCustomPrimitiveData().Data;
    if(!Data.IsValidIndex(DataIndex)||Data[DataIndex]!=Level)
        Part->SetCustomPrimitiveDataFloat(DataIndex,Level);
}

void PolymerMagazine::CopyCount(const UStaticMeshComponent* From,UStaticMeshComponent* To)
{
    if(!Capacity(From))return;
    const auto& Data=From->GetCustomPrimitiveData().Data;
    Show(To,Data.IsValidIndex(DataIndex)?FMath::RoundToInt(Data[DataIndex]*64.f):0);
}

bool PolymerMagazine::Attach(AActor* Owner,USkeletalMeshComponent* Rifle,UStaticMeshComponent*& Part,bool b201,bool bExtended,int32 Rounds)
{
    if(!Owner||!Rifle||!Rifle->GetSkeletalMeshAsset())return false;
    UStaticMesh* Asset=LoadObject<UStaticMesh>(nullptr,MeshPath(b201,bExtended));
    if(!Asset)return false;
    static const FName Slot(TEXT("WPN_SOCKET_Magazine"));
    if(!Part)
    {
        Part=NewObject<UStaticMeshComponent>(Owner);
        Part->SetupAttachment(Rifle,Slot);
        Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Part->SetCastShadow(false);Part->bReceivesDecals=false;
        Part->SetCanEverAffectNavigation(false);
        Part->bVisibleInRayTracing=false;
        Part->bAffectDistanceFieldLighting=false;
        Part->bAffectDynamicIndirectLighting=false;
    }
    else if(Part->GetAttachParent()!=Rifle||Part->GetAttachSocketName()!=Slot)
        Part->AttachToComponent(Rifle,FAttachmentTransformRules::KeepRelativeTransform,Slot);
    if(Part->GetStaticMesh()!=Asset)Part->EmptyOverrideMaterials();
    Part->SetStaticMesh(Asset);
    Part->SetRelativeTransform(FTransform(FQuat::Identity,FVector::ZeroVector,FVector(.01)));
    Part->SetOnlyOwnerSee(Rifle->bOnlyOwnerSee);Part->SetOwnerNoSee(Rifle->bOwnerNoSee);
    Part->SetFirstPersonPrimitiveType(Rifle->FirstPersonPrimitiveType);
    Part->SetHiddenInGame(false);Part->SetVisibility(true);
    if(!Part->IsRegistered())Part->RegisterComponent();
    Show(Part,Rounds);
    if(!b201)
    {
        const USkeletalMesh* Base=Rifle->GetSkeletalMeshAsset();
        if(const auto* Render=Base->GetResourceForRendering())
            for(int32 L=0;L<Render->LODRenderData.Num();++L)
            {
                const auto& Sections=Render->LODRenderData[L].RenderSections;
                for(int32 S=0;S<Sections.Num();++S)
                {
                    const int32 Index=Sections[S].MaterialIndex;
                    if(Base->GetMaterials().IsValidIndex(Index)&&Base->GetMaterials()[Index].MaterialSlotName.ToString().Contains(TEXT("Magazine")))
                        Rifle->ShowMaterialSection(Index,S,false,L);
                }
            }
    }
    return true;
}
