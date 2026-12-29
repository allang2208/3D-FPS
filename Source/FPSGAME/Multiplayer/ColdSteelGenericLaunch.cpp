#include "ColdSteelPlayerState.h"
#include "Misc/ScopeExit.h"
#include "../Weapons/QBZ191HeatComponent.h"
#include "../Weapons/AKMFireLanceKineticComponent.h"
#include "../Weapons/QBZ191VentComponent.h"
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
#include "../Weapons/HK416SilentHunter.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Weapons/HK416HeavyHydraulic.h"
#include "../Weapons/HK416HeavyHydraulicComponent.h"
#include "../Weapons/SuppressorAssets.h"
#include "../Weapons/VexHeavySuppressorComponent.h"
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
    if(Pawn->bUseQBZ191)
        if(const auto* Heat=Pawn->FindComponentByClass<UQBZ191HeatComponent>())
            Interval*=Heat->IntervalScale(Pawn->GetActiveWeaponInstance());
    if(Pawn->bUseQBZ191)
        if(const auto* Vent=Pawn->FindComponentByClass<UQBZ191VentComponent>())
            Interval*=Vent->IntervalScale(Pawn->GetActiveWeaponInstance());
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
    TickPistolAuthority();
    // Rejected IDs cannot later be resurrected after cancelling food use.
    LastGenericLaunchSequence=Sequence;
    // One acknowledgement per new request, including validation failures.
    ON_SCOPE_EXIT { SendGenericMagazine(Instance,Sequence); };
    const auto* Item=ShadowModel->Equipped();
    const auto* Health=Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
    const auto* G=GetGameInstance()->GetSubsystem<UGunsmithSystem>();
    const auto Installed=Item&&G?G->Installed(*Item):TMap<FString,FString>();
    const bool bFireLanceBody=Item&&UAKMFireLanceKineticComponent::Selected(Item->Definition,Installed);
    const double Now=GetWorld()->GetTimeSeconds();
    if(!Item||!G||!IsGenericFirearm(*Item)||Item->InstanceId!=Instance||Instance!=Pawn->GetActiveWeaponInstance()
        ||!Health||Health->IsDead()||HasAuthorityConsumableReservation(Pawn)||!PendingCastSkill.IsNone()
        ||Pawn->IsCastBlockingLeftHandAction()||Pawn->IsTraversing()||Pawn->IsDodging()||(Pawn->IsSliding()&&!bFireLanceBody)
        ||WeaponReloadStages::NeedsCycle(*Item)
        ||Rounds<1||Rounds>Pawn->GetMagazineCapacity())return;
    // The server magazine is the only source of live rounds. A clock expiring
    // or a hit receipt cannot reload it.
    if(const auto* Reload=PistolReloads.Find(Instance);Reload && Reload->Active)return;
    const int32 Capacity=FMath::Clamp(G->CalculateItem(*Item,Installed).Capacity,0,1000);
    const int32 Available=Item->Magazine;
    if(Available<=0||Available>Capacity)return;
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
    const bool bThermalBody=UQBZ191HeatComponent::Selected(Item->Definition,Installed);
    auto* Heat=Pawn->bUseQBZ191?Pawn->FindComponentByClass<UQBZ191HeatComponent>():nullptr;
    if(Heat)Heat->Equip(bThermalBody?Instance:FString());
    if(bThermalBody && Heat && Heat->IsFiringBlocked(Instance))return;
    const bool bArgent=UQBZ191VentComponent::Selected(Item->Definition,Installed);
    auto* Vent=Pawn->bUseQBZ191?Pawn->FindComponentByClass<UQBZ191VentComponent>():nullptr;
    if(Vent)Vent->Equip(bArgent?Instance:FString());
    const double Interval=FMath::Max(.001,FastestAuthorityFireInterval(Pawn));
    GenericLaunchTokens=FMath::Min(6.f,GenericLaunchTokens+float(FMath::Max(0.,Now-GenericLaunchTokenAt)/Interval));
    GenericLaunchTokenAt=Now;
    if(GenericLaunchTokens<1.f)return;
    for(auto It=GenericLaunches.CreateIterator();It;++It)
        if(It.Value().Pawn.Get()!=Pawn||Now>It.Value().Expires)It.RemoveCurrent();
    if(GenericLaunches.Num()>=1024)return;
    if(bEnergySemi&&EnergyComp&&!EnergyComp->ValidateAndConsumeServerCharge(Now))
        return;
    // Copy before charging. Special volleys need the original chamber and ammo type.
    const FColdSteelItem Fired=*Item;
    if(!DebitMagazineLaunch(Fired,Rounds,Sequence))return;
    Item=&Fired;
    GenericLaunchTokens-=1.f;
    if(auto* SHPulse=Pawn->FindComponentByClass<UHK416SilentHunterPulseComponent>())
        SHPulse->BreakHunterStealthAuthority();
    const bool bHeavyHydBody=HK416HeavyHydraulic::IsInstalledParts(Item->Definition,Installed);
    auto* HeavyHydComp=bHeavyHydBody?Pawn->FindComponentByClass<UHK416HeavyHydraulicComponent>():nullptr;
    const bool bHeavyPierceShot=HeavyHydComp&&HeavyHydComp->IsHeavyPierceActive();
    if(HeavyHydComp)HeavyHydComp->NotifyShotAuthority();
    auto& Launch=GenericLaunches.Add(Sequence);
    Launch.bHK416HeavyPierce=bHeavyPierceShot;
    if(Installed.FindRef(TEXT("muzzle"))==SuppressorAssets::VexHeavyId)
        if(auto* Vex=Pawn->FindComponentByClass<UVexHeavySuppressorComponent>())
            Launch.bVexHeavyEmpowered=Vex->ConsumeEmpoweredShotAuthority(Instance);
    auto* FireLance=bFireLanceBody?Pawn->FindComponentByClass<UAKMFireLanceKineticComponent>():nullptr;
    if(FireLance)FireLance->Equip(Instance);
    Launch.QBZ191Heat=bThermalBody && Heat?Heat->Commit(Instance,Sequence,&Launch.bQBZ191Overlimit):0;
    Launch.AKMFireLanceTier=bFireLanceBody && FireLance?FireLance->CommitShot(Instance,&Launch.bAKMFireLanceCrit):0;
    Launch.bArgentBody=bArgent;
    Launch.ArgentStacks=Vent && bArgent ? Vent->StacksFor(Instance) : 0;
    // Hold the authoritative weapon modifiers across flight, even when the shooter
    // changes weapon, drops a stack or starts a new cloak before impact.
    const bool bCaptureBody=bHeavyHydBody || bThermalBody || bArgent || bFireLanceBody ||
        HK416SilentHunter::IsInstalledParts(Item->Definition,Installed);
    if (bCaptureBody)
        Launch.BodyShot=MakeShared<FColdSteelSkillShot>(ColdSteelSkills::Snapshot(Pawn,Item,true));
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
    if(bCaptureBody || bSolarBurst || ASH12Eclipse::IsRose(Item->Definition,Installed)
        || (Item->Definition==AKMRedRidge::Weapon&&Installed.FindRef(AKMRedRidge::Slot)==AKMRedRidge::Id))
    {
        Launch.Trajectory=MakeShared<FGunTrajectory>();
        CaptureGunTrajectory(*Launch.Trajectory,Pawn,*Item,Interval);
        Launch.Trajectory->MaxTargets+=UQBZ191HeatComponent::ExtraTargets(Launch.QBZ191Heat);
        Launch.Trajectory->MaxTargets+=UAKMFireLanceKineticComponent::ExtraTargets(Launch.AKMFireLanceTier);
        if(bHeavyPierceShot)Launch.Trajectory->MaxTargets+=HK416HeavyHydraulic::HeavyPiercePenetrationTargets;
    }
    static const auto* Scale=IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Ballistics.SpeedScale"));
    const float Speed=Pawn->ProjectileSpeedCM*(Scale?FMath::Clamp(Scale->GetFloat(),.05f,10.f):1.f);
    Launch.Expires=Now+FMath::Clamp(Pawn->TraceDistance/FMath::Max(1.f,Speed)+1.f,1.f,60.f);
    // This stamp does not charge ammunition or grant a client receipt.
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
    auto* Item=ShadowModel->Current.Items.FindByPredicate([&](const auto& I){return I.InstanceId==Instance;});
    const auto* G=GetGameInstance()->GetSubsystem<UGunsmithSystem>();
    if(!Ledger || Ledger->Magazine<0 || !G || !Item || Item->InstanceId!=Instance
        || !ASH12Eclipse::IsRose(Item->Definition,G->Installed(*Item)))return;
    const int32 Capacity=Shooter->GetMagazineCapacity();
    if(Capacity<=0)return;
    const int32 Gain=FMath::Clamp(Capacity-Item->Magazine,0,Rounds);
    if(!Gain)return;
    Item->Magazine+=Gain;
    if(Shooter->HasInfiniteReserveAmmoFor(ShadowModel->AmmoDefinitionFor(*Item)))Item->VirtualMagazineAmmo+=Gain;
    Ledger->Magazine=Item->Magazine;
    ApplyGenericCounters(Shooter,ShadowModel);
    bServerDirty=true;
    SendPistolAmmo();
}

void AColdSteelPlayerState::ClientRoseLineRounds_Implementation(AFPSGAMECharacter* Shooter,const FString& Instance,int32 Rounds)
{
    if(!IsValid(Shooter) || Shooter!=GetPawn() || !Shooter->IsLocallyControlled())return;
    if(auto* Profile=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>())
        Profile->AddRoseLineRounds(Shooter,Instance,Rounds);
}

int32 AColdSteelPlayerState::RefillThermalVentFromReserve(AFPSGAMECharacter* Shooter,const FString& Instance,float CapacityFraction)
{
    if(!HasAuthority() || !IsValid(Shooter) || GetPawn()!=Shooter || !ShadowModel
        || Shooter->GetActiveWeaponInstance()!=Instance || CapacityFraction<=0.f)return 0;
    auto* Item=ShadowModel->Current.Items.FindByPredicate([&](const auto& I){return I.InstanceId==Instance;});
    const auto* G=GetGameInstance()->GetSubsystem<UGunsmithSystem>();
    if(!G || !Item || Item->InstanceId!=Instance || !UQBZ191HeatComponent::Selected(Item->Definition,G->Installed(*Item)))return 0;
    const int32 Capacity=FMath::Clamp(G->CalculateItem(*Item,G->Installed(*Item)).Capacity,1,1000);
    const int32 Missing=FMath::Max(0,Capacity-Item->Magazine);
    if(Missing<=0)return 0;
    const int32 Wanted=FMath::Min(Missing,FMath::Max(1,FMath::RoundToInt(float(Capacity)*FMath::Clamp(CapacityFraction,0.f,1.f))));
    const FString AmmoDef=ShadowModel->AmmoDefinitionFor(*Item);
    const bool bInfinite=Shooter->HasInfiniteReserveAmmoFor(AmmoDef);
    const int64 AvailableReserve=bInfinite?int64(Wanted):ShadowModel->Current.AmmoPouch.FindRef(AmmoDef);
    const int32 Taken=int32(FMath::Min<int64>(Wanted,FMath::Max<int64>(0,AvailableReserve)));
    if(Taken<=0)return 0;

    const auto BeforePouch=ShadowModel->Current.AmmoPouch;
    Item->Magazine+=Taken;
    if(bInfinite)Item->VirtualMagazineAmmo+=Taken;
    else ShadowModel->Current.AmmoPouch.FindOrAdd(AmmoDef)=FMath::Max<int64>(0,ShadowModel->Current.AmmoPouch.FindRef(AmmoDef)-Taken);
    if(auto* Ledger=ServerGunLedgers.Find(Instance))Ledger->Magazine=Item->Magazine;
    RecordPistolPouchChange(BeforePouch);
    ApplyGenericCounters(Shooter,ShadowModel);
    bServerDirty=true;
    ServerSaveTimer=20.f;
    // SendPistolAmmo delivers Magazine + AmmoPouch + PistolPouchDelta through the single ordered revision receipt.
    SendPistolAmmo();
    return Taken;
}

int32 AColdSteelPlayerState::RefillFireLanceReserveRounds(AFPSGAMECharacter* Shooter,const FString& Instance,int32 Rounds)
{
    if(!HasAuthority() || !IsValid(Shooter) || GetPawn()!=Shooter || !ShadowModel
        || Shooter->GetActiveWeaponInstance()!=Instance || Rounds<=0)return 0;
    auto* Item=ShadowModel->Current.Items.FindByPredicate([&](const auto& I){return I.InstanceId==Instance;});
    const auto* G=GetGameInstance()->GetSubsystem<UGunsmithSystem>();
    if(!G || !Item || Item->InstanceId!=Instance || !UAKMFireLanceKineticComponent::Selected(Item->Definition,G->Installed(*Item)))return 0;
    const int32 Capacity=FMath::Clamp(G->CalculateItem(*Item,G->Installed(*Item)).Capacity,1,1000);
    const int32 Missing=FMath::Max(0,Capacity-Item->Magazine);
    if(Missing<=0)return 0;
    const int32 Wanted=FMath::Min(Missing,Rounds);
    const FString AmmoDef=ShadowModel->AmmoDefinitionFor(*Item);
    const bool bInfinite=Shooter->HasInfiniteReserveAmmoFor(AmmoDef);
    const int64 AvailableReserve=bInfinite?int64(Wanted):ShadowModel->Current.AmmoPouch.FindRef(AmmoDef);
    const int32 Taken=int32(FMath::Min<int64>(Wanted,FMath::Max<int64>(0,AvailableReserve)));
    if(Taken<=0)return 0;

    const auto BeforePouch=ShadowModel->Current.AmmoPouch;
    Item->Magazine+=Taken;
    if(bInfinite)Item->VirtualMagazineAmmo+=Taken;
    else ShadowModel->Current.AmmoPouch.FindOrAdd(AmmoDef)=FMath::Max<int64>(0,ShadowModel->Current.AmmoPouch.FindRef(AmmoDef)-Taken);
    if(auto* Ledger=ServerGunLedgers.Find(Instance))Ledger->Magazine=Item->Magazine;
    RecordPistolPouchChange(BeforePouch);
    ApplyGenericCounters(Shooter,ShadowModel);
    bServerDirty=true;
    ServerSaveTimer=20.f;
    SendPistolAmmo();
    return Taken;
}

void AColdSteelPlayerState::ClientThermalVentAmmo_Implementation(AFPSGAMECharacter* Shooter,const FString& Instance,int32 Magazine,int32 Virtual,int64 ReservePouch)
{
    if(!IsValid(Shooter) || Shooter!=GetPawn() || !Shooter->IsLocallyControlled())return;
    if(auto* Profile=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>())
        Profile->ApplyThermalVentAmmoClient(Shooter,Instance,Magazine,Virtual,ReservePouch);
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
    const auto Effects=ColdSteelCombat::Snapshot(Shooter,&Item);
    Trajectory.MaxTargets=1+FMath::Max(0,Effects.Piercing);
    Trajectory.AffixPoison=Effects.Poison;
}

const AColdSteelPlayerState::FGunTrajectory* AColdSteelPlayerState::FindGunTrajectory(const FColdSteelNetHitReport& Report,const APawn* Pawn) const
{
    if(const auto* Sniper=FindM24Launch(Report,Pawn))return Sniper;
    const auto* Generic=FindGenericLaunch(Report,Pawn);
    return Generic?Generic->Trajectory.Get():nullptr;
}
