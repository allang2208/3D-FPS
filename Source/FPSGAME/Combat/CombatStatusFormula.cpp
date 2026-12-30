#include "CombatStatusFormula.h"
#include "../Skills/FPSAbsoluteZeroComponent.h"
#include "../Skills/FPSFireMagicComponent.h"
#include "../Skills/FPSHolyLightComponent.h"
#include "../Skills/HolyLightTargets.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "../WorldGeneration/VillageHotOil.h"
#include "../Monsters/UnknownSpellCombat.h"
#include "../Monsters/MonsterAIContract.h"
#include "CombatControlImmunity.h"
#include "../Skills/IlluminationMarkComponent.h"
#include "AncientBreakingSealComponent.h"
#include "AstralCrystalMarkComponent.h"
#include "../Weapons/AncientSealSeat.h"
#include "../Skills/LightningHasteSpeed.h"
#include "../Weapons/ColdSteelEnchantmentCombat.h"
#include "../Weapons/Spellbook/SpellbookComponent.h"
#include "../Weapons/ZhenmoRuneComponent.h"
#include "../Weapons/TangDaoGuardComponent.h"
#include "ProgressiveInfectionComponent.h"
#include "GameFramework/Actor.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "GameFramework/Pawn.h"
#include "../Monsters/NurseZombie.h"
#include "../Monsters/HandBrainMonster.h"
#include "../Monsters/FleshHandMonster.h"
#include "../Monsters/PoisonMaggotMonster.h"
#include "../Monsters/WolfMonster.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/MonsterTraits.h"
#include "../Monsters/M66IncineratorMonster.h"
#include "../Skills/FireballDamage.h"
#include "../Movement/PlayerGuardBreakComponent.h"
#include "../UI/StatusEffectsComponent.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Weapons/Shield/OffhandShieldComponent.h"
#include "Engine/GameInstance.h"
#include "../Monsters/PoisonMaggotProjectile.h"
#include "../Monsters/HandBrainFearComponent.h"
#include "../Monsters/HandBrainEffects.h"
#include "../Monsters/SlagMistViewComponent.h"
#include "../Monsters/ForemanSkillVFX.h"
UCombatStatusFormula::UCombatStatusFormula(){PrimaryComponentTick.bCanEverTick=true;}
UCombatStatusFormula* UCombatStatusFormula::GetOrAdd(AActor* Target)
{
    if(!IsValid(Target))return nullptr;
    auto* C=Target->FindComponentByClass<UCombatStatusFormula>();
    if(!C){C=NewObject<UCombatStatusFormula>(Target);Target->AddInstanceComponent(C);C->RegisterComponent();}return C;
}
const UCombatStatusFormula* UCombatStatusFormula::ForDamageSource(const AActor* Source)
{
    for(int32 Depth=0;IsValid(Source)&&Depth<4;++Depth)
    {
        if(const auto* Status=Source->FindComponentByClass<UCombatStatusFormula>())return Status;
        if(const auto* Instigator=Source->GetInstigator();Instigator&&Instigator!=Source)
            if(const auto* Status=Instigator->FindComponentByClass<UCombatStatusFormula>())return Status;
        const AActor* Owner=Source->GetOwner();if(Owner==Source)break;Source=Owner;
    }
    return nullptr;
}
float UCombatStatusFormula::DebuffDurationMultiplier(const AActor* Target)
{
    const APawn* Pawn=Cast<APawn>(Target);
    if(!Pawn||!Pawn->IsPlayerControlled())return 1.f;
    const UColdSteelStatusModel* Model=ColdSteelAuthority::ForPawn(Pawn);
    if(!Model&&Pawn->IsLocallyControlled())
        if(const auto* GI=Pawn->GetGameInstance())
            Model=GI->GetSubsystem<UColdSteelStatusModel>();
    return Model?Model->DebuffDurationMultiplier():1.f;
}
int32 UCombatStatusFormula::WeaknessCount() const
{
    if(WeaknessStacks<=0||!GetWorld()||GetWorld()->GetTimeSeconds()>=WeaknessEndsAt)return 0;
    if(const auto* Combat=GetOwner()->FindComponentByClass<UMonsterCombatComponent>();Combat&&Combat->IsDead())return 0;
    if(const auto* Health=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return 0;
    return WeaknessStacks;
}
float UCombatStatusFormula::WeaknessRemaining() const
{return WeaknessCount()>0?FMath::Max(0.f,float(WeaknessEndsAt-GetWorld()->GetTimeSeconds())):0.f;}
void UCombatStatusFormula::AddWeakness(int32 Stacks)
{
    if(!GetOwner()->HasAuthority()||!GetWorld()||IsImmune()||Stacks<=0)return;
    if(const auto* Combat=GetOwner()->FindComponentByClass<UMonsterCombatComponent>();Combat&&Combat->IsDead())return;
    if(const auto* Health=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return;
    const float Duration=ScaleDebuffSeconds(WeaknessDuration);
    WeaknessStacks=FMath::Min(WeaknessMaxStacks,WeaknessCount()+FMath::Min(Stacks,WeaknessMaxStacks));
    WeaknessEndsAt=GetWorld()->GetTimeSeconds()+Duration;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("weakness"),Duration,WeaknessStacks);
}
void UCombatStatusFormula::AddCappedWeakness(int32 Stacks,int32 MaxCap)
{
    if(!GetOwner()->HasAuthority()||!GetWorld()||IsImmune()||Stacks<=0||MaxCap<=0)return;
    if(const auto* Combat=GetOwner()->FindComponentByClass<UMonsterCombatComponent>();Combat&&Combat->IsDead())return;
    if(const auto* Health=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return;
    const int32 Current=WeaknessCount();
    const int32 Cap=FMath::Min(WeaknessMaxStacks,MaxCap);
    if(Current>Cap)return;
    const float Duration=ScaleDebuffSeconds(WeaknessDuration);
    WeaknessStacks=FMath::Min(Cap,Current+Stacks);
    WeaknessEndsAt=GetWorld()->GetTimeSeconds()+Duration;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("weakness"),Duration,WeaknessStacks);
    GetOwner()->ForceNetUpdate();
}
void UCombatStatusFormula::ClearWeakness()
{
    WeaknessStacks=0;WeaknessEndsAt=0.;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->Remove(TEXT("weakness"));
}
int32 UCombatStatusFormula::CriticalVulnerabilityCount() const
{
    if(CriticalVulnerabilityStacks<=0||!GetWorld()||GetWorld()->GetTimeSeconds()>=CriticalVulnerabilityEndsAt)return 0;
    if(const auto* Combat=GetOwner()->FindComponentByClass<UMonsterCombatComponent>();Combat&&Combat->IsDead())return 0;
    if(const auto* Health=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return 0;
    return CriticalVulnerabilityStacks;
}
float UCombatStatusFormula::CriticalVulnerabilityRemaining() const
{return CriticalVulnerabilityCount()>0?FMath::Max(0.f,float(CriticalVulnerabilityEndsAt-GetWorld()->GetTimeSeconds())):0.f;}
void UCombatStatusFormula::AddCriticalVulnerability(int32 Stacks)
{
    if(!GetOwner()->HasAuthority()||!GetWorld()||IsImmune()||Stacks<=0)return;
    if(const auto* Combat=GetOwner()->FindComponentByClass<UMonsterCombatComponent>();Combat&&Combat->IsDead())return;
    if(const auto* Health=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return;
    const float Duration=ScaleDebuffSeconds(CriticalVulnerabilityDuration);
    CriticalVulnerabilityStacks=FMath::Min(CriticalVulnerabilityMaxStacks,CriticalVulnerabilityCount()+FMath::Min(Stacks,CriticalVulnerabilityMaxStacks));
    CriticalVulnerabilityEndsAt=GetWorld()->GetTimeSeconds()+Duration;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("criticalVulnerability"),Duration,CriticalVulnerabilityStacks);
}
void UCombatStatusFormula::ClearCriticalVulnerability()
{
    CriticalVulnerabilityStacks=0;CriticalVulnerabilityEndsAt=0.;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->Remove(TEXT("criticalVulnerability"));
}
float UCombatStatusFormula::ArmorCorrosionRemaining() const
{
    if(!ArmorCorrosionStacks||!GetWorld())return 0.f;
    return FMath::Max(0.f,float(ArmorCorrosionEndsAt-GetWorld()->GetTimeSeconds()));
}
int32 UCombatStatusFormula::ArmorCorrosionCount() const
{
    return ArmorCorrosionRemaining()>0.f?ArmorCorrosionStacks:0;
}
void UCombatStatusFormula::AddArmorCorrosion(int32 Contacts)
{
    if(!GetOwner()->HasAuthority()||!GetWorld()||Contacts<=0||IsImmune())return;
    const float Duration=ScaleDebuffSeconds(ArmorCorrosionDuration);
    ArmorCorrosionStacks=FMath::Min(ArmorCorrosionMaxStacks,ArmorCorrosionCount()+Contacts);
    ArmorCorrosionEndsAt=GetWorld()->GetTimeSeconds()+Duration;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("ghostArmorCorrosion"),Duration,ArmorCorrosionStacks);
}
void UCombatStatusFormula::ClearArmorCorrosion()
{
    ArmorCorrosionStacks=0;
    ArmorCorrosionEndsAt=0.;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->Remove(TEXT("ghostArmorCorrosion"));
}
float UCombatStatusFormula::ScorchArmorShredRemaining() const
{
    if(!ScorchArmorShredStacks||!GetWorld())return 0.f;
    return FMath::Max(0.f,float(ScorchArmorShredEndsAt-GetWorld()->GetTimeSeconds()));
}
int32 UCombatStatusFormula::ScorchArmorShredCount() const
{
    return ScorchArmorShredRemaining()>0.f?ScorchArmorShredStacks:0;
}
void UCombatStatusFormula::AddScorchArmorShred(int32 Stacks,float Seconds)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||!GetWorld()||IsImmune()||Stacks<=0)return;
    const float Duration=ScaleDebuffSeconds(Seconds>0.f?Seconds:ScorchArmorShredDuration);
    ScorchArmorShredStacks=FMath::Min(ScorchArmorShredMaxStacks,ScorchArmorShredCount()+Stacks);
    ScorchArmorShredEndsAt=GetWorld()->GetTimeSeconds()+Duration;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("qbz191ScorchShred"),Duration,ScorchArmorShredStacks);
}
void UCombatStatusFormula::ClearScorchArmorShred()
{
    ScorchArmorShredStacks=0;
    ScorchArmorShredEndsAt=0.;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->Remove(TEXT("qbz191ScorchShred"));
}
void UCombatStatusFormula::AddCorrosion(int32 Stacks,float Seconds,float Reduction)
{
    if(IsImmune()||Stacks<=0)return;
    CorrosionStacks+=Stacks;CorrosionDuration=FMath::Max(.001f,ScaleDebuffSeconds(Seconds));CorrosionTime=CorrosionDuration;
    CorrosionReduction=FMath::Max(CorrosionReduction,Reduction);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("corrosion"),CorrosionTime,CorrosionStacks);
}
void UCombatStatusFormula::AddMagicResistanceShred(float Ratio,float Seconds)
{
    if(IsImmune()||Seconds<=0||Ratio<=0)return;
    Seconds=ScaleDebuffSeconds(Seconds);
    Shred=FMath::Max(ShredTime>0?Shred:0,FMath::Clamp(Ratio,0.f,.95f));ShredTime=FMath::Max(ShredTime,Seconds);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("magicResistanceShred"),ShredTime,1);
}
void UCombatStatusFormula::AddHolyWard(float Multiplier,float Seconds)
{
    if(Seconds>0){Ward=FMath::Min(WardTime>0?Ward:1,FMath::Clamp(Multiplier,.05f,1.f));WardTime=FMath::Max(WardTime,Seconds);
        UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("holyWard"),WardTime);}
}
void UCombatStatusFormula::AddHolyAegis(APawn* Caster,float AddAmount,float MaxAmount,float Seconds,
    float NovaRadiusCM,float NovaDamage,float NovaZombieMul,float NovaStunSeconds,float NovaKnockbackCM,
    float NovaToughness,float NovaMagicPen,float NovaCritChance,float NovaCritDamage,float NovaMagicDamageBonus)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||!GetWorld()||AddAmount<=0.f||MaxAmount<=0.f||Seconds<=0.f)return;
    const bool bActive=HolyAegisRemaining()>0.f&&HolyAegisAmount>0.f;
    const float Base=bActive?HolyAegisAmount:0.f;
    const float Cap=bActive?FMath::Max(MaxAmount,HolyAegisAmount):MaxAmount;
    HolyAegisAmount=FMath::Min(Cap,Base+AddAmount);
    HolyAegisEndsAt=FMath::Max(bActive?HolyAegisEndsAt:0.,GetWorld()->GetTimeSeconds()+Seconds);
    if(!bActive||NovaRadiusCM>0.f)
    {
        HolyAegisCaster=Caster;
        HolyAegisNovaRadiusCM=NovaRadiusCM;
        HolyAegisNovaDamage=NovaDamage;
        HolyAegisNovaZombieMul=NovaZombieMul;
        HolyAegisNovaStunSeconds=NovaStunSeconds;
        HolyAegisNovaKnockbackCM=NovaKnockbackCM;
        HolyAegisNovaToughness=NovaToughness;
        HolyAegisNovaMagicPen=NovaMagicPen;
        HolyAegisNovaCritChance=NovaCritChance;
        HolyAegisNovaCritDamage=NovaCritDamage;
        HolyAegisNovaMagicDamageBonus=NovaMagicDamageBonus;
    }
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("holyAegis"),HolyAegisRemaining(),FMath::Max(1,FMath::CeilToInt(HolyAegisAmount)));
    GetOwner()->ForceNetUpdate();
}
float UCombatStatusFormula::HolyAegisRemaining() const
{
    return (GetWorld()&&HolyAegisAmount>0.f)?float(FMath::Max(0.,HolyAegisEndsAt-GetWorld()->GetTimeSeconds())):0.f;
}
void UCombatStatusFormula::ClearHolyAegis(bool bDetonate)
{
    const bool bWasActive=HolyAegisAmount>0.f||HolyAegisEndsAt>0.;
    APawn* Caster=HolyAegisCaster.Get();
    const float Radius=HolyAegisNovaRadiusCM,Damage=HolyAegisNovaDamage,ZombieMul=HolyAegisNovaZombieMul;
    const float Stun=HolyAegisNovaStunSeconds,Knockback=HolyAegisNovaKnockbackCM,Toughness=HolyAegisNovaToughness;
    const float MagicPen=HolyAegisNovaMagicPen,CritChance=HolyAegisNovaCritChance,CritDamage=HolyAegisNovaCritDamage,MagicBonus=HolyAegisNovaMagicDamageBonus;
    HolyAegisCaster.Reset();
    HolyAegisAmount=0.f;HolyAegisEndsAt=0.;
    HolyAegisNovaDamage=0.f;
    if(auto* Display=GetOwner()?GetOwner()->FindComponentByClass<UStatusEffectsComponent>():nullptr)
        Display->Remove(TEXT("holyAegis"));
    if(bDetonate&&bWasActive&&GetOwner()&&GetOwner()->HasAuthority()&&HolyLightTargets::IsAlive(GetOwner()))
    {
        GetOwner()->ForceNetUpdate();
        UFPSHolyLightComponent::DetonateAegisNova(Caster,GetOwner(),Radius,Damage,ZombieMul,Stun,Knockback,Toughness,MagicPen,CritChance,CritDamage,MagicBonus);
    }
}
float UCombatStatusFormula::AbsorbHolyAegis(float IncomingDamage)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||IncomingDamage<=0.f)return IncomingDamage;
    if(HolyAegisAmount<=0.f||HolyAegisRemaining()<=0.f)return IncomingDamage;
    const float Absorbed=FMath::Min(IncomingDamage,HolyAegisAmount);
    HolyAegisAmount=FMath::Max(0.f,HolyAegisAmount-Absorbed);
    if(HolyAegisAmount<.5f)
        ClearHolyAegis(true);
    else
    {
        UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("holyAegis"),HolyAegisRemaining(),FMath::Max(1,FMath::CeilToInt(HolyAegisAmount)));
        GetOwner()->ForceNetUpdate();
    }
    return FMath::Max(0.f,IncomingDamage-Absorbed);
}
void UCombatStatusFormula::AddMagicVulnerability(int32 Stacks)
{
    if(!IsImmune()&&Stacks>0)
    {
        VulnerabilityDuration=FMath::Max(.001f,ScaleDebuffSeconds(5.f));
        VulnerabilityStacks=FMath::Min(20,VulnerabilityStacks+Stacks);
        VulnerabilityTime=VulnerabilityDuration;
        if(GetOwner())UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("magicVulnerability"),VulnerabilityTime,VulnerabilityStacks);
    }
}
void UCombatStatusFormula::AddMagicVulnerabilityUncapped(int32 Stacks, float Seconds)
{
    if(!IsImmune()&&Stacks>0)
    {
        VulnerabilityDuration=FMath::Max(.001f,ScaleDebuffSeconds(Seconds>0.f?Seconds:5.f));
        VulnerabilityStacks=FMath::Max(0,VulnerabilityStacks)+Stacks;
        VulnerabilityTime=VulnerabilityDuration;
        if(GetOwner())UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("magicVulnerability"),VulnerabilityTime,VulnerabilityStacks);
    }
}
void UCombatStatusFormula::AddRuneMagicVulnerability(float Ratio,float Seconds)
{
    if(IsImmune()||Ratio<=0||Seconds<=0)return;
    Seconds=ScaleDebuffSeconds(Seconds);
    RuneVulnerability=Ratio;RuneVulnerabilityTime=Seconds;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("runeMagicVulnerability"),Seconds,1);
}
void UCombatStatusFormula::AddTigerRoar(float ToughnessBonus,float Seconds)
{
    if(!GetOwner()->HasAuthority()||IsImmune()||!GetWorld()||ToughnessBonus<=0.f||Seconds<=0.f)return;
    Seconds=ScaleDebuffSeconds(Seconds);
    TigerRoarBonus=ToughnessBonus;
    TigerRoarEndsAt=GetWorld()->GetTimeSeconds()+Seconds;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("tigerRoar"),Seconds,1);
}
float UCombatStatusFormula::TigerRoarRemaining() const
{
    return GetWorld()?float(FMath::Max(0.,TigerRoarEndsAt-GetWorld()->GetTimeSeconds())):0.f;
}
void UCombatStatusFormula::AddPhysicalVulnerability(float Bonus,float Seconds)
{
    if(!GetOwner()->HasAuthority()||IsImmune()||!GetWorld()||Bonus<=0.f||Seconds<=0.f)return;
    Seconds=ScaleDebuffSeconds(Seconds);
    PhysicalVulnerabilityBonus=Bonus;
    PhysicalVulnerabilityEndsAt=GetWorld()->GetTimeSeconds()+Seconds;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("physicalVulnerability"),Seconds,1);
}
float UCombatStatusFormula::PhysicalVulnerabilityRemaining() const
{
    return GetWorld()?float(FMath::Max(0.,PhysicalVulnerabilityEndsAt-GetWorld()->GetTimeSeconds())):0.f;
}
float UCombatStatusFormula::BreakingSealRemaining() const
{
    const auto* Seal=GetOwner()->FindComponentByClass<UAncientBreakingSealComponent>();
    return Seal?Seal->Remaining():0.f;
}
float UCombatStatusFormula::PhysicalVulnerabilityMultiplier() const
{
    const float Other=PhysicalVulnerabilityRemaining()>0.f?1.f+PhysicalVulnerabilityBonus:1.f;
    return Other*(BreakingSealRemaining()>0.f?1.f+AncientSealSeat::PhysicalBonus:1.f);
}
void UCombatStatusFormula::AddFireVulnerability(float Bonus,float Seconds)
{
    if(!GetOwner()->HasAuthority()||IsImmune()||!GetWorld()||Bonus<=0.f||Seconds<=0.f)return;
    Seconds=ScaleDebuffSeconds(Seconds);
    const bool bActive=FireVulnerabilityRemaining()>0.f;
    FireVulnerabilityBonus=bActive?FMath::Max(FireVulnerabilityBonus,Bonus):Bonus;
    FireVulnerabilityEndsAt=FMath::Max(bActive?FireVulnerabilityEndsAt:0.,GetWorld()->GetTimeSeconds()+Seconds);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("fireVulnerability"),FireVulnerabilityRemaining(),1);
}
float UCombatStatusFormula::FireVulnerabilityRemaining() const
{
    return GetWorld()?float(FMath::Max(0.,FireVulnerabilityEndsAt-GetWorld()->GetTimeSeconds())):0.f;
}
float UCombatStatusFormula::FireVulnerabilityMultiplier() const
{
    return FireVulnerabilityRemaining()>0.f?1.f+FireVulnerabilityBonus:1.f;
}
void UCombatStatusFormula::AddIceWallCover(float Reduction,float Seconds)
{
    if(!GetOwner()->HasAuthority()||!GetWorld()||Reduction<=0.f||Seconds<=0.f)return;
    const bool bActive=IceWallCoverRemaining()>0.f;
    IceWallCoverReduction=bActive?FMath::Max(IceWallCoverReduction,FMath::Clamp(Reduction,0.f,.75f)):FMath::Clamp(Reduction,0.f,.75f);
    IceWallCoverEndsAt=FMath::Max(bActive?IceWallCoverEndsAt:0.,GetWorld()->GetTimeSeconds()+Seconds);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("iceWallCover"),IceWallCoverRemaining(),1);
}
float UCombatStatusFormula::IceWallCoverRemaining() const
{
    return GetWorld()?float(FMath::Max(0.,IceWallCoverEndsAt-GetWorld()->GetTimeSeconds())):0.f;
}
float UCombatStatusFormula::IceWallCoverDamageMultiplier() const
{
    return IceWallCoverRemaining()>0.f?FMath::Clamp(1.f-IceWallCoverReduction,.25f,1.f):1.f;
}
void UCombatStatusFormula::AddFrostBastion(float Reduction,float Seconds)
{
    if(!GetOwner()->HasAuthority()||!GetWorld()||Reduction<=0.f||Seconds<=0.f)return;
    const bool bActive=FrostBastionRemaining()>0.f;
    FrostBastionReduction=bActive?FMath::Max(FrostBastionReduction,FMath::Clamp(Reduction,0.f,.75f)):FMath::Clamp(Reduction,0.f,.75f);
    FrostBastionEndsAt=FMath::Max(bActive?FrostBastionEndsAt:0.,GetWorld()->GetTimeSeconds()+Seconds);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("frostBastion"),FrostBastionRemaining(),1);
}
float UCombatStatusFormula::FrostBastionRemaining() const
{
    return GetWorld()?float(FMath::Max(0.,FrostBastionEndsAt-GetWorld()->GetTimeSeconds())):0.f;
}
float UCombatStatusFormula::FrostBastionDamageMultiplier() const
{
    return FrostBastionRemaining()>0.f?FMath::Clamp(1.f-FrostBastionReduction,.25f,1.f):1.f;
}
void UCombatStatusFormula::AddThunderJudgmentWard(float Reduction,float Seconds)
{
    if(!GetOwner()->HasAuthority()||!GetWorld()||Reduction<=0.f||Seconds<=0.f)return;
    const bool bActive=ThunderJudgmentWardRemaining()>0.f;
    ThunderJudgmentWardReduction=bActive?FMath::Max(ThunderJudgmentWardReduction,FMath::Clamp(Reduction,0.f,.75f)):FMath::Clamp(Reduction,0.f,.75f);
    ThunderJudgmentWardEndsAt=FMath::Max(bActive?ThunderJudgmentWardEndsAt:0.,GetWorld()->GetTimeSeconds()+Seconds);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("thunderJudgmentWard"),ThunderJudgmentWardRemaining(),1);
}
float UCombatStatusFormula::ThunderJudgmentWardRemaining() const
{
    return GetWorld()?float(FMath::Max(0.,ThunderJudgmentWardEndsAt-GetWorld()->GetTimeSeconds())):0.f;
}
float UCombatStatusFormula::ThunderJudgmentWardDamageMultiplier() const
{
    return ThunderJudgmentWardRemaining()>0.f?FMath::Clamp(1.f-ThunderJudgmentWardReduction,.25f,1.f):1.f;
}
void UCombatStatusFormula::AddShieldChargeWard(float Reduction,float Seconds)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||!GetWorld()||Reduction<=0.f||Seconds<=0.f)return;
    const bool bActive=ShieldChargeWardRemaining()>0.f;
    ShieldChargeWardReduction=bActive?FMath::Max(ShieldChargeWardReduction,FMath::Clamp(Reduction,0.f,.75f)):FMath::Clamp(Reduction,0.f,.75f);
    ShieldChargeWardEndsAt=FMath::Max(bActive?ShieldChargeWardEndsAt:0.,GetWorld()->GetTimeSeconds()+Seconds);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("shieldChargeWard"),ShieldChargeWardRemaining(),1);
    GetOwner()->ForceNetUpdate();
}
float UCombatStatusFormula::ShieldChargeWardRemaining() const
{
    return GetWorld()?float(FMath::Max(0.,ShieldChargeWardEndsAt-GetWorld()->GetTimeSeconds())):0.f;
}
float UCombatStatusFormula::ShieldChargeWardDamageMultiplier() const
{
    return ShieldChargeWardRemaining()>0.f?FMath::Clamp(1.f-ShieldChargeWardReduction,.25f,1.f):1.f;
}
void UCombatStatusFormula::AddShieldChargeMomentum(float Seconds,float DamageBonus,float ToughnessBonus,float AttackSpeedBonus)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||!GetWorld()||Seconds<=0.f)return;
    ShieldChargeMomentumDamage=FMath::Clamp(DamageBonus,0.f,2.f);
    ShieldChargeMomentumToughness=FMath::Clamp(ToughnessBonus,0.f,1000.f);
    ShieldChargeMomentumAttackSpeedBonus=FMath::Clamp(AttackSpeedBonus,0.f,1.5f);
    ShieldChargeMomentumEndsAt=FMath::Max(ShieldChargeMomentumRemaining()>0.f?ShieldChargeMomentumEndsAt:0.,GetWorld()->GetTimeSeconds()+Seconds);
    ShieldChargeMomentumConsumedSerial=0;
    ShieldChargeMomentumConsumedUntil=0.;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("shieldChargeMomentum"),ShieldChargeMomentumRemaining(),1);
    GetOwner()->ForceNetUpdate();
}
float UCombatStatusFormula::ShieldChargeMomentumRemaining() const
{
    return GetWorld()?float(FMath::Max(0.,ShieldChargeMomentumEndsAt-GetWorld()->GetTimeSeconds())):0.f;
}
bool UCombatStatusFormula::ConsumeShieldChargeMomentum(uint32 AttackSerial,float* OutDamageBonus,float* OutToughnessBonus)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||!GetWorld())return false;
    const double Now=GetWorld()->GetTimeSeconds();
    if(AttackSerial!=0&&AttackSerial==ShieldChargeMomentumConsumedSerial&&Now<=ShieldChargeMomentumConsumedUntil)
    {
        if(OutDamageBonus)*OutDamageBonus=ShieldChargeMomentumConsumedDamage;
        if(OutToughnessBonus)*OutToughnessBonus=ShieldChargeMomentumConsumedToughness;
        return true;
    }
    if(ShieldChargeMomentumRemaining()<=0.f)return false;
    const float Dmg=ShieldChargeMomentumDamage;
    const float Tough=ShieldChargeMomentumToughness;
    if(OutDamageBonus)*OutDamageBonus=Dmg;
    if(OutToughnessBonus)*OutToughnessBonus=Tough;
    ShieldChargeMomentumEndsAt=0.;
    ShieldChargeMomentumDamage=0.f;
    ShieldChargeMomentumToughness=0.f;
    ShieldChargeMomentumAttackSpeedBonus=0.f;
    if(AttackSerial!=0)
    {
        ShieldChargeMomentumConsumedSerial=AttackSerial;
        ShieldChargeMomentumConsumedUntil=Now+0.28;
        ShieldChargeMomentumConsumedDamage=Dmg;
        ShieldChargeMomentumConsumedToughness=Tough;
    }
    if(auto* Display=GetOwner()->FindComponentByClass<UStatusEffectsComponent>())
        Display->Remove(TEXT("shieldChargeMomentum"));
    GetOwner()->ForceNetUpdate();
    return true;
}
void UCombatStatusFormula::AddShieldSlamAegis(float AddAmount,float MaxCapAmount,float Seconds)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||!GetWorld()||AddAmount<=0.f||MaxCapAmount<=0.f||Seconds<=0.f)return;
    const float Base=ShieldSlamAegisRemaining()>0.f?ShieldSlamAegisShield:0.f;
    ShieldSlamAegisShield=FMath::Clamp(Base+AddAmount,0.f,MaxCapAmount);
    ShieldSlamAegisEndsAt=FMath::Max(ShieldSlamAegisRemaining()>0.f?ShieldSlamAegisEndsAt:0.,GetWorld()->GetTimeSeconds()+Seconds);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("shieldSlamAegis"),ShieldSlamAegisRemaining(),FMath::Max(1,FMath::CeilToInt(ShieldSlamAegisShield)));
    GetOwner()->ForceNetUpdate();
}
float UCombatStatusFormula::ShieldSlamAegisRemaining() const
{
    return (GetWorld()&&ShieldSlamAegisShield>0.f)?float(FMath::Max(0.,ShieldSlamAegisEndsAt-GetWorld()->GetTimeSeconds())):0.f;
}
float UCombatStatusFormula::AbsorbShieldSlamAegis(float IncomingDamage)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||IncomingDamage<=0.f)return IncomingDamage;
    if(ShieldSlamAegisShield<=0.f||ShieldSlamAegisRemaining()<=0.f)return IncomingDamage;
    const float Absorbed=FMath::Min(IncomingDamage,ShieldSlamAegisShield);
    ShieldSlamAegisShield=FMath::Max(0.f,ShieldSlamAegisShield-Absorbed);
    if(ShieldSlamAegisShield<.5f)
    {
        ShieldSlamAegisShield=0.f;
        ShieldSlamAegisEndsAt=0.;
        if(auto* Display=GetOwner()->FindComponentByClass<UStatusEffectsComponent>())
            Display->Remove(TEXT("shieldSlamAegis"));
    }
    else
    {
        UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("shieldSlamAegis"),ShieldSlamAegisRemaining(),FMath::Max(1,FMath::CeilToInt(ShieldSlamAegisShield)));
    }
    GetOwner()->ForceNetUpdate();
    return FMath::Max(0.f,IncomingDamage-Absorbed);
}
void UCombatStatusFormula::AddShieldSlamParryCounter(float Seconds,float DamageBonus,float ToughnessBonus)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||!GetWorld()||Seconds<=0.f)return;
    ShieldSlamParryCounterDamage=FMath::Clamp(DamageBonus,0.f,2.f);
    ShieldSlamParryCounterToughness=FMath::Clamp(ToughnessBonus,0.f,1000.f);
    ShieldSlamParryCounterEndsAt=FMath::Max(ShieldSlamParryCounterRemaining()>0.f?ShieldSlamParryCounterEndsAt:0.,GetWorld()->GetTimeSeconds()+Seconds);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("shieldSlamParryCounter"),ShieldSlamParryCounterRemaining(),1);
    GetOwner()->ForceNetUpdate();
}
float UCombatStatusFormula::ShieldSlamParryCounterRemaining() const
{
    return GetWorld()?float(FMath::Max(0.,ShieldSlamParryCounterEndsAt-GetWorld()->GetTimeSeconds())):0.f;
}
bool UCombatStatusFormula::ConsumeShieldSlamParryCounter()
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||ShieldSlamParryCounterRemaining()<=0.f)return false;
    ShieldSlamParryCounterEndsAt=0.;
    ShieldSlamParryCounterDamage=0.f;
    ShieldSlamParryCounterToughness=0.f;
    if(auto* Display=GetOwner()->FindComponentByClass<UStatusEffectsComponent>())
        Display->Remove(TEXT("shieldSlamParryCounter"));
    GetOwner()->ForceNetUpdate();
    return true;
}
void UCombatStatusFormula::AddShieldSlamSwiftStride(float Seconds,float MoveSpeedBonus)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||!GetWorld()||Seconds<=0.f||MoveSpeedBonus<=0.f)return;
    const bool bActive=ShieldSlamSwiftStrideRemaining()>0.f;
    ShieldSlamSwiftSpeedBonus=bActive?FMath::Max(ShieldSlamSwiftSpeedBonus,FMath::Clamp(MoveSpeedBonus,0.f,.8f)):FMath::Clamp(MoveSpeedBonus,0.f,.8f);
    ShieldSlamSwiftEndsAt=FMath::Max(bActive?ShieldSlamSwiftEndsAt:0.,GetWorld()->GetTimeSeconds()+Seconds);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("shieldSlamSwiftStride"),ShieldSlamSwiftStrideRemaining(),1);
    GetOwner()->ForceNetUpdate();
}
float UCombatStatusFormula::ShieldSlamSwiftStrideRemaining() const
{
    return GetWorld()?float(FMath::Max(0.,ShieldSlamSwiftEndsAt-GetWorld()->GetTimeSeconds())):0.f;
}
void UCombatStatusFormula::AddShieldSlamBastion(float Seconds,float GuardStaminaReduction,float ParryWindowBonus)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||!GetWorld()||Seconds<=0.f)return;
    ShieldSlamBastionGuardStamReduction=FMath::Clamp(GuardStaminaReduction,0.f,.75f);
    ShieldSlamBastionParryBonus=FMath::Clamp(ParryWindowBonus,0.f,1.f);
    ShieldSlamBastionEndsAt=FMath::Max(ShieldSlamBastionRemaining()>0.f?ShieldSlamBastionEndsAt:0.,GetWorld()->GetTimeSeconds()+Seconds);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("shieldSlamBastion"),ShieldSlamBastionRemaining(),1);
    GetOwner()->ForceNetUpdate();
}
float UCombatStatusFormula::ShieldSlamBastionRemaining() const
{
    return GetWorld()?float(FMath::Max(0.,ShieldSlamBastionEndsAt-GetWorld()->GetTimeSeconds())):0.f;
}
void UCombatStatusFormula::AddShieldThrowFlightWard(float Reduction,float Seconds)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||!GetWorld()||Seconds<=0.f||Reduction<=0.f)return;
    ShieldThrowFlightWardReduction=FMath::Clamp(Reduction,0.f,.75f);
    ShieldThrowFlightWardEndsAt=GetWorld()->GetTimeSeconds()+Seconds;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("shieldThrowFlightWard"),Seconds,1);
    GetOwner()->ForceNetUpdate();
}
void UCombatStatusFormula::ClearShieldThrowFlightWard()
{
    if(!GetOwner()||!GetOwner()->HasAuthority())return;
    if(ShieldThrowFlightWardEndsAt<=0.&&ShieldThrowFlightWardReduction<=0.f)return;
    ShieldThrowFlightWardEndsAt=0.;
    ShieldThrowFlightWardReduction=0.f;
    if(auto* Display=GetOwner()->FindComponentByClass<UStatusEffectsComponent>())
        Display->Remove(TEXT("shieldThrowFlightWard"));
    GetOwner()->ForceNetUpdate();
}
float UCombatStatusFormula::ShieldThrowFlightWardRemaining() const
{
    return (GetWorld()&&ShieldThrowFlightWardReduction>0.f)?float(FMath::Max(0.,ShieldThrowFlightWardEndsAt-GetWorld()->GetTimeSeconds())):0.f;
}
float UCombatStatusFormula::ShieldThrowFlightDamageMultiplier() const
{
    return ShieldThrowFlightWardRemaining()>0.f?FMath::Clamp(1.f-ShieldThrowFlightWardReduction,.25f,1.f):1.f;
}
void UCombatStatusFormula::AddShieldThrowSynergy(float Seconds,float ActionSpeedBonus,float DamageBonus)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||!GetWorld())return;
    // Zero duration explicitly cancels the in-flight grant without a post-catch extension.
    if(Seconds<=0.f)
    {
        ShieldThrowSynergyEndsAt=0.;
        ShieldThrowSynergySpeedBonus=0.f;
        ShieldThrowSynergyDamageBonus=0.f;
        if(auto* Display=GetOwner()->FindComponentByClass<UStatusEffectsComponent>())
            Display->Remove(TEXT("shieldThrowSynergy"));
        GetOwner()->ForceNetUpdate();
        return;
    }
    if(ActionSpeedBonus<=0.f&&DamageBonus<=0.f)return;
    ShieldThrowSynergySpeedBonus=FMath::Clamp(ActionSpeedBonus,0.f,1.f);
    ShieldThrowSynergyDamageBonus=FMath::Clamp(DamageBonus,0.f,1.5f);
    ShieldThrowSynergyEndsAt=GetWorld()->GetTimeSeconds()+Seconds;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("shieldThrowSynergy"),Seconds,1);
    GetOwner()->ForceNetUpdate();
}
float UCombatStatusFormula::ShieldThrowSynergyRemaining() const
{
    return GetWorld()?float(FMath::Max(0.,ShieldThrowSynergyEndsAt-GetWorld()->GetTimeSeconds())):0.f;
}
void UCombatStatusFormula::AddShieldThrowDuelistTempo(float Seconds)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||!GetWorld()||Seconds<=0.f)return;
    ShieldThrowDuelistTempoEndsAt=FMath::Max(ShieldThrowDuelistTempoRemaining()>0.f?ShieldThrowDuelistTempoEndsAt:0.,GetWorld()->GetTimeSeconds()+Seconds);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("shieldThrowDuelistTempo"),ShieldThrowDuelistTempoRemaining(),1);
    GetOwner()->ForceNetUpdate();
}
float UCombatStatusFormula::ShieldThrowDuelistTempoRemaining() const
{
    return GetWorld()?float(FMath::Max(0.,ShieldThrowDuelistTempoEndsAt-GetWorld()->GetTimeSeconds())):0.f;
}
bool UCombatStatusFormula::ConsumeShieldThrowDuelistTempo()
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||ShieldThrowDuelistTempoRemaining()<=0.f)return false;
    ShieldThrowDuelistTempoEndsAt=0.;
    if(auto* Display=GetOwner()->FindComponentByClass<UStatusEffectsComponent>())
        Display->Remove(TEXT("shieldThrowDuelistTempo"));
    GetOwner()->ForceNetUpdate();
    return true;
}
void UCombatStatusFormula::AddThunderJudgmentResonance(float Seconds,float ChargeSpeedBonus,float CallRadiusCM)
{
    if(!GetOwner()->HasAuthority()||!GetWorld()||Seconds<=0.f)return;
    const bool bActive=ThunderJudgmentResonanceRemaining()>0.f;
    ThunderJudgmentResonanceChargeSpeed=FMath::Clamp(ChargeSpeedBonus,0.f,2.f);
    ThunderJudgmentResonanceCallRadius=FMath::Max(300.f,CallRadiusCM);
    ThunderJudgmentResonanceEndsAt=FMath::Max(bActive?ThunderJudgmentResonanceEndsAt:0.,GetWorld()->GetTimeSeconds()+Seconds);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("thunderJudgmentResonance"),ThunderJudgmentResonanceRemaining(),1);
    GetOwner()->ForceNetUpdate();
}
float UCombatStatusFormula::ThunderJudgmentResonanceRemaining() const
{
    return GetWorld()?float(FMath::Max(0.,ThunderJudgmentResonanceEndsAt-GetWorld()->GetTimeSeconds())):0.f;
}
void UCombatStatusFormula::AddJudgmentFreeHeavy(float Seconds)
{
    if(!GetOwner()->HasAuthority()||!GetWorld()||Seconds<=0.f)return;
    JudgmentFreeHeavyEndsAt=FMath::Max(JudgmentFreeHeavyEndsAt,GetWorld()->GetTimeSeconds()+Seconds);
    GetOwner()->ForceNetUpdate();
}
bool UCombatStatusFormula::HasJudgmentFreeHeavy() const
{
    return GetWorld()&&JudgmentFreeHeavyEndsAt>GetWorld()->GetTimeSeconds();
}
void UCombatStatusFormula::AddBleeding(AActor* Source,int32 Stacks)
{AddBleedingDuration(Source,Stacks,10.f);}
void UCombatStatusFormula::AddBleedingDuration(AActor* Source,int32 Stacks,float DurationSeconds)
{if(!IsImmune()&&!MonsterTraits::IsBleedImmune(GetOwner())&&Stacks>0){const float Scaled=FMath::Max(.001f,ScaleDebuffSeconds(DurationSeconds>0.f?DurationSeconds:10.f));
    const float Now=GetWorld()->GetTimeSeconds();
    if(BleedStacks<=IndependentBleedTimes.Num()){BleedDuration=Scaled;RollingBleedTime=Now+Scaled;}
    else{if(Scaled>=BleedDuration)BleedDuration=Scaled;RollingBleedTime=FMath::Max(RollingBleedTime,Now+Scaled);}
    if(BleedStacks==0)BleedTick=Now+1.f;
    BleedStacks+=Stacks;BleedSource=Source;
    SyncBleedDeadline();
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("bleed"),BleedTime,BleedStacks);
    EmitBleedingBurst();}}
void UCombatStatusFormula::SyncBleedDeadline()
{
    // Only BleedTime is a remaining duration. All gameplay deadlines use the
    // same world clock so the frame BEFORE a hit is never deducted from it.
    const float Now=GetWorld()->GetTimeSeconds();
    float End=BleedStacks>IndependentBleedTimes.Num()?RollingBleedTime:MAX_flt;
    for(const FBleedWindow& Wound:IndependentBleedTimes)End=FMath::Min(End,Wound.ExpiresAt);
    BleedTime=BleedStacks>0?FMath::Max(End-Now,.001f):0.f;
}

void UCombatStatusFormula::AddIndependentBleedingHit(AActor* Source,const FHitResult& Hit,float DurationSeconds)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||DurationSeconds<=0.f||IsImmune()||
        MonsterTraits::IsBleedImmune(GetOwner()))return;
    SetBleedContact(Hit);
    const float Now=GetWorld()->GetTimeSeconds();
    IndependentBleedTimes.Add(FBleedWindow{Now,Now+FMath::Max(.001f,ScaleDebuffSeconds(DurationSeconds))});
    if(BleedStacks==0)BleedTick=Now+1.f;
    ++BleedStacks;
    BleedSource=Source;
    SyncBleedDeadline();
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("bleed"),BleedTime,BleedStacks);
    EmitBleedingBurst();
}

void UCombatStatusFormula::GrantMagicInspiration()
{
    if(!GetOwner()->HasAuthority())return;
    MagicInspirationTime=10.f;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("magicInspiration"),10.f,1);
    GetOwner()->ForceNetUpdate();
}
void UCombatStatusFormula::GrantRiposteGuard(float Seconds,float AttackSpeed,float Stamina)
{
    if(Seconds<=0)return;
    RiposteTime=Seconds;RiposteSpeed=AttackSpeed;RiposteStamina=Stamina;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("riposteInspiration"),Seconds,1);
}
int32 UCombatStatusFormula::ConsumeBurnStacks(int32 MaxConsume)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||MaxConsume<=0||Burns.IsEmpty())return 0;
    const int32 Take=FMath::Min(MaxConsume,Burns.Num());
    // Prefer removing shortest-remaining stacks first so longer burns persist.
    for(int32 Removed=0;Removed<Take;++Removed)
    {
        int32 Shortest=0;
        for(int32 I=1;I<Burns.Num();++I)
            if(Burns[I].Remaining<Burns[Shortest].Remaining)Shortest=I;
        Burns.RemoveAtSwap(Shortest);
    }
    auto* Display=UStatusEffectsComponent::GetOrCreate(GetOwner());
    if(Burns.IsEmpty())
    {
        BurnTick=0.f;
        Display->Remove(TEXT("burn"));
    }
    else
    {
        float Longest=0.f;
        for(const auto& B:Burns)Longest=FMath::Max(Longest,B.Remaining);
        Display->SetTimed(TEXT("burn"),Longest,Burns.Num());
    }
    return Take;
}
int32 UCombatStatusFormula::DetonateAllBurns(float& OutRemainingDamage)
{
    OutRemainingDamage=0.f;
    if(!GetOwner()||!GetOwner()->HasAuthority()||Burns.IsEmpty())return 0;
    const int32 Count=Burns.Num();
    const float Step=FMath::Max(.1f,BurnInterval);
    for(const auto& B:Burns)
    {
        if(B.Remaining<=0.f||B.Damage<=0.f)continue;
        const float Ticks=FMath::Max(1.f,FMath::CeilToFloat(B.Remaining/Step));
        OutRemainingDamage+=Ticks*B.Damage;
    }
    Burns.Empty();
    BurnTick=0.f;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->Remove(TEXT("burn"));
    return Count;
}
void UCombatStatusFormula::AddBurn(AActor* Source,float Matk,int32 Stacks,float Seconds,float Multiplier,float TickSeconds)
{
    if(IsImmune()||Stacks<=0||Seconds<=0||TickSeconds<=0)return;
    Seconds=ScaleDebuffSeconds(Seconds);
    if(UnknownSpell::IsCaster(Source))
    {
        // A hostile lava/armor pulse refreshes this caster's burn, rather than
        // adding an entire new player-strength DoT every half second. Different
        // monsters still threaten independently; player-applied burns are unchanged.
        Stacks=1;
        for(auto& Burn:Burns)if(Burn.Source.Get()==Source)
        {
            Burn.Damage=FMath::Max(Burn.Damage,FMath::Max(1.f,FMath::FloorToFloat(Matk*Multiplier)));
            Burn.Remaining=FMath::Max(Burn.Remaining,Seconds);
            UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("burn"),Burn.Remaining,Burns.Num());
            return;
        }
    }
    constexpr int32 MaxPlayerBurnStacks=12;
    const float BurnDmg=FMath::Max(1.f,FMath::FloorToFloat(Matk*Multiplier));
    for(int32 I=0;I<Stacks;++I)
    {
        if(Burns.Num()>=MaxPlayerBurnStacks)
        {
            int32 ReplaceIdx=0;
            for(int32 J=1;J<Burns.Num();++J)
                if(Burns[J].Remaining<Burns[ReplaceIdx].Remaining)ReplaceIdx=J;
            Burns[ReplaceIdx]={Source,FMath::Max(Burns[ReplaceIdx].Damage,BurnDmg),FMath::Max(Burns[ReplaceIdx].Remaining,Seconds)};
        }
        else
        {
            Burns.Add({Source,BurnDmg,Seconds});
        }
    }
    if(BurnInterval<=0.f)BurnInterval=TickSeconds;
    else BurnInterval=FMath::Min(BurnInterval,TickSeconds);
    if(BurnTick<=0)BurnTick=BurnInterval;
    float MaxRemain=Seconds;
    for(const auto& B:Burns)MaxRemain=FMath::Max(MaxRemain,B.Remaining);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("burn"),MaxRemain,Burns.Num());
}
void UCombatStatusFormula::AddOilBurn(AActor* Source,float MagicAttack,int32 Stacks)
{
    const int32 Count=FMath::Max(1,Stacks);
    const int32 Before=Burns.Num();
    AddBurn(Source,MagicAttack,Count,5.f);
    for(int32 I=Before;I<Burns.Num();++I)Burns[I].bOil=true;
}
void UCombatStatusFormula::SetStatusImmune(bool Immune)
{
    bImmune=Immune;
    if(Immune)UStatusEffectsComponent::GetOrCreate(GetOwner())->SetPersistent(TEXT("statusImmune"));
    else UStatusEffectsComponent::GetOrCreate(GetOwner())->Remove(TEXT("statusImmune"));
}
void UCombatStatusFormula::AddStatusImmune(float Seconds)
{
    if(Seconds<=0)return;
    ImmuneTime=FMath::Max(ImmuneTime,Seconds);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("statusImmune"),Seconds);
}
void UCombatStatusFormula::InterruptOwnerActions(float Seconds)
{
    if(auto* P=Cast<APawn>(GetOwner());P&&P->IsPlayerControlled())
        if(auto* Guard=P->FindComponentByClass<UPlayerGuardBreakComponent>()){Guard->Apply(Seconds);return;}
    // M66 must cancel inside the damage callback, before another target/pulse
    // can be processed; its replicated reaction clock carries the control.
    if(auto* M66=Cast<AM66IncineratorMonster>(GetOwner())){M66->InterruptAttack(Seconds);return;}
    // 玩家侧统一走破防输入锁（它自带 stun 卡片与输入恢复），其他怪物沿用原中断链。
    if(auto* W=Cast<AWolfMonster>(GetOwner()))W->InterruptAttack(Seconds);
    if(auto* M=Cast<APoisonMaggotMonster>(GetOwner()))M->InterruptAttack(Seconds);
    if(auto* N=Cast<ANurseZombie>(GetOwner()))N->InterruptAttack(Seconds);
    if(auto* H=Cast<AHandBrainMonster>(GetOwner()))H->InterruptAttack(Seconds);
    if(auto* F=Cast<AFleshHandMonster>(GetOwner()))F->InterruptAttack(Seconds);
    if(auto* Contract=Cast<IMonsterAIContract>(GetOwner()))Contract->InterruptMonsterAttack(Seconds);
}
void UCombatStatusFormula::AddStunWithExtension(float BaseSeconds,float ExtraSeconds)
{
    const auto* Combat=GetOwner()->FindComponentByClass<UMonsterCombatComponent>();
    const float Remaining=FMath::Max(StunTime,Combat?Combat->StunSecondsRemaining():0.f);
    AddStun(FMath::Max(Remaining,BaseSeconds)+FMath::Max(0.f,ExtraSeconds));
}
void UCombatStatusFormula::RegisterExternalStunStatus(float Seconds)
{
    if(CombatControl::IsImmune(GetOwner())||MonsterTraits::IsStunImmune(GetOwner())||Seconds<=0.f)return;
    Seconds=ScaleDebuffSeconds(Seconds);
    StunTime=FMath::Max(StunTime,Seconds);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("stun"),StunTime);
}
void UCombatStatusFormula::AddStun(float Seconds)
{
    if(CombatControl::IsImmune(GetOwner())||MonsterTraits::IsStunImmune(GetOwner())||Seconds<=0)return;
    // Absolute Zero, Dragon Scale & Shield Charge Bulwark Momentum grant light-stagger resistance (micro-stuns <=0.35s); hard CC still interrupts.
    if(Seconds<=.35f)
    {
        if(const auto* AZ=GetOwner()->FindComponentByClass<UFPSAbsoluteZeroComponent>();AZ&&AZ->HasLightStaggerResistance())
            return;
        if(const auto* Fire=GetOwner()->FindComponentByClass<UFPSFireMagicComponent>();Fire&&Fire->HasDragonLightStaggerResistance())
            return;
        if(HasShieldChargePoise())
            return;
    }
    // 玩家装备的眩晕抵抗按加法叠加，作为 0–100% 的免控概率；
    // 100% 必晕的攻击在 25% 抵抗下仍有 75% 概率生效。
    if(auto* Character=Cast<ACharacter>(GetOwner());Character&&Character->IsPlayerControlled()&&Character->HasAuthority())
    {
        // Remote players on a listen/dedicated server must read their own
        // shadow equipment; the host's local model only applies to the host.
        const UColdSteelStatusModel* Model=ColdSteelAuthority::ForPawn(Character);
        if(!Model&&Character->IsLocallyControlled())
            if(const auto* GI=Character->GetGameInstance())
                Model=GI->GetSubsystem<UColdSteelStatusModel>();
        if(Model)
        {
            const double Resist=FMath::Clamp(Model->EquipmentBonus(TEXT("stunResist")),0.,100.);
            if(Resist>0.&&FMath::FRand()*100.<Resist)return;
        }
    }
    Seconds=ScaleDebuffSeconds(Seconds);
    StunTime=FMath::Max(StunTime,Seconds);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("stun"),Seconds);
    if(auto* Character=Cast<ACharacter>(GetOwner()))
        if(const auto* Pawn=Cast<APawn>(Character);Pawn&&Pawn->IsPlayerControlled())
        {
            auto* Lock=Character->FindComponentByClass<UPlayerGuardBreakComponent>();
            // A fresh player may never have been guard-broken. Create the
            // replicated input lock on authority before the first stun as well.
            if(!Lock&&Character->HasAuthority())
            {Lock=NewObject<UPlayerGuardBreakComponent>(Character);Character->AddInstanceComponent(Lock);Lock->RegisterComponent();}
            if(Lock){Lock->Apply(Seconds);return;}
        }
    if(auto* Combat=GetOwner()->FindComponentByClass<UMonsterCombatComponent>())
    {
        // All monster classes use the explicit stun clock. Freeze/petrify keep
        // their separate interruption path and never acquire a stun marker.
        Combat->ReceiveStun(nullptr,StunTime,0.f);
        return;
    }
    InterruptOwnerActions(Seconds);
}
void UCombatStatusFormula::AddBind(float Seconds)
{
    if(CombatControl::IsImmune(GetOwner())||Seconds<=0)return;
    Seconds=ScaleDebuffSeconds(Seconds);
    UHandBrainGripLease::RememberOther(GetOwner(),Seconds);
    BindTime=FMath::Max(BindTime,Seconds);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("bind"),Seconds);
}
static bool IsOwnerShieldChargeSlowImmune(const AActor* Owner)
{
    if(!Owner)return false;
    if(const auto* Shield=UOffhandShieldComponent::Find(Owner);Shield&&Shield->IsShieldChargeSlowImmune())return true;
    if(const auto* Pawn=Cast<APawn>(Owner))
        if(const auto* PS=Pawn->GetPlayerState<AColdSteelPlayerState>();PS&&PS->IsShieldChargeSlowImmune(Pawn))return true;
    return false;
}
void UCombatStatusFormula::AddSlow(float Seconds,float Percent)
{
    if(IsImmune()||IsOwnerShieldChargeSlowImmune(GetOwner())||Seconds<=0)return;
    Seconds=ScaleDebuffSeconds(Seconds);
    SlowPct=FMath::Max(SlowTime>0?SlowPct:0,FMath::Clamp(Percent,0.f,.95f));SlowTime=FMath::Max(SlowTime,Seconds);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("slow"),Seconds);
}
void UCombatStatusFormula::AddExhaustion()
{
    if(!GetOwner()->HasAuthority()||ExhaustionTime>0.f)return;
    const float Duration=ScaleDebuffSeconds(ExhaustionDuration);
    ExhaustionTime=Duration;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("exhaustion"),Duration);
}
void UCombatStatusFormula::AddCripple(float Seconds)
{
    // 旧 gamedev：致残复用 slow 计时语义，仅 HUD 显示借用 🦴/致残/#8a8a7a。
    if(IsImmune()||IsOwnerShieldChargeSlowImmune(GetOwner())||Seconds<=0)return;
    Seconds=ScaleDebuffSeconds(Seconds);
    SlowPct=FMath::Max(SlowTime>0?SlowPct:0,.5f);SlowTime=FMath::Max(SlowTime,Seconds);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimedDisplay(TEXT("slow"),Seconds,-1,TEXT("致残"),TEXT("🦴"),TEXT("#8a8a7a"));
}
void UCombatStatusFormula::AddWaxSeal(float Seconds,float Percent)
{
    if(IsImmune()||IsOwnerShieldChargeSlowImmune(GetOwner())||Seconds<=0)return;
    Seconds=ScaleDebuffSeconds(Seconds);
    WaxPct=FMath::Clamp(Percent,0.f,.9f);WaxTime=Seconds; // 重复命中只刷新时间，不叠层
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("waxSealSlow"),Seconds);
}
void UCombatStatusFormula::AddWeaponHaste(float Seconds,float Percent)
{
    if(IsImmune()||Seconds<=0)return;
    WeaponHasteMul=1+FMath::Max(0.f,Percent);WeaponHasteTime=Seconds; // 只刷新持续时间
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("weaponHaste"),Seconds);
}
void UCombatStatusFormula::AddPetrify(float Seconds,float MagicTakenMul)
{
    if(CombatControl::IsImmune(GetOwner())||Seconds<=0)return;
    Seconds=ScaleDebuffSeconds(Seconds);
    PetrifyTime=FMath::Max(PetrifyTime,Seconds);PetrifyMul=FMath::Max(1.f,MagicTakenMul);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("petrified"),Seconds,1);
    if(auto* Character=Cast<ACharacter>(GetOwner()))
        if(const auto* Pawn=Cast<APawn>(Character);Pawn&&Pawn->IsPlayerControlled())
            if(auto* Lock=Character->FindComponentByClass<UPlayerGuardBreakComponent>()){Lock->Apply(Seconds);return;}
    InterruptOwnerActions(Seconds);
}
float UCombatStatusFormula::MarkedMultiplier() const
{return 1.f+FMath::Max(MarkedTime>0?MarkedValue:0.f,UIlluminationMarkComponent::DamageBonus(GetOwner()));}
double UCombatStatusFormula::ApplyMarkedDamage(double Damage) const
{return UIlluminationMarkComponent::ApplyBonus(GetOwner(),Damage,MarkedTime>0?MarkedValue:0.f);}
void UCombatStatusFormula::AddMarked(float Seconds,float Value)
{
    if(IsImmune()||Seconds<=0)return;
    Seconds=ScaleDebuffSeconds(Seconds);
    MarkedValue=FMath::Max(MarkedTime>0?MarkedValue:0,FMath::Max(0.f,Value));MarkedTime=FMath::Max(MarkedTime,Seconds);
    if(MarkedTime>0.f)UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("marked"),MarkedTime);
}
namespace
{
TSet<TWeakObjectPtr<const UCombatStatusFormula>> GActiveInspireAuraOwners;
}

void UCombatStatusFormula::AddInspire(float Seconds,float SpeedMul,float AtkMul)
{
    if(!GetOwner()||IsImmune()||Seconds<=0)return;
    // 旧口径：已激励只刷新时长；首次才乘算一次数值。UE 用瞬时乘区，效果等价且不会漂移。
    InspireTime=Seconds;
    if(InspireSpeed<=1){InspireSpeed=SpeedMul;InspireAtk=AtkMul;}
    else{InspireSpeed=FMath::Max(InspireSpeed,SpeedMul);InspireAtk=FMath::Max(InspireAtk,AtkMul);}
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("inspire"),Seconds,1);
    if(GetNetMode()!=NM_DedicatedServer)
    {
        const auto* MonsterCombat=GetOwner()->FindComponentByClass<UMonsterCombatComponent>();
        if(MonsterCombat && !MonsterCombat->IsDead())
        {
            auto* Aura=GetOwner()->FindComponentByClass<UForemanInspireAuraComponent>();
            if(!Aura)
            {
                Aura=NewObject<UForemanInspireAuraComponent>(GetOwner(),NAME_None,RF_Transient);
                GetOwner()->AddInstanceComponent(Aura);
                Aura->RegisterComponent();
            }
            if(Aura)
            {
                Aura->SetInspired(true);
                if(GActiveInspireAuraOwners.Num()>32)
                    for(auto It=GActiveInspireAuraOwners.CreateIterator();It;++It)
                        if(!It->IsValid())It.RemoveCurrent();
                GActiveInspireAuraOwners.Add(this);
            }
        }
    }
    GetOwner()->ForceNetUpdate();
}
void UCombatStatusFormula::AddCamelFright(float Seconds,float Reduction)
{
    if(IsImmune()||Seconds<=0)return;
    Seconds=ScaleDebuffSeconds(Seconds);
    const float Value=FMath::Max(0.f,FMath::Min(.9f,Reduction));
    CamelReduction=FMath::Max(CamelTime>0?CamelReduction:0,Value);CamelTime=FMath::Max(CamelTime,Seconds);
}
void UCombatStatusFormula::AddMinePoison(float RefreshSeconds,float LingerSeconds)
{
    if(IsImmune()||MonsterTraits::IsPoisonImmune(GetOwner())||RefreshSeconds<=0)return;
    const float ScaledLinger=FMath::Max(.001f,ScaleDebuffSeconds(LingerSeconds));
    MineTime=FMath::Max(MineTime,ScaleDebuffSeconds(RefreshSeconds));MineLinger=ScaledLinger;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("minePoison"),MineLinger);
}
void UCombatStatusFormula::AddDroneMark(FName SourceId,float DamageBonusPercent,float CritBonusPercent,float Seconds,AActor* MarkOwner)
{
    if(IsImmune()||SourceId.IsNone()||Seconds<=0)return;
    Seconds=ScaleDebuffSeconds(Seconds);
    FDroneMark* Existing=Drones.Find(SourceId);
    const FDroneMark Prev=Existing?*Existing:FDroneMark{};
    FDroneMark& Mark=Drones.FindOrAdd(SourceId);Mark.SourceId=SourceId;
    Mark.DamagePercent=FMath::Max(0.f,DamageBonusPercent);Mark.CritPercent=FMath::Max(0.f,CritBonusPercent);
    Mark.Remaining=FMath::Max(0.f,Seconds);Mark.Owner=MarkOwner;
    if(Prev.Remaining>0&&Prev.DamagePercent==Mark.DamagePercent&&Prev.CritPercent==Mark.CritPercent)Mark.Owner=Prev.Owner.IsValid()?Prev.Owner:Mark.Owner;
    auto* Display=UStatusEffectsComponent::GetOrCreate(GetOwner());
    float MaxRemaining=0;for(const auto& Pair:Drones)MaxRemaining=FMath::Max(MaxRemaining,Pair.Value.Remaining);
    Display->SetTimed(TEXT("droneVulnerability"),MaxRemaining,1);
}
void UCombatStatusFormula::RemoveDroneMark(FName SourceId,bool bImmediate)
{
    if(SourceId.IsNone())Drones.Empty();
    else if(bImmediate)Drones.Remove(SourceId);
    else if(auto* Mark=Drones.Find(SourceId))Mark->Remaining=FMath::Min(Mark->Remaining,.2f); // 回收宽限：短暂延迟仍归零
    float MaxRemaining=0;for(const auto& Pair:Drones)MaxRemaining=FMath::Max(MaxRemaining,Pair.Value.Remaining);
    auto* Display=UStatusEffectsComponent::GetOrCreate(GetOwner());
    if(Drones.IsEmpty())Display->Remove(TEXT("droneVulnerability"));else Display->SetTimed(TEXT("droneVulnerability"),MaxRemaining,1);
}
static bool IsDroneBeneficiary(const AActor* Attacker)
{
    if(!Attacker)return false; // 无来源（毒、环境）不享受易伤加成，与旧版阵营门槛一致
    const auto* Pawn=Cast<APawn>(Attacker);
    if(Pawn&&Pawn->IsPlayerControlled())return true;
    return Attacker->ActorHasTag(TEXT("Summoned"))||Attacker->ActorHasTag(TEXT("Companion"))||Attacker->ActorHasTag(TEXT("Ally"));
}
float UCombatStatusFormula::DroneDamageMultiplier(const AActor* Attacker)const
{
    if(Drones.IsEmpty()||!IsDroneBeneficiary(Attacker))return 1.f;
    const FDroneMark* Best=nullptr;
    for(const auto& Pair:Drones)if(Pair.Value.Remaining>0)
        if(!Best||Pair.Value.DamagePercent>Best->DamagePercent||(Pair.Value.DamagePercent==Best->DamagePercent&&Pair.Value.CritPercent>Best->CritPercent))Best=&Pair.Value;
    return Best?1+Best->DamagePercent*.01f:1.f;
}
float UCombatStatusFormula::DroneCritBonusPercent(const AActor* Attacker)const
{
    if(Drones.IsEmpty()||!IsDroneBeneficiary(Attacker))return 0.f;
    const FDroneMark* Best=nullptr;
    for(const auto& Pair:Drones)if(Pair.Value.Remaining>0)
        if(!Best||Pair.Value.DamagePercent>Best->DamagePercent||(Pair.Value.DamagePercent==Best->DamagePercent&&Pair.Value.CritPercent>Best->CritPercent))Best=&Pair.Value;
    return Best?Best->CritPercent:0.f;
}
float UCombatStatusFormula::OutgoingDamageMultiplier(bool bAllowShieldSynergy)const
{
    float Multiplier=(CamelTime>0?1-CamelReduction:1)*(InspireTime>0?InspireAtk:1);
    if(bAllowShieldSynergy)Multiplier*=ShieldThrowSynergyDamageMultiplier();
    const auto* Pawn=Cast<APawn>(GetOwner());
    // Player weapons/spells already read the reduced six attributes. Monster
    // attacks retain explicit authored damage, so apply their attribute ratio here.
    if(!Pawn||!Pawn->IsPlayerControlled())Multiplier*=UProgressiveInfectionComponent::AttributeMultiplier(GetOwner());
    return Multiplier*WeaknessDamageMultiplier();
}
void UCombatStatusFormula::AddZhenmoSource(UZhenmoRuneComponent* Source)
{
    ZhenmoSources.RemoveAll([](const auto& Entry){return !Entry.IsValid();});
    if(Source)ZhenmoSources.AddUnique(Source);
}
void UCombatStatusFormula::RemoveZhenmoSource(UZhenmoRuneComponent* Source)
{ZhenmoSources.Remove(Source);}
float UCombatStatusFormula::ZhenmoDamageMultiplier() const
{
    float Bonus=0.f;
    if(!IsImmune())for(const auto& Source:ZhenmoSources)
        if(Source.IsValid()&&Source->Affects(GetOwner()))Bonus=FMath::Max(Bonus,Source->DamageBonus());
    return 1.f+Bonus;
}
float UCombatStatusFormula::ZhenmoMovementMultiplier() const
{
    if(!GetOwner()->HasAuthority())return NetworkZhenmoMovement;
    float Slow=0.f;
    if(!IsImmune())for(const auto& Source:ZhenmoSources)
        if(Source.IsValid()&&Source->Affects(GetOwner()))Slow=FMath::Max(Slow,Source->Slow());
    return 1.f-FMath::Clamp(Slow,0.f,1.f);
}
float UCombatStatusFormula::MovementMultiplier()const
{
    if(FrozenTime>0||StunTime>0||BindTime>0||PetrifyTime>0)return 0.f;
    const bool bSlowImmune=IsOwnerShieldChargeSlowImmune(GetOwner());
    float Mul=(bSlowImmune?1.f:ChillMovementMultiplier())*(1+.1f*HasteStacks);
    if(!bSlowImmune&&SlowTime>0)Mul*=FMath::Max(0.f,1-SlowPct);
    if(!bSlowImmune&&ExhaustionTime>0.f)Mul*=ExhaustionMovementMultiplier;
    if(!bSlowImmune&&WaxTime>0)Mul*=FMath::Max(0.f,1-WaxPct);
    if(WeaponHasteTime>0)Mul*=WeaponHasteMul;
    if(InspireTime>0)Mul*=InspireSpeed;
    Mul*=ShieldSlamSwiftStrideMultiplier()*CrownArcStrideMovementMultiplier();
    const auto* Book=GetOwner()->FindComponentByClass<USpellbookComponent>();
    return Mul*(bSlowImmune?1.f:ZhenmoMovementMultiplier())*(Book?Book->FocusMovementMultiplier():1.f)*LightningHaste::MoveSpeed(GetOwner());
}
void UCombatStatusFormula::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Fn)
{
    Super::TickComponent(Delta,Type,Fn);
    // Client-side Inspire foot-ring aura (fast-path: 0 component lookups when not inspired!)
    if(GetNetMode()!=NM_DedicatedServer && (InspireTime>0.f || (!GActiveInspireAuraOwners.IsEmpty() && GActiveInspireAuraOwners.Contains(this))) && IsValid(GetOwner()))
    {
        const auto* MonsterCombat=GetOwner()->FindComponentByClass<UMonsterCombatComponent>();
        const bool bShowInspireRing=(MonsterCombat && !MonsterCombat->IsDead() && InspireTime>0.f);
        auto* Aura=GetOwner()->FindComponentByClass<UForemanInspireAuraComponent>();
        if(bShowInspireRing)
        {
            if(!Aura)
            {
                Aura=NewObject<UForemanInspireAuraComponent>(GetOwner(),NAME_None,RF_Transient);
                GetOwner()->AddInstanceComponent(Aura);
                Aura->RegisterComponent();
            }
            if(Aura)
            {
                Aura->SetInspired(true);
                if(GActiveInspireAuraOwners.Num()>32)
                    for(auto It=GActiveInspireAuraOwners.CreateIterator();It;++It)
                        if(!It->IsValid())It.RemoveCurrent();
                GActiveInspireAuraOwners.Add(this);
            }
        }
        else
        {
            if(Aura)Aura->SetInspired(false);
            GActiveInspireAuraOwners.Remove(this);
        }
    }
    if(!GetOwner()->HasAuthority())return;
    AdvanceBerserk();
    if(WagerStacks>0&&WagerCount()==0)ConsumeWager();
    if(ComposureStacks>0&&ComposureCount()==0)ClearComposure();
    if(WeaknessStacks>0&&WeaknessCount()==0)ClearWeakness();
    if(CriticalVulnerabilityStacks>0&&CriticalVulnerabilityCount()==0)ClearCriticalVulnerability();
    if(ArmorCorrosionStacks>0&&ArmorCorrosionCount()==0)ClearArmorCorrosion();
    if(ScorchArmorShredStacks>0&&ScorchArmorShredCount()==0)ClearScorchArmorShred();
    if(CrownArcStrideStacks>0&&CrownArcStrideCount()==0)
    {
        CrownArcStrideStacks=0;CrownArcStrideEndsAt=0.;
        if(auto* Display=GetOwner()->FindComponentByClass<UStatusEffectsComponent>())Display->Remove(TEXT("crownArcStride"));
    }
    if(CrownLeafWardReduction>0.f&&CrownLeafWardRemaining()<=0.f)
    {
        CrownLeafWardReduction=0.f;CrownLeafWardEndsAt=0.;
        if(auto* Display=GetOwner()->FindComponentByClass<UStatusEffectsComponent>())Display->Remove(TEXT("crownLeafWard"));
    }
    const bool ShredWas=ShredTime>0,WardWas=WardTime>0;ShredTime=FMath::Max(0.f,ShredTime-Delta);WardTime=FMath::Max(0.f,WardTime-Delta);
    if(ShredWas&&ShredTime<=0)UStatusEffectsComponent::GetOrCreate(GetOwner())->Remove(TEXT("magicResistanceShred"));
    if(WardWas&&WardTime<=0)UStatusEffectsComponent::GetOrCreate(GetOwner())->Remove(TEXT("holyWard"));
    if(HolyAegisAmount>0.f)
    {
        if(!HolyLightTargets::IsAlive(GetOwner()))ClearHolyAegis(false);
        else if(GetWorld()&&GetWorld()->GetTimeSeconds()>=HolyAegisEndsAt)ClearHolyAegis(true);
    }
    if(ShieldSlamAegisShield>0.f&&ShieldSlamAegisRemaining()<=0.f)
    {
        ShieldSlamAegisShield=0.f;
        ShieldSlamAegisEndsAt=0.;
        if(auto* Display=GetOwner()->FindComponentByClass<UStatusEffectsComponent>())
            Display->Remove(TEXT("shieldSlamAegis"));
        GetOwner()->ForceNetUpdate();
    }
    auto Expire=[&](float& Time,int32& Stacks,FName Name){if(Time<=0)return;Time=FMath::Max(0.f,Time-Delta);if(Time==0){Stacks=0;UStatusEffectsComponent::GetOrCreate(GetOwner())->Remove(Name);}};
    auto ExpireT=[&](float& Time,FName Name){if(Time<=0)return;Time=FMath::Max(0.f,Time-Delta);if(Time==0)UStatusEffectsComponent::GetOrCreate(GetOwner())->Remove(Name);};
    Expire(ChillTime,ChillStacks,TEXT("chill"));Expire(HasteTime,HasteStacks,TEXT("haste"));Expire(ChainTime,ChainStacks,TEXT("chainSpell"));
    Expire(ElectrifiedTime,ElectrifiedStacks,TEXT("electrified"));
    ExpireT(StunTime,TEXT("stun"));
    if(BindTime>0.f)UHandBrainGripLease::Advance(GetOwner(),BindTime,Delta);
    ExpireT(BindTime,TEXT("bind"));
    ExpireT(PetrifyTime,TEXT("petrified"));ExpireT(InspireTime,TEXT("inspire"));
    ExpireT(SlowTime,TEXT("slow"));ExpireT(WaxTime,TEXT("waxSealSlow"));
    ExpireT(MagicInspirationTime,TEXT("magicInspiration"));
    ExpireT(ExhaustionTime,TEXT("exhaustion"));
    ExpireT(WeaponHasteTime,TEXT("weaponHaste"));ExpireT(MarkedTime,TEXT("marked"));
    ExpireT(CamelTime,TEXT("camelFright"));ExpireT(ImmuneTime,TEXT("statusImmune"));
    FrozenTime=FMath::Max(0.f,FrozenTime-Delta);
    RuneVulnerabilityTime=FMath::Max(0.f,RuneVulnerabilityTime-Delta);
    RiposteTime=FMath::Max(0.f,RiposteTime-Delta);
    if(CorrosionStacks>0){const int32 Before=CorrosionStacks;CorrosionTime-=Delta;while(CorrosionTime<=0&&CorrosionStacks>0){--CorrosionStacks;CorrosionTime+=CorrosionDuration;}
        if(const int32 Now2=CorrosionStacks;Now2!=Before) // 事件式刷新：只在层数变化时更新卡片，倒计时由 End 自然同步
        {auto* Display=UStatusEffectsComponent::GetOrCreate(GetOwner());
         if(Now2>0)Display->SetTimed(TEXT("corrosion"),CorrosionTime,Now2);else Display->Remove(TEXT("corrosion"));}}
    if(VulnerabilityStacks>0)
    {
        const int32 BeforeVuln=VulnerabilityStacks;
        VulnerabilityTime-=Delta;
        while(VulnerabilityTime<=0&&VulnerabilityStacks>0){--VulnerabilityStacks;VulnerabilityTime+=VulnerabilityDuration;}
        if(VulnerabilityStacks!=BeforeVuln&&GetOwner())
        {
            auto* Display=UStatusEffectsComponent::GetOrCreate(GetOwner());
            if(VulnerabilityStacks>0)Display->SetTimed(TEXT("magicVulnerability"),VulnerabilityTime,VulnerabilityStacks);
            else Display->Remove(TEXT("magicVulnerability"));
        }
    }
    if(!Drones.IsEmpty())
    {
        float MaxRemaining=0;TArray<FName> Dead;
        for(auto& Pair:Drones){Pair.Value.Remaining=FMath::Max(0.f,Pair.Value.Remaining-Delta);
            if(Pair.Value.Remaining<=0)Dead.Add(Pair.Key);else MaxRemaining=FMath::Max(MaxRemaining,Pair.Value.Remaining);}
        // 旧口径：击杀时统一释放全部无人机来源标记；由来源系统在击杀钩子调用 RemoveDroneMark(NAME_None)。
        for(const auto& Id:Dead)Drones.Remove(Id);
        if(!Dead.IsEmpty()) // 卡片倒计时靠 End 自然同步，仅在标记集合变化时重发布
        {
            auto* Display=UStatusEffectsComponent::GetOrCreate(GetOwner());
            if(Drones.IsEmpty())Display->Remove(TEXT("droneVulnerability"));else Display->SetTimed(TEXT("droneVulnerability"),MaxRemaining,1);
        }
    }
    // 状态跳伤（流血、灼烧、矿毒）不进入硬直闸门：伤害类型保持不变以避免影响减伤公式，
    // 只在怪物受击端把反应倍率临时压到 0。玩家目标没有该组件时按原样结算。
    auto Apply=[&](float Damage,AActor* Source,UClass* DamageClass){
        const auto* Pawn=Cast<APawn>(Source);
        auto Deal=[&](){ return UGameplayStatics::ApplyDamage(GetOwner(),Damage,Pawn?Pawn->GetController():nullptr,Source,DamageClass); };
        if(auto* Combat=GetOwner()->FindComponentByClass<UMonsterCombatComponent>())return Combat->ApplyHitWithReactionScale(0.f,Deal);
        return Deal();
    };
    auto OwnerHealth=[&](float& Health,float& MaxHealth)
    {Health=0;MaxHealth=0;
        // Use the same vitals adapter as the monster health bar. The old five
        // concrete casts returned zero for later monsters and skipped DoT damage.
        if(const auto* Combat=GetOwner()->FindComponentByClass<UMonsterCombatComponent>())
        {FText Name;if(Combat->GetVitals(Health,MaxHealth,Name))return;}
        if(const auto* C=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>()){Health=C->Health;MaxHealth=C->MaxHealth;}
    };
    if(BleedStacks>0)
    {
        const float Now=GetWorld()->GetTimeSeconds();
        while(BleedTick>0.f && BleedTick<=Now && BleedStacks>0)
        {
            // A delayed update can cross both a pulse and a strike. Each wound
            // contributes only during (hit, expiry], never to an earlier pulse.
            const float PulseAt=BleedTick;
            int32 Live=BleedStacks;
            for(const FBleedWindow& Wound:IndependentBleedTimes)
                if(PulseAt<=Wound.StartedAt||Wound.ExpiresAt+KINDA_SMALL_NUMBER<PulseAt)--Live;
            if(BleedStacks>IndependentBleedTimes.Num()&&RollingBleedTime+KINDA_SMALL_NUMBER<PulseAt)
                Live-=FMath::Min(BleedStacks-IndependentBleedTimes.Num(),FMath::CeilToInt((PulseAt-RollingBleedTime)/BleedDuration));
            BleedTick+=1.f;
#if WITH_EDITOR
            static const bool bBriarPulse=FParse::Param(FCommandLine::Get(),TEXT("BriarWire"));
            if(bBriarPulse)UE_LOG(LogTemp,Display,TEXT("BH_PULSE pawn=%s at=%.4f now=%.4f stacks=%d live=%d"),
                *GetNameSafe(GetOwner()),PulseAt,Now,BleedStacks,Live);
#endif
            if(Live<=0)continue;
            float Health=0,MaxHealth=0;OwnerHealth(Health,MaxHealth);
            if(Health>0&&Apply(FMath::Max(1.f,FMath::FloorToFloat(Health*.01f*Live)),BleedSource.Get(),UCombatDirectDamage::StaticClass())>0.f)
                EmitBleedingBurst();
        }
        const int32 Before=BleedStacks;
        // Legacy sources refresh one rolling timer. Independent wounds expire in parallel.
        if(BleedStacks>IndependentBleedTimes.Num())
        {
            while(RollingBleedTime<=Now && BleedStacks>IndependentBleedTimes.Num())
            {
                --BleedStacks;
                RollingBleedTime+=BleedDuration;
            }
        }
        BleedStacks-=IndependentBleedTimes.RemoveAll([Now](const FBleedWindow& Wound){return Wound.ExpiresAt<=Now;});
        if(BleedStacks==0)BleedTick=0.f;
        SyncBleedDeadline();
        if(BleedStacks!=Before)
        {
            auto* Display=UStatusEffectsComponent::GetOrCreate(GetOwner());
            if(BleedStacks>0)Display->SetTimed(TEXT("bleed"),BleedTime,BleedStacks);else Display->Remove(TEXT("bleed"));
        }
    }
    if(!Burns.IsEmpty())
    {
        BurnTick-=Delta;for(auto& B:Burns)B.Remaining-=Delta;
        const int32 Before=Burns.Num();Burns.RemoveAll([](const auto& B){return B.Remaining<=0;});
        if(Burns.IsEmpty())BurnTick=0;
        else while(BurnTick<=0)
        {
            float OtherDamage=0;AActor* OtherSource=nullptr;
            TMap<TWeakObjectPtr<AActor>,float> OilDamage;
            for(const auto& B:Burns)
            {
                if(B.bOil){OilDamage.FindOrAdd(B.Source)+=B.Damage;continue;}
                OtherDamage+=B.Damage;if(!OtherSource)OtherSource=B.Source.Get();
            }
            if(OtherDamage>0)Apply(OtherDamage,OtherSource,UBurnStatusMagicDamage::StaticClass());
            for(const auto& Entry:OilDamage)
            {
                const float Applied=Apply(Entry.Value,Entry.Key.Get(),UVillageOilDamage::StaticClass());
                if(Applied>0.f && GetOwner())
                    if(const auto* Combat=GetOwner()->FindComponentByClass<UMonsterCombatComponent>())
                    {
                        const bool bKilled=Combat->IsDead() || GetOwner()->IsActorBeingDestroyed();
                        VillageDefenseCombat::BroadcastDamageNumber(GetWorld(),GetOwner(),GetOwner()->GetActorLocation(),Applied,Applied,false,bKilled);
                    }
            }
            BurnTick+=BurnInterval;
        }
        if(const int32 After=Burns.Num();After!=Before) // 层数变化才重发布；剩余时间由卡片 End 自然倒数
        {
            auto* Display=UStatusEffectsComponent::GetOrCreate(GetOwner());
            if(After==0)Display->Remove(TEXT("burn"));
            else{float Longest=0;for(const auto& B:Burns)Longest=FMath::Max(Longest,B.Remaining);Display->SetTimed(TEXT("burn"),Longest,After);}
        }
    }
    else if(BurnTick!=0)BurnTick=0;
    if(MineTime>0)
    {
        MineTime-=Delta;MineTick-=Delta;
        while(MineTime>0&&MineTick<=0)
        {
            float Health=0,MaxHealth=0;OwnerHealth(Health,MaxHealth);
            // 旧口径：每秒结算 floor(maxHp*0.005) 魔法伤害，不足 1 也保底 0.1（<1 会被防御下限吸收为 0，不强制保底 1）。
            if(MaxHealth>0&&Health>0)Apply(FMath::Max(.1f,FMath::FloorToFloat(MaxHealth*.005f)),nullptr,UStatusMagicDamage::StaticClass());
            MineTick+=1;
        }
        if(MineTime<=0)
        {MineTime=0;MineTick=0;UStatusEffectsComponent::GetOrCreate(GetOwner())->Remove(TEXT("minePoison"));}
    }
}

void UCombatStatusFormula::AddChill(int32 Stacks,float Seconds,bool bRefreshDuration)
{
    if(!GetOwner()->HasAuthority()||IsImmune()||FrozenTime>0||Stacks<=0||Seconds<=0)return;
    Seconds=ScaleDebuffSeconds(Seconds);
    ChillStacks+=Stacks;ChillTime=FMath::Min(15.f,bRefreshDuration?FMath::Max(ChillTime,Seconds):ChillTime+Seconds);
    // Keep the slowing stacks; an immune freeze attempt is not queued for landing.
    if(ChillStacks>=CombatChill::FreezeThreshold&&!CombatControl::IsImmune(GetOwner()))
    {
        ChillStacks-=CombatChill::FreezeCost;FrozenTime=Seconds;
        InterruptOwnerActions(Seconds);
        UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("frozen"),Seconds,1);
    }
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("chill"),ChillTime,ChillStacks);
}
void UCombatStatusFormula::AddFreeze(float Seconds)
{
    if(!GetOwner()->HasAuthority()||IsImmune()||CombatControl::IsImmune(GetOwner())||Seconds<=0.f)return;
    Seconds=ScaleDebuffSeconds(Seconds);
    FrozenTime=FMath::Max(FrozenTime,Seconds);
    InterruptOwnerActions(Seconds);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("frozen"),FrozenTime,1);
}
bool UCombatStatusFormula::TryApplyElementalArrowFreeze(float FreezeSeconds,float CooldownSeconds)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||!GetWorld()||FreezeSeconds<=0.f||IsImmune()||CombatControl::IsImmune(GetOwner()))return false;
    const double Now=GetWorld()->GetTimeSeconds();
    if(Now<ElementalFreezeCooldownUntil)return false;
    ElementalFreezeCooldownUntil=Now+FMath::Max(0.f,CooldownSeconds);
    AddFreeze(FreezeSeconds);
    return true;
}
void UCombatStatusFormula::ConsumeFrostForShatter(int32 ChillCost)
{
    if(!GetOwner()->HasAuthority())return;
    auto* Display=UStatusEffectsComponent::GetOrCreate(GetOwner());
    if(FrozenTime>0.f)
    {
        FrozenTime=0.f;
        if(Display)Display->Remove(TEXT("frozen"));
        return;
    }
    if(ChillCost>0&&ChillTime>0.f&&ChillStacks>0)
    {
        ChillStacks=FMath::Max(0,ChillStacks-ChillCost);
        if(ChillStacks<=0){ChillStacks=0;ChillTime=0.f;if(Display)Display->Remove(TEXT("chill"));}
        else if(Display)Display->SetTimed(TEXT("chill"),ChillTime,ChillStacks);
    }
}
bool UCombatStatusFormula::AddElectrified(int32 Stacks,float Seconds,int32 OverloadThreshold,float BonusPerStack,int32 RetainedStacks)
{
    if(IsImmune()||Stacks<=0||Seconds<=0)return false;
    Seconds=ScaleDebuffSeconds(Seconds);
    ElectrifiedStacks+=Stacks;ElectrifiedTime=FMath::Min(15.f,ElectrifiedTime+Seconds);ElectrifiedBonus=FMath::Max(ElectrifiedBonus,BonusPerStack);
    auto* Display=UStatusEffectsComponent::GetOrCreate(GetOwner());
    if(ElectrifiedStacks>=FMath::Max(1,OverloadThreshold))
    {
        ElectrifiedStacks=FMath::Clamp(RetainedStacks,0,FMath::Max(0,OverloadThreshold-1));
        if(ElectrifiedStacks>0)Display->SetTimed(TEXT("electrified"),ElectrifiedTime,ElectrifiedStacks);
        else {ElectrifiedTime=0;Display->Remove(TEXT("electrified"));}
        return true;
    }
    Display->SetTimed(TEXT("electrified"),ElectrifiedTime,ElectrifiedStacks);return false;
}
int32 UCombatStatusFormula::ConsumeElectrified(int32 RetainedStacks)
{
    const int32 Prior=ElectrifiedCount();
    if(Prior<=0)return 0;
    auto* Display=GetOwner()->FindComponentByClass<UStatusEffectsComponent>();
    const int32 Keep=FMath::Clamp(RetainedStacks,0,FMath::Max(0,Prior-1));
    if(Keep>0)
    {
        ElectrifiedStacks=Keep;
        if(Display)Display->SetTimed(TEXT("electrified"),FMath::Max(.5f,ElectrifiedTime),ElectrifiedStacks);
    }
    else
    {
        ElectrifiedStacks=0;ElectrifiedTime=0.f;
        if(Display)Display->Remove(TEXT("electrified"));
    }
    return Prior;
}
void UCombatStatusFormula::AddHaste(int32 Stacks,float Seconds)
{
    if(IsImmune()||Stacks<=0||Seconds<=0)return;HasteStacks=FMath::Min(10,HasteStacks+Stacks);HasteTime+=Stacks*Seconds;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("haste"),HasteTime,HasteStacks);
}
void UCombatStatusFormula::RefreshHaste(int32 TargetStacks,float Seconds)
{
    if(IsImmune()||TargetStacks<=0||Seconds<=0)return;
    HasteStacks=FMath::Max(HasteStacks,FMath::Min(10,TargetStacks));
    HasteTime=FMath::Max(HasteTime,Seconds);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("haste"),HasteTime,HasteStacks);
}
int32 UCombatStatusFormula::BerserkCount() const
{
    if(BerserkStacks<=0||!GetWorld())return 0;
    if(const auto* Health=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return 0;
    const double Overdue=GetWorld()->GetTimeSeconds()-BerserkDecayAt;
    const int32 Lost=Overdue>=0.?FMath::Min(BerserkStacks,1+FMath::FloorToInt(Overdue/BerserkPeriod)):0;
    return BerserkStacks-Lost;
}
float UCombatStatusFormula::BerserkRemaining() const
{
    if(BerserkCount()<=0)return 0.f;
    const double Now=GetWorld()->GetTimeSeconds();
    const double Overdue=Now-BerserkDecayAt;
    const double Next=Overdue>=0.?BerserkDecayAt+(1+FMath::FloorToInt(Overdue/BerserkPeriod))*BerserkPeriod:BerserkDecayAt;
    return FMath::Max(0.f,float(Next-Now));
}
void UCombatStatusFormula::AdvanceBerserk()
{
    if(BerserkStacks<=0||!GetWorld())return;
    const int32 Before=BerserkStacks,Now=BerserkCount();
    if(Before==Now)return;
    BerserkDecayAt+=(Before-Now)*BerserkPeriod;BerserkStacks=Now;
    if(Now==0)BerserkDecayAt=0.;
    UStatusEffectsComponent::Notify(GetOwner());
}
void UCombatStatusFormula::AddBerserk(float SpeedPerStack,float DecaySeconds,int32 StackLimit)
{
    if(!GetOwner()->HasAuthority()||IsImmune()||!GetWorld()||SpeedPerStack<=0.f||DecaySeconds<=0.f||StackLimit<=0)return;
    if(const auto* Health=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return;
    AdvanceBerserk();
    if(BerserkStacks==0)
    {
        BerserkPeriod=DecaySeconds;BerserkSpeedPerStack=SpeedPerStack;BerserkLimit=StackLimit;
        BerserkDecayAt=GetWorld()->GetTimeSeconds()+BerserkPeriod;
    }
    if(BerserkStacks>=BerserkLimit)return;
    ++BerserkStacks;UStatusEffectsComponent::Notify(GetOwner());
}
void UCombatStatusFormula::AddChainSpell(int32 MaxStacks,float Seconds)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||MaxStacks<=0||Seconds<=0.f)return;
    if(const auto* Health=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return;
    ChainStacks=FMath::Min(MaxStacks,ChainSpellStacks()+1);
    ChainTime=Seconds;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("chainSpell"),ChainTime,ChainStacks);
    GetOwner()->ForceNetUpdate();
}
void UCombatStatusFormula::AddCrownArcStride(float SpeedPerStack,float Seconds,int32 MaxStacks)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||!GetWorld()||SpeedPerStack<=0.f||Seconds<=0.f||MaxStacks<=0)return;
    if(const auto* Health=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return;
    CrownArcStrideStacks=FMath::Min(MaxStacks,CrownArcStrideCount()+1);
    CrownArcStridePerStack=SpeedPerStack;
    CrownArcStrideEndsAt=GetWorld()->GetTimeSeconds()+Seconds;
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("crownArcStride"),Seconds,CrownArcStrideStacks);
    GetOwner()->ForceNetUpdate();
}
int32 UCombatStatusFormula::CrownArcStrideCount() const
{
    if(CrownArcStrideStacks<=0||!GetWorld()||GetWorld()->GetTimeSeconds()>=CrownArcStrideEndsAt)return 0;
    if(const auto* Health=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return 0;
    return CrownArcStrideStacks;
}
float UCombatStatusFormula::CrownArcStrideRemaining() const
{
    return CrownArcStrideCount()>0?FMath::Max(0.f,float(CrownArcStrideEndsAt-GetWorld()->GetTimeSeconds())):0.f;
}
float UCombatStatusFormula::CrownArcStrideMovementMultiplier() const
{
    const int32 Count=CrownArcStrideCount();
    return Count>0?1.f+float(Count)*CrownArcStridePerStack:1.f;
}
void UCombatStatusFormula::AddCrownLeafWard(float Reduction,float Seconds)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||!GetWorld()||Reduction<=0.f||Seconds<=0.f)return;
    if(const auto* Health=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return;
    const bool bActive=CrownLeafWardRemaining()>0.f;
    CrownLeafWardReduction=bActive?FMath::Max(CrownLeafWardReduction,FMath::Clamp(Reduction,0.f,.75f)):FMath::Clamp(Reduction,0.f,.75f);
    CrownLeafWardEndsAt=FMath::Max(bActive?CrownLeafWardEndsAt:0.,GetWorld()->GetTimeSeconds()+Seconds);
    UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("crownLeafWard"),CrownLeafWardRemaining(),1);
    GetOwner()->ForceNetUpdate();
}
float UCombatStatusFormula::CrownLeafWardRemaining() const
{
    return GetWorld()?float(FMath::Max(0.,CrownLeafWardEndsAt-GetWorld()->GetTimeSeconds())):0.f;
}
float UCombatStatusFormula::CrownLeafWardDamageMultiplier() const
{
    return CrownLeafWardRemaining()>0.f?FMath::Clamp(1.f-CrownLeafWardReduction,.25f,1.f):1.f;
}
void UCombatStatusFormula::ArmCrownManaRefund(float ManaAmount)
{
    PendingCrownManaRefund=FMath::Max(0.f,ManaAmount);
}
float UCombatStatusFormula::ConsumeCrownManaRefund()
{
    const float Amount=PendingCrownManaRefund;
    PendingCrownManaRefund=0.f;
    return Amount;
}
void UCombatStatusFormula::ClearCrownManaRefund()
{
    PendingCrownManaRefund=0.f;
}
bool UCombatStatusFormula::TryConsumeCrownReleaseDebounce(double MinIntervalSeconds)
{
    if(!GetWorld())return false;
    const double Now=GetWorld()->GetTimeSeconds();
    if(Now-LastCrownReleaseAt<MinIntervalSeconds)return false;
    LastCrownReleaseAt=Now;
    return true;
}
static bool TryConsumeTimestampCooldown(const UWorld* World,double& LastAt,double Seconds)
{
    if(!World)return false;
    const double Now=World->GetTimeSeconds();
    if(Now-LastAt<FMath::Max(0.,Seconds))return false;
    LastAt=Now;
    return true;
}
bool UCombatStatusFormula::TryConsumePendantChillCooldown(double Seconds)
{return TryConsumeTimestampCooldown(GetWorld(),LastPendantChillAt,Seconds);}
bool UCombatStatusFormula::TryConsumePendantWeaknessCooldown(double Seconds)
{return TryConsumeTimestampCooldown(GetWorld(),LastPendantWeaknessAt,Seconds);}
bool UCombatStatusFormula::TryConsumePendantThunderCooldown(double Seconds)
{return TryConsumeTimestampCooldown(GetWorld(),LastPendantThunderAt,Seconds);}
bool UCombatStatusFormula::TryConsumePendantFlameGroundCooldown(double Seconds)
{return TryConsumeTimestampCooldown(GetWorld(),LastPendantFlameGroundAt,Seconds);}
bool UCombatStatusFormula::TryConsumePendantStaminaCooldown(double Seconds)
{return TryConsumeTimestampCooldown(GetWorld(),LastPendantStaminaAt,Seconds);}
bool UCombatStatusFormula::CanPendantSelfCleanse(double Seconds) const
{return GetWorld()&&(GetWorld()->GetTimeSeconds()-LastPendantSelfCleanseAt>=FMath::Max(0.,Seconds));}
void UCombatStatusFormula::MarkPendantSelfCleansed()
{if(GetWorld())LastPendantSelfCleanseAt=GetWorld()->GetTimeSeconds();}
bool UCombatStatusFormula::CanPendantAllyCleanse(double Seconds) const
{return GetWorld()&&(GetWorld()->GetTimeSeconds()-LastPendantAllyCleanseAt>=FMath::Max(0.,Seconds));}
void UCombatStatusFormula::MarkPendantAllyCleansed()
{if(GetWorld())LastPendantAllyCleanseAt=GetWorld()->GetTimeSeconds();}
// 赌注使用绝对游戏时间，命中与状态 Tick 的先后不改变到期语义。
int32 UCombatStatusFormula::WagerCount() const
{
    if(WagerStacks<=0||!GetWorld()||GetWorld()->GetTimeSeconds()>=WagerEndsAt)return 0;
    if(const auto* Health=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return 0;
    return WagerStacks;
}
float UCombatStatusFormula::WagerRemaining() const
{return WagerCount()>0?FMath::Max(0.f,float(WagerEndsAt-GetWorld()->GetTimeSeconds())):0.f;}
void UCombatStatusFormula::AddWager(float BonusPerStack,float Seconds,int32 StackLimit)
{
    if(!GetOwner()->HasAuthority()||IsImmune()||!GetWorld()||BonusPerStack<=0.f||Seconds<=0.f||StackLimit<=0)return;
    if(const auto* Health=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return;
    WagerStacks=FMath::Min(StackLimit,WagerCount()+1);
    WagerPeriod=Seconds;WagerBonusPerStack=BonusPerStack;WagerEndsAt=GetWorld()->GetTimeSeconds()+Seconds;
    UStatusEffectsComponent::Notify(GetOwner());
}
void UCombatStatusFormula::ConsumeWager()
{
    WagerStacks=0;WagerEndsAt=0.;UStatusEffectsComponent::Notify(GetOwner());
}
int32 UCombatStatusFormula::ComposureCount() const
{
    if(ComposureStacks<=0||!GetWorld()||GetWorld()->GetTimeSeconds()>=ComposureEndsAt)return 0;
    if(const auto* Health=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return 0;
    return ComposureStacks;
}
float UCombatStatusFormula::ComposureRemaining() const
{return ComposureCount()>0?FMath::Max(0.f,float(ComposureEndsAt-GetWorld()->GetTimeSeconds())):0.f;}
void UCombatStatusFormula::AddComposure(float StabilityPerStack,float RecoilReductionPerStack,float Seconds,int32 StackLimit)
{
    if(!GetOwner()->HasAuthority()||IsImmune()||!GetWorld()||StabilityPerStack<=0.f||RecoilReductionPerStack<=0.f||Seconds<=0.f||StackLimit<=0)return;
    if(const auto* Health=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return;
    ComposureStacks=FMath::Min(StackLimit,ComposureCount()+1);
    ComposurePeriod=Seconds;ComposureStabilityPerStack=StabilityPerStack;ComposureRecoilReductionPerStack=RecoilReductionPerStack;
    ComposureEndsAt=GetWorld()->GetTimeSeconds()+Seconds;
    UStatusEffectsComponent::Notify(GetOwner());
}
void UCombatStatusFormula::ClearComposure()
{
    ComposureStacks=0;ComposureEndsAt=0.;UStatusEffectsComponent::Notify(GetOwner());
}
void UCombatStatusFormula::ConsumeChainSpell()
{
    // Rolling Heat Crown chain stacks persist across casts until expiry or PurgeTransient.
}
void UCombatStatusFormula::ShowProcTile(FName Type,float Seconds)
{if(Seconds>0)UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(Type,Seconds,1);}
void UCombatStatusFormula::PurgeTransient()
{
    if(auto* P=GetOwner()->FindComponentByClass<UMaggotPoisonComponent>();P&&P->Stacks>0)P->ClearPoison();
    if(auto* P=GetOwner()->FindComponentByClass<UColdSteelPoisonComponent>();P&&P->GetStacks()>0)P->ClearPoison();
    if(auto* Mark=GetOwner()->FindComponentByClass<UIlluminationMarkComponent>()){Mark->ClearCalibration();Mark->Clear();}
    if(auto* Guard=GetOwner()->FindComponentByClass<UTangDaoGuardComponent>())Guard->ClearTransient();
    if (auto* Mist = GetOwner()->FindComponentByClass<USlagMistViewComponent>()) Mist->ClearBlindness();
    if(auto* Infection=GetOwner()->FindComponentByClass<UProgressiveInfectionComponent>())Infection->Cure();
    ChillStacks=HasteStacks=ChainStacks=ElectrifiedStacks=CorrosionStacks=VulnerabilityStacks=BleedStacks=0;
    IndependentBleedTimes.Reset();RollingBleedTime=BleedTick=0.f;
    BerserkStacks=0;BerserkDecayAt=0.;
    WagerStacks=0;WagerEndsAt=0.;
    ComposureStacks=0;ComposureEndsAt=0.;
    TigerRoarBonus=0.f;TigerRoarEndsAt=0.;
    WeaknessStacks=0;WeaknessEndsAt=0.;
    CriticalVulnerabilityStacks=0;CriticalVulnerabilityEndsAt=0.;
    PhysicalVulnerabilityBonus=0.f;PhysicalVulnerabilityEndsAt=0.;
    FireVulnerabilityBonus=0.f;FireVulnerabilityEndsAt=0.;
    IceWallCoverReduction=0.f;IceWallCoverEndsAt=0.;
    FrostBastionReduction=0.f;FrostBastionEndsAt=0.;
    ThunderJudgmentWardReduction=0.f;ThunderJudgmentWardEndsAt=0.;
    ShieldChargeWardReduction=0.f;ShieldChargeWardEndsAt=0.;
    ShieldChargeMomentumEndsAt=0.;ShieldChargeMomentumDamage=0.f;ShieldChargeMomentumToughness=0.f;ShieldChargeMomentumAttackSpeedBonus=0.f;
    ShieldChargeMomentumConsumedSerial=0;ShieldChargeMomentumConsumedUntil=0.;ShieldChargeMomentumConsumedDamage=0.f;ShieldChargeMomentumConsumedToughness=0.f;
    ShieldSlamAegisShield=0.f;ShieldSlamAegisEndsAt=0.;
    ShieldSlamParryCounterEndsAt=0.;ShieldSlamParryCounterDamage=0.f;ShieldSlamParryCounterToughness=0.f;
    ShieldSlamSwiftEndsAt=0.;ShieldSlamSwiftSpeedBonus=0.f;
    ShieldSlamBastionEndsAt=0.;ShieldSlamBastionGuardStamReduction=0.f;ShieldSlamBastionParryBonus=0.f;
    ShieldThrowFlightWardEndsAt=0.;ShieldThrowFlightWardReduction=0.f;
    ShieldThrowSynergyEndsAt=0.;ShieldThrowSynergySpeedBonus=0.f;ShieldThrowSynergyDamageBonus=0.f;
    ShieldThrowDuelistTempoEndsAt=0.;
    ThunderJudgmentResonanceEndsAt=0.;ThunderJudgmentResonanceChargeSpeed=.5f;ThunderJudgmentResonanceCallRadius=450.f;
    JudgmentFreeHeavyEndsAt=0.;
    CrownArcStrideEndsAt=0.;CrownArcStrideStacks=0;CrownArcStridePerStack=.05f;
    CrownLeafWardEndsAt=0.;CrownLeafWardReduction=0.f;
    PendingCrownManaRefund=0.f;LastCrownReleaseAt=-10.;
    LastPendantChillAt=LastPendantWeaknessAt=LastPendantThunderAt=LastPendantFlameGroundAt=-100.;
    LastPendantStaminaAt=LastPendantSelfCleanseAt=LastPendantAllyCleanseAt=-100.;
    ClearHolyAegis(false);
    if(ArmorCorrosionStacks>0)ClearArmorCorrosion();
    if(ScorchArmorShredStacks>0)ClearScorchArmorShred();
    if(auto* Seal=GetOwner()->FindComponentByClass<UAncientBreakingSealComponent>())Seal->Clear();
    if(auto* Astral=GetOwner()->FindComponentByClass<UAstralCrystalMarkComponent>())Astral->Clear();
    ChillTime=HasteTime=ChainTime=ElectrifiedTime=CorrosionTime=VulnerabilityTime=BleedTime=BurnTick=0;
    if(auto* Lease=GetOwner()->FindComponentByClass<UHandBrainGripLease>())Lease->Release();
    FrozenTime=StunTime=BindTime=SlowTime=WaxTime=WeaponHasteTime=PetrifyTime=MarkedTime=InspireTime=0;
    ExhaustionTime=MagicInspirationTime=0.f;
    CamelTime=ImmuneTime=MineTime=MineTick=RuneVulnerabilityTime=RiposteTime=ShredTime=WardTime=0;
    Ward=1;SlowPct=WaxPct=CamelReduction=0;WeaponHasteMul=InspireSpeed=InspireAtk=1;MarkedValue=.15f;
    Burns.Empty();BleedSource.Reset();BleedSurface.Reset();BleedBone=NAME_None;BleedTick=0;Drones.Empty();
    if(auto* Display=GetOwner()->FindComponentByClass<UStatusEffectsComponent>())
        for(FName Type:{TEXT("chill"),TEXT("frozen"),TEXT("haste"),TEXT("chainSpell"),TEXT("electrified"),TEXT("corrosion"),
            TEXT("bleed"),TEXT("burn"),TEXT("stun"),TEXT("bind"),TEXT("slow"),TEXT("exhaustion"),TEXT("waxSealSlow"),TEXT("weaponHaste"),
            TEXT("petrified"),TEXT("marked"),TEXT("inspire"),TEXT("camelFright"),TEXT("weakness"),TEXT("criticalVulnerability"),TEXT("statusImmune"),TEXT("minePoison"),
            TEXT("droneVulnerability"),TEXT("holyWard"),TEXT("holyAegis"),TEXT("holyRenewal"),TEXT("runeMagicVulnerability"),TEXT("riposteInspiration"),TEXT("magicInspiration"),TEXT("tigerRoar"),TEXT("physicalVulnerability"),TEXT("fireVulnerability"),TEXT("iceWallCover"),TEXT("frostBastion"),TEXT("thunderJudgmentWard"),TEXT("thunderJudgmentResonance"),TEXT("shieldChargeWard"),TEXT("shieldChargeMomentum"),TEXT("shieldSlamAegis"),TEXT("shieldSlamParryCounter"),TEXT("shieldSlamSwiftStride"),TEXT("shieldSlamBastion"),TEXT("shieldThrowFlightWard"),TEXT("shieldThrowSynergy"),TEXT("shieldThrowDuelistTempo"),TEXT("crownArcStride"),TEXT("crownLeafWard")})Display->Remove(Type);
    // In-place revival clears the actual controllers as well as their status
    // clocks. Their existing replication paths release the owning client too.
    if(auto* Fear=GetOwner()->FindComponentByClass<UHandBrainFearComponent>())Fear->Cleanse();
    if(auto* Lock=GetOwner()->FindComponentByClass<UPlayerGuardBreakComponent>())Lock->ClearTransient();
}
int32 UCombatStatusFormula::CleanseDebuffs(int32 Count)
{
    // 旧 holy-light-system.js:47-50 白名单顺序：poison→bleed→fear→chill→frozen→slow→waxSealSlow→bind→magicVulnerability→droneVulnerability→electrified。
    AActor* Owner=GetOwner();auto* Display=Owner->FindComponentByClass<UStatusEffectsComponent>();
    int32 Cleansed=0;
    auto Take=[&](){return Cleansed<Count;};
    auto Clear=[&](FName Tile){if(Display)Display->Remove(Tile);};
    if(Take())if(auto* Infection=Owner->FindComponentByClass<UProgressiveInfectionComponent>();Infection&&Infection->GetState().bActive){Infection->Cure();++Cleansed;}
    if(Take())
    {
        // One poison tile can represent two pools. A single cleanse should
        // remove both, without spending the next cleanse on the same tile.
        bool bRemoved=false;
        if(auto* P=Owner->FindComponentByClass<UMaggotPoisonComponent>();P&&P->Stacks>0){P->ClearPoison();bRemoved=true;}
        if(auto* P=Owner->FindComponentByClass<UColdSteelPoisonComponent>();P&&P->GetStacks()>0){P->ClearPoison();bRemoved=true;}
        if(bRemoved)++Cleansed;
    }
    if(Take())if(BleedStacks>0){BleedStacks=0;IndependentBleedTimes.Reset();RollingBleedTime=BleedTime=BleedTick=0;BleedSource.Reset();BleedSurface.Reset();BleedBone=NAME_None;Clear(TEXT("bleed"));++Cleansed;}
    if(Take()&&!Burns.IsEmpty()){Burns.Empty();BurnTick=0;Clear(TEXT("burn"));++Cleansed;}
    if(Take())if(auto* F=Owner->FindComponentByClass<UHandBrainFearComponent>();F&&F->Stacks>0){F->Cleanse();++Cleansed;}
    if(Take())if(ChillStacks>0||ChillTime>0){ChillStacks=0;ChillTime=0;Clear(TEXT("chill"));++Cleansed;}

    if(Take())if(FrozenTime>0){FrozenTime=0;Clear(TEXT("frozen"));++Cleansed;}
    if(Take())if(SlowTime>0){SlowTime=0;SlowPct=0;Clear(TEXT("slow"));++Cleansed;}
    if(Take())if(ExhaustionTime>0.f){ExhaustionTime=0.f;Clear(TEXT("exhaustion"));++Cleansed;}
    if(Take())if(WaxTime>0){WaxTime=0;WaxPct=0;Clear(TEXT("waxSealSlow"));++Cleansed;}
    if(Take())if(BindTime>0)
    {
        BindTime=0;Clear(TEXT("bind"));++Cleansed;
        if(auto* Lease=Owner->FindComponentByClass<UHandBrainGripLease>())Lease->Release();
    }
    if(Take())if(VulnerabilityStacks>0){VulnerabilityStacks=0;VulnerabilityTime=0;Clear(TEXT("magicVulnerability"));++Cleansed;}
    if(Take())if(!Drones.IsEmpty()){Drones.Empty();Clear(TEXT("droneVulnerability"));++Cleansed;}
    if(Take())if(ElectrifiedStacks>0||ElectrifiedTime>0){ElectrifiedStacks=0;ElectrifiedTime=0;Clear(TEXT("electrified"));++Cleansed;} // 旧口径：净化感电须硬置层数归零
    if (Take()) if (auto* Mist = Owner->FindComponentByClass<USlagMistViewComponent>(); Mist && Mist->BlindRemaining() > 0.f)
    { Mist->ClearBlindness(); ++Cleansed; }
    if(Take()&&TigerRoarRemaining()>0.f){TigerRoarBonus=0.f;TigerRoarEndsAt=0.;Clear(TEXT("tigerRoar"));++Cleansed;}
    if(Take()&&WeaknessCount()>0){ClearWeakness();++Cleansed;}
    if(Take()&&CriticalVulnerabilityCount()>0){ClearCriticalVulnerability();++Cleansed;}
    if(Take()&&ArmorCorrosionCount()>0){ClearArmorCorrosion();++Cleansed;}
    if(Take()&&ScorchArmorShredCount()>0){ClearScorchArmorShred();++Cleansed;}
    if(Take()&&PhysicalVulnerabilityRemaining()>0.f){PhysicalVulnerabilityBonus=0.f;PhysicalVulnerabilityEndsAt=0.;Clear(TEXT("physicalVulnerability"));++Cleansed;}
    if(Take()&&FireVulnerabilityRemaining()>0.f){FireVulnerabilityBonus=0.f;FireVulnerabilityEndsAt=0.;Clear(TEXT("fireVulnerability"));++Cleansed;}
    if(Take()&&BreakingSealRemaining()>0.f){if(auto* Seal=GetOwner()->FindComponentByClass<UAncientBreakingSealComponent>())Seal->Clear();++Cleansed;}
    if(Take())if(auto* Astral=GetOwner()->FindComponentByClass<UAstralCrystalMarkComponent>();Astral&&Astral->StackCount()>0){Astral->Clear();++Cleansed;}
    if(Take())if(auto* V=Owner->FindComponentByClass<UIlluminationMarkComponent>();V&&V->HasCalibration()){V->ClearCalibration();++Cleansed;}
    if(Take()&&MarkedTime>0.f)
    {
        MarkedTime=0.f;MarkedValue=.15f;
        Clear(TEXT("marked"));
        ++Cleansed;
    }
    if(Take()&&UIlluminationMarkComponent::IsMarked(Owner)){Owner->FindComponentByClass<UIlluminationMarkComponent>()->Clear();++Cleansed;}
    if(Cleansed>0&&Owner&&Owner->HasAuthority())Owner->ForceNetUpdate();
    return Cleansed;
}
void UCombatStatusFormula::ClearAllDebuffs()
{
    AActor* Owner=GetOwner();
    if(!Owner||!Owner->HasAuthority())return;
    CleanseDebuffs(999);
    auto* Display=Owner->FindComponentByClass<UStatusEffectsComponent>();
    auto Clear=[&](FName Tile){if(Display)Display->Remove(Tile);};
    if(StunTime>0.f){StunTime=0.f;Clear(TEXT("stun"));}
    if(PetrifyTime>0.f){PetrifyTime=0.f;Clear(TEXT("petrified"));}
    if(MarkedTime>0.f){MarkedTime=0.f;MarkedValue=.15f;Clear(TEXT("marked"));}
    if(CamelTime>0.f){CamelTime=0.f;CamelReduction=0.f;Clear(TEXT("camelFright"));}
    if(MineTime>0.f){MineTime=0.f;MineTick=0.f;Clear(TEXT("minePoison"));}
    if(CorrosionTime>0.f||CorrosionStacks>0){CorrosionTime=0.f;CorrosionStacks=0;Clear(TEXT("corrosion"));}
    if(ShredTime>0.f){ShredTime=0.f;Shred=0.f;}
    if(RuneVulnerabilityTime>0.f){RuneVulnerabilityTime=0.f;RuneVulnerability=0.f;Clear(TEXT("runeMagicVulnerability"));}
    Owner->ForceNetUpdate();
}
