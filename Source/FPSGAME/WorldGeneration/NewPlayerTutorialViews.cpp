#include "NewPlayerTutorialSubsystem.h"
#include "TemperateHillsWorld.h"
#include "../FPSGAMEPlayerController.h"
#include "../UI/ColdSteelHUDWidget.h"
#include "../UI/ColdSteelQuickBarTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"

bool UNewPlayerTutorialSubsystem::IsTutorialActive(const UWorld* World)
{
    if (!World) return false;
    const auto* Sub = World->GetSubsystem<UNewPlayerTutorialSubsystem>();
    if (!Sub) return false;
    if (Sub->Hills.IsValid())
    {
        return Sub->Hills->GetNewPlayerTutorialState().IsActive();
    }
    // Never fall back to local profile on NM_Client or NM_DedicatedServer: a new-player guest
    // joining a veteran host must follow the host world's replicated state, not freeze locally.
    const ENetMode NetMode = World->GetNetMode();
    if (NetMode == NM_Standalone || NetMode == NM_ListenServer)
    {
        if (const UGameInstance* GI = World->GetGameInstance())
        {
            if (const auto* Model = GI->GetSubsystem<UColdSteelStatusModel>())
            {
                return !Model->IsAudit() && (Model->IsNewPlayerTestMode() || Model->NeedsNewPlayerTutorial());
            }
        }
    }
    return false;
}

bool UNewPlayerTutorialSubsystem::ShouldBlockMultiplayerGuestJoin(const UWorld* World, FString* OutReason)
{
    if (!World || World->GetNetMode() == NM_DedicatedServer) return false;
    bool bBlocked = IsTutorialActive(World) || UColdSteelStatusModel::IsNewPlayerTestActive(World);
    if (!bBlocked && World->GetNetMode() == NM_ListenServer)
    {
        if (const UGameInstance* GI = World->GetGameInstance())
        {
            if (const auto* Model = GI->GetSubsystem<UColdSteelStatusModel>())
            {
                bBlocked = !Model->IsAudit() && (Model->IsNewPlayerTestMode() || Model->NeedsNewPlayerTutorial());
            }
        }
    }
    if (bBlocked && OutReason)
    {
        *OutReason = TEXT("房主正在进行新手引导，暂不允许客机加入，请待房主完成新手教程后再试");
    }
    return bBlocked;
}

bool UNewPlayerTutorialSubsystem::IsBarrierActive(const UWorld* World)
{
    if (!World) return false;
    const auto* Sub = World->GetSubsystem<UNewPlayerTutorialSubsystem>();
    if (!Sub) return false;
    return Sub->Hills.IsValid() && Sub->Hills->GetNewPlayerTutorialState().IsBarrierActive();
}

void UNewPlayerTutorialSubsystem::PersistStageToLocalProfile(ENewPlayerTutorialStage Stage)
{
    UWorld* World = GetWorld();
    if (!World) return;
    const ENetMode NetMode = World->GetNetMode();
    if (NetMode == NM_DedicatedServer || NetMode == NM_Client) return;
    if (UGameInstance* GI = World->GetGameInstance())
    {
        if (auto* Model = GI->GetSubsystem<UColdSteelStatusModel>())
        {
            Model->SetNewPlayerTutorialStage(static_cast<uint8>(Stage));
        }
    }
}

void UNewPlayerTutorialSubsystem::PostCompletionBannerNotice() const
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_DedicatedServer) return;
    if (auto* GI = World->GetGameInstance())
    {
        if (auto* Model = GI->GetSubsystem<UColdSteelStatusModel>())
        {
            Model->PostBannerNotice(TEXT("初入村庄 · 完成"),
                TEXT("已向修女打听村庄近况——外围封锁已解除、时间恢复正常流逝，现在可以自由探索与建设村庄。"),
                FString(), 4.8f, EColdSteelNoticeTone::Success);
        }
    }
}

void UNewPlayerTutorialSubsystem::EnsureTrackedSelected(bool bSelect)
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_DedicatedServer) return;
    if (auto* Tracking = World->GetSubsystem<UTaskTrackingSubsystem>())
    {
        if (bSelect)
        {
            Tracking->SelectTask(NewPlayerTutorial::TaskId);
        }
        else
        {
            Tracking->ClearSelectedTask(NewPlayerTutorial::TaskId);
        }
    }
}

void UNewPlayerTutorialSubsystem::PostStageTransitionNotices(ENewPlayerTutorialStage PrevStage, ENewPlayerTutorialStage NewStage) const
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_DedicatedServer) return;
    auto* GI = World->GetGameInstance();
    auto* Model = GI ? GI->GetSubsystem<UColdSteelStatusModel>() : nullptr;
    if (!Model) return;

    if (PrevStage == ENewPlayerTutorialStage::CombatTutorial && NewStage == ENewPlayerTutorialStage::LootDropsTutorial)
    {
        Model->PostBannerNotice(TEXT("矿工已全部清除"),
            TEXT("靠近地面掉落物，按 [Z] 键一键拾取附近全部战利品。"),
            FString(), 3.0f, EColdSteelNoticeTone::Success);
    }
    else if (PrevStage == ENewPlayerTutorialStage::LootDropsTutorial && NewStage == ENewPlayerTutorialStage::FirstAidBlacksmith)
    {
        Model->PostBannerNotice(TEXT("战利品已拾取 ✓"),
            TEXT("走近铁匠铺前倒地的铁匠，准星对准后长按 [E] 键 3 秒急救。"),
            FString(), 3.0f, EColdSteelNoticeTone::Info);
    }
    else if (PrevStage == ENewPlayerTutorialStage::TalkToBlacksmith && NewStage == ENewPlayerTutorialStage::EquipAndSwitchSword)
    {
        Model->PostBannerNotice(TEXT("获得铁匠赠礼与武艺传授"),
            TEXT("已收入锻钢双手剑 ×1、治疗药水 ×2，并习得「重击」与「冲刺攻击」！先按 [Tab] 装备大剑。"),
            FString(), 3.8f, EColdSteelNoticeTone::Success);
    }
    else if (PrevStage == ENewPlayerTutorialStage::EquipAndSwitchSword && NewStage == ENewPlayerTutorialStage::SkillCombatTutorial)
    {
        Model->PostBannerNotice(TEXT("城门方向增援矿工袭来！"),
            TEXT("城门方向涌来 2 只矿工！用手中锻钢双手剑施展「重击」与「冲刺攻击」迎战（右键可格挡）。"),
            FString(), 3.6f, EColdSteelNoticeTone::Warning);
    }
    else if (PrevStage == ENewPlayerTutorialStage::TalkBlacksmithLevelUp && NewStage == ENewPlayerTutorialStage::AttributePointsTutorial)
    {
        Model->PostBannerNotice(TEXT("属性加点指引"),
            TEXT("按 [P] / [Caps] 打开角色状态栏，在金色边框的「基础属性」栏分配 3 点自由属性点。"),
            FString(), 3.6f, EColdSteelNoticeTone::Info);
    }
    else if (PrevStage == ENewPlayerTutorialStage::AttributePointsTutorial && NewStage == ENewPlayerTutorialStage::PotionBagTutorial)
    {
        Model->PostBannerNotice(TEXT("属性加点完成 ✓"),
            TEXT("按 [I] / [Tab] 直接切换至背包页，右键点击金色高亮的治疗药水直接饮用。"),
            FString(), 3.4f, EColdSteelNoticeTone::Success);
    }
    else if (PrevStage == ENewPlayerTutorialStage::SkillCombatTutorial && NewStage == ENewPlayerTutorialStage::PotionBagTutorial)
    {
        Model->PostBannerNotice(TEXT("重击与冲刺攻击已掌握 ✓"),
            TEXT("增援已肃清！按 [Tab] 打开背包，右键点击金色高亮的治疗药水直接饮用。"),
            FString(), 3.4f, EColdSteelNoticeTone::Success);
    }
    else if (PrevStage == ENewPlayerTutorialStage::PotionBagTutorial && NewStage == ENewPlayerTutorialStage::PotionQuickbarTutorial)
    {
        Model->PostBannerNotice(TEXT("背包饮药完成 ✓"),
            TEXT("按 [Tab] 打开背包，将治疗药水拖至底部金色高亮的快捷栏，关闭背包后按数字键使用。"),
            FString(), 3.2f, EColdSteelNoticeTone::Info);
    }
    else if (PrevStage == ENewPlayerTutorialStage::PotionQuickbarTutorial && NewStage == ENewPlayerTutorialStage::VisitChapel)
    {
        Model->PostBannerNotice(TEXT("外围封锁已解除"),
            TEXT("新手整备完成！沿村中主街向西前往教堂，与修女交谈打听消息。"),
            FString(), 4.0f, EColdSteelNoticeTone::Success);
    }
}

FTutorialTopBannerView UNewPlayerTutorialSubsystem::BuildTopBannerView(const APlayerController* PC) const
{
    FTutorialTopBannerView View;
    if (!Hills.IsValid() || !IsValid(PC)) return View;
    const FNewPlayerTutorialState& State = Hills->GetNewPlayerTutorialState();
    if (!State.IsActive()) return View;

    const bool bSandbox = IsNewPlayerTestSession();
    const FString Prefix = bSandbox ? TEXT("新玩家测试 · ") : TEXT("");
    bool bDrawerOpen = false;
    bool bStatusOpen = false;
    bool bBagOpen = false;
    if (const auto* FPSPC = Cast<AFPSGAMEPlayerController>(PC))
    {
        if (const auto* HUD = FPSPC->GetColdSteelHUD())
        {
            bDrawerOpen = HUD->IsInventoryOpen();
            bStatusOpen = HUD->IsStatusTabOpen();
            bBagOpen = HUD->IsBagTabOpen();
        }
    }
    View.bVisible = true;

    switch (State.GetStage())
    {
    case ENewPlayerTutorialStage::MoveAndAttack:
    {
        View.Badge = Prefix + TEXT("基础操作");
        if (!bLocalMoved && !bLocalAttacked)
        {
            View.Headline = TEXT("熟悉移动与徒手出拳，沿金色光柱前往前方铁匠铺查看求救声");
        }
        else if (!bLocalMoved)
        {
            View.Headline = TEXT("按 [W A S D] 移动，沿金色光柱前往前方铁匠铺查看求救声");
        }
        else if (!bLocalAttacked)
        {
            View.Headline = TEXT("按 [鼠标左键] 徒手出拳试打，并沿金色光柱前往前方铁匠铺");
        }
        else
        {
            View.Headline = TEXT("基础操作已熟悉 · 沿金色光柱前往铁匠铺援助倒地的铁匠");
            View.bHighlightGold = true;
        }
        View.Subline = TEXT("铁匠铺在前方金色光柱处；奔跑时按 [C / Ctrl] 可立即滑铲（接空格滑铲跳），教程期间时间静止");
        View.KeysHint = FString::Printf(TEXT("[WASD] 移动%s  ·  [Shift+C/Ctrl] 冲刺滑铲%s  ·  [鼠标左键] 徒手出拳%s"),
            bLocalMoved ? TEXT(" ✓") : TEXT(""), bLocalSlid ? TEXT(" ✓") : TEXT(""), bLocalAttacked ? TEXT(" ✓") : TEXT(""));
        break;
    }
    case ENewPlayerTutorialStage::CombatTutorial:
    {
        const int32 Killed = State.DefeatedCount();
        View.Badge = Prefix + TEXT("徒手战斗");
        View.bCombatTone = true;
        View.Headline = FString::Printf(TEXT("击倒围攻铁匠铺的矿工（%d / %d）"), Killed, NewPlayerTutorial::ZombieCount);
        View.Subline = TEXT("左键连续出拳击倒矿工，利用 [Shift] 冲刺拉扯规避反击");
        View.KeysHint = TEXT("[鼠标左键] 徒手出拳   ·   [WASD] 走位   ·   [Shift] 冲刺");
        break;
    }
    case ENewPlayerTutorialStage::LootDropsTutorial:
    {
        View.Badge = Prefix + TEXT("拾取指引");
        View.bHighlightGold = true;
        View.Headline = TEXT("矿工已清除！靠近掉落物按 [Z] 键一键拾取");
        View.Subline = TEXT("按下 [Z] 可一次性拾取周围地面上的全部战利品，无需逐个对准");
        View.KeysHint = TEXT("[Z] 一键拾取周围掉落物");
        break;
    }
    case ENewPlayerTutorialStage::FirstAidBlacksmith:
    {
        View.Badge = Prefix + TEXT("急救指引");
        View.bHighlightGold = true;
        View.Headline = TEXT("走近金色光柱下倒地的铁匠实施急救");
        View.Subline = TEXT("靠近倒地的铁匠，准星对准后长按 [E] 键保持 3 秒完成急救");
        View.KeysHint = TEXT("[长按 E] 急救铁匠");
        break;
    }
    case ENewPlayerTutorialStage::TalkToBlacksmith:
    {
        View.Badge = Prefix + TEXT("任务交谈");
        View.bHighlightGold = true;
        View.Headline = TEXT("铁匠已苏醒，与铁匠交谈领取赠礼并了解村庄近况");
        View.Subline = TEXT("准星对准铁匠按 [E] 键展开对话");
        View.KeysHint = TEXT("[E] 与铁匠交谈");
        break;
    }
    case ENewPlayerTutorialStage::EquipAndSwitchSword:
    {
        View.Badge = Prefix + TEXT("武器装备与切换");
        View.bHighlightGold = true;
        const bool bEquipped = State.HasFlag(FNewPlayerTutorialState::FlagSwordEquipped) || HasEquippedGiftGreatsword(PC);
        if (!bEquipped)
        {
            if (!bDrawerOpen)
            {
                View.Headline = TEXT("已获铁匠赠礼与武艺传授！按 [Tab] / [I] 打开背包装备「锻钢双手剑」");
                View.Subline = TEXT("装备武器会自动习得对应武器精通；铁匠已传授「重击」与「冲刺攻击」供稍后实战");
                View.KeysHint = TEXT("[Tab] / [I] 打开背包  ·  右键或拖拽装备锻钢双手剑");
            }
            else if (!bBagOpen)
            {
                View.Headline = TEXT("按 [I] / [Tab] 直接切换至背包页，装备金色高亮的「锻钢双手剑」");
                View.Subline = TEXT("装备锻钢双手剑后将自动习得「双手武器精通」与「剑类精通」");
                View.KeysHint = TEXT("[I] / [Tab] 切换背包  ·  [右键 / 拖拽] 装备锻钢双手剑");
            }
            else
            {
                View.Headline = TEXT("右键点击或左键拖动金色高亮的「锻钢双手剑」至顶部武器槽");
                View.Subline = TEXT("装备锻钢双手剑后将自动习得「双手武器精通」与「剑类精通」");
                View.KeysHint = TEXT("[右键 / 左键拖拽] 装备锻钢双手剑到金色高亮武器槽");
            }
        }
        else
        {
            if (bDrawerOpen)
            {
                View.Headline = TEXT("锻钢双手剑已装备 ✓ · 按 [Tab] / [I] 关闭界面后滚动 [鼠标滚轮] 切换武器");
                View.Subline = TEXT("已自动习得对应剑类精通！关闭背包后滑动鼠标滚轮体验主/副武器组切换");
                View.KeysHint = TEXT("[Tab] / [I] 关闭界面  ·  [鼠标滚轮] 切换武器");
            }
            else
            {
                const bool bSwitchedOnce = State.HasFlag(FNewPlayerTutorialState::FlagSwordSwitched);
                if (!bSwitchedOnce)
                {
                    View.Headline = TEXT("锻钢双手剑已上手 ✓ · 滚动 [鼠标滚轮] 切换至副武器组");
                    View.Subline = TEXT("鼠标滚轮可在武器组 1（锻钢双手剑）与武器组 2（副武器/空手）间随时切换");
                    View.KeysHint = TEXT("[鼠标滚轮] 切至副武器组  ·  [左键] 挥砍  ·  [右键] 格挡");
                }
                else
                {
                    View.Headline = TEXT("已切换至副武器组 ✓ · 再滚动 [鼠标滚轮] 切回「锻钢双手剑」准备迎战");
                    View.Subline = TEXT("切回锻钢双手剑后即可开始「重击」与「冲刺攻击」实战演练");
                    View.KeysHint = TEXT("[鼠标滚轮] 切回锻钢双手剑");
                }
            }
        }
        break;
    }
    case ENewPlayerTutorialStage::SkillCombatTutorial:
    {
        const bool bHeavyDone = State.HasFlag(FNewPlayerTutorialState::FlagHeavyStrikeUsed);
        const bool bDashDone = State.HasFlag(FNewPlayerTutorialState::FlagDashAttackUsed);
        const bool bWave2Cleared = State.AreWave2ZombiesDefeated();
        const int32 Wave2Killed = State.Wave2DefeatedCount();
        const bool bHoldingSword = IsHoldingTwoHandedSword(PC);
        const bool bSwordEquipped = HasEquippedGiftGreatsword(PC);

        View.Badge = Prefix + TEXT("招式实战");
        View.bCombatTone = !bWave2Cleared;
        View.bHighlightGold = bWave2Cleared;

        if (!bHoldingSword)
        {
            View.Headline = bSwordEquipped
                ? TEXT("增援矿工袭来！先滚动 [鼠标滚轮] 切回「锻钢双手剑」迎战")
                : TEXT("先按 [Tab] 打开背包装备「锻钢双手剑」，再施展重击与冲刺攻击");
            View.Subline = TEXT("「重击」与「冲刺攻击」需手持锻钢双手剑施放，切出大剑即可发动");
        }
        else if (!bWave2Cleared)
        {
            View.Headline = FString::Printf(TEXT("施展「重击」与「冲刺攻击」击倒增援矿工（%d / %d）"),
                Wave2Killed, NewPlayerTutorial::Wave2ZombieCount);
            if (!bHeavyDone && !bDashDone)
            {
                View.Subline = TEXT("长按 [左键] 2 秒蓄满松手发动「重击」；按住 [W+Shift] 冲刺 1 秒蓄满后保持 [Shift] 点 [左键] 发动「冲刺攻击」（一击可秒杀）");
            }
            else if (!bHeavyDone)
            {
                View.Subline = TEXT("冲刺攻击已完成 ✓ · 长按 [鼠标左键] 约 2 秒待蓄力满后松手施展「重击」一击斩杀");
            }
            else if (!bDashDone)
            {
                View.Subline = TEXT("重击已完成 ✓ · 按住 [W+Shift] 向前冲刺约 1 秒蓄满后保持 [Shift] 点 [左键] 施展「冲刺攻击」（支持滑铲/滑铲跳衔接）");
            }
            else
            {
                View.Subline = TEXT("重击与冲刺攻击均已完成 ✓ · 解决剩余的增援矿工");
            }
        }
        else
        {
            View.bCombatTone = true;
            View.bHighlightGold = false;
            if (!bHeavyDone && !bDashDone)
            {
                View.Headline = TEXT("尚未施展「重击」与「冲刺攻击」，城门方向即将再次刷新 2 只矿工！");
                View.Subline = TEXT("待新一批增援抵达后，长按 [左键] 蓄满松手释放重击；按住 [W+Shift] 冲刺 1 秒蓄满保持 [Shift] 点 [左键] 释放冲刺攻击");
            }
            else if (!bHeavyDone)
            {
                View.Headline = TEXT("尚未完成「重击」演练，城门方向即将再次刷新 2 只矿工！");
                View.Subline = TEXT("待新一批增援抵达后，长按 [鼠标左键] 约 2 秒蓄满松手释放「重击」一击斩杀");
            }
            else
            {
                View.Headline = TEXT("尚未完成「冲刺攻击」演练，城门方向即将再次刷新 2 只矿工！");
                View.Subline = TEXT("待新一批增援抵达后，持剑按住 [W+Shift] 冲刺 1 秒蓄满准备条后保持 [Shift] 点 [左键] 释放「冲刺攻击」");
            }
        }
        View.KeysHint = FString::Printf(TEXT("[长按左键] 重击%s  ·  [W+Shift蓄满+左键] 冲刺攻击%s  ·  [右键] 格挡  ·  增援 %d/%d"),
            bHeavyDone ? TEXT(" ✓") : TEXT(""),
            bDashDone ? TEXT(" ✓") : TEXT(""),
            Wave2Killed, NewPlayerTutorial::Wave2ZombieCount);
        break;
    }
    case ENewPlayerTutorialStage::TalkBlacksmithLevelUp:
    {
        View.Badge = Prefix + TEXT("等级提升");
        View.bHighlightGold = true;
        View.Headline = TEXT("已升至 Lv.2 并获得 3 点自由属性点 · 与铁匠交谈学习属性加点");
        View.Subline = TEXT("铁匠正准备向你讲解如何打开状态栏分配升级获得的属性点");
        View.KeysHint = TEXT("[E] 与铁匠交谈");
        break;
    }
    case ENewPlayerTutorialStage::AttributePointsTutorial:
    {
        const int32 Remaining = GetRemainingAttributePoints(PC);
        View.Badge = Prefix + TEXT("属性加点");
        View.bHighlightGold = true;
        if (!bDrawerOpen)
        {
            View.Headline = FString::Printf(TEXT("按 [P] / [Caps] 打开角色状态栏，分配自由属性点（剩余 %d 点）"), Remaining);
            View.Subline = TEXT("升级获 3 点自由属性点；悬停「基础属性」可实时查看数值构成与攻防/生命收益");
            View.KeysHint = TEXT("[P] / [Caps] 打开角色状态栏  ·  点击金色边框内「+」加点");
        }
        else if (!bStatusOpen)
        {
            View.Headline = FString::Printf(TEXT("按 [P] / [Caps] 直接切换至「角色状态」页分配属性点（剩余 %d 点）"), Remaining);
            View.Subline = TEXT("切至角色状态页后，在金色边框的「基础属性」栏点击「+」按钮即可加点");
            View.KeysHint = TEXT("[P] / [Caps] 切换角色状态页  ·  点击金色边框内「+」");
        }
        else
        {
            View.Headline = FString::Printf(TEXT("点击金色边框「基础属性」栏中的「+」分配属性点（剩余 %d 点）"), Remaining);
            View.Subline = TEXT("鼠标悬停任意基础属性行，左侧浮窗会实时列出数值来源与攻防/生命实际收益");
            View.KeysHint = FString::Printf(TEXT("[悬停属性] 查看实时收益  ·  [左键点击 +] 分配属性点（剩余 %d）"), Remaining);
        }
        break;
    }
    case ENewPlayerTutorialStage::PotionBagTutorial:
    {
        View.Badge = Prefix + TEXT("药水指引 · 1/2");
        View.bHighlightGold = true;
        if (!bDrawerOpen)
        {
            View.Headline = TEXT("按 [Tab] / [I] 打开背包，右键使用「治疗药水」");
            View.Subline = TEXT("先学习在背包中直接右键饮用药水回复状态（教程期间满血亦可体验）");
            View.KeysHint = TEXT("[Tab] / [I] 打开背包  ·  [鼠标右键] 背包内使用药水");
        }
        else if (!bBagOpen)
        {
            View.Headline = TEXT("属性加点完成 ✓ · 按 [I] / [Tab] 直接切换至背包页，右键饮用金色高亮的治疗药水");
            View.Subline = TEXT("切至背包页后，右键点击金色高亮的治疗药水即可立即饮用");
            View.KeysHint = TEXT("[I] / [Tab] 切换至背包页  ·  [鼠标右键] 饮用治疗药水");
        }
        else
        {
            View.Headline = TEXT("点击右侧背包中金色高亮的「治疗药水」[鼠标右键] 直接饮用");
            View.Subline = TEXT("右键点击背包中的药水图标即可立即饮用回复状态");
            View.KeysHint = TEXT("[鼠标右键] 点击金色高亮的治疗药水  ·  [Tab] 关闭背包");
        }
        break;
    }
    case ENewPlayerTutorialStage::PotionQuickbarTutorial:
    {
        View.Badge = Prefix + TEXT("药水指引 · 2/2");
        View.bHighlightGold = true;
        const int32 BoundSlot = FindBoundPotionQuickSlot(PC);
        if (BoundSlot == INDEX_NONE)
        {
            if (!bDrawerOpen)
            {
                View.Headline = TEXT("按 [Tab] / [I] 打开背包，将「治疗药水」拖到底部快捷栏（[1]~[0]）");
                View.Subline = TEXT("把药水绑定到快捷栏后，战斗中无需打开背包即可按数字键迅速饮用");
                View.KeysHint = TEXT("[Tab] / [I] 打开背包  ·  [左键拖拽] 拖到金色高亮快捷栏");
            }
            else if (!bBagOpen)
            {
                View.Headline = TEXT("按 [I] / [Tab] 直接切换至背包页，将金色高亮的「治疗药水」拖至底部快捷栏");
                View.Subline = TEXT("切至背包页后，将金色高亮的治疗药水拖到底部数字槽 [1]~[0] 绑定");
                View.KeysHint = TEXT("[I] / [Tab] 切换背包  ·  [左键拖拽] 拖到金色高亮快捷栏");
            }
            else
            {
                View.Headline = TEXT("按住 [鼠标左键] 将金色高亮的「治疗药水」拖至底部金色高亮的快捷栏");
                View.Subline = TEXT("拖到任意数字槽（[1]~[0]）松手绑定，随后关闭背包并按对应数字键饮用");
                View.KeysHint = TEXT("[左键拖拽] 金色高亮药水 -> 底部金色高亮快捷栏 [1]~[0]");
            }
        }
        else
        {
            const FString KeyName = ColdSteelQuickBar::KeyLabel(BoundSlot);
            if (bDrawerOpen)
            {
                View.Headline = FString::Printf(TEXT("已绑定至快捷栏 [%s] ✓ · 按 [Tab] / [I] 关闭界面后按 [%s] 键饮用"),
                    *KeyName, *KeyName);
                View.Subline = TEXT("关闭背包界面后按下金色高亮的数字键，即可不打开背包直接饮用药水");
                View.KeysHint = FString::Printf(TEXT("[Tab] / [I] 关闭界面  ·  [%s] 键饮用快捷栏药水"), *KeyName);
            }
            else
            {
                View.Headline = FString::Printf(TEXT("快捷栏绑定完成 ✓ · 按 [%s] 键直接饮用药水"), *KeyName);
                View.Subline = TEXT("完成快捷栏饮药后将解除外围封锁，继续前往西侧教堂打听消息");
                View.KeysHint = FString::Printf(TEXT("[%s] 键饮用快捷栏药水"), *KeyName);
            }
        }
        break;
    }
    case ENewPlayerTutorialStage::VisitChapel:
    {
        View.Badge = Prefix + TEXT("前往教堂");
        View.bHighlightGold = true;
        View.Headline = TEXT("外围封锁已解除 · 沿金色光柱前往村庄西侧教堂打听消息");
        View.Subline = TEXT("沿村中主街向西直行至金色光柱处的教堂，入内按 [E] 与修女交谈（完成后恢复时间流逝）");
        View.KeysHint = TEXT("[E] 与教堂修女交谈   ·   [Q] 任务日志");
        break;
    }
    default:
        View.bVisible = false;
        break;
    }
    return View;
}

FTrackedTaskView UNewPlayerTutorialSubsystem::BuildTaskView(bool bForJournal) const
{
    FTrackedTaskView Task;
    if (!Hills.IsValid()) return Task;
    const FNewPlayerTutorialState& State = Hills->GetNewPlayerTutorialState();
    const ENewPlayerTutorialStage Stage = State.GetStage();

    Task.Id = NewPlayerTutorial::TaskId;
    Task.InstanceId = FString::Printf(TEXT("tutorial.%s.%u"),
        *Hills->WorldId.ToString(EGuidFormats::Digits), State.Generation);
    Task.Title = INVTEXT("初入村庄");
    Task.Area = INVTEXT("丘陵村庄");
    Task.Priority = 200;
    Task.State = (Stage == ENewPlayerTutorialStage::Completed)
        ? ETrackedTaskState::Completed
        : ETrackedTaskState::InProgress;

    auto StepState = [Stage](ENewPlayerTutorialStage Step) -> ETrackedObjectiveState
    {
        if (Stage == ENewPlayerTutorialStage::Completed || Stage > Step) return ETrackedObjectiveState::Completed;
        if (Stage == Step) return ETrackedObjectiveState::Active;
        return ETrackedObjectiveState::Pending;
    };

    const APlayerController* LocalPC = GetWorld() ? UGameplayStatics::GetPlayerController(GetWorld(), 0) : nullptr;
    const bool bSwordEquipped = (Stage == ENewPlayerTutorialStage::EquipAndSwitchSword)
        ? (State.HasFlag(FNewPlayerTutorialState::FlagSwordEquipped) || HasEquippedGiftGreatsword(LocalPC))
        : (Stage > ENewPlayerTutorialStage::EquipAndSwitchSword);
    const int32 BoundSlot = (Stage == ENewPlayerTutorialStage::PotionQuickbarTutorial)
        ? FindBoundPotionQuickSlot(LocalPC)
        : INDEX_NONE;

    switch (Stage)
    {
    case ENewPlayerTutorialStage::MoveAndAttack:
        Task.Stage = INVTEXT("基础指引");
        Task.Hint = INVTEXT("使用 WASD 移动、鼠标左键徒手出拳，前往前方铁匠铺查看求救声。");
        break;
    case ENewPlayerTutorialStage::CombatTutorial:
        Task.Stage = INVTEXT("徒手战斗");
        Task.Hint = INVTEXT("徒手击倒围攻铁匠铺的 3 只矿工。");
        break;
    case ENewPlayerTutorialStage::LootDropsTutorial:
        Task.Stage = INVTEXT("拾取掉落");
        Task.Hint = INVTEXT("靠近矿工掉落的矿石，按 [Z] 键一键拾取周围全部战利品。");
        break;
    case ENewPlayerTutorialStage::FirstAidBlacksmith:
        Task.Stage = INVTEXT("急救铁匠");
        Task.Hint = INVTEXT("走近倒地的铁匠，准星对准后长按 [E] 键 3 秒完成急救。");
        break;
    case ENewPlayerTutorialStage::TalkToBlacksmith:
        Task.Stage = INVTEXT("铁匠致谢");
        Task.Hint = INVTEXT("按 [E] 与获救的铁匠交谈，收下赠礼并了解村庄近况。");
        break;
    case ENewPlayerTutorialStage::EquipAndSwitchSword:
        Task.Stage = INVTEXT("装备与切武器");
        Task.Hint = bSwordEquipped
            ? (State.HasFlag(FNewPlayerTutorialState::FlagSwordSwitched)
                ? INVTEXT("已切至副武器组 ✓ · 再滚动 [鼠标滚轮] 切回锻钢双手剑准备实战。")
                : INVTEXT("锻钢双手剑已装备（已自动习得精通），关包后滚动 [鼠标滚轮] 来回切武器。"))
            : INVTEXT("按 [Tab] / [I] 打开背包，装备金色高亮的锻钢双手剑并自动习得武器精通。");
        break;
    case ENewPlayerTutorialStage::SkillCombatTutorial:
        Task.Stage = INVTEXT("招式实战");
        Task.Hint = FText::FromString(FString::Printf(
            TEXT("手持锻钢双手剑施展重击%s与冲刺攻击%s，击倒城门方向增援的矿工（%d/%d）。"),
            State.HasFlag(FNewPlayerTutorialState::FlagHeavyStrikeUsed) ? TEXT(" ✓") : TEXT(""),
            State.HasFlag(FNewPlayerTutorialState::FlagDashAttackUsed) ? TEXT(" ✓") : TEXT(""),
            State.Wave2DefeatedCount(), NewPlayerTutorial::Wave2ZombieCount));
        break;
    case ENewPlayerTutorialStage::TalkBlacksmithLevelUp:
        Task.Stage = INVTEXT("等级提升");
        Task.Hint = INVTEXT("已升至 Lv.2！与铁匠交谈，学习打开角色状态栏分配自由属性点。");
        break;
    case ENewPlayerTutorialStage::AttributePointsTutorial:
        Task.Stage = INVTEXT("属性加点");
        Task.Hint = FText::FromString(FString::Printf(
            TEXT("按 [P] / [Caps] 打开角色状态栏，在金色边框的「基础属性」栏点击「+」分配属性点（剩余 %d 点）。"),
            GetRemainingAttributePoints(LocalPC)));
        break;
    case ENewPlayerTutorialStage::PotionBagTutorial:
        Task.Stage = INVTEXT("背包饮药");
        Task.Hint = INVTEXT("按 [Tab] / [I] 打开背包，右键点击金色高亮的治疗药水直接使用。");
        break;
    case ENewPlayerTutorialStage::PotionQuickbarTutorial:
        Task.Stage = INVTEXT("快捷栏饮药");
        if (BoundSlot != INDEX_NONE)
        {
            const FString KeyName = ColdSteelQuickBar::KeyLabel(BoundSlot);
            Task.Hint = FText::FromString(FString::Printf(
                TEXT("已绑定至快捷栏 [%s] ✓，关闭背包后按 [%s] 键使用药水。"), *KeyName, *KeyName));
        }
        else
        {
            Task.Hint = INVTEXT("打开背包将金色高亮的治疗药水拖至底部金色高亮的快捷栏，关闭背包后按键使用。");
        }
        break;
    case ENewPlayerTutorialStage::VisitChapel:
        Task.Stage = INVTEXT("前往教堂");
        Task.Hint = INVTEXT("外围封锁已解除，沿主街向西前往教堂找修女打听消息。");
        break;
    case ENewPlayerTutorialStage::Completed:
        Task.Stage = INVTEXT("已完成");
        Task.Hint = INVTEXT("已救下铁匠、掌握装备切换与药水使用，并在教堂向修女打听到村庄来龙去脉。");
        break;
    default:
        break;
    }

    auto AddObj = [&Task](FName Id, const FText& Text, const FText& Hint, ETrackedObjectiveState ObjState, int32 Cur = 0, int32 Target = 0)
    {
        FTrackedObjectiveView& Obj = Task.Objectives.AddDefaulted_GetRef();
        Obj.Id = Id;
        Obj.Text = Text;
        Obj.Hint = Hint;
        Obj.Current = Cur;
        Obj.Target = Target;
        Obj.State = ObjState;
    };

    const FText MoveAttackHint = FText::FromString(FString::Printf(
        TEXT("WASD 移动%s · 鼠标左键徒手出拳%s · 朝正前方主街旁的铁匠铺前进"),
        bLocalMoved ? TEXT(" ✓") : TEXT(""), bLocalAttacked ? TEXT(" ✓") : TEXT("")));
    AddObj(NewPlayerTutorial::ObjMoveAndAttack,
        INVTEXT("熟悉移动与徒手出拳，前往铁匠铺"),
        MoveAttackHint,
        StepState(ENewPlayerTutorialStage::MoveAndAttack));
    AddObj(NewPlayerTutorial::ObjDefeatZombies,
        INVTEXT("击倒围攻铁匠铺的矿工"),
        INVTEXT("徒手清除铁匠铺前的 3 只矿工"),
        StepState(ENewPlayerTutorialStage::CombatTutorial),
        State.DefeatedCount(), NewPlayerTutorial::ZombieCount);
    AddObj(NewPlayerTutorial::ObjLootDrops,
        INVTEXT("按 [Z] 键一键拾取战利品"),
        INVTEXT("靠近地面掉落物，按 [Z] 一次性收取周围全部掉落"),
        StepState(ENewPlayerTutorialStage::LootDropsTutorial));
    AddObj(NewPlayerTutorial::ObjFirstAidBlacksmith,
        INVTEXT("对倒地的铁匠实施急救"),
        INVTEXT("准星对准倒地的铁匠长按 [E] 键 3 秒"),
        StepState(ENewPlayerTutorialStage::FirstAidBlacksmith));
    AddObj(NewPlayerTutorial::ObjTalkBlacksmith,
        INVTEXT("与获救的铁匠交谈并收下赠礼"),
        INVTEXT("收下锻钢双手剑与 2 瓶治疗药水，学习重击与冲刺攻击"),
        StepState(ENewPlayerTutorialStage::TalkToBlacksmith));

    const FText SwordHint = bSwordEquipped
        ? INVTEXT("已装备锻钢双手剑并习得精通 ✓ · 关闭背包后滚动 [鼠标滚轮] 切换武器")
        : INVTEXT("按 [Tab] 打开背包，右键或拖拽装备金色高亮的锻钢双手剑");
    AddObj(NewPlayerTutorial::ObjEquipSwitchSword,
        INVTEXT("装备锻钢双手剑并滚轮切换武器"),
        SwordHint,
        StepState(ENewPlayerTutorialStage::EquipAndSwitchSword));

    const FText SkillCombatHint = FText::FromString(FString::Printf(
        TEXT("长按 [左键] 重击%s · [Shift] 冲刺蓄满按 [左键] 冲刺攻击%s · 未完成双招将在城门方向自动再刷 2 只增援"),
        State.HasFlag(FNewPlayerTutorialState::FlagHeavyStrikeUsed) ? TEXT(" ✓") : TEXT(""),
        State.HasFlag(FNewPlayerTutorialState::FlagDashAttackUsed) ? TEXT(" ✓") : TEXT("")));
    AddObj(NewPlayerTutorial::ObjSkillCombat,
        INVTEXT("用重击与冲刺攻击击倒城门增援矿工"),
        SkillCombatHint,
        StepState(ENewPlayerTutorialStage::SkillCombatTutorial),
        State.Wave2DefeatedCount(), NewPlayerTutorial::Wave2ZombieCount);

    AddObj(NewPlayerTutorial::ObjTalkBlacksmithLevelUp,
        INVTEXT("聆听铁匠讲解升级与属性加点"),
        INVTEXT("通过招式演练升至 Lv.2 并获得 3 点自由属性点，与铁匠交谈"),
        StepState(ENewPlayerTutorialStage::TalkBlacksmithLevelUp));

    const int32 RemainingAttrPoints = (Stage == ENewPlayerTutorialStage::AttributePointsTutorial)
        ? GetRemainingAttributePoints(LocalPC)
        : 0;
    const FText AttrHint = (Stage == ENewPlayerTutorialStage::AttributePointsTutorial)
        ? FText::FromString(FString::Printf(TEXT("按 [P] / [Caps] 打开角色状态栏，在金色边框「基础属性」栏点击「+」分配剩余 %d 点（悬停可看实时收益）"), RemainingAttrPoints))
        : INVTEXT("按 [P] / [Caps] 打开角色状态栏，将升级获得的 3 点自由属性点分配到基础属性中");
    AddObj(NewPlayerTutorial::ObjAllocateAttributes,
        INVTEXT("按 [P] / [Caps] 打开状态栏分配自由属性点"),
        AttrHint,
        StepState(ENewPlayerTutorialStage::AttributePointsTutorial));

    AddObj(NewPlayerTutorial::ObjPotionBag,
        INVTEXT("在背包中右键使用治疗药水"),
        INVTEXT("按 [Tab] / [I] 打开背包，右键点击金色高亮的治疗药水饮用"),
        StepState(ENewPlayerTutorialStage::PotionBagTutorial));

    const FText QuickbarHint = (BoundSlot != INDEX_NONE)
        ? FText::FromString(FString::Printf(TEXT("已绑定至快捷栏 [%s] ✓ · 关闭背包后按 [%s] 键饮用"),
            ColdSteelQuickBar::KeyLabel(BoundSlot), ColdSteelQuickBar::KeyLabel(BoundSlot)))
        : INVTEXT("按 [Tab] 打开背包，左键将治疗药水拖至底部金色高亮的快捷栏 [1]~[0]，关闭背包后按键饮用");
    AddObj(NewPlayerTutorial::ObjPotionQuickbar,
        INVTEXT("将药水拖至快捷栏并按键使用"),
        QuickbarHint,
        StepState(ENewPlayerTutorialStage::PotionQuickbarTutorial));

    AddObj(NewPlayerTutorial::ObjVisitChapel,
        INVTEXT("前往村庄西侧教堂打听消息"),
        INVTEXT("沿主街向西前往教堂与修女交谈"),
        StepState(ENewPlayerTutorialStage::VisitChapel));

    return Task;
}

void UNewPlayerTutorialSubsystem::AppendTrackedTasks(const APawn* Viewer, TArray<FTrackedTaskView>& Out)
{
    if (!IsValid(Viewer) || !Hills.IsValid()) return;
    const FNewPlayerTutorialState& State = Hills->GetNewPlayerTutorialState();
    const ENewPlayerTutorialStage Stage = State.GetStage();
    if (Stage == ENewPlayerTutorialStage::Inactive) return;
    if (Stage == ENewPlayerTutorialStage::Completed)
    {
        if (!GetWorld() || GetWorld()->GetTimeSeconds() > ShowCompletionUntil) return;
    }
    Out.Add(BuildTaskView(false));
}

void UNewPlayerTutorialSubsystem::AppendJournalTasks(const APawn* Viewer, TArray<FTrackedTaskView>& Out)
{
    if (!IsValid(Viewer) || !Hills.IsValid()) return;
    const ENewPlayerTutorialStage Stage = Hills->GetNewPlayerTutorialState().GetStage();
    if (Stage == ENewPlayerTutorialStage::Inactive) return;
    Out.Add(BuildTaskView(true));
}

bool UNewPlayerTutorialSubsystem::ReadJournalDetails(const APawn* Viewer, const FTrackedTaskView& Task, FTaskJournalDetails& Out) const
{
    if (Task.Id != NewPlayerTutorial::TaskId) return false;
    Out.Introduction = INVTEXT("你赤手空拳初抵这座丘陵村庄的酒馆门前，金色光柱下方的铁匠铺传来急促求救声。教程期间时间保持静止——先熟悉移动与徒手出拳，击倒矿工并用 [Z] 键一键拾取战利品，急救倒地的铁匠后收下锻钢双手剑、治疗药水以及铁匠传授的「重击」与「冲刺攻击」；装备大剑并滚轮切换后，用这两招实战击倒城门方向增援的矿工完成升级，随铁匠学习打开状态栏分配属性点、再练习背包右键饮药与快捷栏绑定，最后前往村庄西侧教堂向修女打听消息。");
    Out.Reward = INVTEXT("铁匠赠礼（锻钢双手剑 ×1、治疗药水 ×2） · 习得「重击」与「冲刺攻击」 · 升至 Lv.2（自由属性点 +3） · 自动习得剑类精通 · 解除外围封锁 · 恢复时间流逝");
    Out.Steps = Task.Objectives;
    return true;
}
