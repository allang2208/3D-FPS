#include "PanChiGuardComponent.h"
#include "RuneSwordComponent.h"
#include "RuneSwordGuardTuning.h"
#include "MeleeWeaponStats.h"
#include "../Skills/SwordUppercutTuning.h"
#include "FPSMeleeLightningComponent.h"
#include "../FPSGAMECharacter.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/StatusEffectsComponent.h"
#include "../Skills/ColdSteelSkillTypes.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/CorrosivePusDamage.h"
#include "../Monsters/PoisonMaggotMonster.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Movement/PlayerGuardBreakComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/DynamicMeshComponent.h"
#include "Engine/StreamableManager.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Engine/OverlapResult.h"
#include "GameFramework/GameStateBase.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "TimerManager.h"

UPanChiGuardComponent::UPanChiGuardComponent()
{
    SetIsReplicatedByDefault(true);PrimaryComponentTick.bCanEverTick=true;
    PrimaryComponentTick.bStartWithTickEnabled=false;PrimaryComponentTick.TickInterval=.04f;
}
double UPanChiGuardComponent::Clock() const
{const auto* W=GetWorld();const auto* G=W?W->GetGameState():nullptr;return G?G->GetServerWorldTimeSeconds():W?W->GetTimeSeconds():0.;}
void UPanChiGuardComponent::Configure(const UColdSteelStatusModel* InProfile)
{
    Profile=InProfile;
    const auto* I=InProfile&&!InProfile->ActiveProductionTool()?InProfile->Equipped():nullptr;
    const auto* G=InProfile?InProfile->GetGameInstance()->GetSubsystem<UGunsmithSystem>():nullptr;
    FString Next,Data;FMeleeModifiers NextModifiers;
    if(I&&G&&I->Definition==TEXT("ue_xuanchi_zhenyue")&&G->Installed(*I).FindRef(TEXT("guard"))==TEXT("panchi_zhanyue"))
        if(const auto* O=G->Option(I->Definition,TEXT("guard"),TEXT("panchi_zhanyue")))
        {Next=I->InstanceId;Data=I->Data;NextModifiers=O->Melee;}
    if(Next!=EquippedInstance)ClearCharges();
    EquippedInstance=MoveTemp(Next);EquippedData=MoveTemp(Data);Modifiers=NextModifiers;
    if(!EquippedInstance.IsEmpty())RequestVisuals();
    SetComponentTickEnabled(!EquippedInstance.IsEmpty()||Clock()-ReleaseAt<ReleaseVisualSeconds);
    RefreshGuardVisual();
}
bool UPanChiGuardComponent::IsActive() const
{
    if(!Profile.IsValid()||EquippedInstance.IsEmpty()||Profile->ActiveProductionTool())return false;
    const auto* I=Profile->Equipped();const auto* H=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();
    return I&&I->InstanceId==EquippedInstance&&I->Data==EquippedData&&H&&!H->IsDead();
}
float UPanChiGuardComponent::Remaining() const {return IsActive()?FMath::Max(0.,ChargesEnd-Clock()):0.f;}
int32 UPanChiGuardComponent::Charges() const {return Remaining()>0.f?StoredCharges:0;}
float UPanChiGuardComponent::CooldownRemaining() const {return IsActive()?FMath::Max(0.,ReadyAt-Clock()):0.f;}
void UPanChiGuardComponent::ConfirmGuard(bool bPerfect)
{
    if(!GetOwner()->HasAuthority()||!IsActive()||Modifiers.PanChiSeconds<=0.)return;
    StoredCharges=FMath::Min(FMath::RoundToInt(Modifiers.PanChiMaxStacks),Charges()+(bPerfect?2:1));
    ChargesEnd=Clock()+Modifiers.PanChiSeconds;Publish();
}
void UPanChiGuardComponent::ClearCharges()
{
    // ReadyAt deliberately survives equipment switches and death on this pawn.
    if(GetOwner()->HasAuthority()){StoredCharges=0;ChargesEnd=0.;}
    ConsumedAttackSerial=0;ConsumedToughness=1.f;Publish();
}
void UPanChiGuardComponent::Publish()
{if(GetOwner()->HasAuthority())GetOwner()->ForceNetUpdate();RefreshGuardVisual();UStatusEffectsComponent::Notify(GetOwner());}
void UPanChiGuardComponent::OnRep_Charges()
{RefreshGuardVisual();UStatusEffectsComponent::Notify(GetOwner());}
void UPanChiGuardComponent::StampBladeAttack(AActor* Owner,FColdSteelSkillShot& Shot)
{
    if(auto* G=Owner?Owner->FindComponentByClass<UPanChiGuardComponent>():nullptr;G&&G->IsActive())
    {if(++G->AttackSerial==0)++G->AttackSerial;Shot.GuardAttackSerial=G->AttackSerial;Shot.GuardSourceInstance=G->EquippedInstance;}
}
bool UPanChiGuardComponent::CanEmpowerUppercut() const
{return IsActive()&&Charges()>0&&CooldownRemaining()<=0.f;}
bool UPanChiGuardComponent::IsUppercutHit(const FColdSteelSkillShot& Shot) const
{
    return GetOwner()->HasAuthority()&&IsActive()&&Shot.bMelee&&!Shot.bRicochet&&Shot.AttackMeta==SwordUppercut::AttackMeta
        &&Shot.GuardAttackSerial!=0&&Shot.GuardSourceInstance==EquippedInstance&&Shot.ItemDefinition==TEXT("ue_xuanchi_zhenyue");
}
float UPanChiGuardComponent::UppercutToughnessMultiplier(const FColdSteelSkillShot& Shot) const
{
    if(!IsUppercutHit(Shot))return 1.f;
    // Every target of the same cleave keeps its multiplier, but no second release.
    if(Shot.GuardAttackSerial==ConsumedAttackSerial)return ConsumedToughness;
    return CooldownRemaining()<=0.f?1.f+Charges()*float(Modifiers.PanChiToughnessPerStack):1.f;
}
void UPanChiGuardComponent::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick)
{
    Super::TickComponent(Delta,Type,Tick);
    if(GetOwner()->HasAuthority())
    {
        if(!IsActive()&&StoredCharges>0)ClearCharges();
        else if(StoredCharges>0&&Remaining()<=0.f){StoredCharges=0;ChargesEnd=0.;Publish();}
        if(ReadyAt>0.&&Clock()>=ReadyAt){ReadyAt=0.;Publish();}
    }
    TickDragonFlight(Delta);
    RefreshGuardVisual();
    TickReleaseVisual();
    if(!IsActive()&&Clock()-ReleaseAt>=ReleaseVisualSeconds)SetComponentTickEnabled(false);
}
void UPanChiGuardComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    ClearCharges();
    if(VisualLoad)VisualLoad->CancelHandle();VisualLoad.Reset();
    if(GuardMesh.IsValid()&&GuardMesh->GetOverlayMaterial()==GuardMID)GuardMesh->SetOverlayMaterial(nullptr);
    if(SpiritMesh)SpiritMesh->DestroyComponent();
    if(MoteMesh)MoteMesh->DestroyComponent();
    if(CircleMesh)CircleMesh->DestroyComponent();
    Super::EndPlay(Reason);
}
void UPanChiGuardComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME_CONDITION(UPanChiGuardComponent,StoredCharges,COND_OwnerOnly);
    DOREPLIFETIME_CONDITION(UPanChiGuardComponent,ChargesEnd,COND_OwnerOnly);
    DOREPLIFETIME_CONDITION(UPanChiGuardComponent,ReadyAt,COND_OwnerOnly);
}
