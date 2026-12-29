#include "StatusEffectsComponent.h"
#include "../Combat/PoisonStackMath.h"
#include "../Skills/IlluminationMarkComponent.h"
#include "../Building/CookingSystem.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "../Weapons/Kukri/KukriRelentlessComponent.h"
#include "../Weapons/Bow/BowCadenceComponent.h"
#include "../Weapons/RuneSwordComponent.h"
#include "../Weapons/Bow/CadenceString.h"
#include "../Weapons/JingangRuneComponent.h"
#include "../Weapons/PanChiGuardComponent.h"
#include "../Weapons/ZhenmoRuneComponent.h"
#include "../Weapons/TangDaoGuardComponent.h"
#include "../Weapons/M4EnergyAccelerator.h"
#include "../Weapons/M4EnergyAcceleratorComponent.h"
#include "../Weapons/HK416SilentHunter.h"
#include "../Weapons/HK416SilentHunterPulseComponent.h"
#include "../Weapons/HK416HeavyHydraulic.h"
#include "../Weapons/QBZ191VentComponent.h"
#include "../Weapons/QBZ191HeatComponent.h"
#include "../Weapons/AKMFireLanceKineticComponent.h"
#include "../Weapons/HK416HeavyHydraulicComponent.h"
#include "../Weapons/M16DawnVerdict.h"
#include "../Weapons/M16DawnVerdictComponent.h"
#include "../Monsters/PoisonMaggotProjectile.h"
#include "../Monsters/HandBrainFearComponent.h"
#include "../Monsters/BoundCongregateCaptureComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Combat/ProgressiveInfectionComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Production/ProductionToolComponent.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "GameFramework/Pawn.h"
#include "../Dungeons/DungeonRunSubsystem.h"
#include "../Survival/FPSSurvivalComponent.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"

FString FStatusEffectView::TimeText() const
{
 if(Type==TEXT("fountainBlessing")||Type==TEXT("sausageRecovery")||Type==TEXT("largeLambMeal")||Type.ToString().StartsWith(TEXT("dish_"))||Type==TEXT("goddessWarBless")||Type==TEXT("goddessAegisBless")||Type==TEXT("goddessHuntBless")||Type==TEXT("demonPrayer")||Type==TEXT("minerGratitude")||Type==TEXT("foremanDebtMark")||Type==TEXT("steadyBreather")||Type==TEXT("mineGasPoison")||Type==TEXT("hearthWarmth")||Type==TEXT("canaryAlert")||Type==TEXT("mineSpiritFavor")||Type==TEXT("eternalTorchGrace")||Type==TEXT("karstSpringVitality")||Type==TEXT("karstSpringChill")||Type==TEXT("thornboundPenitentBlessing")||Type==TEXT("ghostRoseBlessing")||Type==TEXT("ghostRoseCurse")||Type==TEXT("clockworkNightmare")||Type==TEXT("harpSerenity")||Type==TEXT("hourglassCountdown")||Type==TEXT("phantomTeaGrace")||Type==TEXT("midnightTeaGuest"))
 {const int32 Seconds=FMath::CeilToInt(FMath::Max(0.f,Remaining));return FString::Printf(TEXT("%d:%02d"),Seconds/60,Seconds%60);}
 return Persistent?(DurationText.IsEmpty()?TEXT("持续"):DurationText):Battles>=0?FString::Printf(TEXT("%d场"),Battles):FString::Printf(TEXT("%ds"),FMath::CeilToInt(FMath::Max(0.f,Remaining)));
}
FStatusEffectView UStatusEffectsComponent::Definition(FName Type)
{
 static TMap<FName,FStatusEffectView> Catalog;
 if(Catalog.IsEmpty())
 {
  FString Text;TSharedPtr<FJsonObject> Json;
  if(FFileHelper::LoadFileToString(Text,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/status_effects.json")))&&FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Json))
   for(const auto& Value:Json->GetArrayField(TEXT("effects"))){const auto O=Value->AsObject();FStatusEffectView V;V.Type=FName(O->GetStringField(TEXT("type")));V.Icon=O->GetStringField(TEXT("icon"));V.Name=O->GetStringField(TEXT("name"));V.Description=O->GetStringField(TEXT("description"));V.Kind=FName(O->GetStringField(TEXT("kind")));V.Group=FName(O->GetStringField(TEXT("group")));V.Color=FLinearColor::FromSRGBColor(FColor::FromHex(O->GetStringField(TEXT("color"))));Catalog.Add(V.Type,V);}
 }
 if(const auto* Found=Catalog.Find(Type))return *Found;FStatusEffectView V;V.Type=Type;V.Name=Type.ToString();V.Icon=TEXT("?");return V;
}
void UStatusEffectsComponent::AllDefinitions(TArray<FStatusEffectView>& Out)
{
 // 全量目录（单一事实源）：与 Definition 相同的解析口径，进程内只读一次文件，
 // 按显示名稳定排序，供图鉴状态栏列表使用；HUD 不消费本接口。
 static TArray<FStatusEffectView> Sorted;
 if(Sorted.IsEmpty())
 {
  FString Text;TSharedPtr<FJsonObject> Json;
  if(FFileHelper::LoadFileToString(Text,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/status_effects.json")))&&FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Json))
   for(const auto& Value:Json->GetArrayField(TEXT("effects"))){const auto O=Value->AsObject();FStatusEffectView V;V.Type=FName(O->GetStringField(TEXT("type")));V.Icon=O->GetStringField(TEXT("icon"));V.Name=O->GetStringField(TEXT("name"));V.Description=O->GetStringField(TEXT("description"));V.Kind=FName(O->GetStringField(TEXT("kind")));V.Group=FName(O->GetStringField(TEXT("group")));V.Color=FLinearColor::FromSRGBColor(FColor::FromHex(O->GetStringField(TEXT("color"))));Sorted.Add(V);}
  Sorted.Sort([](const FStatusEffectView& A,const FStatusEffectView& B){return A.Name<B.Name;});
 }
 Out=Sorted;
}
bool UStatusEffectsComponent::HasType(FName Type)
{if(Type.IsNone())return false;const FStatusEffectView V=Definition(Type);return !(V.Icon==TEXT("?")&&V.Type==Type&&V.Description.IsEmpty());}
UStatusEffectsComponent* UStatusEffectsComponent::GetOrCreate(AActor* Owner)
{
 if(!Owner)return nullptr;
 if(auto* Existing=Owner->FindComponentByClass<UStatusEffectsComponent>())return Existing;
 auto* Display=NewObject<UStatusEffectsComponent>(Owner);
 Owner->AddInstanceComponent(Display);
 Display->RegisterComponent();
 UFPSStatusReplicationComponent::BindWorldTargetEffects(*Display);
 return Display;
}
void UStatusEffectsComponent::Notify(AActor* Owner){if(auto* C=GetOrCreate(Owner))C->OnChanged.Broadcast();}
TArray<FStatusEffectView> UStatusEffectsComponent::Snapshot() const
{
 TArray<FStatusEffectView> Result;if(auto* H=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>())if(H->IsDead())return Result;
 const auto* OwnerPawn=Cast<APawn>(GetOwner());
 const bool LocalLeap=OwnerPawn&&(OwnerPawn->HasAuthority()||OwnerPawn->IsLocallyControlled());
 if(LocalLeap)if(const auto* Tool=GetOwner()->FindComponentByClass<UProductionToolComponent>();Tool&&Tool->IsLeapControlImmune())
 {auto V=Definition(TEXT("leapControlImmune"));V.Persistent=true;V.DurationText=TEXT("腾空期间");Result.Add(V);}
 if(const auto* Sword=GetOwner()->FindComponentByClass<URuneSwordComponent>())
  if(const float Remaining=Sword->GaleSwiftRemaining();Remaining>0.f)
  {
   auto V=Definition(TEXT("galeSwiftness"));V.Duration=GaleWing::Duration;V.Remaining=Remaining;V.Stacks=1;Result.Add(V);
  }
 if(const auto* Pendant=GetOwner()->FindComponentByClass<UKukriRelentlessComponent>())
  for(int32 Hand=0;Hand<2;++Hand)
  {
   int32 Count=0;float Remaining=0.f,Duration=0.f;
   if(!Pendant->GetBuff(Hand!=0,Count,Remaining,Duration))continue;
   auto V=Definition(Hand?TEXT("kukriRelentlessOffhand"):TEXT("kukriRelentlessMain"));
   V.Name=Hand?TEXT("副手连锋"):TEXT("主手连锋");V.Icon=TEXT("锋");V.Kind=TEXT("buff");V.Group=TEXT("triggered");
   V.Stacks=Count;V.Remaining=Remaining;V.Duration=Duration;
   V.Color=Count==UKukriRelentlessComponent::MaximumStacks?FLinearColor(1.f,.70f,.20f):FLinearColor(.78f,.52f,.25f);
   V.Description=FString::Printf(TEXT("百折·连锋坠：当前%d/%d层，本刀下一次攻击伤害+%.0f%%、韧性伤害+%.0f%%。每次有效出手命中最多叠1层，新层从下一次出手生效。停手4秒后每0.5秒减1层；倒计时为下一次减层。双持分别计算，切换或拆卸清空。"),
    Count,UKukriRelentlessComponent::MaximumStacks,Count*UKukriRelentlessComponent::DamagePerStack*100.f,Count*UKukriRelentlessComponent::ToughnessPerStack*100.f);
   Result.Add(V);
  }
 if(const auto* Energy=GetOwner()->FindComponentByClass<UM4EnergyAcceleratorComponent>();Energy&&Energy->GetChargeStacks()>0)
 {
  const int32 Stacks=Energy->GetChargeStacks();
  const FString BonusText=M4EnergyAccelerator::FormatChargeBonusPercent(Stacks);
  const FString MaxBonusText=M4EnergyAccelerator::FormatChargeBonusPercent(M4EnergyAccelerator::MaxChargeStacks);
  const bool bMax=Stacks>=M4EnergyAccelerator::MaxChargeStacks;
  const bool bSemi=Energy->IsSemiAutoMode();
  auto V=Definition(M4EnergyAccelerator::ChargeStatusType);
  V.Stacks=Stacks;
  V.Persistent=true;
  V.DurationText=bSemi?TEXT("半自动待发"):TEXT("持续");
  if(bMax)
  {
   V.Name=TEXT("聚能·满载");
   V.Color=FLinearColor::FromSRGBColor(FColor(126,240,255));
  }
  V.Description=FString::Printf(
   TEXT("能量加速系统专属增益：当前 %d/%d 层，V 键半自动长按 1.5 秒蓄力全弹齐射伤害 +%s%%（基础全弹伤害之和×40%%，暴击伤害+50%%，每层+1.5%%，满层+%s%%）。%s全自动模式命中目标获得 1 层，层数与蓄力进度越高枪身电浆核心、三环电弧与弹匣光效越强；半自动齐射命中目标、切换武器或死亡清空（齐射未命中目标时保留 50%% 聚能层数）。"),
   Stacks,M4EnergyAccelerator::MaxChargeStacks,*BonusText,*MaxBonusText,
   bSemi
    ? TEXT("当前已切至【蓄力齐射】待发态，长按左键蓄力 1.5 秒将消耗整匣子弹并爆发释放全部聚能加成。")
    : TEXT("持续时间无限；按 V 键切换为半自动模式并长按左键蓄力 1.5 秒即可一次性消耗整匣并爆发释放全部聚能增伤。"));
  Result.Add(MoveTemp(V));
 }
 if(const auto* SilentHunter=GetOwner()->FindComponentByClass<UHK416SilentHunterPulseComponent>())
 {
  if(const float StealthRem=SilentHunter->StealthRemainingSeconds(); StealthRem>0.f)
  {
   auto V=Definition(HK416SilentHunter::StatusHunterStealth);
   V.Duration=HK416SilentHunter::HunterStealthDuration;
   V.Remaining=StealthRem;
   V.Stacks=-1;
   Result.Add(MoveTemp(V));
  }
  if(const float EmergeRem=SilentHunter->EmergenceRemainingSeconds(); EmergeRem>0.f)
  {
   auto V=Definition(HK416SilentHunter::StatusHunterEmergence);
   V.Duration=HK416SilentHunter::EmergenceDuration;
   V.Remaining=EmergeRem;
   V.Stacks=-1;
   Result.Add(MoveTemp(V));
  }
 }
 if(const auto* Vent=GetOwner()->FindComponentByClass<UQBZ191VentComponent>())
 {
  float Remaining=0.f;
  if(const int32 Count=Vent->GetBuff(Remaining);Count>0)
  {
   auto V=Definition(TEXT("qbz191ArgentOverload"));
   V.Stacks=Count;
   V.Duration=UQBZ191VentComponent::SecondsPerStack;
   V.Remaining=Remaining;
   V.Description=FString::Printf(TEXT("鳞甲过载 %d/5 层。当前额外射速+%d%%、物理攻击力+%d%%。击杀刷新 30 秒倒计时，到期减少 1 层。"),Count,Count*5,Count*5);
   Result.Add(MoveTemp(V));
  }
 }
 if(const auto* SpiralHeat=GetOwner()->FindComponentByClass<UQBZ191HeatComponent>())
 {
  if(const float QuenchRem=SpiralHeat->QuenchRemainingSeconds(); QuenchRem>0.f)
  {
   auto V=Definition(UQBZ191HeatComponent::StatusQuench);
   V.Duration=UQBZ191HeatComponent::QuenchDuration;
   V.Remaining=QuenchRem;
   V.Stacks=-1;
   Result.Add(MoveTemp(V));
  }
  if(const float LockRem=SpiralHeat->ForcedLockRemainingSeconds(); LockRem>0.f)
  {
   auto V=Definition(UQBZ191HeatComponent::StatusHeatLock);
   V.Duration=UQBZ191HeatComponent::ForcedLockSeconds;
   V.Remaining=LockRem;
   V.Stacks=-1;
   Result.Add(MoveTemp(V));
  }
 }
 if(const auto* FireLance=GetOwner()->FindComponentByClass<UAKMFireLanceKineticComponent>())
 {
  if(const float CritRem=FireLance->CriticalRemainingSeconds(); CritRem>0.f && FireLance->LiveCriticalShots()>0)
  {
   auto V=Definition(UAKMFireLanceKineticComponent::StatusCriticalLance);
   V.Duration=UAKMFireLanceKineticComponent::MountedCriticalWindow;
   V.Remaining=CritRem;
   V.Stacks=FireLance->LiveCriticalShots();
   Result.Add(MoveTemp(V));
  }
  if(const float DragonRem=FireLance->DragonSurgeRemainingSeconds(); DragonRem>0.f)
  {
   auto V=Definition(UAKMFireLanceKineticComponent::StatusDragonSurge);
   V.Duration=UAKMFireLanceKineticComponent::MountedDragonDuration;
   V.Remaining=DragonRem;
   V.Stacks=-1;
   Result.Add(MoveTemp(V));
  }
 }
 if(const auto* HeavyHyd=GetOwner()->FindComponentByClass<UHK416HeavyHydraulicComponent>())
 {
  if(const int32 Stacks=HeavyHyd->StabilizeStacks(); Stacks>0)
  {
   auto V=Definition(HK416HeavyHydraulic::StatusStabilize);
   V.Stacks=Stacks;
   V.Duration=HK416HeavyHydraulic::StabilizeDecaySeconds;
   V.Remaining=HeavyHyd->StabilizeDecayRemainingSeconds();
   const int32 RecoilPct=FMath::RoundToInt(Stacks*HK416HeavyHydraulic::RecoilReductionPerStack*100.f);
   const int32 PenPct=FMath::RoundToInt(Stacks*HK416HeavyHydraulic::ArmorPenPerStack*100.f);
   V.Description=FString::Printf(
    TEXT("液压重锤重工系统核心被动：当前 %d/%d 层，后坐力 -%d%%、护甲穿透 +%d%%。每连续发射 %d 发叠加 1 层，停火 %.0f 秒逐层衰减。%s"),
    Stacks,HK416HeavyHydraulic::MaxStabilizeStacks,RecoilPct,PenPct,
    HK416HeavyHydraulic::ShotsPerStack,HK416HeavyHydraulic::StabilizeDecaySeconds,
    HeavyHyd->IsStabilizeFrozen()?TEXT("【重穿模式激活中：当前层数持续时间已锁定不衰减】"):TEXT(""));
   Result.Add(MoveTemp(V));
  }
  if(const float PierceRem=HeavyHyd->HeavyPierceRemainingSeconds(); PierceRem>0.f)
  {
   auto V=Definition(HK416HeavyHydraulic::StatusHeavyPierce);
   V.Duration=HK416HeavyHydraulic::HeavyPierceDuration;
   V.Remaining=PierceRem;
   V.Stacks=-1;
   Result.Add(MoveTemp(V));
  }
 }
 if(const auto* Dawn=GetOwner()->FindComponentByClass<UM16DawnVerdictComponent>())
 {
  const int32 Stacks=Dawn->GetStacks();
  const float DecayRem=Dawn->StackDecayRemainingSeconds();
  const float WaveCdRem=Dawn->WaveCooldownRemainingSeconds();
  if(Dawn->IsEquipped() && Stacks>0 && DecayRem>0.f)
  {
   auto V=Definition(M16DawnVerdict::StatusSacredCadence);
   V.Stacks=Stacks;
   V.Duration=M16DawnVerdict::StackDecaySeconds;
   V.Remaining=DecayRem;
   const bool bReady=Dawn->IsWaveReady();
   if(bReady)
   {
    V.Name=TEXT("圣律·圣辉就绪");
    V.Color=FLinearColor::FromSRGBColor(FColor(255,214,82));
   }
   V.Description=FString::Printf(
    TEXT("M16A2「晨曦裁决 · 圣契枪身系统」专属增益：当前 %d/%d 层（暴击伤害 +%d%%、三连发组间间隔 -%d%%）。每层独立持续 %.0f 秒，到期仅减少 1 层并重新计次。%s"),
    Stacks,M16DawnVerdict::MaxCadenceStacks,
    FMath::RoundToInt(Dawn->GetCritDamageBonus()*100.f),
    FMath::RoundToInt((1.f-Dawn->GetBurstDelayMultiplier())*100.f),
    M16DawnVerdict::StackDecaySeconds,
    bReady
     ? TEXT("【圣辉已就绪 · 散热孔耀眼金光】下一轮完整三连发命中将在目标处引爆 3.5 m 圣辉净化波（智力为主、精神为辅魔法伤害，并以伤害值的 25% 治疗 3.5 m 内所有友方单位，零耗蓝，10 秒冷却）。")
     : (WaveCdRem>0.01f
      ? TEXT("圣辉净化波冷却中（散热孔光线暗淡），冷却结束后满 5 层即可再次引爆。")
      : TEXT("继续打出完整三连发命中叠加至 5 层，下一轮完整三连发命中即可引爆 3.5 m 圣辉净化波。")));
   Result.Add(MoveTemp(V));
  }
  if(WaveCdRem>0.01f)
  {
   auto V=Definition(M16DawnVerdict::StatusSacredCadenceCooldown);
   V.Duration=M16DawnVerdict::WaveCooldownSeconds;
   V.Remaining=WaveCdRem;
   V.Stacks=-1;
   Result.Add(MoveTemp(V));
  }
 }
 if(const auto* Cadence=GetOwner()->FindComponentByClass<UBowCadenceComponent>();Cadence&&Cadence->Charges()>0)
 {
  auto V=Definition(CadenceString::Status);V.Stacks=Cadence->Charges();
  V.Duration=CadenceString::StackSeconds;V.Remaining=Cadence->Remaining();
  V.Description=FString::Printf(TEXT("节拍放箭叠层并刷新%.0f秒，最多5层。当前律动拉弓速度+%d%%（满层+100%%）。满层成功射箭即触发节拍并刷新持续时间。未满层非节拍放箭、超时或切换武器清空。"),CadenceString::StackSeconds,FMath::RoundToInt(Cadence->SpeedBonus()*100.f));
  if(V.Stacks==CadenceString::MaximumStacks){V.Name=TEXT("律动·合拍");V.Color=FLinearColor(.95f,.79f,.43f);V.Description+=TEXT(" 满层：腰射扩散−50%、物理伤害+20%。");}
  Result.Add(V);
 }
 if(const auto* Capture=GetOwner()->FindComponentByClass<UBoundCongregateCaptureComponent>();Capture&&Capture->IsHeld())
 {
  auto V=Definition(TEXT("tentacleEntangled"));V.Persistent=true;V.DurationText=TEXT("挣脱或拖至近身解除");
  V.Description+=FString::Printf(TEXT(" 触手生命：%.0f / %.0f。"),Capture->GetTentacleHealth(),Capture->GetTentacleMaxHealth());
  Result.Add(V);
 }
 if(const auto* Guard=GetOwner()->FindComponentByClass<UPanChiGuardComponent>();Guard&&Guard->IsActive())
 {
  if(Guard->Charges()>0){auto V=Definition(TEXT("panchiCharge"));V.Stacks=Guard->Charges();V.Duration=Guard->Duration();V.Remaining=Guard->Remaining();Result.Add(V);}
  if(Guard->CooldownRemaining()>0.f){auto V=Definition(TEXT("panchiCooldown"));V.Duration=Guard->CooldownDuration();V.Remaining=Guard->CooldownRemaining();Result.Add(V);}
 }
 if(const auto* Rune=GetOwner()->FindComponentByClass<UZhenmoRuneComponent>();Rune&&Rune->Remaining()>0.f)
 {auto V=Definition(TEXT("zhenmoField"));V.Duration=Rune->Duration();V.Remaining=Rune->Remaining();V.Stacks=1;Result.Add(V);}
 if(const auto* Rune=GetOwner()->FindComponentByClass<UJingangRuneComponent>();Rune&&Rune->State()!=EJingangState::None)
 {
  const auto S=Rune->State();auto V=Definition(S==EJingangState::High?TEXT("jingangHigh"):S==EJingangState::Middle?TEXT("jingangMiddle"):TEXT("jingangLow"));
  V.Persistent=true;V.DurationText=TEXT("随生命值切换 · 换武器解除");Result.Add(V);
  if(Rune->LeechRemaining()>0.f){auto L=Definition(TEXT("jingangLeech"));L.Duration=Rune->LeechDuration();L.Remaining=Rune->LeechRemaining();Result.Add(L);}
 }
 if(const auto* Guard=GetOwner()->FindComponentByClass<UTangDaoGuardComponent>())
 {
  if(const float Remaining=Guard->DragonRemaining();Remaining>0.f)
  {auto V=Definition(TEXT("tangDragonMight"));V.Duration=Guard->DragonDuration();V.Remaining=Remaining;V.Stacks=1;Result.Add(V);}
  if(const float Remaining=Guard->PhoenixRemaining();Remaining>0.f)
  {auto V=Definition(TEXT("tangPhoenixDance"));V.Duration=Guard->PhoenixDuration();V.Remaining=Remaining;V.Stacks=Guard->PhoenixHitsRemaining();V.Description+=FString::Printf(TEXT(" 剩余回血次数：%d。"),V.Stacks);Result.Add(V);}
 }
 if(const auto* Survival=GetOwner()->FindComponentByClass<UFPSSurvivalComponent>())
 {
  const auto State=Survival->GetState();
  if(State.FountainBlessingSeconds>0.f)
  {auto V=Definition(TEXT("fountainBlessing"));V.Duration=FFPSSurvivalState::FountainBlessingDuration;V.Remaining=State.FountainBlessingSeconds;Result.Add(V);}
  if(State.SausageRecoverySeconds>0.f)
  {auto V=Definition(TEXT("sausageRecovery"));V.Duration=FFPSSurvivalState::SausageRecoveryDuration;V.Remaining=State.SausageRecoverySeconds;Result.Add(V);}
  if(State.LargeLambMealSeconds>0.f)
  {auto V=Definition(TEXT("largeLambMeal"));V.Duration=FFPSSurvivalState::LargeLambMealDuration;V.Remaining=State.LargeLambMealSeconds;Result.Add(V);}
  for(const auto& Dish:State.ActiveDishBuffs)
  {
   if(Dish.RemainingSeconds<=0.f)continue;
   auto V=Definition(TEXT("largeLambMeal"));
   V.Type=Dish.BuffId;
   const TCHAR* QTag=Dish.QualityTier>=2?TEXT("珍馐"):Dish.QualityTier==1?TEXT("精制"):TEXT("普通");
   const FString StatName=UColdSteelCookingSystem::StatEffectDisplayName(Dish.StatKey);
   const FString EffectText=UColdSteelCookingSystem::FormatBuffEffectText(Dish.StatKey,Dish.Magnitude);
   FString DishPrefix;
   int32 DotPos=INDEX_NONE;
   if(Dish.DisplayName.FindChar(TEXT('·'),DotPos))
   {
    DishPrefix=Dish.DisplayName.Left(DotPos).TrimStartAndEnd();
   }
   V.Name=DishPrefix.IsEmpty()
    ? FString::Printf(TEXT("%s（%s）"),*StatName,QTag)
    : FString::Printf(TEXT("%s · %s（%s）"),*DishPrefix,*StatName,QTag);
   V.Description=FString::Printf(TEXT("厨台菜肴增益（独立共存）：%s"),*EffectText);
   V.Duration=Dish.DurationSeconds;
   V.Remaining=Dish.RemainingSeconds;
   Result.Add(V);
  }
  if(State.IsSanityDepleted())
  {auto V=Definition(TEXT("sanityCollapse"));V.Persistent=true;V.DurationText=TEXT("恢复 SAN 后解除");Result.Add(V);}
 }
 if(const auto* Pawn=Cast<APawn>(GetOwner());Pawn&&Pawn->IsPlayerControlled())
  if(const auto* Run=UDungeonRunSubsystem::Get(GetWorld());Run&&!Run->ActiveShrineBlessing(Pawn).IsNone())
  {auto V=Definition(Run->ActiveShrineBlessing(Pawn));V.Persistent=true;V.DurationText=Run->ShrineLifetimeText();V.Description.ReplaceInline(TEXT("本次地牢"),*Run->ShrineLifetimeText());Result.Add(V);}
 if(auto* P=GetOwner()->FindComponentByClass<UMaggotPoisonComponent>())if(P->Stacks>0){auto V=Definition(TEXT("poison"));V.Stacks=P->Stacks;V.Duration=P->GetDecayDuration();V.Remaining=P->GetDecayRemaining();V.Description+=FString::Printf(TEXT(" 每 %.2g 秒消退 1 层；倒计时为下一次减层时间。"),P->GetDecayDuration());Result.Add(V);}
 if(auto* F=GetOwner()->FindComponentByClass<UHandBrainFearComponent>())if(F->Stacks>0){auto V=Definition(TEXT("fear"));V.Stacks=F->Stacks;V.Duration=F->GetDurationSeconds();V.Remaining=F->GetRemainingSeconds();Result.Add(V);}
 if(const auto* Infection=GetOwner()->FindComponentByClass<UProgressiveInfectionComponent>();Infection&&Infection->GetState().bActive)
 {
  const auto& State=Infection->GetState();const auto Stage=State.Stage();auto V=Definition(TEXT("infection"));
  const TCHAR* StageName=Stage==EInfectionStage::Early?TEXT("初期"):Stage==EInfectionStage::Middle?TEXT("中期"):TEXT("后期");
  V.Name=FString::Printf(TEXT("感染·%s"),StageName);V.Persistent=true;
  const float Middle=FMath::Max(1.f,State.Tuning.MiddleAtSeconds),Late=FMath::Max(Middle+1.f,State.Tuning.LateAtSeconds);
  const float Next=Stage==EInfectionStage::Early?Middle:Late;
  V.DurationText=Stage==EInfectionStage::Late?TEXT("持续至治愈"):FString::Printf(TEXT("%ds恶化"),FMath::CeilToInt(FMath::Max(0.f,Next-State.ElapsedSeconds)));
  V.Description=FString::Printf(TEXT("%s：每秒损失当前最大生命值的 %.2f%%，六维属性降低 %.0f%%。重复感染不叠加、不重置恶化时间；净化可治愈。"),StageName,State.HealthLossRatio()*100.f,(1.f-State.AttributeMultiplier())*100.f);
  Result.Add(V);
 }
 const double Now=GetWorld()->GetTimeSeconds();
 if(const auto* Status=GetOwner()->FindComponentByClass<UCombatStatusFormula>();Status&&Status->ComposureCount()>0)
 {auto V=Definition(TEXT("composure"));V.Stacks=Status->ComposureCount();V.Duration=Status->ComposureDuration();V.Remaining=Status->ComposureRemaining();
  V.Description+=FString::Printf(TEXT(" 当前武器稳定性 +%.0f%%、后坐力 −%.0f%%。"),Status->ComposureStabilityBonus()*100.f,(1.f-Status->ComposureRecoilMultiplier())*100.f);Result.Add(V);}
 if(const auto* Status=GetOwner()->FindComponentByClass<UCombatStatusFormula>();Status&&Status->WagerCount()>0)
 {auto V=Definition(TEXT("wager"));V.Stacks=Status->WagerCount();V.Duration=Status->WagerDuration();V.Remaining=Status->WagerRemaining();
  V.Description+=FString::Printf(TEXT(" 当前暴击伤害倍率 +%.1f，仅用于带「大盲注」的手枪。"),Status->WagerCriticalBonus());Result.Add(V);}
 if(const auto* Status=GetOwner()->FindComponentByClass<UCombatStatusFormula>();Status&&Status->BerserkCount()>0)
 {auto V=Definition(TEXT("berserk"));V.Stacks=Status->BerserkCount();V.Duration=Status->BerserkDuration();V.Remaining=Status->BerserkRemaining();
  V.Description+=FString::Printf(TEXT(" 当前攻击速度 +%.0f%%；倒计时为下一次减层时间。"),(Status->BerserkAttackSpeed()-1.f)*100.f);Result.Add(V);}
 const auto* CombatStatus=GetOwner()->FindComponentByClass<UCombatStatusFormula>();
 const auto* Mark=GetOwner()->FindComponentByClass<UIlluminationMarkComponent>();
 if(const float Seconds=Mark?Mark->CalibrationRemaining():0.f;Seconds>0.f)
 {
  auto Tile=Definition(TEXT("vectorCalibration"));
  Tile.Duration=10.f;Tile.Remaining=Seconds;Tile.Stacks=1;
  Result.Add(MoveTemp(Tile));
 }
 if(Mark && Mark->SearchlightPercent()>0)
 {
  auto V=Definition(TEXT("marked"));
  V.Persistent=true;
  V.DurationText=TEXT("光照中");
  V.Description=FString::Printf(TEXT("探照灯照明期间受到的伤害+%d%%，离开光照后解除。重复标记只取最高值。"),int32(Mark->SearchlightPercent()));
  Result.Add(MoveTemp(V));
 }
 for(const auto& R:Records)
 {
  auto V=R.View;
  // The owner uses its actual airborne interval, not a late display replica.
  if(LocalLeap&&V.Type==TEXT("leapControlImmune"))continue;
  if(!V.Persistent&&V.Battles<0)V.Remaining=FMath::Max(0.f,float(R.End-Now));
  if(V.Type==TEXT("chill")&&CombatStatus)
  {
   V.Stacks=CombatStatus->ChillCount();V.Remaining=CombatStatus->ChillRemaining();
   if(V.Stacks<=0)continue;
   V.Description=FString::Printf(TEXT("每层移动速度−%.0f%%。当前%d层：移动速度−%.0f%%。达到%d层触发冻结并消耗%d层；冻结期间不再叠加寒冷，寒冷到期清空余层。"),
    CombatChill::SlowPerStack*100.f,V.Stacks,(1.f-CombatStatus->ChillMovementMultiplier())*100.f,CombatChill::FreezeThreshold,CombatChill::FreezeCost);
  }
  else if(V.Type==TEXT("weakness")&&CombatStatus)
  {
   V.Stacks=CombatStatus->WeaknessCount();V.Remaining=CombatStatus->WeaknessRemaining();
   if(V.Stacks<=0)continue;
   V.Description+=FString::Printf(TEXT(" 当前%d层：输出−%d%%。"),V.Stacks,V.Stacks*10);
  }
  else if(V.Type==TEXT("criticalVulnerability")&&CombatStatus)
  {
   V.Stacks=CombatStatus->CriticalVulnerabilityCount();V.Remaining=CombatStatus->CriticalVulnerabilityRemaining();
   if(V.Stacks<=0)continue;
   V.Description+=FString::Printf(TEXT(" 当前%d层：被暴击率+%d%%。"),V.Stacks,V.Stacks*5);
  }
  else if(V.Type==TEXT("ghostArmorCorrosion")&&CombatStatus)
  {
   V.Stacks=CombatStatus->ArmorCorrosionCount();V.Remaining=CombatStatus->ArmorCorrosionRemaining();
   if(V.Stacks<=0)continue;
   V.Description+=FString::Printf(TEXT(" 当前%d层：物理护甲-%d%%。"),V.Stacks,V.Stacks*5);
  }
  else if(V.Type==TEXT("frozen")&&CombatStatus)V.Remaining=CombatStatus->FrozenRemaining();
  if(!V.Persistent&&V.Battles<0&&V.Remaining<=0.f)continue;
  if(V.Battles==0)continue;
  // Ammo and timed enchantment poison decay independently. Show both counters
  // on one tile, using the next actual decay rather than hiding the second source.
  if(auto* Existing=Result.FindByPredicate([&](const auto& E){return E.Type==V.Type;}))
  {
   if(V.Type==TEXT("poison") && Existing->Stacks>0 && V.Stacks>0)
   {
    Existing->Stacks=PoisonStackMath::Add(Existing->Stacks,V.Stacks);
    if(V.Remaining<Existing->Remaining)
    {
     Existing->Remaining=V.Remaining;
     Existing->Duration=V.Duration;
    }
    Existing->Description=Definition(V.Type).Description+TEXT(" 不同来源的中毒独立消退，倒计时显示下次减层时间。");
   }
  }
  else Result.Add(V);
 }
 return Result;
}
void UStatusEffectsComponent::SetTimed(FName Type,float Seconds,int32 Stacks)
{SetTimedDisplay(Type,Seconds,Stacks,FString(),FString(),FString());}
void UStatusEffectsComponent::SetTimedDisplay(FName Type,float Seconds,int32 Stacks,const FString& Name,const FString& Icon,const FString& ColorHex)
{
 if(Seconds<=0){Remove(Type);return;}const double Now=GetWorld()->GetTimeSeconds();FRecord* R=Records.FindByPredicate([&](const auto& E){return E.View.Type==Type;});if(!R){Records.AddDefaulted();R=&Records.Last();R->View=Definition(Type);}
 const bool WasTimed=!R->View.Persistent&&R->View.Battles<0;R->End=WasTimed?FMath::Max(R->End,Now+Seconds):Now+Seconds;R->View.Duration=WasTimed?FMath::Max(R->View.Duration,Seconds):Seconds;R->View.Persistent=false;R->View.Battles=-1;R->View.Stacks=Stacks;
 if(!Name.IsEmpty())R->View.Name=Name;if(!Icon.IsEmpty())R->View.Icon=Icon;if(!ColorHex.IsEmpty())R->View.Color=FLinearColor::FromSRGBColor(FColor::FromHex(ColorHex));
 OnChanged.Broadcast();
}
void UStatusEffectsComponent::SetPersistent(FName Type,const FString& Text,int32 Stacks)
{Records.RemoveAll([&](const auto& R){return R.View.Type==Type;});FRecord R;R.View=Definition(Type);R.View.Persistent=true;R.View.DurationText=Text;R.View.Stacks=Stacks;Records.Add(R);OnChanged.Broadcast();}
void UStatusEffectsComponent::SetBattles(FName Type,int32 Battles,int32 Stacks)
{Records.RemoveAll([&](const auto& R){return R.View.Type==Type;});if(Battles>0){FRecord R;R.View=Definition(Type);R.View.Battles=Battles;R.View.Stacks=Stacks;Records.Add(R);}OnChanged.Broadcast();}
void UStatusEffectsComponent::Remove(FName Type){Records.RemoveAll([&](const auto& R){return R.View.Type==Type;});OnChanged.Broadcast();}
void UStatusEffectsComponent::Clear(){Records.Empty();OnChanged.Broadcast();}
