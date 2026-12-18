#include "FPSGAMECharacter.h"
#include "UI/ColdSteelStatusModel.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "HAL/PlatformMisc.h"

void AFPSGAMECharacter::RunInfiniteAmmoAudit()
{
    FString ProfileName;
    if (!FParse::Value(FCommandLine::Get(), TEXT("ColdSteelProfile="), ProfileName) || !ProfileName.StartsWith(TEXT("InfiniteAmmoAudit_")))
    {
        UE_LOG(LogTemp, Error, TEXT("InfiniteAmmoAudit: FAIL requires isolated profile"));
        FGenericPlatformMisc::RequestExit(false);
        return;
    }
    auto* Profile = GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (!Profile || IsWeaponBusy() || GetWorld()->GetTimeSeconds() < 5.0) return;
    auto Check = [](bool OK, const TCHAR* Case)
    {
        UE_LOG(LogTemp, Display, TEXT("InfiniteAmmoAudit: %s %s"), OK ? TEXT("PASS") : TEXT("FAIL"), Case);
    };
    if(FParse::Param(FCommandLine::Get(),TEXT("GenericRangeAudit")))
    {
        if(GetNetMode()!=NM_Standalone || !Profile->IsAudit())return;
        if(InfiniteAmmoAuditStage==0)
        {
            auto Fixture=Profile->Snapshot();
            Fixture.Items.Reset();Fixture.AmmoPouch.Reset();Fixture.ActiveWeaponSlot=6;Fixture.ActiveProductionTool.Reset();
            auto Gun=Profile->CreateItem(TEXT("ue_qbz191"));Gun.Place=1;Gun.Cell=6;
            Gun.Magazine=2;Gun.VirtualMagazineAmmo=0;Gun.LoadedAmmoType=TEXT("ammo_58");Fixture.Items.Add(Gun);
            Profile->AdoptNetMirror(Fixture);ApplyColdSteelProfile(Profile);
            InfiniteAmmoAuditStage=1;return;
        }
        const auto* Gun=Profile->Equipped();
        if(!Gun || Gun->Definition!=TEXT("ue_qbz191"))return;
        const FString Id=Gun->InstanceId;
        const auto Type=Profile->AmmoDefinitionFor(*Gun);
        if(InfiniteAmmoAuditStage==1)
        {
            const auto Choices=Profile->CompatibleAmmo(*Gun);
            Check(HasInfiniteReserveAmmo()&&Choices.Num()==3&&!Choices.ContainsByPredicate([](const auto& C){return !C.Unlimited||C.Count!=0;}),
                TEXT("range all gun choices available at zero"));
            Check(StartAmmoSwitch(Id,TEXT("ammo_58_dbp10")),TEXT("range DBP10 switch started"));
        }
        else if(InfiniteAmmoAuditStage==2)
        {
            Check(Type==TEXT("ammo_58_dbp10")&&Gun->Magazine==MagazineCapacity&&Gun->VirtualMagazineAmmo==Gun->Magazine&&
                Profile->PouchCount(TEXT("ammo_58"))==2&&Profile->PouchCount(Type)==0,TEXT("only real rounds returned"));
            MagazineAmmo-=3;Profile->SyncRuntime();ReloadPressed();
            Check(IsReloading(),TEXT("zero DBP10 reserve partial reload"));
        }
        else if(InfiniteAmmoAuditStage==3)
        {
            Check(MagazineAmmo==MagazineCapacity&&Gun->VirtualMagazineAmmo==MagazineCapacity,TEXT("DBP10 virtual reload"));
            Check(StartAmmoSwitch(Id,TEXT("ammo_58_dbp191")),TEXT("range DBP191 switch started"));
        }
        else if(InfiniteAmmoAuditStage==4)
        {
            Check(Type==TEXT("ammo_58_dbp191")&&Gun->Magazine==MagazineCapacity&&Gun->VirtualMagazineAmmo==MagazineCapacity&&
                Profile->PouchCount(TEXT("ammo_58_dbp10"))==0&&Profile->PouchCount(Type)==0,TEXT("no virtual refund on second switch"));
            MagazineAmmo=0;Profile->SyncRuntime();ReloadPressed();
            Check(IsReloading(),TEXT("zero DBP191 reserve empty reload"));
        }
        else
        {
            Check(HasInfiniteReserveAmmo()&&MagazineAmmo==MagazineCapacity&&Gun->VirtualMagazineAmmo==MagazineCapacity&&Profile->PouchCount(Type)==0,TEXT("DBP191 virtual empty reload"));
            UE_LOG(LogTemp,Display,TEXT("InfiniteAmmoAudit: COMPLETE"));bRunInfiniteAmmoAudit=false;
            FGenericPlatformMisc::RequestExit(false);
        }
        ++InfiniteAmmoAuditStage;return;
    }
    if (InfiniteAmmoAuditStage == 0)
    {
        Check(HasInfiniteReserveAmmo() && bInventoryWeaponReady, TEXT("scene enabled and weapon equipped"));
        InfiniteAmmoAuditReserve = Profile->AmmoCount();
        MagazineAmmo = 0;
        ReserveAmmo = 0;
        // The next regular Tick must initiate an empty reload without input.
        InfiniteAmmoAuditStage = 1;
    }
    else if (InfiniteAmmoAuditStage == 1)
    {
        Check(MagazineAmmo == MagazineCapacity, TEXT("automatic empty reload completed with zero reserve"));
        Check(Profile->AmmoCount() == InfiniteAmmoAuditReserve, TEXT("backpack ammo preserved"));
        MagazineAmmo = MagazineCapacity - 3;
        ReserveAmmo = 0;
        ReloadPressed();
        Check(IsReloading(), TEXT("manual partial reload accepted with zero reserve"));
        InfiniteAmmoAuditStage = 2;
    }
    else if (InfiniteAmmoAuditStage == 2)
    {
        Check(MagazineAmmo == MagazineCapacity && Profile->AmmoCount() == InfiniteAmmoAuditReserve, TEXT("partial refill and inventory preserved"));
        Check(Profile->Equipped() && Profile->Equipped()->Magazine == MagazineCapacity, TEXT("filled magazine synchronized to profile"));
        UE_LOG(LogTemp, Display, TEXT("InfiniteAmmoAudit: COMPLETE"));
        InfiniteAmmoAuditStage = 3;
        FGenericPlatformMisc::RequestExit(false);
    }
}
