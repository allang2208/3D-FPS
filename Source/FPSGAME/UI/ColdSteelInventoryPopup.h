#pragma once
#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Styling/SlateTypes.h"
#include "ColdSteelInventoryPopup.generated.h"
class UColdSteelInventoryWidget;
class UColdSteelStatusModel;
class UVerticalBox;
class UEditableTextBox;
class UTextBlock;
UCLASS()
class FPSGAME_API UColdSteelInventoryPopup : public UUserWidget
{
    GENERATED_BODY()
public:
    void Open(UColdSteelInventoryWidget* Board,UColdSteelStatusModel* Model,const FString& Id,FVector2D Anchor,bool SplitOnly);
    void Close(bool RestoreFocus=true);
protected:
    virtual FReply NativeOnPreviewKeyDown(const FGeometry&,const FKeyEvent&)override;
    virtual FReply NativeOnKeyDown(const FGeometry&,const FKeyEvent&)override;
    virtual FReply NativeOnMouseButtonDown(const FGeometry&,const FPointerEvent&)override;
private:
    friend class UColdSteelHUDWidget;
    TWeakObjectPtr<UColdSteelInventoryWidget> OwnerBoard;
    UPROPERTY() TObjectPtr<UColdSteelStatusModel> Model;
    UPROPERTY() TObjectPtr<UVerticalBox> Stack;
    UPROPERTY() TObjectPtr<UEditableTextBox> Quantity;
    /** UE 5.8 UEditableTextBox::SetWidgetStyle 会直接传递 &InStyle 给 SEditableTextBox，需持久成员保活。 */
    UPROPERTY(Transient) FEditableTextBoxStyle QuantityStyle;
    UPROPERTY() TObjectPtr<UTextBlock> Message;
    UPROPERTY() TObjectPtr<UTextBlock> DropCaption;
    FString ItemId;
    float Scale=1;
    bool bConfirmDrop=false;
    UTextBlock* Label(const FString& Text, bool bHeading=false);
    class UButton* Button(const FString& Text);
    UFUNCTION() void Use();
    UFUNCTION() void Split();
    UFUNCTION() void ConfirmSplit();
    UFUNCTION() void Drop();
    UFUNCTION() void OpenGunsmith();
    UFUNCTION() void OpenEnhancement();
    UFUNCTION() void Details();
    UFUNCTION() void SortBag();
    UFUNCTION() void SaveBag();
    UFUNCTION() void Cancel();
    UFUNCTION() void QuantityCommitted(const FText& Text,ETextCommit::Type Type);
};
