// Explicit -ShotgunWireAudit -GenericMagazineWire test on /Engine/Maps/Entry.
// Runs real listen and client processes. No map or production save is touched.
#include "ShotgunWireAudit.h"
#include "../FPSGAMECharacter.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Multiplayer/ColdSteelPreparedHit.h"
#include "../Multiplayer/ColdSteelNetSessionSubsystem.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "WeaponReloadStages.h"
#include "Engine/GameInstance.h"
#include "Engine/NetDriver.h"
#include "Engine/World.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Misc/FileHelper.h"
#include "Serialization/JsonSerializer.h"

namespace PistolAmmoWire {void Pin(AFPSGAMECharacter*);}
namespace ShotgunWire {void Save(const TArray<TSharedPtr<FJsonValue>>&,bool,const TCHAR*);}
namespace MagazineWire
{
static bool Enabled()
{
    static const bool Active=[]()
    {
        FString Profile;
        return FParse::Param(FCommandLine::Get(),TEXT("ShotgunWireAudit")) &&
            FParse::Param(FCommandLine::Get(),TEXT("GenericMagazineWire")) &&
            FParse::Value(FCommandLine::Get(),TEXT("ColdSteelProfile="),Profile) &&
            Profile.StartsWith(TEXT("ShotgunWireAudit_Mag_"));
    }();
    return Active;
}
static const TCHAR* Names[]={
    TEXT("two misses and duplicate launch"),TEXT("cancel before seat"),TEXT("tactical reload"),
    TEXT("switch to second instance and shoot"),TEXT("switch back and load zero-stock DBP10"),
    TEXT("virtual DBP10 to zero-stock DBP191"),TEXT("fire virtual and leave"),
    TEXT("new client with stale magazine"),TEXT("Saiga two target receipts"),
    TEXT("empty reload interrupted after seat"),TEXT("resume closure without debit")};
static const FGuid Profile(0x65b201a1,0x119e4f20,0xa4ad1028,0x77f78001);
static FColdSteelProfile Seed(UColdSteelStatusModel* M,const FString& Key,int32 Phase)
{
    auto S=M->Snapshot();S.NetworkProfileId=Profile;S.Items.Reset();S.ActiveWeaponSlot=6;
    S.ActiveProductionTool.Reset();S.DungeonRun={};S.CampfireInventoryRevision=0;S.AmmoPouch.Reset();
    S.AmmoPouch.Add(TEXT("ammo_58"),100);S.AmmoPouch.Add(TEXT("ammo_12g_flechette"),40);
    auto A=M->CreateItem(Phase==8?TEXT("ue_saiga12k"):TEXT("ue_qbz191"));
    A.InstanceId=Key;A.Place=1;A.Cell=6;A.Magazine=Phase==9?0:3;A.VirtualMagazineAmmo=0;
    A.LoadedAmmoType=Phase==8?TEXT("ammo_12g_flechette"):TEXT("ammo_58");S.Items.Add(A);
    auto B=M->CreateItem(TEXT("ue_lmg201"));B.InstanceId=Key+TEXT("B");B.Place=1;B.Cell=9;
    B.Magazine=3;B.VirtualMagazineAmmo=0;B.LoadedAmmoType=TEXT("ammo_58");S.Items.Add(B);
    return S;
}
static bool Impair(UWorld* World)
{
    const bool Weak=FParse::Param(FCommandLine::Get(),TEXT("MagazineWeak"));
#if DO_ENABLE_NET_TEST
    if(auto* Driver=World->GetNetDriver())
    {
        FPacketSimulationSettings S;S.PktLag=Weak?85:0;S.PktLoss=Weak?5:0;
        Driver->SetPacketSimulationSettings(S);
        UE_LOG(LogTemp,Display,TEXT("MAG_WIRE net driver=%s lag=%d loss=%d"),*GetNameSafe(Driver),S.PktLag,S.PktLoss);
        return true;
    }
#endif
    return !Weak;
}
static void ExitTimeout(UWorld* W)
{
    if(W && W->GetRealTimeSeconds()>245.){UE_LOG(LogTemp,Error,TEXT("MAG_WIRE timeout"));FPlatformMisc::RequestExit(false);}
}
}

void AShotgunWireAuditController::ClientMagazineSetup_Implementation(int32 Phase,const FString& Instance)
{
    if(!MagazineWire::Enabled() || HasAuthority() || Current==Phase)return;
    auto* P=Cast<AFPSGAMECharacter>(GetPawn());auto* PS=GetPlayerState<AColdSteelPlayerState>();
    auto* M=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if(!M||!M->IsAudit()||!P||!PS)return;
    if(Current<0)bAllPassed&=MagazineWire::Impair(GetWorld());
    if(Phase==0||Phase==7||Phase==8||Phase==9)
    {
        P->InterruptActionsForPriority(true);
        M->Current=MagazineWire::Seed(M,Instance,Phase);M->CurrentPawn=P;
        P->ApplyColdSteelProfile(M);PistolAmmoWire::Pin(P);
        PS->PistolServerWeapons.Reset();PS->bPistolAmmoInitialized=false;
        PS->PistolAppliedPouchDelta.Reset();
    }
    Weapon=Instance;Current=Phase;Started=GetWorld()->GetRealTimeSeconds();AmmoStage=AmmoFired=0;
    bReported=false;AmmoCancelled=false;AmmoNextShot=Started+.35;
    ServerMagazineResult(-Phase-1,0,0,0,{},true);
    UE_LOG(LogTemp,Display,TEXT("MAG_WIRE setup %d"),Phase);
}

bool AShotgunWireAuditController::TickGenericAmmo(float Delta)
{
    if(!MagazineWire::Enabled())return false;
    Super::Tick(Delta);
    if(HasAuthority()||!IsLocalController())return true;
    const double Now=GetWorld()->GetRealTimeSeconds();
    MagazineWire::ExitTimeout(GetWorld());
    if(ExitAt>=0){if(Now>=ExitAt)FPlatformMisc::RequestExit(false);return true;}
    if(Current<0||bReported)return true;
    auto* P=Cast<AFPSGAMECharacter>(GetPawn());auto* PS=GetPlayerState<AColdSteelPlayerState>();
    auto* M=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if(!P||!M||!PS)return true;
    PS->TickPistolRecovery();P->UpdateWeaponState(Delta);P->UpdateActionPose(Delta);
    const FString Id=Current==3?Weapon+TEXT("B"):Weapon;
    const auto* Gun=M->FindItem(Id);if(!Gun)return true;
    const bool Pending=PS->IsPistolReloadPending(Id);
    const bool Unlimited=Current>=4&&Current<=6;
    bool Done=false;
    if(PS->IsPistolServerReady(Id)&&Now>=AmmoNextShot)
    {
        if(!AmmoStage && (Current==3||Current==4))
        {
            M->SyncRuntime();M->Current.ActiveWeaponSlot=Current==3?9:6;
            P->ApplyColdSteelProfile(M);AmmoStage=1;AmmoNextShot=Now+.55;return true;
        }
        if(Current==7)Done=PS->HasUnlimitedGunReserve()==false;
        else if(Current==0||Current==3||Current==6||Current==8)
        {
            const int32 Shots=Current==0?2:1;
            if(AmmoFired<Shots && !P->IsWeaponBusy() && !Pending)
            {
                const int32 Before=P->ShotsFired;P->FireShot();
                if(P->ShotsFired>Before)
                {
                    ++AmmoFired;AmmoNextShot=Now+.4;
                    if(Current==0&&AmmoFired==1)PS->ServerRememberGenericLaunch(P,Id,uint32(P->ShotsFired),1);
                }
            }
            Done=AmmoFired==Shots && PS->GenericPredictedShots.IsEmpty() && Now>=AmmoNextShot;
        }
        else
        {
            if(AmmoStage<2 && !Pending && !P->IsWeaponBusy() && PS->HasUnlimitedGunReserve()==Unlimited)
            {
                if(Current==4||Current==5)
                    P->StartAmmoSwitch(Id,Current==4?TEXT("ammo_58_dbp10"):TEXT("ammo_58_dbp191"));
                else P->ReloadPressed();
                if(PS->IsPistolReloadPending(Id)){AmmoStage=2;SentAt=Now;}
            }
            if(AmmoStage==2 && Pending && !AmmoCancelled &&
              ((Current==1&&Now-SentAt>.12)||(Current==9&&P->bReloadAmmoCommitted)))
            {P->InterruptReload();AmmoCancelled=true;}
            Done=AmmoStage==2 && !PS->IsPistolReloadPending(Id) && !P->IsReloading();
        }
    }
    if(!Done && Now-Started<17.)return true;
    Gun=M->FindItem(Id);if(!Gun)return true;
    const auto Ammo=M->AmmoDefinitionFor(*Gun);
    const bool OK=Done&&P->GetMagazineAmmo()==Gun->Magazine&&P->GetActiveWeaponInstance()==Id &&
        (Current==9?WeaponReloadStages::NeedsCycle(*Gun):!WeaponReloadStages::NeedsCycle(*Gun))&&
        (!Unlimited || P->HasInfiniteReserveAmmo());
    bReported=true;bAllPassed&=OK;
    auto Row=MakeShared<FJsonObject>();Row->SetNumberField(TEXT("phase"),Current);Row->SetBoolField(TEXT("ok"),OK);
    Row->SetNumberField(TEXT("magazine"),Gun->Magazine);Row->SetStringField(TEXT("ammo"),Ammo);
    Results.Add(MakeShared<FJsonValueObject>(Row));
    UE_LOG(LogTemp,Display,TEXT("MAG_WIRE owner phase=%d done=%d ok=%d rounds=%d display=%d v=%d reserve=%lld ammo=%s seq=%d pending=%d stage=%d"),
        Current,Done,OK,Gun->Magazine,P->GetMagazineAmmo(),Gun->VirtualMagazineAmmo,M->PouchCount(Ammo),*Ammo,P->ShotsFired,PS->GenericPredictedShots.Num(),AmmoStage);
    ServerMagazineResult(Current,Gun->Magazine,Gun->VirtualMagazineAmmo,M->PouchCount(Ammo),Ammo,OK);
    return true;
}

void AShotgunWireAuditController::ServerMagazineResult_Implementation(int32 Phase,int32 Count,int32 VirtualCount,int64 Reserve,const FString& Ammo,bool OK)
{
    if(!MagazineWire::Enabled())return;
    auto* PS=GetPlayerState<AColdSteelPlayerState>();auto* P=Cast<AFPSGAMECharacter>(GetPawn());
    if(!PS||!PS->ShadowModel||!P)return;
    if(Phase==-Expected-1){PS->SendPistolAmmo();PS->SendSuper90Ammo();return;}
    if(Phase<0||Phase!=Expected||Phase>=int32(UE_ARRAY_COUNT(MagazineWire::Names)))return;
    const auto* M=PS->ShadowModel.Get();const auto* Gun=M->Equipped();if(!Gun)return;
    auto Row=MakeShared<FJsonObject>();
    auto Test=[&](const TCHAR* Key,bool V){Row->SetBoolField(Key,V);OK&=V;};
    Test(TEXT("owner"),OK);
    Test(TEXT("same magazine"),Gun->Magazine==Count&&Gun->VirtualMagazineAmmo==VirtualCount&&P->GetMagazineAmmo()==Count);
    Test(TEXT("same ammo and pouch"),M->AmmoDefinitionFor(*Gun)==Ammo&&M->PouchCount(Ammo)==Reserve);
    const int32 Cap=P->GetMagazineCapacity();
    switch(Phase)
    {
    case 0:Test(TEXT("misses paid once"),Count==1&&PS->GenericLaunches.Num()==2&&Reserve==100);break;
    case 1:Test(TEXT("cancel kept rounds"),Count==1&&Reserve==100);break;
    case 2:Test(TEXT("finite conservation"),Count==Cap&&Count+Reserve==101);break;
    case 3:Test(TEXT("instances"),Count==2&&M->Equipped(6)&&M->Equipped(6)->Magazine+Reserve==101);break;
    case 4:case 5:
        Test(TEXT("alternate full virtual"),Count==Cap&&VirtualCount==Cap&&Reserve==0&&Ammo==(Phase==4?TEXT("ammo_58_dbp10"):TEXT("ammo_58_dbp191")));
        Test(TEXT("only owned refund"),M->PouchCount(TEXT("ammo_58"))==101&&M->PouchCount(TEXT("ammo_58_dbp10"))==0);
        break;
    case 6:case 7:
        Test(TEXT("saved rounds"),Count==Cap-1&&VirtualCount==Count&&Reserve==0&&Ammo==TEXT("ammo_58_dbp191")&&M->Equipped(9)&&M->Equipped(9)->Magazine==2);
        Test(TEXT("pouch retained"),M->PouchCount(TEXT("ammo_58"))==101);break;
    case 8:
        {
            Test(TEXT("saiga paid once"),Count==2&&Reserve==40);
            int32 Contacts=0;
            for(int32 I=0;I<2;++I)
            {
                auto* T=GetWorld()->SpawnActor<AActor>();
                FColdSteelNetHitReport H;H.Target=T;H.AimOrigin=P->GetPawnViewLocation();
                H.Direction=P->GetBaseAimRotation().Vector();H.ImpactPoint=FVector(H.AimOrigin)+FVector(H.Direction)*(100.f+I*45.f);
                H.HitNormal=-FVector(H.Direction);H.ItemDefinition=Gun->Definition;H.ItemInstance=Gun->InstanceId;
                H.ConvergenceRounds=1;H.FireSequence=PS->LastGenericLaunchSequence;H.Flags=66;
                FColdSteelPreparedHit Hit;
                if(PS->PrepareHitReport(H,Hit))++Contacts;
                if(T)T->Destroy();
            }
            Row->SetNumberField(TEXT("contacts"),Contacts);
            Test(TEXT("two contacts one debit"),Contacts==2&&M->Equipped()->Magazine==2&&P->GetMagazineAmmo()==2);
            break;
        }
    case 9:case 10:
        Test(TEXT("one seat across resume"),Count==Cap&&Reserve+Count==100&&WeaponReloadStages::NeedsCycle(*Gun)==(Phase==9));break;
    }
    Row->SetStringField(TEXT("case"),MagazineWire::Names[Phase]);Row->SetNumberField(TEXT("phase"),Phase);
    Row->SetNumberField(TEXT("magazine"),Count);Row->SetNumberField(TEXT("virtual"),VirtualCount);
    Row->SetNumberField(TEXT("reserve"),double(Reserve));Row->SetStringField(TEXT("ammo"),Ammo);
    Row->SetBoolField(TEXT("passed"),OK);Results.Add(MakeShared<FJsonValueObject>(Row));
    bAllPassed&=OK;
    UE_LOG(LogTemp,Display,TEXT("MAG_WIRE server phase=%d ok=%d count=%d reserve=%lld ammo=%s cap=%d"),Phase,OK,Count,Reserve,*Ammo,Cap);
    Finished=Phase+1;Expected=INDEX_NONE;
}

bool AShotgunWireAuditGameMode::TickGenericAmmo(float Delta)
{
    if(!MagazineWire::Enabled())return false;
    Super::Tick(Delta);
    const double Now=GetWorld()->GetRealTimeSeconds();MagazineWire::ExitTimeout(GetWorld());
    if(ExitAt>=0){if(Now>=ExitAt)FPlatformMisc::RequestExit(false);return true;}
    if(!IsValid(Guest)||Now-Joined<.7)return true;
    auto* P=Cast<AFPSGAMECharacter>(Guest->GetPawn());auto* PS=Guest->GetPlayerState<AColdSteelPlayerState>();
    auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if(!P||!PS||!Model||!Model->IsAudit())return true;
    if(Prepared==INDEX_NONE && PresentationConnections==1 && Guest->Finished==0)
    {
        Guest->Finished=7;Guest->Results=PresentationHistory;Guest->bAllPassed=bPresentationPassed;
        ++PresentationConnections;
    }
    if(Guest->Finished==7 && PresentationConnections==0)
    {
        PresentationHistory=Guest->Results;bPresentationPassed=Guest->bAllPassed;
        Guest->ClientFinish(bPresentationPassed);
        UE_LOG(LogTemp,Display,TEXT("MAG_WIRE disconnect after virtual shot"));
        PresentationConnections=1;Prepared=INDEX_NONE;Guest=nullptr;return true;
    }
    if(Guest->Finished==11)
    {ShotgunWire::Save(Guest->Results,Guest->bAllPassed,TEXT("listen-host-authority"));Guest->ClientFinish(Guest->bAllPassed);ExitAt=Now+3.;return true;}
    if(Prepared!=Guest->Finished)
    {
        Prepared=Guest->Finished;Guest->Expected=Prepared;
        if(Prepared==0||Prepared==7)Guest->bAllPassed&=MagazineWire::Impair(GetWorld());
        if(Prepared==0||Prepared==8||Prepared==9)
        {
            Weapon=FGuid::NewGuid().ToString();
            auto S=MagazineWire::Seed(Model,Weapon,Prepared);
            if(!PS->ShadowModel)PS->ShadowModel=Model->CreateShadowModel(S);else PS->ShadowModel->AdoptNetMirror(S);
        }
        if(Prepared==7)
        {
            auto* Room=GetGameInstance()->GetSubsystem<UColdSteelNetSessionSubsystem>();
            PS->ShadowModel=Room?Room->RestoreGuestProfile(GetWorld(),MagazineWire::Profile):nullptr;
            if(!PS->ShadowModel){UE_LOG(LogTemp,Error,TEXT("MAG_WIRE missing guest cache"));Guest->bAllPassed=false;Guest->Finished=11;return true;}
            auto Stale=MagazineWire::Seed(Model,Weapon,7);const auto Previous=PS->ShadowModel->Snapshot();
            PS->EnsurePistolAmmoIds();
            const bool Merged=PS->RebasePistolUpload(Stale,Previous,true);
            Guest->bAllPassed&=Merged&&Stale.Items[0].Magazine==Previous.Items[0].Magazine&&Stale.AmmoPouch.FindRef(TEXT("ammo_58"))==101;
            UE_LOG(LogTemp,Display,TEXT("MAG_WIRE rejoined with new controller, cached profile, stale upload merged=%d"),Merged);
        }
        PS->BoundProfileId=MagazineWire::Profile;
        PS->ShadowModel->CurrentPawn=P;P->NetShadowProfile=PS->ShadowModel;
        if(Prepared==0||Prepared>=7)
        {
            P->ApplyColdSteelProfile(PS->ShadowModel);PistolAmmoWire::Pin(P);
        }
        if(auto* T=UDevelopmentTuningSubsystem::Find(P))
            T->SetEnabled(EDevelopmentTuningOption::InfiniteReserveAmmo,Prepared>=4&&Prepared<=6,GetWorld()->GetFirstPlayerController());
        PS->RefreshGunReserveMode();
        Guest->ClientMagazineSetup(Prepared,Weapon);LastSetup=Now;
    }
    PS->TickPistolAuthority();
    if(Now-LastSetup>2.){LastSetup=Now;Guest->ClientMagazineSetup(Prepared,Weapon);}
    return true;
}
