#include "ColdSteelNpcDialogue.h"
#include "STownEnergyRoster.h"
#include "STownEnergyRosterStyle.h"
#include "ColdSteelNpcDialogueTheme.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelUIAudio.h"
#include "ColdSteelStatusModel.h"
#include "../WorldGeneration/ChapelShrine.h"
#include "../WorldGeneration/TownEnergy.h"
#include "../NPC/ChapelDialogueComponent.h"
#include "Engine/GameInstance.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SDPIScaler.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

void UColdSteelNpcDialogue::ChooseEnergy(int32 Index)
{
    auto* Talk = Conversation.Get();
    auto* C = Talk ? Talk->EnergySpeaker() : nullptr;
    if (!C || Talk->IsPending()) return;
    ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Button);
    if (!Index && !EnergyPage) { Talk->Close(); return; }
    Talk->Message.Reset();
    if (!Index)
    {
        EnergyPage = 0;
    }
    else if (!EnergyPage)
    {
        if (Index == 1) EnergyPage = 1;
        else if (Index == 2)
        {
            if (C->Durability >= C->MaxDurability) return;
            EnergyPage = 2;
        }
        else return;
    }
    else if (EnergyPage == 2 && Index == 1)
    {
        if (C->Durability >= C->MaxDurability) return;
        EnergyPage = 0;
        Talk->BuyEnergy(false, QuotedTier, QuotedLife);
        return;
    }
    else return;
    Refresh();
}

void UColdSteelNpcDialogue::RefreshEnergy()
{
    using namespace ColdSteelNpcDialogueTheme;
    using namespace ColdSteelUI;
    using ColdSteelNpcDialogue::ENpcActionTone;
    namespace E = TownEnergy;

    auto* Talk = Conversation.Get();
    auto* C = Talk ? Talk->EnergySpeaker() : nullptr;
    if (!C || !FrameHost) return;

    if (EnergyPage == 1)
    {
        if (EnergyRoster) { EnergyRoster->Sync(); return; }
        CardAnimHost.Reset();
        Content.Reset();
        const TWeakObjectPtr<UColdSteelNpcDialogue> Owner(this);
        FrameHost->SetContent(SNew(SDPIScaler).DPIScale_Lambda([Owner]
        {
            return Owner.IsValid() ? 1.f / FMath::Clamp(ColdSteelUI::PixelScale(Owner.Get()), .1f, 1.f) : 1.f;
        })
        [
            SAssignNew(EnergyRoster, STownEnergyRoster)
            .Conversation(Talk).OnBack(FSimpleDelegate::CreateWeakLambda(this, [this]
            {
                ChooseEnergy(0);
                FocusPage();
            }))
        ]);
        FocusPage();
        return;
    }

    if (EnergyPage != 0 && EnergyPage != 2) EnergyPage = 0;
    EnergyRoster.Reset();
    DefaultChoice.Reset();
    ReturnButton.Reset();

    const int32 L = FMath::Max(1, C->PowerTier);
    QuotedTier = L;
    QuotedLife = FMath::CeilToInt(C->Durability);
    const int32 MaxHp = FMath::Max(1, FMath::RoundToInt(C->MaxDurability));
    const int32 Need = E::Demand(*C, false), Draw = E::Demand(*C, true), Limit = E::Capacity(L);
    const bool Off = C->IsDormant();
    const int32 FixedDraw = Off ? 0 : C->Grid.Fixed();
    const int32 DefenseDraw = Off ? 0 : FMath::Max(0, Draw - FixedDraw);
    const float LifeRatio = C->Durability / FMath::Max(1.f, C->MaxDurability);
    const bool bRepairPage = EnergyPage == 2;
    const bool bCanFix = C->Durability < C->MaxDurability;
    const bool bNeedsBlock = E::RequiresCrystalBlockRepair(*C);
    const int32 MissingHp = FMath::Max(0, FMath::CeilToInt(C->MaxDurability - C->Durability));
    const int32 RepairPrice = bNeedsBlock ? 0 : E::RepairCost(L, C->Durability);
    const int64 SoulBalance = Talk->WorkshopBalance();
    const auto* StatusModel = GetGameInstance() ? GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr;
    const int64 BlockCount = E::CarriedCrystalBlocks(StatusModel);

    auto UpperBody = SNew(SVerticalBox);
    auto Add = [&](TSharedRef<SWidget> W, float Gap = 8.f)
    {
        UpperBody->AddSlot().AutoHeight().Padding(0.f, 0.f, 0.f, Gap)[W];
    };

    // Cold Steel micro-carved Crystal HP bar
    const FLinearColor HpColor = Off ? Danger : LifeRatio < 0.35f ? Warning : Health;
    Add(SNew(SHorizontalBox)
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
        [SNew(SBox).WidthOverride(82.f)[Label(TEXT("魔晶生命"), 15.f, TextPrimary, true)]]
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center).Padding(14.f, 0.f)
        [
            SNew(TownRoster::SColdSteelEnergyBar).Height(10.f)
            .FirstFrac(LifeRatio).FirstColor(HpColor)
            .FirstTip(Off ? FLinearColor(1.f, 0.55f, 0.58f, 1.f) : FLinearColor(0.95f, 0.72f, 0.75f, 1.f))
        ]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
        [
            SNew(SBox).WidthOverride(112.f).HAlign(HAlign_Right)
            [TownRoster::MonoLabel(FString::Printf(TEXT("%d / %d"), QuotedLife, MaxHp), 15.f,
                Off ? Danger : bCanFix ? Warning : TextPrimary, true)]
        ], 7.f);

    // Cold Steel 2-segment Energy Load bar (Fixed Shops steel-gray + Active Defenses forged gold)
    Add(SNew(SHorizontalBox)
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
        [SNew(SBox).WidthOverride(82.f)[Label(TEXT("能源占用"), 15.f, TextPrimary, true)]]
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center).Padding(14.f, 0.f)
        [
            SNew(TownRoster::SColdSteelEnergyBar).Height(10.f)
            .FirstFrac(Limit > 0 ? float(FixedDraw) / float(Limit) : 0.f)
            .SecondFrac(Limit > 0 ? float(DefenseDraw) / float(Limit) : 0.f)
            .FirstColor(FLinearColor::FromSRGBColor(FColor(126, 134, 146, 255)))
            .FirstTip(FLinearColor::FromSRGBColor(FColor(186, 194, 206, 255)))
            .SecondColor(HUDGold).SecondTip(HUDGoldLight)
        ]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
        [
            SNew(SBox).WidthOverride(112.f).HAlign(HAlign_Right)
            [TownRoster::MonoLabel(FString::Printf(TEXT("%d / %d"), Draw, Limit), 15.f,
                Off ? TextTertiary : HUDGoldLight, true)]
        ], 8.f);

    int32 DisabledDraw = 0;
    for (const auto& Row : C->Grid.Rows)
        if (Row.Feed == E::Disabled) DisabledDraw += E::Units[TownRoster::SafeGroup(Row.Group)];
    const int32 WaitingDraw = FMath::Max(0, Need - Draw - DisabledDraw);
    Add(Label(Off
        ? TEXT("魔晶已损毁。商铺、工作台、城防设备与照明已停用，火把仍可使用。")
        : FString::Printf(TEXT("商铺固定 %d 点  ·  城防 %d 点  ·  可分配 %d 点  ·  待供电 %d 点  ·  已停用 %d 点"),
            FixedDraw, DefenseDraw, FMath::Max(0, Limit - Draw), WaitingDraw, DisabledDraw),
        13.5f, Off ? Danger : WaitingDraw > Limit - Draw ? Warning : TextSecondary, false, true, 1.35f), 8.f);

    if (bRepairPage)
    {
        if (bNeedsBlock)
        {
            const bool bHasBlock = BlockCount >= 1;
            Add(SNew(SBorder).BorderImage(&TownRoster::Paper().CardSub).Padding(FMargin(12.f, 9.f))
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()
                [
                    TownRoster::Pair(
                        Label(TEXT("首次唤醒魔晶  ·  恢复至满生命（无需灵魂）"), 14.5f, HUDGoldLight, true),
                        TownRoster::MonoLabel(FString::Printf(TEXT("金色高能魔晶块  %lld / 1"), BlockCount),
                            14.5f, bHasBlock ? Success : Danger, true))
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(0.f, 4.f, 0.f, 0.f)
                [Label(bHasBlock
                    ? TEXT("已持有「金色高能魔晶块」！请先返回教堂找修女交差，自动解锁村庄建设「修复水晶」并唤醒魔晶。")
                    : TEXT("核心因位面波动严重受损，请先出东门解救工坊工匠·劳伦斯并带回「金色高能魔晶块」向修女交差。"),
                    12.5f, TextSecondary, false, true, 1.35f)]
            ], 6.f);
        }
        else
        {
            const bool bHasSouls = SoulBalance >= RepairPrice;
            Add(SNew(SBorder).BorderImage(&TownRoster::Paper().CardSub).Padding(FMargin(12.f, 9.f))
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()
                [
                    TownRoster::Pair(
                        Label(FString::Printf(TEXT("修复至满生命  ·  恢复 +%d 生命"), MissingHp), 14.5f, HUDGoldLight, true),
                        TownRoster::MonoLabel(FString::Printf(TEXT("灵魂  %lld / %d"), SoulBalance, RepairPrice),
                            14.5f, bHasSouls ? Success : Danger, true))
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(0.f, 4.f, 0.f, 0.f)
                [Label(TEXT("仅消耗灵魂，按缺损比例收费。修复后按当前容量立即恢复全部供电。"),
                    12.5f, TextSecondary, false, true, 1.35f)]
            ], 6.f);
        }
    }

    // Standard Cold Steel inline feedback bar (2px gold vertical bar + message)
    if (!Talk->Message.IsEmpty())
    {
        Add(SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 8.f, 0.f)
            [SNew(SBox).WidthOverride(2.f).HeightOverride(12.f)[Rule(HUDGold)]]
            + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
            [Label(Talk->Message, 12.5f, HUDGoldLight, false, true, 1.35f)], 4.f);
    }

    // Standard Cold Steel footer choices (BuildFooterBar + BuildUniformChoiceRow)
    TWeakObjectPtr<UColdSteelNpcDialogue> Weak(this);
    TArray<TSharedRef<SButton>> Buttons;
    float MaxChoiceMinWidth = 176.f;
    auto AddChoice = [&](int32 Id, const FString& Title, bool bEnabled, ENpcActionTone Tone) -> TSharedRef<SButton>
    {
        const FLinearColor Ink = !bEnabled ? TextTertiary
            : Tone == ENpcActionTone::PrimaryService ? HUDGoldLight : TextPrimary;
        auto Btn = MakeChoiceButton(Tone,
            Label(Title, 14.f, Ink, true),
            FString::FromInt(Id),
            [Weak, Id]() { if (auto* Self = Weak.Get()) Self->ChooseEnergy(Id); },
            /*bShortcutLeft=*/true, false);
        Btn->SetEnabled(bEnabled && !Talk->IsPending());
        MaxChoiceMinWidth = FMath::Max(MaxChoiceMinWidth, EstimateCompactChoiceMinWidth(Title, FString(), true, false));
        Buttons.Add(Btn);
        return Btn;
    };

    TSharedPtr<SWidget> RightFooterAction;
    float RightReservedWidth = 0.f;
    if (!bRepairPage)
    {
        auto ConsoleBtn = AddChoice(1, TEXT("查看能源系统"), true,
            Off ? ENpcActionTone::Standard : ENpcActionTone::PrimaryService);
        auto RepairBtn = AddChoice(2, bCanFix ? TEXT("修复能源魔晶") : TEXT("魔晶完好"), bCanFix,
            Off ? ENpcActionTone::PrimaryService : ENpcActionTone::Standard);
        DefaultChoice = (Off && bCanFix) ? RepairBtn : ConsoleBtn;
    }
    else
    {
        const bool bCanConfirm = bCanFix && !bNeedsBlock && (SoulBalance >= RepairPrice);
        const FString ConfirmText = bNeedsBlock
            ? (BlockCount >= 1 ? TEXT("请先回教堂向修女交差") : TEXT("需先救回劳伦斯取回魔晶块"))
            : (bCanConfirm ? TEXT("确认修复") : TEXT("灵魂不足"));
        auto ConfirmBtn = AddChoice(1, ConfirmText, bCanConfirm, ENpcActionTone::PrimaryService);
        ReturnButton = MakeChoiceButton(
            ENpcActionTone::Quiet,
            Label(TEXT("返回"), 14.f, TextSecondary, false),
            TEXT("Esc"),
            [Weak]() { if (auto* Self = Weak.Get()) Self->ChooseEnergy(0); },
            /*bShortcutLeft=*/false, false);
        RightReservedWidth = UniformActionWidth + 14.f;
        RightFooterAction = SNew(SBox).WidthOverride(UniformActionWidth)[ReturnButton.ToSharedRef()];
        DefaultChoice = ConfirmBtn->IsEnabled() ? ConfirmBtn : ReturnButton;
    }

    const TSharedRef<SWidget> ChoiceDeck = BuildUniformChoiceRow(
        Buttons, bRepairPage, MaxChoiceMinWidth, RightReservedWidth);

    auto Body = SNew(SVerticalBox)
        + SVerticalBox::Slot().FillHeight(1.f)[UpperBody]
        + SVerticalBox::Slot().AutoHeight()[BuildFooterBar(ChoiceDeck, RightFooterAction)];

    FDialogueShellSpec Spec;
    Spec.DisplayName = TEXT("城镇能源魔晶");
    Spec.RoleTag = FString::Printf(TEXT("Lv.%d · %s"), L,
        Off ? TEXT("已损毁") : C->Grid.bManual ? TEXT("手动分配") : Need > Draw ? TEXT("供能不足") : TEXT("运转中"));
    Spec.Breadcrumb = bRepairPage ? TEXT("› 修复能源魔晶") : FString();
    Spec.Accent = Off ? EDialogueAccent::Crimson : EDialogueAccent::Gold;
    Spec.Layout = EDialogueLayout::Npc;
    Spec.bShowHeaderExit = !bRepairPage;
    Spec.OnHeaderExit = [this]()
    {
        ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Button);
        if (Conversation.IsValid()) Conversation->Close();
    };
    Spec.Body = Body;
    Spec.InitialOpenAnim = OpenAnim;
    Spec.bAnimApplied = bAnimApplied;

    const auto Handles = WrapDialogueShell(this, Spec);
    CardAnimHost = Handles.CardAnimHost;
    Content = Handles.ContentHost;
    FrameHost->SetContent(Handles.Root.ToSharedRef());
}
