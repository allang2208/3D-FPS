#pragma once
#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Styling/SlateTypes.h"
#include "../Skills/ColdSteelSkillTypes.h"
#include "ColdSteelSkillPage.generated.h"
class UColdSteelStatusModel;
class UTexture2D;
class SBox;
class SScrollBox;
class SButton;

/** Passive skills live in the existing drawer; their effects are owned by the profile model. */
UCLASS()
class FPSGAME_API UColdSteelSkillPage : public UUserWidget
{
    GENERATED_BODY()
public:
    bool GoBack();
    void SetHUD(class UColdSteelHUDWidget* Owner);
    void SetLayoutWidth(float Pixels);
    /** Skill tree right column (2026-11-17): one skill's detail without list, back button or header row. */
    void SetEmbeddedMode() { bEmbedded = true; bDetail = true; }
    void ShowEmbeddedDetail(FName Id,float Width);
protected:
    virtual TSharedRef<SWidget> RebuildWidget() override;
    virtual void ReleaseSlateResources(bool bReleaseChildren) override;
    virtual void NativeTick(const FGeometry& Geometry,float Delta) override;
    virtual FReply NativeOnPreviewMouseButtonDown(const FGeometry&,const FPointerEvent&) override;
    virtual FReply NativeOnMouseButtonUp(const FGeometry&,const FPointerEvent&) override;
    virtual void NativeOnDragDetected(const FGeometry&,const FPointerEvent&,UDragDropOperation*&) override;
private:
    TWeakObjectPtr<UColdSteelHUDWidget> HUD;
    FName PendingDragSkill;
    FSlateRect PressedSkillBounds;
    UPROPERTY(Transient) TObjectPtr<UColdSteelStatusModel> Model;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> IconTexture;
    UPROPERTY(Transient) TMap<FName,TObjectPtr<UTexture2D>> MasteryIconTextures;
    TMap<FName,FSlateBrush> MasteryIconBrushes;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> DodgeIconTexture;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> DexterousHandsIconTexture;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> PistolIconTexture;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> CriticalIconTexture;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> FireballIconTexture;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> IceArmorIconTexture;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> LightningHasteIconTexture;
    TSharedPtr<SButton> MagicArrowRainDetailButton,ElementalArrowDetailButton,IlluminationArrowDetailButton;
    TSharedPtr<SButton> IceArmorDetailButton;
    TSharedPtr<SButton> LightningHasteDetailButton;
    FSlateBrush IceArmorIconBrush;
    FSlateBrush LightningHasteIconBrush;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> IceSpikeIconTexture;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> LightningIconTexture;
    TSharedPtr<SButton> LightningDetailButton;
    FSlateBrush LightningIconBrush;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> HolyLightIconTexture;
    TSharedPtr<SButton> HolyLightDetailButton;
    FSlateBrush HolyLightIconBrush;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> SanctuaryDomainIconTexture;
    TSharedPtr<SButton> SanctuaryDomainDetailButton;
    FSlateBrush SanctuaryDomainIconBrush;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> QuickCombatIconTexture;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> WhirlwindIconTexture;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> DashAttackIconTexture;
    TSharedPtr<SButton> DashAttackDetailButton;
    FSlateBrush DashAttackIconBrush;
    TSharedPtr<SButton> IceSpikeDetailButton;
    FSlateBrush IceSpikeIconBrush;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> HeavyIconTexture;
    TSharedPtr<SBox> Root;
    TSharedPtr<SScrollBox> Scroll;
    TSharedPtr<SButton> DetailButton,PistolDetailButton,CriticalDetailButton,FireballDetailButton,HeavyDetailButton,DodgeDetailButton,DexterousHandsDetailButton,QuickCombatDetailButton,WhirlwindDetailButton,BackButton;
    TArray<TSharedPtr<SButton>> FilterButtons;
    FSlateBrush IconBrush,PistolIconBrush,CriticalIconBrush,FireballIconBrush,HeavyIconBrush,DodgeIconBrush,DexterousHandsIconBrush,QuickCombatIconBrush,WhirlwindIconBrush,CardBrush;
    FName SelectedSkill=TEXT("rifleMastery");
    const FColdSteelSkillDefinition& Definition(FName Id) const;
    FColdSteelSkillProgress Progress(FName Id) const;
    FButtonStyle ActionStyle;
    float Scale=1;
    float PageWidth=720;
    int32 Category=0;
    bool bDetail=false;
    bool bEmbedded=false;
    TSharedRef<SWidget> BuildPage();
    TSharedRef<SWidget> Overview(bool bCompact,FName Id);
    TSharedRef<SWidget> EffectRow(const FString& Caption,int32 Index);
    TSharedRef<SWidget> TrainingCard();
    TSharedRef<SWidget> Paragraph(const FString& Value,float Pixels,const FLinearColor& Color,float Width) const;
    /** Rules / formula prose: Paragraph on the full page, collapsed when embedded in the skill tree. */
    TSharedRef<SWidget> Note(const FString& Value,float Pixels,const FLinearColor& Color,float Width) const;
    TSharedRef<SWidget> Label(const FString& Value,float Pixels,const FLinearColor& Color,bool bNumeric=false) const;
    FString EffectValue(int32 Index,bool bNext) const;
    FReply SelectCategory(int32 Index);
    FReply OpenDetail(FName Id);
    void RefreshLayout();
    UPROPERTY(Transient) TObjectPtr<UTexture2D> MeteorIconTexture;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> FlameArmorIconTexture;
    TSharedPtr<SButton> MeteorDetailButton,FlameArmorDetailButton;
    FSlateBrush MeteorIconBrush,FlameArmorIconBrush;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> DragonBreathIconTexture;
    TSharedPtr<SButton> DragonBreathDetailButton;
    FSlateBrush DragonBreathIconBrush;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> IceWallIconTexture;
    TSharedPtr<SButton> IceWallDetailButton;
    FSlateBrush IceWallIconBrush;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> BlizzardIconTexture;
    TSharedPtr<SButton> BlizzardDetailButton;
    FSlateBrush BlizzardIconBrush;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> AbsoluteZeroIconTexture;
    TSharedPtr<SButton> AbsoluteZeroDetailButton;
    FSlateBrush AbsoluteZeroIconBrush;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> FireTornadoIconTexture;
    TSharedPtr<SButton> FireTornadoDetailButton;
    FSlateBrush FireTornadoIconBrush;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> ThunderJudgmentIconTexture;
    TSharedPtr<SButton> ThunderJudgmentDetailButton;
    FSlateBrush ThunderJudgmentIconBrush;
    UPROPERTY(Transient) TMap<FName,TObjectPtr<UTexture2D>> ElectricIconTextures;
    TMap<FName,FSlateBrush> ElectricIconBrushes;
    TMap<FName,TSharedPtr<SButton>> ElectricDetailButtons;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> UppercutIconTexture;
    FSlateBrush UppercutIconBrush;
    TSharedPtr<SButton> UppercutDetailButton,ChainSlashDetailButton,LeapStrikeDetailButton,ShadowStepDetailButton,ShieldSlamDetailButton,ShieldChargeDetailButton,ShieldThrowDetailButton,CookingDetailButton;
};
