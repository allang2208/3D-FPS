#pragma once

#include "CoreMinimal.h"

// The native selector is persisted on the item. Marker is a temporary extra
// position and never writes a different ammunition type into the item.
struct FPistolFireModes
{
    enum class EMode : uint8 { Semi, Auto, Scatter, Cannon, Marker };
    EMode Modes[3]={EMode::Semi,EMode::Semi,EMode::Semi};
    int32 Count=0;
    int32 Selected=0;
    bool bLauncher=false;
    bool bPending=false;
    bool bScatterTrigger=false;
    bool bAutomatic=false;

    FPistolFireModes()=default;
    FPistolFireModes(bool Ferro,bool Single,bool Selectable,bool Automatic,bool Launcher,bool Armed,bool Pending)
        : bLauncher(Launcher),bPending(Pending),bScatterTrigger(Ferro && Selectable),bAutomatic(Automatic)
    {
        if(Ferro)
        {
            Modes[Count++]=EMode::Scatter;
            Modes[Count++]=EMode::Cannon;
            Selected=Single?1:0;
        }
        else if(Selectable)
        {
            Modes[Count++]=EMode::Semi;
            Modes[Count++]=EMode::Auto;
            Selected=Automatic?1:0;
        }
        else Modes[Count++]=Automatic?EMode::Auto:EMode::Semi;
        if(Launcher)
        {
            if(Armed)Selected=Count;
            Modes[Count++]=EMode::Marker;
        }
    }
    int32 NextIndex() const {return Count>1?(Selected+1)%Count:Selected;}
    EMode Current() const {return Modes[Selected];}
    EMode Next() const {return Modes[NextIndex()];}
    bool Marking() const {return Current()==EMode::Marker;}
    static const TCHAR* Label(EMode M)
    {
        switch(M)
        {
            case EMode::Scatter:return TEXT("霰弹");
            case EMode::Cannon:return TEXT("手炮");
            case EMode::Marker:return TEXT("标记弹");
            case EMode::Auto:return TEXT("全自动");
            default:return TEXT("半自动");
        }
    }
    FString CurrentLabel() const
    {
        if(Current()==EMode::Scatter && bScatterTrigger)
            return bAutomatic?TEXT("霰弹·自动"):TEXT("霰弹·半自动");
        return Label(Current());
    }
};
