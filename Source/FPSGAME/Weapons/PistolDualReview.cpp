#include "ShotgunAttachmentAuditCommandlet.h"
#include "PistolReviewSession.h"
#include "Engine/GameInstance.h"
#include "GunsmithSystem.h"
#include "PistolCheckFixtureR2.h"
#include "PistolDualWieldComponent.h"
#include "PistolReviewGeometry.h"
#include "DanWesson715WeaponAssets.h"
#include "FPSGunplayAnimInstance.h"
#include "DualPistolReloadTiming.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Characters/FPSPlayerBodyAnimInstance.h"
#include "../Characters/FPSBodyWeaponMeshComponent.h"
#include "../Characters/FPSPlayerBodyGrip.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Skills/FPSCastingMeshComponent.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Animation/AnimSequence.h"
#include "Components/BoxComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Serialization/JsonSerializer.h"

void UShotgunAttachmentAuditCommandlet::ReviewPistolCompletion(FPistolReviewSession& Ctx)
{
    using namespace PistolBodyReview;
    auto* Pawn=Ctx.Pawn;
    auto* World=Ctx.World;
    auto* PC=Ctx.PC;
    auto* Body=Ctx.Body;
    auto* Model=Ctx.Model;
    auto& Seed=Ctx.Seed;
    const auto& Params=Ctx.Params;
    const auto& Check=Ctx.Check;
    auto& Observations=Ctx.Observations;
    auto& SkinProbe=Ctx.SkinProbe;
#include "PistolCompletionReview.inl"
}

void UShotgunAttachmentAuditCommandlet::ReviewPistolStandards(FPistolReviewSession& Ctx)
{
    using namespace PistolBodyReview;
    auto* Pawn=Ctx.Pawn;
    auto* World=Ctx.World;
    auto* Body=Ctx.Body;
    auto* Model=Ctx.Model;
    auto& Seed=Ctx.Seed;
    const auto& Params=Ctx.Params;
    const auto& Check=Ctx.Check;
    auto& Observations=Ctx.Observations;
    auto& SkinProbe=Ctx.SkinProbe;
#include "DualPistolStandardsReview.inl"
}
