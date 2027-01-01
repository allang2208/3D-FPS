#include "CombatFormulaRuntime.h"
#include "../Weapons/Bow/EclipseBowMark.h"
#include "../Weapons/StarMarrowComponent.h"
#include "../Skills/IlluminationMarkComponent.h"
#include "../Skills/MagicArrowRainDamage.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Weapons/JingangRuneComponent.h"
#include "CoreCombatFormula.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "CombatStatusFormula.h"
#include "ProgressiveInfectionComponent.h"
#include "../Monsters/InfectedDogMonster.h"
#include "../Monsters/NurseZombie.h"
#include "../Monsters/HandBrainMonster.h"
#include "../Monsters/FleshHandMonster.h"
#include "../Monsters/PoisonMaggotMonster.h"
#include "../Monsters/WolfMonster.h"
#include "../Monsters/MonsterCoreStats.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/LoadbearerPulseDamage.h"
#include "../Monsters/WitchProjectile.h"
#include "../Skills/FireballDamage.h"
#include "../Skills/IceSpikeDamage.h"
#include "../Skills/LightningDamage.h"
#include "../Skills/HolyLightDamage.h"
#include "../Skills/FireMagicDamage.h"
#include "../Skills/CorrosivePusDamage.h"
#include "../Weapons/RuneOrbBladeDamage.h"
#include "../Weapons/Throwables/XM108FragDamage.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "Engine/GameInstance.h"

thread_local const CombatFormulaRuntime::MagicHit* CombatFormulaRuntime::ActiveMagicHit=nullptr;
thread_local CombatFormulaRuntime::WeaponHit* CombatFormulaRuntime::ActiveWeaponHit=nullptr;
thread_local const double* CombatFormulaRuntime::ActivePhysicalPenetration=nullptr;
bool CombatFormulaRuntime::IsMagic(const UDamageType* Type)
{return Type&&(Type->IsA<UHandBrainMagicDamage>()||Type->IsA<UWitchMagicDamage>()||Type->IsA<ULoadbearerPulseDamage>()||Type->IsA<UFireballDamage>()||Type->IsA<UIceSpikeDamage>()||Type->IsA<UMagicArrowRainDamage>()||Type->IsA<ULightningDamage>()||Type->IsA<UHolyLightDamage>()||Type->IsA<UFireMagicDamage>()||Type->IsA<UCorrosivePusDamage>()||Type->IsA<URuneOrbBladeDamage>()||Type->IsA<UXM108FragMagicDamage>()||Type->IsA<UM440ThermiteMagicDamage>()||Type->IsA<UStatusMagicDamage>());}
bool CombatFormulaRuntime::IsFire(const UDamageType* Type)
{return Type&&(Type->IsA<UFireballDamage>()||Type->IsA<UFireMagicDamage>()||Type->IsA<UBurnStatusMagicDamage>()||Type->IsA<UM440ThermiteMagicDamage>());}
float CombatFormulaRuntime::MonsterDefense(const AActor* Target,bool Magic)
{
    // 2026-09-28 六维剔除：防御直接读常量表（旧狼系字段、大手/小手/手脑/巫婆魔防覆盖
    // 已烤入表值；感染减益在 Get 内整体缩放）。未注册目标（训练假人等）返回 0。
    FMonsterCoreStats S;
    return MonsterCoreStats::Get(Target,S)?(Magic?S.Mdef:S.Def):0.f;
}
float CombatFormulaRuntime::MonsterCriticalResistance(const AActor* Target)
{
    // Player targets use the character crit-resistance sheet, so the same
    // max(0, attacker crit - target crit resistance) rule applies in PvP.
    if(const APawn* Pawn=Cast<APawn>(Target);Pawn&&Pawn->IsPlayerControlled())
    {
        // On a listen/dedicated server a remote target's equipment lives in
        // its PlayerState shadow model, not in the host's local model.
        const UColdSteelStatusModel* Model=ColdSteelAuthority::ForPawn(Pawn);
        if(!Model&&Pawn->IsLocallyControlled())
            if(const auto* GI=Pawn->GetGameInstance())
                Model=GI->GetSubsystem<UColdSteelStatusModel>();
        if(Model)return Model->Derived(TEXT("critRes"));
    }
    // 2026-09-28 六维剔除：抗暴直接读常量表（狼系字段值已烤入，感染减益在 Get 内缩放）。
    FMonsterCoreStats S;
    return MonsterCoreStats::Get(Target,S)?S.CritRes:0.f;
}
float CombatFormulaRuntime::MitigateMonster(AActor* Target,float Damage,const UDamageType* Type,AActor* Source)
{
    const APawn* Attacker=Cast<APawn>(Source);
    if(!Attacker&&Source)Attacker=Source->GetInstigator();
    const auto* AttackerModel=Attacker&&Attacker->IsPlayerControlled()?ColdSteelAuthority::ForPawn(Attacker):nullptr;
    // Weapon receipts have already resolved critical damage in their own source snapshot.
    // Bare damage (including allied NPCs and periodic effects) has no such roll.
    const bool bGuaranteed=Damage>0.f && Source!=Target && UIlluminationMarkComponent::IsCalibrated(Target);
    const auto SourceBonus=[AttackerModel]()->double
    {
        return AttackerModel ? FMath::Max(0.,double(AttackerModel->CriticalStrikeEffect().CriticalDamageBonus)) : .5;
    };
    const auto Applied=[Target,bGuaranteed](double Amount)->float
    {
        if(bGuaranteed&&Amount>0.)UIlluminationMarkComponent::SustainCalibration(Target);
        return float(Amount);
    };
    if(ActiveWeaponHit&&ActiveWeaponHit->Target==Target&&ActiveWeaponHit->bDamageAlreadyMitigated)
    {
        ActiveWeaponHit->Mitigated=ActiveWeaponHit->Incoming;
        ActiveWeaponHit->bResolved=true;
        return Applied(ActiveWeaponHit->Mitigated.Total());
    }
    const double EclipseMultiplier = UEclipseBowMark::DamageMultiplier(Target);
    const bool Charged=Source!=Target&&UStarMarrowComponent::ChargesDamage(Source);
    if(Type&&Type->IsA<UCombatDirectDamage>()&&!Charged)
    {
        const auto* Field=Target->FindComponentByClass<UCombatStatusFormula>();
        const auto* SourceStatus=UCombatStatusFormula::ForDamageSource(Source);
        const double Direct=Damage*EclipseMultiplier*(SourceStatus?SourceStatus->WeaknessDamageMultiplier():1.f)*(Field?Field->ZhenmoDamageMultiplier():1.f);
        const double Hit=Field?Field->ApplyMarkedDamage(Direct):UIlluminationMarkComponent::ApplyBonus(Target,Direct);
        return Applied(bGuaranteed ? CoreCombatFormula::CriticalDamage(Hit,SourceBonus()) : Hit);
    }
    if(ActiveWeaponHit&&ActiveWeaponHit->Target==Target&&!ActiveWeaponHit->bResolved&&!IsMagic(Type))
    {
        auto& Hit=*ActiveWeaponHit;
        if(Charged)
        {
            const auto Convert=[](FWeaponDamageParts& P)
            {P={0.,P.Base()*UStarMarrowComponent::DamageMultiplier,0.,P.Additional()*UStarMarrowComponent::DamageMultiplier};};
            Convert(Hit.Incoming);for(auto& Part:Hit.Contributions)Convert(Part.Incoming);
        }
        const auto* Status=Target->FindComponentByClass<UCombatStatusFormula>();
        const auto* SourceStatus=UCombatStatusFormula::ForDamageSource(Source);
        double Common=UJingangRuneComponent::OutgoingMultiplier(Source)*EclipseMultiplier;
        if(Status)Common*=Status->ZhenmoDamageMultiplier();
        if(const auto* P=AttackerModel)
            Common*=P->TributeEffect(TEXT("monsterDamageTakenPercent"));
        auto Resolve=[&](double Amount,bool Magic,double PhysicalPenetration,double MagicPenetration)
        {
            double Final=CoreCombatFormula::Defense(Amount,MonsterDefense(Target,Magic),Magic,
                Magic?MagicPenetration:PhysicalPenetration,Status?Status->MagicShred():0,Status?Status->CorrosionMultiplier():1);
            Final=std::floor(Magic?Final*(Status?Status->MagicVulnerabilityMultiplier():1.):Final*((Status&&Status->FrozenRemaining()>0)?1.5:1.));
            if(!Magic&&Status)Final=std::floor(Final*Status->PhysicalVulnerabilityMultiplier());
            // 旧链顺序：魔法易伤→石化→无人机易伤→献祭承伤→冻结→来源减伤→标记→圣佑（逐段取整）。
            if(Magic&&Status)Final=std::floor(Final*Status->PetrifiedMagicMultiplier());
            if(Status)Final=std::floor(Final*Status->DroneDamageMultiplier(Source));
            if(SourceStatus)Final=std::floor(Final*SourceStatus->OutgoingDamageMultiplier(!Hit.bOffhandShield));
            if(const auto* P=AttackerModel)
            {
                const auto Aura=P->ActiveMountAura();
                const float AuraBonus=Magic?Aura.PlayerMagicDamageBonus:Aura.PlayerPhysicalDamageBonus;
                if(AuraBonus>0.f)Final=std::floor(Final*(1.+AuraBonus));
                if(!Magic&&P->FoodPhysicalDamageMultiplier()!=1.f)Final=std::floor(Final*double(P->FoodPhysicalDamageMultiplier()));
            }
            if(Status)Final=std::floor(Status->ApplyMarkedDamage(Final));
            return FMath::Max(0.,std::floor(Final*Common*(Status?Status->FinalMultiplier():1)));
        };
        const auto ResolveParts=[&](const FWeaponDamageParts& In,double PhysicalPenetration,double MagicPenetration)
        {return FWeaponDamageParts{Resolve(In.BasePhysical,false,PhysicalPenetration,MagicPenetration),Resolve(In.BaseMagic,true,PhysicalPenetration,MagicPenetration),Resolve(In.AddedPhysical,false,PhysicalPenetration,MagicPenetration),Resolve(In.AddedMagic,true,PhysicalPenetration,MagicPenetration)};};
        Hit.Mitigated={};
        if(Hit.Contributions.IsEmpty())Hit.Mitigated=ResolveParts(Hit.Incoming,Hit.PhysicalPenetration,Hit.MagicPenetration);
        else for(auto& Blade:Hit.Contributions)
        {Blade.Mitigated=ResolveParts(Blade.Incoming,Blade.PhysicalPenetration,Blade.MagicPenetration);Hit.Mitigated+=Blade.Mitigated;}
        Hit.bResolved=true;
        return Applied(Hit.Mitigated.Total());
    }
    const bool Magic=IsMagic(Type)||Charged;double Penetration=0;
    if(Charged)Damage*=UStarMarrowComponent::DamageMultiplier;
    const auto* Player=Cast<APawn>(Source);
    if(const auto* P=AttackerModel)
        if(const auto* I=P->Equipped())if(auto* E=Source->GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>())
            Penetration=E->Effect(*I,Magic?TEXT("magicPenetrationPercent"):TEXT("armorPenetrationPercent"))+E->CraftEffect(*I,Magic?TEXT("magicPenetrationPercent"):TEXT("armorPenetrationPercent"));
    if(Magic&&ActiveMagicHit)Penetration=ActiveMagicHit->Penetration;
    if(!Magic&&ActivePhysicalPenetration)Penetration=*ActivePhysicalPenetration;
    const auto* Status=Target->FindComponentByClass<UCombatStatusFormula>();
    double Result=CoreCombatFormula::Defense(Damage,MonsterDefense(Target,Magic),Magic,Penetration,Status?Status->MagicShred():0,Status?Status->CorrosionMultiplier():1);
    if(Magic&&ActiveMagicHit)Result=std::floor(Result*(1+ActiveMagicHit->DamageBonus));
    else if(Magic)if(const auto* P=AttackerModel)Result=std::floor(Result*(1+P->SetEffect(TEXT("magicDamage")))*ColdSteelMelee::EquippedModifiers(P).MagicDamage);
    if(const auto* P=AttackerModel)
    {
        const auto Aura=P->ActiveMountAura();
        const float AuraBonus=Magic?Aura.PlayerMagicDamageBonus:Aura.PlayerPhysicalDamageBonus;
        if(AuraBonus>0.f)Result=std::floor(Result*(1.+AuraBonus));
        if(!Magic&&P->FoodPhysicalDamageMultiplier()!=1.f)Result=std::floor(Result*double(P->FoodPhysicalDamageMultiplier()));
    }
    if(Magic&&Status)Result=std::floor(Result*Status->MagicVulnerabilityMultiplier());
    if(IsFire(Type)&&Status)Result=std::floor(Result*Status->FireVulnerabilityMultiplier());
    if(!Magic&&Status)Result=std::floor(Result*Status->PhysicalVulnerabilityMultiplier());
    if(Magic&&Status)Result=std::floor(Result*Status->PetrifiedMagicMultiplier());
    if(Type&&Type->IsA<ULightningDamage>()&&Status)Result=std::floor(Result*Status->ElectricMultiplier());
    if(Status)Result=std::floor(Result*Status->DroneDamageMultiplier(Source));
    if(const auto* P=AttackerModel)Result=std::floor(Result*P->TributeEffect(TEXT("monsterDamageTakenPercent")));
    if(Magic&&AttackerModel&&Attacker)
        if(const auto* I=AttackerModel->Equipped();I&&ColdSteelInventory::Text(*I,TEXT("weaponType"))==TEXT("staff"))
            if(auto* GI=Attacker->GetGameInstance())
                if(auto* E=GI->GetSubsystem<UColdSteelEnhancementSystem>())
                    if(const double ControlBonus=E->CraftEffect(*I,TEXT("crownControlDamageBonus"));ControlBonus>0.)
                    {
                        const auto* MonsterCombat=Target?Target->FindComponentByClass<UMonsterCombatComponent>():nullptr;
                        const bool bControlledOrBroken=
                            (Status&&(Status->ChillCount()>0||Status->FrozenRemaining()>0.f||Status->IsStunned()||Status->BurnCount()>0))
                            ||(MonsterCombat&&MonsterCombat->IsToughnessBroken());
                        if(bControlledOrBroken)
                            Result=std::floor(Result*(1.+ControlBonus));
                    }
    if(!Magic&&Status&&Status->FrozenRemaining()>0)Result=std::floor(Result*1.5);
    if(Magic&&ActiveMagicHit)
    {
        const double CritChance=ActiveMagicHit->Chance+(Status?Status->DroneCritBonusPercent(Source)+Status->CriticalVulnerabilityBonusPercent():0);
        const bool Critical=bGuaranteed||ActiveMagicHit->bWeakpoint||FMath::FRand()*100<CoreCombatFormula::CriticalChance(CritChance,MonsterCriticalResistance(Target));
        if(ActiveMagicHit->CriticalResult)*ActiveMagicHit->CriticalResult=Critical;
        if(Critical)Result=CoreCombatFormula::CriticalDamage(Result,ActiveMagicHit->Bonus);
    }
    else if(bGuaranteed)Result=CoreCombatFormula::CriticalDamage(Result,SourceBonus());
    // Equipped-only, evaluated on contact for spells as well as direct attacks.
    Result=std::floor(Result*UJingangRuneComponent::OutgoingMultiplier(Source));
    // 旧链尾段：来源侧减益（骆驼惊吓等）→ 标记 → 圣佑，逐段取整。
    if(const auto* SourceStatus=UCombatStatusFormula::ForDamageSource(Source))Result=std::floor(Result*SourceStatus->OutgoingDamageMultiplier());
    if(Status)Result=std::floor(Status->ApplyMarkedDamage(Result));
    return Applied(std::floor(Result*EclipseMultiplier*(Status?Status->FinalMultiplier()*Status->ZhenmoDamageMultiplier():1.)));
}
