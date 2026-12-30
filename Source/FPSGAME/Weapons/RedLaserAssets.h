#pragma once
#include "CoreMinimal.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "TacticalDeviceVariants.h"
#include "M16DirectFit.h"
#include "RailLockAssets.h"

namespace RedLaserAssets
{
    // The same table drives loading from the inventory definition and selection
    // from the actual receiver. No per-frame lookup or use of a local player's
    // inventory when configuring a dropped weapon, held left pistol or icon.
    struct FSeat
    {
        const TCHAR* Definition;
        const TCHAR* Body;
        const TCHAR* Receiver;
        const TCHAR* Primary;
        const TCHAR* Secondary;
    };
    inline constexpr FSeat Seats[] =
    {
#include "RedLaserSeats.inl"
    };
    // BL-01, RL-01 and FL-01 are fitted to the same receiver/slot keys. Their actual
    // meshes, optical axes and bearing offsets are authored independently.
    inline const TCHAR* MeshPrefix(bool bBlessed)
    {
        return bBlessed
            ?TEXT("/Game/Weapons/TacticalDevices20260913/BL01_R3/Meshes/SM_BL01_")
            :TEXT("/Game/Weapons/TacticalDevices20260913/RL01_R4/Meshes/SM_RL01_");
    }
    inline const TCHAR* FlashlightMeshPrefix()
    {
        return TEXT("/Game/Weapons/TacticalDevices20260913/FL01_R3/Meshes/SM_FL01_");
    }
    inline const TCHAR* DeviceMeshPrefix(const FString& Kind)
    {
        return Kind==TEXT("flashlight")?FlashlightMeshPrefix():MeshPrefix(Kind==TacticalDeviceVariants::BlessedLaser);
    }
    inline FString Package(const FSeat& Seat,bool Secondary,bool bBlessed)
    {
        const TCHAR* Key=Secondary?Seat.Secondary:Seat.Primary;
        return *Key?FString(MeshPrefix(bBlessed))+Key:FString();
    }
    inline FString DevicePackage(const FSeat& Seat,bool Secondary,const FString& Kind)
    {
        const TCHAR* Key=Secondary?Seat.Secondary:Seat.Primary;
        return *Key?FString(DeviceMeshPrefix(Kind))+Key:FString();
    }
    // Keep Package() as the complete source catalogue for the editor reimport tools.
    inline FString EquippedPackage(const FSeat& Seat,bool Secondary,const FString& Kind)
    {
        if(Kind==SmartMarkerLauncher::Id)
            return !Secondary && SmartMarkerLauncher::Supports(Seat.Definition)?FString(SmartMarkerLauncher::Mesh):FString();
        if(Kind==SecondaryShield::Id)
        {
            const FString Weapon(Seat.Definition);
            if(Weapon==M16WeaponAssets::Definition)
                return Secondary?FString():SecondaryShield::Direct(TEXT("M16"),M16DirectFit::BodyIndex(FString(Seat.Body)),false);
            const FString Direct=RailLockAssets::ForParts(Weapon,Seat.Body,Secondary,Kind);
            if(!Direct.IsEmpty())return Direct;
            return SecondaryShield::Fitted(Weapon==TEXT("ue_svch")?FString(TEXT("SVCH")):
                TacticalDeviceVariants::FamilyForDefinition(Weapon),Secondary);
        }
        // M16 devices keep their individual native pad and optical frame. Only the
        // installed mesh changes, so the same transform works in all presentations.
        if(FCString::Strcmp(Seat.Definition,M16WeaponAssets::Definition)==0)
        {
            if(Secondary)return {};
            const TCHAR* Tag=Kind==TacticalDeviceVariants::BlessedLaser ? TEXT("BL") :
                Kind==TEXT("flashlight") ? TEXT("FL") : TEXT("RL");
            return M16DirectFit::Path(M16DirectFit::BodyIndex(FString(Seat.Body)),Tag);
        }
        // The Argent primary pair carries the native flat rail interface on
        // fitted devices. QBZ191TacticalMount supplies roll and placement per body.
        // A762 and QBZ share the flat interface. Placement is per receiver.
        if(FCString::Strcmp(Seat.Definition,TEXT("ue_a762"))==0)
        {
            if(Secondary&&FCString::Strcmp(Seat.Body,TEXT("a762_amethyst_energy_system"))==0)return {};
            return FString(DeviceMeshPrefix(Kind))+TEXT("QBZ191_argent_1");
        }
        if(FCString::Strcmp(Seat.Definition,TEXT("ue_qbz191"))==0)
        {
            if(Secondary&&FCString::Strcmp(Seat.Body,TEXT("qbz191_argent_system"))==0)return {};
            return FString(DeviceMeshPrefix(Kind))+TEXT("QBZ191_argent_1");
        }
        return DevicePackage(Seat,Secondary,Kind);
    }
    inline FString ForParts(const FString& Definition,const FString& Body,bool Secondary,const FString& Kind)
    {
        if(!TacticalDeviceVariants::IsDevice(Kind))return FString();
        if(Kind==SmartMarkerLauncher::Id)
            return !Secondary && SmartMarkerLauncher::Supports(Definition)?FString(SmartMarkerLauncher::Mesh):FString();
        if(Definition==TEXT("ue_m249"))return RailLockAssets::ForParts(Definition,Body,Secondary,Kind);
        const FSeat* Base=nullptr;
        for(const FSeat& Entry:Seats)
        {
            if(Definition!=Entry.Definition)continue;
            if(Body==Entry.Body)return EquippedPackage(Entry,Secondary,Kind);
            if(FCString::Strcmp(Entry.Body,TEXT("false"))==0)Base=&Entry;
        }
        return Base?EquippedPackage(*Base,Secondary,Kind):FString();
    }
    inline FString ForMesh(const USkeletalMeshComponent* Host,const FString& Definition,bool Secondary,const FString& Kind)
    {
        if(!TacticalDeviceVariants::IsDevice(Kind)||!Host||!Host->GetSkeletalMeshAsset())return FString();
        const FString Receiver=Host->GetSkeletalMeshAsset()->GetPathName();
        for(const FSeat& Entry:Seats)
            if(Receiver==Entry.Receiver)return EquippedPackage(Entry,Secondary,Kind);
        // A raised/folded irons mesh may be swapped independently of the rail.
        return ForParts(Definition,TEXT("false"),Secondary,Kind);
    }
}
