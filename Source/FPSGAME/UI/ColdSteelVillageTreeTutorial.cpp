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
    PresentedRebuildFlags = static_cast<int32>(RState.Flags | (RState.FlagsExt << 8));

    // 1b. Wilderness mounted Stablemaster Perkins rescue dialogue
    if (Conversation->IsWildernessPerkinsSpeaker())
    {
        bIntroCompleted = true;
        if (!RState.HasExtFlag(FVillageRebuildQuestState::ExtFlagGiftHorseGranted)
            && Stage <= EVillageRebuildStage::TalkPerkinsWilderness)
        {
            FColdSteelSpokenPassage Obs;
            Obs.Text = TEXT("马厩管理员·珀金斯稳稳勒住身下喘息的骏马，将手中的高地长弓收垂鞍侧，朝你投来由衷感激的目光；草坡周围三匹原本受惊乱窜的马儿也渐渐平复下来，围拢在丘顶低头喷着鼻息。");
            Obs.Kind = EColdSteelSpeechKind::Appearance;
            Obs.bKeepWhole = true;
            OutPassages.Add(MoveTemp(Obs));

            FColdSteelSpokenPassage Line;
            Line.Text = TEXT("呼……刚才我正设法把受惊跑散的马匹聚拢起来，谁知半道遭到森林里窜出来的巫婆和巨手围攻，靠我这把长弓实在牵制不住！真是还好你及时赶到，救了我与这几匹马！\n\n这匹良马就送给你作为答谢——我已经替你登记好了。你先熟悉下骑乘要领，代我先回教堂向修女复命，我把周围几匹马聚拢妥当后随后就赶回城镇！");
            Line.Kind = EColdSteelSpeechKind::Dialogue;
            Line.bKeepWhole = true;
            OutPassages.Add(MoveTemp(Line));
        }
        else
        {
            FColdSteelSpokenPassage Thanks;
            Thanks.Text = TEXT("答谢的良马已经入列你的「背包 → 马匹」栏啦！先按马匹教程练熟出战、按 [X] 召唤和上下马，随后策马回教堂向修女复命吧，我聚拢好马群马上就回城镇！");
            Thanks.Kind = EColdSteelSpeechKind::Dialogue;
            Thanks.bKeepWhole = true;
            OutPassages.Add(MoveTemp(Thanks));
        }
        return true;
    }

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
        if (Stage == EVillageRebuildStage::TalkNunForWall)
        {
            bIntroCompleted = true;
            FColdSteelSpokenPassage Line;
            Line.Text = TEXT("福克斯派你把石材送过来了吧？太及时了！如今工坊虽已复原，可村外围墙仍有多处坍塌缺口——我们必须尽快修复围墙，阻挡夜晚入侵的怪物！你带着这 20 块石块直接进入「村庄建设」面板，选中「修复城墙」就能立刻把村里的矮墙与木门筑牢。");
            Line.Kind = EColdSteelSpeechKind::Dialogue;
            Line.bKeepWhole = true;
            OutPassages.Add(MoveTemp(Line));
            return true;
        }
        if (Stage == EVillageRebuildStage::TalkNunForStable)
        {
            bIntroCompleted = true;
            FColdSteelSpokenPassage Line;
            Line.Text = TEXT("村庄围墙总算修筑稳妥了，夜晚终于有了屏障。接下来还有件要紧事——我们身处的这片位面十分辽阔，今后外出探索、赶赴远方营地与地牢必须借助马匹代步才行。可近期的变故与怪物袭扰把村东的马厩整个摧毁了，马厩管理员·珀金斯为了追回受惊跑散的马匹冲出东门，至今不知所踪。\n\n据逃回的哨探回报，最后有人看见她跨过东溪木桥进了东原旷野一带。我已在你的大地图标出了大致搜寻范围，麻烦你亲自去那片旷野把她和马群寻回来！");
            Line.Kind = EColdSteelSpeechKind::Dialogue;
            Line.bKeepWhole = true;
            OutPassages.Add(MoveTemp(Line));
            return true;
        }
        if (Stage == EVillageRebuildStage::HorseTutorial || Stage == EVillageRebuildStage::TalkNunForStableRepair)
        {
            bIntroCompleted = true;
            FColdSteelSpokenPassage Line;
            Line.Text = TEXT("太好了！珀金斯平安无事，还把走散的马匹都聚拢起来准备返村，甚至赠了你一匹良马！快打开「村庄建设」面板，选中「修复马厩」——村里早就备下了清理人手，修复马厩无需任何材料或灵魂代价，趁她带着马群进东门前先把马厩复原迎她回来吧！");
            Line.Kind = EColdSteelSpeechKind::Dialogue;
            Line.bKeepWhole = true;
            OutPassages.Add(MoveTemp(Line));
            return true;
        }
        if (Stage == EVillageRebuildStage::TalkNunForLumberMill)
        {
            bIntroCompleted = true;
            const bool bTavernDone = Conversation->BuildingRepaired(TEXT("tavern"));
            FColdSteelSpokenPassage Line;
            Line.Text = bTavernDone
                ? TEXT("东门马厩已经恢复生机，我们的远行条件也齐备了。接下来该着眼城镇周边——其实林道村庄外围原本建有不少资源营地（林道伐木场、白崖采石场、赤岭铁矿场等），过去一直承担着源源不断向村里供给木材、石料与矿石的职能；可自从位面波动以来，这些营地全部失联并被怪物占了窝。\n\n本来收复前还愁工作人员夜里回村没处落脚，好在你已经提前把村里的「酒馆」重建妥当！食宿既然无忧，咱们这就把第一处失联营地——「林道伐木场」的收复任务交给你！")
                : TEXT("东门马厩已经恢复生机，村里的根基总算稳了下来。接下来该着眼城镇周边——其实在林道村庄外围，原本分布着不少资源营地（林道伐木场、白崖采石场、赤岭铁矿场等），过去一直承担着向村庄源源不断供给木材、石料与矿产的职能。可自从位面波动以来，这些营地全都失了联，被涌出的怪物占了窝。\n\n我们必须尽快展开营地收复工作，就从最近的「林道伐木场」开始！不过在派人重新进驻营地、每日往返运料之前，得先完成村里「酒馆」的重建，这样外围营地的工作人员傍晚回村后才有地方吃饭歇脚。修复酒馆需要 20 块木材与 20 块石块，你凑齐后在「村庄建设」里选中「重建酒馆」即可动工！");
            Line.Kind = EColdSteelSpeechKind::Dialogue;
            Line.bKeepWhole = true;
            OutPassages.Add(MoveTemp(Line));
            return true;
        }
        if (Stage == EVillageRebuildStage::TalkNunForLumberCampaign)
        {
            bIntroCompleted = true;
            const bool bAlreadyCleared = LumberMillQuest::AreAllMonstersDefeated(Conversation->LumberMillQuestState().DefeatedMask);
            FColdSteelSpokenPassage Line;
            Line.Text = bAlreadyCleared
                ? TEXT("酒馆已经灯火通明、重新开张了，外围营地的工作人员总算有了安身歇脚的地方！……等等，刚听村口的守卫说，村东林道尽头那座旧伐木场里的两只毒巫、四只感染犬和一头手脑，竟然早就叫你提前肃清了？真是太了不起了，确认一下咱们立刻就能动身把整座林场修葺一新！")
                : TEXT("酒馆已经重新立起来了，热灶与客房都收拾妥当——这下外围营地的工作人员傍晚运货进村，总算有暖和地方歇脚休整了！\n\n现在可以正式动身收复第一处失联营地「林道伐木场」了：它就在村东伐木林道尽头（我会在你的 [M] 键大地图标出位置），眼下院里盘踞着两只毒巫、四只感染犬和一头手脑。巫婆会远程掷毒，感染犬扑咬极快，院中的手脑只在咆哮时暴露口部弱点——请务必小心，将它们尽数清剿后回来告诉我，我便带木匠和村里人去把伐木场修起来！");
            Line.Kind = EColdSteelSpeechKind::Dialogue;
            Line.bKeepWhole = true;
            OutPassages.Add(MoveTemp(Line));
            return true;
        }
        if (Stage == EVillageRebuildStage::ReportLumberMillToNun)
        {
            bIntroCompleted = true;
            FColdSteelSpokenPassage Line;
            Line.Text = TEXT("你平安回来了！盘踞在林道伐木场的怪物已尽数肃清——木匠·劳伦斯与帮手已备齐梁木灯笼，这就动身将伐木场修葺一新，往后伐木工每天傍晚都会赶着运木马车把木材送进你的个人仓库，夜里再进刚修好的酒馆歇脚！\n\n另外还有一件非常重要的事要告诉你：野外营地同样具有专属的升级内容！\n• 打开我的「村庄建设」面板，点击顶部最右侧的「外围据点」页签，即可查看所有已收复野外营地的升级路线。\n• 每一座野外营地都支持消耗「灵魂」进行多阶升级（全村共享、即时生效）——以林道伐木场为例，你可以扩建日产木材规模、加装锯木精加工产木芯与木板、采集树脂副产，还能把运木车队升格为重装护卫车队，提升发车效率并在遭遇夜袭后次日补运物资。\n• 日后你陆续收复白崖采石场、赤岭铁矿场、林间研究站、山顶天文台与狩猎小屋时，也都能在这里持续强化！\n\n现在确认汇报，我就为你恢复伐木场并带你看看「外围据点」的升级面板吧！");
            Line.Kind = EColdSteelSpeechKind::Dialogue;
            Line.bKeepWhole = true;
            OutPassages.Add(MoveTemp(Line));
            return true;
        }
        if (Stage == EVillageRebuildStage::TalkNunForMine)
        {
            bIntroCompleted = true;
            const bool bMineAlreadyDone = RState.HasExtFlag(FVillageRebuildQuestState::ExtFlagMineBossCleared);
            const bool bQuarryDone = Conversation->QuarryQuestState().bRepaired;
            FColdSteelSpokenPassage Line;
            Line.Heading = TEXT("主线第一章 · 探寻矿洞");
            if (bMineAlreadyDone)
            {
                Line.Text = TEXT("林道伐木场已经重焕生机，可还有一桩关乎全村能源命脉的要事。城镇中的金色魔晶，一直是以次级蓝色魔晶作为材料进行供能和升级的——在白崖采石场深处有座魔晶矿洞，过去一直是稳定提供蓝色魔晶的矿场。可近期整个矿工队伍都失联了，派去的调查团也杳无音信，带队的是骑士安娜和魔法师帕维尔。\n\n……等等，你方才说你先前就已经深入过白崖深窟并击败了里面的首领？快确认一下，把你在矿洞深处见到的异变告诉我吧！");
            }
            else if (bQuarryDone)
            {
                Line.Text = TEXT("林道伐木场已经重焕生机，可还有一桩关乎全村能源命脉的要事必须告诉你。\n\n城镇中的金色魔晶，平时都是由次级蓝色魔晶作为材料进行供能和升级的。在村南的白崖采石场里有一座矿洞，过去一直是稳定提供魔晶的矿场。但近期整个矿工队伍都失联了，我派去查探的调查团也杳无音信——带队的是骑士安娜和魔法师帕维尔。\n\n好在白崖采石场已经被你提前收复、洞口也已清通，麻烦你立刻深入白崖深窟调查原因，一定要查清矿洞里究竟发生了什么！");
            }
            else
            {
                Line.Text = TEXT("林道伐木场已经重焕生机，可还有一桩关乎全村能源命脉的要事必须告诉你。\n\n城镇中的金色魔晶，平时都是由次级蓝色魔晶作为材料进行供能和升级的。在村南的白崖采石场里有一座矿洞，过去一直是稳定提供魔晶的矿场。但近期整个矿工队伍都失联了，我派去查探的调查团也杳无音信——带队的是骑士安娜和魔法师帕维尔。\n\n我们不能失去蓝色魔晶的补给，也必须弄清矿洞异变的根源。麻烦你前往村南的白崖采石场，顺便收复被盘踞怪物占领的采石场、打通矿洞入口，再深入矿洞查明原因！");
            }
            Line.Kind = EColdSteelSpeechKind::Dialogue;
            Line.bKeepWhole = true;
            OutPassages.Add(MoveTemp(Line));
            return true;
        }
        auto AppendHiddenExpeditionTruth = [&](const FVillageRebuildQuestState& S, TArray<FColdSteelSpokenPassage>& Target, bool bStandalone)
        {
            const bool bAnna = S.HasExtFlag(FVillageRebuildQuestState::ExtFlagMineAnnaEventDone)
                && !S.HasExtFlag(FVillageRebuildQuestState::ExtFlagMineAnnaReportedToNun);
            const bool bPavel = S.HasExtFlag(FVillageRebuildQuestState::ExtFlagMinePavelEventDone)
                && !S.HasExtFlag(FVillageRebuildQuestState::ExtFlagMinePavelReportedToNun);
            if (!bAnna && !bPavel) return;

            const TCHAR* Lead = (bAnna && bPavel)
                ? TEXT("（你低声向修女提及矿洞深处的「折断晶牙匕首」与「遗失的魔法书」——修女指尖微颤，屏息听完了关于骑士安娜与魔法师帕维尔的最后经过。）\n\n")
                : (bAnna
                    ? TEXT("（你低声向修女提及矿洞深处的「折断晶牙匕首」——修女指尖微颤，屏息听完了关于骑士安娜的最后经过。）\n\n")
                    : TEXT("（你低声向修女提及矿洞深处的「遗失的魔法书」——修女指尖微颤，屏息听完了关于魔法师帕维尔的最后经过。）\n\n"));

            FColdSteelSpokenPassage Hidden;
            Hidden.Heading = TEXT("隐藏对话 · 调查团最后的坚守");
            if (bAnna && bPavel)
            {
                Hidden.Text = FString(Lead) + TEXT("……骑士安娜和魔法师帕维尔，终究都遭遇了不幸吗……\n\n可你告诉我，即便身陷魔晶意识的侵蚀，骑士安娜与魔法师帕维尔仍然凭借最后的意志克制住了疯狂，清醒地站在你身旁，与你一同战斗到了最后一刻……\n\n谢谢你带回这份真相。他们没有沦为魔晶的傀儡，而是以守护者的身份走完了最后一程。林道村庄与这座教堂，将永远铭记骑士安娜与魔法师帕维尔的牺牲。");
            }
            else if (bAnna)
            {
                Hidden.Text = FString(Lead) + TEXT("……骑士安娜终究还是遭遇了不幸吗……\n\n可即便身陷魔晶意识的侵蚀，骑士安娜依然凭着骑士之魂克制住了疯狂，清醒地与你一同战斗到了最后一刻。听到这番话，我既痛心，又为她感到骄傲——她至死都没有背弃守护村庄的誓言。\n\n林道村庄将永远铭记骑士安娜。至于同行的魔法师帕维尔，若你日后再次深入矿洞发现了他的下落，也请务必回来告诉我。");
            }
            else
            {
                Hidden.Text = FString(Lead) + TEXT("……魔法师帕维尔终究还是遭遇了不幸吗……\n\n可即便身陷魔晶意识的侵蚀，魔法师帕维尔依然克制住了疯狂，燃尽最后的火光与你一同战斗到了最后一刻。谢谢你带回这份真相，至少他是守着清醒的理智走完最后一程的。\n\n林道村庄将永远铭记魔法师帕维尔。至于同行的骑士安娜，若你日后再次深入矿洞发现了她的下落，也请务必回来告诉我。");
            }
            Hidden.Kind = EColdSteelSpeechKind::Dialogue;
            Hidden.AccentBarColorOverride = bStandalone
                ? TOptional<FLinearColor>(FLinearColor::FromSRGBColor(FColor(102, 224, 148, 220)))
                : TOptional<FLinearColor>();
            Hidden.bKeepWhole = true;
            Target.Add(MoveTemp(Hidden));
        };
        if (Stage == EVillageRebuildStage::ReportMineToNun)
        {
            const bool bHasHidden = RState.HasUnreportedMineHiddenTruth();
            // When the hidden Anna/Pavel beat is present, reveal Beat 1 -> Beat 2 before exposing the confirm button
            // so players never accidentally click past the hidden dialogue.
            bIntroCompleted = !bHasHidden;
            FColdSteelSpokenPassage MainReport;
            MainReport.Heading = TEXT("主线第一章 · 探寻矿洞 · 汇报真相");
            MainReport.Text = TEXT("你从白崖深窟平安归来了！快告诉我，矿洞里到底发生了什么？\n\n……什么？！矿洞深处的蓝色魔晶似乎形成了自主意识，正是它们持续散发的侵蚀与低语，让整支矿工队伍与派去的调查团全都陷入了疯狂？！\n\n难怪整座矿场会彻底失联……连维系村庄能源的魔晶源头都生出了如此诡异的自主意识。多亏你冒死深入白崖深窟查明真相，往后我们利用魔晶供能与迎战地脉异变时，一定要多加提防。");
            MainReport.Kind = EColdSteelSpeechKind::Dialogue;
            MainReport.bKeepWhole = true;
            OutPassages.Add(MoveTemp(MainReport));

            AppendHiddenExpeditionTruth(RState, OutPassages, false);
            return true;
        }
        if (RState.ShouldTriggerStandaloneMineHiddenDialogue())
        {
            bIntroCompleted = true;
            AppendHiddenExpeditionTruth(RState, OutPassages, true);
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

    // 3b. Quest 3 ("采集石材"): Blacksmith Fox pickaxe gift & stone inspection handoff
    if (Profile.Id == ENpcSpeakerId::Blacksmith && Stage == EVillageRebuildStage::TalkFoxForPickaxe)
    {
        bIntroCompleted = true;
        FColdSteelSpokenPassage Line;
        Line.Text = TEXT("两座工坊总算稳住了，可咱们村外围的矮墙还塌着好几处缺口，夜里怪物要是趁黑扑进来，大伙儿连个遮挡都没有！来，这把结实的「十字镐」送给你——你沿着村东大道走到溪流边上，岸边散布着不少适合垒墙的露头石块，装备十字镐敲开按大小能采到 1~2 块石头。帮我采齐 20 块石头带回来，咱们赶紧修墙！");
        Line.Kind = EColdSteelSpeechKind::Dialogue;
        Line.bKeepWhole = true;
        OutPassages.Add(MoveTemp(Line));
        return true;
    }
    if (Profile.Id == ENpcSpeakerId::Blacksmith && Stage == EVillageRebuildStage::DeliverStoneToFox)
    {
        bIntroCompleted = true;
        FColdSteelSpokenPassage Line;
        Line.Text = TEXT("嚯，20 块溪边石块这么快就采齐了！我上手掂了掂，石质密实得很，拿去垒矮墙再合适不过。这些石头你直接收好，快带着它们回教堂找修女吧——让她立刻安排动工修建村里的矮墙！");
        Line.Kind = EColdSteelSpeechKind::Dialogue;
        Line.bKeepWhole = true;
        OutPassages.Add(MoveTemp(Line));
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

    // 5. Quest 4 Finale: Restored East Gate Stable homecoming with Stablemaster Perkins
    if (Profile.Id == ENpcSpeakerId::Stablemaster
        && !Conversation->IsWildernessPerkinsSpeaker()
        && Stage == EVillageRebuildStage::TalkPerkinsAtStable)
    {
        bIntroCompleted = true;
        FColdSteelSpokenPassage Obs;
        Obs.Text = TEXT("修葺一新的东门马厩里飘着干爽清甜的草料香，几匹体格健硕的良马正悠闲地啃着草槽；马厩管理员·珀金斯收起马册，朝你利落地颔首致意。");
        Obs.Kind = EColdSteelSpeechKind::Appearance;
        Obs.bKeepWhole = true;
        OutPassages.Add(MoveTemp(Obs));

        FColdSteelSpokenPassage Homecoming;
        Homecoming.Text = TEXT("你回来了！瞧瞧这间重新立起来的东门马厩——比变故前还要宽敞结实。多亏你在东原旷野出手相救，我才能把马群平安带回村里。\n\n以后这里就是你的马匹后盾：每天马市都会刷新不同毛色与六维词缀的良马，我这儿也常年备齐「东门骑兵马具」（马蹄、马鞍、护甲、行囊）助你提升骑速、体力与马匹背包容量。日后策马远征辽阔位面时，随时欢迎回东门马厩照看爱马！");
        Homecoming.Kind = EColdSteelSpeechKind::Dialogue;
        Homecoming.bKeepWhole = true;
        OutPassages.Add(MoveTemp(Homecoming));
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
