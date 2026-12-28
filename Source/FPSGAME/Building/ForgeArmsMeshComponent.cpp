#include "ForgeArmsMeshComponent.h"
#include "../Characters/FPSArmJointCorrectiveComponent.h"
#include "GameFramework/Actor.h"
#include "Engine/SkinnedAsset.h"

void UForgeArmsMeshComponent::CommitStationPose(const TArray<FTransform>& StationPose,const TArray<int32>& ArmBones)
{
    auto* Owner=GetOwner();
    if(!Owner||!IsRegistered()||!GetSkinnedAsset()||Owner->GetNetMode()==NM_DedicatedServer||
        StationPose.Num()!=GetSkinnedAsset()->GetRefSkeleton().GetNum())return;
    Super::CommitStationPose(StationPose,ArmBones);
    // Forge, assembly and alchemy own the displayed rig outside the pawn.
    // Drive directly after their IK commit, with no additional ticking component.
    if(!IsValid(StationCorrectives))
    {
        StationCorrectives=NewObject<UFPSArmJointCorrectiveComponent>(Owner,NAME_None,RF_Transient);
        Owner->AddInstanceComponent(StationCorrectives);
        StationCorrectives->RegisterComponent();
        StationCorrectives->SetComponentTickEnabled(false);
    }
    StationCorrectives->RefreshStation();
}
