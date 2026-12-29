#include "MonsterMeleeFootwork.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterTargeting.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Movement/EntityBodyContact.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"

void MonsterMeleeSpacing::WindupStep(ACharacter* Attacker, APawn* Target, float Previous, float Current,
    float LockAt, float Stop, float Budget, float YawRate, float Skin)
{
    if (LockAt <= 0.f || Previous >= LockAt || Current <= Previous || !Attacker->HasAuthority() ||
        !IsValid(Target) || !Target->IsPlayerControlled() || !MonsterTargeting::IsLivingOpponent(Target) ||
        MonsterTargeting::ContactBody(Target) != Target) return;
    auto* Move = Cast<UMonsterCharacterMovementComponent>(Attacker->GetCharacterMovement());
    auto* Contacts = Attacker->GetWorld()->GetSubsystem<UEntityContactSubsystem>();
    if (!Move || !Move->IsMovingOnGround() || !Contacts || Contacts->AreMutuallyPassthrough(Attacker, Target)) return;
    const FVector To = Target->GetActorLocation() - Attacker->GetActorLocation();
    if (FMath::Abs(To.Z) > 145.f || (To | Attacker->GetActorForwardVector()) < .5 * To.Size2D()) return;
    const auto* Status = Attacker->FindComponentByClass<UCombatStatusFormula>();
    if (Status && Status->BlocksMovement()) return;
    const float Rate = Status ? FMath::Clamp(Status->MovementMultiplier(), 0.f, 1.f) : 1.f;
    const float T0 = FMath::Max(0.f, Previous), T1 = FMath::Min(Current, LockAt);
    if (T1 <= T0 || Rate <= 0.f) return;
    if (YawRate > 0.f)
    {
        const float Yaw = FMath::FixedTurn(Attacker->GetActorRotation().Yaw, To.Rotation().Yaw, YawRate * (T1-T0));
        Attacker->SetActorRotation(FRotator(0, Yaw, 0));
    }
    const FVector Dir = Attacker->GetActorForwardVector().GetSafeNormal2D();
    const float Closing = float(To | Dir) - Stop;
    if (Closing <= .1f) return;
    // Integrate only this slice. No teleport to a moving endpoint or tracking past commitment.
    float Left = FMath::Min(Closing, Budget * Rate * (T1-T0) / LockAt);
    while (Left > .01f)
    {
        const float Step = Contacts->ClampMonsterStepToPlayers(Attacker, Dir, FMath::Min(Left, 14.f), Skin);
        if (Step <= .01f) break;
        const FVector From = Attacker->GetActorLocation();
        FFindFloorResult Floor;
        Move->FindFloor(From + Dir * Step, Floor, false);
        if (!Floor.IsWalkableFloor() || Floor.GetDistanceToFloor() > Move->MaxStepHeight) break;
        Move->MoveAlongFloor(Dir * Step, 1.f);
        Left -= Step;
        if (((Attacker->GetActorLocation() - From) | Dir) < .8f * Step || !Move->IsMovingOnGround()) break;
    }
}
