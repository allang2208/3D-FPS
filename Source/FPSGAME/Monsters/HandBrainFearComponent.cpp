#include "HandBrainFearComponent.h"
#include "FPSCombatHealthComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/Controller.h"
#include "Engine/World.h"
#include "../UI/StatusEffectsComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Movement/FPSTraversalComponent.h"
float UHandBrainFearComponent::GetRemainingSeconds() const {return Expirations.IsEmpty()?0.f:FMath::Max(0.f,float(Expirations.Last()-GetWorld()->GetTimeSeconds()));}
UHandBrainFearComponent::UHandBrainFearComponent(){ PrimaryComponentTick.bCanEverTick=true;PrimaryComponentTick.bStartWithTickEnabled=false; }
void UHandBrainFearComponent::Apply(AActor* Source)
{
 auto* C=Cast<ACharacter>(GetOwner());if(!C||!C->HasAuthority()||!Source)return;
 if(const auto* Health=C->FindComponentByClass<UFPSCombatHealthComponent>();Health&&(Health->IsDead()||Health->IsInvulnerable()))return;
 if(CombatControl::IsImmune(GetOwner()))return;
 Threat=Source;
 const double Now=GetWorld()->GetTimeSeconds();Expirations.RemoveAll([Now](double T){return T<=Now;});
 LastDuration=FMath::Max(.1f,3.f*UCombatStatusFormula::DebuffDurationMultiplier(GetOwner()));
 if(Expirations.Num()>=3)Expirations.RemoveAt(0);Expirations.Add(Now+LastDuration);Stacks=Expirations.Num();
 if(!LockedController.IsValid()&&C->GetController()){LockedController=C->GetController();LockedController->SetIgnoreMoveInput(true);}
 // Fear takes physical control; ordinary UI input locks do not drop the player.
 if(auto* Traversal=C->FindComponentByClass<UFPSTraversalComponent>())Traversal->Cancel();
 // Movement already ticks before its owner; placing fear before both avoids a cycle.
 C->GetCharacterMovement()->AddTickPrerequisiteComponent(this);SetComponentTickEnabled(true);
 UStatusEffectsComponent::Notify(GetOwner());
}
void UHandBrainFearComponent::TickComponent(float Dt,ELevelTick T,FActorComponentTickFunction* F)
{
 Super::TickComponent(Dt,T,F);auto* C=Cast<ACharacter>(GetOwner());if(!C)return;
 auto* Health=C->FindComponentByClass<UFPSCombatHealthComponent>();double Now=GetWorld()->GetTimeSeconds();
 const int32 Before=Stacks;Expirations.RemoveAll([Now](double End){return End<=Now;});Stacks=Expirations.Num();
 if(!Stacks||!Threat.IsValid()||(Health&&Health->IsDead())){Release();return;}
 UpdatePsychicFeedback(Dt);
 if(!C->HasAuthority()&&!C->IsLocallyControlled())return;
 C->ConsumeMovementInputVector();C->AddMovementInput((C->GetActorLocation()-Threat->GetActorLocation()).GetSafeNormal2D(),1.f,true);
 if(Stacks!=Before)UStatusEffectsComponent::Notify(GetOwner());
}
void UHandBrainFearComponent::Release()
{
 if(Stacks>0||LockedController.IsValid()||IsComponentTickEnabled())LastRelease=GetWorld()->GetTimeSeconds();
 StopPsychicFeedback();
 if(LockedController.IsValid())LockedController->SetIgnoreMoveInput(false);LockedController.Reset();
 if(auto* C=Cast<ACharacter>(GetOwner())){if(RestoreSpeed>0)C->GetCharacterMovement()->MaxWalkSpeed=RestoreSpeed;C->GetCharacterMovement()->RemoveTickPrerequisiteComponent(this);}
 Expirations.Empty();Stacks=0;SetComponentTickEnabled(false);
 if(!GetOwner()->IsActorBeingDestroyed())UStatusEffectsComponent::Notify(GetOwner());
}
void UHandBrainFearComponent::EndPlay(const EEndPlayReason::Type Reason){Release();Super::EndPlay(Reason);}
