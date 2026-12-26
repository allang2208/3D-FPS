#include "Super90RearGripAssets.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Rendering/SkeletalMeshRenderData.h"

UStaticMeshComponent* Super90RearGripAssets::Configure(AActor* Owner,USkeletalMeshComponent* Host,
    UStaticMeshComponent* Existing,const FString& Variant,bool Enabled)
{
    if(Existing)
    {
        Existing->SetVisibility(false);
        Existing->SetStaticMesh(nullptr);
    }
    auto* Asset=Host?Host->GetSkeletalMeshAsset():nullptr;
    if(!Asset)return Existing;
    // Retired independent rear grip slot: always keep factory S90_FactoryRearGrip visible on all LODs.
    if(const auto* Render=Asset->GetResourceForRendering())
        for(int32 L=0;L<Render->LODRenderData.Num();++L)
            for(int32 S=0;S<Render->LODRenderData[L].RenderSections.Num();++S)
            {
                const int32 M=Render->LODRenderData[L].RenderSections[S].MaterialIndex;
                if(Asset->GetMaterials().IsValidIndex(M)&&Asset->GetMaterials()[M].MaterialSlotName==TEXT("S90_FactoryRearGrip"))
                    Host->ShowMaterialSection(M,S,true,L);
            }
    return Existing;
}
