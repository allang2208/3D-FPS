#pragma once
#include "FPSQuickCombatComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Weapons/PistolDualWieldComponent.h"
#include "../Weapons/DualPistolQuickCombatMotion.h"
#include "../Weapons/RevolverActionAudio.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"

namespace QuickCombatRevolverAudio
{
    // Use the same side and accepted action serial as the actual contact
    // sweep. An offhand pistol does not inherit the main weapon's sounds.
    inline int32 Hand(const AFPSGAMECharacter* Owner,const UPistolDualWieldComponent* Dual,
                      EQuickCombatStyle Style,uint32 Serial)
    {
        if(!Owner)return INDEX_NONE;
        if(Style==EQuickCombatStyle::Pistol)
            return Owner->UsesBasiliskMotion() && !Owner->HasOffhandPistol()?0:INDEX_NONE;
        if(!Dual || !Dual->IsActive())return INDEX_NONE;
        if(Style!=EQuickCombatStyle::DualPistol && Style!=EQuickCombatStyle::StaffOffhandPistol)return INDEX_NONE;
        const int32 Side=Style==EQuickCombatStyle::StaffOffhandPistol?1:DualPistolQuickCombatMotion::StrikingHand(Serial);
        return Dual->Hand(Side).Revolver?Side:INDEX_NONE;
    }

    inline void Play(AFPSGAMECharacter* Owner,const UPistolDualWieldComponent* Dual,int32 Side,
                     uint32 Serial,bool Hit,USoundBase* Fallback)
    {
        if(Side==INDEX_NONE || !Owner || !Owner->IsLocallyControlled() || Owner->GetNetMode()==NM_DedicatedServer)return;
        const TCHAR* Name=RevolverActionAudio::Strikes[(Serial-1u)%3u+(Hit?3u:0u)];
        USoundBase* Sound=Dual && Dual->IsActive()
            ? Dual->Hand(Side).Sounds.FindRef(Name).Get()
            : Owner->GetCachedMechanicalSound(RevolverActionAudio::Path(Name));
        if(!Sound)Sound=Fallback;
        if(!Sound)return;
        const float Gain=Hit?.97f:.84f;
        UGameplayStatics::PlaySound2D(Owner,Sound,Gain);
        if(auto* Body=Owner->FindComponentByClass<UFPSPlayerBodyComponent>())
            Body->ReportGunMechanical(uint8(Side),Sound,Gain);
    }
}
