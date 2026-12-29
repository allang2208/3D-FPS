#include "BlueCuffReviewFrame.h"
#if WITH_EDITOR
#include "BlueCuffReviewClock.h"
#include "../Characters/FPSOutfitSecondaryMotion.h"
#include "../Characters/FPSBlueMageCuff.h"
#include "Animation/AnimSequence.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Misc/FileHelper.h"

int32 BlueSleeveReview::FReviewFrame::RunCost()
{
#include "BlueCuffCost.inl"
    return 0;
}
#endif
