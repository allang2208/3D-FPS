#include "HillsUnifiedEntry.h"
#include "TemperateHillsWorld.h"
#include "../UI/TransitLoadingSubsystem.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/Pawn.h"
#include "Components/PrimitiveComponent.h"
#include "Components/MeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkinnedMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/SkinnedAsset.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"
#include "RHI.h"

namespace HillsUnifiedEntry
{
static TAutoConsoleVariable<int32> Unified(TEXT("fps.Hills.UnifiedEntry"),1,
    TEXT("Prioritize the selected hills landing, its playable state and first view. Set 0 before travel to use the previous quick entry."));

bool IsEnabled(const UObject* Context)
{
    const UWorld* World=Context?Context->GetWorld():nullptr;
    if(!World || !World->IsGameWorld() || World->bIsTearingDown || Unified.GetValueOnGameThread()==0)return false;
    static const auto* Progressive=IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Hills.ProgressiveEntry"));
    const auto* GI=World->GetGameInstance();
    const auto* Loading=GI?GI->GetSubsystem<UTransitLoadingSubsystem>():nullptr;
    return Progressive && Progressive->GetInt()!=0 && Loading && !Loading->IsCompletePreloadSelected();
}

bool IsFirstViewReady(const UPrimitiveComponent* Component)
{
    if(!IsValid(Component) || !Component->IsRegistered())return false;
    if(!FApp::CanEverRender() || GUsingNullRHI || !Component->IsVisible() || Component->bHiddenInGame)return true;
    if(const auto* Static=Cast<UStaticMeshComponent>(Component))
        if(!Static->GetStaticMesh() || Static->GetStaticMesh()->IsCompiling() || !Static->GetStaticMesh()->GetRenderData())return false;
    if(const auto* Skinned=Cast<USkinnedMeshComponent>(Component))
        if(!Skinned->GetSkinnedAsset() || Skinned->GetSkinnedAsset()->IsCompiling() || !Skinned->GetSkinnedAsset()->GetResourceForRendering())return false;
    if(Component->IsPSOPrecaching())return false;
#if WITH_EDITOR
    if(const auto* Mesh=Cast<UMeshComponent>(Component))
        for(int32 I=0;I<Mesh->GetNumMaterials();++I)
            if(const auto* Material=Mesh->GetMaterial(I);Material && Material->IsCompiling())return false;
#endif
    return true;
}

FVector ViewAhead(const ATemperateHillsWorld& Hills)
{
    const auto* PC=Hills.GetGameInstance()->GetFirstLocalPlayerController();
    const APawn* Pawn=PC?PC->GetPawn():nullptr;
    if(!Pawn)return Hills.GetStartLocation();
    FVector Lead=Pawn->GetVelocity()*1.5;
    Lead.Z=0.;
    if(Lead.SizeSquared()<FMath::Square(160.))
        Lead=PC->GetControlRotation().Vector().GetSafeNormal2D()*450.;
    return Pawn->GetActorLocation()+Lead.GetClampedToMaxSize(1800.);
}
}
