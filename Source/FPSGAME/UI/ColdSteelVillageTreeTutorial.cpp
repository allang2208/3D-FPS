#include "ColdSteelNpcDialogue.h"
#include "ColdSteelNpcDialogueSpeech.h"
#include "ColdSteelNpcDialogueTheme.h"
#include "ColdSteelUIAudio.h"
#include "ColdSteelUIStyle.h"
#include "../NPC/ChapelDialogueComponent.h"
#include "../Tasks/VillageRebuildQuestTypes.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

using namespace ColdSteelUI;
using namespace ColdSteelNpcDialogue;

bool UColdSteelNpcDialogue::BuildChapter1MainPassages(const FNpcSpeakerProfile& Profile, TArray<FColdSteelSpokenPassage>& OutPassages)
{
    if (!Conversation.IsValid()) return false;
    const FVillageRebuildQuestState RState = Conversation->VillageRebuildState();
    const EVillageRebuildStage Stage = RState.GetStage();
    PresentedRebuildStage = static_cast<int32>(RState.Stage);
    PresentedRebuildFlags = static_cast<int32>(RState.Flags);

    // 1. East Gate ambushed Craftsman Lawrence rescue dialogue
    if (Conversation->IsAmbushLawrenceSpeaker())
    {
        bIntroCompleted = true;
        if (!RState.HasFlag(FVillageRebuildQuestState::FlagCrystalBlockGranted)
            && Stage <= EVillageRebuildStage::TalkLawrenceAfterRescue)
        {
            FColdSteelSpokenPassage Obs;
            Obs.Text = TEXT("工坊工匠·劳伦斯撑着膝盖慢慢起身，拍掉工装上的灰土与木屑，惊魂未定地喘着粗气，紧护在怀里的那只沉重皮囊间正透出几缕温润炽亮的金光。");
            Obs.Kind = EColdSteelSpeechKind::Appearance;
            Obs.bKeepWhole = true;
            OutPassages.Add(MoveTemp(Obs));

            FColdSteelSpokenPassage Line;
            Line.Text = TEXT("呼……太险了！我替村里去取回那块「金色高能魔晶块」，回程刚走到东门外就撞上这群发狂的矿工伏击，腿脚挨了一记差点就交代在这儿了！真是多亏你及时出手相助，救了我一命！");
            Line.Kind = EColdSteelSpeechKind::Dialogue;
            Line.bKeepWhole = true;
            OutPassages.Add(MoveTemp(Line));
        }
        else
        {
            FColdSteelSpokenPassage Thanks;
            Thanks.Text = TEXT("原来是修女派你来协助我的！这下我就彻底放心了——这块「金色高能魔晶块」沉得很，我眼下腿受了伤走不快，就正式托付给你带回教堂向修女交差吧！我包扎一下马上就回村去。");
            Thanks.Kind = EColdSteelSpeechKind::Dialogue;
            Thanks.bKeepWhole = true;
            OutPassages.Add(MoveTemp(Thanks));
        }
        return true;
    }

    // 2. Chapel Nun Quest 1 hand-in & Quest 2 axe briefing
    if (Profile.Id == ENpcSpeakerId::ChapelNun)
    {
        if (Stage == EVillageRebuildStage::ReportCrystalToNun)
        {
            bIntroCompleted = true;
            FColdSteelSpokenPassage Line;
            Line.Text = TEXT("太好了，你平安救下了劳伦斯，还把「金色高能魔晶块」顺利带回来了！把魔晶块交给我吧——我这就为你展开村庄建设脉络，自动解锁首个科技点「修复水晶」，让广场前的金色悬浮魔晶重新升空！");
            Line.Kind = EColdSteelSpeechKind::Dialogue;
            Line.bKeepWhole = true;
            OutPassages.Add(MoveTemp(Line));
            return true;
        }
        if (Stage == EVillageRebuildStage::TalkNunForAxe)
        {
            bIntroCompleted = true;
            FColdSteelSpokenPassage Line;
            Line.Text = TEXT("广场前的金色悬浮魔晶已经恢复浮空，全村的能源终于重新通电了！接下来该把最关键的两座工坊——「铁匠铺」与「木工工坊」重新修起来。这把伐木斧送给你，你先出村砍树收集 20 块木材：修复铁匠铺与木工工坊各需要 10 块木材，备齐后回来找我打开村庄建设即可动手修复。");
            Line.Kind = EColdSteelSpeechKind::Dialogue;
            Line.bKeepWhole = true;
            OutPassages.Add(MoveTemp(Line));
            return true;
        }
        return false;
    }

    // 3. Quest 2 Finale: Blacksmith Fox shop, goods & workbench introduction
    if (Profile.Id == ENpcSpeakerId::Blacksmith && Stage == EVillageRebuildStage::VisitArtisans
        && !RState.HasFlag(FVillageRebuildQuestState::FlagTalkedBlacksmith))
    {
        bIntroCompleted = true;
        FColdSteelSpokenPassage Obs;
        Obs.Text = TEXT("炉火重新在修缮一新的铁匠铺里熊熊燃起，铁匠·福克斯擦了把额头的汗，拍了拍身旁锃亮的锻铁兵刃架，笑得格外爽朗。");
        Obs.Kind = EColdSteelSpeechKind::Appearance;
        Obs.bKeepWhole = true;
        OutPassages.Add(MoveTemp(Obs));

        FColdSteelSpokenPassage ShopIntro;
        ShopIntro.Text = TEXT("哈哈，欢迎光临新开张的铁匠铺！我是铁匠·福克斯，多亏你砍来木料把这间老铺子修稳，炉子总算又能日夜不停地烧了。\n\n• 出售物品：店里常年供应各类近战冷兵器（长剑、双手剑、战锤、战斧、匕首等，每把出炉都带随机锻造品质加成）以及采矿必备的十字镐。\n• 工作台与作用：铺内与院中的「铸造台 / 熔炉」能把矿石与魔晶熔炼成锭并按图纸打造强力装备；找我还能使用「改造装备」为近战武器更换刃口护手等部件，或通过「打铁修炼」精进锻造手艺！");
        ShopIntro.Kind = EColdSteelSpeechKind::Dialogue;
        ShopIntro.bKeepWhole = true;
        OutPassages.Add(MoveTemp(ShopIntro));
        return true;
    }

    // 4. Quest 2 Finale: Carpenter Lawrence shop, goods & workbench introduction
    if (Profile.Id == ENpcSpeakerId::Carpenter && Stage == EVillageRebuildStage::VisitArtisans
        && !RState.HasFlag(FVillageRebuildQuestState::FlagTalkedCarpenter))
    {
        bIntroCompleted = true;
        FColdSteelSpokenPassage Obs;
        Obs.Text = TEXT("修缮完好的木工工坊里飘着淡淡松木刨花香，木匠·劳伦斯正利落地把刚磨好的弓臂与木料码上料架，抬头看见你便热情地迎了上来。");
        Obs.Kind = EColdSteelSpeechKind::Appearance;
        Obs.bKeepWhole = true;
        OutPassages.Add(MoveTemp(Obs));

        FColdSteelSpokenPassage ShopIntro;
        ShopIntro.Text = TEXT("恩人，你来了！东门外那一战要是没你救命，我哪有机会重新站回自家工坊里。正式介绍一下，我是木匠·劳伦斯，木工工坊现在已经全面复工！\n\n• 出售物品：我这儿主要出售各类远程弓箭、法杖以及伐木斧等木艺与采集工具，外出探索或守城前随时可以过来置办。\n• 工作台与作用：一楼的「木工工作台」用来加工木料、制作箭矢与进阶木工部件；找我还可以打开「改造装备」给弓类更换弓臂、弓弦与瞄具，或者参加「木工修炼」提升木艺手艺！");
        ShopIntro.Kind = EColdSteelSpeechKind::Dialogue;
        ShopIntro.bKeepWhole = true;
        OutPassages.Add(MoveTemp(ShopIntro));
        return true;
    }

    return false;
}

void UColdSteelNpcDialogue::AdvanceVillageTreeTutorial(bool bSkip)
{
    ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Button);
    constexpr int32 TotalSteps = 4;
    if (bSkip || VillageTreeTutorialStep + 1 >= TotalSteps)
    {
        VillageTreeTutorialStep = INDEX_NONE;
        if (Conversation.IsValid()) Conversation->MarkVillageTreeTutorialSeen();
        Selected = TEXT("village");
        Group = NAME_None;
        RelayoutVillage();
        if (Tree) Tree->Reveal(Selected);
        RefreshVillageView();
        return;
    }

    ++VillageTreeTutorialStep;
    Group = NAME_None;
    if (VillageTreeTutorialStep == 0)      Selected = TEXT("village");
    else if (VillageTreeTutorialStep == 1) Selected = TEXT("blacksmith");
    else if (VillageTreeTutorialStep == 2) Selected = TEXT("carpenter");
    else                                   Selected = TEXT("village");

    RelayoutVillage();
    if (Tree) Tree->Reveal(Selected);
    RefreshVillageView();
}

TSharedRef<SWidget> UColdSteelNpcDialogue::BuildVillageTutorialOverlay()
{
    if (VillageTreeTutorialStep < 0 || VillageTreeTutorialStep > 3)
    {
        return SNullWidget::NullWidget;
    }

    struct FTutStepInfo
    {
        const TCHAR* Badge;
        const TCHAR* Title;
        const TCHAR* Body;
        const TCHAR* Hint;
        const TCHAR* NextBtn;
    };
    static const FTutStepInfo Steps[4] = {
        {
            TEXT("村庄建设指引 · 第 1 / 4 步"),
            TEXT("首个科技点「修复水晶」已自动解锁"),
            TEXT("凭借你交回的金色高能魔晶块，教堂前的金色悬浮魔晶已重新升空并恢复全村供电！「修复水晶」是整棵村庄建设树的起点——左侧画布展示各条复兴分支，金色节点表示已解锁/已修复，亮色节点表示当前可立项建设。"),
            TEXT("当前已聚焦：修复水晶（共同起点）"),
            TEXT("下一步：查看工坊与材料消耗")
        },
        {
            TEXT("村庄建设指引 · 第 2 / 4 步"),
            TEXT("点选节点，在右侧查看前置条件与木材消耗"),
            TEXT("顶部页签可按「全部 / 防御 / 生产 / 生活 / 奥术 / 外围据点」筛选，画布支持鼠标拖拽与滚轮缩放。选中「重建铁匠铺」等节点后，右侧详情栏会显示前置条件、所需材料（铁匠铺与木工工坊各需 10 块木材）与建成效果。"),
            TEXT("当前已聚焦：重建铁匠铺（需 10 块木材）"),
            TEXT("下一步：了解全村共享与后续分支")
        },
        {
            TEXT("村庄建设指引 · 第 3 / 4 步"),
            TEXT("重建双工坊，开放商铺、工作台与后续路线"),
            TEXT("每修复一座建筑都会永久生效并由本世界所有玩家共享。修复铁匠铺与木工工坊后，铁匠·福克斯与木匠·劳伦斯将正式开业，同时解锁铸造台、木工工作台以及枪店、林间伐木场等后续拓展。"),
            TEXT("当前已聚焦：修复木工工坊（需 10 块木材）"),
            TEXT("下一步：衔接第二阶段任务")
        },
        {
            TEXT("村庄建设指引 · 第 4 / 4 步"),
            TEXT("第一任务「修复能源魔晶」完成 · 准备砍树建工坊"),
            TEXT("接下来点击左上角「返回交谈」或按 [Esc] 回到教堂修女对话，向她领取免费赠送的「伐木斧」，前往村外砍树收集 20 块木材，回来即可一次修复铁匠铺与木工工坊！"),
            TEXT("提示：完成后随时可按 [Esc] 或「返回交谈」找修女领取伐木斧"),
            TEXT("完成指引")
        }
    };

    const FTutStepInfo& S = Steps[VillageTreeTutorialStep];
    const bool bLast = (VillageTreeTutorialStep == 3);

    return SNew(SBox)
        .HAlign(HAlign_Center)
        .VAlign(VAlign_Bottom)
        .Padding(FMargin(24.f, 0.f, 24.f, 26.f))
        [
            SNew(SBox)
            .MinDesiredWidth(580.f)
            .MaxDesiredWidth(760.f)
            [
                SNew(SBorder)
                .BorderImage(&TreeStyle.CardBrush)
                .Padding(FMargin(0.f))
                [
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight()
                    [
                        SNew(SBorder)
                        .BorderImage(&TreeStyle.TabLine)
                        .Padding(FMargin(0.f))
                        [SNew(SBox).HeightOverride(3.f)]
                    ]
                    + SVerticalBox::Slot().AutoHeight().Padding(FMargin(20.f, 14.f, 20.f, 16.f))
                    [
                        SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight()
                        [
                            SNew(SHorizontalBox)
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                            [
                                SNew(SBorder)
                                .BorderImage(&TreeStyle.ChipBrush)
                                .Padding(FMargin(9.f, 3.f))
                                [ColdSteelTreePanel::Label(S.Badge, 12.f, HUDGoldLight, true)]
                            ]
                            + SHorizontalBox::Slot().FillWidth(1.f)
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                            [ColdSteelTreePanel::Label(S.Hint, 12.f, TextSecondary, false)]
                        ]
                        + SVerticalBox::Slot().AutoHeight().Padding(0.f, 8.f, 0.f, 0.f)
                        [ColdSteelTreePanel::Label(S.Title, 17.f, TextPrimary, true, true)]
                        + SVerticalBox::Slot().AutoHeight().Padding(0.f, 6.f, 0.f, 0.f)
                        [ColdSteelTreePanel::Label(S.Body, 13.5f, TextSecondary, false, true)]
                        + SVerticalBox::Slot().AutoHeight().Padding(0.f, 14.f, 0.f, 0.f)
                        [
                            SNew(SHorizontalBox)
                            + SHorizontalBox::Slot().AutoWidth()
                            [
                                SNew(SButton)
                                .ButtonStyle(&TreeStyle.Primary)
                                .ContentPadding(FMargin(18.f, 7.f))
                                .OnClicked_Lambda([this]() { AdvanceVillageTreeTutorial(false); return FReply::Handled(); })
                                [ColdSteelTreePanel::Label(S.NextBtn, 13.5f, Gray(20), true)]
                            ]
                            + SHorizontalBox::Slot().AutoWidth().Padding(10.f, 0.f, 0.f, 0.f)
                            [
                                SNew(SButton)
                                .Visibility(bLast ? EVisibility::Collapsed : EVisibility::Visible)
                                .ButtonStyle(&TreeStyle.Muted)
                                .ContentPadding(FMargin(14.f, 7.f))
                                .OnClicked_Lambda([this]() { AdvanceVillageTreeTutorial(true); return FReply::Handled(); })
                                [ColdSteelTreePanel::Label(TEXT("跳过指引"), 13.f, TextSecondary, false)]
                            ]
                        ]
                    ]
                ]
            ]
        ];
}
