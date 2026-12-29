#include "FPSOutfitRobeCloth.h"
#include "FPSOutfitRobeAnimInstance.h"
#include "FPSPlayerBodyComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"

namespace FPSOutfitRobeCloth
{
static const FName RobeTag(TEXT("OutfitRobeDrape"));
void Initialize(USkeletalMeshComponent* Garment,USkeletalMeshComponent* PoseSource)
{
    if(!Garment||!PoseSource)return;
    Garment->ComponentTags.AddUnique(RobeTag);
    Garment->SetLeaderPoseComponent(nullptr);
    Garment->SetAnimInstanceClass(UFPSOutfitRobeAnimInstance::StaticClass());
    Garment->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Garment->AddTickPrerequisiteComponent(PoseSource);
    Garment->bUseAttachParentBound=false;
    // The cloth-only collision asset is an inner body envelope, not the robe's
    // visible outline (collar, hood and hem). Preserve the authored bounds.
    Garment->bComponentUseFixedSkelBounds=true;
    Garment->SetBoundsScale(1.2f);
    Garment->ClothBlendWeight=0.f;
    Garment->SuspendClothingSimulation();
    Garment->SetComponentTickEnabled(true);
}
static APlayerController* FindViewer(const UWorld* World)
{
    if(World)
        for(auto It=World->GetPlayerControllerIterator();It;++It)
            if(auto* PC=It->Get();PC&&PC->IsLocalController()&&PC->PlayerCameraManager)return PC;
    return nullptr;
}

static void UpdateForView(USkeletalMeshComponent* Garment,float DeltaSeconds,float DistanceSquared,const APlayerController* Viewer)
{
    const auto* Pawn=Cast<APawn>(Garment->GetOwner());
    const bool Local=Pawn&&Pawn->IsLocallyControlled();
    const auto* PlayerBody=Pawn?Pawn->FindComponentByClass<UFPSPlayerBodyComponent>():nullptr;
    const bool bMirrorLive=PlayerBody&&PlayerBody->IsMirrorReflectionActive();
    const bool bPresented=Garment->IsVisible()&&!Garment->bHiddenInGame;
    const bool StaleView=Garment->bOnlyOwnerSee&&Pawn&&!Local;
    const bool Visible=bPresented&&!StaleView&&(!(Local&&Garment->bOwnerNoSee)||bMirrorLive);
    const bool bShadowOnly=bPresented&&!Visible&&Garment->CastShadow&&Garment->bCastHiddenShadow;
    const bool Suspended=Garment->IsClothingSimulationSuspended();
    const float Radius=Suspended?1800.f:2200.f;
    bool Simulate=Visible&&DistanceSquared<Radius*Radius;
    if(Simulate && !Local && PlayerBody && Pawn->GetPlayerState() && !Garment->WasRecentlyRendered(0.5f))
    {
        // A teammate behind our camera can still be visible in a room mirror.
        // Else fade the unseen solver out; the skeletal pose still drives its shadow.
        const APawn* Observer=Viewer?Viewer->GetPawn():nullptr;
        const auto* ObserverBody=Observer?Observer->FindComponentByClass<UFPSPlayerBodyComponent>():nullptr;
        Simulate=ObserverBody&&ObserverBody->IsMirrorReflectionActive();
    }
    if(Simulate&&Suspended)
    {
        Garment->SetForcedLOD(1);
        Garment->ForceClothNextUpdateTeleportAndReset();
        Garment->ResumeClothingSimulation();
    }
    Garment->ClothBlendWeight=Visible?FMath::FInterpConstantTo(Garment->ClothBlendWeight,Simulate?1.f:0.f,DeltaSeconds,4.f):0.f;
    if(!Simulate&&Garment->ClothBlendWeight<=0.f)
    {
        if(!Garment->IsClothingSimulationSuspended())Garment->SuspendClothingSimulation();
    }
    // The hidden world cuirass still supplies the shoulder, sleeve and hem
    // silhouette. Follow the body's bones and shadow LOD without a second cloth solve.
    int32 DesiredLOD=Simulate||Garment->ClothBlendWeight>0.f?1:0;
    if(bShadowOnly)
        if(const auto* Body=Cast<USkinnedMeshComponent>(Garment->GetAttachParent()))
            DesiredLOD=FMath::Min(Body->GetForcedLOD(),Garment->GetNumLODs());
    if(Garment->GetForcedLOD()!=DesiredLOD)Garment->SetForcedLOD(DesiredLOD);
    const bool bNeedsPose=Visible||bShadowOnly;
    if(Garment->IsComponentTickEnabled()!=bNeedsPose)Garment->SetComponentTickEnabled(bNeedsPose);
}

void Update(USkeletalMeshComponent* Garment,float DeltaSeconds)
{
    if(!Garment||!Garment->ComponentHasTag(RobeTag))return;
    const auto* Viewer=FindViewer(Garment->GetWorld());
    const float DistanceSquared=Viewer?FVector::DistSquared(Viewer->PlayerCameraManager->GetCameraLocation(),Garment->GetComponentLocation()):MAX_flt;
    UpdateForView(Garment,DeltaSeconds,DistanceSquared,Viewer);
}

void UpdateAtDistance(USkeletalMeshComponent* Garment,float DeltaSeconds,float DistanceSquared)
{
    if(Garment&&Garment->ComponentHasTag(RobeTag))
        UpdateForView(Garment,DeltaSeconds,DistanceSquared,FindViewer(Garment->GetWorld()));
}
}
