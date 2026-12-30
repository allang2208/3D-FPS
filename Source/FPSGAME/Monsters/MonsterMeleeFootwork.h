#pragma once
class ACharacter;
class APawn;
class USkeletalMesh;

namespace MonsterMeleeSpacing
{
    enum class EStep : unsigned char { Claw, Weapon, Heavy, Bite, Assist, Mobile };
    float AreaEntry(const ACharacter* Owner,const APawn* Target,float Range,float LookAhead,float StopFloor);
#if WITH_EDITOR
    int32 SupportCount(const ACharacter& Owner,USkeletalMesh* Skin);
#endif
    // Time values must share the contact clock (including accelerated clips).
    // Assist spends only separation beyond the original starting distance.
    void Beat(ACharacter* Attacker, APawn* Target, float Previous, float Current, float Contact,
        EStep Style, float Begin=0.f, float Stop=0.f);
    // Sweeps that originate to the side retain the starting radial without turning the attack.
    void SideSweep(ACharacter* Attacker, APawn* Target, float Previous, float Current, float LockAt, float StartYaw);
    // One step on the attack clock. Unused travel expires, including when blocked.
    void WindupStep(ACharacter* Attacker, APawn* Target, float Previous, float Current,
        float LockAt, float Stop, float Budget, float YawRate = 0.f, float Skin = 34.f);
}
