#include "FPSGAMECharacter.h"
#include "Weapons/M249SideMagazine.h"
#include "Weapons/WeaponActionCameraComponent.h"
#include "Weapons/PistolDualWieldComponent.h"
#include "Weapons/DanWesson715WeaponAssets.h"
#include "Weapons/RSH12WeaponAssets.h"
#include "Weapons/LMG201WeaponAssets.h"
#include "Weapons/PKMLowpolyWeaponAssets.h"
#include "Weapons/Super90WeaponAssets.h"
#include "Weapons/M870WeaponAssets.h"
#include "Weapons/M24WeaponAssets.h"
#include "Weapons/WeaponBipodDeploymentComponent.h"
#include "Weapons/Super90SpeedloaderAssets.h"
#include "Skills/FPSCastingMeshComponent.h"
#include "Animation/AnimSequence.h"
#include "Engine/World.h"

namespace
{
using E=EReloadCameraContact;
void Cylinder(FWeaponReloadCameraTrack& Track,bool Empty,bool Single,int32 Count,float Close,bool RSH)
{
    using namespace DanWesson715WeaponAssets;
    const float Scale=Single?1.f:(Empty?EmptyReload/NormalReload:1.f);
    Track.Add(Open*Scale,E::CylinderOpen);
    if(Empty||(!Single)||RSH)
        Track.Add(Single?(RSH?(Empty?Eject:Open+.06f):EmptyCaseClear):Eject*Scale,E::Eject);
    if(Single)
    {
        for(int32 I=0;I<Count;++I)Track.Add(SingleSeatTime(I,Empty),E::Round);
    }
    else
    {
        Track.Add(Insert*Scale,E::Insert);Track.Add(Seat*Scale,E::Seat);
    }
    Track.Add(Close,E::CylinderClose);
}
void Magazine(FWeaponReloadCameraTrack& Track,TConstArrayView<float> Cues,bool Empty,
    EReloadCameraContact ReleaseKind=E::Release)
{
    if(Cues.Num()<3)return;
    Track.Add(Cues[0],E::MagazineOut);Track.Add(Cues[1],E::Insert);Track.Add(Cues[2],E::Seat);
    if(Empty&&Cues.Num()>3)
    {
        if(Cues.Num()>4)Track.Add(Cues[3],E::Pull);
        Track.Add(Cues.Last(),ReleaseKind);
    }
}
}

void AFPSGAMECharacter::BuildReloadCameraTracks(FWeaponReloadCameraTracks& Tracks) const
{
    Tracks.Reset();
    if(!IsLocallyControlled()||bGunsmithInspection||IsTraversing())return;
    if(bInventoryWeaponReady&&IsM24Weapon()&&!IsReloading()
        &&IsRevolverFireActionPlaying()&&!IsCastBlockingLeftHandAction())
    {
        // Use the same absolute source clock as the M24's bolt and audio.
        // This only feeds the existing additive camera layer; viewmodel roots stay fixed.
        auto& Track=Tracks.AddDefaulted_GetRef();
        Track.Time=ActionStartPosition+float(GetWorld()->GetTimeSeconds()-LastShotWorldTime)*ActionPlayRate;
        Track.End=ActiveActionAnimation->GetPlayLength();
        if(BipodDeployment)Track.FamilyScale=FMath::Lerp(1.f,.40f,BipodDeployment->BoltStabilizeWeight());
        Track.Add(M24WeaponAssets::BoltLift,E::BoltLift);
        Track.Add(M24WeaponAssets::BoltPull,E::BoltPull);
        Track.Add(M24WeaponAssets::BoltPush,E::BoltPush);
        Track.Add(M24WeaponAssets::BoltClosed,E::BoltLock);
    }
    if(bInventoryWeaponReady&&IsReloading()&&ActiveActionAnimation&&!HasOffhandPistol()
        && !UsesMW19RifleMotion()
        && !(ActiveInventoryWeaponDefinition==TEXT("ue_m4a1")||ActiveInventoryWeaponDefinition==TEXT("ue_hk416")))
    {
        auto& Track=Tracks.AddDefaulted_GetRef();
        Track.Time=ReloadSourceTime(WeaponStateElapsed);Track.End=ReloadSourceTime(WeaponStateDuration);
        Track.Begin=bReloadCycleOnly?ReloadSourceTime(ReloadResumeElapsed):0.f;
        Track.FamilyScale=IsPistolWeapon()?WeaponReloadCamera::PistolScale:
            (IsTubeShotgunWeapon()||bUseASH12||IsRSH12Weapon()||PKMLowpolyWeaponAssets::SharesFeedMotion(AKMViewmodel)||LMG201WeaponAssets::Matches(AKMViewmodel))
                ?WeaponReloadCamera::HeavyScale:WeaponReloadCamera::RifleScale;
        if(IsRSH12Weapon())Track.FamilyScale=WeaponReloadCamera::RifleScale;
        if(BipodDeployment&&BipodDeployment->MountedReloadWeight()>UE_SMALL_NUMBER)
            Track.FamilyScale*=FMath::Lerp(1.f,.52f,BipodDeployment->MountedReloadWeight());
        if(M249WeaponAssets::Matches(AKMViewmodel))
        {
            // RC1 preparation and settling, retaining its shared output limits.
            Track.FollowScale=2.1f;Track.ContactScale=1.2f;
        }
        if(HasM249SideMagazine())
        {
            const bool Extended=MagazineAttachmentId==TEXT("m249_side_mag_45");
            Track.FollowScale=Extended?1.95f:1.8f;Track.ContactScale=Extended?1.2f:1.15f;
            Track.Add(M249SideMagazine::Out,E::MagazineOut);
            Track.Add(M249SideMagazine::Insert,E::Insert);Track.Add(M249SideMagazine::Seat,E::Seat);
            if(bPendingEmptyReload)
            {
                Track.Add(M249SideMagazine::ChargePull,E::Pull);Track.Add(M249SideMagazine::ChargeRear,E::BoltLock);
                Track.Add(M249SideMagazine::ChargePush,E::BoltPush);Track.Add(M249SideMagazine::ChargeClosed,E::Release);
            }
        }
        else if(IsM24Weapon())
        {
            Track.Add(M24WeaponAssets::MagazineOut,E::MagazineOut);
            Track.Add(M24WeaponAssets::MagazineInsert,E::Insert);
            Track.Add(M24WeaponAssets::MagazineSeat,E::Seat);
            if(bPendingEmptyReload)
            {
                Track.Add(M24WeaponAssets::ChargeLift,E::BoltLift);
                Track.Add(M24WeaponAssets::ChargePull,E::BoltPull);
                Track.Add(M24WeaponAssets::ChargePush,E::BoltPush);
                Track.Add(M24WeaponAssets::ChargeRelease,E::BoltLock);
            }
        }
        else if(IsTubeShotgunWeapon())
        {
            using namespace Super90WeaponAssets;
            if(bSuper90SpeedReload)
            {
                if(Super90ReloadCount>0)
                {
                    Track.Add(Super90SpeedloaderAssets::Dock,E::Insert);
                    // One continuous tube stroke: do not stack seven cartridge pulses.
                    Track.Add(Super90SpeedloaderAssets::LastContact(Super90ReloadCount),E::Seat);
                }
                if(bPendingEmptyReload)Track.Add(Super90SpeedloaderAssets::Release(Super90ReloadCount,IsM870Weapon()),E::Release);
            }
            else
            {
                // Shell loops are timed before the unused source loops are skipped.
                // The closure contact is translated onto this continuous feed clock.
                Track.Time=WeaponStateElapsed*Super90ReloadRate;
                Track.End=WeaponStateDuration*Super90ReloadRate;Track.Begin=0.f;
                for(int32 I=0;I<Super90ReloadCount;++I)Track.Add(Insert+I*LoopStep,E::Round);
                if(bPendingEmptyReload)Track.Add(IsM870Weapon()
                    ?(bReloadCycleOnly?M870WeaponAssets::PumpClosed:Super90ReloadTail+M870WeaponAssets::ReloadClosed-TailBegin)
                    :(bReloadCycleOnly?CycleBoltReady:Super90ReloadTail+BoltRelease-TailBegin),E::Release);
            }
        }
        else if(bUseDanWesson715)
        {
            // Single RSH uses the shared 715 mechanism. Only the dual RSH has
            // its separate authored early case-drop contact below.
            Cylinder(Track,bPendingEmptyReload,bRevolverSingleReload,RevolverReloadCount,ReloadStages.Ready,false);
        }
        else if(HasLMG201ClothBox()||PKMLowpolyWeaponAssets::SharesFeedMotion(AKMViewmodel))
        {
            const auto& C=MechanicalCueTimes;
            const bool Cloth=HasLMG201ClothBox();
            const int32 Box=Cloth||bPendingEmptyReload?1:2;
            if(C.Num()>Box+3)
            {
                Track.Add(C[0],E::CoverOpen);
                if(!bPendingEmptyReload)Track.Add(Cloth?LMG201WeaponAssets::ClothTrayPull:C[1],E::Belt);
                Track.Add(C[Box],E::MagazineOut);Track.Add(C[Box+1],E::Seat);
                Track.Add(C[Box+2],E::Belt);Track.Add(C[Box+3],E::CoverClose);
                if(!Cloth&&bPendingEmptyReload&&C.Num()>=9)
                {Track.Add(C[6],E::Pull);Track.Add(C[8],E::Release);}
            }
        }
        else
        {
            TArray<float,TInlineAllocator<12>> Contacts;
            for(const float Cue:MechanicalCueTimes)
                Contacts.Add((bUsingM4Infima||UsesMW19RifleMotion())?Cue:ReloadSourceTime(Cue));
            const bool bM4OrHK416=ActiveInventoryWeaponDefinition==TEXT("ue_m4a1")
                ||ActiveInventoryWeaponDefinition==TEXT("ue_hk416");
            Magazine(Track,Contacts,bPendingEmptyReload,bM4OrHK416?E::BoltSlap:E::Release);
        }
    }
    if(!HasOffhandPistol()||!DualPistols)return;
    for(int32 Side=IsDualWieldingPistols()?0:1;Side<2;++Side)
    {
        const auto& H=DualPistols->Hand(Side);if(!H.Reloading||!H.Action)continue;
        auto& Track=Tracks.AddDefaulted_GetRef();Track.Hand=Side;
        // The hand controller advances after UpdateCamera. Sample its absolute
        // action clock now rather than introducing one frame of camera latency.
        const float ActionTime=DualPistols->SampleActionTime(Side);
        Track.Time=ActionTime/FMath::Max(.001f,H.Action->GetPlayLength())*H.SourceLength;
        Track.End=H.SourceLength;
        const bool Empty=H.ReloadStart==0||H.ReloadSpeedloader;
        const bool RSH=H.Item.Definition==RSH12WeaponAssets::Definition;
        Track.FamilyScale=RSH?WeaponReloadCamera::RifleScale:WeaponReloadCamera::PistolScale;
        Track.Begin=H.ReloadCameraBegin;
        if(H.Revolver)
        {
            const auto Stages=WeaponReloadStages::ForWeapon(H.Item.Definition,Empty,false,!H.ReloadSpeedloader,H.ReloadCount);
            Cylinder(Track,Empty,!H.ReloadSpeedloader,H.ReloadCount,Stages.Ready,RSH);
        }
        else
        {
            // The actual dual-pistol source table used by AdvanceReload.
            const float Contacts[]={.3167f,1.05f,1.0667f,1.6f};
            Magazine(Track,Contacts,Empty);
        }
    }
}
