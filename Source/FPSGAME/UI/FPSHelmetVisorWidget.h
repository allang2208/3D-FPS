#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Styling/SlateBrush.h"
#include "FPSHelmetVisorWidget.generated.h"

/** Owner-local optical obstruction, below HUD panels and above scope imagery. */
UCLASS()
class FPSGAME_API UFPSHelmetVisorWidget : public UUserWidget
{
    GENERATED_BODY()
public:
    void Configure(class UFPSPlayerBodyComponent* Body, UObject* Surface);
protected:
    virtual int32 NativePaint(const FPaintArgs&,const FGeometry&,const FSlateRect&,
        FSlateWindowElementList&,int32,const FWidgetStyle&,bool) const override;
private:
    TWeakObjectPtr<class UFPSPlayerBodyComponent> Source;
    TWeakObjectPtr<class UCameraComponent> Camera;
    UPROPERTY(Transient) FSlateBrush Visor;
    mutable FVector RestCameraLocation=FVector::ZeroVector;
    mutable double LastMotionTime=0.;
    mutable bool bMotionInitialized=false;
    mutable FQuat PreviousAim=FQuat::Identity;
    mutable FVector2D TurnVelocity=FVector2D::ZeroVector;
    mutable FVector Motion=FVector::ZeroVector;
    mutable FVector MotionVelocity=FVector::ZeroVector;
    mutable FVector LastMaskMotion=FVector::ZeroVector;
    mutable FVector LastScopeCenter=FVector(-1.,-1.,-1.);
    mutable FVector2D LastScopeRadii=FVector2D(-1.,-1.);
    mutable float LastMaskAspect=0.f;
    mutable float LastMaskOpacity=-1.f;
    mutable float LastMaskExpand=-1.f;
    mutable float LastMaskVentScale=-1.f;
    float BaseVentStrength=0.f;
    bool bHasVentStrengthParam=false;
    mutable bool bMaskParametersInitialized=false;
};
