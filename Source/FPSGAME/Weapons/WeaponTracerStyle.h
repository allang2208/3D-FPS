#pragma once

#include "CoreMinimal.h"

class USkeletalMeshComponent;

// Cosmetic only. The three beams take precedence over the convergence overlay.
enum class EWeaponTracerStyle : uint8 { Standard, Convergence, RedRidge, EMRail, Amethyst };

namespace WeaponTracerStyle
{
    inline bool IsBeam(EWeaponTracerStyle Style)
    {
        return Style==EWeaponTracerStyle::RedRidge || Style==EWeaponTracerStyle::EMRail || Style==EWeaponTracerStyle::Amethyst;
    }
    EWeaponTracerStyle FromParts(const FString& Definition,const TMap<FString,FString>& Parts);
    EWeaponTracerStyle FromMesh(FName Definition,const USkeletalMeshComponent* Mesh);
}
