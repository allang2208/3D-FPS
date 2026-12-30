#include "FPSBallisticsComponent.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "Sound/SoundBase.h"
#include "../Skills/IlluminationMarkComponent.h"
#include "../Monsters/ShadowPlate.h"
#include "../Monsters/DrownedNunShield.h"
#include "QBZ191HeatComponent.h"
#include "QBZ191VentComponent.h"
#include "AKMFireLanceKineticComponent.h"
#include "ASH12EclipseComponent.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/FPSAttackQuery.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/LoadbearerResonator.h"
#include "../Monsters/UnknownHumanoid.h"
#include "../Monsters/WildlifeAnimal.h"
#include "../Combat/RangedAttackQuery.h"
#include "WeaponDamageFalloff.h"
#include "WeaponStatEvaluation.h"
#include "GunsmithSystem.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../FPSGAMECharacter.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "../WorldGeneration/VillageSmartTurret.h"
#include "FPSWeaponFXComponent.h"
#include "FPSShatterFXSubsystem.h"
#include "ColdSteelEnchantmentCombat.h"
#include "../WorldGeneration/RiverPilotFXSubsystem.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "HAL/IConsoleManager.h"

// Live tuning for the "projectile feel" pass (Docs/Weapons/ballistic-feel-options-20260921.md):
// 90 m/s rounds flew at arrow speed (0.78 s to 70 m, ten rounds in the air before the first
// one landed) which read as a thrown object. Presentation and muzzle velocity only — damage,
// falloff, penetration and the trace are untouched.
static TAutoConsoleVariable<float> CVarBulletSpeedScale(TEXT("fps.Ballistics.SpeedScale"),1.f,
    TEXT("Multiplier on muzzle velocity for every launched round (1 = catalog bullet_speed)."));
static TAutoConsoleVariable<int32> CVarTracerEvery(TEXT("fps.Tracer.Every"),1,
    TEXT("Draw a tracer streak on every Nth round (1 = every round); round 1 always draws."));

UFPSBallisticsComponent::UFPSBallisticsComponent()
{PrimaryComponentTick.bCanEverTick=true;PrimaryComponentTick.bStartWithTickEnabled=false;}
float UFPSBallisticsComponent::ScaledBulletSpeed(float SpeedCM)
{
    return SpeedCM*FMath::Clamp(CVarBulletSpeedScale.GetValueOnGameThread(),.05f,10.f);
}
void UFPSBallisticsComponent::Launch(FVector Start,FVector Direction,float SpeedCM,float RangeCM,float Damage,UFPSWeaponFXComponent* FX,USoundBase* Headshot,float EffectiveRangeCM,const FColdSteelItem* ShotItem,bool bConverged,bool bCosmeticOnly,uint32 FireSequence,int32 FiredRounds,int32 BonusPiercing,float TurretWeakpointCritMultiplier,bool bShowStandardTracer,const FColdSteelSkillShot* PrecomputedTraining,const FColdSteelShotEffects* PrecomputedEffects,const FAstralStagedSpread* AstralSpread)
{
    if(!GetWorld()||!FMath::IsFinite(SpeedCM)||SpeedCM<=0||RangeCM<=0||Direction.IsNearlyZero())return;
    LastLaunchStart=Start;
    WeaponFX=FX;HeadshotSound=Headshot;
    const int32 TracerInterval=FMath::Max(1,CVarTracerEvery.GetValueOnGameThread());
    const auto Effects=PrecomputedEffects?*PrecomputedEffects:ColdSteelCombat::Snapshot(GetOwner(),ShotItem);
    FFPSFlyingRound Round;Round.Id=NextRoundId++;Round.Training=PrecomputedTraining?*PrecomputedTraining:ColdSteelSkills::Snapshot(GetOwner(),ShotItem,true);Round.Position=Start;Round.Direction=Direction.GetSafeNormal();Round.Speed=ScaledBulletSpeed(SpeedCM);Round.Remaining=RangeCM;Round.Damage=Damage;Round.Timestamp=GetWorld()->GetTimeSeconds();Round.Piercing=Effects.Piercing+FMath::Max(0,BonusPiercing);Round.Poison=Effects.Poison;Round.TurretWeakpointCritMultiplier=FMath::Max(1.f,TurretWeakpointCritMultiplier);
    if(ShotItem && GetOwner() && GetOwner()->IsA<AVillageSmartTurret>())
    {
        Round.Training.DamagePanel=ColdSteelWeaponStats::DamageParts(*ShotItem,nullptr,Damage);
        float ArmorPen=float(ColdSteelInventory::Number(*ShotItem,TEXT("innate_armor_penetration")));
        float MagicPen=0.f;
        if(const auto* GI=GetWorld()->GetGameInstance())
        {
            if(const auto* Gunsmith=GI->GetSubsystem<UGunsmithSystem>();Gunsmith&&Gunsmith->Weapon(ShotItem->Definition))
            {
                const auto Parts=Gunsmith->Installed(*ShotItem);
                ArmorPen+=float(Gunsmith->Calculate(ShotItem->Definition,Parts).FirearmArmorPenetration);
                Round.Training.bQBZ191Argent=UQBZ191VentComponent::Selected(ShotItem->Definition,Parts);
                if(Round.Training.bQBZ191Argent)
                    if(const auto* Vent=GetOwner()->FindComponentByClass<UQBZ191VentComponent>())
                        Round.Training.ArgentStacks=Vent->StacksFor(ShotItem->InstanceId);
            }
            if(const auto* Enhance=GI->GetSubsystem<UColdSteelEnhancementSystem>())
            {
                ArmorPen+=Enhance->CraftEffect(*ShotItem,TEXT("armorPenetrationPercent"))+Enhance->Effect(*ShotItem,TEXT("armorPenetrationPercent"));
                MagicPen+=Enhance->CraftEffect(*ShotItem,TEXT("magicPenetrationPercent"))+Enhance->Effect(*ShotItem,TEXT("magicPenetrationPercent"));
            }
        }
        Round.Training.ArmorPenetration=FMath::Clamp(ArmorPen,0.f,1.f);
        Round.Training.MagicPenetration=FMath::Clamp(MagicPen,0.f,1.f);
    }
    if(!bCosmeticOnly)Round.HeadshotCue=Headshot;
    Rounds.Add(MoveTemp(Round));
    Rounds.Last().Training.FireSequence=FireSequence;
    Rounds.Last().Training.FiredRounds=FMath::Max(1,FiredRounds);
    Rounds.Last().EffectiveRangeCM=EffectiveRangeCM;
    Rounds.Last().Training.BulletSource=this;
    if(Rounds.Last().Training.bRoseLine)Rounds.Last().Training.RoseLinePoisonStacks=Effects.Poison;
    Rounds.Last().Training.BulletFX=FX;
    Rounds.Last().Training.BulletSpeedCM=Rounds.Last().Speed;
    // 同一次射击的每颗弹丸共用开火时预掷的暴击样本（2026-10-19）。
    if(const auto* ShotOwner=Cast<AFPSGAMECharacter>(GetOwner()))
        Rounds.Last().Training.CriticalRoll=ShotOwner->ShotCriticalRoll;
    // Counter starts at zero, so the first round of a magazine always carries a tracer and
    // then every Nth one does — a burst reads as spaced streaks instead of a solid tube.
    if(AstralSpread && AstralSpread->bEnabled)
    {
        Rounds.Last().AstralSpread=*AstralSpread;
        Rounds.Last().bShowTracer=bShowStandardTracer;
    }
    else
    {
        Rounds.Last().bShowTracer=(TracerRoundCounter++%TracerInterval)==0 && bShowStandardTracer;
    }
    // 表现分支随弹丸一起走：命中或到射程回收前，这条段一直认这个标记。
    Rounds.Last().bConverged=bConverged;
    Rounds.Last().LaunchOrigin=Start;
    Rounds.Last().bCosmeticOnly=bCosmeticOnly;
    SetComponentTickEnabled(true);
}
void UFPSBallisticsComponent::LaunchHostile(FVector Start,FVector Direction,float FlightSpeed,float RangeCM,float EffectiveRange,float Damage,
    float CriticalRoll,APawn* MissedTarget,UFPSWeaponFXComponent* TracerFX,const FVector& VisualMuzzle)
{
    const bool Cosmetic=!GetOwner()->HasAuthority();
    if((Cosmetic && !TracerFX) || Direction.IsNearlyZero() || FlightSpeed<=0 || RangeCM<=0)return;
    auto& Round=Rounds.AddDefaulted_GetRef();
    Round.Id=NextRoundId++;
    Round.Position=Round.LaunchOrigin=Start;
    Round.Direction=Direction.GetSafeNormal();
    Round.Remaining=RangeCM;
    Round.EffectiveRangeCM=EffectiveRange;
    Round.Damage=Cosmetic?0.f:Damage;
    Round.bCosmeticOnly=Cosmetic;
    Round.Speed=FlightSpeed;
    Round.Training.BulletFX=TracerFX;
    Round.TracerMuzzle=VisualMuzzle;
    Round.Training.CriticalRoll=CriticalRoll;
    if(MissedTarget)Round.HitActors.Add(MissedTarget);
    Round.Timestamp=GetWorld()->GetTimeSeconds();
    SetComponentTickEnabled(true);
}
void UFPSBallisticsComponent::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Fn)
{
    Super::TickComponent(Delta,Type,Fn);
    const double Now=GetWorld()->GetTimeSeconds();
    auto* Unknown=Cast<AUnknownHumanoid>(GetOwner());
    const UGameInstance* BallisticsGI=GetWorld()?GetWorld()->GetGameInstance():nullptr;
    const bool bRender=GetNetMode()!=NM_DedicatedServer&&!IsRunningDedicatedServer()&&!(BallisticsGI&&BallisticsGI->IsDedicatedServerInstance());
    auto* RiverFX=bRender?GetWorld()->GetSubsystem<URiverPilotFXSubsystem>():nullptr;
    auto* ShatterFX=bRender?GetWorld()->GetSubsystem<UFPSShatterFXSubsystem>():nullptr;
    auto* ShatterOwner=Cast<AFPSGAMECharacter>(GetOwner());
    TArray<FVector_NetQuantize10> ShatterSegments;
    uint32 LethalOrigins=0,ShatterContacts=0;
    for(int32 I=Rounds.Num()-1;I>=0;--I)
    {
        auto& R=Rounds[I];
        const auto* RicochetPS=R.Training.bRicochet&&ShatterOwner&&!ShatterOwner->IsLocallyControlled()
            ?ShatterOwner->GetPlayerState<AColdSteelPlayerState>():nullptr;
        if(R.Training.bRicochet&&(!GetOwner()->HasAuthority()||!IsShatterEnemy(R.RicochetTarget.Get(),GetOwner())
            ||(ShatterOwner&&!ShatterOwner->IsLocallyControlled()&&(!RicochetPS||RicochetPS->GetPawn()!=ShatterOwner
                ||!ShatterOwner->GetNetShadowProfile()||RicochetPS->GetShadowModel()!=ShatterOwner->GetNetShadowProfile()))))
        {
            if(R.Training.bRoseLine)
            {
                if(auto* Visual=GetOwner()->FindComponentByClass<UASH12EclipseComponent>())
                    Visual->FinishRoseLineTrace(R.Id,R.LaunchOrigin,R.Position,-R.Direction,false);
            }
            else if(ShatterFX)ShatterFX->EndTrace(this,R.Id);
            Rounds.RemoveAtSwap(I);continue;
        }
        auto* RoundFX=R.Training.BulletFX.Get();
        const float Distance=FMath::Min(R.Remaining,R.Speed*static_cast<float>(FMath::Max(0.,Now-R.Timestamp)));
        R.Timestamp=Now;if(Distance<=0)continue;
        if(R.Training.bRoseLine && R.Training.bRicochet)
        {
            // Preserve the acquired body sample as the actor moves. The distance
            // budget still decreases and the ordinary world sweep handles cover.
            const FVector Aim=R.RicochetTarget->GetActorLocation()+R.RoseAimOffset;
            R.Direction=(Aim-R.Position).GetSafeNormal(SMALL_NUMBER,R.Direction);
        }
        const FVector Start=R.Position;
        FVector End=R.Position+R.Direction*Distance;
        if(R.AstralSpread.bEnabled)
        {
            // Analytical frame-rate-independent trajectory: strictly 0.00 cm spread inside
            // StartCM (50 m), then smooth linear + quadratic progressive expansion past 50 m.
            const float NextTraveled=R.TraveledCM+Distance;
            const float Excess=FMath::Max(0.f,NextTraveled-R.AstralSpread.StartCM);
            const float RadialOffset=Excess>0.f
                ?(R.AstralSpread.LinearRate*Excess+R.AstralSpread.QuadRate*(Excess*Excess)/10000.f)
                :0.f;
            End=R.LaunchOrigin+R.Direction*NextTraveled+R.AstralSpread.SpreadDir*RadialOffset;
        }
        const FVector TravelDir=(End-Start).GetSafeNormal(SMALL_NUMBER,R.Direction);
        FHitResult Hit;
        FFPSAttackQuery Params(SCENE_QUERY_STAT(FlyingRound),true,GetOwner());Params.bReturnPhysicalMaterial=true;Params.bReturnFaceIndex=true;
        if(AActor* Parent=GetOwner()?GetOwner()->GetAttachParentActor():nullptr)Params.AddIgnoredActor(Parent);
        for(const auto& A:R.HitActors)if(A.IsValid())Params.AddIgnoredActor(A.Get());
        bool Stopped=false;
        bool bRoseTargetHit=false;
        while(Unknown ? RangedAttackQuery::TraceToPlayer(GetWorld(),Unknown,Hit,R.Position,End,0.f,Params) :
            DNWard::Trace(GetWorld(), GetOwner(), Hit,R.Position,End,ECC_Visibility,Params))
        {
            // Net hit validation reconstructs the trajectory from the muzzle, not
            // the short segment of the last simulation tick.
            if(!Unknown&&Hit.GetComponent()&&Hit.GetComponent()->GetFName()==DNWard::SurfaceName)
            {
                Hit.TraceStart=R.LaunchOrigin;
                const float ShieldDistance=R.TraveledCM+float(FVector::Distance(Start,Hit.ImpactPoint));
                const float ShieldDamage=R.Training.bRoseLine&&R.Training.bRicochet?R.Damage:
                    R.Damage*WeaponDamageFalloff::Multiplier(ShieldDistance,R.EffectiveRangeCM);
                if(DNWard::Stop(Hit,GetOwner(),ShieldDamage,TravelDir,R.Training,R.bCosmeticOnly))
                {
                    ++ImpactCount;LastImpactPoint=Hit.ImpactPoint;Stopped=true;break;
                }
            }
            // Each shatter child belongs to one selected enemy. Other bodies,
            // including allies and corpses, neither take its damage nor steal it.
            if(R.Training.bRicochet&&Cast<APawn>(Hit.GetActor())&&Hit.GetActor()!=R.RicochetTarget.Get())
            {Params.AddIgnoredActor(Hit.GetActor());continue;}
            ++ImpactCount;
            LastImpactPoint=Hit.ImpactPoint;
            if(R.bCosmeticOnly&&ShadowPlate::PredictStop(Hit)){Stopped=true;break;}
            const bool bRoseChild=R.Training.bRoseLine && R.Training.bRicochet;
            const bool bRoseArrival=bRoseChild && Hit.GetActor() && Hit.GetActor()==R.RicochetTarget.Get();
            bool bEmpoweredCritHit=false;
            bRoseTargetHit=bRoseArrival;
            const FViperImpact Venom=R.Training.bVenomBite && !R.Training.bRicochet && bRender && RoundFX
                ? FViperImpact::Capture(GetWorld(),Hit) : FViperImpact{};
            const bool bIntendedContact=!R.Training.bRicochet||Hit.GetActor()==R.RicochetTarget.Get();
            if(Hit.GetActor()&&!R.bCosmeticOnly && bIntendedContact)
            {
                const float HitDistance=R.TraveledCM+FVector::Distance(Start,Hit.ImpactPoint);
                // Both RoseLine legs carry the first critical's full pre-defense damage.
                // The original direct hit has already resolved its range modifier.
                float HitDamage=bRoseChild?R.Damage:R.Damage*WeaponDamageFalloff::Multiplier(HitDistance,R.EffectiveRangeCM);
                FWeaponDamageResult DamageResult;
                // Network hit reports require the launch origin, not the last
                // frame's short sweep segment, to reproduce full-range falloff.
                Hit.TraceStart=R.LaunchOrigin;
                if(ShadowPlate::Intercept(Hit,GetOwner(),TravelDir,HitDamage,ShadowPlate::EKind::Bullet,R.Speed))
                {
                    Stopped=true;
                    break; // No penetration, on-hit payloads, shatter or critical feedback.
                }
                if(!GetOwner()->HasAuthority()&&ShadowPlate::PredictStop(Hit))
                {
                    // Only the regular validated launch receipt may charge the server plate.
                    ColdSteelSkills::ApplyHit(GetOwner(),Hit,HitDamage,TravelDir,R.Training,&DamageResult);
                    Stopped=true;
                    break;
                }
                const bool bTurretOwner=GetOwner()&&GetOwner()->IsA<AVillageSmartTurret>();
                if(bTurretOwner)
                {
                    const bool bWeakpointHit=ColdSteelSkills::IsCriticalHit(Hit);
                    float TurretCritMult=R.TurretWeakpointCritMultiplier;
                    if(R.Training.bRedRidgeFireballOnKill && R.EffectiveRangeCM>0.f && HitDistance<=R.EffectiveRangeCM+1.f)
                        TurretCritMult+=UAKMFireLanceKineticComponent::EffectiveRangeCritDmgBonus;
                    if(bWeakpointHit && TurretCritMult>1.f)
                        HitDamage*=TurretCritMult;
                    CombatFormulaRuntime::WeaponHit WeaponHit;
                    WeaponHit.Target=Hit.GetActor();
                    WeaponHit.Incoming=R.Training.DamagePanel.Total()>0.
                        ?R.Training.DamagePanel.Scaled(HitDamage/R.Training.DamagePanel.Total())
                        :FWeaponDamageParts{HitDamage,0.,0.,0.};
                    const uint8 SpiralPoints=R.Training.bRicochet?0:R.Training.QBZ191Heat;
                    if(SpiralPoints>=UQBZ191HeatComponent::Warm)
                    {
                        UQBZ191HeatComponent::ApplyPhysical(WeaponHit.Incoming,SpiralPoints);
                        HitDamage=float(WeaponHit.Incoming.Total());
                    }
                    if(R.Training.bQBZ191Argent && R.Training.ArgentStacks && !R.Training.bRicochet)
                    {
                        UQBZ191VentComponent::ApplyPhysical(WeaponHit.Incoming,R.Training.ArgentStacks);
                        HitDamage=float(WeaponHit.Incoming.Total());
                    }
                    WeaponHit.PhysicalPenetration=UQBZ191HeatComponent::Penetration(R.Training.ArmorPenetration,R.Training.bQBZ191Overlimit && !R.Training.bRicochet);
                    WeaponHit.MagicPenetration=R.Training.MagicPenetration;
                    TGuardValue<CombatFormulaRuntime::WeaponHit*> DamageScope(CombatFormulaRuntime::ActiveWeaponHit,&WeaponHit);
                    auto* Combat=Hit.GetActor()->FindComponentByClass<UMonsterCombatComponent>();
                    UClass* DamageTypeClass=Hit.GetActor()->IsA<AColdSteelAnimal>()?UWildlifeGunDamage::StaticClass():nullptr;
                    const bool bAliveForVents=Combat && !Combat->IsDead();
                    auto DealTurretDamage=[&]()
                    {
                        return UGameplayStatics::ApplyPointDamage(Hit.GetActor(),HitDamage,R.Direction,Hit,nullptr,GetOwner(),DamageTypeClass);
                    };
                    // Smart turret hits deal pure ballistic damage: never trigger hit stagger, toughness break, or stun.
                    const float Applied=Combat
                        ?Combat->ApplyHitWithReactionScale(0.f,[&]()
                            {return Combat->ApplyHitWithToughnessScale(0.f,DealTurretDamage,0.f);})
                        :DealTurretDamage();
                    DamageResult.bResolved=true;
                    DamageResult.bCritical=bWeakpointHit;
                    DamageResult.Applied=WeaponHit.bResolved?WeaponHit.Mitigated.LimitedTo(Applied):WeaponHit.Incoming.LimitedTo(Applied);
                    DamageResult.bKilled=(IsValid(Combat) && Combat->IsDead()) || !IsValid(Hit.GetActor()) || Hit.GetActor()->IsActorBeingDestroyed();
                    if(Applied>0.f && GetOwner()->HasAuthority())
                    {
                        if(R.Training.bQBZ191Argent && bAliveForVents && DamageResult.bKilled)
                            if(auto* Vent=GetOwner()->FindComponentByClass<UQBZ191VentComponent>())
                                Vent->ConfirmedKill(R.Training.ItemInstance);
                        VillageDefenseCombat::BroadcastDamageNumber(
                            GetWorld(),
                            Hit.GetActor(),
                            Hit.ImpactPoint,
                            Applied,
                            DamageResult.Applied.MagicPortion(Applied),
                            DamageResult.bCritical,
                            DamageResult.bKilled);
                    }
                }
                else
                {
                    if(R.TurretWeakpointCritMultiplier>1.f && ColdSteelSkills::IsCriticalHit(Hit))
                        HitDamage*=R.TurretWeakpointCritMultiplier;
                    TOptional<ColdSteelAuthority::FScope> RicochetScope;
                    if(R.Training.bRicochet&&ShatterOwner)RicochetScope.Emplace(ColdSteelAuthority::ForPawn(ShatterOwner));
                    const float Applied = Unknown ? Unknown->HitWithRound(Hit,HitDamage,TravelDir,R.Training.CriticalRoll) : ColdSteelSkills::ApplyHit(GetOwner(),Hit,HitDamage,TravelDir,R.Training,&DamageResult);
                    (void)bEmpoweredCritHit;
                    if(!Unknown)DNWard::Landed(Hit,GetOwner(),Applied,R.Training);
                    if(bRoseArrival && (Applied>0.f || DamageResult.bKilled ||
                        (DamageResult.bResolved && DamageResult.BeforeDefense.Total()>0.)))
                        QueueRoseLine(Hit,R.Training,DamageResult,&R);
                    if(auto* Shooter=Cast<AFPSGAMECharacter>(GetOwner()))
                    {
                        Shooter->NotifyConfirmedWeaponHit(Hit.GetActor(),Applied,&DamageResult,true,false);
                        if(Shooter->HasAuthority()&&!Shooter->IsLocallyControlled())
                            if(auto* PS=Shooter->GetPlayerState<AColdSteelPlayerState>())
                            {
                                const auto* HitResonator=Cast<ALoadbearerResonator>(Hit.GetActor());
                                FColdSteelNetHitReceipt Receipt;Receipt.bFirearm=true;Receipt.Target=Hit.GetActor();Receipt.Applied=Applied;Receipt.MagicApplied=DamageResult.Applied.MagicPortion(Applied);
                                Receipt.bCritical=DamageResult.bCritical;Receipt.bKilled=DamageResult.bKilled||(HitResonator&&HitResonator->IsBroken());
                                PS->ClientConfirmHit(Receipt);
                            }
                    }
                }
            }
            if(!R.bCosmeticOnly && !R.Training.bRicochet && !Unknown && !Hit.GetActor() && R.Training.ItemDefinition==TEXT("ue_ash12"))
            {
                if(!GetOwner()->HasAuthority())AColdSteelPlayerState::ForwardHit(GetOwner(),Hit,R.Damage,TravelDir,R.Training);
                else if(auto* Solar=GetOwner()->FindComponentByClass<UASH12EclipseComponent>())
                    Solar->Contact(R.Training.FireSequence,R.Training.ItemInstance,Hit,false);
            }
            if(!Unknown&&!R.bCosmeticOnly && bIntendedContact)ColdSteelCombat::OnHit(Hit,GetOwner(),R.Poison);
            const bool bSubmergedImpact = RiverFX && RiverFX->IsSubmergedRiverbed(Hit);
            if(!R.bRiverEntryPlayed && RiverFX && RiverFX->TryBulletCrossing(Start, Hit.ImpactPoint, R.Speed))
                R.bRiverEntryPlayed = true;
            if(!bRoseArrival && !Unknown && RoundFX && !bSubmergedImpact)
                RoundFX->OnRoundImpact(Hit,false,false,R.Training.bVenomBite?&Venom:nullptr);
            if(R.Training.bRicochet&&!bRoseChild&&ShatterFX)
                ShatterFX->Burst(Hit.ImpactPoint,Hit.ImpactNormal,EShatterBurst::Arrival);
            if(bRender && !R.bCosmeticOnly && !R.Training.bRicochet && ShatterOwner && ShatterOwner->IsLocallyControlled()
                && R.HeadshotCue.IsValid() && (ColdSteelSkills::IsCriticalHit(Hit)||bEmpoweredCritHit))
                UGameplayStatics::PlaySound2D(this,R.HeadshotCue.Get(),.630957f);
            // Penetrate targets, never walls. Each target takes damage once per round.
            if(R.Piercing>0&&Cast<APawn>(Hit.GetActor())){--R.Piercing;R.HitActors.Add(Hit.GetActor());Params.AddIgnoredActor(Hit.GetActor());R.Position=Hit.ImpactPoint;continue;}
            Stopped=true;break;
        }
        const FVector Reached=Stopped?Hit.ImpactPoint:End;
        if(!R.bRiverEntryPlayed&&RiverFX&&RiverFX->TryBulletCrossing(Start,Reached,R.Speed))R.bRiverEntryPlayed=true;
        if(R.Training.bRicochet)
        {
            const bool bFinished=Stopped || R.Remaining-Distance<=KINDA_SMALL_NUMBER;
            if(R.Training.bRoseLine)
            {
                if(bFinished)
                    if(auto* Visual=GetOwner()->FindComponentByClass<UASH12EclipseComponent>())
                        Visual->FinishRoseLineTrace(R.Id,R.LaunchOrigin,Reached,bRoseTargetHit?Hit.ImpactNormal:-TravelDir,bRoseTargetHit);
            }
            else
            {
                if(ShatterFX)ShatterFX->Trace(this,R.Id,Start,Reached,bFinished);
                // One cosmetic batch per tick, never a cap on authoritative kill fan-out.
                if(bFinished&&ShatterOwner&&GetNetMode()!=NM_Standalone&&ShatterSegments.Num()<64)
                {
                    const uint32 Bit=1u<<(ShatterSegments.Num()/2);
                    ShatterSegments.Add(FVector_NetQuantize10(R.LaunchOrigin));
                    ShatterSegments.Add(FVector_NetQuantize10(Reached));
                    if(R.bShatterFromKill)LethalOrigins|=Bit;
                    if(Stopped)ShatterContacts|=Bit;
                }
            }
        }
        else if(RoundFX&&R.bShowTracer&&bRender)
            R.bShowTracer=RoundFX->OnTracerSegment(R.Id,Start,Reached,R.bConverged,Unknown?&R.TracerMuzzle:nullptr,R.Speed,&R.Training.ItemDefinition,false,R.Training.bVenomBite);
        if(Stopped){Rounds.RemoveAtSwap(I);continue;}
        R.Position=End;R.Remaining-=Distance;R.TraveledCM+=Distance;
        if(R.Remaining<=KINDA_SMALL_NUMBER)Rounds.RemoveAtSwap(I);
    }
    if(!ShatterSegments.IsEmpty()&&IsValid(ShatterOwner))
        ShatterOwner->MulticastShatterSegments(ShatterSegments,LethalOrigins,ShatterContacts);
    // ApplyHit may enqueue many children while R references Rounds[I]. Append
    // only after that loop, and do not simulate children recursively this frame.
    if(!PendingShatterRounds.IsEmpty())
    {
        Rounds.Append(MoveTemp(PendingShatterRounds));
        PendingShatterRounds.Reset();
    }
    if(Rounds.IsEmpty())SetComponentTickEnabled(false);
}
