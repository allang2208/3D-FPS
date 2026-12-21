#include "ColdSteelPlayerState.h"
#include "../FPSGAMECharacter.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Weapons/SniperSuppressorAssets.h"
#include "../Weapons/WeaponShotNoise.h"
#include "../Weapons/WeaponReloadStages.h"
#include "../Weapons/HK416SilentHunterPulseComponent.h"
#include "../Weapons/SuppressorAssets.h"
#include "../Weapons/VexHeavySuppressorComponent.h"
#include "../Weapons/GunsmithSystem.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Misc/ScopeExit.h"

// Keep the existing reliable RPC shared by the three sniper definitions.
void AColdSteelPlayerState::ServerRememberM24Launch_Implementation(APawn* SourcePawn,const FString& Instance,uint32 Sequence,int32 Rounds)
{
    auto* Shooter=Cast<AFPSGAMECharacter>(GetPawn());
    if(!HasAuthority()||!Shooter||SourcePawn!=Shooter||!ShadowModel||!Sequence)return;
    if(GenericLaunchPawn.Get()!=Shooter)
    {GenericLaunches.Reset();GenericLaunchPawn=Shooter;LastGenericLaunchSequence=0;GenericLaunchReadyAt=0.;GenericLaunchTokenAt=0.;GenericLaunchTokens=6.f;}
    if(LastGenericLaunchSequence&&int32(Sequence-LastGenericLaunchSequence)<=0)return;
    TickPistolAuthority();
    LastGenericLaunchSequence=Sequence;
    ON_SCOPE_EXIT { SendGenericMagazine(Instance,Sequence); };
    if(HasAuthorityConsumableReservation(Shooter))return;
    if(const auto* Reload=PistolReloads.Find(Instance);Reload && Reload->Active)return;
    const auto* Gun=ShadowModel->Equipped();
    if(!Gun||!SniperSuppressorAssets::SupportsZhiming(Gun->Definition)||Gun->Definition!=Shooter->ActiveInventoryWeaponDefinition||Gun->InstanceId!=Instance||Instance!=Shooter->ActiveInventoryWeapon)return;
    if(const auto* Health=Shooter->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return;
    if(WeaponReloadStages::NeedsCycle(*Gun)||Rounds<1||Rounds>Gun->Magazine||Rounds>Shooter->GetMagazineCapacity())return;
    if(Rounds>1&&(!Shooter->ConvergenceParams.Enabled||Rounds!=Gun->Magazine))return;

    const double Now=GetWorld()->GetTimeSeconds();
    for(auto It=M24Launches.CreateIterator();It;++It)
    {
        const auto& Old=It.Value();
        if(Old.Pawn.Get()!=Shooter||Now>Old.Expires){It.RemoveCurrent();continue;}
        if(Old.Item.InstanceId==Instance&&Now-Old.At+.05<Old.Interval)return;
    }
    if(M24Launches.Num()>=64)return;
    const FColdSteelItem Fired=*Gun;
    if(!DebitMagazineLaunch(Fired,Rounds,Sequence))return;
    Gun=&Fired;
    LastM24LaunchSequence=Sequence;
    auto& Launch=M24Launches.Add(Sequence);
    Launch.Item=*Gun;Launch.Pawn=Shooter;Launch.Rounds=Rounds;Launch.At=Now;
    if(const auto* G=GetGameInstance()?GetGameInstance()->GetSubsystem<UGunsmithSystem>():nullptr)
        if(G->Installed(*Gun).FindRef(TEXT("muzzle"))==SuppressorAssets::VexHeavyId)
            if(auto* Vex=Shooter->FindComponentByClass<UVexHeavySuppressorComponent>())
                Launch.bVexHeavyEmpowered=Vex->ConsumeEmpoweredShotAuthority(Instance);
    CaptureGunTrajectory(Launch,Shooter,*Gun,Shooter->EffectiveFireInterval());
    RecordAuthorityShotRecovery(Shooter,FastestAuthorityFireInterval(Shooter));
    static const auto* Scale=IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Ballistics.SpeedScale"));
    const float Speed=Shooter->ProjectileSpeedCM*(Scale?FMath::Clamp(Scale->GetFloat(),.05f,10.f):1.f);
    Launch.Expires=Now+FMath::Clamp(Launch.TraceRange/FMath::Max(1.f,Speed)+1.f,1.f,60.f);
    WeaponShotNoise::Report(Shooter,Gun->Definition,Shooter->GetGunsmithMuzzle(),Shooter->IsMuzzleSuppressed());
    if(auto* SHPulse=Shooter->FindComponentByClass<UHK416SilentHunterPulseComponent>())
        SHPulse->BreakHunterStealthAuthority();
    ServerReportShotStamp_Implementation();
}

const AColdSteelPlayerState::FM24Launch* AColdSteelPlayerState::FindM24Launch(const FColdSteelNetHitReport& Report,const APawn* Shooter) const
{
    if(!SniperSuppressorAssets::SupportsZhiming(Report.ItemDefinition)||Report.AttackMeta!=0||!Report.FireSequence
        ||(Report.Flags&(1<<4))||!(Report.Flags&(1<<6)))return nullptr;
    const auto* Launch=M24Launches.Find(Report.FireSequence);
    return Launch&&Launch->Pawn.Get()==Shooter&&Launch->Item.InstanceId==Report.ItemInstance&&Launch->Item.Definition==Report.ItemDefinition
        &&Launch->Rounds==Report.ConvergenceRounds&&GetWorld()->GetTimeSeconds()<=Launch->Expires?Launch:nullptr;
}
