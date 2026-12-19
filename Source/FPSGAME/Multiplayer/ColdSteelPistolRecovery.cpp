#include "ColdSteelPlayerState.h"
#include "PistolAmmoHelpers.h"
#include "../FPSGAMECharacter.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Weapons/PistolDualWieldComponent.h"
#include "../Weapons/GunsmithSystem.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

void AColdSteelPlayerState::EnsurePistolAmmoIds()
{
    if(!PistolAmmoIds.IsEmpty()||!ShadowModel)return;
    TSet<FString> Groups;
    for(const TCHAR* Id:{TEXT("ue_m1911"),TEXT("ue_g18"),TEXT("ue_pit_viper2011"), TEXT("ue_desert_eagle"),TEXT("ue_dan_wesson715"),TEXT("ue_rsh12")})
        Groups.Add(ShadowModel->AmmoGroupFor(ShadowModel->CreateItem(Id)));
    // Detachable magazines and pistols can share a caliber (e.g. .50).
    // Keep the existing 12g channel exclusive to the tube/box shotgun family.
    for(const auto& Type:ShadowModel->AmmoCatalog())
        if(Groups.Contains(Type.Group)||Type.Group==TEXT("ammo_556")||Type.Group==TEXT("ammo_58")
            ||Type.Group==TEXT("ammo_m24_762x51")||Type.Group==TEXT("ammo_762")||Type.Group==TEXT("ammo_pkm_762x54r"))
            PistolAmmoIds.AddUnique(Type.Id);
    PistolPouchHistory.FindOrAdd(0);
}

void AColdSteelPlayerState::RequestPistolShot(uint32 Sequence,const FString& Instance,int32 ActiveSlot,int32 Rounds)
{
    PistolPredictedShots.Add({Sequence,Instance,Rounds});
    ServerRememberPistolShot(Sequence,Instance,ActiveSlot,Rounds,GetPawn());
}

bool AColdSteelPlayerState::RequestPistolReload(const FString& Instance,const FString& Ammo)
{
    auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if(!Model||!GetPawn()||!IsPistolServerReady(Instance)||IsPistolReloadPending(Instance))return false;
    const uint32 Serial=++PistolControlSequence;PistolPendingReloads.Add(Instance,Serial);
    ServerPistolReload(Serial,Instance,Ammo,Model->ProfileView().ActiveWeaponSlot,GetPawn());return true;
}

void AColdSteelPlayerState::CancelPistolReload(const FString& Instance)
{
    if(FParse::Param(FCommandLine::Get(),TEXT("PistolAmmoWire")))UE_LOG(LogTemp,Display,TEXT("PISTOL_AMMO_CANCEL_REQUEST id=%s pending=%u applying=%d sent=%d"),*Instance,PistolPendingReloads.FindRef(Instance),bApplyingPistolReceipt,PistolCancelPending.Contains(Instance));
    if(bApplyingPistolReceipt||PistolCancelPending.Contains(Instance))return;
    const auto* Serial=PistolPendingReloads.Find(Instance);if(!Serial)return;
    const uint32 ReloadSerial=*Serial;PistolCancelPending.Add(Instance);
    ServerPistolCancel(++PistolControlSequence,Instance,ReloadSerial,GetPawn());
}

void AColdSteelPlayerState::RefreshPistolAmmoCounters(AFPSGAMECharacter* Pawn,UColdSteelStatusModel* Model,bool AmmoChanged)
{
    if(!Pawn||!Model)return;
    ApplyGenericCounters(Pawn,Model);
    if(AmmoChanged){Pawn->ApplyColdSteelProfile(Model);return;}
    if(Pawn->DualPistols&&Pawn->DualPistols->IsActive())Pawn->DualPistols->RefreshNetworkAmmo(Model);
    else if(const auto* Gun=Model->FindItem(Pawn->ActiveInventoryWeapon);Gun&&ColdSteelInventory::IsDualPistol(*Gun))
    {Pawn->MagazineAmmo=Gun->Magazine;Pawn->RevolverCaseCount=PistolAmmo::Cases(*Gun);Pawn->ReserveAmmo=Model->AmmoCountFor(*Gun);}
}

void AColdSteelPlayerState::RecordPistolPouchChange(const TMap<FString,int64>& Before)
{
    EnsurePistolAmmoIds();
    for(const auto& Id:PistolAmmoIds)PistolPouchDelta.FindOrAdd(Id)+=ShadowModel->Current.AmmoPouch.FindRef(Id)-Before.FindRef(Id);
    PistolPouchHistory.Add(++PistolAmmoRevision,PistolPouchDelta);
    if(PistolAmmoRevision>512)PistolPouchHistory.Remove(PistolAmmoRevision-512);
    bServerDirty=true;ServerSaveTimer=20.f;
}

bool AColdSteelPlayerState::RebasePistolUpload(FColdSteelProfile& Incoming,const FColdSteelProfile& Previous,bool KeepServerPouch) const
{
    const TMap<FString,int64> Zero;
    const auto* Base=IncomingPistolAmmoRevision==0?&Zero:PistolPouchHistory.Find(IncomingPistolAmmoRevision);
    if(!KeepServerPouch&&!Base)return false;
    // Firearms no longer have a locally committed reload. Inventory transactions
    // have already applied their changes to Previous. A profile upload cannot
    // mint reserves or replay a reload debit, even with the current revision.
    for(const auto& Id:PistolAmmoIds)
        Incoming.AmmoPouch.FindOrAdd(Id)=Previous.AmmoPouch.FindRef(Id);
    const auto* G=GetGameInstance()->GetSubsystem<UGunsmithSystem>();
    TMap<FString,int64> Refunds;bool Resized=false;
    for(auto& Gun:Incoming.Items)if(IsMagazineGun(Gun))
        if(const auto* Old=Previous.Items.FindByPredicate([&](const auto& I){return I.InstanceId==Gun.InstanceId;}))
        {
            if(Old->Definition!=Gun.Definition)return false;
            // An interrupted M24 shot has a separate local casing/bolt animation.
            // This marker never transfers rounds and is not a reload transaction.
            if((WeaponReloadStages::NeedsM24ShotCycle(Gun)&&!WeaponReloadStages::NeedsCycle(*Old)) ||
                WeaponReloadStages::NeedsM24ShotCycle(*Old))
            {
                Gun.Magazine=Old->Magazine;Gun.VirtualMagazineAmmo=Old->VirtualMagazineAmmo;Gun.LoadedAmmoType=Old->LoadedAmmoType;
            }
            else PistolAmmo::CopyMagazine(Gun,*Old);
            if(!G)continue;
            const int32 Cap=G->CalculateItem(Gun,G->Installed(Gun)).Capacity;
            const int32 OldCap=G->CalculateItem(*Old,G->Installed(*Old)).Capacity;
            if(Cap==OldCap&&Gun.Magazine<=Cap)continue;
            Resized=true;const int32 Extra=FMath::Max(0,Gun.Magazine-Cap),Virtual=FMath::Min(Extra,Gun.VirtualMagazineAmmo);
            Gun.Magazine-=Extra;Gun.VirtualMagazineAmmo-=Virtual;
            if(PistolAmmo::Revolver(Gun))PistolAmmo::SetCases(Gun,FMath::Clamp(PistolAmmo::Cases(Gun),Gun.Magazine,Cap));
            if(Cap<OldCap||Extra>0)Refunds.FindOrAdd(ShadowModel->AmmoDefinitionFor(Gun))+=Extra-Virtual;
        }
    for(const auto& Pair:Refunds)
    {
        const int64 Count=Previous.AmmoPouch.FindRef(Pair.Key)+Pair.Value;
        if(Count>ColdSteelAmmo::MaxCount)return false;
        Incoming.AmmoPouch.Add(Pair.Key,Count);
    }
    if(Resized)Incoming.CampfireInventoryRevision=Previous.CampfireInventoryRevision+1;
    // A chunked snapshot begun before a newer reload/cancel cannot undo that
    // intent's held group. The next fresh snapshot carries the current serial.
    if(static_cast<int32>(IncomingPistolIntent-PistolProcessedControl)<0)
        Incoming.ActiveWeaponSlot=Previous.ActiveWeaponSlot;
    return true;
}

void AColdSteelPlayerState::SendPistolAmmo(bool Cowboy)
{
    if(!HasAuthority()||!ShadowModel)return;
    EnsurePistolAmmoIds();
    bPistolShotReceiptDue=false;
    FPistolNetAmmoState State;State.Pawn=GetPawn();State.Revision=++PistolReceiptRevision;
    State.AmmoRevision=PistolAmmoRevision;State.AcknowledgedShot=PistolProcessedShot;
    State.GenericAck=LastGenericLaunchSequence;
    State.InventoryRevision=ShadowModel->InventoryRevision();State.Cowboy=Cowboy;
    for(const auto& Id:PistolAmmoIds)
    {auto& Row=State.Pouch.AddDefaulted_GetRef();Row.Ammo=Id;Row.Count=ShadowModel->PouchCount(Id);Row.Delta=PistolPouchDelta.FindRef(Id);}
    for(const auto& I:ShadowModel->Items())if((I.Place==1||ServerGunLedgers.Contains(I.InstanceId)||PistolReloads.Contains(I.InstanceId)||bRestoreGuestAmmo)
        && IsMagazineGun(I))
    {
        auto& M=State.Magazines.AddDefaulted_GetRef();M.Instance=I.InstanceId;M.Ammo=ShadowModel->AmmoDefinitionFor(I);
        M.Rounds=I.Magazine;M.VirtualRounds=I.VirtualMagazineAmmo;M.Cases=PistolAmmo::Cases(I);
        M.NeedsCycle=WeaponReloadStages::NeedsCycle(I);M.EmptyCycle=WeaponReloadStages::UsesEmptyCycle(I);
        if(auto* L=ServerGunLedgers.Find(I.InstanceId))L->Magazine=I.Magazine;
    }
    for(const auto& Pair:PistolReloads)
    {const auto& R=Pair.Value;auto& Row=State.Reloads.AddDefaulted_GetRef();Row.Instance=R.Instance;Row.Serial=R.Serial;Row.Active=R.Active;Row.Rejected=R.Rejected;}
    ClientPistolAmmo(State);
}

void AColdSteelPlayerState::TickPistolRecovery()
{
    if(GetNetMode()!=NM_Client)return;
    if(PistolClientPawn.Get()!=GetPawn())
    {PistolClientPawn=GetPawn();ResetGenericPredictions();PistolPredictedShots.Reset();PistolPendingReloads.Reset();PistolCancelPending.Reset();PistolServerWeapons.Reset();}
    if(!bPendingPistolState)return;
    auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if(!Model||!GetPawn()||PendingPistolState.Pawn!=GetPawn()||Model->RuntimePawn()!=GetPawn()||PendingPistolState.InventoryRevision>Model->InventoryRevision())return;
    const auto Receipt=PendingPistolState;bPendingPistolState=false;ClientPistolAmmo_Implementation(Receipt);
}

void AColdSteelPlayerState::ClientPistolAmmo_Implementation(const FPistolNetAmmoState& Receipt)
{
    auto* Pawn=Cast<AFPSGAMECharacter>(GetPawn());auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if(!Model||static_cast<int32>(Receipt.Revision-PistolAppliedReceipt)<=0)return;
    if(!Pawn||Receipt.Pawn!=Pawn||!Pawn->IsLocallyControlled()||Model->RuntimePawn()!=Pawn||Receipt.InventoryRevision>Model->InventoryRevision())
    {if(!bPendingPistolState||static_cast<int32>(Receipt.Revision-PendingPistolState.Revision)>0){PendingPistolState=Receipt;bPendingPistolState=true;}return;}
    if(PistolClientPawn.Get()!=Pawn)
    {PistolClientPawn=Pawn;ResetGenericPredictions();PistolPredictedShots.Reset();PistolPendingReloads.Reset();PistolCancelPending.Reset();PistolServerWeapons.Reset();}
    TGuardValue<bool> Applying(bApplyingPistolReceipt,true);
    bPendingPistolState=false;Model->SyncRuntime();auto& State=Model->Current;
    bool PouchChanged=false,AmmoChanged=false;
    for(const auto& Row:Receipt.Pouch)
    {
        auto& Count=State.AmmoPouch.FindOrAdd(Row.Ammo);const int64 Previous=Count;
        // Owner receipts are ordered. Do not apply a count belonging to an older inventory revision.
        if(Receipt.InventoryRevision==State.CampfireInventoryRevision)
        {
            Count=Row.Count;
        }
        PistolAppliedPouchDelta.Add(Row.Ammo,Row.Delta);PouchChanged|=Previous!=Count;
    }
    bPistolAmmoInitialized=true;PistolAppliedReceipt=Receipt.Revision;PistolAppliedAmmoRevision=Receipt.AmmoRevision;
    PistolAppliedInventoryRevision=Receipt.InventoryRevision;
    PistolPredictedShots.RemoveAll([&](const auto& Shot){return static_cast<int32>(Shot.Sequence-Receipt.AcknowledgedShot)<=0;});
    if(!GenericAppliedSequence || int32(Receipt.GenericAck-GenericAppliedSequence)>0)
        GenericAppliedSequence=Receipt.GenericAck;
    GenericPredictedShots.RemoveAll([&](const auto& S){return int32(S.Sequence-Receipt.GenericAck)<=0;});
    for(const auto& M:Receipt.Magazines)
    {
        PistolServerWeapons.Add(M.Instance);
        if(auto* Gun=State.Items.FindByPredicate([&](const auto& I){return I.InstanceId==M.Instance;}))
        {
            AmmoChanged|=Model->AmmoDefinitionFor(*Gun)!=M.Ammo;
            Gun->Magazine=M.Rounds;Gun->VirtualMagazineAmmo=M.VirtualRounds;Gun->LoadedAmmoType=M.Ammo;
            if(!WeaponReloadStages::NeedsM24ShotCycle(*Gun) && (WeaponReloadStages::NeedsCycle(*Gun)!=M.NeedsCycle||(M.NeedsCycle&&WeaponReloadStages::UsesEmptyCycle(*Gun)!=M.EmptyCycle)))
                WeaponReloadStages::SetNeedsCycle(*Gun,M.NeedsCycle?(M.EmptyCycle?1:2):0);
            PistolAmmo::SetCases(*Gun,M.Cases);
            if(!ColdSteelInventory::IsDualPistol(*Gun))ReconcileGenericMagazine(*Gun,M.Rounds,M.VirtualRounds);
            else for(const auto& Shot:PistolPredictedShots)if(Shot.Instance==M.Instance)
            {Gun->Magazine=FMath::Max(0,Gun->Magazine-Shot.Rounds);Gun->VirtualMagazineAmmo=FMath::Max(0,Gun->VirtualMagazineAmmo-Shot.Rounds);}
        }
    }
    RefreshPistolAmmoCounters(Pawn,Model,AmmoChanged);
    bool Finished=false;
    for(const auto& R:Receipt.Reloads)
    {
        const auto* Pending=PistolPendingReloads.Find(R.Instance);
        if(!Pending||*Pending!=R.Serial||R.Active)continue;
        PistolPendingReloads.Remove(R.Instance);PistolCancelPending.Remove(R.Instance);Finished=true;
        if(Pawn->DualPistols&&Pawn->DualPistols->IsActive())Pawn->DualPistols->FinishNetworkReload(R.Instance);
        else if(Pawn->ActiveInventoryWeapon==R.Instance&&Pawn->IsReloading())Pawn->InterruptReload();
    }
    if(Receipt.Cowboy)
    {
        Pawn->NotifyCowboyReload();
        Finished=true;
    }
    if(PouchChanged||AmmoChanged)Model->NotifyChanged();
    if(Finished)Model->SaveNow();
}

void AColdSteelPlayerState::PreservePistolClientAmmo(FColdSteelProfile& Incoming) const
{
    const auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();if(!Model||!bPistolAmmoInitialized)return;
    if(Incoming.CampfireInventoryRevision==Model->Current.CampfireInventoryRevision)
        for(const auto& Pair:PistolAppliedPouchDelta)Incoming.AmmoPouch.Add(Pair.Key,Model->Current.AmmoPouch.FindRef(Pair.Key));
    for(auto& Gun:Incoming.Items)if(IsMagazineGun(Gun)&&PistolServerWeapons.Contains(Gun.InstanceId))
        if(const auto* Old=Model->FindItem(Gun.InstanceId))PistolAmmo::CopyMagazine(Gun,*Old);
}
