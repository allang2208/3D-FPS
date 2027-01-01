#include "ShotgunAttachmentAuditCommandlet.h"
#include "PistolReviewSession.h"
#include "PistolDualWieldComponent.h"
#include "PistolReviewGeometry.h"
#include "Kukri/OffhandKukriAuthoredStrike.h"
#include "Kukri/OffhandKukriAuthoredUppercut.h"
#include "Kukri/KukriRhythm.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Characters/FPSPlayerBodyAnimInstance.h"
#include "../Characters/FPSBodyWeaponMeshComponent.h"
#include "../Characters/FPSPlayerBodyGrip.h"
#include "../Skills/FPSCastingMeshComponent.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Animation/AnimSequence.h"
#include "Engine/World.h"

int32 UShotgunAttachmentAuditCommandlet::ReviewPistolKnife(FPistolReviewSession& Ctx)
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
    const auto& CaseFilter=Ctx.CaseFilter;
    const auto& GeometryRoot=Ctx.GeometryRoot;
    const bool GeometryReview=Ctx.GeometryReview;
#include "PistolOffhandKnifeReview.inl"
    return 0;
}
