#include "FPSPlayerBodyComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Weapons/TacticalDeviceComponent.h"
#include "../Weapons/TacticalDeviceVariants.h"

#include "../WorldGeneration/VillageOilCarry.h"

void UFPSPlayerBodyComponent::CaptureLaserPresentation()
{
    DisplayState.Lasers.Reset();
    if(DisplayState.Action==EFPSBodyAction::Dead||DisplayState.Motion==EFPSBodyMotion::Vault
        ||DisplayState.Motion==EFPSBodyMotion::Mantle
        ||UVillageOilCarry::IsStowingEquipment(Character.Get()))return;
    // Cached alongside the equipment manifest; at most two guns/two slots each.
    // Device ticks publish the final physical ray after the weapon pose settles.
    for(int32 Rig=0;Rig<LocalWeapons.Num()&&Rig<2;++Rig)
    {
        const auto& Weapon=LocalWeapons[Rig];
        if(Weapon.GunInstance.IsEmpty())continue;
        for(int32 Part=0;Part<Weapon.SourceTacticalDevices.Num()&&Part<64;++Part)
            if(const auto* Device=Weapon.SourceTacticalDevices[Part].Get())
            {
                FFPSBodyLaserSample Sample;
                if(!Device->ReadLaserSample(Sample))continue;
                Sample.RigIndex=Rig;Sample.PartIndex=Part;Sample.Schema=Weapon.MotionSchema;
                DisplayState.Lasers.Add(Sample);
                if(DisplayState.Lasers.Num()==4)return;
            }
    }
}

void UFPSPlayerBodyComponent::SanitizeLaserPresentation(FFPSBodyState& State) const
{
    if(State.Lasers.Num()>4){State.Lasers.Reset();return;}
    uint64 UsedParts[2]={0,0};
    State.Lasers.RemoveAll([&](const FFPSBodyLaserSample& Sample)
    {
        if(Sample.RigIndex>=2||!LocalWeapons.IsValidIndex(Sample.RigIndex)||Sample.PartIndex>=64
            ||Sample.End.ContainsNaN()||Sample.Normal.ContainsNaN()
            ||FVector::DistSquared(Sample.End,GetOwner()->GetActorLocation())>FMath::Square(8500.f)
            ||(Sample.bDot&&!FMath::IsNearlyEqual(Sample.Normal.SizeSquared(),1.,.02)))return true;
        const auto& Weapon=LocalWeapons[Sample.RigIndex];
        const FString& Instance=Weapon.AttachHand==1?State.OffhandInstance:State.WeaponInstance;
        if(Weapon.GunInstance.IsEmpty()||Weapon.GunInstance!=Instance||Weapon.MotionSchema!=Sample.Schema
            ||!Weapon.Parts.IsValidIndex(Sample.PartIndex)
            ||!TacticalDeviceVariants::IsLaser(Weapon.Parts[Sample.PartIndex].TacticalKind.ToString()))return true;
        const uint64 Bit=uint64(1)<<Sample.PartIndex;
        if(UsedParts[Sample.RigIndex]&Bit)return true;
        UsedParts[Sample.RigIndex]|=Bit;
        return false;
    });
}

bool UFPSPlayerBodyComponent::ConsumableStowsTacticalEffects(uint8 Rig) const
{
    if(DisplayState.Action!=EFPSBodyAction::Consume||!MotionBindings.IsValidIndex(Rig))return false;
    // All consumables release a carried offhand gun. Large lamb additionally
    // stows the main gun; the shared Consume state spans lower/use/raise.
    return MotionBindings[Rig].Definition.AttachHand==1
        ||DisplayState.Contacts.Consumable==TEXT("roasted_large_lamb");
}

bool UFPSPlayerBodyComponent::ResolveLaserSample(uint8 Rig,uint8 Part,uint32 Schema,FFPSBodyLaserSample& Out) const
{
    // Joining clients can briefly have a bad server clock offset while the
    // level loads. A continuous fresh stream may bridge that skew, never a
    // lone stale frame. Keep all per-rig, instance and socket checks below.
    const float SampleAge=ServerClock()-DisplayState.PresentationSampledAt;
    if(SampleAge>.6f)
    {
        if(GetNetMode()!=NM_Client || DisplayState.Weapon!=TEXT("ue_saiga12k") || !GetWorld())return false;
        const float LocalAge=GetWorld()->GetTimeSeconds()-LastPresentationReceivedAt;
        if(LocalAge<0.f||LocalAge>.20f)return false;
    }
    if(!Character.IsValid()||Character->IsLocallyControlled()
        ||DisplayState.Action==EFPSBodyAction::Dead||DisplayState.Motion==EFPSBodyMotion::Vault
        ||ConsumableStowsTacticalEffects(Rig)||UVillageOilCarry::IsStowingEquipment(Character.Get())
        ||DisplayState.Motion==EFPSBodyMotion::Mantle||!MotionBindings.IsValidIndex(Rig))return false;
    const auto& Weapon=MotionBindings[Rig].Definition;
    const FString& Instance=Weapon.AttachHand==1?DisplayState.OffhandInstance:DisplayState.WeaponInstance;
    if(Weapon.GunInstance!=Instance||Weapon.MotionSchema!=Schema)return false;
    // Body and loadout replication can arrive in either order on a join.
    // Never reuse the other Pit Viper's ray or an unbound previous skin.
    if(DisplayState.bDual&&Weapon.GunDefinition==TEXT("ue_pit_viper2011"))
    {
        if(Instance.IsEmpty()||!HasMatchingMotionRig(Rig)||!Weapon.Parts.IsValidIndex(Part))return false;
        const auto& Frame=DisplayState.Contacts.Rigs[Rig];
        if(!Frame.Visible||!Frame.VisibleParts.IsValidIndex(Part)||!Frame.VisibleParts[Part]||
            !TacticalDeviceVariants::IsLaser(Weapon.Parts[Part].TacticalKind.ToString()))return false;
    }
    for(const auto& Sample:DisplayState.Lasers)
        if(Sample.RigIndex==Rig&&Sample.PartIndex==Part&&Sample.Schema==Schema)
        {Out=Sample;return true;}
    return false;
}
