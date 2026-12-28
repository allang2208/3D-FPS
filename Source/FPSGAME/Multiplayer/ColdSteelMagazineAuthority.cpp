#include "ColdSteelPlayerState.h"
#include "../FPSGAMECharacter.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/WeaponReloadStages.h"
#include "../Weapons/LMG201WeaponAssets.h"
#include "../Weapons/LMG201MW19Assets.h"
#include "../Weapons/M249SideMagazine.h"
#include "../Weapons/M249MW19Assets.h"
#include "../Weapons/M249ReloadTiming.h"
#include "../Weapons/SniperSuppressorAssets.h"
#include "../Weapons/M24ReloadTiming.h"
#include "../Weapons/M4DrumReloadTiming.h"
#include "../Weapons/LMGBoxReloadTiming.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "Animation/AnimSequence.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"

bool AColdSteelPlayerState::IsMagazineGun(const FColdSteelItem& Gun) const
{
    return ColdSteelInventory::IsDualPistol(Gun)||SniperSuppressorAssets::SupportsZhiming(Gun.Definition)||IsGenericFirearm(Gun);
}

bool AColdSteelPlayerState::UsesMagazineAuthority(const FString& Instance) const
{
    if(Instance.IsEmpty())return false;
    const auto* M=HasAuthority()?ShadowModel.Get():GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    const auto* Item=M?M->FindItem(Instance):nullptr;
    return Item && !ColdSteelInventory::IsDualPistol(*Item) && IsMagazineGun(*Item);
}

void AColdSteelPlayerState::RefreshGunReserveMode()
{
    if(!HasAuthority())return;
    const auto* Pawn=GetPawn();
    const auto* Tuning=Pawn?UDevelopmentTuningSubsystem::Find(Pawn):nullptr;
    const bool Enabled=Tuning && Tuning->InfiniteReserveFor(Pawn);
    if(Enabled!=bUnlimitedGunReserve){bUnlimitedGunReserve=Enabled;ForceNetUpdate();}
}

void AColdSteelPlayerState::ApplyGenericCounters(AFPSGAMECharacter* Pawn,UColdSteelStatusModel* Model)
{
    if(!Pawn||!Model)return;
    const auto* Item=Model->Equipped();
    if(Item&&Item->InstanceId==Pawn->GetActiveWeaponInstance()&&!ColdSteelInventory::IsDualPistol(*Item)&&IsMagazineGun(*Item))
        Pawn->SyncAmmoCountersFromProfile(Model);
}

bool AColdSteelPlayerState::DebitMagazineLaunch(const FColdSteelItem& Fired,int32 Rounds,uint32 Sequence)
{
    if(!HasAuthority()||!ShadowModel||!Sequence||Rounds<=0)return false;
    auto* Item=ShadowModel->Current.Items.FindByPredicate([&](const auto& V){return V.InstanceId==Fired.InstanceId;});
    if(!Item || Item->Definition!=Fired.Definition || Item->Magazine!=Fired.Magazine ||
        Item->Magazine<Rounds || WeaponReloadStages::NeedsCycle(*Item))return false;
    auto& L=ServerGunLedgers.FindOrAdd(Item->InstanceId);
    if(L.AccountedFireSequences.Contains(Sequence))return false;
    Item->Magazine-=Rounds;
    Item->VirtualMagazineAmmo=FMath::Clamp(Item->VirtualMagazineAmmo-Rounds,0,Item->Magazine);
    L.Magazine=Item->Magazine;L.ReloadReadyAt=0.;L.LastSequence=Sequence;
    L.LastServerAt=GetWorld()->GetTimeSeconds();L.AccountedFireSequences.Add(Sequence);
    for(auto It=L.AccountedFireSequences.CreateIterator();It;++It)
        if(int32(Sequence-*It)>256)It.RemoveCurrent();
    // SyncRuntime can run in a hit callback or before a disconnect snapshot.
    ApplyGenericCounters(Cast<AFPSGAMECharacter>(GetPawn()),ShadowModel);
    bServerDirty=true;
    return true;
}

void AColdSteelPlayerState::ResetGenericPredictions()
{
    GenericPredictedShots.Reset();GenericAppliedSequence=0;
}

void AColdSteelPlayerState::RequestGenericShot(APawn* Source,const FString& Instance,uint32 Sequence,int32 Rounds)
{
    if(!Source || Source!=GetPawn() || !Sequence)return;
    GenericPredictedShots.Add({Sequence,Instance,Rounds});
    const auto* Pawn=Cast<AFPSGAMECharacter>(Source);
    if(Pawn && SniperSuppressorAssets::SupportsZhiming(Pawn->ActiveInventoryWeaponDefinition))
        ServerRememberM24Launch(Source,Instance,Sequence,Rounds);
    else ServerRememberGenericLaunch(Source,Instance,Sequence,Rounds);
}

void AColdSteelPlayerState::SendGenericMagazine(const FString& Instance,uint32 Sequence)
{
    const auto* Gun=ShadowModel?ShadowModel->FindItem(Instance):nullptr;
    if(!Gun || !IsMagazineGun(*Gun)){SendPistolAmmo();return;}
    ClientGenericMagazine(GetPawn(),Instance,Sequence,Gun->Magazine,Gun->VirtualMagazineAmmo);
}

void AColdSteelPlayerState::ReconcileGenericMagazine(FColdSteelItem& Gun,int32 Rounds,int32 Virtual)
{
    Gun.Magazine=FMath::Max(0,Rounds);
    Gun.VirtualMagazineAmmo=FMath::Clamp(Virtual,0,Gun.Magazine);
    for(const auto& S:GenericPredictedShots)if(S.Instance==Gun.InstanceId)
    {
        Gun.Magazine=FMath::Max(0,Gun.Magazine-S.Rounds);
        Gun.VirtualMagazineAmmo=FMath::Max(0,Gun.VirtualMagazineAmmo-S.Rounds);
    }
}

void AColdSteelPlayerState::ClientGenericMagazine_Implementation(APawn* Source,const FString& Instance,
    uint32 Sequence,int32 Rounds,int32 Virtual)
{
    auto* Pawn=Cast<AFPSGAMECharacter>(GetPawn());
    auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if(!Pawn||Source!=Pawn||!Pawn->IsLocallyControlled()||!Model||Model->RuntimePawn()!=Pawn||
        (GenericAppliedSequence&&int32(Sequence-GenericAppliedSequence)<=0))return;
    GenericAppliedSequence=Sequence;
    GenericPredictedShots.RemoveAll([&](const auto& S){return int32(S.Sequence-Sequence)<=0;});
    // An inventory baseline may be waiting for its manifest. A late baseline
    // must not undo a newer reliable shot acknowledgement.
    if(bPendingPistolState&&PendingPistolState.Pawn==Source&&int32(Sequence-PendingPistolState.GenericAck)>0)
        for(auto& M:PendingPistolState.Magazines)if(M.Instance==Instance)
        {M.Rounds=Rounds;M.VirtualRounds=Virtual;}
    auto* Gun=Model->Current.Items.FindByPredicate([&](const auto& I){return I.InstanceId==Instance;});
    if(!Gun)return;
    ReconcileGenericMagazine(*Gun,Rounds,Virtual);
    if(Instance==Pawn->GetActiveWeaponInstance())ApplyGenericCounters(Pawn,Model);
}

void AColdSteelPlayerState::SelectMagazineWeapon(const FString& Instance,int32 Slot)
{
    if(!bApplyingPistolReceipt && GetPawn() && !Instance.IsEmpty())
        ServerSelectMagazineWeapon(GetPawn(),++PistolControlSequence,Instance,Slot);
}

void AColdSteelPlayerState::StopMagazineActionsExcept(const FString& Instance)
{
    for(auto& Pair:PistolReloads)
        if(Pair.Value.Generic && Pair.Value.Active && Pair.Key!=Instance)FinishPistolReload(Pair.Value);
}

void AColdSteelPlayerState::ServerSelectMagazineWeapon_Implementation(APawn* Source,uint32 Serial,const FString& Instance,int32 Slot)
{
    if(!Source || Source!=GetPawn() || !ShadowModel || !Serial ||
        int32(Serial-PistolProcessedControl)<=0 || (Slot!=6 && Slot!=9))return;
    const auto* Next=ShadowModel->Equipped(Slot);
    const auto* Old=ShadowModel->Equipped();
    if(!Next || Next->InstanceId!=Instance || (!UsesMagazineAuthority(Instance)&&(!Old||!UsesMagazineAuthority(Old->InstanceId))) ||
        ShadowModel->ActiveProductionTool())return;
    PistolProcessedControl=Serial;
    TickPistolAuthority();
    StopMagazineActionsExcept(Instance);
    if(ShadowModel->Current.ActiveWeaponSlot!=Slot)
    {
        ShadowModel->Current.ActiveWeaponSlot=Slot;
        ApplyShadowToServerPawn();bServerDirty=true;
    }
    SendPistolAmmo();
}

void AColdSteelPlayerState::BeginGenericReload(FPistolServerReload& R,AFPSGAMECharacter* Pawn)
{
    R.Generic=true;
    const auto Reject=[&](){R.Rejected=true;PistolReloads.Add(R.Instance,R);SendPistolAmmo();};
    const auto* G=GetGameInstance()->GetSubsystem<UGunsmithSystem>();
    const auto* Gun=ShadowModel->Equipped();
    const auto* Health=Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
    if(!G||!Gun||!UsesMagazineAuthority(R.Instance)||R.Instance!=Gun->InstanceId||R.Instance!=Pawn->GetActiveWeaponInstance()||
       Gun->Cell!=R.ActiveSlot || Gun->Place!=1 || !Health||Health->IsDead()||Pawn->IsTraversing()||
       IsServerShieldThrowActive(Pawn)||Pawn->IsCastBlockingLeftHandAction()||HasAuthorityConsumableReservation(Pawn)||
       ShadowModel->ActiveProductionTool()){Reject();return;}
    R.OriginalAmmo=ShadowModel->AmmoDefinitionFor(*Gun);
    R.Switching=!R.Ammo.IsEmpty();
    if(R.Switching&&!ShadowModel->CanSwitchAmmo(R.Instance,R.Ammo)){Reject();return;}
    if(!R.Switching)R.Ammo=R.OriginalAmmo;
    R.Capacity=G->CalculateItem(*Gun,G->Installed(*Gun)).Capacity;
    R.CycleOnly=!R.Switching&&WeaponReloadStages::NeedsCycle(*Gun);
    R.Empty=R.CycleOnly?WeaponReloadStages::UsesEmptyCycle(*Gun):(R.Switching||Gun->Magazine==0);
    const int32 Room=R.Capacity-(R.Switching?0:Gun->Magazine);
    if(R.Capacity<=0||R.Capacity>1000||(!R.CycleOnly && (Room<=0 ||
       (!Pawn->HasInfiniteReserveAmmoFor(R.Ammo) && ShadowModel->PouchCount(R.Ammo)<=0)))){Reject();return;}
    R.Count=R.CycleOnly?0:Room;
    const bool Cloth=Pawn->HasLMG201ClothBox(), Side=Pawn->HasM249SideMagazine();
    const bool M249=Gun->Definition==TEXT("ue_m249");
    R.PendingCycle=Cloth?(R.Empty?1:2):R.Empty?1:((M249&&!Side)||Gun->Definition==TEXT("ue_pkm_lowpoly"))?2:0;
    auto Stages=WeaponReloadStages::ForWeapon(Gun->Definition,R.Empty,Pawn->bDrumInstalled);
    const UAnimSequence* Clip=R.Empty?Pawn->ReloadEmptyAnimation.Get():Pawn->ReloadAnimation.Get();
    if(Pawn->bDrumInstalled)Clip=R.Empty?Pawn->DrumReloadEmptyAnimation.Get():Pawn->DrumReloadAnimation.Get();
    if(Cloth)
    {
        Clip=R.Empty?Pawn->LMG201ClothReloadEmptyAnimation.Get():Pawn->LMG201ClothReloadAnimation.Get();
        Stages=R.Empty
            ? FWeaponReloadStages{LMG201MW19Assets::ClothReloadInsert, LMG201MW19Assets::ClothEmptyCycleBegin, LMG201MW19Assets::ClothEmptyReady}
            : FWeaponReloadStages{LMG201MW19Assets::ClothReloadInsert, LMG201MW19Assets::ClothReloadCycleBegin, LMG201MW19Assets::ClothReloadReady};
    }
    if(Side)
    {
        Clip=LoadObject<UAnimSequence>(nullptr,*M249SideMagazine::AnimationPath(R.Empty));
        Stages=R.Empty
            ? FWeaponReloadStages{M249SideMagazine::EmptyInsert,M249SideMagazine::CycleBegin,M249SideMagazine::ChargeClosed}
            : FWeaponReloadStages{M249SideMagazine::Insert,M249SideMagazine::Insert,M249SideMagazine::Insert};
    }
    // Reproduce the local animation-to-gameplay clock without advancing a remote
    // viewmodel or trusting any time or capacity supplied by the owner.
    const float Duration=FMath::Max(.01f,Pawn->GetReloadSeconds(R.Empty));
    const LMGBoxReloadTiming::EProfile LmgBoxProfile=LMGBoxReloadTiming::Resolve(Gun->Definition,Cloth,Side,R.Empty);
    // Dedicated servers can price a PKM reload without loading its first-person clip.
    // Keep the 8.45/7.55 s source domain independent of the player's reload speed.
    const bool bPKMClock=LmgBoxProfile==LMGBoxReloadTiming::EProfile::PKM ||
        LmgBoxProfile==LMGBoxReloadTiming::EProfile::PKMEmpty;
    const float Length=Clip ? Clip->GetPlayLength() :
        (bPKMClock ? LMGBoxReloadTiming::SourceLength(LmgBoxProfile) : FMath::Max(Duration,Stages.Ready));
    const bool OldDrum=Pawn->bUsingM4Infima&&!Pawn->UsesMW19RifleMotion()&&Pawn->bDrumInstalled&&!Pawn->bUseQBZ191&&!Pawn->bUseM16;
    auto Seconds=[&](float Mark)
    {
        float A=0.f,B=1.f;
        for(int32 I=0;I<20;++I)
        {
            const float T=(A+B)*.5f;
            const float Source=LmgBoxProfile!=LMGBoxReloadTiming::EProfile::None
                ? LMGBoxReloadTiming::SourceSeconds(LmgBoxProfile,T,Length)
                : Gun->Definition==TEXT("ue_m24")?M24ReloadTiming::SourceSeconds(T,Length,R.Empty?Pawn->M24GearBoltDurationScale:1.f)
                : OldDrum?M4DrumReloadTiming::SourceSeconds(T,R.Empty):T*Length;
            if(Source<Mark)A=T;else B=T;
        }
        return B*Duration;
    };
    const float Resume=R.CycleOnly?Seconds(Stages.CycleBegin):0.f;
    R.Seats.Add(Seconds(Stages.Insert));
    R.Duration=FMath::Max(.001f,Duration-Resume);
    R.ReadyAt=FMath::Clamp(Seconds(Stages.Ready)-Resume,0.f,R.Duration);
    R.Cleared=true;R.Active=true;R.Started=GetWorld()->GetTimeSeconds();
    StopMagazineActionsExcept(R.Instance);
    PistolReloads.Add(R.Instance,R);
    SendPistolAmmo();
}

