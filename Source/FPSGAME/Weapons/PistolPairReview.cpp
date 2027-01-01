#include "ShotgunAttachmentAuditCommandlet.h"
#include "PistolReviewSession.h"
#include "PistolDualWieldComponent.h"
#include "FPSGunplayAnimInstance.h"
#include "FPSWeaponFXComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Skills/FPSCastingMeshComponent.h"
#include "Animation/AnimSequence.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"

int32 UShotgunAttachmentAuditCommandlet::ReviewPistolPair(FPistolReviewSession& Ctx)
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
#include "PistolPairPlaybackReview.inl"
    return 0;
}
