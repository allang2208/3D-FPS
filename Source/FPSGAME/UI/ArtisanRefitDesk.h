#pragma once
#include "CoreMinimal.h"
#include "ColdSteelUIStyle.h"
#include "GunsmithUIStyle.h"
#include "ColdSteelTextToolTip.h"
#include "ColdSteelScrollBar.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Text/STextBlock.h"

namespace RefitDesk
{
enum class EMark : uint8 { Swap, Pause, Play, Ledger, Details, Revert, Reset, Accept, Close, Left, Right, Wheel, Double, Prev, Next, Slots, Fold, Lock };
TSharedRef<SWidget> Mark(EMark Kind,FLinearColor Ink=ColdSteelUI::HUDGoldLight,float Width=18.f);
TSharedRef<SWidget> Frame(const FSlateBrush& Brush,TSharedRef<SWidget> Inner,FMargin Pad,bool Floating=false);
TSharedRef<SWidget> Rule();
TSharedRef<STextBlock> Copy(const FString& Value,int32 Px=14,FLinearColor Ink=ColdSteelUI::TextPrimary,bool Bold=false);
TSharedRef<SWidget> Button(const FButtonStyle& Style,EMark Kind,TAttribute<FString> Caption,
    TFunction<void()> Action,TAttribute<bool> Active=true,bool Primary=false);
FString Money(int64 Value);
inline EVisibility Visible(bool Show){return Show?EVisibility::Visible:EVisibility::Collapsed;}
inline TSharedRef<SWidget> Scroller(TSharedRef<SScrollBox> Box)
{
    return ColdSteelUI::ApplyGoldScroll(Box,FVector2D(5.f,5.f),FMargin(3,0,0,0),true);
}
}
