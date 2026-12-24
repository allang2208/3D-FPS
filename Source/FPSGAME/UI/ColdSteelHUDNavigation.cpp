#include "ColdSteelHUDWidget.h"
#include "ColdSteelHUDLayout.h"
#include "ColdSteelAmmoReadout.h"
#include "ColdSteelWorldClock.h"
#include "ColdSteelMapMarkers.h"
#include "ColdSteelDungeonMap.h"
#include "../FPSGAMEPlayerController.h"
#include "StatusEffectsComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/ChestSerpentElite.h"
#include "../Monsters/MonsterCoreStats.h"
#include "../Monsters/LoadbearerResonator.h"
#include "../Dungeons/HedgeWhisperStele.h"
#include "../Movement/HorseRiderComponent.h"
#include "../Movement/StableRidingHorse.h"
#include "../NPC/VillageResidentStatus.h"
#include "../WorldGeneration/VillageDefenseSection.h"
#include "../WorldGeneration/VillageDefenseStairs.h"
#include "../WorldGeneration/HighVillageDefense.h"
#include "Components/Border.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/SizeBox.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "Fonts/FontMeasure.h"
#include "HAL/PlatformTime.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "GameFramework/PlayerController.h"

namespace
{
constexpr double AimPreviewHoldSeconds = 0.08;
constexpr double AimPreviewFadeSeconds = 0.17;
constexpr double AimPreviewTotalSeconds = AimPreviewHoldSeconds + AimPreviewFadeSeconds;

int32 TargetStatusPriority(const FStatusEffectView& V)
{
    static const TSet<FName> HardCC = {
        TEXT("stun"), TEXT("frozen"), TEXT("petrified"), TEXT("fear"),
        TEXT("bind"), TEXT("tentacleEntangled"), TEXT("blind"),
        TEXT("camelFright"), TEXT("waxStiffness")
    };
    static const TSet<FName> VulnOrMark = {
        TEXT("physicalVulnerability"), TEXT("fireVulnerability"), TEXT("breakingSeal"), TEXT("tigerRoar"),
        TEXT("criticalVulnerability"), TEXT("ghostArmorCorrosion"), TEXT("magicVulnerability"),
        TEXT("droneVulnerability"), TEXT("runeMagicVulnerability"), TEXT("marked"),
        TEXT("magicResistanceShred"), TEXT("weakness"), TEXT("foremanDebtMark"),
        TEXT("frostSpiritMark"), TEXT("armorCurse"), TEXT("corrosion"), TEXT("plagueExposure"),
        TEXT("inspire")
    };
    static const TSet<FName> CoreDot = {
        TEXT("bleed"), TEXT("burn"), TEXT("poison"), TEXT("minePoison"), TEXT("mineGasPoison"),
        TEXT("electrified"), TEXT("infection")
    };

    if (HardCC.Contains(V.Type) || V.Name.Contains(TEXT("冻")) || V.Name.Contains(TEXT("眩晕"))
        || V.Name.Contains(TEXT("恐惧")) || V.Name.Contains(TEXT("束缚")) || V.Name.Contains(TEXT("石化")))
        return 0;
    if (VulnOrMark.Contains(V.Type) || V.Name.Contains(TEXT("易伤")) || V.Name.Contains(TEXT("破甲"))
        || V.Name.Contains(TEXT("破防")) || V.Name.Contains(TEXT("标记")))
        return 1;
    if (V.Kind == TEXT("debuff") && (V.Stacks >= 2 || CoreDot.Contains(V.Type)))
        return 2;
    if (V.Kind == TEXT("debuff"))
        return 3;
    return 4;
}
}

void UColdSteelHUDWidget::UpdateAimPreviewTarget(const AFPSGAMECharacter& Player)
{
    const auto* PC = GetOwningPlayer();
    UWorld* World = GetWorld();
    const double Now = FPlatformTime::Seconds();
    if (!PC || !World || bInventoryOpen || bExternalDrawerOpen || bWarehouseOpen
        || PC->bShowMouseCursor || Player.IsAmmoWheelOpen())
    {
        HUDAimPreviewTarget.Reset();
        return;
    }

    FVector Eye;
    FRotator View;
    PC->GetPlayerViewPoint(Eye, View);
    const float RangeCM = Player.IsAiming() ? 6500.f : 3500.f;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ColdSteelTargetAimPreview), false, &Player);
    if (const AStableRidingHorse* Mount = UHorseRiderComponent::MountOf(&Player))
    {
        Query.AddIgnoredActor(Mount);
    }

    FHitResult TraceHit;
    AActor* Candidate = nullptr;
    if (RangedAttackQuery::LineTraceSingle(World, &Player, TraceHit, Eye, Eye + View.Vector() * RangeCM, ECC_Visibility, Query))
    {
        AActor* HitActor = TraceHit.GetActor();
        if (const auto* Resonator = Cast<ALoadbearerResonator>(HitActor); Resonator && Resonator->IsActiveResonator())
        {
            Candidate = HitActor;
        }
        const UMonsterCombatComponent* Combat = (!Candidate && HitActor) ? HitActor->FindComponentByClass<UMonsterCombatComponent>() : nullptr;
        if (!Candidate && !Combat && HitActor && HitActor->GetOwner())
        {
            HitActor = HitActor->GetOwner();
            Combat = HitActor->FindComponentByClass<UMonsterCombatComponent>();
        }
        if (const auto* Serpent=Cast<AChestSerpentElite>(HitActor); Serpent && Serpent->IsDisguised())Combat=nullptr;
        if (HitActor && Combat && !Combat->IsDead() && !RangedAttackQuery::IsFriendlyUnit(&Player, HitActor))
        {
            float Hp = 0.f, MaxHp = 0.f;
            FText Name;
            if (Combat->GetVitals(Hp, MaxHp, Name) && MaxHp > 0.f)
            {
                Candidate = HitActor;
            }
        }
    }

    if (Candidate)
    {
        HUDAimPreviewTarget = Candidate;
        HUDAimPreviewSeenAt = Now;
        HUDAimPreviewDistanceM = float(TraceHit.Distance * 0.01);
    }
    else if (HUDAimPreviewTarget.IsValid() && (Now - HUDAimPreviewSeenAt >= AimPreviewTotalSeconds))
    {
        HUDAimPreviewTarget.Reset();
    }
}

bool UColdSteelHUDWidget::ReadHUDTarget(const AFPSGAMECharacter& Player,FMonsterHitFeedback& Out) const
{
    if(const auto* Section=FocusedDefense.Get())
    {
        Out=FMonsterHitFeedback{};
        Out.Target=FocusedDefense.Get();
        if(Section->IsA<AHighVillageGate>())Out.Name=NSLOCTEXT("VillageDefense","HighGate","石城门 · 升降铁闸");
        else if(Section->IsA<AHighVillageWall>())Out.Name=NSLOCTEXT("VillageDefense","HighWall","石砌高墙");
        else if(Section->IsA<AVillageDefenseStairs>())Out.Name=NSLOCTEXT("VoxelBuilding","VillageWallStairs","城墙石阶");
        else Out.Name=Section->IsA<AVillageDefenseGate>()
            ? NSLOCTEXT("VillageDefense","Gate","村庄城门") : NSLOCTEXT("VillageDefense","Wall","村庄围墙");
        Out.Health=Section->GetHealth();
        Out.MaxHealth=Section->GetMaximumHealth();
        Out.Opacity=1.f;
        Out.bFriendly=true;
        return Out.MaxHealth>0.f;
    }
    if(FocusedResident.IsValid() && FocusedResident==ResidentReadout.Target)
    {
        Out=ResidentReadout;
        Out.bFriendly=true;
        return true;
    }

    auto ReadAimPreview = [&](FMonsterHitFeedback& PreviewOut) -> bool
    {
        AActor* PreviewActor = HUDAimPreviewTarget.Get();
        if (!PreviewActor) return false;
        const double Age = FPlatformTime::Seconds() - HUDAimPreviewSeenAt;
        if (Age >= AimPreviewTotalSeconds) return false;
        if (const auto* Resonator = Cast<ALoadbearerResonator>(PreviewActor))
        {
            if (!Resonator->IsActiveResonator()) return false;
            PreviewOut = FMonsterHitFeedback{};
            if (!Resonator->GetResonatorVitals(PreviewOut.Health, PreviewOut.MaxHealth, PreviewOut.Name) || PreviewOut.MaxHealth <= 0.f)
                return false;
            PreviewOut.Target = PreviewActor;
            PreviewOut.bAimPreview = true;
            PreviewOut.DistanceMeters = HUDAimPreviewDistanceM;
            PreviewOut.Opacity = Age <= AimPreviewHoldSeconds
                ? 1.f
                : FMath::Clamp(1.f - float((Age - AimPreviewHoldSeconds) / AimPreviewFadeSeconds), 0.f, 1.f);
            return PreviewOut.Opacity > 0.01f;
        }
        const auto* Combat = PreviewActor->FindComponentByClass<UMonsterCombatComponent>();
        if (!Combat || Combat->IsDead()) return false;
        PreviewOut = FMonsterHitFeedback{};
        if (!Combat->GetVitals(PreviewOut.Health, PreviewOut.MaxHealth, PreviewOut.Name) || PreviewOut.MaxHealth <= 0.f)
            return false;
        PreviewOut.Target = PreviewActor;
        Combat->GetShield(PreviewOut.Shield, PreviewOut.MaxShield);
        PreviewOut.Toughness = Combat->DisplayToughness();
        PreviewOut.ToughnessThreshold = Combat->ToughnessThreshold;
        PreviewOut.ToughnessPhase = Combat->GetToughnessPhase();
        PreviewOut.ToughnessPhaseRemaining = Combat->ToughnessPhaseSecondsRemaining();
        PreviewOut.ToughnessPhaseDuration = Combat->ToughnessPhaseDuration();
        PreviewOut.bAimPreview = true;
        PreviewOut.DistanceMeters = HUDAimPreviewDistanceM;
        PreviewOut.Opacity = Age <= AimPreviewHoldSeconds
            ? 1.f
            : FMath::Clamp(1.f - float((Age - AimPreviewHoldSeconds) / AimPreviewFadeSeconds), 0.f, 1.f);
        return PreviewOut.Opacity > 0.01f;
    };

    FMonsterHitFeedback CombatHit;
    if (Player.GetMonsterHitFeedback(CombatHit))
    {
        // If the previous hit target is dead or already fading out — or the player aims directly at an active
        // Loadbearer Resonator monolith or WhisperGarden mist stele — promote aim-preview immediately on the top target HUD bar.
        if (HUDAimPreviewTarget.IsValid() && HUDAimPreviewTarget != CombatHit.Target
            && (CombatHit.bKilled || CombatHit.Opacity < 0.85f
                || HUDAimPreviewTarget->IsA<ALoadbearerResonator>()
                || HUDAimPreviewTarget->IsA<AHedgeWhisperStele>()))
        {
            if (ReadAimPreview(Out)) return true;
        }
        CombatHit.bFriendly = false;
        CombatHit.bAimPreview = false;
        Out = CombatHit;
        return true;
    }

    return ReadAimPreview(Out);
}

void UColdSteelHUDWidget::RefreshHUDTargetDisplay()
{
    // Use the established HUD 20 Hz read-only refresh. Never scan world actors or
    // create status components from paint. Reuse local interaction focus + single aim line trace.
    FMonsterHitFeedback Hit;
    ResidentReadout={};
    if(auto* Resident=FocusedResident.Get())VillageResidentStatus::Read(*Resident,ResidentReadout);
    const auto* Player=Cast<AFPSGAMECharacter>(GetOwningPlayerPawn());
    if(Player) UpdateAimPreviewTarget(*Player);
    if(!Player||!ReadHUDTarget(*Player,Hit)||!Hit.Target.IsValid())
    {
        HUDDisplayTarget.Reset();
        HUDTargetLevel.Reset();
        HUDTargetRank = uint8(EMonsterRank::Normal);
        bHUDTargetHasRank = false;
        HUDTargetEffects.Reset();
        return;
    }
    const auto* Target=Hit.Target.Get();
    if(HUDDisplayTarget!=Hit.Target)
    {
        HUDDisplayTarget=Hit.Target;
        HUDTargetLevel.Reset();
        HUDTargetRank = uint8(EMonsterRank::Normal);
        bHUDTargetHasRank = false;
        FMonsterCoreStats Stats;
        if(!Hit.bFriendly && MonsterCoreStats::Get(Target,Stats))
        {
            HUDTargetLevel = FString::Printf(TEXT("Lv.%d"), Stats.Level);
            HUDTargetRank = uint8(Stats.Rank);
            bHUDTargetHasRank = true;
        }
    }
    HUDTargetEffects.Reset();
    if(!Hit.bKilled && (Hit.Health>0.f || !Hit.FriendlyActivity.IsEmpty()))
        if(const auto* Effects=Target->FindComponentByClass<UStatusEffectsComponent>())
        {
            auto Snapshot=Effects->Snapshot();
            if(FocusedDefense.IsValid())
                Snapshot.RemoveAll([](const FStatusEffectView& Effect){return Effect.Kind!=TEXT("debuff");});
            const double SampleNow = FPlatformTime::Seconds();
            HUDTargetEffects.Reserve(Snapshot.Num());
            for(const auto& Effect : Snapshot)
            {
                HUDTargetEffects.Add({Effect, SampleNow, TargetStatusPriority(Effect)});
            }
            HUDTargetEffects.Sort([](const FHUDTargetEffect& A, const FHUDTargetEffect& B)
            {
                if (A.Priority != B.Priority) return A.Priority < B.Priority;
                const bool ATimed = !A.View.Persistent && A.View.Battles < 0 && A.View.Duration > 0.f;
                const bool BTimed = !B.View.Persistent && B.View.Battles < 0 && B.View.Duration > 0.f;
                if (ATimed != BTimed) return ATimed;
                if (ATimed && !FMath::IsNearlyEqual(A.View.Remaining, B.View.Remaining, 0.05f))
                    return A.View.Remaining < B.View.Remaining;
                return A.View.Name < B.View.Name;
            });
        }
}

int32 UColdSteelHUDWidget::PaintHUDNavigation(const FGeometry& G,FSlateWindowElementList& Out,int32 Layer,const FWidgetStyle& Style) const
{
    const float U=1.f/ColdSteelUI::PixelScale(this);
    const auto View=G.GetLocalSize();
    const FColdSteelHUDLayout Layout(View.X/U);
    const FLinearColor Tint=Style.GetColorAndOpacityTint();
    auto Line=[&](const TArray<FVector2D>& Points,const FLinearColor& Color,float Width=1.f)
    {FSlateDrawElement::MakeLines(Out,Layer+1,G.ToPaintGeometry(),Points,ESlateDrawEffect::None,Color*Tint,true,Width*U);};
    auto Corners=[&](const UWidget* Widget,float RadiusPixels=10.f,const FLinearColor& CornerCol=ColdSteelUI::HUDGold)
    {
        if(!Widget||!Widget->IsVisible())return;
        // NativePaint runs after the children: use their current paint geometry,
        // not the tick-space geometry cached before DPI/layout changes.
        const auto& WG=Widget->GetPaintSpaceGeometry();
        const auto Size=WG.GetLocalSize();if(Size.X<2||Size.Y<2)return;
        const auto* Border=Cast<UBorder>(Widget);
        for(int32 X:{0,1})for(int32 Y:{0,1})
        {
            // Follow the panel's actual rounded outline, inset by half the stroke.
            const float Inset=.75f*U;
            const int32 Corner=Y?(X?2:3):(X?1:0);
            const float PanelRadius=Border?Border->Background.OutlineSettings.CornerRadii[Corner]:RadiusPixels*U;
            const float Radius=FMath::Min(PanelRadius,float(FMath::Min(Size.X,Size.Y))*.5f);
            const float ArcRadius=FMath::Max(0.f,Radius-Inset);
            TArray<FVector2D> Points;
            auto Point=[&](FVector2D P){if(X)P.X=Size.X-P.X;if(Y)P.Y=Size.Y-P.Y;Points.Add(P);};
            Point(FVector2D(Radius+6*U,Inset));
            for(int32 I=0;I<=8;++I)
            {
                const float Angle=-PI*.5f-I*(PI*.5f/8);
                Point(FVector2D(Radius+ArcRadius*FMath::Cos(Angle),Radius+ArcRadius*FMath::Sin(Angle)));
            }
            Point(FVector2D(Inset,Radius+6*U));
            FSlateDrawElement::MakeLines(Out,Layer+1,WG.ToPaintGeometry(),Points,
                ESlateDrawEffect::None,CornerCol*Tint,true,1.25f*U);
        }
    };
    auto TopShimmer=[&](const UWidget* Widget,const FLinearColor& ShimmerCol)
    {
        if(!Widget||!Widget->IsVisible())return;
        const auto& WG=Widget->GetPaintSpaceGeometry();
        const auto WSize=WG.GetLocalSize();
        const float InsetX=float(WSize.X)*0.14f;
        const float LineW=float(WSize.X)-InsetX*2.f;
        if(LineW<=12.f)return;
        const FLinearColor Peak=ShimmerCol*Tint;
        TArray<FSlateGradientStop> Stops;
        Stops.Emplace(FVector2f(0.f,0.f),FLinearColor(Peak.R,Peak.G,Peak.B,0.f));
        Stops.Emplace(FVector2f(LineW*0.5f,0.f),Peak);
        Stops.Emplace(FVector2f(LineW,0.f),FLinearColor(Peak.R,Peak.G,Peak.B,0.f));
        FSlateDrawElement::MakeGradient(Out,Layer+1,
            WG.ToPaintGeometry(FVector2D(LineW,FMath::Max(1.f,1.2f*U)),FSlateLayoutTransform(FVector2D(InsetX,0.f))),
            Stops,Orient_Vertical,ESlateDrawEffect::None,FVector4f(0.f));
    };
    const bool DrawerOut=bInventoryOpen||DrawerProgress>KINDA_SMALL_NUMBER||bExternalDrawerOpen;
    // Don't put ornament over foreground drawers or their dimming layer.
    if(!DrawerOut&&!bWarehouseOpen&&WarehouseMotion<=KINDA_SMALL_NUMBER)
    {
        if(TopVitalsSurface&&TopVitalsSurface->IsVisible())
        {
            Corners(TopVitalsTint,10.f,bTopVitalsDangerTheme?ColdSteelUI::Danger:ColdSteelUI::HUDGold);
            TopShimmer(TopVitalsTint,bTopVitalsDangerTheme
                ? ColdSteelUI::Danger.CopyWithNewOpacity(0.65f)
                : ColdSteelUI::HUDGoldLight.CopyWithNewOpacity(0.58f));
            // Prominent pulsing golden aura, sweeping sheen, expanding sonar ripple & star sparkle when attribute points are available.
            if(CachedTopAttrPoints>0&&TopLevelSurface&&TopLevelSurface->IsVisible())
        {
            const double Now=FPlatformTime::Seconds();
            // Track attribute-point increments locally to trigger an immediate 1.8s level-up celebration burst without touching headers.
            static TWeakObjectPtr<const UColdSteelHUDWidget> LastBeaconOwner;
            static int32 LastBeaconPoints=0;
            static double BeaconBurstAt=-10.0;
            if(LastBeaconOwner.Get()!=this)
            {
                LastBeaconOwner=this;
                LastBeaconPoints=CachedTopAttrPoints;
                BeaconBurstAt=-10.0;
            }
            else if(CachedTopAttrPoints>LastBeaconPoints)
            {
                BeaconBurstAt=Now;
                LastBeaconPoints=CachedTopAttrPoints;
            }
            else
            {
                LastBeaconPoints=CachedTopAttrPoints;
            }

            const float Burst=FMath::Clamp(1.f-float((Now-BeaconBurstAt)/1.8),0.f,1.f);
            const float SlowPulse=0.5f+0.5f*FMath::Sin(float(Now*5.2));
            const float FastPulse=0.5f+0.5f*FMath::Sin(float(Now*6.8));
            const FLinearColor GoldGlow=FLinearColor::FromSRGBColor(FColor(255,222,126,255));
            const FLinearColor GoldHot=FLinearColor::FromSRGBColor(FColor(255,246,204,255));

            // 1. Level Badge outer breathing golden halo + pulsing rim + periodic sheen sweep
            const auto& LG=TopLevelSurface->GetPaintSpaceGeometry();
            const auto LSize=LG.GetLocalSize();
            if(LSize.X>12.f&&LSize.Y>12.f)
            {
                // Draw pure hollow rounded-rectangle outline via MakeLines (never fills interior over badge text).
                auto DrawHollowGlow=[&](const FGeometry& HostG,const FVector2D& HostSz,float ExpandPx,float RadiusPx,float StrokePx,const FLinearColor& Col,int32 DrawLayer)
                {
                    if(Col.A<=0.005f||StrokePx<=0.05f)return;
                    const float E=ExpandPx*U;
                    const float X0=-E,Y0=-E;
                    const float X1=float(HostSz.X)+E,Y1=float(HostSz.Y)+E;
                    const float W=X1-X0,H=Y1-Y0;
                    if(W<=1.f||H<=1.f)return;
                    const float R=FMath::Clamp(RadiusPx*U,0.f,FMath::Min(W,H)*0.5f);
                    constexpr int32 Segs=6;
                    TArray<FVector2D> Pts;
                    Pts.Reserve((Segs+1)*4+1);
                    auto AddArc=[&](float CX,float CY,float StartAng,float EndAng)
                    {
                        for(int32 I=0;I<=Segs;++I)
                        {
                            const float Ang=FMath::Lerp(StartAng,EndAng,float(I)/float(Segs));
                            Pts.Emplace(CX+R*FMath::Cos(Ang),CY+R*FMath::Sin(Ang));
                        }
                    };
                    AddArc(X0+R,Y0+R,PI,PI*1.5f);
                    AddArc(X1-R,Y0+R,PI*1.5f,PI*2.f);
                    AddArc(X1-R,Y1-R,0.f,PI*0.5f);
                    AddArc(X0+R,Y1-R,PI*0.5f,PI);
                    if(!Pts.IsEmpty()){const FVector2D ClosePt=Pts[0];Pts.Add(ClosePt);}
                    FSlateDrawElement::MakeLines(Out,DrawLayer,HostG.ToPaintGeometry(),Pts,ESlateDrawEffect::None,Col*Tint,true,StrokePx*U);
                };

                // Soft outer aura + bright breathing rim around the 70x82px Level Badge
                DrawHollowGlow(LG,LSize,3.6f,10.5f,3.2f,GoldGlow.CopyWithNewOpacity(0.18f+0.28f*SlowPulse+0.28f*Burst),Layer+1);
                DrawHollowGlow(LG,LSize,1.6f,9.2f,2.0f,GoldGlow.CopyWithNewOpacity(0.32f+0.36f*SlowPulse+0.20f*Burst),Layer+1);
                DrawHollowGlow(LG,LSize,0.2f,8.0f,1.45f,GoldHot.CopyWithNewOpacity(0.50f+0.45f*SlowPulse+0.05f*Burst),Layer+2);

                // Periodic subtle gold sheen sweep across the badge every 2.0s (low peak opacity keeps LV/digits razor sharp)
                const float SweepPhase=FMath::Fmod(float(Now*0.50),1.f);
                if(SweepPhase<0.55f)
                {
                    const float T=SweepPhase/0.55f;
                    const float SweepW=FMath::Max(10.f*U,float(LSize.X)*0.34f);
                    const float CenterX=float(LSize.X)*(T*1.4f-0.2f);
                    const float LeftX=FMath::Max(1.f*U,CenterX-SweepW*0.5f);
                    const float RightX=FMath::Min(float(LSize.X)-1.f*U,CenterX+SweepW*0.5f);
                    const float ClampedW=RightX-LeftX;
                    if(ClampedW>2.f)
                    {
                        const float SheenAlpha=(0.11f+0.10f*Burst)*FMath::Sin(T*PI);
                        TArray<FSlateGradientStop> SheenStops;
                        SheenStops.Emplace(FVector2f(0.f,0.f),FLinearColor(1.f,0.92f,0.65f,0.f));
                        SheenStops.Emplace(FVector2f(ClampedW*0.5f,0.f),FLinearColor(1.f,0.95f,0.78f,SheenAlpha)*Tint);
                        SheenStops.Emplace(FVector2f(ClampedW,0.f),FLinearColor(1.f,0.92f,0.65f,0.f));
                        FSlateDrawElement::MakeGradient(Out,Layer+1,
                            LG.ToPaintGeometry(FVector2D(ClampedW,float(LSize.Y)-2.f*U),FSlateLayoutTransform(FVector2D(LeftX,1.f*U))),
                            SheenStops,Orient_Vertical,ESlateDrawEffect::None,FVector4f(6.f*U));
                    }
                }

                // 2. Attribute-points "+N" pill high-visibility pulsing beacon + expanding sonar ripple + 4-point star sparkle
                if(TopAttrPointsBadge&&TopAttrPointsBadge->IsVisible())
                {
                    const auto& BG=TopAttrPointsBadge->GetPaintSpaceGeometry();
                    const auto BSize=BG.GetLocalSize();
                    if(BSize.X>6.f&&BSize.Y>6.f)
                    {
                        // Outer soft halo + inner intense gold rim (100% hollow stroke keeps "+N" text crisp)
                        DrawHollowGlow(BG,BSize,4.2f,9.5f,3.2f,GoldGlow.CopyWithNewOpacity(0.24f+0.38f*FastPulse+0.25f*Burst),Layer+1);
                        DrawHollowGlow(BG,BSize,1.6f,7.4f,1.85f,GoldHot.CopyWithNewOpacity(0.52f+0.44f*FastPulse),Layer+2);
                        DrawHollowGlow(BG,BSize,0.2f,6.2f,1.25f,GoldHot.CopyWithNewOpacity(0.72f+0.28f*FastPulse),Layer+2);

                        // Expanding sonar ripple ring every 1.15s (unmistakable beacon in peripheral vision)
                        const float RippleT=FMath::Fmod(float(Now*0.87),1.f);
                        const float RippleEase=1.f-FMath::Pow(1.f-RippleT,2.f);
                        const float RippleExpand=(1.f+9.5f*RippleEase);
                        const float RippleAlpha=(1.f-RippleT)*(0.86f+0.14f*Burst);
                        if(RippleAlpha>0.02f)
                        {
                            DrawHollowGlow(BG,BSize,RippleExpand,6.f+RippleExpand*0.65f,1.5f,GoldHot.CopyWithNewOpacity(RippleAlpha),Layer+2);
                        }

                        // Level-up second faster celebration ring
                        if(Burst>0.02f)
                        {
                            const float BurstEase=1.f-Burst*Burst;
                            const float BurstExpand=2.f+16.f*BurstEase;
                            DrawHollowGlow(BG,BSize,BurstExpand,7.f+BurstExpand*0.6f,2.0f,GoldHot.CopyWithNewOpacity(Burst*0.92f),Layer+2);
                        }

                        // Crisp 4-point star sparkle at top-right corner vertex of "+N" pill
                        const FVector2D StarC(BSize.X-0.5f*U,0.5f*U);
                        const float RayL=(3.2f+3.4f*FastPulse+2.5f*Burst)*U;
                        const float DiagL=RayL*0.46f;
                        const FLinearColor StarCol=GoldHot.CopyWithNewOpacity(0.75f+0.25f*FastPulse)*Tint;
                        auto StarRay=[&](FVector2D D,float W)
                        {
                            FSlateDrawElement::MakeLines(Out,Layer+2,BG.ToPaintGeometry(),
                                {StarC-D,StarC+D},ESlateDrawEffect::None,StarCol,true,W*U);
                        };
                        StarRay(FVector2D(RayL,0.f),1.35f);
                        StarRay(FVector2D(0.f,RayL),1.35f);
                        StarRay(FVector2D(DiagL,DiagL),0.95f);
                        StarRay(FVector2D(DiagL,-DiagL),0.95f);
                    }
                }
            }
        }
        }
        Corners(WorldClock);
        TopShimmer(WorldClock,ColdSteelUI::HUDGoldLight.CopyWithNewOpacity(0.58f));
        {
            const uint8 AmmoAlert=AmmoReadout?AmmoReadout->GetAlertLevel():0u;
            const FLinearColor AmmoCornerCol=AmmoAlert>=2?ColdSteelUI::Danger:AmmoAlert==1?ColdSteelUI::Warning:ColdSteelUI::HUDGold;
            const FLinearColor AmmoShimmerCol=AmmoAlert>=2?ColdSteelUI::Danger.CopyWithNewOpacity(0.68f)
                :AmmoAlert==1?ColdSteelUI::Warning.CopyWithNewOpacity(0.65f):ColdSteelUI::HUDGoldLight.CopyWithNewOpacity(0.58f);
            Corners(AmmoReadout,10.f,AmmoCornerCol);
            TopShimmer(AmmoReadout,AmmoShimmerCol);
        }
        if(TimelineExpansion<=KINDA_SMALL_NUMBER&&TimelineWidthBox&&TimelineWidthBox->IsVisible())
        {
            Corners(TimelineTrackBackground);
            TopShimmer(TimelineTrackBackground,ColdSteelUI::HUDGoldLight.CopyWithNewOpacity(0.58f));
        }
        if(HotbarCanvasSlot)
        {
            Corners(HotbarCanvasSlot->Content);
            TopShimmer(HotbarCanvasSlot->Content,ColdSteelUI::HUDGoldLight.CopyWithNewOpacity(0.54f));
        }
    }
    const auto* PC=GetOwningPlayer();
    if(!PC||DrawerOut||bWarehouseOpen||PC->bShowMouseCursor)return Layer+2;
    const float Width=Layout.CompassWidth*U,Left=(View.X-Width)*.5f,Top=Layout.CompassTop*U;
    const float Heading=FRotator::ClampAxis(PC->GetControlRotation().Yaw);
    // World +X is north, +Y east. This also handles the 359 -> 0 seam.
    // 360-degree compass stays strictly background-free / plate-less (user rule 2026-11-29).
    const auto MajorFont=ColdSteelUI::NumberFont(16*.75f*U,true);
    const auto MinorFont=ColdSteelUI::NumberFont(11*.75f*U);
    const auto Measure=FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
    auto Text=[&](const FString& Value,float X,float Y,const FSlateFontInfo& Font,const FLinearColor& Color)
    {
        const FVector2D Size=Measure->Measure(Value,Font);
        const FVector2D At(X-Size.X*.5f,Y);
        FSlateDrawElement::MakeText(Out,Layer+2,G.ToPaintGeometry(Size,FSlateLayoutTransform(At+FVector2D(U,U))),Value,Font,ESlateDrawEffect::None,FLinearColor(0,0,0,.92f*Color.A)*Tint);
        FSlateDrawElement::MakeText(Out,Layer+3,G.ToPaintGeometry(Size,FSlateLayoutTransform(At)),Value,Font,ESlateDrawEffect::None,Color*Tint);
    };
    // Softly fade compass baseline at left/right 15% edges so there is no abrupt cut line.
    if(Width>12.f)
    {
        const FLinearColor BaseCol=ColdSteelUI::HUDGoldDim*Tint;
        TArray<FSlateGradientStop> LineStops;
        LineStops.Emplace(FVector2f(0.f,0.f),BaseCol.CopyWithNewOpacity(0.f));
        LineStops.Emplace(FVector2f(Width*0.15f,0.f),BaseCol.CopyWithNewOpacity(0.85f*Tint.A));
        LineStops.Emplace(FVector2f(Width*0.85f,0.f),BaseCol.CopyWithNewOpacity(0.85f*Tint.A));
        LineStops.Emplace(FVector2f(Width,0.f),BaseCol.CopyWithNewOpacity(0.f));
        FSlateDrawElement::MakeGradient(Out,Layer+1,
            G.ToPaintGeometry(FVector2D(Width,FMath::Max(1.f,1.f*U)),FSlateLayoutTransform(FVector2D(Left,Top+30*U))),
            LineStops,Orient_Vertical,ESlateDrawEffect::None,FVector4f(0.f));
    }
    static const TCHAR* Directions[]={TEXT("N"),TEXT("NE"),TEXT("E"),TEXT("SE"),TEXT("S"),TEXT("SW"),TEXT("W"),TEXT("NW")};
    const int32 First=FMath::CeilToInt((Heading-60)/5),Last=FMath::FloorToInt((Heading+60)/5);
    for(int32 I=First;I<=Last;++I)
    {
        const int32 Degree=((I*5)%360+360)%360;
        const bool Cardinal=Degree%45==0,Label=Degree%15==0;
        const float X=View.X*.5f+(I*5-Heading)/120.f*Width;
        const float NormDist=FMath::Abs(X-View.X*.5f)/FMath::Max(1.f,Width*.5f);
        const float EdgeAlpha=FMath::SmoothStep(1.f,0.72f,NormDist);
        if(EdgeAlpha<=0.02f)continue;
        const float H=Cardinal?11.f:Label?7.f:4.f;
        const FLinearColor TickCol=(Cardinal?ColdSteelUI::HUDGoldLight:ColdSteelUI::HUDGoldDim).CopyWithNewOpacity(EdgeAlpha);
        Line({FVector2D(X,Top+(30-H)*U),FVector2D(X,Top+30*U)},TickCol);
        if(Cardinal||Label)
            Text(Cardinal?FString(Directions[Degree/45]):FString::FromInt(Degree),X,Top,
                Cardinal?MajorFont:MinorFont,(Cardinal?ColdSteelUI::HUDGoldLight:ColdSteelUI::TextSecondary).CopyWithNewOpacity(EdgeAlpha));
    }
    const float Center=View.X*.5f;
    Line({FVector2D(Center-4*U,Top+37*U),FVector2D(Center,Top+42*U),FVector2D(Center+4*U,Top+37*U)},ColdSteelUI::HUDGoldLight,2.f);
    // Plate-less crisp degree readout (no opaque box behind 045°).
    const auto Badge=ColdSteelUI::RoundedBrush(FLinearColor::White,3*U,FLinearColor::Transparent,0);
    Text(FString::Printf(TEXT("%03d°"),FMath::RoundToInt(Heading)%360),Center,Top+48*U,MajorFont,ColdSteelUI::HUDGoldLight);
    if (const auto* Controller=Cast<AFPSGAMEPlayerController>(PC))
        if (const auto* Markers=Controller->GetMapMarkers(); Markers && PC->GetPawn())
        {
            struct FCompassMarker { const FColdSteelMapMarker* Marker; float Delta; double Metres; };
            TArray<FCompassMarker,TInlineAllocator<FColdSteelMapMarkers::Limit>> Visible;
            const FVector PlayerPosition=PC->GetPawn()->GetActorLocation();
            for (const auto& M:Markers->All()) if (Markers->IsActive(M))
            {
                const FVector Offset=M.Position-PlayerPosition;
                const float Bearing=Offset.SizeSquared2D()<1.?Heading:Offset.Rotation().Yaw;
                Visible.Add({&M,FMath::FindDeltaAngleDegrees(Heading,Bearing),Offset.Size2D()*.01});
            }
            Visible.Sort([](const auto& A,const auto& B){return FMath::Abs(A.Delta)<FMath::Abs(B.Delta);});
            const auto LabelFont=ColdSteelUI::TextFont(12*.75f*U);
            TArray<FBox2D,TInlineAllocator<FColdSteelMapMarkers::Limit>> Labels;
            for (const auto& Item:Visible)
            {
                const auto& M=*Item.Marker;
                const auto Color=FColdSteelMapMarkers::Color(M.ColorIndex);
                const bool bOutside=FMath::Abs(Item.Delta)>60.f;
                const float X=Center+FMath::Clamp(Item.Delta,-60.f,60.f)/120.f*Width;
                const float Y=Top+36*U;
                Line({FVector2D(X,Y-4*U),FVector2D(X+4*U,Y),FVector2D(X,Y+4*U),FVector2D(X-4*U,Y),FVector2D(X,Y-4*U)},Color,1.5f);
                if (bOutside)
                {
                    const float Side=Item.Delta<0?-1.f:1.f;
                    Line({FVector2D(X-Side*3*U,Y+7*U),FVector2D(X+Side*2*U,Y+11*U),FVector2D(X-Side*3*U,Y+15*U)},Color,1.5f);
                }
                // The hit-target card owns the area immediately below the compass during combat.
                if (HUDDisplayTarget.IsValid()) continue;
                const FString Name=M.Label+(M.bReadOnly?TEXT(" · ")+M.OwnerName:FString());
                const FString Distance=FString::Printf(TEXT("%.0f m"),Item.Metres);
                const FString Details=M.bDungeon?Distance+TEXT(" · ")+FColdSteelDungeonMap::FloorName(M.Floor):Distance;
                const FString Suffix=TEXT(" · ")+Details;
                const float Maximum=FMath::Min(210.f*U,Width*.55f);
                const FString Short=ColdSteelUI::Ellipsize(Name,LabelFont,Maximum-Measure->Measure(Suffix,LabelFont).X,*Measure);
                const FString Caption=Short.IsEmpty()?ColdSteelUI::Ellipsize(Details,LabelFont,Maximum,*Measure):Short+Suffix;
                const FVector2D Span=FVector2D(Measure->Measure(Caption,LabelFont))+FVector2D(12,4)*U;
                const float LabelX=FMath::Clamp(X,Left+float(Span.X*.5),Left+Width-float(Span.X*.5));
                for (int32 Row=0;Row<3;++Row)
                {
                    const FVector2D At(LabelX-Span.X*.5,Top+(76+22*Row)*U);
                    const FBox2D Rect(At,At+Span);
                    if (Labels.ContainsByPredicate([&](const auto& Used){return Used.Intersect(Rect.ExpandBy(3.*U));})) continue;
                    Labels.Add(Rect);
                    FSlateDrawElement::MakeBox(Out,Layer+1,G.ToPaintGeometry(Span,FSlateLayoutTransform(At)),&Badge,ESlateDrawEffect::None,ColdSteelUI::GlassTint*Tint);
                    Text(Caption,LabelX,At.Y+2*U,LabelFont,Color);
                    break;
                }
            }
        }
    return Layer+3;
}
