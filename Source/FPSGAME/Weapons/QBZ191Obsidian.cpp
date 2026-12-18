#include "QBZ191Obsidian.h"
#include "WeaponPresentationMaterials.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Materials/MaterialInterface.h"
#include "Rendering/SkeletalMeshRenderData.h"

void QBZ191Obsidian::SetTrim(USkeletalMeshComponent* Host,bool Visible)
{
    if(!Host||!Host->GetOwner())return;
    static const FName Marker(TEXT("QBZ191ObsidianTrim"));
    for(USceneComponent* Child:Host->GetAttachChildren())
    {
        if(Child&&Child->ComponentHasTag(Marker))
        {
            if(!Visible)Child->DestroyComponent();
            else Child->SetVisibility(true);
            return;
        }
    }
    if(!Visible)return;
    auto* Asset=LoadObject<UStaticMesh>(nullptr,*Path(TEXT("WideTrim")));
    if(!Asset)return;
    auto* Trim=NewObject<UStaticMeshComponent>(Host->GetOwner());
    Trim->ComponentTags.Add(Marker);
    Trim->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Trim->SetCastShadow(false);Trim->bReceivesDecals=false;
    Trim->bVisibleInRayTracing=false;
    Trim->bAffectDistanceFieldLighting=false;
    Trim->bAffectDynamicIndirectLighting=false;
    Trim->SetCanEverAffectNavigation(false);
    Trim->SetupAttachment(Host,TEXT("WPN_root"));
    Trim->SetStaticMesh(Asset);Trim->SetRelativeScale3D(FVector(.01));
    Trim->SetOnlyOwnerSee(Host->bOnlyOwnerSee);Trim->SetOwnerNoSee(Host->bOwnerNoSee);
    Trim->SetFirstPersonPrimitiveType(Host->FirstPersonPrimitiveType);
    Trim->RegisterComponent();
}

bool QBZ191Argent::On(const USkinnedMeshComponent* Host)
{
    static const FName Identity(TEXT("SK_QBZ191_Argent_Manny"));
    return Host && Host->GetSkinnedAsset() && Host->GetSkinnedAsset()->GetFName()==Identity;
}

bool QBZ191Obsidian::On(const USkinnedMeshComponent* Host)
{
    static const FName Identity(TEXT("SK_QBZ191_Obsidian_Manny"));
    return Host&&Host->GetSkinnedAsset()&&Host->GetSkinnedAsset()->GetFName()==Identity;
}

bool QBZ191Obsidian::Apply(USkeletalMeshComponent* Host,const TMap<FString,FString>& Parts)
{
    if(!Host||!Host->GetSkeletalMeshAsset())return false;
    const FString Body=Parts.FindRef(TEXT("body"));
    if(MatchesBody(Host,Body))return false;
    auto* Current=Host->GetSkeletalMeshAsset();
    if(!CustomOn(Host)&&Current->GetPathName()!=Factory&&
        !Current->GetPathName().StartsWith(TEXT("/Game/Weapons/QBZ191/Attachments20260913/")))return false;
    USkeletalMesh* Next=LoadObject<USkeletalMesh>(nullptr,Body==Id?Mesh:Body==QBZ191Argent::Id?QBZ191Argent::Mesh:Factory);
    if(!Next||Next->GetSkeleton()!=Current->GetSkeleton())return false;

    // Clothing has its own lifetime. Keep only its overrides, and retain masks
    // by slot identity, since order differs between the two artist exports.
    TMap<FName,UMaterialInterface*> Overrides;
    TSet<FName> Hidden;
    const auto& Src=Current->GetMaterials();
    for(int32 I=0;I<Src.Num();++I)
    {
        if(WeaponPresentationMaterials::IsArmSection(Src[I])&&Host->OverrideMaterials.IsValidIndex(I)&&Host->OverrideMaterials[I])
            Overrides.Add(Src[I].MaterialSlotName,Host->OverrideMaterials[I]);
        if(!Host->IsMaterialSectionShown(I,0))Hidden.Add(Src[I].MaterialSlotName);
    }
    Host->EmptyOverrideMaterials();
    Host->SetSkinnedAssetAndUpdate(Next,false);
    const auto& Mats=Next->GetMaterials();
    for(int32 I=0;I<Mats.Num();++I)
        if(auto** Saved=Overrides.Find(Mats[I].MaterialSlotName))Host->SetMaterial(I,*Saved);
    if(const auto* Render=Next->GetResourceForRendering())
        for(int32 L=0;L<Render->LODRenderData.Num();++L)
        {
            Host->ShowAllMaterialSections(L);
            const auto& Sections=Render->LODRenderData[L].RenderSections;
            for(int32 S=0;S<Sections.Num();++S)
            {
                const int32 M=Sections[S].MaterialIndex;
                if(Mats.IsValidIndex(M)&&Hidden.Contains(Mats[M].MaterialSlotName))Host->ShowMaterialSection(M,S,false,L);
            }
        }
    return true;
}
