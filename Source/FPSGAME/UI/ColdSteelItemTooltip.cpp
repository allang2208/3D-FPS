#include "ColdSteelItemTooltip.h"
#include "ColdSteelDetailRules.h"
#include "ColdSteelDisclosureIndicator.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelWeaponIcons.h"
#include "ColdSteelUIStyle.h"
#include "SColdSteelDossierWidgets.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/M249WeaponAssets.h"
#include "Blueprint/WidgetLayoutLibrary.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/ExpandableArea.h"
#include "Components/HorizontalBox.h"
#include "Components/Image.h"
#include "Components/NativeWidgetHost.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/ScrollBox.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Engine/GameInstance.h"
#include "Engine/Texture2D.h"
#include "ImageUtils.h"
#include "InputCoreTypes.h"
#include "Misc/Paths.h"
#include "UObject/ConstructorHelpers.h"

UColdSteelItemTooltip::UColdSteelItemTooltip(const FObjectInitializer& ObjectInitializer) : Super(ObjectInitializer)
{
    static ConstructorHelpers::FObjectFinder<UTexture2D> Atlas(TEXT("/Game/UI/GunsmithWorkbench/EquipmentTooltip/T_EquipmentEffectPulse.T_EquipmentEffectPulse"));
    EffectArrowAtlas=Atlas.Object;
}

void UColdSteelItemTooltip::NativeOnInitialized()
{
    Super::NativeOnInitialized();Scale=ColdSteelUI::PixelScale(this);SetIsFocusable(true);
    Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    WeaponIcons=GetGameInstance()->GetSubsystem<UColdSteelWeaponIcons>();
    Frame=WidgetTree->ConstructWidget<USizeBox>();WidgetTree->RootWidget=Frame;
    auto* Layers=WidgetTree->ConstructWidget<UOverlay>();Frame->SetContent(Layers);
    Shadow=WidgetTree->ConstructWidget<UBorder>();Shadow->SetVisibility(ESlateVisibility::HitTestInvisible);
    auto* ShadowSlot=Layers->AddChildToOverlay(Shadow);ShadowSlot->SetHorizontalAlignment(HAlign_Fill);ShadowSlot->SetVerticalAlignment(VAlign_Fill);
    Surface=WidgetTree->ConstructWidget<UBorder>();
    auto* SurfaceSlot=Layers->AddChildToOverlay(Surface);SurfaceSlot->SetHorizontalAlignment(HAlign_Fill);SurfaceSlot->SetVerticalAlignment(VAlign_Fill);
    Surface->SetHorizontalAlignment(HAlign_Fill);Surface->SetVerticalAlignment(VAlign_Fill);
    RootColumn=WidgetTree->ConstructWidget<UVerticalBox>();Surface->SetContent(RootColumn);

    SetVisibility(ESlateVisibility::Collapsed);
}
void UColdSteelItemTooltip::NativeConstruct()
{
    Super::NativeConstruct();
    if(Model&&!ChangedHandle.IsValid())ChangedHandle=Model->OnChanged.AddUObject(this,&ThisClass::ProfileChanged);
    if(WeaponIcons&&!IconHandle.IsValid())IconHandle=WeaponIcons->OnReady.AddUObject(this,&ThisClass::OnWeaponIconReady);
}
void UColdSteelItemTooltip::NativeDestruct()
{
    if(Model)Model->OnChanged.Remove(ChangedHandle);ChangedHandle.Reset();
    if(WeaponIcons)WeaponIcons->OnReady.Remove(IconHandle);IconHandle.Reset();
    Super::NativeDestruct();
}
float UColdSteelItemTooltip::DesiredTooltipWidth(float ViewportPixelsX) const
{
    const float SafeViewportX = ViewportPixelsX >= 120.f ? ViewportPixelsX : 1920.f;
    const float MaxSafe = FMath::Max(1.f, SafeViewportX - 24.f);
    if (!bPinned) return FMath::Min(ColdSteelDetail::Layout::HoverWidth, MaxSafe);
    if (Presentation.bDualWingEquipment && SafeViewportX >= ColdSteelDetail::Layout::DualWingMinViewport)
        return FMath::Min(ColdSteelDetail::Layout::Width, MaxSafe);
    if (Presentation.bEquipment)
        return FMath::Min(ColdSteelDetail::Layout::SingleWingWidth, MaxSafe);
    return FMath::Min(ColdSteelDetail::Layout::NonEquipPinnedWidth, MaxSafe);
}
bool UColdSteelItemTooltip::UsesSplitWingLayout() const
{
    return bPinned && Presentation.bDualWingEquipment && WidthPixels >= 680.f;
}
FLinearColor UColdSteelItemTooltip::SpineColor() const
{
    if (Presentation.DetailKind == ColdSteelDetail::EKind::Throwable)
    {
        return FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("EB933CFF"))); // Tactical ordnance amber
    }
    if (!Presentation.bEquipment)
    {
        return Presentation.Rarity.IsEmpty() ? ColdSteelUI::HUDGold : ColdSteelUI::RarityColor(Presentation.Rarity);
    }
    if (Presentation.DetailKind == ColdSteelDetail::EKind::Staff || Presentation.DetailKind == ColdSteelDetail::EKind::Spellbook)
    {
        return Presentation.EnhancementLevel >= 10
            ? ColdSteelUI::CornerEnhanced
            : FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("9E82FFFF")));
    }
    if (Presentation.EnhancementLevel >= 10) return ColdSteelUI::CornerEnhanced; // Gold
    if (Presentation.DetailKind == ColdSteelDetail::EKind::Shield) return ColdSteelUI::CornerCrafted; // Emerald
    if (Presentation.DetailKind == ColdSteelDetail::EKind::Bow) return FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("E89B43FF"))); // Amber
    if (Presentation.EnhancementLevel >= 7) return ColdSteelUI::CornerEnchanted; // Azure
    if (Presentation.EnhancementLevel >= 4) return ColdSteelUI::CornerCrafted;   // Emerald
    if (Presentation.bHasEnchantment) return ColdSteelUI::CornerEnchanted;
    return FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("7E9CC6FF"))); // Tactical steel
}
FString UColdSteelItemTooltip::StructureSignature()const
{
    FString Result=bPinned?TEXT("dossier-pinned"):TEXT("dossier-hover");
    Result+=FString::Printf(TEXT("|w:%d|split:%d|kind:%d|eq:%d|wide:%d|enh:%d|mod:%d/%d|enc:%d|encexp:%d|crown:%d:%d"),
        FMath::RoundToInt(WidthPixels), UsesSplitWingLayout()?1:0, int32(Presentation.DetailKind),
        Presentation.bEquipment?1:0, Presentation.bWideIcon?1:0, Presentation.EnhancementLevel>0?1:0,
        Presentation.ModInstalledCount, Presentation.ModTotalSlots, Presentation.bHasEnchantment?1:0,
        bEnchantDetailsExpanded?1:0, Presentation.bCrownInstalled?1:0, Presentation.bCrownActive?1:0);
    if(!Presentation.BenchmarkLabel.IsEmpty())Result+=TEXT("|bm:")+Presentation.BenchmarkLabel+TEXT(":")+Presentation.BenchmarkRefLabel;
    if(!Presentation.ValueScope.IsEmpty())Result+=TEXT("|scope");
    Result+=Presentation.HasLifetimeBar()?TEXT("|lifetime-bar"):TEXT("|no-lifetime-bar");
    for(const FString& Tag:Presentation.HeaderTags)Result+=TEXT("|ht:")+Tag;
    for(const auto& M:Presentation.InstalledMods)Result+=FString::Printf(TEXT("|moditem:%d:%s:%s"),M.Tier,*M.SlotLabel,*M.PartName);
    for(const auto& H:Presentation.HoverHighlights)Result+=FString::Printf(TEXT("|hl:%d:%s:%s:%d"),H.Style,*H.Title,*H.Badge,H.SecondaryBody.IsEmpty()?0:1);
    auto Rows=[&](const TArray<FColdSteelTooltipRow>& Values)
    {for(const auto& R:Values)
        {
            Result+=FString::Printf(TEXT("|%d:%d:%d:%d:%d:%d:%d:%d:%s"),R.bSection,R.bContinuation,R.bStacked,R.bDashedAfter,R.bPreview,R.Tone,R.bHasBar?1:0,R.BarStyle,*R.Label);
            if(Presentation.bEquipment && R.ShowsEffectArrow())Result+=TEXT("|arrow");
            if(R.Label==TEXT("当前词缀"))Result+=R.Value;
        }
    };
    Rows(Presentation.Summary);
    if(!Presentation.SummaryPreview.IsEmpty())
    {
        Result+=TEXT("|summary-preview");
        Rows(Presentation.SummaryPreview);
    }
    if(Presentation.bHasSet)
    {
        Result+=FString::Printf(TEXT("|set:%s:%d:%d:%d:%d"),*Presentation.Set.Name,
            Presentation.Set.Equipped,Presentation.Set.Total,Presentation.Set.bComplete,
            Presentation.Set.Bonuses.Num());
        for(const auto& P:Presentation.Set.Pieces)
            Result+=FString::Printf(TEXT("|sp:%s:%d"),*P.Name,P.bEquipped?1:0);
    }
    if(!Presentation.Cards.IsEmpty())
    {
        const auto& Main=Presentation.Cards.Last();
        for(int32 Index=0;Index<Main.Rows.Num();++Index)
        {
            const auto& R=Main.Rows[Index];if(!R.bPreview)continue;
            Result+=FString::Printf(TEXT("|preview:%d:%d:%d:%d:%d:%d:%d:%s"),Presentation.Cards.Num()-1,Index,R.bSection,R.bContinuation,R.bStacked,R.bDashedAfter,R.Tone,*R.Label);
            if(Presentation.bEquipment && R.ShowsEffectArrow())Result+=TEXT("|arrow");
        }
    }
    if(bPinned)
    {
        Result+=Presentation.ComparisonTitle.IsEmpty()?TEXT("|no-compare"):TEXT("|compare");Rows(Presentation.Comparison);
        for(const auto& C:Presentation.Cards){Result+=TEXT("|")+C.Title;Rows(C.Rows);}
        Result+=FString::Printf(TEXT("|traits:%d"),Presentation.Traits.Num());
        Result+=TEXT("|")+Presentation.Description;
    }
    return Result;
}
void UColdSteelItemTooltip::ShowItem(const FString& Id,FVector2D Anchor,bool Pin,UWidget* Source,const FColdSteelItemTooltipPreview* Preview)
{
    if(IsPinned()&&!Pin)return;
    const bool Changed=InstanceId!=Id||ReturnFocus.Get()!=Source,ModeChanged=bPinned!=Pin;
    if(Preview)PreviewInstance=*Preview;else PreviewInstance.Reset();
    const bool Opening=Changed||ModeChanged||!IsVisible();
    if(Pin && ReadingItemId!=Id)
    {
        ReadingItemId=Id;ReadingDrawerKey.Reset();bEnchantDetailsExpanded=false;
        for(float& Offset:PageScrollPixels)Offset=0.f;
    }
    if(Opening){bPlacementLocked=false;bStartDisclosureIntro=Pin;}
    InstanceId=Id;ReturnFocus=Source;bPinned=Pin;
    if(Changed||ModeChanged||!IsVisible())At=Anchor;
    if(Changed || (Pin && (ModeChanged || !IsVisible())))DetailPage=EDetailPage::Overview;
    if(Changed){Expanded.Reset();bEnchantDetailsExpanded=false;Signature.Empty();IconKey.Empty();}
    if(ModeChanged)Signature.Empty();
    const float NewScale=ColdSteelUI::PixelScale(this);
    if(!FMath::IsNearlyEqual(NewScale,Scale))Signature.Empty();
    Scale=NewScale;
    SetVisibility(Pin?ESlateVisibility::SelfHitTestInvisible:ESlateVisibility::HitTestInvisible);
    Refresh();
    if(Opening && Vertical)Vertical->SetScrollOffset(0.f);
    FitAndPlace(Changed);
    if(Pin && (Opening || (!HasKeyboardFocus() && !HasFocusedDescendants())))SetKeyboardFocus();
}
const FColdSteelItem* UColdSteelItemTooltip::DisplayedItem() const
{
    if(PreviewInstance.IsSet())return &PreviewInstance->Item;
    return Model?Model->FindItem(InstanceId):nullptr;
}
void UColdSteelItemTooltip::ProfileChanged()
{
    if(!PreviewInstance.IsSet())Refresh();
}
void UColdSteelItemTooltip::Refresh()
{
    if(!IsVisible()||!Model)return;
    const auto* Item=DisplayedItem();
    if(!Item||Item->Place==2){Hide(true);return;}
    auto NextContent=BuildColdSteelItemTooltip(*Item,Model,GetGameInstance()->GetSubsystem<UGunsmithSystem>(),PreviewInstance.IsSet()?PreviewInstance->Location:FString());
    const bool HadDetail=DetailBody && bPinned && (NextContent.bEquipment || NextContent.bDualWingEquipment);
    const bool CanPatch=HadDetail && CanPatchDetailValues(NextContent);
    auto Previous=MoveTemp(Presentation);
    Presentation=MoveTemp(NextContent);
    FoodRefreshSeconds=0;

    // Resolve responsive width AFTER NextContent is known so 780px split-wing opens cleanly on frame 1.
    const float ViewportX = float(UWidgetLayoutLibrary::GetViewportSize(this).X);
    const float TargetWidth = DesiredTooltipWidth(ViewportX);
    if (!FMath::IsNearlyEqual(TargetWidth, WidthPixels))
    {
        WidthPixels = TargetWidth;
        Signature.Empty();
    }

    const FString Next=StructureSignature();
    const bool NewFrame=Next!=Signature;
    if(NewFrame){Signature=Next;BuildCards();}
    UpdateRows(CanPatch && !NewFrame ? &Previous : nullptr);
    RefreshIcon();
    SettleSeconds=.15f;
}
void UColdSteelItemTooltip::OnWeaponIconReady(const FString& Recipe)
{
    if (!IsVisible() || !Model || !WeaponIcons) return;
    const auto* Item = DisplayedItem();
    if (Item && WeaponIcons->Supports(*Item) && WeaponIcons->Key(*Item) == Recipe) RefreshIcon();
}
void UColdSteelItemTooltip::RefreshIcon()
{
    if(!IsVisible()||(!ShowcaseIcon.IsValid()&&!Icon)||!Model)return;
    const auto* Item=DisplayedItem();if(!Item)return;
    const bool Live=WeaponIcons&&WeaponIcons->Supports(*Item);
    const FString Key=Live?WeaponIcons->Key(*Item):Presentation.Icon;
    if(IconKey!=Key){IconKey=Key;if(Live)WeaponIcons->Request(*Item);}

    auto ApplyBrush = [&](const FSlateBrush* Brush, UTexture2D* Tex)
    {
        const bool bValid = (Brush && Brush->GetResourceObject()) || Tex != nullptr;
        if (ShowcaseIcon.IsValid())
        {
            const bool bAutoRot = Presentation.bWideIcon;
            const float Angle = (Presentation.DetailKind == ColdSteelDetail::EKind::Melee) ? -90.f : 90.f;
            ShowcaseIcon->SetAutoRotate(bAutoRot, Angle);
            if (Brush && Brush->GetResourceObject())
            {
                if (ShowcaseIcon->GetResourceObject() != Brush->GetResourceObject()) ShowcaseIcon->SetBrush(*Brush);
            }
            else
            {
                if (ShowcaseIcon->GetResourceObject() != Tex) ShowcaseIcon->SetTexture(Tex);
            }
        }
        if (Icon)
        {
            if (Brush && Brush->GetResourceObject())
            {
                if (Icon->GetBrush().GetResourceObject() != Brush->GetResourceObject()) Icon->SetBrush(*Brush);
            }
            else if (Icon->GetBrush().GetResourceObject() != Tex)
            {
                Icon->SetBrushFromTexture(Tex, true);
            }
            Icon->SetVisibility(bValid ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Hidden);
        }
        if (MissingIcon)
        {
            const FString Glyph = ColdSteelInventory::Text(*Item, TEXT("icon_fallback"));
            MissingIcon->SetText(FText::FromString(Glyph.IsEmpty() ? TEXT("?") : Glyph));
            MissingIcon->SetVisibility(bValid ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible);
        }
    };

    if(Live)if(const auto* Brush=WeaponIcons->Find(*Item))
    {
        ApplyBrush(Brush, nullptr);
        return;
    }
    FString CatalogName=Item->Definition;
    if(Live)
    {
        if(const auto* Guns=GetGameInstance()->GetSubsystem<UGunsmithSystem>())
        {
            const FString Variant=UColdSteelWeaponIcons::CatalogVariantIcon(Item->Definition,Guns->Installed(*Item));
            if(!Variant.IsEmpty()&&FPaths::FileExists(FPaths::ProjectContentDir()/TEXT("ColdSteelData/Icons")/(Variant+TEXT(".png"))))
                CatalogName=Variant;
        }
    }
    const FString Path=Live?TEXT("Icons/")+CatalogName+TEXT(".png"):Presentation.Icon;
    if(!Path.IsEmpty()&&!TextureCache.Contains(Path))
        TextureCache.Add(Path,FImageUtils::ImportFileAsTexture2D(FPaths::ProjectContentDir()/TEXT("ColdSteelData")/Path));
    UTexture2D* Texture=TextureCache.FindRef(Path);
    ApplyBrush(nullptr, Texture);
}
void UColdSteelItemTooltip::FitAndPlace(bool)
{
    if(!Cards||!Header)return;
    const FVector2D RawView=UWidgetLayoutLibrary::GetViewportSize(this);
    const FVector2D View=(RawView.X>=120.f&&RawView.Y>=120.f?RawView:FVector2D(1920.,1080.))/Scale;LastViewport=View;
    Frame->SetWidthOverride(WidthPixels/Scale);Frame->ForceLayoutPrepass();
    const FMargin BodyPadding=CastChecked<UVerticalBoxSlot>(BodyHeight->Slot)->GetPadding();
    const float Fixed=Header->GetDesiredSize().Y+(FooterFrame->GetVisibility()==ESlateVisibility::Collapsed?0.f:FooterFrame->GetDesiredSize().Y+1.f/Scale)+BodyPadding.Top+BodyPadding.Bottom;
    const bool Locked=bPinned&&bPlacementLocked;
    FVector2D Point=PlacedAt;
    if(Locked)
    {
        Point.X=FMath::Clamp(Point.X,12/Scale,FMath::Max(12.f/Scale,float(View.X-WidthPixels/Scale-12/Scale)));
        const float MinBody=DetailBody?FMath::Min(float(Cards->GetDesiredSize().Y),150.f/Scale):1.f;
        Point.Y=FMath::Clamp(Point.Y,12/Scale,FMath::Max(12.f/Scale,float(View.Y-Fixed-MinBody-12/Scale)));
    }
    const float Available=FMath::Max(1.f,float(View.Y)-(Locked?float(Point.Y)+12/Scale:24/Scale));
    const float RawNatural=Cards->GetDesiredSize().Y;
    // Keep 6px bottom breathing room so rounded 1px outlines on the last card are never clipped by ScrollBox bounds.
    const float Natural=RawNatural+6.f/Scale;
    const float Body=FMath::Max(1.f,FMath::Min(Natural,Available-Fixed));
    BodyHeight->SetHeightOverride(Body);
    bHorizontalOverflow=false;bVerticalOverflow=RawNatural>Body+.5f;
    Vertical->SetScrollBarVisibility(bVerticalOverflow?ESlateVisibility::Visible:ESlateVisibility::Collapsed);
    Size=FVector2D(WidthPixels/Scale,FMath::Min(Available,Fixed+Body));Frame->SetHeightOverride(Size.Y);
    if(!Locked)
    {
        Point=FVector2D(At.X-Size.X-10/Scale,At.Y+10/Scale);
        if(Point.X<12/Scale)Point.X=At.X+10/Scale;
        if(Point.Y+Size.Y>View.Y-12/Scale)Point.Y=At.Y-Size.Y-10/Scale;
        Point.X=FMath::Clamp(Point.X,12/Scale,FMath::Max(12.f/Scale,float(View.X-Size.X-12/Scale)));
        Point.Y=FMath::Clamp(Point.Y,12/Scale,FMath::Max(12.f/Scale,float(View.Y-Size.Y-12/Scale)));
    }
    PlacedAt=Point;bPlacementLocked=bPinned;
    if(auto* CanvasSlot=Cast<UCanvasPanelSlot>(Slot)){CanvasSlot->SetPosition(Point);CanvasSlot->SetSize(Size);}
}
void UColdSteelItemTooltip::NativeTick(const FGeometry& Geometry,float Delta)
{
    Super::NativeTick(Geometry,Delta);if(!IsVisible())return;
    if(Presentation.HasLifetimeBar())
    {
        FoodRefreshSeconds+=Delta;
        if(FoodRefreshSeconds>=1.f)
        {
            FoodRefreshSeconds=0;
            if(const auto* Item=DisplayedItem())
            {
                RefreshColdSteelFoodTooltip(*Item,Model,Presentation);
                UpdateRows();
            }
        }
    }
    const float NewScale=ColdSteelUI::PixelScale(this);
    const FVector2D Pixels=UWidgetLayoutLibrary::GetViewportSize(this);
    const float Width=DesiredTooltipWidth(float(Pixels.X));
    if(!FMath::IsNearlyEqual(NewScale,Scale)||!FMath::IsNearlyEqual(Width,WidthPixels))
    {
        const float ScrollPixels=Vertical?Vertical->GetScrollOffset()*Scale:0.f;
        At*=Scale/NewScale;PlacedAt*=Scale/NewScale;Scale=NewScale;WidthPixels=Width;Signature=StructureSignature();
        BuildCards();UpdateRows();RefreshIcon();SettleSeconds=.15f;
        if(Vertical)Vertical->SetScrollOffset(ScrollPixels/Scale);
    }
    if(SettleSeconds>0||!LastViewport.Equals(Pixels/Scale))
    {SettleSeconds=FMath::Max(0.f,SettleSeconds-Delta);FitAndPlace(false);}
}
void UColdSteelItemTooltip::Hide(bool Force)
{
    if(IsPinned()&&!Force)return;
    const bool Restore=HasKeyboardFocus()||HasFocusedDescendants();bPinned=false;
    PreviewInstance.Reset();
    SetVisibility(ESlateVisibility::Collapsed);
    if(Restore&&ReturnFocus.IsValid())ReturnFocus->SetKeyboardFocus();
}
void UColdSteelItemTooltip::CloseClicked(){Hide(true);if(ReturnFocus.IsValid())ReturnFocus->SetKeyboardFocus();}
void UColdSteelItemTooltip::OpenCombatParameters()
{
    if(Vertical && ParamsAnchor)
    {
        Vertical->ScrollWidgetIntoView(ParamsAnchor,false,EDescendantScrollDestination::TopOrLeft);
        SettleSeconds=.2f;
    }
}
void UColdSteelItemTooltip::ShowEnhancementDetails()
{
    if(Vertical && FormulaAnchor)
    {
        Vertical->ScrollWidgetIntoView(FormulaAnchor,false,EDescendantScrollDestination::TopOrLeft);
        SettleSeconds=.2f;
        return;
    }
    if(UExpandableArea* Details=Sections.FindRef(TEXT("main:details")))
    {
        Details->SetIsExpanded(true);
        Vertical->ScrollWidgetIntoView(EnhancementTarget ? EnhancementTarget.Get() : Details,false,EDescendantScrollDestination::TopOrLeft);
        SettleSeconds=.3f;
    }
}
void UColdSteelItemTooltip::ToggleEnchantDetails()
{
    bEnchantDetailsExpanded=!bEnchantDetailsExpanded;
    Signature.Empty();
    Refresh();
    FitAndPlace(false);
}
void UColdSteelItemTooltip::ExpansionChanged(UExpandableArea* Area,bool Open)
{
    for(const auto& Pair:Sections)if(Pair.Value==Area)
    {
        Expanded.Add(Pair.Key,Open);
        if(auto Arrow=Disclosures.FindRef(Pair.Key))Arrow->SetExpanded(Open);
        break;
    }
    SettleSeconds=.3f;
}
void UColdSteelItemTooltip::ScrollToSideCards()
{
    if(DetailBody && Vertical){Vertical->ScrollToEnd();return;}
    UExpandableArea* First=nullptr;
    for(const auto& Pair:Sections)if(Pair.Key.StartsWith(TEXT("extra:")))
    {Pair.Value->SetIsExpanded(true);Expanded.Add(Pair.Key,true);if(!First)First=Pair.Value;}
    if(First)Vertical->ScrollWidgetIntoView(First,false);SettleSeconds=.15f;
}
FReply UColdSteelItemTooltip::NativeOnPreviewKeyDown(const FGeometry& G,const FKeyEvent& E)
{
    return Super::NativeOnPreviewKeyDown(G,E);
}
FReply UColdSteelItemTooltip::NativeOnKeyDown(const FGeometry& G,const FKeyEvent& E)
{
    if(E.GetKey()==EKeys::Escape){CloseClicked();return FReply::Handled();}
    if(E.GetKey()==EKeys::Up||E.GetKey()==EKeys::Down){Vertical->SetScrollOffset(FMath::Max(0.f,Vertical->GetScrollOffset()+(E.GetKey()==EKeys::Up?-80:80)/Scale));return FReply::Handled();}
    if(E.GetKey()==EKeys::PageUp||E.GetKey()==EKeys::PageDown){Vertical->SetScrollOffset(FMath::Max(0.f,Vertical->GetScrollOffset()+(E.GetKey()==EKeys::PageUp?-1:1)*BodyHeight->GetHeightOverride()));return FReply::Handled();}
    if(E.GetKey()==EKeys::Home){Vertical->ScrollToStart();return FReply::Handled();}
    if(E.GetKey()==EKeys::End){Vertical->ScrollToEnd();return FReply::Handled();}
    return Super::NativeOnKeyDown(G,E);
}
