#pragma once
#include "CoreMinimal.h"
#include "Engine/NetSerialization.h"
#include "../Weapons/WeaponTracerStyle.h"
#include "FPSGunPresentationTypes.generated.h"

UENUM()
enum class EFPSGunEvent : uint8 { Shot, Mechanical, StopMechanical, Cartridge, M24BoltEject };

/** Other gun events send only the presence bit. The world origin is a valid endpoint. */
USTRUCT()
struct FFPSRedRidgeBeamEnd
{
    GENERATED_BODY()
    UPROPERTY() bool bPresent=false;
    // Only the authority chooses the relayed colour. Do not infer it from a proxy whose
    // cosmetic body attachment may not have streamed in yet.
    UPROPERTY() uint8 BeamStyle=0;
    UPROPERTY() FVector_NetQuantize Position=FVector::ZeroVector;

    bool NetSerialize(FArchive& Ar,UPackageMap* Map,bool& bSuccess)
    {
        uint8 Present=bPresent?1:0;
        Ar.SerializeBits(&Present,1);
        bPresent=Present!=0;
        if(bPresent)
        {
            static_assert(static_cast<uint8>(EWeaponTracerStyle::Amethyst)<8);
            if(Ar.IsLoading())BeamStyle=0;
            Ar.SerializeBits(&BeamStyle,3);
            return Position.NetSerialize(Ar,Map,bSuccess);
        }
        BeamStyle=0;
        Position=FVector::ZeroVector;
        bSuccess=!Ar.IsError();
        return true;
    }
};

template<> struct TStructOpsTypeTraits<FFPSRedRidgeBeamEnd> : TStructOpsTypeTraitsBase2<FFPSRedRidgeBeamEnd>
{ enum { WithNetSerializer=true }; };

// Optional presentation data on the existing unreliable shot event. No gameplay
// projectile, actor reference, replicated tick or per-pellet position stream.
USTRUCT()
struct FFPSGunPulse
{
    GENERATED_BODY()
    UPROPERTY() FVector_NetQuantize End=FVector::ZeroVector;
    UPROPERTY() uint16 SpeedMPS=0;
    UPROPERTY() bool bConverged=false;
    UPROPERTY() bool bGoldenWake=false;
    UPROPERTY() bool bFerroSingle=false;
    UPROPERTY() uint8 AstralCount=0;

    bool NetSerialize(FArchive& Ar,UPackageMap* Map,bool& bSuccess)
    {
        uint8 Present=SpeedMPS?1:0;
        Ar.SerializeBits(&Present,1);
        if(Ar.IsLoading()){SpeedMPS=0;bConverged=false;bGoldenWake=false;bFerroSingle=false;AstralCount=0;End=FVector::ZeroVector;}
        if(Present)
        {
            Ar.SerializeBits(&SpeedMPS,12);
            uint8 Styles=(bConverged?1:0)|(bGoldenWake?2:0)|(bFerroSingle?4:0);
            Ar.SerializeBits(&Styles,3);
            bConverged=(Styles&1)!=0;
            bGoldenWake=(Styles&2)!=0;
            bFerroSingle=(Styles&4)!=0;
            Ar.SerializeBits(&AstralCount,3);
            return End.NetSerialize(Ar,Map,bSuccess);
        }
        bSuccess=!Ar.IsError();
        return true;
    }
};
template<> struct TStructOpsTypeTraits<FFPSGunPulse> : TStructOpsTypeTraitsBase2<FFPSGunPulse>
{ enum { WithNetSerializer=true }; };

/** Local payload for an already accepted shotgun multicast, never sent again. */
struct FRemotePelletFlight
{
    TArray<FVector_NetQuantizeNormal> Directions;
    FVector Muzzle=FVector::ZeroVector;
    float Speed=0.f, Range=0.f;
    bool bConverged=false;
};

/** Transient cosmetics only. Assets are checked against the server's equipped gun. */
USTRUCT()
struct FFPSGunEvent
{
    GENERATED_BODY()
    UPROPERTY() EFPSGunEvent Kind=EFPSGunEvent::Shot;
    UPROPERTY() uint8 Hand=0;
    UPROPERTY() FString Instance;
    UPROPERTY() uint32 Sequence=0;
    UPROPERTY() float SentAt=0.f;
    UPROPERTY() TSoftObjectPtr<class USoundBase> Sound;
    UPROPERTY() float Volume=1.f;
    UPROPERTY() float Pitch=1.f;
    UPROPERTY() float StartTime=0.f;
    UPROPERTY() bool bAiming=false;
    UPROPERTY() bool bSuppressed=false;
    UPROPERTY() FFPSRedRidgeBeamEnd RedRidgeBeam;
    UPROPERTY() FFPSGunPulse Pulse;
    // Local queue state only. An async sound retry must not replay the muzzle or rounds.
    TSharedPtr<const FRemotePelletFlight> Pellets;
    bool bVisualPresented=false;
    // The accepted tube-shot RPC supplies this; observer pawns do not own the
    // shooter's evaluated gunsmith stats. Start time accounts for queue latency.
    UPROPERTY() float PumpRate=1.f;
    UPROPERTY() TSoftObjectPtr<class UStaticMesh> Cartridge;
    // Release frame and velocity relative to WPN_root, never the owner's camera.
    UPROPERTY() FTransform Release=FTransform::Identity;
    UPROPERTY() FVector ReleaseVelocity=FVector::ZeroVector;
};

USTRUCT()
struct FFPSRemoteGunHand
{
    GENERATED_BODY()
    UPROPERTY(Transient) TObjectPtr<class UFPSWeaponFXComponent> FX;
    UPROPERTY(Transient) TArray<TObjectPtr<class UAudioComponent>> ShotVoices;
    UPROPERTY(Transient) TArray<TObjectPtr<class UAudioComponent>> MechanicalVoices;
    UPROPERTY(Transient) TObjectPtr<class USoundConcurrency> FireConcurrency;
    int32 NextShotVoice=0;
    FString Instance;
};
