#include "ColdSteelEnchantmentCombat.h"
#include "../Combat/PoisonStackMath.h"
#include "../UI/StatusEffectsComponent.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../FPSGAMECharacter.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "TimerManager.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/MonsterTraits.h"
#include "../Monsters/BoundCongregate.h"
#include "GunsmithSystem.h"

DealerPoker::FShot ColdSteelCombat::Dealer(const UColdSteelEnhancementSystem* Enhancement,const FColdSteelItem* Item)
{
    DealerPoker::FShot R;
    if(!Enhancement||!Item||ColdSteelInventory::Text(*Item,TEXT("weaponType"))!=TEXT("pistol")
        ||ColdSteelInventory::Text(*Item,TEXT("weaponTypeTag"))!=TEXT("左轮手枪")
        ||Enhancement->Effect(*Item,TEXT("dealerPoker"))<=0.)return R;
    const TCHAR* Keys[]={TEXT("dealerHighCard"),TEXT("dealerPair"),TEXT("dealerTwoPair"),TEXT("dealerThree"),
        TEXT("dealerStraight"),TEXT("dealerFlush"),TEXT("dealerFullHouse"),TEXT("dealerFour"),TEXT("dealerStraightFlush")};
    R.Enabled=true;
    for(int32 I=0;I<9;++I){R.Multipliers[I]=Enhancement->Effect(*Item,Keys[I],R.Multipliers[I]);R.Enabled&=R.Multipliers[I]>0.f;}
    return R;
}

ColdSteelCombat::FComposure ColdSteelCombat::Calm(const UColdSteelEnhancementSystem* Enhancement,const FColdSteelItem* Item)
{
    FComposure R;
    if(!Enhancement||!Item||Enhancement->Effect(*Item,TEXT("calmFirearm"))<=0.)return R;
    const auto* G=Enhancement->GetGameInstance()->GetSubsystem<UGunsmithSystem>();
    if(!G||!G->Weapon(Item->Definition)||G->IsMelee(Item->Definition)||G->IsTool(Item->Definition)
        ||G->IsShield(Item->Definition)||G->IsStaff(Item->Definition)||G->IsBow(Item->Definition))return R;
    R.StabilityPerStack=Enhancement->Effect(*Item,TEXT("composureStabilityPerStack"));
    R.RecoilReductionPerStack=Enhancement->Effect(*Item,TEXT("composureRecoilReductionPerStack"));
    R.Seconds=Enhancement->Effect(*Item,TEXT("composureSeconds"));
    R.MaxStacks=int32(Enhancement->Effect(*Item,TEXT("composureMaxStacks")));
    R.Enabled=R.StabilityPerStack>0.f&&R.RecoilReductionPerStack>0.f&&R.Seconds>0.f&&R.MaxStacks>0;
    return R;
}
FWeaponHandling ColdSteelCombat::ComposureHandling(AActor* Shooter,const FWeaponHandling& Base)
{
    const auto* Status=Shooter?Shooter->FindComponentByClass<UCombatStatusFormula>():nullptr;
    if(!Status)return Base;
    auto Result=Base.WithStabilityMultiplier(1.f+Status->ComposureStabilityBonus());
    const float Recoil=Status->ComposureRecoilMultiplier();
    Result.MultiplyRecoil(Recoil);
    return Result;
}
float ColdSteelCombat::ComposureRecoilMultiplier(AActor* Shooter)
{
    const auto* Status=Shooter?Shooter->FindComponentByClass<UCombatStatusFormula>():nullptr;
    return Status?Status->ComposureRecoilMultiplier():1.f;
}

ColdSteelCombat::FBigBlind ColdSteelCombat::BigBlind(const UColdSteelEnhancementSystem* Enhancement,const FColdSteelItem* Item)
{
    FBigBlind R;
    if(!Enhancement||!Item||ColdSteelInventory::Text(*Item,TEXT("weaponType"))!=TEXT("pistol")
        ||Enhancement->Effect(*Item,TEXT("bigBlind"))<=0.)return R;
    R.CriticalBonusPerStack=Enhancement->Effect(*Item,TEXT("wagerCriticalBonusPerStack"));
    R.Seconds=Enhancement->Effect(*Item,TEXT("wagerSeconds"));
    R.MaxStacks=int32(Enhancement->Effect(*Item,TEXT("wagerMaxStacks")));
    R.Enabled=R.CriticalBonusPerStack>0.f&&R.Seconds>0.f&&R.MaxStacks>0;
    return R;
}
FColdSteelShotEffects ColdSteelCombat::ItemEffects(const UColdSteelStatusModel* Catalog,
    const UColdSteelEnhancementSystem* Enhancement,const FColdSteelItem& Item)
{
    FColdSteelShotEffects Effects;
    if(Enhancement)
    {
        Effects.Piercing=FMath::Clamp(int32(Enhancement->Effect(Item,TEXT("piercingBonus"))),0,8);
        if(Enhancement->Effect(Item,TEXT("poisonOnHit")))
            Effects.Poison=FMath::Max(1,int32(Enhancement->Effect(Item,TEXT("poisonStacks"),1)));
    }
    if(Catalog)if(const auto* Ammo=Catalog->AmmoType(Catalog->AmmoDefinitionFor(Item)))
        Effects.Piercing+=Ammo->TargetPenetration;
    return Effects;
}

FColdSteelShotEffects ColdSteelCombat::Snapshot(AActor* Source,const FColdSteelItem* Item)
{
    FColdSteelShotEffects R;auto* Pawn=Cast<AFPSGAMECharacter>(Source);if(!Pawn||!Pawn->GetController()||!Pawn->IsPlayerControlled())return R;
    auto* P=Pawn->GetNetShadowProfile();
    if(!P)P=Pawn->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    auto* E=Pawn->GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>();
    if(P)if(const auto* I=Item?Item:P->Equipped())return ItemEffects(P,E,*I);
    return R;
}
FColdSteelTurboRamp ColdSteelCombat::TurboRamp(const UColdSteelEnhancementSystem* Enhancement,const FColdSteelItem* Item)
{
    FColdSteelTurboRamp R;if(!Enhancement||!Item)return R;
    const double Start=Enhancement->Effect(*Item,TEXT("turboRampStartMul"));
    const double Peak=Enhancement->Effect(*Item,TEXT("turboRampPeakMul"));
    const double Seconds=Enhancement->Effect(*Item,TEXT("turboRampSeconds"));
    // 三个数值同属一次附魔；缺一项就不成立，避免半套数据把射速改成未定义状态。
    if(Start<=0.||Peak<=0.||Seconds<=0.)return R;
    R.Enabled=true;R.StartMultiplier=Start;R.PeakMultiplier=Peak;R.Seconds=Seconds;return R;
}
double ColdSteelCombat::TurboIntervalMultiplier(const FColdSteelTurboRamp& Ramp,double HeldSeconds)
{
    if(!Ramp.Enabled)return 1.;
    const double Progress=FMath::Clamp(HeldSeconds/FMath::Max(.01,Ramp.Seconds),0.,1.);
    return Ramp.StartMultiplier+(Ramp.PeakMultiplier-Ramp.StartMultiplier)*Progress;
}
FColdSteelConvergence ColdSteelCombat::Convergence(const UColdSteelEnhancementSystem* Enhancement,const FColdSteelItem* Item)
{
    FColdSteelConvergence R;if(!Enhancement||!Item)return R;
    const double Scale=Enhancement->Effect(*Item,TEXT("convergenceDamageScale"));
    // 开关与倍率同属一次附魔；缺一项就不成立，避免半套数据把射击模式改成未定义状态。
    if(Enhancement->Effect(*Item,TEXT("convergenceShot"))<=0.||Scale<=0.)return R;
    R.Enabled=true;R.DamageScale=Scale;return R;
}
double ColdSteelCombat::ConvergenceShotScale(const FColdSteelConvergence& Convergence,int32 Rounds)
{
    if(!Convergence.Enabled)return 1.;
    return Convergence.DamageScale*FMath::Max(0,Rounds);
}
void ColdSteelCombat::OnHit(const FHitResult& Hit,AActor* Shooter,int32 Poison)
{
    if(!ABoundCongregate::IsTentaclePart(Hit))OnHit(Hit.GetActor(),Shooter,Poison);
}
void ColdSteelCombat::OnHit(AActor* Target,AActor* Shooter,int32 Poison)
{
    // This also runs on a predicted shot. Only the firing authority may
    // create a suffix component, and the lethal round cannot poison a corpse.
    if(Poison<=0 || !IsValid(Shooter) || !Shooter->HasAuthority() || !IsValid(Target)
        || Target==Shooter || !Target->HasAuthority() || Target->IsActorBeingDestroyed()
        || !Cast<APawn>(Target) || Target->ActorHasTag(TEXT("Friendly"))
        || Target->ActorHasTag(TEXT("Companion")) || MonsterTraits::IsPoisonImmune(Target))return;
    if(const auto* Combat=Target->FindComponentByClass<UMonsterCombatComponent>();Combat&&Combat->IsDead())return;
    if(const auto* Health=Target->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return;
    auto* C=Target->FindComponentByClass<UColdSteelPoisonComponent>();if(!C){C=NewObject<UColdSteelPoisonComponent>(Target);Target->AddInstanceComponent(C);C->RegisterComponent();}C->AddStacks(Shooter,Poison);
}
void UColdSteelPoisonComponent::AddStacks(AActor* Source,int32 Amount)
{
    if(!GetOwner()->HasAuthority()||Amount<=0)return;
    if(const auto* Status=GetOwner()->FindComponentByClass<UCombatStatusFormula>();Status&&Status->IsImmune())return;
    if(MonsterTraits::IsPoisonImmune(GetOwner()))return;
    DecayTicks=FMath::Max(1,FMath::RoundToInt(5.f*UCombatStatusFormula::DebuffDurationMultiplier(GetOwner())));
    Stacks=PoisonStackMath::Add(Stacks,Amount);TicksLeft=DecayTicks;Shooter=Source;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("poison"),float(DecayTicks),Stacks);
    // A tower can be the next source after a player. Never retain the
    // controller of a different source when ownership changes.
    const auto* Pawn=Cast<APawn>(Source);
    Instigator=Pawn?Pawn->GetController():(IsValid(Source)?Source->GetInstigatorController():nullptr);
    if(!GetWorld()->GetTimerManager().IsTimerActive(Timer))GetWorld()->GetTimerManager().SetTimer(Timer,this,&ThisClass::Pulse,1.f,true);
}
void UColdSteelPoisonComponent::Pulse()
{
    if(!GetOwner()->HasAuthority()||Stacks<=0||TicksLeft<=0)return;
    auto* Combat=GetOwner()->FindComponentByClass<UMonsterCombatComponent>();
    const auto* Health=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();
    if((Combat&&Combat->IsDead())||(Health&&Health->IsDead())){ClearPoison();return;}
    // Direct poison does not trigger hit reactions.
    auto Deal=[&](){ return UGameplayStatics::ApplyDamage(GetOwner(),Stacks,Instigator.Get(),Shooter.Get(),UCombatDirectDamage::StaticClass()); };
    if(Combat)Combat->ApplyHitWithReactionScale(0.f,Deal);else Deal();
    if(!IsValid(GetOwner())||GetOwner()->IsActorBeingDestroyed())return;
    if((IsValid(Combat)&&Combat->IsDead())||(IsValid(Health)&&Health->IsDead())){ClearPoison();return;}
    // A damage threshold may cleanse this very pulse before ApplyDamage returns.
    if(Stacks<=0)return;
    if(--TicksLeft<=0)
    {
        --Stacks;TicksLeft=DecayTicks;
        if(Stacks<=0){GetWorld()->GetTimerManager().ClearTimer(Timer);UStatusEffectsComponent::GetOrCreate(GetOwner())->Remove(TEXT("poison"));}
        else UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("poison"),float(DecayTicks),Stacks);
    }
}
void UColdSteelPoisonComponent::EndPlay(const EEndPlayReason::Type R){if(GetWorld())GetWorld()->GetTimerManager().ClearTimer(Timer);Super::EndPlay(R);}

void UColdSteelPoisonComponent::ClearPoison()
{
    Stacks=TicksLeft=0;
    Shooter.Reset();Instigator.Reset();
    GetWorld()->GetTimerManager().ClearTimer(Timer);
    if(auto* Display=GetOwner()->FindComponentByClass<UStatusEffectsComponent>())Display->Remove(TEXT("poison"));
}
