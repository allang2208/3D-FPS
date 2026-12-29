#include "FPSGAMECharacter.h"
#include "Weapons/Super90WeaponAssets.h"
#include "Weapons/Super90MW22Assets.h"
#include "Weapons/M870WeaponAssets.h"
#include "Weapons/M870MW19Assets.h"
#include "Weapons/FPSWeaponFXComponent.h"
#include "Weapons/Super90SpeedloaderAssets.h"
#include "Weapons/Super90LoaderPushTiming.h"
#include "UI/ColdSteelStatusModel.h"
#include "Animation/AnimSequence.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "TimerManager.h"
#include "Multiplayer/ColdSteelPlayerState.h"

void AFPSGAMECharacter::BeginSuper90Reload()
{
    using namespace Super90WeaponAssets;
    // Remote pawns are reloaded by PlayerState authority, never by their
    // automatic empty-magazine tick against the host's local inventory.
    if(!IsLocallyControlled()&&GetNetMode()!=NM_Standalone)return;
    if(IsM870Weapon()&&IsRevolverFireActionPlaying()){bRevolverReloadAfterFire=true;return;}
    if(!bInventoryWeaponReady || IsWeaponBusy() || IsCastBlockingLeftHandAction())return;
    auto* PS=GetPlayerState<AColdSteelPlayerState>();
    if(GetNetMode()==NM_Client&&(!PS||!PS->IsSuper90ServerReady(ActiveInventoryWeapon)||PS->IsSuper90ReloadPending()))return;
    auto* Profile=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    const bool Switching=!PendingAmmoType.IsEmpty();
    if(Switching&&(!Profile||!Profile->CanSwitchAmmo(PendingAmmoWeapon,PendingAmmoType)))return;
    const bool CycleOnly=!Switching&&NeedsReloadCycle();
    if(!Switching&&!CycleOnly && (MagazineAmmo>=MagazineCapacity || (!HasInfiniteReserveAmmo()&&ReserveAmmo<=0)))return;
    // Preserve only the final recoil window, not the source's appended inspection.
    if(IsRevolverFireActionPlaying()){bRevolverReloadAfterFire=true;return;}
    bRevolverReloadAfterFire=false;
    bPendingEmptyReload=Switching||CycleOnly||MagazineAmmo==0;
    // One action owns the raise, every shell, and the final return to the grip.
    // The normal variant keeps the bolt closed throughout the same feed loops.
    const int32 Available=Switching&&HasInfiniteReserveAmmoFor(PendingAmmoType)?MagazineCapacity:Switching?int32(FMath::Min<int64>(MagazineCapacity,Profile->PouchCount(PendingAmmoType)))
        :HasInfiniteReserveAmmo()?MagazineCapacity:ReserveAmmo;
    Super90ReloadCount=CycleOnly?0:FMath::Min(MagazineCapacity-(Switching?0:MagazineAmmo),Available);
    bSuper90SpeedReload=bSuper90LoaderInstalled;
    if(bSuper90SpeedReload)Super90ReloadCount=FMath::Min(Super90ReloadCount,Super90SpeedloaderAssets::Capacity);
    UAnimSequence* Clip=bPendingEmptyReload?ReloadEmptyAnimation.Get():ReloadAnimation.Get();
    if(bSuper90SpeedReload)
    {
        // One physical loader carries at most seven shells. A second reload
        // action fills the remaining space in a larger tube.
        const int32 ClipCount=FMath::Min(Super90ReloadCount,Super90SpeedloaderAssets::Capacity);
        const auto& Clips=bPendingEmptyReload?Super90LoaderEmpty:Super90LoaderNormal;
        Clip=Clips.IsValidIndex(ClipCount)?Clips[ClipCount].Get():nullptr;
    }
    else if(CycleOnly)
    {
        // A resumed pending chamber needs the cycle itself, without replaying
        // the feeding hand's return or displaying any loader props.
        Clip=Super90LoaderEmpty.IsValidIndex(0)?Super90LoaderEmpty[0].Get():nullptr;
    }
    const bool bM870=IsM870Weapon();
    const float SingleRef=bM870?M870MW19Assets::SingleReload:Super90MW22Assets::SingleReload;
    const float FullRef=bM870?M870MW19Assets::FullReload:Super90MW22Assets::FullReload;
    const float TailStart=bM870?M870MW19Assets::TailBegin:Super90MW22Assets::TailBeginFor(bPendingEmptyReload);
    Super90SingleLength=Clip?Clip->GetPlayLength():SingleRef;
    if(!Clip){bSuper90SpeedReload=false;return;}
    Super90ReloadCommitted=0;
    bSuper90CancelReload=false;
    if(IsSuper90Weapon() && !bSuper90SpeedReload && !CycleOnly)
    {
        // Consume the shot that may have started an empty reload. Keep bFireHeld
        // latched until release so the same press cannot interrupt or fire later.
        bPistolShotPending=false;
    }
    bM870SpeedloaderDroppedThisReload=false;
    bReloadCycleOnly=CycleOnly;
    bReloadAmmoCommitted=CycleOnly;
    bReloadAfterCasting=false;
    ReloadResumeElapsed=0.f;
    StopMechanicalAudio();
    SetAimingState(false);
    ExitSprintForWeapon();
    GetWorldTimerManager().ClearTimer(FireTimerHandle);
    // Normal reload stats still describe one shell, not an entire seven-shell fill.
    Super90ReloadRate=bPendingEmptyReload?FullRef/FMath::Max(.01f,EmptyReloadDuration):SingleRef/FMath::Max(.01f,ReloadDuration);
    if(bSuper90SpeedReload)Super90ReloadRate=bPendingEmptyReload
        ?Super90SpeedloaderAssets::EmptyPacedReferenceFor(bM870)/FMath::Max(.01f,EmptyReloadDuration)
        :Super90SpeedloaderAssets::NormalPacedReferenceFor(bM870)/FMath::Max(.01f,ReloadDuration);
    Super90ReloadTail=bSuper90SpeedReload
        ?Super90SpeedloaderAssets::FirstContact(Super90ReloadCount,bM870)
        :(bM870?M870MW19Assets::TailForCount(Super90ReloadCount):Super90MW22Assets::TailForCount(Super90ReloadCount,bPendingEmptyReload));
    WeaponState=bPendingEmptyReload?EAKMWeaponState::ReloadingEmpty:EAKMWeaponState::Reloading;
    WeaponActionStartedAt=GetWorld()->GetTimeSeconds();
    WeaponStateElapsed=0.f;
    WeaponStateDuration=(Super90ReloadTail+Super90SingleLength-TailStart)/Super90ReloadRate;
    if(bSuper90SpeedReload||CycleOnly)WeaponStateDuration=Super90SingleLength/Super90ReloadRate;
    PlayWeaponAnimation(Clip,false,Super90ReloadRate);
    ActionDuration=WeaponStateDuration;
    if(GetNetMode()==NM_Client)PS->RequestSuper90Reload(ActiveInventoryWeapon,PendingAmmoType);
    UpdateSuper90SpeedloaderVisual();
    SetSuper90ReloadCues();
}

void AFPSGAMECharacter::SetSuper90ReloadCues()
{
    using namespace Super90WeaponAssets;
    if(bSuper90SpeedReload)
    {
        SetSuper90LoaderCues();return;
    }
    if(IsM870Weapon())
    {
        namespace M870 = M870MW19Assets;
        ReloadStages={M870::Insert,M870::TailBegin,bReloadCycleOnly?M870::CycleClosed:M870::ReloadClosed};
        MechanicalCueTimes.Reset();MechanicalCueSounds.Reset();MechanicalCueGains.Reset();NextMechanicalCue=0;
        auto AddCue=[this](float At,const TCHAR* Key,float Gain)
        {
            MechanicalCueTimes.Add(At);
            MechanicalCueSounds.Add(GetCachedMechanicalSound(M870::SoundPath(Key)));
            MechanicalCueGains.Add(Gain);
        };
        if(bReloadCycleOnly)
        {
            AddCue(M870::CyclePull,TEXT("rechamber_pull_a"),1.00f);
            AddCue(M870::CyclePush,TEXT("rechamber_push_a"),1.00f);
        }
        else
        {
            AddCue(0.000f,TEXT("reload_start_twist"),0.90f);
            if(Super90ReloadCount>0)AddCue(M870::Insert,TEXT("reload_start_shellin"),0.98f);
            static const TCHAR* ShellKeys[4]={
                TEXT("reload_loop_shellin_01"),TEXT("reload_loop_shellin_02"),
                TEXT("reload_loop_shellin_03"),TEXT("reload_loop_shellin_04")
            };
            for(int32 I=1;I<Super90ReloadCount;++I)
            {
                const float LoopBase=M870::StartFrames+(I-1)*M870::LoopStep;
                AddCue(LoopBase+2.f/60.f,TEXT("reload_loop_port_start"),0.72f);
                AddCue(M870::Insert+I*M870::LoopStep,ShellKeys[(I-1)&3],0.98f);
                AddCue(LoopBase+26.f/60.f,TEXT("reload_loop_port_end"),0.72f);
            }
            if(bPendingEmptyReload)
            {
                AddCue(Super90ReloadTail,TEXT("reload_empty_twist"),0.90f);
                AddCue(Super90ReloadTail+M870::ReloadPull-M870::TailBegin,TEXT("rechamber_pull_a"),1.00f);
                AddCue(Super90ReloadTail+M870::ReloadPush-M870::TailBegin,TEXT("rechamber_push_a"),1.00f);
                AddCue(Super90ReloadTail+M870::ReloadEmptyEndCue-M870::TailBegin,TEXT("reload_empty_end"),0.92f);
            }
            else
            {
                AddCue(Super90ReloadTail,TEXT("reload_end_turnover"),0.90f);
                AddCue(Super90ReloadTail+M870::ReloadTacShoulderCue-M870::TailBegin,TEXT("reload_end_shoulder"),0.90f);
            }
        }
        const float SourceTime=bReloadCycleOnly?Super90ReloadSourceTime(WeaponStateElapsed):WeaponStateElapsed*Super90ReloadRate;
        while(NextMechanicalCue<MechanicalCueTimes.Num()&&MechanicalCueTimes[NextMechanicalCue]<SourceTime)
            ++NextMechanicalCue;
        return;
    }
    namespace S90 = Super90MW22Assets;
    ReloadStages={S90::ShellContact(0,bPendingEmptyReload),S90::TailBeginFor(bPendingEmptyReload),
        bReloadCycleOnly?S90::CycleClosed:S90::EmptyBoltClosed};
    MechanicalCueTimes.Reset();MechanicalCueSounds.Reset();MechanicalCueGains.Reset();NextMechanicalCue=0;
    auto AddS90=[this](float At,const TCHAR* Key,float Gain)
    {
        MechanicalCueTimes.Add(At);
        MechanicalCueSounds.Add(GetCachedMechanicalSound(S90::SoundPath(Key)));
        MechanicalCueGains.Add(Gain);
    };
    static const TCHAR* LoopKeys[5]={
        TEXT("reload_loop_01"),TEXT("reload_loop_02"),TEXT("reload_loop_03"),TEXT("reload_loop_04"),TEXT("reload_loop_05")
    };
    if(bReloadCycleOnly)
    {
        AddS90(S90::CycleBoltReleaseCue,TEXT("bolt_release"),1.04f);
    }
    else if(bPendingEmptyReload)
    {
        // John Wick MatchSaverZ chamber-first -> crisp bolt-release slap -> bottom violin tube!
        AddS90(0.033f,TEXT("empty_rotate"),0.92f);
        if(Super90ReloadCount>0)
        {
            AddS90(S90::EmptyInsert-0.067f,TEXT("empty_loadshell"),1.00f);
            AddS90(S90::EmptyBoltCue,TEXT("bolt_release"),1.06f);
        }
        if(Super90ReloadCount>=2)
        {
            AddS90(S90::EmptyChamberFrames+0.033f,TEXT("empty_start_rotate"),0.88f);
            AddS90(S90::EmptySecondInsert-0.050f,TEXT("empty_start_load"),0.98f);
        }
        for(int32 I=2;I<Super90ReloadCount;++I)
            AddS90(S90::ShellContact(I,true)-0.050f,LoopKeys[(I-2)%5],0.98f);
        AddS90(Super90ReloadTail+0.033f,TEXT("reload_end"),0.92f);
    }
    else
    {
        AddS90(0.033f,TEXT("reload_start_rotate"),0.90f);
        if(Super90ReloadCount>0)AddS90(S90::TacInsert-0.050f,TEXT("reload_start_load"),0.98f);
        for(int32 I=1;I<Super90ReloadCount;++I)
            AddS90(S90::ShellContact(I,false)-0.050f,LoopKeys[(I-1)%5],0.98f);
        AddS90(Super90ReloadTail+0.033f,TEXT("reload_end"),0.92f);
    }
    const float SourceTime=bReloadCycleOnly?Super90ReloadSourceTime(WeaponStateElapsed):WeaponStateElapsed*Super90ReloadRate;
    while(NextMechanicalCue<MechanicalCueTimes.Num()&&MechanicalCueTimes[NextMechanicalCue]<SourceTime)
        ++NextMechanicalCue;
}

void AFPSGAMECharacter::ReconcileSuper90Reload(const FSuper90NetAmmoState& Receipt)
{
    if(!IsTubeShotgunWeapon()||!IsReloading()||ActiveInventoryWeapon!=Receipt.ReloadWeapon)return;
    // Once accepted, the server's stop boundary wins over the earlier local
    // prediction. Re-running that prediction would shorten the plan again.
    if(Receipt.ReloadStopRequested)bSuper90CancelReload=false;
    if(Super90ReloadCount==Receipt.ReloadCount&&bPendingEmptyReload==Receipt.ReloadEmpty
        &&bSuper90SpeedReload==Receipt.ReloadLoader&&bReloadCycleOnly==Receipt.ReloadCycleOnly
        &&FMath::IsNearlyEqual(Super90ReloadRate,Receipt.ReloadRate))return;

    using namespace Super90WeaponAssets;
    UAnimSequence* Clip=Receipt.ReloadEmpty?ReloadEmptyAnimation.Get():ReloadAnimation.Get();
    if(Receipt.ReloadLoader||Receipt.ReloadCycleOnly)
    {
        const auto& Clips=Receipt.ReloadEmpty?Super90LoaderEmpty:Super90LoaderNormal;
        const int32 Index=FMath::Min(Receipt.ReloadCount,Super90SpeedloaderAssets::Capacity);
        Clip=Clips.IsValidIndex(Index)?Clips[Index].Get():nullptr;
    }
    if(!Clip)return;
    const bool bM870=IsM870Weapon();
    const float FeedTime=WeaponStateElapsed*Super90ReloadRate;
    Super90ReloadCount=Receipt.ReloadCount;
    Super90ReloadCommitted=FMath::Min(Super90ReloadCommitted,Super90ReloadCount);
    bPendingEmptyReload=Receipt.ReloadEmpty;bSuper90SpeedReload=Receipt.ReloadLoader;
    bReloadCycleOnly=Receipt.ReloadCycleOnly;
    const float TailStart=bM870?M870MW19Assets::TailBegin:Super90MW22Assets::TailBeginFor(bPendingEmptyReload);
    Super90ReloadRate=Receipt.ReloadRate;Super90SingleLength=Clip->GetPlayLength();
    Super90ReloadTail=bSuper90SpeedReload
        ?Super90SpeedloaderAssets::FirstContact(Super90ReloadCount,bM870)
        :(bM870?M870MW19Assets::TailForCount(Super90ReloadCount):Super90MW22Assets::TailForCount(Super90ReloadCount,bPendingEmptyReload));
    WeaponState=bPendingEmptyReload?EAKMWeaponState::ReloadingEmpty:EAKMWeaponState::Reloading;
    WeaponStateElapsed=FeedTime/Super90ReloadRate;
    WeaponActionStartedAt=GetWorld()->GetTimeSeconds()-WeaponStateElapsed;
    WeaponStateDuration=(Super90ReloadTail+Super90SingleLength-TailStart)/Super90ReloadRate;
    if(bSuper90SpeedReload||bReloadCycleOnly)WeaponStateDuration=Super90SingleLength/Super90ReloadRate;
    PlayWeaponAnimation(Clip,false,Super90ReloadRate);
    ActionElapsed=WeaponStateElapsed;ActionDuration=WeaponStateDuration;
    SetSuper90ReloadCues();UpdateSuper90SpeedloaderVisual();
}

float AFPSGAMECharacter::Super90ReloadSourceTime(float RuntimeTime) const
{
    const float Time=FMath::Max(0.f,RuntimeTime)*Super90ReloadRate;
    const bool bM870=IsM870Weapon();
    if(bSuper90SpeedReload && Super90ReloadCount>0)
        return FMath::Min(Super90SpeedloaderAssets::PaceToSourceTime(Time),Super90SingleLength);
    if(bSuper90SpeedReload||bReloadCycleOnly)
        return FMath::Min(Time,Super90SingleLength);
    // Skip unused feed loops only once, after the last shell.
    return bM870
        ?M870MW19Assets::FeedClipTime(Time,Super90ReloadTail,Super90SingleLength)
        :Super90MW22Assets::FeedClipTime(Time,Super90ReloadTail,Super90SingleLength,bPendingEmptyReload);
}

bool AFPSGAMECharacter::AdvanceSuper90Reload()
{
    auto* Profile=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if(!Profile||!ActiveActionAnimation){InterruptReload();return false;}
    const bool bM870=IsM870Weapon();
    const float TailStart=bM870?M870MW19Assets::TailBegin:Super90MW22Assets::TailBeginFor(bPendingEmptyReload);
    auto CalcTail=[bM870,bEmpty=bPendingEmptyReload](int32 C){
        return bM870?M870MW19Assets::TailForCount(C):Super90MW22Assets::TailForCount(C,bEmpty);
    };
    auto ShellAt=[bM870,bEmpty=bPendingEmptyReload](int32 Idx){
        return bM870?(M870MW19Assets::Insert+Idx*M870MW19Assets::LoopStep):Super90MW22Assets::ShellContact(Idx,bEmpty);
    };
    // Contacts use the uncut clock. Jumping to the animation tail must never
    // commit shells whose source frames were skipped.
    const float FeedTime=WeaponStateElapsed*Super90ReloadRate;
    const bool NetworkOwner=GetNetMode()==NM_Client;
    if(NetworkOwner&&bSuper90CancelReload)
        if(auto* PS=GetPlayerState<AColdSteelPlayerState>())PS->CancelSuper90Reload(true);
    if(bSuper90SpeedReload)
    {
        using namespace Super90SpeedloaderAssets;
        const float LoaderSourceTime=Super90ReloadSourceTime(WeaponStateElapsed);
        // A casing paused by an interrupted pump (or retained from fire_last) leaves at pump ejection.
        if(bM870&&bPendingEmptyReload
            &&LoaderSourceTime+1.e-6f>=(Super90ReloadCount>0?M870MW19Assets::LoaderEmptyEject:M870MW19Assets::CycleEject)
            &&M870PendingCasingWeapons.Remove(ActiveInventoryWeapon)>0&&WeaponFX)
            WeaponFX->EjectPumpCasing();
        if(NetworkOwner)
        {
            if(Super90ReloadCount>0&&LoaderSourceTime+1.e-6f>=LastContact(Super90ReloadCount,bM870))
            {Super90ReloadCommitted=Super90ReloadCount;bReloadAmmoCommitted=true;PendingAmmoType.Reset();PendingAmmoWeapon.Reset();}
            UpdateSuper90SpeedloaderVisual();return true;
        }
        if(!bReloadAmmoCommitted && Super90ReloadCount>0 && LoaderSourceTime+1.e-6f>=LastContact(Super90ReloadCount,bM870))
        {
            int32 Loaded=0;
            if(!PendingAmmoType.IsEmpty())
            {
                if(Profile->CommitAmmoSwitch(PendingAmmoWeapon,PendingAmmoType,MagazineCapacity,1,Super90ReloadCount))
                {
                    if(const auto* Gun=Profile->FindItem(ActiveInventoryWeapon))Loaded=Gun->Magazine;
                    PendingAmmoType.Reset();PendingAmmoWeapon.Reset();
                }
            }
            else Loaded=Profile->ConsumeAmmo(Super90ReloadCount,true,false,bPendingEmptyReload?1:0);
            if(Loaded<=0){InterruptReload();return false;}
            Super90ReloadCommitted=Loaded;bReloadAmmoCommitted=true;
        }
        if(bPendingEmptyReload && LoaderSourceTime+1.e-6f>=Release(Super90ReloadCount,bM870) && NeedsReloadCycle())
            if(!Profile->CompleteWeaponReloadCycle(ActiveInventoryWeapon)){InterruptReload();return false;}
        UpdateSuper90SpeedloaderVisual();return true;
    }
    if(bSuper90CancelReload && Super90ReloadCount>0)
    {
        const int32 StopAfter=FMath::Clamp(Super90ReloadCommitted+
            (FeedTime>CalcTail(Super90ReloadCommitted)+1.e-6f?1:0),1,Super90ReloadCount);
        if(StopAfter<Super90ReloadCount)
        {
            Super90ReloadCount=StopAfter;
            Super90ReloadTail=CalcTail(StopAfter);
            WeaponStateDuration=ActionDuration=(Super90ReloadTail+Super90SingleLength-TailStart)/Super90ReloadRate;
            SetSuper90ReloadCues();
        }
    }
    while(Super90ReloadCommitted<Super90ReloadCount && FeedTime+1.e-6f>=ShellAt(Super90ReloadCommitted))
    {
        const bool Final=Super90ReloadCommitted+1==Super90ReloadCount;
        const bool Switching=!PendingAmmoType.IsEmpty();
        if(NetworkOwner)
        {
            ++Super90ReloadCommitted;bReloadAmmoCommitted=true;
            PendingAmmoType.Reset();PendingAmmoWeapon.Reset();continue;
        }
        // On Super90 MW22 MatchSaverZ empty reload, shell #1 chambers into the open port (NeedsCycle=1)
        // and the bolt slaps closed at EmptyBoltClosed (1.100s) BEFORE shells #2..#7 enter the bottom tube;
        // subsequent shells pass NeedsCycle=0 so they never re-arm NeedsCycle after the bolt closed!
        const int32 ShellNeedsCycle=(bPendingEmptyReload && (bM870 || Super90ReloadCommitted==0)) ? 1 : 0;
        const bool Loaded=Switching
            ?Profile->CommitAmmoSwitch(PendingAmmoWeapon,PendingAmmoType,MagazineCapacity,ShellNeedsCycle,1,Final)
            :Profile->ConsumeAmmo(1,Final,true,ShellNeedsCycle)==1;
        if(!Loaded){InterruptReload();return false;}
        if(Switching){PendingAmmoType.Reset();PendingAmmoWeapon.Reset();}
        ++Super90ReloadCommitted;bReloadAmmoCommitted=true;
    }
    const float Ready=bM870
        ?(bReloadCycleOnly?M870MW19Assets::CycleClosed:M870MW19Assets::ReloadClosed)
        :(bReloadCycleOnly?Super90MW22Assets::CycleClosed:Super90MW22Assets::EmptyBoltClosed);
    const float ReadyClock=(!bM870 && !bReloadCycleOnly) ? FeedTime : Super90ReloadSourceTime(WeaponStateElapsed);
    const float PumpEjectAt=bReloadCycleOnly?M870MW19Assets::CycleEject:M870MW19Assets::ReloadEject;
    if(bM870&&bPendingEmptyReload&&Super90ReloadSourceTime(WeaponStateElapsed)+1.e-6f>=PumpEjectAt
        &&M870PendingCasingWeapons.Remove(ActiveInventoryWeapon)>0&&WeaponFX)
        WeaponFX->EjectPumpCasing();
    if(!NetworkOwner&&bPendingEmptyReload && ReadyClock+1.e-6f>=Ready && NeedsReloadCycle())
        if(!Profile->CompleteWeaponReloadCycle(ActiveInventoryWeapon)){InterruptReload();return false;}
    UpdateSuper90SpeedloaderVisual();
    return true;
}

void AFPSGAMECharacter::FinishSuper90Reload()
{
    RecoilPatternIndex=0;bPendingEmptyReload=false;
    FinishWeaponAction();
}
