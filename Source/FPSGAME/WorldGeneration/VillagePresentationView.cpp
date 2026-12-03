#include "VillagePresentationView.h"
#include "../FPSGAMECharacter.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"

namespace
{
static float GBudgetScopeAllowance = 1.0f;
static FAutoConsoleVariableRef CVarBudgetScopeAllowance(
    TEXT("fps.Hills.BudgetScopeAllowance"),
    GBudgetScopeAllowance,
    TEXT("Max magnification multiplier applied to GPU budget distances (VSM shadows, resident RT, interior flicker) inside a scope cone (default 1.0 = physical distance only, preventing ADS shadow/RT spikes)."),
    ECVF_Default);

struct FLocalView
{
    FVector Eye, Forward;
    double FovScale, ScopePower;
    double CameraCosHalfAngle;
    double ScopeCosHalfAngle;
};

const TArray<FLocalView,TInlineAllocator<2>>& LocalViews(UWorld& World)
{
    // The shop actors and PCG groups all sample the same local cameras on the game thread.
    static TWeakObjectPtr<UWorld> LastWorld;
    static uint64 LastFrame = MAX_uint64;
    static TArray<FLocalView,TInlineAllocator<2>> Views;
    if (LastWorld.Get() == &World && LastFrame == GFrameCounter) return Views;
    LastWorld = &World;
    LastFrame = GFrameCounter;
    Views.Reset();
    for (auto It = World.GetPlayerControllerIterator(); It; ++It)
    {
        auto* PC = It->Get();
        if (!PC || !PC->IsLocalController() || !PC->PlayerCameraManager || !PC->GetViewTarget() ||
            (!PC->GetPawn() && PC->GetViewTarget() == PC)) continue;
        auto* Camera = PC->PlayerCameraManager.Get();
        double Power = 1.;
        auto* Character = Cast<AFPSGAMECharacter>(PC->GetPawn());
        if (Character && PC->GetViewTarget() == Character && Character->UsesPhysicalScope() &&
            (Character->IsAiming() || Character->GetScopePresentationAlpha() > .001f))
            Power = FMath::Max(1.f, Character->GetPhysicalScopeMagnification());
        const double HalfFovRad = FMath::DegreesToRadians(FMath::Clamp(double(Camera->GetFOVAngle()), 5., 140.) * .5);
        const double Scale = FMath::Min(1., FMath::Tan(HalfFovRad));
        // Gate main-camera ADS FOV scaling to the forward view cone (+12 deg margin) so objects
        // behind the player are never pulled closer by zooming in.
        const double CameraHalfWithMargin = FMath::Min(FMath::DegreesToRadians(72.), HalfFovRad + FMath::DegreesToRadians(12.));
        const double CameraCos = FMath::Cos(CameraHalfWithMargin);
        // Match the physical scope's actual narrow cone (+5 deg pan margin) instead of a fixed 74 deg wedge.
        const double ScopeHalfRad = Power > 1.001
            ? FMath::Atan(Scale * 0.55 / Power) + FMath::DegreesToRadians(5.)
            : CameraHalfWithMargin;
        const double ScopeCos = FMath::Clamp(FMath::Cos(ScopeHalfRad), 0.80, 0.996);
        Views.Add({Camera->GetCameraLocation(), Camera->GetCameraRotation().Vector(), Scale, Power, CameraCos, ScopeCos});
    }
    return Views;
}
}

bool VillagePresentationView::FCanopyView::Update(UWorld& World, bool& bDiscontinuity)
{
    const auto& Views = LocalViews(World);
    const bool bNowScoped = Views.ContainsByPredicate([](const FLocalView& View) { return View.ScopePower > 1.001; });
    bDiscontinuity = bNowScoped != bScoped || EyesAndScales.Num() != Views.Num();
    bScoped = bNowScoped;
    bool bChanged = bDiscontinuity;
    if (EyesAndScales.Num() != Views.Num())
    {
        EyesAndScales.SetNumZeroed(Views.Num());
        Forwards.SetNumZeroed(Views.Num());
    }
    for (int32 I = 0; I < Views.Num(); ++I)
    {
        const auto& View = Views[I];
        const FVector4d Next(View.Eye, View.FovScale);
        const auto& Prev = EyesAndScales[I];
        const double DistSq = FVector::DistSquared(FVector(Prev), View.Eye);
        const double FovDelta = FMath::Abs(Prev.W - Next.W);
        // Hysteresis on FOV delta avoids triggering a full canopy discontinuity on every single
        // frame of smooth ADS enter/exit interpolation while still reacting to instant jumps/teleports.
        const bool bTeleport = DistSq > FMath::Square(250.);
        const bool bLargeFovJump = FovDelta > 0.16;
        bDiscontinuity |= bTeleport || bLargeFovJump;
        const bool bMoved = DistSq > FMath::Square(40.) || FovDelta > 0.04;
        const bool bTurnedWhileScoped = (View.ScopePower > 1.001 || View.FovScale < 0.85)
            && FVector::DotProduct(Forwards[I], View.Forward) < 0.994;
        if (bDiscontinuity || bMoved || bTurnedWhileScoped)
        {
            bChanged = true;
            EyesAndScales[I] = Next;
            Forwards[I] = View.Forward;
        }
    }
    return bChanged;
}

bool VillagePresentationView::ClosestEye(UWorld& World,const FVector& Center,double Radius,FVector& Eye,double& FovScale)
{
    double Best=MAX_dbl;
    for(const auto& View:LocalViews(World))
    {
        const FVector Offset=Center-View.Eye;
        const double Range=Offset.Size();
        const double Dot=FVector::DotProduct(View.Forward,Offset);
        const double EffectiveFov=Dot>View.CameraCosHalfAngle*Range-Radius?View.FovScale:1.;
        const double Power=View.ScopePower>1.001 && Dot>View.ScopeCosHalfAngle*Range-Radius?View.ScopePower:1.;
        const double Scale=EffectiveFov/Power;
        if(Range*Scale>=Best)continue;
        Best=Range*Scale;Eye=View.Eye;FovScale=Scale;
    }
    return Best<MAX_dbl;
}

double VillagePresentationView::Distance(UWorld& World, const FVector& Center, double Radius, bool* HasView)
{
    const auto& Views = LocalViews(World);
    if (HasView) *HasView = !Views.IsEmpty();
    if (Views.IsEmpty()) return 0.;
    double Nearest = TNumericLimits<double>::Max();
    for (const auto& View : Views)
    {
        const FVector Offset = Center - View.Eye;
        const double Range = Offset.Size();
        const double Dot = FVector::DotProduct(View.Forward, Offset);
        const double EffectiveFov = Dot > View.CameraCosHalfAngle * Range - Radius ? View.FovScale : 1.;
        const double Power = View.ScopePower > 1.001 && Dot > View.ScopeCosHalfAngle * Range - Radius ? View.ScopePower : 1.;
        Nearest = FMath::Min(Nearest, FMath::Max(0., Range - Radius) * EffectiveFov / Power);
    }
    return Nearest;
}

double VillagePresentationView::BudgetDistance(UWorld& World, const FVector& Center, double Radius, bool* HasView)
{
    const auto& Views = LocalViews(World);
    if (HasView) *HasView = !Views.IsEmpty();
    if (Views.IsEmpty()) return 0.;
    const double MaxAllowance = FMath::Clamp(double(GBudgetScopeAllowance), 1., 2.);
    double Nearest = TNumericLimits<double>::Max();
    for (const auto& View : Views)
    {
        const FVector Offset = Center - View.Eye;
        const double Range = Offset.Size();
        double Divisor = 1.;
        if (MaxAllowance > 1.001)
        {
            const double Dot = FVector::DotProduct(View.Forward, Offset);
            if (View.ScopePower > 1.001 && Dot > View.ScopeCosHalfAngle * Range - Radius)
                Divisor = FMath::Min(View.ScopePower, MaxAllowance);
            else if (View.FovScale < 0.999 && Dot > View.CameraCosHalfAngle * Range - Radius)
                Divisor = FMath::Min(1. / FMath::Max(0.1, View.FovScale), MaxAllowance);
        }
        Nearest = FMath::Min(Nearest, FMath::Max(0., Range - Radius) / Divisor);
    }
    return Nearest;
}
