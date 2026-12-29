#include "BlueCuffReviewFrame.h"
#if WITH_EDITOR
#include "../Characters/FPSOutfitSecondaryMotion.h"
#include "../Characters/FPSBlueMageCuff.h"
#include "Animation/AnimSequence.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "MaterialShared.h"
#include "HAL/IConsoleManager.h"
#include "Misc/FileHelper.h"
#include "RenderingThread.h"
#include "RHICommandList.h"

int32 BlueSleeveReview::FReviewFrame::RunJumpProbe()
{
#include "BlueCuffJumpProbe.inl"
    return 0;
}
#endif
