#pragma once
class ACharacter;
class APawn;

namespace MonsterMeleeSpacing
{
    // One step on the attack clock. Unused travel expires, including when blocked.
    void WindupStep(ACharacter* Attacker, APawn* Target, float Previous, float Current,
        float LockAt, float Stop, float Budget, float YawRate = 0.f, float Skin = 34.f);
}
