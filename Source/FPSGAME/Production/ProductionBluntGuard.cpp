#include "ProductionToolComponent.h"
#include "ProductionToolMeshComponent.h"
#include "WarhammerGuardMotion.h"
#include "../Weapons/MeleeGuardComponent.h"
#include "../FPSGAMECharacter.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"

bool UProductionToolComponent::IsGuardActive() const
{
    const auto* Guard=UMeleeGuardComponent::Find(Character.Get());
    return IsWarhammerEquipped()&&Guard&&Guard->IsPoseActiveFor(EMeleeGuardHost::Warhammer);
}
bool UProductionToolComponent::HasAuthorityAttackInFlight() const
{
    return IsPojunChainOccupied()||IsLeapStrikeActive()||IsThunderHammerAway()||bBluntServerCharging||bBluntUppercut||bBluntWhirlwind||
        (GetWorld()&&GetWorld()->GetTimeSeconds()<BluntServerReadyAt);
}
bool UProductionToolComponent::CanQueueGuard() const
{
    if(IsLeapStrikeActive()||IsPojunChainOccupied())return false;
    if(IsThunderHammerAway()||ThunderCatchAge>=0.f||!IsWarhammerEquipped()||!CanUse()||!HasReadyPresentation()||bBluntUppercut||bBluntWhirlwind
        ||(bBluntSprintAttack&&Elapsed>=0.f)||IsQuickCombatActive())return false;
    for(const TCHAR* Clip:WarhammerGuard::Clips)if(!Motions.FindRef(Clip))return false;
    return true;
}
bool UProductionToolComponent::CanStartGuard() const
{
    return CanQueueGuard()&&Elapsed<0.f&&EquipElapsed<0.f&&ThunderCallReleaseAge<0.f&&!bBluntCharging&&!bBluntReturningCharge&&
        (!Character->HasAuthority()||!HasAuthorityAttackInFlight());
}
void UProductionToolComponent::PrepareGuard()
{
    CancelInspect();bQueuedBluntAttack=false;
    if(bBluntCharging)CancelHeavyCharge();
    BluntSprintSeconds=0.f;BluntSprintReadyAt=-100.;SprintBlend=0.f;
}
bool UProductionToolComponent::PresentGuardPose()
{
    if(!IsGuardActive()||!Viewmodel)return false;
    FName Clip;float Seconds=0.f,Age=0.f;
    const auto* Guard=UMeleeGuardComponent::Find(Character.Get());
    if(!Guard||!Guard->GetToolGuardPose(Clip,Seconds,Age))return false;
    Viewmodel->SetRelativeLocationAndRotation(FVector::ZeroVector,FRotator(0,90,0));
    if(auto* Arms=Cast<UProductionToolMeshComponent>(Viewmodel))Arms->SetFloorContact(FVector::ZeroVector,0.f);
    SampleMotion(Clip,Seconds);
    return true;
}
void UProductionToolComponent::PlayGuardSound(bool Parried)
{
    const int32 Index=Parried?2:(FMath::RandBool()?0:1);
    if(GuardSounds.IsValidIndex(Index)&&GuardSounds[Index])
        UGameplayStatics::PlaySound2D(this,GuardSounds[Index],Parried?.92f:.85f,FMath::FRandRange(.985f,1.015f));
}
