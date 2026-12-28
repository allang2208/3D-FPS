#include "../Weapons/GunsmithModificationTier.h"
#include "../Weapons/DesertEagleFerro.h"
#include "ColdSteelTextToolTip.h"
#include "../Weapons/KVScopeAssets.h"
#include "ColdSteelWeaponText.h"
#include "M4GunsmithWidget.h"
#include "ColdSteelUIStyle.h"
#include "GunsmithUIStyle.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelEnhancementSystem.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/WeaponStatEvaluation.h"
#include "../Production/ProductionToolEnhance.h"
#include "Engine/GameInstance.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

namespace {
TSharedRef<STextBlock> Text(const FString& S,int32 Size,FLinearColor Color,bool Number=false)
{return SNew(STextBlock).Text(FText::FromString(S)).Font(Number?GunsmithUI::NumberFont(Size):GunsmithUI::TextFont(Size)).ColorAndOpacity(Color).AutoWrapText(false).OverflowPolicy(ETextOverflowPolicy::Ellipsis).ToolTip(ColdSteelToolTip::Make(FText::FromString(S))).Justification(Number?ETextJustify::Right:ETextJustify::Left);}
FString Value(double N,int32 Digits,const TCHAR* Unit){return FString::Printf(TEXT("%.*f%s"),Digits,N,Unit);}
FLinearColor BenefitColor(int32 Benefit){return Benefit>0?ColdSteelUI::Success:Benefit<0?ColdSteelUI::Danger:GunsmithUI::Secondary;}
}
void UM4GunsmithWidget::AppendToolEnhanceOverview(const FColdSteelItem& Item)
{
    // 只读外观行：等级与材质名是"当前 → 草稿"，两个数值列保留「—」。
    // 本阶段刻意不显示采集产出／所需命中／自卫总伤害的数字变化——强化不改这些值，
    // 显示任何数字（含 0）都等于暗示了尚未授权的强化数值。
    const int32 Current=ColdSteelToolEnhance::Level(Item);
    const int32 Draft=Model()->DraftEnhanceLevel();
    const int32 Final=Draft>0?Draft:Current;
    const auto* CurrentRow=ColdSteelToolEnhance::Find(Current);
    const auto* FinalRow=ColdSteelToolEnhance::Find(Final);
    const FString CurrentName=CurrentRow?CurrentRow->Name:TEXT("—");
    const FString FinalName=FinalRow?FinalRow->Name:TEXT("—");
    Overview.Add({TEXT("强化"),TEXT(""),TEXT(""),TEXT(""),0});
    Overview.Add({TEXT("强化等级"),FString::Printf(TEXT("Lv.%d"),Current),FString::Printf(TEXT("Lv.%d"),Final),
        Final==Current?TEXT("—"):TEXT("+1"),Final==Current?0:-1});
    Overview.Add({TEXT("金属材质"),CurrentName,FinalName,TEXT("—"),0});
    Overview.Add({TEXT("强化不影响数值"),TEXT("—"),TEXT("—"),TEXT("—"),0});
}

void UM4GunsmithWidget::RefreshPresentation()
{
    if(GetVisibility()==ESlateVisibility::Collapsed)return;
    PreviewMotion=1.f;
    auto* G=Model();auto* P=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    const auto* I=P->FindItem(G->Instance());if(!I||!G->ModifiableWeapon(G->Definition()))return;
    if(!IsCategoryAvailable(SelectedCategory))
    {
        SelectedCategory.Reset();
        for(const auto& Key:G->Slots(G->Definition()))if(IsCategoryAvailable(Key)){SelectedCategory=Key;break;}
    }
    auto S=G->CalculateItem(*I,G->Draft());
    auto B=G->CalculateItem(*I,bCompareFactory?FGunsmithParts():G->Installed(*I));
    Overview.Reset();
    auto Row=[this](const TCHAR* Name,double Before,double After,int32 Digits,const TCHAR* Unit,bool Lower=false)
    {
        const double D=After-Before;FGunsmithOverviewRow R;R.Label=Name;R.Current=Value(Before,Digits,Unit);R.Final=Value(After,Digits,Unit);
        R.Delta=FMath::Abs(D)<.00001?TEXT("—"):FString(D>0?TEXT("+"):TEXT(""))+Value(D,Digits,Unit);
        R.Benefit=FMath::Abs(D)<.00001?0:((D>0)!=Lower?1:-1);Overview.Add(R);
    };
    if(IsStaffWorkbench()){AppendStaffOverview(*I);SetStandaloneStaffItem(*I);}
    else if(IsBowWorkbench()){AppendBowOverview(*I);SetStandaloneBowItem(*I);}
    else if(IsToolWorkbench())AppendToolOverview(*I);
    else if(IsShieldWorkbench())AppendShieldOverview(*I);
    else if(IsMeleeWorkbench())AppendMeleeOverview(*I);
    else
    {
    ColdSteelWeaponStats::ApplyFirearmEquipmentHandling(S,P,I);
    ColdSteelWeaponStats::ApplyFirearmEquipmentHandling(B,P,I);
    const double BeforeADS=ColdSteelWeaponStats::FirearmADS(P,B.ADS);
    const double AfterADS=ColdSteelWeaponStats::FirearmADS(P,S.ADS);
    Row(ColdSteelWeaponText::ADS,BeforeADS*1000,AfterADS*1000,0,TEXT(" ms"),true);
    Row(ColdSteelWeaponText::Capacity,B.Capacity,S.Capacity,0,TEXT(" 发"));
    // Reload rows go through the shared stack (敏捷 × 快手 × 附魔 × 配件) so the
    // panel shows the time the player actually spends.
    Row(ColdSteelWeaponText::Reload,ColdSteelWeaponStats::Reload(I,P,B.Reload),ColdSteelWeaponStats::Reload(I,P,S.Reload),2,TEXT(" s"),true);
    Row(ColdSteelWeaponText::EmptyReload,ColdSteelWeaponStats::Reload(I,P,B.EmptyReload),ColdSteelWeaponStats::Reload(I,P,S.EmptyReload),2,TEXT(" s"),true);
    // Shared item modifiers affect both the shot clock and the burst clock.
    const double BeforeInterval=ColdSteelWeaponStats::Interval(I,P,B.Interval);
    const double AfterInterval=ColdSteelWeaponStats::Interval(I,P,S.Interval);
    Row(S.BurstCount>1?TEXT("组内射击间隔"):TEXT("射击间隔"),BeforeInterval*1000,AfterInterval*1000,0,TEXT(" ms"),true);
    Row(S.BurstCount>1?TEXT("组内理论射速"):TEXT("射速"),60/BeforeInterval,60/AfterInterval,0,TEXT(" /min"));
    if(B.bSemiAutoOnly||S.bSemiAutoOnly)
        Overview.Add({TEXT("开火模式"),B.bSemiAutoOnly?TEXT("半自动（锁定）"):TEXT("全自动"),
            S.bSemiAutoOnly?TEXT("半自动（锁定）"):TEXT("全自动"),TEXT("—"),0});
    if(S.BurstCount>1)
    {
        Overview.Add({TEXT("开火模式"),TEXT("三连发"),TEXT("三连发"),TEXT("—"),0});
        const double BeforeDelay=ColdSteelWeaponStats::Interval(I,P,B.BurstDelay);
        const double AfterDelay=ColdSteelWeaponStats::Interval(I,P,S.BurstDelay);
        Row(TEXT("连发组末发后间隔"),BeforeDelay*1000,AfterDelay*1000,0,TEXT(" ms"),true);
        Row(TEXT("含组间隔理论射速"),60*B.BurstCount/((B.BurstCount-1)*BeforeInterval+FMath::Max(BeforeInterval,BeforeDelay)),60*S.BurstCount/((S.BurstCount-1)*AfterInterval+FMath::Max(AfterInterval,AfterDelay)),0,TEXT(" /min"));
    }
    auto* Enhancement=GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>();
    const auto BeforeDamage=ColdSteelWeaponStats::DamageParts(*I,P,B),AfterDamage=ColdSteelWeaponStats::DamageParts(*I,P,S);
    Row(ColdSteelWeaponText::TotalDamage,BeforeDamage.Total(),AfterDamage.Total(),2,TEXT(""));
    const auto BeforeParts=bCompareFactory?FGunsmithParts():G->Installed(*I);
    const bool WasCannon=DesertEagleFerro::IsInstalledParts(I->Definition,BeforeParts);
    const bool IsCannon=DesertEagleFerro::IsInstalledParts(I->Definition,G->Draft());
    if(WasCannon || IsCannon)
    {
        const bool bSingle=DesertEagleFerro::SingleSelected(*I);
        const float RoundScale=bSingle ? DesertEagleFerro::SingleDamage : DesertEagleFerro::DamagePerPellet;
        const int32 OldCount=WasCannon && !bSingle ? DesertEagleFerro::PelletCount : 1;
        const int32 NewCount=IsCannon && !bSingle ? DesertEagleFerro::PelletCount : 1;
        const double AmmoScale=P->AmmoDamageMultiplier(*I);
        const double OldPellet=BeforeDamage.Total()*AmmoScale*(WasCannon ? RoundScale : 1.f);
        const double NewPellet=AfterDamage.Total()*AmmoScale*(IsCannon ? RoundScale : 1.f);
        Row(ColdSteelWeaponText::PelletsPerShot,OldCount,NewCount,0,TEXT(" 颗"));
        Row(ColdSteelWeaponText::PelletDamage,OldPellet,NewPellet,2,TEXT(""));
        Row(ColdSteelWeaponText::FullPatternDamage,OldPellet*OldCount,NewPellet*NewCount,2,TEXT(""));
    }
    Row(ColdSteelWeaponText::BasePhysical,BeforeDamage.BasePhysical,AfterDamage.BasePhysical,2,TEXT(""));
    if(BeforeDamage.AddedPhysical>0||AfterDamage.AddedPhysical>0)Row(ColdSteelWeaponText::AddedPhysical,BeforeDamage.AddedPhysical,AfterDamage.AddedPhysical,2,TEXT(""));
    if(BeforeDamage.AddedMagic>0||AfterDamage.AddedMagic>0)Row(ColdSteelWeaponText::AddedMagic,BeforeDamage.AddedMagic,AfterDamage.AddedMagic,2,TEXT(""));
    Row(ColdSteelWeaponText::RecoilIndex,B.Recoil,S.Recoil,1,TEXT(""),true);
    Row(ColdSteelWeaponText::Stability,B.Handling.Stability,S.Handling.Stability,1,TEXT(" /100"));
    if(B.FirearmCriticalDamageBonus!=0.||S.FirearmCriticalDamageBonus!=0.)
        Row(ColdSteelWeaponText::CriticalBonus,B.FirearmCriticalDamageBonus*100.,S.FirearmCriticalDamageBonus*100.,0,TEXT("%"));
    Row(TEXT("首发上跳"),B.Handling.FirstShotDegrees(),S.Handling.FirstShotDegrees(),3,TEXT("°"),true);
    Row(TEXT("连射上跳/发"),B.Handling.MaxVerticalDegrees(),S.Handling.MaxVerticalDegrees(),3,TEXT("°"),true);
    Row(TEXT("ADS首发水平/发"),B.Handling.FirstHorizontalDegrees(),S.Handling.FirstHorizontalDegrees(),3,TEXT("°"),true);
    Row(TEXT("ADS水平上限/发"),B.Handling.MaxHorizontalDegrees(),S.Handling.MaxHorizontalDegrees(),3,TEXT("°"),true);
    Row(TEXT("枪械稳定性·抖动指数 ↓"),B.Shake,S.Shake,1,TEXT(""),true);
    Row(TEXT("枪械稳定性·回稳90%"),B.Handling.ADSRecoveryMilliseconds(),S.Handling.ADSRecoveryMilliseconds(),0,TEXT(" ms"),true);
    Row(ColdSteelWeaponText::HipSpreadMultiplier,B.Spread,S.Spread,2,TEXT("×"),true);
    if(const auto* W=G->Weapon(G->Definition());W&&W->Ammo==TEXT("ammo_12g"))
        Row(ColdSteelWeaponText::PelletSpreadMultiplier,
            G->PelletSpreadMultiplier(G->Definition(),bCompareFactory?FGunsmithParts():G->Installed(*I)),
            G->PelletSpreadMultiplier(G->Definition(),G->Draft()),2,TEXT("×"),true);
    Row(TEXT("有效射程（全伤害）"),B.Range,S.Range,(WasCannon || IsCannon) ? 2 : 0,TEXT(" m"));
    if(S.Speed<=0)Overview.Add({ColdSteelWeaponText::ProjectileSpeed,TEXT("即时命中"),TEXT("即时命中"),TEXT("—"),0});
    else Row(ColdSteelWeaponText::ProjectileSpeed,B.Speed,S.Speed,0,TEXT(" m/s"));
    auto MagnificationLabel=[&](const FGunsmithParts& Parts)->FString
    {
        const FString Optic=Parts.FindRef(TEXT("optic"));
        if(Optic==KVScopeAssets::Id)return TEXT("1/2/4×");
        if(Optic==TEXT("pso1_4x")||(G->Definition()==TEXT("ue_svd")&&(Optic.IsEmpty()||Optic==TEXT("false"))))return TEXT("4×");
        if(Optic==TEXT("lpvo_1_6x"))return TEXT("1–6×");
        if(Optic==TEXT("thermal_scope"))return TEXT("1.5/3/8× 热成像");
        return (Optic==TEXT("prism_scope_2x")||Optic==TEXT("dw715_handgun_scope_2x"))?TEXT("2×"):TEXT("1×");
    };
    Overview.Add({TEXT("瞄具倍率"),MagnificationLabel(BeforeParts),MagnificationLabel(G->Draft()),TEXT("—"),0});
    if(G->Definition()==TEXT("ue_m16a2"))Overview.Add({TEXT("机械瞄具"),TEXT("固定提把"),TEXT("固定提把"),TEXT("—"),0});
    else if(G->Definition()==TEXT("ue_akm")||G->Definition()==TEXT("ue_pkm_lowpoly")||G->Definition()==TEXT("ue_svd"))Overview.Add({TEXT("机械瞄具"),TEXT("固定机瞄"),TEXT("固定机瞄"),TEXT("—"),0});
    else Overview.Add({TEXT("机械瞄具"),BeforeParts.Contains(TEXT("optic"))?TEXT("折下"):TEXT("竖起"),G->Draft().Contains(TEXT("optic"))?TEXT("折下"):TEXT("竖起"),TEXT("—"),0});
    }
    StatusText=G->Pending()>0?FString::Printf(TEXT("待应用 · %d 项    %s"),G->Pending(),*G->ApplyFeedback()):TEXT("当前配置    ")+G->Message();
    if(OptionScroll)
    {
        // 第五栏「强化」不是改造槽：目录里没有它的 Options 条目，卡片来源是等级阶梯目录，
        // 因此走独立分支，不能落到下面的 Options.Find(SelectedCategory) 反查。
        if(SelectedCategory==TEXT("enhance"))
        {
            OptionsSignature.Reset();OptionsCategory=TEXT("enhance");
            if(EnhanceOptionsDirty())RefreshEnhanceOptions();
        }
        else
        {
        const auto* Options=G->ModifiableWeapon(G->Definition())->Options.Find(SelectedCategory);
        FString Signature=G->Definition()+TEXT("|")+SelectedCategory;
        if(Options)for(const auto& O:*Options)Signature+=TEXT("|")+O.Id+O.Name+O.Description;
        if(Signature!=OptionsSignature)
        {
            const bool ChangedCategory=OptionsCategory!=SelectedCategory;
            OptionScroll->ClearChildren();OptionCards.Reset();OptionsSignature=Signature;OptionsCategory=SelectedCategory;
            for(int32 Rank=0;Options&&Rank<3;++Rank)
            {
                const auto Tier=static_cast<EGunsmithModificationTier>(Rank);
                auto Cards=SNew(SHorizontalBox);int32 Count=0;
                for(const auto& O:*Options)
                {
                    if(ColdSteelModification::Tier(G->Definition(),SelectedCategory,O.Id)!=Tier)continue;
                    auto Card=BuildOption(SelectedCategory,O.Id);OptionCards.Add(O.Id,Card);
                    Cards->AddSlot().AutoWidth().Padding(0,0,10,0)[Card];++Count;
                }
                if(!Count)continue;
                const auto Color=Rank==2?ColdSteelUI::LegendaryText:Rank==1?ColdSteelUI::ExclusiveText:GunsmithUI::Secondary;
                OptionScroll->AddSlot().Padding(0,0,10,4)
                    [SNew(SVerticalBox)
                        +SVerticalBox::Slot().AutoHeight().Padding(2,0,0,6)
                        [Text(ColdSteelModification::Label(Tier),12,Color)]
                        +SVerticalBox::Slot().AutoHeight()[Cards]];
            }
            if(ChangedCategory)OptionScroll->ScrollToStart();
        }
        }
    }
    RefreshSelectedOption();
    // 中央预览按草稿等级即时换金属材质；草稿为 0 时用实例等级（幂等，仅草稿变化时才重建）。
    if(IsToolWorkbench())SyncEnhancePreview();
    if(OverviewList)
    {
        OverviewList->ClearChildren();
        auto Cells=[](const TArray<FString>& Values,int32 FontSize,FLinearColor FinalColor,bool Heading)
        {
            auto H=SNew(SHorizontalBox);const float Widths[]={1.55f,.94f,.94f,.83f};
            for(int32 J=0;J<4;++J)H->AddSlot().FillWidth(Widths[J]).VAlign(VAlign_Center).Padding(4,3)
                [Text(Values[J],FontSize,J>=2?FinalColor:GunsmithUI::Secondary,!Heading&&J>0)];
            return H;
        };
        for(const auto& R:Overview)
        {
            const auto Color=BenefitColor(R.Benefit);
            FString Hint;
            if(R.Label.Contains(TEXT("回稳")))Hint=TEXT("枪械稳定性的回稳分项：开镜反馈弹簧包络衰减90%的理论时间，越短越好。最短约50ms；满分时仍保留枪体后坐回弹，不会自动把瞄准点拉回原位。");
            else if(R.Label.Contains(TEXT("抖动指数")))Hint=TEXT("枪械稳定性的幅度分项，越低越好。统一参考指数100；抖动幅度降低百分比不等于枪械稳定性评分提高百分比。");
            else if(R.Label.Contains(TEXT("稳定性")))Hint=TEXT("枪械稳定性为0–100分，越高越好。配件百分比作用于评分并相乘叠加，再决定开火抖动和回稳；参考枪械为50分。不代表命中率，不控制呼吸、移动摆动或瞄准点自动回正。");
            else if(R.Label.Contains(TEXT("上跳")))Hint=TEXT("控制瞄准方向的逐发垂直后坐角度。首发为完全恢复后的第一枪；连射值为第9发起的单发上限，不包含随机晃动。");
            else if(R.Label.Contains(TEXT("水平")))Hint=TEXT("ADS逐发水平后坐角度的绝对值，越低越好。首发向右，连射按固定左右节奏循环；上限是单发最大偏转，不是随机散布或累计偏移。配件后坐力倍率同时缩放垂直和水平角度。");
            else if(R.Label.Contains(TEXT("后坐力")))Hint=TEXT("后坐力指数，越低越好。统一参考值100；配件倍率相乘，实际射击与面板使用相同结果。");
            OverviewList->AddSlot().AutoHeight().Padding(0,0,0,1)[SNew(SBorder).BorderImage(&RowBrush).Padding(0).ToolTip(ColdSteelToolTip::Make(FText::FromString(Hint)))[Cells({R.Label,R.Current,R.Final,R.Delta},14,Color,false)]];
        }
    }
}
