#pragma once
#include "CoreMinimal.h"

// Called on actual projectiles only. Never run this on aim previews, melee,
// proximity/splash probes or on the cosmetic replicas of server rounds.
namespace ShadowPlate
{
enum class EKind : uint8 { Bullet, Arrow, Ice, Blade, Fireball, Bounce };
struct FReturn
{
    FVector At,Dir;
    float Speed=0,Damage=0,Remaining=0;
    EKind Kind=EKind::Bullet;
};
struct FFlash
{
    FVector Point,Dir;
    double Started=0.;
    float Speed=0.;
    EKind Kind=EKind::Bullet;
    float EndCM=0.f;
};
struct FSample
{
    FTransform Frame;
    FVector Knot;
    double At=0.;
    bool bKnot=false;
};
// A replicated player hit has passed the ordinary weapon/launch validation
// before this point. Reject component names as proof; resolve in bone space.
bool Intercept(const FHitResult& Hit,AActor* Source,FVector Incoming,float Damage,EKind Kind,
    float Speed=0.f,FVector* OutDirection=nullptr);
bool ResolveReport(FHitResult& Hit,AActor* Shooter,float Damage,double Stamp);
bool PredictStop(const FHitResult& Hit);
}
