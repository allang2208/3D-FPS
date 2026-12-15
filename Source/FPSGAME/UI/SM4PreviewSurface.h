#pragma once
#include "Widgets/Layout/SBorder.h"
#include "InputCoreTypes.h"

DECLARE_DELEGATE_OneParam(FWorkbenchOrbit, FVector2D);
DECLARE_DELEGATE_OneParam(FWorkbenchPan, FVector2D);
DECLARE_DELEGATE_OneParam(FWorkbenchZoom, float);

// Only the central preview owns pointer capture; adjacent equipment controls retain their normal input.
class SM4PreviewSurface : public SBorder
{
public:
    SLATE_BEGIN_ARGS(SM4PreviewSurface) {}
        SLATE_DEFAULT_SLOT(FArguments, Content)
        SLATE_ATTRIBUTE(bool, CanRotate)
        SLATE_EVENT(FWorkbenchOrbit, OnOrbit)
        SLATE_EVENT(FSimpleDelegate, OnOrbitEnd)
        SLATE_EVENT(FWorkbenchPan, OnPan)
        SLATE_EVENT(FWorkbenchZoom, OnZoom)
        SLATE_EVENT(FSimpleDelegate, OnReset)
    SLATE_END_ARGS()
    void Construct(const FArguments& Args)
    {
        CanRotate=Args._CanRotate;Orbit=Args._OnOrbit;OrbitEnd=Args._OnOrbitEnd;Pan=Args._OnPan;Zoom=Args._OnZoom;Reset=Args._OnReset;
        SBorder::Construct(SBorder::FArguments().Padding(0).BorderImage(nullptr)[Args._Content.Widget]);
    }
    virtual FReply OnMouseButtonDown(const FGeometry&,const FPointerEvent& E) override
    {
        const FKey Button=E.GetEffectingButton();
        const bool bLeft=Button==EKeys::LeftMouseButton;
        const bool bRight=Button==EKeys::RightMouseButton&&Pan.IsBound();
        if((!bLeft&&!bRight)||!CanRotate.Get())return FReply::Unhandled();
        if(OrbitEnd.IsBound()&&HasMouseCapture()&&ActiveDragButton.IsValid())return FReply::Handled();
        ActiveDragButton=Button;
        return FReply::Handled().CaptureMouse(SharedThis(this));
    }
    virtual FReply OnMouseMove(const FGeometry& G,const FPointerEvent& E) override
    {
        if(!HasMouseCapture())return FReply::Unhandled();
        if(!CanRotate.Get()||!ActiveDragButton.IsValid()||!E.IsMouseButtonDown(ActiveDragButton))
        {EndGesture();return FReply::Handled().ReleaseMouseCapture();}
        const FVector2D Delta=G.AbsoluteToLocal(E.GetScreenSpacePosition())-G.AbsoluteToLocal(E.GetLastScreenSpacePosition());
        if(ActiveDragButton==EKeys::LeftMouseButton)Orbit.ExecuteIfBound(Delta);
        else if(ActiveDragButton==EKeys::RightMouseButton)
        {
            const FVector2D Size=G.GetLocalSize();
            if(Size.X>1.f&&Size.Y>1.f)Pan.ExecuteIfBound(FVector2D(Delta.X/Size.X,Delta.Y/Size.Y));
        }
        return FReply::Handled();
    }
    virtual FReply OnMouseButtonUp(const FGeometry&,const FPointerEvent& E) override
    {
        if(HasMouseCapture()&&E.GetEffectingButton()==ActiveDragButton)
        {EndGesture();return FReply::Handled().ReleaseMouseCapture();}
        return FReply::Unhandled();
    }
    virtual FReply OnMouseWheel(const FGeometry&,const FPointerEvent& E) override
    {
        if(!CanRotate.Get()||!Zoom.IsBound())return FReply::Unhandled();
        Zoom.Execute(E.GetWheelDelta());return FReply::Handled();
    }
    virtual FReply OnMouseButtonDoubleClick(const FGeometry&,const FPointerEvent& E) override
    {
        if(E.GetEffectingButton()!=EKeys::LeftMouseButton||!CanRotate.Get())return FReply::Unhandled();
        EndGesture();
        Reset.ExecuteIfBound();return FReply::Handled().ReleaseMouseCapture();
    }
    virtual void OnMouseCaptureLost(const FCaptureLostEvent& Event) override
    {
        EndGesture();
        SBorder::OnMouseCaptureLost(Event);
    }
    virtual FCursorReply OnCursorQuery(const FGeometry&,const FPointerEvent&) const override
    {return FCursorReply::Cursor(CanRotate.Get()?(HasMouseCapture()?EMouseCursor::GrabHandClosed:EMouseCursor::GrabHand):EMouseCursor::Default);}
private:
    friend class UArtisanStageReviewCommandlet;
    void EndGesture()
    {
        const bool bLeft=ActiveDragButton==EKeys::LeftMouseButton;
        ActiveDragButton=FKey();
        if(bLeft)OrbitEnd.ExecuteIfBound();
    }
    TAttribute<bool> CanRotate;
    FWorkbenchOrbit Orbit;
    FSimpleDelegate OrbitEnd;
    FWorkbenchPan Pan;
    FWorkbenchZoom Zoom;
    FSimpleDelegate Reset;
    FKey ActiveDragButton;
};
