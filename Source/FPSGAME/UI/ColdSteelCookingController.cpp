#include "../FPSGAMEPlayerController.h"
#include "../FPSGAMECharacter.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Building/VoxelBuildComponent.h"
#include "../Building/VoxelBuildPrefabActor.h"
#include "../Building/VoxelBuildWorld.h"
#include "ColdSteelWorldInteraction.h"
#include "ColdSteelCookingWidget.h"
#include "ColdSteelCookingBookWidget.h"
#include "../Building/CookingSystem.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Tasks/ChefApprenticeship.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelHUDWidget.h"
#include "WeatherControlWidget.h"
#include "Blueprint/WidgetBlueprintLibrary.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"

bool AFPSGAMEPlayerController::OpenCooking(AActor* Station, bool bBypassTraceCheck)
{
    if (!IsLocalController() || !GetWorld() || !GetPawn() || IsMoveInputIgnored() || IsLookInputIgnored()
        || CookingPanel || TailoringPanel || AlchemyPanel || WoodworkingPanel || GunsmithPanel || EnhancementPanel || ExpeditionPanel
        || (ColdSteelHUD && (ColdSteelHUD->IsWorldForging() || ColdSteelHUD->IsGunAssembly())))
    {
        return false;
    }
    if (!ColdSteelWorldInteraction::IsCookingBench(Station))
    {
        return false;
    }
    if (bBypassTraceCheck)
    {
        if (FVector::DistSquared(GetPawn()->GetActorLocation(), Station->GetActorLocation()) > FMath::Square(720.f))
        {
            if (auto* Model = GetGameInstance() ? GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr)
            {
                Model->PostNotice(TEXT("距离厨台过远"), TEXT("请走近酒馆厨台后再开灶烹饪"),
                    TEXT("Skills/cooking_life_cold_steel.png"), 2.8f, EColdSteelNoticeTone::Warning);
            }
            return false;
        }
    }
    else if (ColdSteelWorldInteraction::TraceTarget(this) != Station)
    {
        return false;
    }
    if (const auto* Health = GetPawn()->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead())
    {
        return false;
    }
    if (auto* Model = GetGameInstance() ? GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr)
    {
        if (!UDevelopmentTuningSubsystem::IsFreeCrafting(Model)
            && !ChefApprenticeship::HasLearnedCookingSkill(Model->ProfileView()))
        {
            Model->PostNotice(TEXT("尚未习得厨艺"), TEXT("请先向酒馆一楼厨房的主厨学习厨艺"),
                TEXT("Skills/cooking_life_cold_steel.png"), 3.2f, EColdSteelNoticeTone::Warning);
            return false;
        }
    }
    const auto* Piece = Cast<AVoxelBuildPrefabActor>(Station);
    const auto* BuildWorld = Piece ? Cast<AVoxelBuildWorld>(Piece->GetOwner()) : nullptr;
    if (!Piece || Piece->IsFalling() || !BuildWorld || !BuildWorld->HasPrefabAt(Piece->AnchorCell()))
    {
        return false;
    }

    if (StandaloneCookingManual && StandaloneCookingManual->IsReaderOpen())
    {
        CloseCookingManualReader();
    }
    bCookingReturnToCursor = IsCursorOnlyInteraction();
    UWidgetBlueprintLibrary::CancelDragDrop();
    if (WeatherPanel && WeatherPanel->IsPanelOpen()) WeatherPanel->SetPanelOpen(false);
    if (VoxelBuilder && VoxelBuilder->IsPanelOpen()) VoxelBuilder->ClosePanel();
    if (ColdSteelHUD)
    {
        ColdSteelHUD->CancelQuickDrag();
        ColdSteelHUD->HideItemTooltip(true);
        if (ColdSteelHUD->IsInventoryOpen()) ColdSteelHUD->ToggleInventory();
    }

    if (auto* C = Cast<AFPSGAMECharacter>(GetPawn()))
    {
        C->SuspendWeaponForMenu();
        if (auto* Move = C->GetCharacterMovement()) Move->StopMovementImmediately();
    }

    CookingPanel = CreateWidget<UColdSteelCookingWidget>(this);
    if (!CookingPanel || !CookingPanel->Configure(Station))
    {
        if (CookingPanel) CookingPanel->EndSession();
        CookingPanel = nullptr;
        if (auto* C = Cast<AFPSGAMECharacter>(GetPawn()))
        {
            C->ApplyColdSteelProfile(GetGameInstance()->GetSubsystem<UColdSteelStatusModel>());
        }
        bCookingReturnToCursor = false;
        return false;
    }

    CookingPanel->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    CookingPanel->AddToViewport(60);
    if (ColdSteelHUD) ColdSteelHUD->SetCookingManagement(true);
    FlushPressedKeys();
    SetIgnoreMoveInput(true);
    SetIgnoreLookInput(true);
    bShowMouseCursor = true;
    FInputModeUIOnly Mode;
    Mode.SetWidgetToFocus(CookingPanel->TakeWidget());
    Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
    SetInputMode(Mode);
    CookingPanel->SetKeyboardFocus();
    return true;
}

bool AFPSGAMEPlayerController::IsCookingPanelUnderLocation(FVector2D ScreenPosition) const
{
    return CookingPanel && CookingPanel->ContainsManagement(ScreenPosition);
}

void AFPSGAMEPlayerController::CloseCooking()
{
    if (!CookingPanel) return;
    if (CookingPanel->BeginAnimatedClose()) return;
    auto* Closing = CookingPanel.Get();
    CookingPanel = nullptr;
    Closing->EndSession();
    Closing->RemoveFromParent();
    if (auto* C = Cast<AFPSGAMECharacter>(GetPawn()))
    {
        C->ApplyColdSteelProfile(GetGameInstance()->GetSubsystem<UColdSteelStatusModel>());
    }
    if (IsLocalController() && GetNetMode() != NM_DedicatedServer)
    {
        FlushPressedKeys();
        SetIgnoreMoveInput(false);
        SetIgnoreLookInput(false);
        bShowMouseCursor = bCookingReturnToCursor;
        if (bCookingReturnToCursor)
        {
            FInputModeGameAndUI Mode;
            Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
            Mode.SetHideCursorDuringCapture(false);
            SetInputMode(Mode);
        }
        else
        {
            SetInputMode(FInputModeGameOnly());
        }
    }
    bCookingReturnToCursor = false;
}

bool AFPSGAMEPlayerController::OpenCookingManualReader(FName InitialRecipeId)
{
    if (!IsLocalController() || !GetWorld() || GetNetMode() == NM_DedicatedServer) return false;
    if (CookingPanel)
    {
        CookingPanel->OpenCookingManual(InitialRecipeId);
        return true;
    }
    auto* GI = GetGameInstance();
    auto* Cooking = GI ? GI->GetSubsystem<UColdSteelCookingSystem>() : nullptr;
    auto* Model = GI ? GI->GetSubsystem<UColdSteelStatusModel>() : nullptr;
    if (!Cooking || !Model) return false;

    if (ColdSteelHUD)
    {
        ColdSteelHUD->CancelQuickDrag();
        ColdSteelHUD->HideItemTooltip(true);
    }
    if (!StandaloneCookingManual)
    {
        StandaloneCookingManual = CreateWidget<UColdSteelCookingBookPreviewWidget>(this);
        if (!StandaloneCookingManual) return false;
        StandaloneCookingManual->OnReaderClosed.BindUObject(this, &AFPSGAMEPlayerController::CloseCookingManualReader);
        StandaloneCookingManual->AddToViewport(340);
    }
    StandaloneCookingManual->SetVisibility(ESlateVisibility::Visible);
    StandaloneCookingManual->Configure(Cooking, Model, InitialRecipeId, /*bInAllowStartCooking=*/false);
    StandaloneCookingManual->SetKeyboardFocus();
    return true;
}

bool AFPSGAMEPlayerController::IsCookingManualReaderOpen() const
{
    return StandaloneCookingManual && StandaloneCookingManual->IsInViewport()
        && StandaloneCookingManual->GetVisibility() != ESlateVisibility::Collapsed
        && StandaloneCookingManual->IsReaderOpen();
}

void AFPSGAMEPlayerController::CloseCookingManualReader()
{
    if (!StandaloneCookingManual) return;
    StandaloneCookingManual->ReleasePreview(false);
    StandaloneCookingManual->SetVisibility(ESlateVisibility::Collapsed);
    if (ColdSteelHUD && ColdSteelHUD->IsInventoryOpen())
    {
        if (UWidget* Target = ColdSteelHUD->GetDesiredFocusTarget())
        {
            Target->SetKeyboardFocus();
        }
        else
        {
            ColdSteelHUD->SetKeyboardFocus();
        }
    }
}

void UColdSteelHUDWidget::SetCookingManagement(bool Open)
{
    if (bCookingManagement == Open && bInventoryOpen == Open) return;
    if (Open)
    {
        HideForgingInstantly();
        HideWorkbenchInstantly();
        HideSmeltingInstantly();
        CloseWarehouse();
        CloseShop();
        SetInventoryTab(false);
    }
    bCookingManagement = Open;
    // The cooking controller owns input until the entire two-stage cooking session closes.
    TGuardValue<bool> Guard(bCookingInventoryTransition, true);
    SetInventoryOpen(Open);
}

void UColdSteelHUDWidget::SetCookingDrawerOpen(bool Open)
{
    // Keep the paired 50/50 layout until both the backpack and cooking drawer finish sliding off-screen.
    TGuardValue<bool> Guard(bCookingInventoryTransition, true);
    SetInventoryOpen(Open);
}
