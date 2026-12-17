#include "ColdSteelPlayerState.h"
#include "../FPSGAMECharacter.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/AKMRedRidge.h"
#include "../Weapons/M4FrostArcane.h"
#include "../Weapons/M4EnergyAccelerator.h"
#include "../Weapons/ASH12EclipseComponent.h"
#include "../Weapons/ASH12Eclipse.h"
#include "../Weapons/M4EnergyAcceleratorComponent.h"
#include "../Weapons/HK416SilentHunterPulseComponent.h"
#include "../Weapons/HK416HeavyHydraulic.h"
#include "../Weapons/HK416HeavyHydraulicComponent.h"
#include "../Weapons/M16AstralOrrery.h"
#include "../Weapons/SniperSuppressorAssets.h"
#include "../Weapons/WeaponShotNoise.h"
#include "../Weapons/TubeShotgunAssets.h"
#include "../Weapons/WeaponReloadStages.h"
#include "../Weapons/ColdSteelEnchantmentCombat.h"
#include "../Weapons/Saiga12KWeaponAssets.h"
#include "../Skills/LightningHasteSpeed.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"

double AColdSteelPlayerState::FastestAuthorityFireInterval(const AFPSGAMECharacter* Pawn) const
{
    if(!Pawn)return .01;
    // Base stats and turbo entitlement are authoritative; remote trigger-held
    // and ramp presentation clocks are not. Admit the fastest allowed endpoint.
    if(Pawn->IsHK416Weapon()&&UHK416HeavyHydraulicComponent::IsHeavyPierceActiveFor(Pawn))
        return static_cast<double>(HK416HeavyHydraulic::HeavyPierceFireInterval)*0.92;
    const auto& Ramp=Pawn->TurboRampParams;
    const double Turbo=FMath::Min(ColdSteelCombat::TurboIntervalMultiplier(Ramp,0.),
        ColdSteelCombat::TurboIntervalMultiplier(Ramp,Ramp.Seconds));
    double Interval=FMath::Max(.001,double(Pawn->FireInterval))*Turbo;
    if(Pawn->IsSaiga12KWeapon())Interval=FMath::Max(double(Saiga12KWeaponAssets::MinimumAttackInterval),Interval);
    if(Pawn->IsTubeShotgunWeapon())Interval=FMath::Max(TubeShotgunAssets::MinimumInterval(Pawn->ActiveInventoryWeaponDefinition),Interval);
    return Interval/LightningHaste::ActionSpeed(Pawn);
}

void AColdSteelPlayerState::RecordAuthorityShotRecovery(APawn* Pawn,double Seconds)
{
    const double Until=GetWorld()->GetTimeSeconds()+FMath::Max(0.,Seconds);
    AuthorityShotRecoveryUntil=AuthorityShotRecoveryPawn.Get()==Pawn?FMath::Max(AuthorityShotRecoveryUntil,Until):Until;
    AuthorityShotRecoveryPawn=Pawn;
}

bool AColdSteelPlayerState::IsGenericFirearm(const FColdSteelItem& Item) const
{
    const auto* G=GetGameInstance()?GetGameInstance()->GetSubsystem<UGunsmithSystem>():nullptr;
    return ColdSteelInventory::Text(Item,TEXT("category")).StartsWith(TEXT("weapon"))
        &&!ColdSteelInventory::IsMeleeWeapon(Item)&&!ColdSteelInventory::IsBow(Item)
        &&!ColdSteelInventory::IsDualPistol(Item)&&!SniperSuppressorAssets::SupportsZhiming(Item.Definition)
        &&!TubeShotgunAssets::Supports(Item.Definition)&&G&&!G->IsStaff(Item.Definition)&&!G->IsTool(Item.Definition)&&!G->IsShield(Item.Definition);
}

void AColdSteelPlayerState::ServerRememberGenericLaunch_Implementation(APawn* SourcePawn,const FString& Instance,uint32 Sequence,int32 Rounds)
{
    auto* Pawn=Cast<AFPSGAMECharacter>(GetPawn());
    if(!HasAuthority()||!Pawn||Pawn!=SourcePawn||!ShadowModel||!Sequence)return;
    if(GenericLaunchPawn.Get()!=Pawn)
    {GenericLaunches.Reset();LastGenericLaunchSequence=0;GenericLaunchReadyAt=0.;GenericLaunchTokenAt=0.;GenericLaunchTokens=6.f;GenericLaunchPawn=Pawn;}
    if(LastGenericLaunchSequence&&int32(Sequence-LastGenericLaunchSequence)<=0)return;
    // Rejected IDs cannot later be resurrected after cancelling food use.
    LastGenericLaunchSequence=Sequence;
    const auto* Item=ShadowModel->Equipped();
    const auto* Health=Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
    const double Now=GetWorld()->GetTimeSeconds();
    if(!Item||!IsGenericFirearm(*Item)||Item->InstanceId!=Instance||Instance!=Pawn->GetActiveWeaponInstance()
        ||!Health||Health->IsDead()||HasAuthorityConsumableReservation(Pawn)||!PendingCastSkill.IsNone()
        ||Pawn->IsCastBlockingLeftHandAction()||Pawn->IsTraversing()||Pawn->IsDodging()||Pawn->IsSliding()
        ||WeaponReloadStages::NeedsCycle(*Item)
        ||Rounds<1||Rounds>Pawn->GetMagazineCapacity())return;
    // Match the existing generic ammo ledger: a completed reload can be newer
    // than the shadow item upload. Registration must not require that upload.
    const auto* G=GetGameInstance()->GetSubsystem<UGunsmithSystem>();
    const auto Installed=G?G->Installed(*Item):TMap<FString,FString>();
    const int32 Capacity=G?FMath::Clamp(G->CalculateItem(*Item,Installed).Capacity,0,1000):Pawn->GetMagazineCapacity();
    const auto* Ledger=ServerGunLedgers.Find(Instance);
    int32 Available=Ledger&&Ledger->Magazine>=0?Ledger->Magazine:Item->Magazine;
    if(Available<=0&&Ledger&&Now>=Ledger->ReloadReadyAt)Available=Capacity;
    const bool bEnergyBody=M4EnergyAccelerator::IsInstalledParts(Item->Definition,Installed);
    auto* EnergyComp=bEnergyBody?Pawn->FindComponentByClass<UM4EnergyAcceleratorComponent>():nullptr;
    const bool bEnergySemi=bEnergyBody&&EnergyComp&&EnergyComp->IsSemiAutoMode();
    const bool bAstralVolley=M16AstralOrrery::IsInstalledParts(Item->Definition,Installed);
    auto* Solar=ASH12Eclipse::IsSelected(Item->Definition,Installed)?Pawn->FindComponentByClass<UASH12EclipseComponent>():nullptr;
    if(Solar && Solar->Explosive() && Rounds!=1)return;
    const bool bAllowFullMag=Pawn->ConvergenceParams.Enabled||bEnergySemi;
    if(Rounds>Available)return;
    if(bEnergySemi)
    {
        if(Rounds!=Available)return;
    }
    else if(bAstralVolley)
    {
        const int32 ExpectedRounds=Pawn->ConvergenceParams.Enabled
            ?Available
            :FMath::Min(M16AstralOrrery::VolleyBulletCount,Available);
        if(Rounds!=ExpectedRounds)return;
    }
    else if(Rounds>1&&(!bAllowFullMag||Rounds!=Available))return;
    const double Interval=FMath::Max(.001,FastestAuthorityFireInterval(Pawn));
    GenericLaunchTokens=FMath::Min(6.f,GenericLaunchTokens+float(FMath::Max(0.,Now-GenericLaunchTokenAt)/Interval));
    GenericLaunchTokenAt=Now;
    if(GenericLaunchTokens<1.f)return;
    for(auto It=GenericLaunches.CreateIterator();It;++It)
        if(It.Value().Pawn.Get()!=Pawn||Now>It.Value().Expires)It.RemoveCurrent();
    if(GenericLaunches.Num()>=1024)return;
    if(bEnergySemi&&EnergyComp&&!EnergyComp->ValidateAndConsumeServerCharge(Now))
        return;
    // An Eclipse wall impact can resolve without a replicated target and bypass
    // the ordinary hit receipt. Debit at launch, then let receipts reuse this ID.
    if(Solar && Solar->Explosive())
    {
        FString Reason;
        if(!ConsumeServerAmmo(Item,1,Now,Reason))return;
        auto& Paid=ServerGunLedgers.FindChecked(Instance);
        Paid.LastSequence=Sequence;
        Paid.LastServerAt=Now;
        Paid.AccountedFireSequences.Add(Sequence);
        for(auto It=Paid.AccountedFireSequences.CreateIterator();It;++It)
            if(static_cast<int32>(Sequence-*It)>256)It.RemoveCurrent();
    }
    GenericLaunchTokens-=1.f;
    if(auto* SHPulse=Pawn->FindComponentByClass<UHK416SilentHunterPulseComponent>())
        SHPulse->BreakHunterStealthAuthority();
    const bool bHeavyHydBody=HK416HeavyHydraulic::IsInstalledParts(Item->Definition,Installed);
    auto* HeavyHydComp=bHeavyHydBody?Pawn->FindComponentByClass<UHK416HeavyHydraulicComponent>():nullptr;
    const bool bHeavyPierceShot=HeavyHydComp&&HeavyHydComp->IsHeavyPierceActive();
    if(HeavyHydComp)HeavyHydComp->NotifyShotAuthority();
    auto& Launch=GenericLaunches.Add(Sequence);
    Launch.bHK416HeavyPierce=bHeavyPierceShot;
    Launch.bM16AstralVolley=bAstralVolley;
    Launch.Item=*Item;Launch.Item.Magazine=Available;Launch.Pawn=Pawn;Launch.Sequence=Sequence;Launch.Rounds=Rounds;Launch.At=Now;
    if(bEnergySemi&&EnergyComp)
    {
        Launch.bEnergySemiDischarge=true;
        Launch.EnergyChargeStacks=static_cast<uint8>(FMath::Clamp(EnergyComp->ConsumeStacksForSemiAutoShot(Sequence),0,M4EnergyAccelerator::MaxChargeStacks));
        EnergyComp->MulticastPlayDischargeBurst(Launch.EnergyChargeStacks);
    }
    Launch.ReadyAt=Now+Interval;GenericLaunchReadyAt=Launch.ReadyAt;
    const bool bSolarBurst=Solar && Solar->Launch(Sequence,ColdSteelSkills::Snapshot(Pawn,Item,true),Pawn->DamagePerShot);
    if(bSolarBurst || ASH12Eclipse::IsRose(Item->Definition,Installed)
        || (Item->Definition==AKMRedRidge::Weapon&&Installed.FindRef(AKMRedRidge::Slot)==AKMRedRidge::Id) || bHeavyPierceShot)
    {
        Launch.Trajectory=MakeShared<FGunTrajectory>();
        CaptureGunTrajectory(*Launch.Trajectory,Pawn,*Item,Interval);
    }
    static const auto* Scale=IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Ballistics.SpeedScale"));
    const float Speed=Pawn->ProjectileSpeedCM*(Scale?FMath::Clamp(Scale->GetFloat(),.05f,10.f):1.f);
    Launch.Expires=Now+FMath::Clamp(Pawn->TraceDistance/FMath::Max(1.f,Speed)+1.f,1.f,60.f);
    // Keep existing hit-ledger debit/critical-roll semantics; registration does
    // not debit ammo a second time or fabricate a client inventory receipt.
    ServerReportShotStamp_Implementation();
    if (Item->Definition == M4FrostArcane::Weapon && Installed.FindRef(M4FrostArcane::Slot) == M4FrostArcane::Id)
        M4FrostArcane::TryTriggerIceShardFromServerLaunch(Pawn, ShadowModel, *Item);
    if (!Pawn->IsLocallyControlled()) WeaponShotNoise::Report(Pawn, Item->Definition, Pawn->GetGunsmithMuzzle(), Pawn->IsMuzzleSuppressed());
}

void AColdSteelPlayerState::CreditRoseLineRounds(AFPSGAMECharacter* Shooter,const FString& Instance,int32 Rounds)
{
    if(!HasAuthority() || !IsValid(Shooter) || GetPawn()!=Shooter || !ShadowModel
        || Shooter->GetActiveWeaponInstance()!=Instance || Rounds<1 || Rounds>4)return;
    auto* Ledger=ServerGunLedgers.Find(Instance);
    const auto* Item=ShadowModel->Equipped();
    const auto* G=GetGameInstance()->GetSubsystem<UGunsmithSystem>();
    if(!Ledger || Ledger->Magazine<0 || !G || !Item || Item->InstanceId!=Instance
        || !ASH12Eclipse::IsRose(Item->Definition,G->Installed(*Item)))return;
    const int32 Capacity=Shooter->GetMagazineCapacity();
    if(Capacity<=0)return;
    Ledger->Magazine=FMath::Min(Capacity,Ledger->Magazine+Rounds);
    Ledger->ReloadReadyAt=0.;
    // The generic ledger charges confirmed sequences only. A client can have fired
    // misses since the last hit, so send a delta and clamp to its live counter too.
    ClientRoseLineRounds(Shooter,Instance,Rounds);
}

void AColdSteelPlayerState::ClientRoseLineRounds_Implementation(AFPSGAMECharacter* Shooter,const FString& Instance,int32 Rounds)
{
    if(!IsValid(Shooter) || Shooter!=GetPawn() || !Shooter->IsLocallyControlled())return;
    if(auto* Profile=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>())
        Profile->AddRoseLineRounds(Shooter,Instance,Rounds);
}

const AColdSteelPlayerState::FGenericLaunch* AColdSteelPlayerState::FindGenericLaunch(const FColdSteelNetHitReport& Report,const APawn* Pawn) const
{
    if(!Pawn||!Report.FireSequence||Report.AttackMeta!=0)return nullptr;
    const auto* Launch=GenericLaunches.Find(Report.FireSequence);
    return Launch&&Launch->Pawn.Get()==Pawn&&Launch->Item.InstanceId==Report.ItemInstance
        &&Launch->Item.Definition==Report.ItemDefinition&&Launch->Rounds==Report.ConvergenceRounds
        &&GetWorld()->GetTimeSeconds()<=Launch->Expires?Launch:nullptr;
}

void AColdSteelPlayerState::CaptureGunTrajectory(FGunTrajectory& Trajectory,AFPSGAMECharacter* Shooter,const FColdSteelItem& Item,double Interval)
{
    Trajectory.Eye=Shooter->GetPawnViewLocation();
    Trajectory.ViewForward=Shooter->GetBaseAimRotation().Vector();
    Trajectory.TraceRange=Shooter->TraceDistance;
    Trajectory.EffectiveRange=Shooter->EffectiveWeaponRangeCM;
    Trajectory.Interval=Interval;
    int32 BonusPierce = 0;
    if (Item.Definition == HK416HeavyHydraulic::Weapon && UHK416HeavyHydraulicComponent::IsHeavyPierceActiveFor(Shooter))
        BonusPierce = HK416HeavyHydraulic::HeavyPiercePenetrationTargets;
    Trajectory.MaxTargets=1+FMath::Max(0,ColdSteelCombat::Snapshot(Shooter,&Item).Piercing)+BonusPierce;
}

const AColdSteelPlayerState::FGunTrajectory* AColdSteelPlayerState::FindGunTrajectory(const FColdSteelNetHitReport& Report,const APawn* Pawn) const
{
    if(const auto* Sniper=FindM24Launch(Report,Pawn))return Sniper;
    const auto* Generic=FindGenericLaunch(Report,Pawn);
    return Generic?Generic->Trajectory.Get():nullptr;
}
