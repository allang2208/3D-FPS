#include "BellowSacProjectile.h"
#include "DemolisherBombProjectile.h"
#include "FPSCombatHealthComponent.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/SkinnedMeshComponent.h"
#include "Materials/MaterialInterface.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"

bool ABellowSacProjectile::IsWarningSceneSurface(const FHitResult& Hit)
{
    const UPrimitiveComponent* Component = Hit.GetComponent();
    if (!Component || Hit.bStartPenetrating || Cast<USkinnedMeshComponent>(Component)
        || Component->GetCollisionResponseToChannel(ECC_Visibility) != ECR_Block) return false;
    // Also exclude equipment, child actors and detached corpses carrying health.
    const auto IsUnit = [](const AActor* Actor)
    { return Actor && (Actor->IsA<APawn>() || Actor->FindComponentByClass<UFPSCombatHealthComponent>()); };
    const AActor* Actor = Component->GetOwner();
    for (int32 Depth = 0; Actor && Depth < 8; ++Depth, Actor = Actor->GetOwner())
        if (IsUnit(Actor)) return false;
    Actor = Component->GetOwner();
    for (int32 Depth = 0; Actor && Depth < 8; ++Depth, Actor = Actor->GetAttachParentActor())
        if (IsUnit(Actor)) return false;
    return true;
}

void ABellowSacProjectile::BuildWarningSurface()
{
    bWarningSurfaceBuilt = true;
    if (!WarningRing) return;
    if (UMaterialInterface* V2Mat = ADemolisherBombProjectile::ResolveWarningZoneMaterial())
        WarningRing->SetMaterial(0, V2Mat);
    else if (TelegraphMaterial)
        WarningRing->SetMaterial(0, TelegraphMaterial);

    if (ADemolisherBombProjectile::BuildGroundWarningSurface(
            GetWorld(), this, bSceneContact ? ContactPoint : GetActorLocation(), SurfaceNormal, bSceneContact, BlastRadius, WarningRing))
    {
        ADemolisherBombProjectile::UpdateGroundWarningMaterial(WarningRing, FuseProgress(), 0.35f, BlastRadius);
    }
}
