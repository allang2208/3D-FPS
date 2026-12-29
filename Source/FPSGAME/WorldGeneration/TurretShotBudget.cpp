#include "TurretShotBudget.h"
#include "../Weapons/WeaponFXPrivate.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#if WITH_EDITOR
#include "../Development/TurretFlightTrace.h"
#endif

bool UTurretShotBudget::SendCue(double Now,uint32 Phase,bool bPriority)
{
    // Always-relevant towers share one outgoing stream. Sample *pairs* before
    // replication, not individual RPCs after a connection is saturated.
    const double Elapsed=Now-SendWindow;
    if(SendWindow<0. || Elapsed>=.25 || Elapsed<0.)
    {
        SendStride=Elapsed>=.25 && Elapsed<.6 ?
            FMath::Clamp(FMath::CeilToInt(double(Requests)/(Elapsed*400.)),1,16):1;
        Requests=0;
        SendWindow=Now;
    }
    ++Requests;
    return bPriority || Phase%uint32(SendStride)==0;
}

bool UTurretShotBudget::TakeSlot(bool bSpecial)
{
    if(!HasRoom(bSpecial))return false;
    ++Live;
    return true;
}

void UTurretShotBudget::ReturnSlot()
{
    Live=FMath::Max(0,Live-1);
}

uint8 UTurretShotBudget::Plan(const FVector& Muzzle,const FVector& Direction,float RangeCM,uint32 Phase,bool bSpecial)
{
    UWorld* World=GetWorld();
    if(!World||World->GetNetMode()==NM_DedicatedServer||IsRunningDedicatedServer())return 0;
    if(Frame!=GFrameCounter)
    {
        Frame=GFrameCounter;
        Starts=Flashes=Smokes=0;
        Forward=FVector::ZeroVector;
        const double Now=World->GetTimeSeconds();
        const float Elapsed=LastTime<0.?0.f:float(FMath::Max(0.,Now-LastTime));
        // One complete start burst must fit alongside existing pulses. At the
        // default 60 ms fade this keeps 300/s. Long custom fades reduce the
        // sustained admission rate *before* opening or promising a path.
        const float Fade=.60f*FMath::Clamp(WeaponFXRuntime::TracerLingerSeconds.GetValueOnGameThread(),0.f,2.f);
        const float Rate=FMath::Min(300.f,float(NormalLimit-24)/(.12f+Fade));
        Tokens=FMath::Min(24.f,Tokens+Elapsed*Rate);
        // A synchronized row of towers can otherwise monopolize the first slots
        // in the same actor order on every burst. Rotate sampling under pressure.
        RecentPeak=FMath::Max(Elapsed<=.25f?float(Demand):0.f,RecentPeak*FMath::Exp(-Elapsed*1.5f));
        ++Turn;
        Demand=0;
        LastTime=Now;
        for(auto It=World->GetPlayerControllerIterator();It;++It)
        {
            const APlayerController* PC=It->Get();
            if(!PC||!PC->IsLocalController()||!PC->PlayerCameraManager)continue;
            Eye=PC->PlayerCameraManager->GetCameraLocation();
            Forward=PC->PlayerCameraManager->GetCameraRotation().Vector();
            break;
        }
    }
    if(Forward.IsNearlyZero())return 0;
    const FVector End=Muzzle+Direction*RangeCM;
    const double MuzzleSq=FVector::DistSquared(Eye,Muzzle);
    // Retain incoming and crossing fire, including shots from behind the camera.
    const double NearSq=FVector::DistSquared(Eye,FMath::ClosestPointOnSegment(Eye,Muzzle,End));
    if(NearSq>FMath::Square(20000.)||(NearSq>FMath::Square(1500.)
        && FVector::DotProduct(Muzzle-Eye,Forward)<0. && FVector::DotProduct(End-Eye,Forward)<0.))return 0;
    ++Demand;
    const bool bNear=NearSq<FMath::Square(4500.);
    const uint32 Rotation=uint32(FMath::Clamp(FMath::CeilToInt(RecentPeak/20.f),1,16));
    const uint32 DistanceStride=bNear?1u:(NearSq<FMath::Square(9500.)?2u:4u);
    // At distance the network may already have sampled every second/fourth
    // shot. Shift the phase every eight shots so no tower stays on the wrong parity.
    const uint32 SamplePhase=Phase+Phase/8u;
    // Rotate by arrival order, independently of the phase used for network
    // sampling. Reusing the same modulo here can starve the last row forever.
    const bool bSample=bSpecial || (Rotation>DistanceStride
        ? (uint32(Demand)+Turn)%Rotation==0 : SamplePhase%DistanceStride==0);
    uint8 Mask=0;
    // Keep four starts, four tokens and sixteen live slots available for beams and convergence.
    if(bSample && Live<(bSpecial?MaxLive:NormalLimit) && Starts<(bSpecial?24:bNear?20:12)
        && Tokens>=(bSpecial?1.f:bNear?5.f:9.f))
    {
        ++Starts;
        Tokens-=1.f;
        Mask|=Path;
    }
    const uint32 FlashStride=uint32(FMath::Clamp(FMath::CeilToInt(RecentPeak/12.f),1,32));
    const bool bSampleFlash=FlashStride>1 ? (uint32(Demand)+Turn)%FlashStride==0
        : MuzzleSq<FMath::Square(4500.) || SamplePhase%2u==0;
    if(MuzzleSq<FMath::Square(8500.) && Flashes<12 && bSampleFlash)
    {
        ++Flashes;
        Mask|=Flash;
        if(MuzzleSq<FMath::Square(4000.) && Smokes<4 && SamplePhase%2u==0)
        {
            ++Smokes;
            Mask|=Smoke;
        }
    }
#if WITH_EDITOR
    if(TurretFlightTrace::Active)
    {
        if(TurretFlightTrace::Probe==1)Mask&=~Path;
        if(TurretFlightTrace::Probe==2)Mask&=Path;
        if(TurretFlightTrace::Probe==3)Mask=0;
    }
#endif
    return Mask;
}
