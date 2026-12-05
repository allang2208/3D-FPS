#include "HillsVillageShopSite.h"
#include "VillageInteriorLighting.h"
#include "../Building/ColdSteelWindow.h"
#include "Engine/Level.h"
#include "VillageChimneySmoke.h"
#include "AI/NavigationSystemBase.h"
#include "Components/StaticMeshComponent.h"
#include "Components/LightComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"

namespace HillsVillageShopSite
{
    const FShop Bakery = {
        TEXT("VillageBakery.Ruin"), TEXT("VillageBakery.Restored"), TEXT("VillageBakery.Solid"),
        TEXT("VillageBakery.Window"), NAME_None, VillageShopTorches::EShop::Bakery
    };
    const FShop Gunshop = {
        TEXT("VillageGunshop.Ruin"), TEXT("VillageGunshop.Restored"), TEXT("VillageGunshop.Solid"),
        TEXT("VillageGunshop.Window"), TEXT("VillageGunshop.Service"), VillageShopTorches::EShop::Gunshop
    };
    const FShop TailorShop = {
        TEXT("VillageTailorShop.Ruin"), TEXT("VillageTailorShop.Restored"), TEXT("VillageTailorShop.Solid"),
        TEXT("VillageTailorShop.Window"), NAME_None, VillageShopTorches::EShop::TailorShop
    };

    void Apply(AActor& Site, const FShop& Shop, bool bRepaired)
    {
        TInlineComponentArray<UStaticMeshComponent*> Parts(&Site);
        const bool bIsTailorShop = (Shop.Lighting == VillageShopTorches::EShop::TailorShop);
        for (UStaticMeshComponent* Part : Parts)
        {
            const bool bRuin = Part->ComponentHasTag(Shop.Ruin);
            if (!bRuin && !Part->ComponentHasTag(Shop.Restored)) continue;
            const bool bShow = bRuin != bRepaired;
            Part->SetVisibility(bShow);
            Part->SetHiddenInGame(!bShow);
            const bool bSolid = Part->ComponentHasTag(Shop.Solid);
            const auto Collision = bShow && bSolid
                ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision;
            if (Part->GetCollisionEnabled() != Collision)
            {
                Part->SetCollisionEnabled(Collision);
                if (Site.HasAuthority() && Part->CanEverAffectNavigation())
                    FNavigationSystem::UpdateComponentData(*Part);
            }
            if (bShow && Site.GetNetMode() != NM_DedicatedServer)
            {
                // Pin static architectural/fixture shadow casters in VSM static cache (matching HillsTavernSite).
                const bool bIsHangingSign = Part->ComponentHasTag(TEXT("VillageShop.SignLinks"))
                    || Part->ComponentHasTag(TEXT("VillageShop.SignBoard"));
                if (!bIsHangingSign && Part->CastShadow && Part->Mobility == EComponentMobility::Static
                    && Part->ShadowCacheInvalidationBehavior != EShadowCacheInvalidationBehavior::Rigid)
                {
                    Part->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Rigid;
                    Part->MarkRenderStateDirty();
                }
                // Enclosed Tailor Shop decorative props (armor/garments/accessories): outer shell/floors/roof/solid
                // fixtures keep full Shadows + RT + Lumen DF while non-solid indoor clutter trims RT BLAS & DF cost.
                if (bIsTailorShop && !bRuin && !bSolid && !Part->ComponentHasTag(TEXT("VillageTailorShop.LiveMirror")))
                {
                    if (Part->bVisibleInRayTracing) Part->SetVisibleInRayTracing(false);
                    if (Part->bAffectDistanceFieldLighting)
                    {
                        Part->bAffectDistanceFieldLighting = false;
                        Part->MarkRenderStateDirty();
                    }
                }
            }
        }
        if (const ULevel* Village = Site.GetLevel())
        {
            for (AActor* Actor : Village->Actors)
            {
                if (!IsValid(Actor)) continue;
                if (Actor->ActorHasTag(Shop.Window))
                {
                    if (auto* Window = Cast<AColdSteelWindow>(Actor)) Window->SetRepairAvailable(bRepaired);
                }
                else if (!Shop.Service.IsNone() && Actor->ActorHasTag(Shop.Service))
                {
                    Actor->SetActorHiddenInGame(!bRepaired);
                    Actor->SetActorEnableCollision(bRepaired);
                }
            }
        }
        if (Site.GetNetMode() != NM_DedicatedServer)
        {
            TInlineComponentArray<ULightComponent*> Lamps(&Site);
            for (ULightComponent* Lamp : Lamps)
                if (Lamp->ComponentHasTag(Shop.Restored))
                {
                    auto* PointLamp = Cast<UPointLightComponent>(Lamp);
                    if (bRepaired)
                    {
                        UVillageInteriorLighting::ApplyAppearance(PointLamp);
                        // Diffuse bounce fills approximate indirect bounce directly; disable redundant Lumen GI/Refl cost.
                        if (bIsTailorShop && PointLamp && PointLamp->ComponentHasTag(TEXT("VillageInterior.NoIES"))
                            && PointLamp->SourceRadius >= 70.f)
                        {
                            PointLamp->bAffectGlobalIllumination = false;
                            PointLamp->bAffectReflection = false;
                            PointLamp->SetIndirectLightingIntensity(0.f);
                        }
                    }
                    Lamp->SetVisibility(bRepaired);
                    Lamp->SetHiddenInGame(!bRepaired);
                }
            if (Shop.Lighting == VillageShopTorches::EShop::Bakery) VillageChimneySmoke::Apply(Site,bRepaired);
            VillageShopTorches::Apply(Site, Shop.Lighting, bRepaired);
        }
    }

    bool IsOccupied(const AActor& Site, const FShop& Shop)
    {
        const FTransform& Frame = Site.GetActorTransform();
        FBox Bounds(ForceInit);
        TInlineComponentArray<UStaticMeshComponent*> Parts(&Site);
        for (const UStaticMeshComponent* Part : Parts)
        {
            if (Part->ComponentHasTag(Shop.Solid))
                Bounds += Part->CalcBounds(Part->GetComponentTransform().GetRelativeTransform(Frame)).GetBox();
        }
        if (!Bounds.IsValid) return true;
        Bounds.Max.Z += 4.;
        return Site.GetWorld()->OverlapAnyTestByObjectType(Frame.TransformPosition(Bounds.GetCenter()),
            Frame.GetRotation(), FCollisionObjectQueryParams(ECC_Pawn),
            FCollisionShape::MakeBox(Bounds.GetExtent()*Frame.GetScale3D().GetAbs()),
            FCollisionQueryParams(SCENE_QUERY_STAT(VillageShopRepair), false, &Site));
    }
}
