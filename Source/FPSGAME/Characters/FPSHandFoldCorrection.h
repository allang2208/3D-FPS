#pragma once
#include "CoreMinimal.h"

class USkeletalMeshComponent;
class USkeletalMesh;

/** Render-only, per component. No pose writes and no shared mesh mutation. */
class FFPSHandFoldCorrection
{
public:
    static TSharedPtr<FFPSHandFoldCorrection> Request(USkeletalMeshComponent* Component);
    void Apply(USkeletalMeshComponent* Source,const TMap<FName,float>& PoseCurves);
    void Clear();
    bool IsFor(const USkeletalMeshComponent* Component) const;
    ~FFPSHandFoldCorrection();
#if WITH_EDITOR
    bool Ready() const;
    int32 ActiveCount() const;
    void ApplyProbe(int32 Group,float Value);
#endif
private:
    struct FState;
    TSharedPtr<FState> State;
};
