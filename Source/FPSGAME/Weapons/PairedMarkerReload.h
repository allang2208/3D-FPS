#pragma once
#include "CoreMinimal.h"

// Real seconds on the carrier, animation and authority clocks. Zero denotes
// a non-pair (manual feed, lone pistol or an occupied support arm).
namespace PairedMarkerReload
{
    enum EStyle : uint8 { None, G18, Nightjar, Viper, Eagle, DW715, RSh12 };

    inline uint8 Style(const FString& Definition)
    {
        if(Definition==TEXT("ue_g18"))return G18;
        if(Definition==TEXT("ue_m1911"))return Nightjar;
        if(Definition==TEXT("ue_pit_viper2011"))return Viper;
        if(Definition==TEXT("ue_desert_eagle"))return Eagle;
        if(Definition==TEXT("ue_dan_wesson715"))return DW715;
        if(Definition==TEXT("ue_rsh12"))return RSh12;
        return None;
    }

    struct FTiming
    {
        float Down=0.f, Raise=0.f, Ready=0.f;
        bool Active() const {return Ready>0.f;}
        float Seat() const {return FMath::Lerp(Down,Raise,.51f);}
        float Latch() const {return FMath::Lerp(Down,Raise,.79f);}
        // Keep the physical carrier stowed until the hand has left frame.
        // The cap is shut before any sampled lift can re-enter the frame.
        float Hardware(float Time) const
        {
            if(Time<=Down)return 0.f;
            if(Time<Seat())return .35f*(Time-Down)/(Seat()-Down);
            if(Time<Latch())return .35f+.08f*(Time-Seat())/(Latch()-Seat());
            return FMath::Min(.63f,.43f+.20f*(Time-Latch())/(Raise-Latch()));
        }
    };

    inline FTiming Timing(uint8 Kind,int32 Side)
    {
        // Paired clips have different return lengths (not mirror copies).
        // All six share donor contact frames, but keep their own weight and settle.
        switch(Kind)
        {
        case G18:     return Side?FTiming{.310f,.590f,1.185f}:FTiming{.300f,.580f,1.125f};
        case Nightjar:return Side?FTiming{.340f,.630f,1.275f}:FTiming{.325f,.615f,1.215f};
        case Viper:   return Side?FTiming{.315f,.590f,1.210f}:FTiming{.305f,.580f,1.150f};
        case Eagle:   return Side?FTiming{.395f,.705f,1.420f}:FTiming{.380f,.690f,1.350f};
        case DW715:   return Side?FTiming{.380f,.685f,1.605f}:FTiming{.365f,.670f,1.620f};
        case RSh12:   return Side?FTiming{.415f,.750f,1.755f}:FTiming{.405f,.740f,1.770f};
        default:      return {};
        }
    }
}
