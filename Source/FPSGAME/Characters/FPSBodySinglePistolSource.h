#pragma once
#include "FPSBodyPistolMotion.h"
#include "FPSBodyPistolMagazineTiming.h"
#include "../Weapons/DanWesson715WeaponAssets.h"

namespace FPSBodySinglePistolSource
{
inline bool Eligible(const FFPSBodyState& State)
{
    if(!(FPSBodyPistolMotion::IsRightSingle(State)||FPSBodyPistolMotion::HasRightSupport(State))||
        State.Motion!=EFPSBodyMotion::Ground||State.ConsumeHands)return false;
    return State.Action==EFPSBodyAction::None||State.Action==EFPSBodyAction::Equip||
        State.Action==EFPSBodyAction::Reload||State.Action==EFPSBodyAction::ReloadEmpty;
}
inline int32 Primary(const FFPSBodyState& State){return FPSBodyPistolMotion::HasRightSupport(State)?1:0;}
struct FReloadSample {FString Phase;float Fraction=0.f;bool Active=false;};
inline FReloadSample Reload(const FFPSBodyState& State)
{
    const bool Left=Primary(State)==1;
    const auto& Hand=Left?State.LeftHand:State.RightHand;
    FReloadSample Result;
    Result.Active=Left?Hand.bReloading:FPSBodyPistolMotion::IsSingleReload(State);
    if(!Result.Active)return Result;
    const float P=FMath::Clamp(Left?Hand.Progress:State.ActionProgress,0.f,1.f);
    float Begin=.18f,End=.60f;
    if(Hand.bRevolver&&!Hand.bSpeedloaderReload&&Hand.ReloadCount>0&&Hand.ReloadSourceLength>0.f)
    {
        using namespace DanWesson715WeaponAssets;
        const float Time=P*Hand.ReloadSourceLength;
        const bool bEmpty=Hand.ReloadStart==0;
        if(!State.bDual)
        {
            const float Start=SingleCODLoopBegin(bEmpty);
            const float Finish=SingleCODLoopEnd(Hand.ReloadCount,bEmpty);
            if(Time<Start){Result.Phase=TEXT("Reload.Init");Result.Fraction=Time/FMath::Max(Start,.01f);}
            else if(Time<Finish)
            {
                Result.Phase=TEXT("Reload.Loop");
                int32 RoundIdx=0;
                while(RoundIdx+1<Hand.ReloadCount && Time>=SingleCODRoundStart(Hand.ReloadCount,RoundIdx+1,bEmpty))++RoundIdx;
                const float RStart=SingleCODRoundStart(Hand.ReloadCount,RoundIdx,bEmpty);
                const float RDur=FMath::Max(.01f,SingleCODRoundDuration(Hand.ReloadCount,RoundIdx));
                Result.Fraction=(Time-RStart)/RDur;
            }
            else {Result.Phase=TEXT("Reload.End");Result.Fraction=(Time-Finish)/FMath::Max(.01f,Hand.ReloadSourceLength-Finish);}
        }
        else
        {
            const float Start=SingleLoopBegin(bEmpty);
            const float Finish=Start+SingleStep*Hand.ReloadCount;
            if(Time<Start){Result.Phase=TEXT("Reload.Init");Result.Fraction=Time/FMath::Max(Start,.01f);}
            else if(Time<Finish){Result.Phase=TEXT("Reload.Loop");Result.Fraction=FMath::Fmod(Time-Start,SingleStep)/SingleStep;}
            else {Result.Phase=TEXT("Reload.End");Result.Fraction=(Time-Finish)/FMath::Max(.01f,Hand.ReloadSourceLength-Finish);}
        }
    }
    else
    {
        if(Hand.bRevolver){Begin=.30f;End=.68f;}
        else if(Hand.ReloadSourceLength>0.f)
        {
            // The independent controller clears the global reload action. Its own
            // start count remains stable through the server's magazine receipt.
            const bool Empty=Left ? Hand.ReloadStart==0 : State.Action==EFPSBodyAction::ReloadEmpty;
            const auto Contacts = State.Weapon==TEXT("ue_g18")
                ? FPSBodyPistolMagazineTiming::X13(Empty,Hand.ReloadSourceLength)
                : FPSBodyPistolMagazineTiming::ForPose(!Left && State.Weapon==TEXT("ue_desert_eagle"),
                    Empty,!State.bDual && (State.Weapon==TEXT("ue_m1911") || State.Weapon==TEXT("ue_pit_viper2011")) && Hand.ReloadSourceLength>2.3f);
            Begin=Contacts.AppearTime/Hand.ReloadSourceLength;
            End=Contacts.SeatTime/Hand.ReloadSourceLength;
        }
        if(P<Begin){Result.Phase=TEXT("Reload.Init");Result.Fraction=P/Begin;}
        else if(P<End){Result.Phase=TEXT("Reload.Loop");Result.Fraction=(P-Begin)/(End-Begin);}
        else {Result.Phase=TEXT("Reload.End");Result.Fraction=(P-End)/(1.f-End);}
    }
    Result.Fraction=FMath::Clamp(Result.Fraction,0.f,1.f);
    return Result;
}
}
