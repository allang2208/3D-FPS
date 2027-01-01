#pragma once
#include "PistolCheckFixtureR2.h"

#include "Components/SkeletalMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"

class AFPSGAMECharacter;
class APlayerController;
class UColdSteelStatusModel;
class UFPSPlayerBodyComponent;
struct FColdSteelProfile;
struct FPistolReloadSkinProbe;

namespace PistolBodyReview
{
    struct FChecks
    {
        TArray<TSharedPtr<FJsonValue>>& Results;
        int32& Failures;
        void operator()(const FString& Name,bool Pass,double Value=0.) const
        {
            auto Row=MakeShared<FJsonObject>();Row->SetStringField(TEXT("case"),Name);
            Row->SetBoolField(TEXT("passed"),Pass);Row->SetNumberField(TEXT("value"),Value);
            Results.Add(MakeShared<FJsonValueObject>(Row));Failures+=!Pass;
            UE_LOG(LogTemp,Display,TEXT("PISTOL_BODY %s %s %.6f"),Pass?TEXT("PASS"):TEXT("FAIL"),*Name,Value);
        }
    };
    inline void TickPose(USkeletalMeshComponent* Mesh,float Delta=0.f)
    {
        ++GFrameCounter;Mesh->TickAnimation(Delta,false);Mesh->RefreshBoneTransforms();Mesh->UpdateChildTransforms();
    }
    inline FTransform Rigid(FTransform T){T.SetScale3D(FVector::OneVector);return T;}
    struct FVariant {const TCHAR* Definition;const TCHAR* Slot;const TCHAR* Part;};
    inline constexpr FVariant Variants[]={
        {TEXT("ue_m1911"),TEXT(""),TEXT("")},{TEXT("ue_g18"),TEXT(""),TEXT("")},
        {TEXT("ue_pit_viper2011"),TEXT(""),TEXT("")},{TEXT("ue_dan_wesson715"),TEXT(""),TEXT("")},
        {TEXT("ue_rsh12"),TEXT(""),TEXT("")},{TEXT("ue_g18"),TEXT("magazine"),TEXT("g18_drum_50")},
        {TEXT("ue_m1911"),TEXT("magazine"),TEXT("ext_mag")},
        {TEXT("ue_g18"),TEXT("magazine"),TEXT("ext_mag")},
        {TEXT("ue_pit_viper2011"),TEXT("magazine"),TEXT("ext_mag")},
        {TEXT("ue_rsh12"),TEXT("underbarrel"),TEXT("vertical_foregrip")},
        {TEXT("ue_rsh12"),TEXT("underbarrel"),TEXT("canted_foregrip")},
        {TEXT("ue_rsh12"),TEXT("underbarrel"),TEXT("prism_handstop")},
        {TEXT("ue_rsh12"),TEXT("underbarrel"),TEXT("angled_foregrip")},
        // Append, never renumber existing -DualVariant and -DualLeftVariant selectors.
        {TEXT("ue_desert_eagle"),TEXT(""),TEXT("")}
    };
    inline constexpr int32 EagleIndex=UE_ARRAY_COUNT(Variants)-1;
    inline constexpr int32 BaseVariants[]={0,1,2,3,4,EagleIndex};
}

// Valid only for the synchronous RunPistolBodyReview call. The caller owns
// the world, all mutable fixtures, the output arrays and teardown.
struct FPistolReviewSession
{
    const FString& Params;
    UWorld* World;
    UColdSteelStatusModel* Model;
    AFPSGAMECharacter* Pawn;
    APlayerController* PC;
    UFPSPlayerBodyComponent* Body;
    FColdSteelProfile& Seed;
    const PistolBodyReview::FChecks& Check;
    TArray<TSharedPtr<FJsonValue>>& Observations;
    FPistolReloadSkinProbe& SkinProbe;
    FString& CaseFilter;
    FString& GeometryRoot;
    bool GeometryReview;
};
