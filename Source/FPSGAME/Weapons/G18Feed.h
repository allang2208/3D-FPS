#pragma once
#include "CoreMinimal.h"
#include "PairedMarkerReload.h"

class UAnimSequence;
class UMaterialInstanceDynamic;
class UStaticMeshComponent;
class UMeshComponent;

namespace G18Feed
{
    // This family is a pair of independently fitted gesture curves, not a
    // skeleton override. The native rig always supplies bone lengths and scales.
    inline FString Profile(const FString& D,bool Pulse,const FString& Grip)
    {
        const TCHAR* Family=D==TEXT("ue_g18")?(Pulse?TEXT("Pulse"):TEXT("G18")):
            D==TEXT("ue_m1911")?TEXT("N9"):D==TEXT("ue_pit_viper2011")?TEXT("Viper"):
            D==TEXT("ue_desert_eagle")?TEXT("DE50"):D==TEXT("ue_dan_wesson715")?TEXT("DW715"):
            D==TEXT("ue_rsh12")?(Grip==TEXT("prism_handstop")?TEXT("RSh12Prism"):
                !Grip.IsEmpty() && Grip!=TEXT("false")?TEXT("RSh12Grip"):TEXT("RSh12")):nullptr;
        if(!Family)return {};
        const FString Key=FString(TEXT("DA_MarkerFeed_"))+Family;
        return TEXT("/Game/Weapons/G18/Pulse18_20261229/ManualFeed_R15/")+Key+TEXT(".")+Key;
    }

    inline constexpr const TCHAR* Manual=TEXT("/Game/Weapons/G18/Pulse18_20261229/SinglePort/A_P18_PortFeed_Single.A_P18_PortFeed_Single");
    inline constexpr const TCHAR* Mirror=TEXT("/Game/Weapons/G18/Pulse18_20261229/SinglePort/A_P18_PortFeed_Left.A_P18_PortFeed_Left");
    inline constexpr const TCHAR* Rim=TEXT("/Game/Weapons/G18/Pulse18_20261229/SinglePort/SM_P18_PortMount.SM_P18_PortMount");
    inline constexpr const TCHAR* Lid=TEXT("/Game/Weapons/G18/Pulse18_20261229/SinglePort/SM_P18_PortCollar.SM_P18_PortCollar");
    inline constexpr const TCHAR* Lamp=TEXT("/Game/Weapons/G18/Pulse18_20261229/SinglePort/SM_P18_PortReady.SM_P18_PortReady");
    inline constexpr const TCHAR* Carrier=TEXT("/Game/Weapons/G18/Pulse18_20261229/FrontFeed/SM_P18_Carrier.SM_P18_Carrier");
    inline constexpr const TCHAR* Round=TEXT("/Game/Weapons/G18/Pulse18_20261229/SM_P18_Tracker.SM_P18_Tracker");
    // R9 art datum used by the moving ring, automatic feeder and tracer.
    // The six X13/MW19 host rigs all use metres under WPN_root.
    inline const FVector PortCenterCM(0.,13.27,-.94);
    inline constexpr const TCHAR* MeterPath=TEXT("/Game/Weapons/G18/Pulse18_20261229/HUD/M_P18_MarkerFeed.M_P18_MarkerFeed");
    inline constexpr float Stagger=.12f;
    inline constexpr float Seat(bool Assisted){return Assisted?.35f:.758f;}
    inline constexpr float Latch(bool Assisted){return Assisted?.43f:.894f;}
    inline constexpr float Duration(bool Assisted){return Assisted?.63f:1.18f;}
    inline constexpr float RecoilSeconds=.32f;
}

struct FG18AmmoView
{
    FString State,Tracking;
    int64 Reserve=0;
    int32 Chamber=0;
    float Progress=0.f;
    FVector2f Contacts=FVector2f(-1.f,-1.f);
    bool Loading=false;
};

// One paint pass borrows the local hand's MID. Negative progress hides an
// inactive carrier. The solid ready frame is separate from cartridge seating.
struct FG18CarrierView
{
    UMaterialInstanceDynamic* Ink=nullptr;
    FVector2f Contacts=FVector2f::ZeroVector;
    float Fraction=-1.f;
    float ReadyAge=-1.f;
    float Opacity=1.f;
};

struct FG18PropSet
{
    TWeakObjectPtr<UMeshComponent> Host;
    TWeakObjectPtr<UStaticMeshComponent> Rim,Lid,Dart,Light,Carrier;
    void Hide();
    void Destroy();
};

// Owned by the gun in the equipped slot. Its lifetime is independent
// of the first-person rig and of the selected fire mode.
struct FG18MarkerSeat
{
    FString Instance;
    double ReadyAt=0.;
    bool Assisted=false;
    PairedMarkerReload::FTiming Pair;
    bool Holds(const FString& Id) const {return !Instance.IsEmpty() && Instance==Id;}
};

struct FG18Feed
{
    FString Instance;
    double Start=-1.;
    double NextWorldLookup=0.;
    float Source=-1.f;
    bool Assisted=false;
    bool Reserved=false;
    bool Seated=false;
    bool Ready=false;
    bool Remote=false;
    bool Restored=false;
    // The equipped hand owns this clip. Freeze the take and its insert contact
    // for this feed only, even if the inventory refreshes halfway through it.
    TWeakObjectPtr<UAnimSequence> PairedClip;
    PairedMarkerReload::FTiming Pair;
    float PairedContact=0.f;
    float PairedEnd=0.f;
    bool Cylinder=false;
    float SeatTime() const {return Pair.Active()?Pair.Seat():G18Feed::Seat(Assisted);}
    float LatchTime() const {return Pair.Active()?Pair.Latch():G18Feed::Latch(Assisted);}
    float Duration() const {return Pair.Active()?Pair.Ready:G18Feed::Duration(Assisted);}
    FVector2f MeterContacts() const {return FVector2f(SeatTime()/Duration(),LatchTime()/Duration());}
    float MeterProgress(double Now) const
    {
        if(Ready)return 1.f;
        if(!Reserved)return 0.f;
        return FMath::Clamp(float(Now-Start)/Duration(),0.f,.999f);
    }
    FG18PropSet First,World;
};

struct FPistolMarkerMotion
{
    FTransform Weapon,Wrist,Rest;
    FQuat Grip[19]{},Fingers[19]{};
    uint32 FingerMask=0;
};

struct FG18LoadPose
{
    TOptional<FPistolMarkerMotion> Native;
    UAnimSequence* Sequence=nullptr;
    float Time=0.f;
    float Weight=0.f;
    float RecoilTime=-1.f;
    float RecoilScale=0.f;
    bool Left=false;
    bool Dip=false;
    bool PairedReload=false;
    bool PairMoving=false;
};
