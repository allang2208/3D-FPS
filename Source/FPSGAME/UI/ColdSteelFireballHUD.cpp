#include "ColdSteelHUDWidget.h"
#include "ColdSteelQuickSlot.h"
#include "../Weapons/RuneOrbBladesComponent.h"
#include "../Weapons/StarMarrowComponent.h"
#include "../Weapons/HK416SilentHunterPulseComponent.h"
#include "../Weapons/HK416HeavyHydraulicComponent.h"
#include "../Weapons/QBZ191HeatComponent.h"
#include "../Weapons/AKMFireLanceKineticComponent.h"
#include "../Weapons/Staff/StaffWeaponComponent.h"
#include "Components/Border.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"

// The former fixed Q fireball presentation now follows every mixed shortcut binding.
void UColdSteelHUDWidget::BuildQuickSlot(UOverlay* Overlay,int32 Index,FName FixedSkill)
{
    auto* QuickSlotWidget=CreateWidget<UColdSteelQuickSlot>(GetOwningPlayer());QuickSlotWidget->Configure(this,Index,FixedSkill);
    auto* QuickSlotLayout=Overlay->AddChildToOverlay(QuickSlotWidget);
    QuickSlotLayout->SetHorizontalAlignment(HAlign_Fill);QuickSlotLayout->SetVerticalAlignment(VAlign_Fill);
    QuickSlots.Add(QuickSlotWidget);
}
void UColdSteelHUDWidget::RefreshQuickBar()
{
    for(int32 Index=0;Index<QuickSlots.Num();++Index)
    {
        if(QuickSlotSurfaces.IsValidIndex(Index)&&QuickSlotSurfaces[Index]&&QuickSlotSurfaces[Index]->GetVisibility()==ESlateVisibility::Collapsed)continue;
        if(QuickSlots[Index])QuickSlots[Index]->Refresh();
    }
    // The fixed G slot follows the equipped weapon; it never consumes a learned-skill binding.
    if(RuneBladesSlotSurface&&RuneBladesDivider)
    {
        const APawn* OwningPawn=GetOwningPlayerPawn();
        const int32 CompCount=OwningPawn?OwningPawn->GetComponents().Num():0;
        if(CachedQuickBarPawn.Get()!=OwningPawn||CachedQuickBarPawnComponents!=CompCount)
        {
            CachedQuickBarPawn=OwningPawn;
            CachedQuickBarPawnComponents=CompCount;
            CachedQuickBarBlades=OwningPawn?OwningPawn->FindComponentByClass<URuneOrbBladesComponent>():nullptr;
            CachedQuickBarStaff=OwningPawn?OwningPawn->FindComponentByClass<UStaffWeaponComponent>():nullptr;
            CachedQuickBarStarCharge=OwningPawn?OwningPawn->FindComponentByClass<UStarMarrowComponent>():nullptr;
            CachedQuickBarSilentHunter=OwningPawn?OwningPawn->FindComponentByClass<UHK416SilentHunterPulseComponent>():nullptr;
            CachedQuickBarHeavyHydraulic=OwningPawn?OwningPawn->FindComponentByClass<UHK416HeavyHydraulicComponent>():nullptr;
            CachedQuickBarSpiralHeat=OwningPawn?OwningPawn->FindComponentByClass<UQBZ191HeatComponent>():nullptr;
            CachedQuickBarFireLance=OwningPawn?OwningPawn->FindComponentByClass<UAKMFireLanceKineticComponent>():nullptr;
        }
        const auto* Blades=CachedQuickBarBlades.Get();
        const auto* Staff=CachedQuickBarStaff.Get();
        const auto* Charge=CachedQuickBarStarCharge.Get();
        const auto* SilentHunter=CachedQuickBarSilentHunter.Get();
        const auto* HeavyHyd=CachedQuickBarHeavyHydraulic.Get();
        const auto* SpiralHeat=CachedQuickBarSpiralHeat.Get();
        const auto* FireLance=CachedQuickBarFireLance.Get();
        const bool bShow=(Blades&&Blades->SwordEquipped())||(Staff&&Staff->HasIlluminationSpecial())||(Charge&&Charge->IsEquipped())||(SilentHunter&&SilentHunter->IsWeaponActiveForG())||(HeavyHyd&&HeavyHyd->IsWeaponActiveForG())||(SpiralHeat&&SpiralHeat->IsWeaponActiveForG())||(FireLance&&FireLance->IsWeaponActiveForG());
        const auto SlotVisible=bShow?ESlateVisibility::SelfHitTestInvisible:ESlateVisibility::Collapsed;
        const auto DividerVisible=bShow?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed;
        if(RuneBladesSlotSurface->GetVisibility()!=SlotVisible)
        {RuneBladesSlotSurface->SetVisibility(SlotVisible);RuneBladesDivider->SetVisibility(DividerVisible);}
    }
}
