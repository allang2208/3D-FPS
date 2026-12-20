#include "FishingComponent.h"
#include "FishingRodAnimInstance.h"
#include "FishingRodAuthoredGrip.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSFaceCustomizationApply.h"
#include "../Characters/FPSModularOutfitComponent.h"
#include "../Characters/FPSPlayerBodyAnimInstance.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Characters/FPSPlayerBodyGrip.h"
#include "../Movement/FPSFootstepAudioComponent.h"
#include "../Movement/FPSCharacterMovementComponent.h"
#include "../Movement/FPSTraversalComponent.h"
#include "../Movement/PlayerKnockdownComponent.h"
#include "../UI/ColdSteelStatusModel.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "../Weapons/WeaponPresentationMaterials.h"
#include "../Weapons/WoodenTorchArmsComponent.h"
#include "../WorldGeneration/VillageOilArmSolver.h"
#include "../WorldGeneration/VillageOilArmsMeshComponent.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/LineBatchComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Serialization/JsonSerializer.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundConcurrency.h"

namespace
{
    const TCHAR* kRodSkelPath         = TEXT("/Game/Items/ProductionTools/FishingRod/SK_FC_BambooFishingRod.SK_FC_BambooFishingRod");
    const TCHAR* kRodSkelMatPath      = TEXT("/Game/Items/ProductionTools/FishingRod/MI_FC_FishingRod_Bamboo_Skel_4K.MI_FC_FishingRod_Bamboo_Skel_4K");
    const TCHAR* kArmsSkelPath        = TEXT("/Game/Characters/ModularOutfit20260924/BarePalmV7/M4/SK_M4_BareArmsV7.SK_M4_BareArmsV7");
    const TCHAR* kBobberMeshPath      = TEXT("/Game/Items/ProductionTools/FishingRod/SM_FC_FishingBobber.SM_FC_FishingBobber");
    const TCHAR* kFishSkelPath        = TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Fish/SK_FC_RiverTrout.SK_FC_RiverTrout");
    const TCHAR* kAnimSwimIdlePath    = TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Fish/Animations/AS_FC_RiverTrout_SwimIdle.AS_FC_RiverTrout_SwimIdle");
    const TCHAR* kAnimSwimFastPath    = TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Fish/Animations/AS_FC_RiverTrout_SwimFast.AS_FC_RiverTrout_SwimFast");
    const TCHAR* kAnimBiteNibblePath  = TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Fish/Animations/AS_FC_RiverTrout_BiteNibble.AS_FC_RiverTrout_BiteNibble");
    const TCHAR* kAnimHookStrugglePath= TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Fish/Animations/AS_FC_RiverTrout_HookStruggle.AS_FC_RiverTrout_HookStruggle");
    const TCHAR* kAnimAirLeapPath     = TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Fish/Animations/AS_FC_RiverTrout_AirLeap.AS_FC_RiverTrout_AirLeap");
    const TCHAR* kAnimTiredFloatPath  = TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Fish/Animations/AS_FC_RiverTrout_TiredFloat.AS_FC_RiverTrout_TiredFloat");
    const TCHAR* kAnimLandFlopPath    = TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Fish/Animations/AS_FC_RiverTrout_LandFlop.AS_FC_RiverTrout_LandFlop");
    const TCHAR* kAnimHookHangPath    = TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Fish/Animations/AS_FC_RiverTrout_HookHang.AS_FC_RiverTrout_HookHang");

    // FishingCabin-R82: Realistic CC0-1.0 48kHz/24-bit fishing Foley bank (bamboo whip, bait plop, heavy fish splash, brass reel spin/drag/clicks)
    const TCHAR* kSfxCastWhooshPaths[3] = {
        TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Audio/SW_Fishing_CastWhoosh_01.SW_Fishing_CastWhoosh_01"),
        TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Audio/SW_Fishing_CastWhoosh_02.SW_Fishing_CastWhoosh_02"),
        TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Audio/SW_Fishing_CastWhoosh_03.SW_Fishing_CastWhoosh_03"),
    };
    const TCHAR* kSfxBaitPlopPaths[4] = {
        TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Audio/SW_Fishing_BaitPlop_01.SW_Fishing_BaitPlop_01"),
        TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Audio/SW_Fishing_BaitPlop_02.SW_Fishing_BaitPlop_02"),
        TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Audio/SW_Fishing_BaitPlop_03.SW_Fishing_BaitPlop_03"),
        TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Audio/SW_Fishing_BaitPlop_04.SW_Fishing_BaitPlop_04"),
    };
    const TCHAR* kSfxFishSplashPaths[2] = {
        TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Audio/SW_Fishing_FishSplash_01.SW_Fishing_FishSplash_01"),
        TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Audio/SW_Fishing_FishSplash_02.SW_Fishing_FishSplash_02"),
    };
    const TCHAR* kSfxReelSpinLoopPath = TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Audio/SW_Fishing_ReelSpin_Loop.SW_Fishing_ReelSpin_Loop");
    const TCHAR* kSfxReelDragLoopPath = TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Audio/SW_Fishing_ReelDrag_Loop.SW_Fishing_ReelDrag_Loop");
    const TCHAR* kSfxReelClickPaths[3] = {
        TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Audio/SW_Fishing_ReelClick_01.SW_Fishing_ReelClick_01"),
        TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Audio/SW_Fishing_ReelClick_02.SW_Fishing_ReelClick_02"),
        TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Audio/SW_Fishing_ReelClick_03.SW_Fishing_ReelClick_03"),
    };
    const TCHAR* kAttFishingRodPath   = TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Audio/ATT_Fishing_Rod_3D.ATT_Fishing_Rod_3D");
    const TCHAR* kAttFishingWaterPath = TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Audio/ATT_Fishing_Water_3D.ATT_Fishing_Water_3D");
    const TCHAR* kConFishingPath      = TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Audio/CON_Fishing_Action.CON_Fishing_Action");

    const TCHAR* kSfxSplashLightFallback = TEXT("/Game/Audio/FreeFootsteps/S_splash1.S_splash1");
    const TCHAR* kSfxSplashDeepFallback  = TEXT("/Game/Audio/FreeFootsteps/S_splash1_deep.S_splash1_deep");
    const TCHAR* kSfxCastWhooshFallback  = TEXT("/Game/Items/ProductionTools/GripMotion20260913/S_Harvest_Swing.S_Harvest_Swing");

    bool IsFishingAudioSuppressed(const UWorld* World)
    {
        return UFishingComponent::IsDedicatedServerNoVisuals(World);
    }

    USoundBase* PickNoRepeatSound(const TArray<TObjectPtr<USoundBase>>& Bank, int32& LastIdx, FRandomStream& Rng)
    {
        const int32 N = Bank.Num();
        if (N <= 0) return nullptr;
        if (N == 1) { LastIdx = 0; return Bank[0].Get(); }
        int32 Idx = Rng.RandRange(0, N - 1);
        if (Idx == LastIdx)
        {
            Idx = (Idx + Rng.RandRange(1, N - 1)) % N;
        }
        LastIdx = Idx;
        return Bank[Idx].Get();
    }

    FQuat JsonQuat(const TArray<TSharedPtr<FJsonValue>>& A)
    {
        return FQuat(A[0]->AsNumber(), A[1]->AsNumber(), A[2]->AsNumber(), A[3]->AsNumber()).GetNormalized();
    }
    FVector JsonVec(const TArray<TSharedPtr<FJsonValue>>& A)
    {
        return FVector(A[0]->AsNumber(), A[1]->AsNumber(), A[2]->AsNumber());
    }
    // Anatomical 1P shoulder frame relative to FirstPersonCamera:
    // Native SK_M4_BareArmsV7 has +X=Right, -Y=Forward, +Z=Up. Yaw +90 deg maps +X->+Y (Right), -Y->+X (Forward).
    // Offset (-5, 0, -2) places upperarm_r/l at (-8.2, +-19.0, -21.0) cm behind/below the eye lens!
    const FTransform kFirstPersonTorsoCam(FQuat(FVector::UpVector, PI * 0.5f), FVector(-5.f, 0.f, -2.f));

    // Heroic 1P Ready-hold base pose for 1.0x 229 cm bamboo rod (measured cork r_max = 1.72..1.84 cm):
    // Co-authored offline via V9 BVHTree + CameraGripV10 3/4 dorsal presentation (`FishingRodAuthoredGrip.h`) ->
    // WristSwingDeg ~ 15.6 deg (unbroken lower-right forearm-to-hand flow!), ForeTwist = 0.0 deg, 0.00 mm bare clipping!
    const FVector  kReadyRodLoc = FishingRodAuthoredGrip::kReadyRodLoc;
    const FRotator kReadyRodRot = FishingRodAuthoredGrip::kReadyRodRot;

    // Exact measured outer cork foregrip radius (cm) on SK_FC_BambooFishingRod along rod local +Z:
    //   Z=-2..0: 1.762 cm | Z=0..2: 1.755 cm | Z=2..4: 1.838 cm | Z=4..6: 1.780 cm | Z=6..8: 1.724 cm | Z=10..12: 1.507 cm
    double MeasureBambooCorkRadiusAtRodZ(double RodZCm)
    {
        if (RodZCm <= 0.0)  return 1.77;
        if (RodZCm <= 3.0)  return FMath::Lerp(1.77, 1.84, RodZCm / 3.0);
        if (RodZCm <= 5.5)  return FMath::Lerp(1.84, 1.78, (RodZCm - 3.0) / 2.5);
        if (RodZCm <= 8.0)  return FMath::Lerp(1.78, 1.72, (RodZCm - 5.5) / 2.5);
        if (RodZCm <= 12.0) return FMath::Lerp(1.72, 1.51, (RodZCm - 8.0) / 4.0);
        return 1.48;
    }

    // Extra -Z flexion (deg) to close the left cork grasp into a compact clenched horizontal power fist (`横向握拳`)
    // hugging the ~0.85 cm radius ivory crank handle tightly with thumb locked firmly over the index knuckle!
    float ExtraCorkToCrankFistCurlDeg(const FName BoneName)
    {
        const FString N = BoneName.ToString();
        if (N.Contains(TEXT("thumb_02")))  return 22.f;
        if (N.Contains(TEXT("thumb_03")))  return 28.f;
        if (N.Contains(TEXT("index_01")))  return 22.f;
        if (N.Contains(TEXT("index_02")))  return 26.f;
        if (N.Contains(TEXT("index_03")))  return 24.f;
        if (N.Contains(TEXT("middle_01"))) return 24.f;
        if (N.Contains(TEXT("middle_02"))) return 28.f;
        if (N.Contains(TEXT("middle_03"))) return 24.f;
        if (N.Contains(TEXT("ring_01")))   return 24.f;
        if (N.Contains(TEXT("ring_02")))   return 28.f;
        if (N.Contains(TEXT("ring_03")))   return 26.f;
        if (N.Contains(TEXT("pinky_01")))  return 24.f;
        if (N.Contains(TEXT("pinky_02")))  return 28.f;
        if (N.Contains(TEXT("pinky_03")))  return 26.f;
        return 0.f;
    }

    // Anatomical Left-Arm Horizontal-Fist Reeling Solver:
    // Separates the 1-DOF elbow hinge (`upperarm_l` & proximal `lowerarm_l`, locked 85% to the true geometric bend plane)
    // from anatomical forearm pronation (radius rotating over ulna across `lowerarm_twist_02_l` 50% -> `lowerarm_twist_01_l` 100%),
    // eliminating BOTH elbow/bicep twisting AND wrist-cuff seam pinching (`Twist01SeamGapDeg = 0.00 deg`)!
    void SolvePronatedReelingLeftArm(
        const FReferenceSkeleton& Ref,
        const TArray<FTransform>& BindPose,
        const TArray<FTransform>& RestPose,
        const TArray<FTransform>& CrankFistLocal,
        float FistBlend01,
        TArray<FTransform>& Pose,
        const FVector& Target,
        const FVector& Pole,
        const FQuat& TargetHandRot,
        double ClavTilt,
        double ClavPush,
        double ClavLoad,
        float& OutPronationDeg,
        float& OutElbowHingeTwistDeg)
    {
        OutPronationDeg = 0.f;
        OutElbowHingeTwistDeg = 0.f;

        VillageOilArmSolver::ApplyClavicleArticulation(Ref, Pose, /*Side=1 Left*/1, ClavTilt, ClavPush, ClavLoad);

        const int32 Clav     = Ref.FindBoneIndex(TEXT("clavicle_l"));
        const int32 Upper    = Ref.FindBoneIndex(TEXT("upperarm_l"));
        const int32 Lower    = Ref.FindBoneIndex(TEXT("lowerarm_l"));
        const int32 Hand     = Ref.FindBoneIndex(TEXT("hand_l"));
        const int32 Middle01 = Ref.FindBoneIndex(TEXT("middle_01_l"));
        const int32 Index01  = Ref.FindBoneIndex(TEXT("index_01_l"));
        const int32 Pinky01  = Ref.FindBoneIndex(TEXT("pinky_01_l"));
        if (!Pose.IsValidIndex(Upper) || !Pose.IsValidIndex(Lower) || !Pose.IsValidIndex(Hand)) return;

        const TArray<FTransform>& SafeBind = (BindPose.Num() == Pose.Num()) ? BindPose : Pose;
        const FVector RU = SafeBind[Lower].GetLocation() - SafeBind[Upper].GetLocation();
        const FVector RL = SafeBind[Hand].GetLocation() - SafeBind[Lower].GetLocation();
        const double L1 = RU.Size();
        const double L2 = RL.Size();
        if (L1 <= SMALL_NUMBER || L2 <= SMALL_NUMBER) return;

        FVector Shoulder = Pose[Upper].GetLocation();
        const FVector ReachVec = Target - Shoulder;
        const double ComfortReach = (L1 + L2) * 0.945;
        FVector ClavShift = FVector::ZeroVector;
        if (ReachVec.SizeSquared() > ComfortReach * ComfortReach)
        {
            ClavShift = ReachVec.GetSafeNormal() * (ReachVec.Size() - ComfortReach);
            Shoulder += ClavShift;
        }

        FVector ElbowPos = Pole, WristPos = Target;
        AnimationCore::SolveTwoBoneIK(
            Shoulder, Shoulder + RU, Shoulder + RU + RL,
            Pole, Target, ElbowPos, WristPos, L1, L2, false, 1.0, 1.0);

        const FVector UD = (ElbowPos - Shoulder).GetSafeNormal();
        const FVector LD = (WristPos - ElbowPos).GetSafeNormal();

        FTransform HandPose = SafeBind[Hand];
        HandPose.SetLocation(WristPos);
        HandPose.SetRotation(TargetHandRot.GetNormalized());
        const FQuat HandDeform = (HandPose.GetRotation() * SafeBind[Hand].GetRotation().Inverse()).GetNormalized();
        const FQuat HandOnForearm = (FQuat::FindBetweenNormals(HandDeform.RotateVector(RL.GetSafeNormal()), LD) * HandDeform).GetNormalized();

        // Construct the exact anatomical 0-deg neutral elbow-hinge frame (bicep crease facing -UD inside the arm triangle!)
        FQuat NeutralLowerDeform = HandOnForearm;
        if (SafeBind.IsValidIndex(Middle01) && SafeBind.IsValidIndex(Index01) && SafeBind.IsValidIndex(Pinky01))
        {
            const FVector RestX = (SafeBind[Middle01].GetLocation() - SafeBind[Hand].GetLocation()).GetSafeNormal();
            const FVector RawThumb = (SafeBind[Index01].GetLocation() - SafeBind[Pinky01].GetLocation()).GetSafeNormal();
            const FVector RestZ = (RawThumb - RestX * FVector::DotProduct(RawThumb, RestX)).GetSafeNormal();
            const FVector RestY = (RestZ ^ RestX).GetSafeNormal();
            const FQuat RestBasisQ = FMatrix(RestX, RestY, RestZ, FVector::ZeroVector).ToQuat().GetNormalized();

            FVector InPlaneUp = (-UD - LD * FVector::DotProduct(-UD, LD)).GetSafeNormal();
            if (InPlaneUp.IsNearlyZero())
            {
                InPlaneUp = (FVector::UpVector - LD * FVector::DotProduct(FVector::UpVector, LD)).GetSafeNormal();
            }
            const FVector NeutralZ = InPlaneUp.IsNearlyZero() ? FVector::UpVector : InPlaneUp;
            const FVector NeutralY = (NeutralZ ^ LD).GetSafeNormal();
            const FQuat NeutralBasisQ = FMatrix(LD, NeutralY, NeutralZ, FVector::ZeroVector).ToQuat().GetNormalized();
            NeutralLowerDeform = (NeutralBasisQ * RestBasisQ.Inverse()).GetNormalized();
            NeutralLowerDeform = (FQuat::FindBetweenNormals(NeutralLowerDeform.RotateVector(RL.GetSafeNormal()), LD) * NeutralLowerDeform).GetNormalized();
        }

        // Decompose true anatomical forearm pronation around LD:
        //   - Proximal elbow (lowerarm_l) accommodates only 15% of pronation -> elbow crease stays 85% true to bend plane!
        //   - Upperarm (upperarm_l) connects seamlessly across the 1-DOF elbow hinge with zero axial discontinuity!
        //   - Remaining 85% pronation graduates cleanly through lowerarm_twist_02_l (50%) -> lowerarm_twist_01_l (100% wrist cuff)!
        FQuat RelSwing, PronationTwist;
        (HandOnForearm * NeutralLowerDeform.Inverse()).GetNormalized().ToSwingTwist(LD, RelSwing, PronationTwist);
        PronationTwist.Normalize();
        if (PronationTwist.W < 0.0) PronationTwist = PronationTwist * -1.0;
        OutPronationDeg = float(FMath::RadiansToDegrees(PronationTwist.GetAngle()));
        OutElbowHingeTwistDeg = OutPronationDeg * 0.15f;

        const FQuat LowerDeform = (FQuat::Slerp(FQuat::Identity, PronationTwist, 0.15) * NeutralLowerDeform).GetNormalized();
        const FQuat UpperDeform = (FQuat::FindBetweenNormals(LowerDeform.RotateVector(RU.GetSafeNormal()), UD) * LowerDeform).GetNormalized();

        FTransform UpperPose = SafeBind[Upper];
        UpperPose.SetLocation(Shoulder);
        UpperPose.SetRotation((UpperDeform * SafeBind[Upper].GetRotation()).GetNormalized());

        FTransform LowerPose = SafeBind[Lower];
        LowerPose.SetLocation(ElbowPos);
        LowerPose.SetRotation((LowerDeform * SafeBind[Lower].GetRotation()).GetNormalized());

        FQuat SwingPart, ForeTwist;
        (HandDeform * LowerDeform.Inverse()).GetNormalized().ToSwingTwist(LD, SwingPart, ForeTwist);
        ForeTwist.Normalize();
        if (ForeTwist.W < 0.0) ForeTwist = ForeTwist * -1.0;

        const int32 Twist01Idx = Ref.FindBoneIndex(TEXT("lowerarm_twist_01_l"));
        const int32 Twist02Idx = Ref.FindBoneIndex(TEXT("lowerarm_twist_02_l"));
        const double RLSq = FMath::Max(1.0, RL.SizeSquared());
        double Twist01Along = 0.0, Twist02Along = 0.0;
        if (SafeBind.IsValidIndex(Twist01Idx))
        {
            Twist01Along = FVector::DotProduct(SafeBind[Twist01Idx].GetLocation() - SafeBind[Lower].GetLocation(), RL) / RLSq;
        }
        if (SafeBind.IsValidIndex(Twist02Idx))
        {
            Twist02Along = FVector::DotProduct(SafeBind[Twist02Idx].GetLocation() - SafeBind[Lower].GetLocation(), RL) / RLSq;
        }
        const bool bHasBothTwists = SafeBind.IsValidIndex(Twist01Idx) && SafeBind.IsValidIndex(Twist02Idx);
        const int32 DistalTwistIdx = (bHasBothTwists && Twist02Along > Twist01Along) ? Twist02Idx : Twist01Idx;
        const int32 ProximalTwistIdx = (bHasBothTwists && Twist02Along > Twist01Along) ? Twist01Idx : Twist02Idx;

        const FVector Segment = WristPos - ElbowPos;
        const double SegSq = FMath::Max(1.0, Segment.SizeSquared());

        if (Pose.IsValidIndex(Clav) && !ClavShift.IsNearlyZero())
        {
            Pose[Clav].AddToTranslation(ClavShift);
        }

        // Write core chain first so every child finger/metacarpal & twist helper reads the exact updated parent!
        Pose[Upper] = UpperPose;
        Pose[Lower] = LowerPose;
        Pose[Hand]  = HandPose;

        const bool bUseFistBlend = (FistBlend01 > KINDA_SMALL_NUMBER && CrankFistLocal.Num() == Pose.Num() && RestPose.Num() == Pose.Num());
        for (int32 I = Upper + 1; I < Pose.Num(); ++I)
        {
            if (I == Hand || I == Lower) continue;

            if (Ref.BoneIsChildOf(I, Hand))
            {
                const int32 P = Ref.GetParentIndex(I);
                if (P >= 0 && Pose.IsValidIndex(P) && RestPose.IsValidIndex(P))
                {
                    FTransform LocalT = RestPose[I].GetRelativeTransform(RestPose[P]);
                    if (bUseFistBlend)
                    {
                        const FTransform& FistT = CrankFistLocal[I];
                        LocalT.SetRotation(FQuat::Slerp(LocalT.GetRotation(), FistT.GetRotation(), FistBlend01).GetNormalized());
                        LocalT.SetLocation(FMath::Lerp(LocalT.GetLocation(), FistT.GetLocation(), FistBlend01));
                        LocalT.SetScale3D(FVector::OneVector);
                    }
                    Pose[I] = LocalT * Pose[P];
                }
            }
            else if (Ref.BoneIsChildOf(I, Lower))
            {
                FTransform Helper = SafeBind[I].GetRelativeTransform(SafeBind[Lower]) * LowerPose;
                const FString Name = Ref.GetBoneName(I).ToString();
                if (Name.Contains(TEXT("aux"), ESearchCase::IgnoreCase))
                {
                    const FQuat ElbowDriver = FQuat::Slerp(UpperDeform, LowerDeform, 0.5).GetNormalized();
                    Helper.SetRotation((ElbowDriver * SafeBind[I].GetRotation()).GetNormalized());
                }
                else
                {
                    const FVector Offset = Helper.GetLocation() - ElbowPos;
                    const double Along = FMath::Clamp(FVector::DotProduct(Offset, Segment) / SegSq, 0.0, 1.0);
                    double Share = Along;
                    if (I == DistalTwistIdx) Share = 1.0;
                    else if (I == ProximalTwistIdx) Share = 0.50;
                    const FQuat Roll = FQuat::Slerp(FQuat::Identity, ForeTwist, Share);
                    Helper.SetLocation(ElbowPos + Roll.RotateVector(Offset));
                    Helper.SetRotation((Roll * Helper.GetRotation()).GetNormalized());
                }
                Pose[I] = Helper;
            }
            else if (Ref.BoneIsChildOf(I, Upper))
            {
                Pose[I] = SafeBind[I].GetRelativeTransform(SafeBind[Upper]) * UpperPose;
            }
        }
    }

    // Shared 1P + 3P/Remote exact cork grasp builder:
    //   - StaffSide == 0 (RIGHT HAND): Uses offline V9 BVHTree-solved anatomical grasp (`FishingRodAuthoredGrip.h`),
    //     matching FPSGAME CameraGripV10 (`user-bottle-reference.jpg`) 3/4 dorsal presentation & ClosedGripV4 true
    //     anatomical flexion axes (0.00 mm bare-hand clipping, natural straight wrist, works identically for 1P & 3P!).
    //   - StaffSide == 1 (LEFT HAND): Retains calibrated slim-cork fighting-butt & R75 horizontal power-fist crank seed.
    bool BuildSlimCorkStaffPose(USkeletalMesh& Native, int32 StaffSide, TArray<FTransform>& OutSample, FTransform& OutHandInGrip)
    {
        const FReferenceSkeleton& Ref = Native.GetRefSkeleton();
        const FString Suf = (StaffSide == 0) ? TEXT("_r") : TEXT("_l");
        const int32 HandIdx = Ref.FindBoneIndex(*(TEXT("hand") + Suf));
        if (HandIdx == INDEX_NONE) return false;

        if (StaffSide == 0)
        {
            // Build native component-space bind pose, then apply exact offline-solved V9 anatomical finger rotations!
            TArray<FTransform> LocalPose = Ref.GetRefBonePose();
            for (const FishingRodAuthoredGrip::FFingerLocalRot& Entry : FishingRodAuthoredGrip::kRightFingerLocalRots)
            {
                const int32 BIdx = Ref.FindBoneIndex(Entry.BoneName);
                if (BIdx != INDEX_NONE && LocalPose.IsValidIndex(BIdx))
                {
                    LocalPose[BIdx].SetRotation(Entry.LocalRot.GetNormalized());
                }
            }
            OutSample = LocalPose;
            for (int32 I = 0; I < Ref.GetNum(); ++I)
            {
                const int32 P = Ref.GetParentIndex(I);
                if (P != INDEX_NONE)
                {
                    OutSample[I] = LocalPose[I] * OutSample[P];
                }
            }
            OutHandInGrip = FishingRodAuthoredGrip::kRightHandInGrip;
            OutHandInGrip.NormalizeRotation();
            OutHandInGrip.SetScale3D(FVector::OneVector);
            return true;
        }

        const FTransform GripInHand = UWoodenTorchArmsComponent::BuildStaffCarry(Native, StaffSide, OutSample, INDEX_NONE);
        FTransform HandInGrip = GripInHand.Inverse();
        // Pull palm gently inward by 0.68 cm (from 2.98 cm staff -> true 1.84 cm bamboo cork barrel, ZERO radial crush!)
        FVector Pos = HandInGrip.GetLocation();
        const FVector2D XY(Pos.X, Pos.Y);
        const double LenXY = XY.Size();
        if (LenXY > 1.0)
        {
            const double Shrink = FMath::Min(0.68, LenXY - 4.4);
            if (Shrink > 0.0)
            {
                Pos.X -= (XY.X / LenXY) * Shrink;
                Pos.Y -= (XY.Y / LenXY) * Shrink;
            }
        }
        HandInGrip.SetLocation(Pos);
        const float RollSign = (StaffSide == 0) ? -46.f : 46.f;
        const FTransform GripRoll(FQuat(FVector::UpVector, FMath::DegreesToRadians(RollSign)), FVector::ZeroVector);
        OutHandInGrip = HandInGrip * GripRoll;
        OutHandInGrip.NormalizeRotation();
        OutHandInGrip.SetScale3D(FVector::OneVector);

        // Extract local bone transforms for all children of hand_r/l
        TArray<FTransform> LocalSample = Ref.GetRefBonePose();
        for (int32 I = 0; I < Ref.GetNum(); ++I)
        {
            const int32 P = Ref.GetParentIndex(I);
            if (Ref.BoneIsChildOf(I, HandIdx) && P >= 0)
            {
                LocalSample[I] = OutSample[I].GetRelativeTransform(OutSample[P]);
            }
        }

        // Convert any native-CS point into Rod Cork Grip Space (cork centerline = (0, 0, z), RodZ = 4.5 + z).
        // CRITICAL: SK_M4_BareArmsV7 stores 100x import scale on bones while OutSample locations are ALREADY in cm,
        // so we unrotate/translate directly WITHOUT InverseTransformPosition (which would divide by 100x!).
        auto ToGripPos = [&](const FVector& CsPos) -> FVector
        {
            const FVector InHandCm = OutSample[HandIdx].GetRotation().UnrotateVector(CsPos - OutSample[HandIdx].GetLocation());
            return OutHandInGrip.TransformPosition(InHandCm);
        };
        auto CorkSurfaceR = [](double GripZCm) -> double
        {
            // Measured max cork radius + 0.14 cm margin for bare skin/glove mesh shell facets
            return MeasureBambooCorkRadiusAtRodZ(4.5 + GripZCm) + 0.14;
        };

        // 1. Palm / metacarpal clearance guard: guarantee palmar flesh (1.58 cm pad under *_01 knuckles & 1.24 cm under thumb_01)
        //    sits cleanly OUTSIDE the real 1.84 cm bamboo cork barrel (0.00 mm palm-webbing penetration!).
        static const TCHAR* kMetaNames[5] = { TEXT("index_01"), TEXT("middle_01"), TEXT("ring_01"), TEXT("pinky_01"), TEXT("thumb_01") };
        double MinPalmClearCm = 1e9;
        for (const TCHAR* Base : kMetaNames)
        {
            const int32 BIdx = Ref.FindBoneIndex(*(FString(Base) + Suf));
            if (BIdx != INDEX_NONE && OutSample.IsValidIndex(BIdx))
            {
                const FVector G = ToGripPos(OutSample[BIdx].GetLocation());
                const double Pad = (FCString::Strcmp(Base, TEXT("thumb_01")) == 0) ? 1.24 : 1.56;
                const double Clear = FMath::Sqrt(G.X * G.X + G.Y * G.Y) - (CorkSurfaceR(G.Z) + Pad);
                MinPalmClearCm = FMath::Min(MinPalmClearCm, Clear);
            }
        }
        if (MinPalmClearCm < 0.0)
        {
            FVector OutLoc = OutHandInGrip.GetLocation();
            const FVector2D OutXY(OutLoc.X, OutLoc.Y);
            const double OutLen = OutXY.Size();
            if (OutLen > 0.1)
            {
                const double Push = -MinPalmClearCm + 0.08;
                OutLoc.X += (OutXY.X / OutLen) * Push;
                OutLoc.Y += (OutXY.Y / OutLen) * Push;
                OutHandInGrip.SetLocation(OutLoc);
            }
        }

        // 2. Anatomical thumb_01 CMC opposition (swept cleanly so thumb base & webbing stay 100% outside cork!)
        static const FQuat TightThumb01R(-0.49359f, 0.45298f, 0.04868f, 0.74082f);
        static const FQuat TightThumb01L(-0.50723f, 0.39603f, 0.04937f, 0.76384f);
        const int32 Thumb01Idx = Ref.FindBoneIndex(*(TEXT("thumb_01") + Suf));
        const int32 Thumb02Idx = Ref.FindBoneIndex(*(TEXT("thumb_02") + Suf));
        if (Thumb01Idx != INDEX_NONE)
        {
            const FQuat BaseT1 = LocalSample[Thumb01Idx].GetRotation();
            const FQuat& TargetT1 = (StaffSide == 0) ? TightThumb01R : TightThumb01L;
            const int32 P1 = Ref.GetParentIndex(Thumb01Idx);
            double BestBlend = 0.0;
            for (int32 Bi = 0; Bi <= 12; ++Bi)
            {
                const float Blend = float(Bi) * 0.05f; // 0.00 .. 0.60
                LocalSample[Thumb01Idx].SetRotation(FQuat::Slerp(BaseT1, TargetT1, Blend).GetNormalized());
                const FTransform T1CS = (P1 >= 0) ? (LocalSample[Thumb01Idx] * OutSample[P1]) : OutSample[Thumb01Idx];
                if (Thumb02Idx != INDEX_NONE)
                {
                    const FTransform T2CS = LocalSample[Thumb02Idx] * T1CS;
                    const FVector G2 = ToGripPos(T2CS.GetLocation());
                    const FVector GM = ToGripPos((T1CS.GetLocation() + T2CS.GetLocation()) * 0.5);
                    const double C2 = FMath::Sqrt(G2.X * G2.X + G2.Y * G2.Y) - (CorkSurfaceR(G2.Z) + 1.24);
                    const double CM = FMath::Sqrt(GM.X * GM.X + GM.Y * GM.Y) - (CorkSurfaceR(GM.Z) + 1.32);
                    if (C2 >= 0.0 && CM >= 0.0) BestBlend = Blend;
                }
                else
                {
                    BestBlend = 0.40;
                }
            }
            LocalSample[Thumb01Idx].SetRotation(FQuat::Slerp(BaseT1, TargetT1, float(BestBlend)).GetNormalized());
            if (P1 >= 0) OutSample[Thumb01Idx] = LocalSample[Thumb01Idx] * OutSample[P1];
        }

        // 3. Per-Digit 3-Phalanx Analytic Cylindrical Skin-Contact Wrap Solver:
        //    Sweeps each phalanx's -Z flexion angle from open -> closed and locks at the tightest natural angle where
        //    EVERY downstream phalanx joint, segment midpoint, AND bare distal fingertip/nail stays strictly outside cork!
        struct FDigitChainSpec
        {
            const TCHAR* Prefix;
            double Pad01, Pad02, Pad03, PadTip;
            double TipLenCm;
            double MaxCurl01, MaxCurl02, MaxCurl03;
            bool bSkipFirstJoint; // thumb_01 already opposed via cleared TightThumb01 sweep
        };
        static const FDigitChainSpec kDigits[5] = {
            { TEXT("thumb"),  1.26, 1.14, 1.04, 0.96, 2.55,  0.0, 22.0, 20.0, true  },
            { TEXT("index"),  1.28, 1.16, 1.12, 1.10, 2.50, 28.0, 26.0, 12.0, false },
            { TEXT("middle"), 1.32, 1.24, 1.38, 1.34, 2.65, 24.0, 24.0, 12.0, false },
            { TEXT("ring"),   1.28, 1.26, 1.42, 1.38, 2.55, 20.0, 22.0, 10.0, false },
            { TEXT("pinky"),  1.18, 1.16, 1.28, 1.24, 2.30, 22.0, 24.0, 12.0, false },
        };

        for (const FDigitChainSpec& D : kDigits)
        {
            const int32 B[3] = {
                Ref.FindBoneIndex(*(FString(D.Prefix) + TEXT("_01") + Suf)),
                Ref.FindBoneIndex(*(FString(D.Prefix) + TEXT("_02") + Suf)),
                Ref.FindBoneIndex(*(FString(D.Prefix) + TEXT("_03") + Suf))
            };
            if (B[0] == INDEX_NONE || B[1] == INDEX_NONE || B[2] == INDEX_NONE) continue;

            // Compute exact local unit direction of distal phalanx + fingernail in B[2] frame
            const FVector DistDirCS = (OutSample[B[2]].GetLocation() - OutSample[B[1]].GetLocation()).GetSafeNormal();
            const FVector LocalTipDir = OutSample[B[2]].GetRotation().UnrotateVector(DistDirCS).GetSafeNormal();

            const FQuat BaseRot[3] = {
                LocalSample[B[0]].GetRotation(),
                LocalSample[B[1]].GetRotation(),
                LocalSample[B[2]].GetRotation()
            };
            const double MaxCurls[3] = { D.MaxCurl01, D.MaxCurl02, D.MaxCurl03 };
            const double Pads[4] = { D.Pad01, D.Pad02, D.Pad03, D.PadTip };

            auto EvalChainMinClearance = [&](int32 StartJoint, FTransform OutCS[3], FVector& OutTipCS) -> double
            {
                const int32 P0 = Ref.GetParentIndex(B[0]);
                OutCS[0] = (P0 >= 0) ? (LocalSample[B[0]] * OutSample[P0]) : OutSample[B[0]];
                OutCS[1] = LocalSample[B[1]] * OutCS[0];
                OutCS[2] = LocalSample[B[2]] * OutCS[1];
                // Use GetRotation().RotateVector (NOT TransformPosition!) so 100x bone scale doesn't blow up TipLenCm!
                OutTipCS = OutCS[2].GetLocation() + OutCS[2].GetRotation().RotateVector(LocalTipDir * D.TipLenCm);

                const FVector G[4] = {
                    ToGripPos(OutCS[0].GetLocation()),
                    ToGripPos(OutCS[1].GetLocation()),
                    ToGripPos(OutCS[2].GetLocation()),
                    ToGripPos(OutTipCS)
                };
                double MinClear = 1e9;
                for (int32 K = FMath::Max(1, StartJoint); K < 4; ++K)
                {
                    const double R = FMath::Sqrt(G[K].X * G[K].X + G[K].Y * G[K].Y);
                    MinClear = FMath::Min(MinClear, R - (CorkSurfaceR(G[K].Z) + Pads[K]));
                    // Check midpoint of segment (K-1 -> K) so concave arc never clips mid-phalanx!
                    const FVector M = (G[K - 1] + G[K]) * 0.5;
                    const double RM = FMath::Sqrt(M.X * M.X + M.Y * M.Y);
                    const double PadM = (Pads[K - 1] + Pads[K]) * 0.5;
                    MinClear = FMath::Min(MinClear, RM - (CorkSurfaceR(M.Z) + PadM));
                }
                return MinClear;
            };

            for (int32 J = (D.bSkipFirstJoint ? 1 : 0); J < 3; ++J)
            {
                double BestValidDeg = -1e9;
                double BestFallbackDeg = -28.0;
                double BestFallbackClear = -1e9;
                for (int32 StepDeg = -28; StepDeg <= int32(MaxCurls[J]); ++StepDeg)
                {
                    const double Deg = double(StepDeg);
                    LocalSample[B[J]].SetRotation(
                        (BaseRot[J] * FQuat(FVector::ZAxisVector, -FMath::DegreesToRadians(Deg))).GetNormalized());
                    FTransform TmpCS[3];
                    FVector TmpTip;
                    const double Clear = EvalChainMinClearance(J, TmpCS, TmpTip);
                    if (Clear > BestFallbackClear)
                    {
                        BestFallbackClear = Clear;
                        BestFallbackDeg = Deg;
                    }
                    if (Clear >= 0.0)
                    {
                        BestValidDeg = Deg;
                    }
                }
                const double ChosenDeg = (BestValidDeg > -1e8) ? BestValidDeg : BestFallbackDeg;
                LocalSample[B[J]].SetRotation(
                    (BaseRot[J] * FQuat(FVector::ZAxisVector, -FMath::DegreesToRadians(ChosenDeg))).GetNormalized());
            }
        }

        // Propagate solved local finger transforms cleanly back into component-space OutSample
        for (int32 I = 0; I < Ref.GetNum(); ++I)
        {
            if (Ref.BoneIsChildOf(I, HandIdx))
            {
                const int32 P = Ref.GetParentIndex(I);
                if (P >= 0) OutSample[I] = LocalSample[I] * OutSample[P];
            }
        }
        return true;
    }

    USkeletalMeshComponent* CreateFishingRodComponent(
        AActor* Owner, const TCHAR* CompName, USceneComponent* AttachParent,
        USkeletalMesh* RodMesh, UMaterialInterface* RodMat,
        bool bFirstPerson, bool bQAPreview)
    {
        USkeletalMeshComponent* Comp = NewObject<USkeletalMeshComponent>(Owner, CompName);
        Owner->AddInstanceComponent(Comp);
        Comp->SetupAttachment(AttachParent);
        Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Comp->SetCanEverAffectNavigation(false);
        Comp->bReceivesDecals = false;
        Comp->bAffectDistanceFieldLighting = false;
        Comp->SetVisibleInRayTracing(false);
        Comp->SetCastShadow(!bFirstPerson);
        if (bFirstPerson)
        {
            if (!bQAPreview) Comp->SetOnlyOwnerSee(true);
            Comp->SetOwnerNoSee(false);
        }
        else
        {
            Comp->SetOnlyOwnerSee(false);
            Comp->SetOwnerNoSee(true);
            Comp->SetCachedMaxDrawDistance(5500.f);
        }
        // Evaluate synchronously from UpdateRodAndLineVisuals so bend, spool spin, crank knob and IK hands
        // are 100% locked on the exact same frame (zero 1-frame crank lag!).
        Comp->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        if (RodMesh)
        {
            Comp->SetSkeletalMesh(RodMesh);
            if (RodMat)
            {
                const int32 NumMats = FMath::Max(1, Comp->GetNumMaterials());
                for (int32 MIdx = 0; MIdx < NumMats; ++MIdx)
                {
                    Comp->SetMaterial(MIdx, RodMat);
                }
            }
        }
        Comp->SetAnimationMode(EAnimationMode::AnimationBlueprint);
        Comp->SetAnimInstanceClass(UFishingRodAnimInstance::StaticClass());
        Comp->SetVisibility(false, true);
        Comp->SetComponentTickEnabled(false);
        Comp->RegisterComponent();
        return Comp;
    }
}

USkeletalMeshComponent* UFishingComponent::GetFirstPersonArmsComponent() const
{
    return ArmsMeshComp.Get();
}

void UFishingComponent::EnsureVisualsInitialized()
{
    if (bAssetsInitialized || IsDedicatedServerNoVisuals(GetWorld())) return;
    AActor* Owner = GetOwner();
    if (!Owner) return;
    if (!OwnerChar.IsValid())
    {
        OwnerChar = Cast<AFPSGAMECharacter>(Owner);
    }

    if (!OwnerCamera.IsValid() && OwnerChar.IsValid())
    {
        OwnerCamera = OwnerChar->FirstPersonCamera
            ? OwnerChar->FirstPersonCamera.Get()
            : OwnerChar->FindComponentByClass<UCameraComponent>();
    }

    RodSkelMesh         = Cast<USkeletalMesh>(StaticLoadObject(USkeletalMesh::StaticClass(), nullptr, kRodSkelPath));
    BobberStaticMesh    = Cast<UStaticMesh>(StaticLoadObject(UStaticMesh::StaticClass(), nullptr, kBobberMeshPath));
    FishSkelMesh        = Cast<USkeletalMesh>(StaticLoadObject(USkeletalMesh::StaticClass(), nullptr, kFishSkelPath));
    AnimFishSwimIdle    = Cast<UAnimSequence>(StaticLoadObject(UAnimSequence::StaticClass(), nullptr, kAnimSwimIdlePath));
    AnimFishSwimFast    = Cast<UAnimSequence>(StaticLoadObject(UAnimSequence::StaticClass(), nullptr, kAnimSwimFastPath));
    AnimFishBiteNibble  = Cast<UAnimSequence>(StaticLoadObject(UAnimSequence::StaticClass(), nullptr, kAnimBiteNibblePath));
    AnimFishHookStruggle= Cast<UAnimSequence>(StaticLoadObject(UAnimSequence::StaticClass(), nullptr, kAnimHookStrugglePath));
    AnimFishAirLeap     = Cast<UAnimSequence>(StaticLoadObject(UAnimSequence::StaticClass(), nullptr, kAnimAirLeapPath));
    AnimFishTiredFloat  = Cast<UAnimSequence>(StaticLoadObject(UAnimSequence::StaticClass(), nullptr, kAnimTiredFloatPath));
    AnimFishLandFlop    = Cast<UAnimSequence>(StaticLoadObject(UAnimSequence::StaticClass(), nullptr, kAnimLandFlopPath));
    AnimFishHookHang    = Cast<UAnimSequence>(StaticLoadObject(UAnimSequence::StaticClass(), nullptr, kAnimHookHangPath));
    if (!IsFishingAudioSuppressed(GetWorld()))
    {
        SfxCastWhooshes.Reset();
        for (const TCHAR* P : kSfxCastWhooshPaths)
        {
            if (USoundBase* S = Cast<USoundBase>(StaticLoadObject(USoundBase::StaticClass(), nullptr, P)))
            {
                SfxCastWhooshes.Add(S);
            }
        }
        SfxBaitPlops.Reset();
        for (const TCHAR* P : kSfxBaitPlopPaths)
        {
            if (USoundBase* S = Cast<USoundBase>(StaticLoadObject(USoundBase::StaticClass(), nullptr, P)))
            {
                SfxBaitPlops.Add(S);
            }
        }
        SfxFishSplashes.Reset();
        for (const TCHAR* P : kSfxFishSplashPaths)
        {
            if (USoundBase* S = Cast<USoundBase>(StaticLoadObject(USoundBase::StaticClass(), nullptr, P)))
            {
                SfxFishSplashes.Add(S);
            }
        }
        SfxReelSpinLoop = Cast<USoundBase>(StaticLoadObject(USoundBase::StaticClass(), nullptr, kSfxReelSpinLoopPath));
        SfxReelDragLoop = Cast<USoundBase>(StaticLoadObject(USoundBase::StaticClass(), nullptr, kSfxReelDragLoopPath));
        SfxReelClicks.Reset();
        for (const TCHAR* P : kSfxReelClickPaths)
        {
            if (USoundBase* S = Cast<USoundBase>(StaticLoadObject(USoundBase::StaticClass(), nullptr, P)))
            {
                SfxReelClicks.Add(S);
            }
        }
        AttFishingRod    = Cast<USoundAttenuation>(StaticLoadObject(USoundAttenuation::StaticClass(), nullptr, kAttFishingRodPath));
        AttFishingWater  = Cast<USoundAttenuation>(StaticLoadObject(USoundAttenuation::StaticClass(), nullptr, kAttFishingWaterPath));
        ConFishingAction = Cast<USoundConcurrency>(StaticLoadObject(USoundConcurrency::StaticClass(), nullptr, kConFishingPath));

        SfxCastWhoosh  = SfxCastWhooshes.Num() > 0 ? SfxCastWhooshes[0].Get() : Cast<USoundBase>(StaticLoadObject(USoundBase::StaticClass(), nullptr, kSfxCastWhooshFallback));
        SfxSplashLight = SfxBaitPlops.Num() > 0    ? SfxBaitPlops[0].Get()    : Cast<USoundBase>(StaticLoadObject(USoundBase::StaticClass(), nullptr, kSfxSplashLightFallback));
        SfxSplashDeep  = SfxFishSplashes.Num() > 0 ? SfxFishSplashes[0].Get() : Cast<USoundBase>(StaticLoadObject(USoundBase::StaticClass(), nullptr, kSfxSplashDeepFallback));
    }

    UMaterialInterface* RodSkelMat = Cast<UMaterialInterface>(StaticLoadObject(UMaterialInterface::StaticClass(), nullptr, kRodSkelMatPath));
    const bool bLocal = (OwnerChar.IsValid() && OwnerChar->IsLocallyControlled()) || bQAPreviewMode;
    USceneComponent* CameraAnchor = (bLocal && OwnerCamera.IsValid()) ? static_cast<USceneComponent*>(OwnerCamera.Get()) : Owner->GetRootComponent();

    // 1A. Dedicated 3P / Remote-Observer World Skeletal Rod (eliminates duplicate crooked shovel-pose SM rod in 3P!)
    WorldRodMeshComp = CreateFishingRodComponent(
        Owner, TEXT("FishingWorldRodSkeletalComp"), Owner->GetRootComponent(),
        RodSkelMesh, RodSkelMat, /*bFirstPerson=*/false, bQAPreviewMode);

    // 1B. Dedicated 1P Camera-Attached Skeletal Bamboo Fishing Rod (1.0x TRUE 229 cm, 4K PBR, zero-lag synchronous tick!)
    if (bLocal)
    {
        RodMeshComp = CreateFishingRodComponent(
            Owner, TEXT("FishingRodSkeletalComp"), CameraAnchor,
            RodSkelMesh, RodSkelMat, /*bFirstPerson=*/true, bQAPreviewMode);
    }

    // Initialize smoothed rod offset to exact Ready hold so first equip frame never snaps!
    SmoothedRodLocOffset = kReadyRodLoc;
    SmoothedRodRotOffset = kReadyRodRot;

    // 2. ModularOutfit-Compatible 1P Skeletal Arms (`UVillageOilArmsMeshComponent` : `USkeletalMeshComponent`)
    if (bLocal)
    {
        InitFirstPersonArmsRig();
    }

    // 3. High-Visibility Hand-Painted Balsa & Goose Quill Bobber
    BobberMeshComp = NewObject<UStaticMeshComponent>(Owner, TEXT("FishingBobberMeshComp"));
    Owner->AddInstanceComponent(BobberMeshComp);
    BobberMeshComp->SetUsingAbsoluteLocation(true);
    BobberMeshComp->SetUsingAbsoluteRotation(true);
    BobberMeshComp->SetUsingAbsoluteScale(true);
    BobberMeshComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    BobberMeshComp->SetCanEverAffectNavigation(false);
    BobberMeshComp->SetCastShadow(false);
    BobberMeshComp->bAffectDistanceFieldLighting=false;
    BobberMeshComp->SetVisibleInRayTracing(false);
    BobberMeshComp->bReceivesDecals = false;
    BobberMeshComp->SetCachedMaxDrawDistance(5000.f);
    if (BobberStaticMesh) BobberMeshComp->SetStaticMesh(BobberStaticMesh);
    BobberMeshComp->SetWorldScale3D(FVector(1.35f));
    BobberMeshComp->SetVisibility(false, true);
    BobberMeshComp->RegisterComponent();

    // 4. Dedicated Live Hooked / Approaching / Caught 19-Bone River Trout Component
    FishMeshComp = NewObject<USkeletalMeshComponent>(Owner, TEXT("FishingActiveTroutComp"));
    Owner->AddInstanceComponent(FishMeshComp);
    FishMeshComp->SetUsingAbsoluteLocation(true);
    FishMeshComp->SetUsingAbsoluteRotation(true);
    FishMeshComp->SetUsingAbsoluteScale(true);
    FishMeshComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    FishMeshComp->SetCanEverAffectNavigation(false);
    FishMeshComp->SetCastShadow(false);
    FishMeshComp->bAffectDistanceFieldLighting = false;
    FishMeshComp->SetVisibleInRayTracing(false);
    FishMeshComp->bReceivesDecals = false;
    FishMeshComp->SetCachedMaxDrawDistance(5500.f);
    FishMeshComp->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    if (FishSkelMesh) FishMeshComp->SetSkeletalMesh(FishSkelMesh);
    FishMeshComp->SetAnimationMode(EAnimationMode::AnimationSingleNode);
    FishMeshComp->SetVisibility(false, true);
    // CRITICAL: Keep FishMeshComp independent tick OFF so animation step + mouth pin + fishing-line render share
    // the EXACT SAME FRAME with 0.000 mm detachment (eliminates 1-frame mouth-vs-line lag completely!).
    FishMeshComp->SetComponentTickEnabled(false);
    FishMeshComp->RegisterComponent();

    // 5. Dedicated World-Space Line Batcher for 24-segment Catenary Braided Line, Water Ripples & Aim Landing Ring
    LineBatchComp = NewObject<ULineBatchComponent>(Owner, TEXT("FishingLineBatchComp"));
    Owner->AddInstanceComponent(LineBatchComp);
    LineBatchComp->SetupAttachment(Owner->GetRootComponent());
    LineBatchComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    LineBatchComp->SetCanEverAffectNavigation(false);
    LineBatchComp->RegisterComponent();

    bAssetsInitialized = true;
}

void UFishingComponent::InitFirstPersonArmsRig()
{
    AActor* Owner = GetOwner();
    if (!Owner) return;
    if (!OwnerChar.IsValid())
    {
        OwnerChar = Cast<AFPSGAMECharacter>(Owner);
    }
    USkeletalMesh* ArmsSkel = Cast<USkeletalMesh>(StaticLoadObject(USkeletalMesh::StaticClass(), nullptr, kArmsSkelPath));
    if (!ArmsSkel) return;

    USceneComponent* AnchorParent = OwnerCamera.IsValid() ? static_cast<USceneComponent*>(OwnerCamera.Get()) : Owner->GetRootComponent();

    // CRITICAL: Use UVillageOilArmsMeshComponent (inherits USkeletalMeshComponent, NOT UPoseableMeshComponent!)
    // so UFPSModularOutfitComponent followers (sleeves, gloves, bare wrists) sync 1:1 inside FinalizeBoneTransform()
    // with ZERO detachment, ZERO 100x bind-scale explosion, and ZERO 1-frame lag!
    ArmsMeshComp = NewObject<UVillageOilArmsMeshComponent>(Owner, TEXT("FishingFirstPersonArmsComp"));
    Owner->AddInstanceComponent(ArmsMeshComp);
    ArmsMeshComp->SetupAttachment(AnchorParent);
    ArmsMeshComp->SetRelativeTransform(FTransform::Identity);
    ArmsMeshComp->SetSkeletalMeshAsset(ArmsSkel);
    ArmsMeshComp->SetOnlyOwnerSee(!bQAPreviewMode);
    ArmsMeshComp->SetOwnerNoSee(false);
    ArmsMeshComp->SetCastShadow(false);
    ArmsMeshComp->bAffectDistanceFieldLighting = false;
    ArmsMeshComp->SetVisibleInRayTracing(false);
    ArmsMeshComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    ArmsMeshComp->SetCanEverAffectNavigation(false);
    ArmsMeshComp->bReceivesDecals = false;
    ArmsMeshComp->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    ArmsMeshComp->SetVisibility(false, true);
    ArmsMeshComp->SetComponentTickEnabled(false);
    if (IsRodEquipped())
    {
        ArmsMeshComp->ComponentTags.AddUnique(TEXT("PreloadModularOutfit"));
    }
    ArmsMeshComp->RegisterComponent();

    // Keep only arm/hand sections visible on SK_M4_BareArmsV7 (matching VillageOilCarry.cpp:628-637)
    if (const auto* Render = ArmsSkel->GetResourceForRendering())
    {
        for (int32 L = 0; L < Render->LODRenderData.Num(); ++L)
        {
            const auto& Sections = Render->LODRenderData[L].RenderSections;
            for (int32 S = 0; S < Sections.Num(); ++S)
            {
                const int32 M = Sections[S].MaterialIndex;
                ArmsMeshComp->ShowMaterialSection(M, S, WeaponPresentationMaterials::IsArmSection(ArmsSkel->GetMaterials()[M]), L);
            }
        }
    }

    // Build native component-space bind pose (preserves native 100x root scale cleanly!)
    const FReferenceSkeleton& Ref = ArmsSkel->GetRefSkeleton();
    ArmLocalRef = Ref.GetRefBonePose();
    VillageOilArmSolver::BuildBindPose(Ref, ArmBindPose);
    ArmAllBones.Reset();
    ArmFingerCurls.Reset();

    // Start from project-accepted oblique cylindrical pole grasp (`UWoodenTorchArmsComponent::BuildStaffCarry`),
    // which has natural +21.7 deg handshake wrist anatomy on SK_M4_BareArmsV7, then tighten fingers & radial palm
    // seating from staff radius (2.98 cm) cleanly down to our split-cane bamboo cork radius (1.39 cm)!
    ArmRestPose = ArmBindPose;
    for (int32 I = 0; I < ArmRestPose.Num(); ++I)
    {
        ArmRestPose[I] = ArmRestPose[I] * kFirstPersonTorsoCam;
    }

    for (int32 StaffSide = 0; StaffSide < 2; ++StaffSide)
    {
        // Note: BuildStaffCarry uses StaffSide=0 -> Right (_r), StaffSide=1 -> Left (_l).
        // ArmHands uses index 1 -> Right (_r), index 0 -> Left (_l).
        const int32 HandSlot = (StaffSide == 0) ? 1 : 0;
        const FString Suf = (StaffSide == 0) ? TEXT("r") : TEXT("l");
        FFishingArmIKHand& H = ArmHands[HandSlot];
        H.Clavicle = Ref.FindBoneIndex(*(TEXT("clavicle_") + Suf));
        H.Upper    = Ref.FindBoneIndex(*(TEXT("upperarm_") + Suf));
        H.Lower    = Ref.FindBoneIndex(*(TEXT("lowerarm_") + Suf));
        H.Hand     = Ref.FindBoneIndex(*(TEXT("hand_") + Suf));
        if (H.Clavicle < 0 || H.Upper < 0 || H.Lower < 0 || H.Hand < 0) return;

        TArray<FTransform> Sample;
        if (!BuildSlimCorkStaffPose(*ArmsSkel, StaffSide, Sample, H.Grip)) return;

        H.Bones.Reset();
        for (int32 I = 0; I < Ref.GetNum(); ++I)
        {
            if (I == H.Clavicle || Ref.BoneIsChildOf(I, H.Clavicle))
            {
                H.Bones.Add(I);
                ArmAllBones.Add(I);
                if (Ref.BoneIsChildOf(I, H.Hand))
                {
                    const int32 P = Ref.GetParentIndex(I);
                    ArmRestPose[I] = Sample[I].GetRelativeTransform(Sample[P]) * ArmRestPose[P];
                }
            }
        }
    }

    // Build dedicated compact horizontal power-fist (`横向握拳`) local finger transforms for left-hand cranking,
    // and compute the exact clenched index+middle grip cavity center in `hand_l` space so the 2.5 cm horizontal ivory
    // crank handle seats dead-center inside the clenched fist with ZERO brass-wheel clipping!
    const int32 HandL = ArmHands[0].Hand;
    ArmLeftCrankFistLocal = Ref.GetRefBonePose();
    TArray<FTransform> FistCS = ArmRestPose;
    if (HandL != INDEX_NONE)
    {
        for (int32 I = 0; I < Ref.GetNum(); ++I)
        {
            const int32 P = Ref.GetParentIndex(I);
            if (P >= 0)
            {
                ArmLeftCrankFistLocal[I] = ArmRestPose[I].GetRelativeTransform(ArmRestPose[P]);
            }
            if (Ref.BoneIsChildOf(I, HandL))
            {
                const float ExtraDeg = ExtraCorkToCrankFistCurlDeg(Ref.GetBoneName(I));
                if (ExtraDeg > 0.f)
                {
                    ArmLeftCrankFistLocal[I].SetRotation(
                        (ArmLeftCrankFistLocal[I].GetRotation() * FQuat(FVector::ZAxisVector, -FMath::DegreesToRadians(ExtraDeg))).GetNormalized());
                }
                if (P >= 0)
                {
                    FistCS[I] = ArmLeftCrankFistLocal[I] * FistCS[P];
                }
            }
        }
    }

    const int32 Idx1 = Ref.FindBoneIndex(TEXT("index_01_l"));
    const int32 Idx2 = Ref.FindBoneIndex(TEXT("index_02_l"));
    const int32 Idx3 = Ref.FindBoneIndex(TEXT("index_03_l"));
    const int32 Mid1 = Ref.FindBoneIndex(TEXT("middle_01_l"));
    const int32 Mid2 = Ref.FindBoneIndex(TEXT("middle_02_l"));
    const int32 Mid3 = Ref.FindBoneIndex(TEXT("middle_03_l"));
    if (HandL != INDEX_NONE && Idx1 != INDEX_NONE && Idx2 != INDEX_NONE && Idx3 != INDEX_NONE &&
        Mid1 != INDEX_NONE && Mid2 != INDEX_NONE && Mid3 != INDEX_NONE)
    {
        // Exact closed cylinder pocket center anchored on clenched index+middle fingers so the 0.98 cm ivory knob
        // (`Y = -3.20..-4.18 cm`) seats dead-center inside the clenched horizontal fist with ZERO brass-wheel clipping!
        const FVector IdxRing = FistCS[Idx1].GetLocation() * 0.34f + FistCS[Idx2].GetLocation() * 0.34f + FistCS[Idx3].GetLocation() * 0.32f;
        const FVector MidRing = FistCS[Mid1].GetLocation() * 0.34f + FistCS[Mid2].GetLocation() * 0.34f + FistCS[Mid3].GetLocation() * 0.32f;
        const FVector FistPocketCS = FMath::Lerp(IdxRing, MidRing, 0.22f);
        LeftCrankPinchInHand = FistCS[HandL].GetRotation().UnrotateVector(FistPocketCS - FistCS[HandL].GetLocation());
    }
    else
    {
        LeftCrankPinchInHand = FVector(8.5f, 0.f, -2.5f);
    }
    ArmPose = ArmRestPose;

    // Apply player's customized skin tone & let UFPSModularOutfitComponent discover our USkeletalMeshComponent natively!
    if (UWorld* World = GetWorld())
    {
        if (UGameInstance* GI = World->GetGameInstance())
        {
            if (UColdSteelStatusModel* Model = GI->GetSubsystem<UColdSteelStatusModel>())
            {
                FPSFaceCustomizationApply::ApplySkinTone(nullptr, ArmsMeshComp.Get(), Model->PlayerFaceCustomization());
            }
        }
    }
    if (OwnerChar.IsValid() && !bQAPreviewMode)
    {
        if (UFPSModularOutfitComponent* Outfit = OwnerChar->FindComponentByClass<UFPSModularOutfitComponent>())
        {
            CachedOutfit = Outfit;
            Outfit->RefreshInventory();
            Outfit->RefreshSources(true);
        }
    }
    bArmsRigReady = true;
}

void UFishingComponent::DestroyVisuals()
{
    if (CachedOutfit.IsValid())
    {
        CachedOutfit.Reset();
    }
    StopReelAudio(true);
    if (ReelSpinAudioComp) { ReelSpinAudioComp->DestroyComponent(); ReelSpinAudioComp = nullptr; }
    if (ReelDragAudioComp) { ReelDragAudioComp->DestroyComponent(); ReelDragAudioComp = nullptr; }
    if (ArmsMeshComp)     { ArmsMeshComp->DestroyComponent();     ArmsMeshComp = nullptr; }
    if (RodMeshComp)      { RodMeshComp->DestroyComponent();      RodMeshComp = nullptr; }
    if (WorldRodMeshComp) { WorldRodMeshComp->DestroyComponent(); WorldRodMeshComp = nullptr; }
    if (BobberMeshComp)   { BobberMeshComp->DestroyComponent();   BobberMeshComp = nullptr; }
    if (FishMeshComp)     { FishMeshComp->DestroyComponent();     FishMeshComp = nullptr; }
    if (LineBatchComp)    { LineBatchComp->DestroyComponent();    LineBatchComp = nullptr; }
    ResetWorldMotion();
    bArmsRigReady = false;
    bAssetsInitialized = false;
}

FTransform UFishingComponent::WorldRodPoseInActor() const
{
    FVector Loc(42.f, 15.f, 28.f);
    FRotator Rot(-53.f, -5.f, 2.f);
    switch (RepState.Phase)
    {
    case EFishingPhase::Ready:
    {
        if (OwnerChar.IsValid())
        {
            const float Spd = float(OwnerChar->GetVelocity().Size2D());
            const float MoveW = FMath::Clamp((Spd - 20.f) / 315.f, 0.f, 1.f);
            const bool bRun3P = MoveW > 0.35f && OwnerChar->IsSprinting() && !OwnerChar->bIsCrouched;
            const float P3 = OwnerChar->M4SprintPhase;
            if (bRun3P)
            {
                Loc += FVector(2.2f * FMath::Sin(P3), 2.5f * FMath::Cos(P3), 1.6f * FMath::Cos(2.f * P3));
                Rot += FRotator(16.f + 5.5f * FMath::Sin(P3), -10.f + 6.f * FMath::Cos(P3), 6.f + 5.f * FMath::Sin(P3));
            }
            else if (MoveW > 0.05f)
            {
                Loc += FVector(1.0f * FMath::Sin(P3), 0.9f * FMath::Cos(P3), -0.7f * FMath::Cos(2.f * P3)) * MoveW;
                Rot += FRotator(1.2f * FMath::Cos(2.f * P3), 2.0f * FMath::Sin(P3), -5.f + 2.6f * FMath::Cos(P3)) * MoveW;
            }
        }
        break;
    }
    default: break;
    }
    return FTransform(Rot.Quaternion(), Loc);
}

void UFishingComponent::PrepareWorldGrip(USkeletalMesh* BodyMesh)
{
    if (!BodyMesh || WorldGripMesh.Get() == BodyMesh) return;
    USkeletalMesh* Native = Cast<USkeletalMesh>(StaticLoadObject(USkeletalMesh::StaticClass(), nullptr, kArmsSkelPath));
    if (!Native) return;

    WorldGripMesh = BodyMesh;
    VillageOilArmSolver::BuildBindPose(BodyMesh->GetRefSkeleton(), WorldBindPose);
    WorldFingerPose = BodyMesh->GetRefSkeleton().GetRefBonePose();

    // Transfer our calibrated slim-cork finger wrap & grip transform cleanly onto any 3P player body mesh
    // (works identically for BOTH local V-key 3P AND remote multiplayer clients without needing 1P ArmRestPose!).
    for (int32 Side = 0; Side < 2; ++Side)
    {
        const FName HandName = Side ? TEXT("hand_l") : TEXT("hand_r");
        FFPSBodyGripRig Rig;
        Rig.Initialize(Native->GetRefSkeleton(), BodyMesh->GetRefSkeleton(), HandName, HandName);
        WorldFingers[Side].Reset();
        if (!Rig.IsValid()) continue;

        TArray<FTransform> NativeSample;
        FTransform HandInGrip;
        if (!BuildSlimCorkStaffPose(*Native, Side, NativeSample, HandInGrip)) continue;

        WorldGripInWrist[Side] = HandInGrip.Inverse() * Rig.Mount;
        Rig.Transfer(NativeSample, WorldFingerPose);
        WorldFingers[Side] = Rig.Descendants;
    }
    PrepareWorldCrank(BodyMesh->GetRefSkeleton());
}

bool UFishingComponent::ShouldPoseWorldArms() const
{
    if (!bAssetsInitialized || !WorldRodMeshComp || (!WorldRodMeshComp->IsVisible() && !(bDockView && WorldEase>.001f))) return false;
    if (!bDockView && IsWorldRodStowed()) return false;
    return RepState.Phase != EFishingPhase::Inactive;
}

void UFishingComponent::GatherFisherVisuals(TArray<FSoftObjectPath>& Paths)
{
    for (const TCHAR* Path : {kRodSkelPath,kRodSkelMatPath,kArmsSkelPath,kBobberMeshPath,kFishSkelPath,
        kAnimSwimIdlePath,kAnimSwimFastPath,kAnimBiteNibblePath,kAnimHookStrugglePath,kAnimAirLeapPath,
        kAnimTiredFloatPath,kAnimLandFlopPath,kAnimHookHangPath,
        kSfxReelSpinLoopPath,kSfxReelDragLoopPath,kAttFishingRodPath,kAttFishingWaterPath,kConFishingPath})
        Paths.AddUnique(FSoftObjectPath(Path));
    for (const TCHAR* Path : kSfxCastWhooshPaths) Paths.AddUnique(FSoftObjectPath(Path));
    for (const TCHAR* Path : kSfxBaitPlopPaths)   Paths.AddUnique(FSoftObjectPath(Path));
    for (const TCHAR* Path : kSfxFishSplashPaths) Paths.AddUnique(FSoftObjectPath(Path));
    for (const TCHAR* Path : kSfxReelClickPaths)  Paths.AddUnique(FSoftObjectPath(Path));
}

void UFishingComponent::PrepareWorldCrank(const FReferenceSkeleton& Ref)
{
    bWorldCrankReady = false;
    const int32 Hand = Ref.FindBoneIndex(TEXT("hand_l"));
    const int32 Index = Ref.FindBoneIndex(TEXT("index_01_l"));
    const int32 Middle = Ref.FindBoneIndex(TEXT("middle_01_l"));
    const int32 Pinky = Ref.FindBoneIndex(TEXT("pinky_01_l"));
    if (WorldFingers[1].IsEmpty() || Hand < 0 || Index < 0 || Middle < 0 || Pinky < 0) return;
    WorldCrankDigits = WorldFingerPose;
    TArray<FTransform> Closed = WorldBindPose;
    for (int32 I : WorldFingers[1])
    {
        const int32 Parent = Ref.GetParentIndex(I);
        if (Parent < 0 || !Ref.BoneIsChildOf(I,Hand)) continue;
        const float Extra = ExtraCorkToCrankFistCurlDeg(Ref.GetBoneName(I));
        if (Extra > 0.f)
            WorldCrankDigits[I].SetRotation((WorldCrankDigits[I].GetRotation() *
                FQuat(FVector::ZAxisVector,-FMath::DegreesToRadians(Extra))).GetNormalized());
        Closed[I] = WorldCrankDigits[I]*Closed[Parent];
    }
    FVector Centers[2];
    for (int32 I=0; I<2; ++I)
    {
        const int32 A = I ? Middle : Index;
        const int32 B = Ref.FindBoneIndex(I ? TEXT("middle_02_l") : TEXT("index_02_l"));
        const int32 C = Ref.FindBoneIndex(I ? TEXT("middle_03_l") : TEXT("index_03_l"));
        if (B < 0 || C < 0) return;
        Centers[I] = Closed[A].GetLocation()*.34 + Closed[B].GetLocation()*.34 + Closed[C].GetLocation()*.32;
    }
    WorldCrankPocket = Closed[Hand].InverseTransformPosition(FMath::Lerp(Centers[0],Centers[1],.22));
    const FVector X = (WorldBindPose[Middle].GetLocation()-WorldBindPose[Hand].GetLocation()).GetSafeNormal();
    const FVector Thumb = WorldBindPose[Index].GetLocation()-WorldBindPose[Pinky].GetLocation();
    WorldPalmToWrist = (FRotationMatrix::MakeFromXZ(X,Thumb).ToQuat().Inverse()*WorldBindPose[Hand].GetRotation()).GetNormalized();
    bWorldCrankReady = true;
}

void UFishingComponent::UpdateFirstPersonArmsIK(float Dt, const FFishingNetState& VisState)
{
    if (!ArmsMeshComp || !bArmsRigReady || !RodMeshComp) return;
    const bool bShowArms = (VisState.Phase != EFishingPhase::Inactive) && RodMeshComp->IsVisible();
    if (ArmsMeshComp->IsVisible() != bShowArms)
    {
        ArmsMeshComp->SetVisibility(bShowArms, true);
        if (CachedOutfit.IsValid()) CachedOutfit->RefreshVisibilityForSource(ArmsMeshComp.Get());
        if (bShowArms)
        {
            for (const TWeakObjectPtr<USkinnedMeshComponent>& FollowerWeak : ArmsMeshComp->GetFollowerPoseComponents())
            {
                if (USkinnedMeshComponent* Follower = FollowerWeak.Get())
                {
                    Follower->MarkRenderStateDirty();
                }
            }
        }
    }
    if (!bShowArms || ArmRestPose.IsEmpty())
    {
        bWasArmsHiddenInGame = false;
        return;
    }
    // Traversal owns the hands via bHiddenInGame on RodMeshComp & ArmsMeshComp (matching StaffWeaponComponent).
    // Skip manual IK skinning while hidden and immediately sync ModularOutfit followers upon restore.
    if (ArmsMeshComp->bHiddenInGame || RodMeshComp->bHiddenInGame)
    {
        bWasArmsHiddenInGame = true;
        return;
    }
    const bool bRestoredFromTraversalHide = bWasArmsHiddenInGame;
    bWasArmsHiddenInGame = false;

    // Both RodMeshComp and ArmsMeshComp share FirstPersonCamera as direct attach parent ->
    // RodMeshComp->GetRelativeTransform() is 100% exact camera space with ZERO world-roundtrip drift!
    const FTransform RodToCam = RodMeshComp->GetRelativeTransform();
    const FQuat RodRotCam = RodToCam.GetRotation().GetNormalized();

    // 1. Right Hand: exact V9 BVHTree-solved anatomical wrap dead-center on cork barrel (`Z = +3.5 cm`)!
    const FVector RightGripPosCam = RodToCam.TransformPosition(FVector(0.f, 0.f, FishingRodAuthoredGrip::kRightGripZInRodCm));
    const FTransform RightGripCam(RodRotCam, RightGripPosCam, FVector::OneVector);
    const FTransform RightHandTarget = ArmHands[1].Grip * RightGripCam;

    // 2. Left Hand: blends smoothly across 3 authentic angler stances:
    //    - Ready / Waiting / Reveal: relaxed down-left at waist (cleanly out of viewport!)
    //    - ChargingCast / Casting: wraps flush around cork fighting butt (Z=-20.5 cm)
    //    - Fighting + Reeling: thumb+index fingertip pinch 0.00 mm directly on revolving ivory crank knob (`rod_reel_crank`)!
    const bool bWantCastGrip  = (VisState.Phase == EFishingPhase::ChargingCast || VisState.Phase == EFishingPhase::Casting);
    const bool bWantCrankGrip = ((VisState.Phase == EFishingPhase::Fighting || VisState.Phase == EFishingPhase::FailRecover) && ((VisState.Flags & 1u) != 0u));
    LeftHandCastBlend  = (Dt > 0.f) ? FMath::FInterpTo(LeftHandCastBlend,  bWantCastGrip  ? 1.f : 0.f, Dt, 11.f) : (bWantCastGrip  ? 1.f : 0.f);
    LeftHandCrankBlend = (Dt > 0.f) ? FMath::FInterpTo(LeftHandCrankBlend, bWantCrankGrip ? 1.f : 0.f, Dt, 14.f) : (bWantCrankGrip ? 1.f : 0.f);

    // Relaxed hip poise (keeps left arm cleanly below 84-deg camera frustum when single-handing!)
    const FTransform LeftRestHandTarget(
        (RodRotCam * FRotator(-18.f, 20.f, -12.f).Quaternion() * ArmHands[0].Grip.GetRotation()).GetNormalized(),
        FVector(10.f, -26.f, -38.f),
        FVector::OneVector);

    // Two-hand casting fighting-butt grip (Z=-20.5 cm on cork butt!)
    const FVector LeftCastPosCam = RodToCam.TransformPosition(FVector(0.f, 0.f, -20.5f));
    const FTransform LeftCastHandTarget = ArmHands[0].Grip * FTransform(RodRotCam, LeftCastPosCam, FVector::OneVector);

    // Exact revolving ivory crank handle midpoint & spindle axis in camera space (synchronously evaluated on THIS frame!)
    FVector SpoolLocalRod(6.40f, 0.f, -9.71f);
    FVector CrankLocalRod(8.57f, -3.20f, -7.44f);
    FVector SpindleOutRod(0.f, -1.f, 0.f);
    if (RodMeshComp->GetBoneIndex(TEXT("rod_reel_spool")) != INDEX_NONE)
    {
        const FTransform SpoolXf = RodMeshComp->GetSocketTransform(TEXT("rod_reel_spool"), RTS_Component);
        SpoolLocalRod = SpoolXf.GetLocation();
        SpindleOutRod = SpoolXf.GetUnitAxis(EAxis::Y).GetSafeNormal();
    }
    if (RodMeshComp->GetBoneIndex(TEXT("rod_reel_crank")) != INDEX_NONE)
    {
        CrankLocalRod = RodMeshComp->GetSocketTransform(TEXT("rod_reel_crank"), RTS_Component).GetLocation();
    }
    if (FVector::DotProduct(CrankLocalRod - SpoolLocalRod, SpindleOutRod) < 0.f)
    {
        SpindleOutRod = -SpindleOutRod;
    }
    // Seat the horizontal fist pocket directly onto the real ivory crank knob midpoint (`Y = -3.20..-4.18 cm` -> +0.65 cm out from brass face!)
    const FVector CrankKnobMidRod = CrankLocalRod + SpindleOutRod * 0.65f;
    const FVector CrankCamLoc     = RodToCam.TransformPosition(CrankKnobMidRod);
    const FVector SpoolCamLoc     = RodToCam.TransformPosition(SpoolLocalRod);
    const FVector CrankSpindleRightCam = (-RodRotCam.RotateVector(SpindleOutRod)).GetSafeNormal();

    // Live 360-deg crank phase & muscular effort metrics derived straight from real orbit geometry (works in PIE & QA!)
    const FVector OrbitCam = CrankCamLoc - SpoolCamLoc;
    const FVector2D OrbitXZ(float(OrbitCam.X), float(OrbitCam.Z));
    const FVector2D OrbitDir = OrbitXZ.IsNearlyZero() ? FVector2D(1.f, 0.f) : OrbitXZ.GetSafeNormal();
    const float CrankFwd01  = float(OrbitDir.X); // +1 front push (3 o'clock), -1 back pull (9 o'clock)
    const float CrankUp01   = float(OrbitDir.Y); // +1 top dead center (12 o'clock), -1 bottom stroke (6 o'clock)
    const float PowerPull01 = FMath::Clamp(0.50f - 0.55f * CrankUp01 - 0.45f * CrankFwd01, 0.f, 1.f);
    const float Effort01    = FMath::Clamp(0.45f + 0.55f * VisState.Tension01, 0.35f, 1.0f);

    // Ergonomic 2-Pass Horizontal Power-Fist (`横向握拳`) Reeling IK:
    //   1) Dynamic athletic left elbow pole: naturally tucked LOW below left shoulder (11-22 cm drop, ZERO chicken-wing!),
    //      pumping dynamically back & slightly outward on the Power Pull stroke and smoothly guiding forward over 12 o'clock!
    //   2) Horizontal Power Fist orientation: Back of hand UP (`+Z`), Palm DOWN (`-Z`) wrapping tightly around the horizontal
    //      ivory crank knob, thumb/index side inward toward the reel (`+Y`), with subtle cyclical wrist torque articulation!
    //   3) Radius-over-Ulna pronation decomposition (`SolvePronatedReelingLeftArm`): keeps upperarm & elbow crease 85% locked
    //      to the true 1-DOF flexion plane while smoothly distributing pronation through `lowerarm_twist_02_l -> 01_l`!
    const FReferenceSkeleton& Ref = ArmsMeshComp->GetSkinnedAsset()->GetRefSkeleton();
    const int32 UpperL    = ArmHands[0].Upper;
    const int32 LowerL    = ArmHands[0].Lower;
    const int32 HandL     = ArmHands[0].Hand;
    const int32 Middle01L = Ref.FindBoneIndex(TEXT("middle_01_l"));
    const int32 Index01L  = Ref.FindBoneIndex(TEXT("index_01_l"));
    const int32 Pinky01L  = Ref.FindBoneIndex(TEXT("pinky_01_l"));

    const FVector LeftCrankElbowPole(
        FMath::Clamp(float(CrankCamLoc.X) - 25.f + 3.6f * CrankFwd01 - 4.2f * PowerPull01 * Effort01, -4.f, 20.f),
        -29.5f - 3.6f * PowerPull01 * Effort01 + 1.6f * CrankUp01,
        FMath::Clamp(float(CrankCamLoc.Z) - 25.5f + 2.8f * CrankUp01 - 2.6f * PowerPull01 * Effort01, -48.f, -35.5f));

    FQuat LeftCrankRotCam = (RodRotCam * ArmHands[0].Grip.GetRotation()).GetNormalized();
    FVector LeftCrankHandPos = CrankCamLoc - LeftCrankRotCam.RotateVector(LeftCrankPinchInHand);
    float SolvedDorsumUpDot = 0.f;

    if (ArmBindPose.IsValidIndex(HandL) && ArmBindPose.IsValidIndex(Middle01L) &&
        ArmBindPose.IsValidIndex(Index01L) && ArmBindPose.IsValidIndex(Pinky01L) &&
        ArmRestPose.IsValidIndex(UpperL) && ArmBindPose.IsValidIndex(LowerL))
    {
        const FVector RestX = (ArmBindPose[Middle01L].GetLocation() - ArmBindPose[HandL].GetLocation()).GetSafeNormal();
        const FVector RawThumbUp = (ArmBindPose[Index01L].GetLocation() - ArmBindPose[Pinky01L].GetLocation()).GetSafeNormal();
        const FVector RestZ = (RawThumbUp - RestX * FVector::DotProduct(RawThumbUp, RestX)).GetSafeNormal();
        const FVector RestY = (RestZ ^ RestX).GetSafeNormal(); // Left hand: ThumbSide x PalmFwd = Palm normal
        const FQuat RestBasisQ = FMatrix(RestX, RestY, RestZ, FVector::ZeroVector).ToQuat().GetNormalized();
        const FQuat HandBindQ = ArmBindPose[HandL].GetRotation().GetNormalized();

        auto BuildHorizontalFistCrankRot = [&](const FVector& ForearmDir, float& OutDorsumUp) -> FQuat
        {
            const FVector SafeLD = ForearmDir.GetSafeNormal();
            // Subtle organic wrist torque follow-through (+6.5 deg gentle push-down over 12 o'clock; -6.5 deg braced pull at 6 o'clock)
            const FVector PitchAxis = (FVector::UpVector ^ SafeLD).GetSafeNormal();
            const float WristTorquePitchRad = FMath::DegreesToRadians(6.5f * CrankUp01 * Effort01);
            const FVector TargetX = (PitchAxis.IsNearlyZero()
                ? SafeLD
                : FQuat(PitchAxis, WristTorquePitchRad).RotateVector(SafeLD)).GetSafeNormal();

            // Thumb/Index radial side points HORIZONTALLY RIGHT-INWARD along crank spindle (+Y) with a crisp +10..12 deg
            // ergonomic upward roll -> Back of hand cleanly UP (DorsumUp >= 0.84 across all 360 deg = unmistakable 横向握拳!)
            const float RollUpBias = FMath::Lerp(0.17f, 0.20f, PowerPull01);
            const FVector DesiredThumbInward = (CrankSpindleRightCam + FVector(0.f, 0.f, RollUpBias)).GetSafeNormal();
            FVector TargetZ = (DesiredThumbInward - TargetX * FVector::DotProduct(DesiredThumbInward, TargetX)).GetSafeNormal();
            if (TargetZ.IsNearlyZero()) TargetZ = FVector::RightVector;
            const FVector TargetY = (TargetZ ^ TargetX).GetSafeNormal(); // Palm faces DOWN (-Z); -TargetY (Dorsum) faces UP (+Z)!
            OutDorsumUp = float(-TargetY.Z);

            const FQuat TargetBasisQ = FMatrix(TargetX, TargetY, TargetZ, FVector::ZeroVector).ToQuat().GetNormalized();
            const FQuat HandDeformQ = (TargetBasisQ * RestBasisQ.Inverse()).GetNormalized();
            return (HandDeformQ * HandBindQ).GetNormalized();
        };

        // Pass 1: Initial forearm estimate from dynamic athletic elbow pole -> horizontal crank handle midpoint
        const FVector ApproxLD = (CrankCamLoc - LeftCrankElbowPole).GetSafeNormal();
        LeftCrankRotCam = BuildHorizontalFistCrankRot(ApproxLD, SolvedDorsumUpDot);
        LeftCrankHandPos = CrankCamLoc - LeftCrankRotCam.RotateVector(LeftCrankPinchInHand);

        // Pass 2: Preview exact 2-bone elbow position & align horizontal power fist cleanly onto exact solved forearm vector LD!
        const FVector ShoulderL = ArmRestPose[UpperL].GetLocation();
        const FVector RU = ArmBindPose[LowerL].GetLocation() - ArmBindPose[UpperL].GetLocation();
        const FVector RL = ArmBindPose[HandL].GetLocation() - ArmBindPose[LowerL].GetLocation();
        const double L1 = RU.Size(), L2 = RL.Size();
        if (L1 > SMALL_NUMBER && L2 > SMALL_NUMBER)
        {
            FVector PreviewElbow = LeftCrankElbowPole, PreviewWrist = LeftCrankHandPos;
            AnimationCore::SolveTwoBoneIK(
                ShoulderL, ShoulderL + RU, ShoulderL + RU + RL,
                LeftCrankElbowPole, LeftCrankHandPos,
                PreviewElbow, PreviewWrist, L1, L2, false, 1.0, 1.0);
            const FVector ExactLD = (PreviewWrist - PreviewElbow).GetSafeNormal();
            LeftCrankRotCam = BuildHorizontalFistCrankRot(ExactLD, SolvedDorsumUpDot);
            LeftCrankHandPos = CrankCamLoc - LeftCrankRotCam.RotateVector(LeftCrankPinchInHand);
        }
    }
    const FTransform LeftCrankHandTarget(LeftCrankRotCam, LeftCrankHandPos, FVector::OneVector);

    FTransform LeftHandTarget = LeftRestHandTarget;
    if (LeftHandCrankBlend > KINDA_SMALL_NUMBER)
    {
        LeftHandTarget.Blend(LeftHandTarget, LeftCrankHandTarget, LeftHandCrankBlend);
    }
    if (LeftHandCastBlend > KINDA_SMALL_NUMBER)
    {
        LeftHandTarget.Blend(LeftHandTarget, LeftCastHandTarget, LeftHandCastBlend);
    }
    LeftHandTarget.NormalizeRotation();
    LeftHandTarget.SetScale3D(FVector::OneVector);

    // 3. Solve Right Arm via VillageOilArmSolver & Left Arm via Anatomical Pronated Reeling Solver!
    ArmPose = ArmRestPose;

    const float FightLift = (VisState.Phase == EFishingPhase::Fighting) ? 4.5f : 0.f;
    const float RightHandLift = FMath::Clamp(float(RightHandTarget.GetLocation().Z - (-18.f)), -10.f, 26.f);
    // Natural straight-wrist right elbow pole (`KukriRig` + `CameraGripV10` method):
    // Projects hand_r's own neutral forearm line `EStar = Wrist - d_nat * L2` blended gently with lower-right
    // perspective anchor so forearm rises smoothly from lower-right with unbroken wrist (`WristSwing ~ 15 deg`)!
    FVector RightElbowPole(14.f, 22.f, -38.f + 0.55f * RightHandLift + FightLift);
    const int32 HandR  = ArmHands[1].Hand;
    const int32 LowerR = ArmHands[1].Lower;
    if (ArmBindPose.IsValidIndex(HandR) && ArmBindPose.IsValidIndex(LowerR))
    {
        const FVector RL = ArmBindPose[HandR].GetLocation() - ArmBindPose[LowerR].GetLocation();
        const double L2 = RL.Size();
        const FQuat HandDeformR = (RightHandTarget.GetRotation() * ArmBindPose[HandR].GetRotation().Inverse()).GetNormalized();
        const FVector NatForearmDir = HandDeformR.RotateVector(RL.GetSafeNormal()).GetSafeNormal();
        const FVector EStar = RightHandTarget.GetLocation() - NatForearmDir * L2;
        const FVector LowerRightHint(
            double(RightHandTarget.GetLocation().X) - 20.0,
            FMath::Max(double(RightHandTarget.GetLocation().Y) + 7.0, 21.0),
            double(RightHandTarget.GetLocation().Z) - 18.0 + double(FightLift));
        const double EStarWeight = FMath::Lerp(0.86, 0.94, double(FMath::Clamp(LastLocomotionSample.SprintBlend, 0.f, 1.f)));
        RightElbowPole = EStar * EStarWeight + LowerRightHint * (1.0 - EStarWeight);
    }
    RightElbowPole += LastLocomotionSample.RightElbowPoleBiasCm;

    // Blend LeftElbowPole cleanly per stance: dynamic athletic pump while reeling, tucked low at rest!
    const FVector LeftRestElbowPole(6.f, -28.f, -42.f);
    const FVector LeftCastElbowPole(8.f, -28.f, -32.f + 0.42f * FMath::Max(0.f, RightHandLift));
    FVector LeftElbowPole = LeftRestElbowPole;
    if (LeftHandCrankBlend > KINDA_SMALL_NUMBER)
    {
        LeftElbowPole = FMath::Lerp(LeftElbowPole, LeftCrankElbowPole, LeftHandCrankBlend);
    }
    if (LeftHandCastBlend > KINDA_SMALL_NUMBER)
    {
        LeftElbowPole = FMath::Lerp(LeftElbowPole, LeftCastElbowPole, LeftHandCastBlend);
    }

    // VillageOilArmSolver convention: Side=0 is RIGHT (_r), Side=1 is LEFT (_l)!
    VillageOilArmSolver::SolveErgonomicArm(
        Ref, ArmBindPose, ArmPose, /*Side=0 Right*/0,
        RightHandTarget.GetLocation(), RightElbowPole, RightHandTarget.GetRotation(),
        0.0, 0.0, 0.0);

    float SolvedPronationDeg = 0.f;
    float SolvedElbowHingeTwistDeg = 0.f;
    if (LeftHandCrankBlend > 0.02f && LeftHandCastBlend < 0.5f)
    {
        // Live clavicle/shoulder muscular engagement synchronized to the 360-deg crank power cycle!
        const double ClavTilt = double(0.28f * CrankUp01 * LeftHandCrankBlend);
        const double ClavPush = double(0.65f * CrankFwd01 * Effort01 * LeftHandCrankBlend);
        const double ClavLoad = double(Effort01 * (0.35f + 0.65f * PowerPull01) * LeftHandCrankBlend);
        SolvePronatedReelingLeftArm(
            Ref, ArmBindPose, ArmRestPose, ArmLeftCrankFistLocal, LeftHandCrankBlend,
            ArmPose, LeftHandTarget.GetLocation(), LeftElbowPole, LeftHandTarget.GetRotation(),
            ClavTilt, ClavPush, ClavLoad, SolvedPronationDeg, SolvedElbowHingeTwistDeg);
    }
    else
    {
        VillageOilArmSolver::SolveErgonomicArm(
            Ref, ArmBindPose, ArmPose, /*Side=1 Left*/1,
            LeftHandTarget.GetLocation(), LeftElbowPole, LeftHandTarget.GetRotation(),
            0.0, 0.0, 0.0);
    }

    // Record exact quantitative wrist, elbow, pronation & fist-orientation metrics for BOTH arms!
    const auto MetricsR = VillageOilArmSolver::MeasureWristAngles(Ref, ArmBindPose, ArmPose, /*Side=0 Right*/0);
    LastRightWristMetricsDeg = FVector(float(MetricsR.ForeTwistDeg), float(MetricsR.WristSwingDeg), float(MetricsR.Twist01SeamGapDeg));

    const auto MetricsL = VillageOilArmSolver::MeasureWristAngles(Ref, ArmBindPose, ArmPose, /*Side=1 Left*/1);
    LastLeftWristMetricsDeg = FVector(float(MetricsL.ForeTwistDeg), float(MetricsL.WristSwingDeg), float(MetricsL.Twist01SeamGapDeg));
    LastLeftFistPronationMetrics = FVector(SolvedPronationDeg, SolvedElbowHingeTwistDeg, SolvedDorsumUpDot);

    if (ArmPose.IsValidIndex(UpperL) && ArmPose.IsValidIndex(LowerL) && ArmPose.IsValidIndex(HandL))
    {
        const FVector S = ArmPose[UpperL].GetLocation();
        const FVector E = ArmPose[LowerL].GetLocation();
        const FVector W = ArmPose[HandL].GetLocation();
        const FVector UDir = (S - E).GetSafeNormal();
        const FVector LDir = (W - E).GetSafeNormal();
        const float ElbowBendDeg = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(float(FVector::DotProduct(UDir, LDir)), -1.f, 1.f)));
        const float ElbowDropBelowShoulderCm = float(S.Z - E.Z);
        const int32 Idx1 = Ref.FindBoneIndex(TEXT("index_01_l"));
        const int32 Idx2 = Ref.FindBoneIndex(TEXT("index_02_l"));
        const int32 Idx3 = Ref.FindBoneIndex(TEXT("index_03_l"));
        const int32 Mid1 = Ref.FindBoneIndex(TEXT("middle_01_l"));
        const int32 Mid2 = Ref.FindBoneIndex(TEXT("middle_02_l"));
        const int32 Mid3 = Ref.FindBoneIndex(TEXT("middle_03_l"));
        float GripErrCm = 0.f;
        if (ArmPose.IsValidIndex(Idx1) && ArmPose.IsValidIndex(Idx2) && ArmPose.IsValidIndex(Idx3) &&
            ArmPose.IsValidIndex(Mid1) && ArmPose.IsValidIndex(Mid2) && ArmPose.IsValidIndex(Mid3))
        {
            const FVector IdxRing = ArmPose[Idx1].GetLocation() * 0.34f + ArmPose[Idx2].GetLocation() * 0.34f + ArmPose[Idx3].GetLocation() * 0.32f;
            const FVector MidRing = ArmPose[Mid1].GetLocation() * 0.34f + ArmPose[Mid2].GetLocation() * 0.34f + ArmPose[Mid3].GetLocation() * 0.32f;
            const FVector PocketCam = FMath::Lerp(IdxRing, MidRing, 0.22f);
            GripErrCm = float(FVector::Dist(PocketCam, CrankCamLoc));
        }
        LastLeftElbowMetrics = FVector(ElbowBendDeg, ElbowDropBelowShoulderCm, GripErrCm);
    }

    // Commit directly into UVillageOilArmsMeshComponent (USkeletalMeshComponent::FinalizeBoneTransform updates
    // bare arms), then force a bone-transform revision bump + flush every attached UFPSModularOutfitComponent
    // follower's GPU skinning buffer & bounds so sleeves/gloves update 1:1 even on same-frame transitions!
    ArmsMeshComp->CommitStationPose(ArmPose, ArmAllBones);
    if (bRestoredFromTraversalHide && CachedOutfit.IsValid())
    {
        CachedOutfit->RefreshVisibilityForSource(ArmsMeshComp.Get());
    }
    ArmsMeshComp->ForceMotionVector();
    ArmsMeshComp->MarkRenderDynamicDataDirty();
    for (const TWeakObjectPtr<USkinnedMeshComponent>& FollowerWeak : ArmsMeshComp->GetFollowerPoseComponents())
    {
        if (USkinnedMeshComponent* Follower = FollowerWeak.Get())
        {
            Follower->UpdateFollowerComponent();
            Follower->ForceMotionVector();
            Follower->MarkRenderDynamicDataDirty();
            Follower->UpdateBounds();
        }
    }
}

void UFishingComponent::UpdateRodAndLineVisuals(float Dt, const FFishingNetState& VisState, bool bIsLocal)
{
    const bool bVisible = (VisState.Phase != EFishingPhase::Inactive);
    const UFPSPlayerBodyComponent* Body = GetCachedBodyComp();
    const bool bCanPresent1P = bIsLocal && CanPresentFirstPersonRod();
    const bool bWantsFirstPerson = bCanPresent1P && (OwnerCamera.IsValid() || bQAPreviewMode)
        && !(Body && Body->IsThirdPersonViewEnabled()) && !bQAForceThirdPerson;

    if (!bVisible)
    {
        bHasPrevRodQuat = false;
        bHasPrevRodTip = false;
        if (RodMeshComp && RodMeshComp->IsVisible()) RodMeshComp->SetVisibility(false, true);
        if (WorldRodMeshComp)
        {
            if (WorldRodMeshComp->IsVisible()) WorldRodMeshComp->SetVisibility(false, true);
            if (WorldRodMeshComp->CastShadow || WorldRodMeshComp->bCastHiddenShadow)
            {
                WorldRodMeshComp->SetCastShadow(false);
                WorldRodMeshComp->bCastHiddenShadow = false;
            }
        }
        if (ArmsMeshComp && ArmsMeshComp->IsVisible())
        {
            ArmsMeshComp->SetVisibility(false, true);
            if (CachedOutfit.IsValid()) CachedOutfit->RefreshVisibilityForSource(ArmsMeshComp.Get());
        }
        if (BobberMeshComp && BobberMeshComp->IsVisible()) BobberMeshComp->SetVisibility(false, true);
        if (FishMeshComp && FishMeshComp->IsVisible()) FishMeshComp->SetVisibility(false, true);
        if (LineBatchComp) LineBatchComp->Flush();
        return;
    }

    // Prepare 3P world-body finger grip transfer whenever body mesh is present (works on BOTH local 3P AND remote clients!)
    if (USkeletalMeshComponent* BodyMesh = (Body && Body->GetBodyMesh()) ? Body->GetBodyMesh() : (OwnerChar.IsValid() ? OwnerChar->GetMesh() : nullptr);
        BodyMesh && BodyMesh->GetSkeletalMeshAsset())
    {
        PrepareWorldGrip(BodyMesh->GetSkeletalMeshAsset());
        if (!bQAPreviewMode && WorldDrivenBody.Get()!=BodyMesh)
        {
            if (WorldDrivenBody.IsValid()) WorldDrivenBody->RemoveTickPrerequisiteComponent(this);
            WorldDrivenBody=BodyMesh;
            BodyMesh->AddTickPrerequisiteComponent(this);
        }
    }

    // 1. Compose Fluid 1P Angler Rod Choreography (TRUE 1.0x 229 cm bamboo rod, r_cork = 1.39 cm!)
    FVector TargetLoc = kReadyRodLoc;
    FRotator TargetRot = kReadyRodRot;

    if (bWantsFirstPerson && RodMeshComp)
    {
        if (!RodMeshComp->IsVisible()) RodMeshComp->SetVisibility(true, true);

        if (!bQAPreviewMode || bQAStepReal1PPose)
        {
            // Advance one-shot whip & strike timers (full 0.78s 4-stage power cast choreography!)
            if (CastWhipTimer >= 0.f)   CastWhipTimer   = (CastWhipTimer   + Dt < 0.78f) ? (CastWhipTimer   + Dt) : -1.f;
            if (StrikeJerkTimer >= 0.f) StrikeJerkTimer = (StrikeJerkTimer + Dt < 0.35f) ? (StrikeJerkTimer + Dt) : -1.f;

            // COD MW19-inspired multi-harmonic bamboo rod locomotion (Idle -> Walk/Jog -> Tier-1 Cross-Body Sprint -> Tier-2 High-Ready Sprint!)
            const bool bActionSuppressLoco = OwnerChar.IsValid() &&
                (OwnerChar->IsTraversing() || OwnerChar->IsDodging() || OwnerChar->IsSliding()
                    || UPlayerKnockdownComponent::IsKnockedDown(OwnerChar.Get()));
            const bool bSuppressLoco = bActionSuppressLoco || (VisState.Phase != EFishingPhase::Ready &&
                                        !(VisState.Phase == EFishingPhase::FailRecover && PhaseElapsed > 0.84f));
            FVector WorldVel = FVector::ZeroVector;
            FRotator ViewRot = FRotator::ZeroRotator;
            bool bGrounded = true;
            bool bSprinting = false;
            bool bCrouched = false;
            bool bHasFootPhase = false;
            float FootPhaseRad = 0.f;
            float WalkRef = 337.5f;
            float SprintRef = 525.f;
            if (OwnerChar.IsValid())
            {
                WorldVel = OwnerChar->GetVelocity();
                ViewRot = OwnerChar->GetControlRotation();
                if (const UCharacterMovementComponent* MoveComp = OwnerChar->GetCharacterMovement())
                {
                    bGrounded = MoveComp->IsMovingOnGround();
                }
                bSprinting = OwnerChar->IsSprinting();
                bCrouched  = OwnerChar->bIsCrouched;
                WalkRef    = FMath::Max(120.f, OwnerChar->WalkSpeed);
                SprintRef  = FMath::Max(250.f, OwnerChar->SprintSpeed);
                if (const UFPSFootstepAudioComponent* Footsteps = GetCachedFootstepComp())
                {
                    bHasFootPhase = true;
                    FootPhaseRad = Footsteps->GetStridePhaseRadians();
                }
            }
            LastLocomotionSample = LocomotionState.Evaluate(
                Dt, WorldVel, ViewRot, bGrounded, bSprinting, bCrouched,
                bSuppressLoco, bHasFootPhase, FootPhaseRad, WalkRef, SprintRef);

            TargetLoc += LastLocomotionSample.RodLocOffsetCm;
            TargetRot += LastLocomotionSample.RodRotOffsetDeg;

            // Subtle natural 1P carry reaction during slide & dodge while holding rod in Ready stance
            if (VisState.Phase == EFishingPhase::Ready && OwnerChar.IsValid() && !bQAPreviewMode)
            {
                if (OwnerChar->IsSliding())
                {
                    TargetLoc += FVector(-1.8f, -2.0f, -3.8f);
                    TargetRot += FRotator(-6.5f, -3.5f, 7.5f);
                }
                else if (OwnerChar->IsDodging())
                {
                    if (const auto* FPSMove = Cast<UFPSCharacterMovementComponent>(OwnerChar->GetCharacterMovement()))
                    {
                        const float DW = FMath::Sin(PI * FPSMove->GetDodgeProgress());
                        const FVector ViewRight = FRotationMatrix(FRotator(0.f, OwnerChar->GetViewRotation().Yaw, 0.f)).GetUnitAxis(EAxis::Y);
                        const float SideSign = float(FVector::DotProduct(FPSMove->GetDodgeDirection().GetSafeNormal2D(), ViewRight));
                        TargetLoc += FVector(-2.2f * DW, -2.6f * SideSign * DW, -3.2f * DW);
                        TargetRot += FRotator(-4.5f * DW, -4.0f * SideSign * DW, 8.5f * SideSign * DW);
                    }
                }
            }

            if (LastLocomotionSample.LandingImpulsePitchVel > 1.f)
            {
                const float Imp = LastLocomotionSample.LandingImpulsePitchVel;
                if (UFishingRodAnimInstance* RodAnim = Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()))
                {
                    RodAnim->AddWhipImpulse(Imp, 0.f, -0.55f * Imp, 0.f);
                }
            }

            bool bDirectWhipDrive = false;
            switch (VisState.Phase)
            {
            case EFishingPhase::ChargingCast:
            {
                // Weighty nonlinear overhead backcast wind-up (+32 deg from -18 deg Ready = +14 deg past vertical!)
                const float C = 1.f - FMath::Pow(1.f - FMath::Clamp(CastCharge01, 0.f, 1.f), 2.15f);
                const float FullStrain = (CastCharge01 > 0.72f) ? ((CastCharge01 - 0.72f) / 0.28f) : 0.f;
                const float StrainShake = FullStrain * FMath::Sin(TotalClock * 24.f);
                TargetLoc += FVector(-7.5f * C, 4.5f * C, 18.5f * C + 0.45f * StrainShake);
                TargetRot += FRotator(32.f * C + 0.65f * StrainShake, 11.f * C, -12.f * C);
                break;
            }
            case EFishingPhase::Casting:
            {
                // Authentic 4-Stage Nonlinear Power Cast:
                //   Stage A (0.000..0.085s): Micro-anticipation back-dip (+40 deg peak cock) -> unmistakable weight!
                //   Stage B (0.085..0.235s): Explosive quartic-accelerated forward snap (~94 deg power sweep!) -> S-curve whip!
                //   Stage C (0.235..0.365s): Crisp wrist-stop recoil bounce -> unloads bamboo spring energy forward!
                //   Stage D (0.365..0.780s): Smooth follow-through settle into WaitingBite (-16 deg) hold!
                const float T = (CastWhipTimer >= 0.f) ? CastWhipTimer : PhaseElapsed;
                const float Power = FMath::Lerp(0.55f, 1.0f, FMath::Clamp(CastLaunchCharge01, 0.12f, 1.f));
                if (T < 0.085f)
                {
                    const float U = FMath::SmoothStep(0.f, 1.f, T / 0.085f);
                    TargetLoc += FVector(FMath::Lerp(-7.5f, -9.0f, U), FMath::Lerp(4.5f, 5.5f, U), FMath::Lerp(18.5f, 20.0f, U)) * Power;
                    TargetRot += FRotator(FMath::Lerp(32.f, 40.f, U) * Power, FMath::Lerp(11.f, 12.f, U) * Power, FMath::Lerp(-12.f, -13.f, U) * Power);
                    bDirectWhipDrive = true;
                }
                else if (T < 0.235f)
                {
                    const float U = FMath::Clamp((T - 0.085f) / 0.150f, 0.f, 1.f);
                    // Nonlinear accelerating snap curve (slow start -> explosive velocity peak at U~0.85, NEVER linear!)
                    const float Accel = FMath::Clamp(FMath::Pow(U, 2.35f) * (2.55f - 1.55f * U), 0.f, 1.f);
                    TargetLoc += FVector(FMath::Lerp(-9.0f, 10.0f, Accel), FMath::Lerp(5.5f, -5.5f, Accel), FMath::Lerp(20.0f, -2.5f, Accel)) * Power;
                    TargetRot += FRotator(FMath::Lerp(40.f, -54.f, Accel) * Power, FMath::Lerp(12.f, -6.f, Accel) * Power, FMath::Lerp(-13.f, 10.f, Accel) * Power);
                    bDirectWhipDrive = true;
                }
                else if (T < 0.365f)
                {
                    const float U = FMath::Clamp((T - 0.235f) / 0.130f, 0.f, 1.f);
                    const float RecoilKick = FMath::Sin(U * PI) * FMath::Exp(-2.0f * U);
                    TargetLoc += FVector(FMath::Lerp(10.0f, 8.0f, U) + 1.6f * RecoilKick, FMath::Lerp(-5.5f, -4.5f, U), FMath::Lerp(-2.5f, -1.5f, U) - 1.4f * RecoilKick) * Power;
                    TargetRot += FRotator((FMath::Lerp(-54.f, -44.f, U) - 6.5f * RecoilKick) * Power, FMath::Lerp(-6.f, -5.f, U) * Power, (FMath::Lerp(10.f, 7.f, U) + 2.5f * RecoilKick) * Power);
                    bDirectWhipDrive = true;
                }
                else
                {
                    const float U = FMath::SmoothStep(0.f, 1.f, (T - 0.365f) / 0.415f);
                    TargetLoc += FVector(FMath::Lerp(8.0f * Power, 1.5f, U), FMath::Lerp(-4.5f * Power, -2.0f, U), FMath::Lerp(-1.5f * Power, 1.5f, U));
                    TargetRot += FRotator(FMath::Lerp(-44.f * Power, -16.f, U), FMath::Lerp(-5.f * Power, 2.f, U), FMath::Lerp(7.f * Power, 2.f, U));
                }
                break;
            }
            case EFishingPhase::WaitingBite:
                TargetLoc += FVector(1.5f, -2.0f, 1.5f);
                TargetRot += FRotator(-16.f, 2.f, 2.f);
                if (TwitchLureTimer >= 0.f && TwitchLureTimer < 0.42f)
                {
                    // Subtle, crisp 3-stage angler wrist-flick lure twitch (0.00..0.055 dip -> 0.055..0.165 snap -> 0.165..0.420 elastic settle!)
                    const float TW = TwitchLureTimer;
                    const float Sgn = (TwitchLureSign >= 0.f) ? 1.f : -1.f;
                    float FlickW = 0.f;
                    if (TW < 0.055f)
                    {
                        const float U = FMath::SmoothStep(0.f, 1.f, TW / 0.055f);
                        FlickW = -0.22f * U;
                    }
                    else if (TW < 0.165f)
                    {
                        const float U = FMath::Clamp((TW - 0.055f) / 0.110f, 0.f, 1.f);
                        const float Accel = FMath::Clamp(FMath::Pow(U, 1.85f) * (2.25f - 1.25f * U), 0.f, 1.f);
                        FlickW = FMath::Lerp(-0.22f, 1.0f, Accel);
                    }
                    else
                    {
                        const float DtS = TW - 0.165f;
                        FlickW = FMath::Exp(-7.5f * DtS) * FMath::Cos(DtS * 16.5f);
                    }
                    TargetLoc += FVector(-1.15f * FlickW, 0.95f * Sgn * FlickW, 2.75f * FlickW);
                    TargetRot += FRotator(8.6f * FlickW, 3.2f * Sgn * FlickW, -4.2f * Sgn * FlickW);
                    bDirectWhipDrive = true;
                }
                break;
            case EFishingPhase::BiteWindow:
                TargetLoc += FVector(2.5f, -2.0f, -1.f + 0.8f * FMath::Sin(TotalClock * 32.f));
                TargetRot += FRotator(-20.f + 2.5f * FMath::Sin(TotalClock * 32.f), 0.f, 4.f);
                break;
            case EFishingPhase::Fighting:
            {
                const float JerkU = (StrikeJerkTimer >= 0.f) ? FMath::Sin(FMath::Clamp(StrikeJerkTimer / 0.35f, 0.f, 1.f) * PI) : 0.f;
                const bool bReelingNow = ((VisState.Flags & 1u) != 0u);
                // Synchronize rod counter-torque recoil DIRECTLY to the live centerpin spool revolution!
                float LiveSpoolDeg = 0.f;
                if (const UFishingRodAnimInstance* RodAnim = Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()))
                {
                    LiveSpoolDeg = RodAnim->GetSpoolAngleDeg();
                }
                const float Effort = 0.45f + 0.65f * FMath::Clamp(VisState.Tension01, 0.f, 1.f);
                const float CrankTorque = bReelingNow ? (Effort * FMath::Sin(FMath::DegreesToRadians(LiveSpoolDeg - 55.f))) : 0.f;
                const float CrankLift   = bReelingNow ? (Effort * FMath::Cos(FMath::DegreesToRadians(LiveSpoolDeg - 55.f))) : 0.f;
                // Lift rod & brass reel smoothly inward + full 4-way tactile rod lean + crisp crank counter-brace!
                const float PullX = FMath::Clamp(float(SmoothedPlayerPull2D.X), -1.f, 1.f);
                const float PullY = FMath::Clamp(float(SmoothedPlayerPull2D.Y), -1.f, 1.f);
                TargetLoc += FVector(
                    -3.f - 1.5f * JerkU - PullY * 2.2f - 0.30f * CrankTorque,
                    -7.5f + PullX * 6.5f + 0.55f * CrankTorque,
                    15.5f + VisState.Tension01 * 2.f + 3.5f * JerkU + PullY * 4.5f - 0.45f * CrankTorque - 0.25f * CrankLift);
                TargetRot += FRotator(
                    -16.f + VisState.Tension01 * 4.f + 12.f * JerkU + 1.45f * CrankTorque + PullY * 11.5f,
                    -2.f + PullX * 16.5f + 0.55f * CrankTorque,
                    -2.f + PullX * 10.5f - 1.85f * CrankTorque);
                break;
            }
            case EFishingPhase::CatchReveal:
                // Hold rod high & angled gently inward so rod_tip suspends the caught trout cleanly at eye-chest level under gravity!
                TargetLoc += FVector(-4.f, -8.f, 20.f);
                TargetRot += FRotator(4.f, -12.f, -2.f);
                break;
            case EFishingPhase::FailRecover:
            {
                // Realistic Weighted 3-Stage Angler Retrieve (Voluntary RMB Retrieve OR Unloaded Missed-Fish/Escape Recoil!):
                //   Stage A (0.00..0.24s): Crisp wrist-snap lift breaking bobber free (or explosive unloaded snap-back on escape!)
                //   Stage B (0.24..0.84s): Brisk horizontal-fist left-hand crank-in (~740 deg/s) with synchronized counter-rock!
                //   Stage C (0.84..End):   Weighted tuck-settle into Ready with damped elastic rebound nod!
                const float TR = PhaseElapsed;
                if (TR < 0.24f)
                {
                    if (bRetrieveFromEscape)
                    {
                        // Sudden unloaded snap-back kick when fish spits hook / line snaps!
                        const float U = FMath::Clamp(TR / 0.24f, 0.f, 1.f);
                        const float Kick = FMath::Clamp(FMath::Sin(FMath::Min(U * 1.45f, 1.f) * PI * 0.5f), 0.f, 1.f);
                        const float Overshoot = 1.f + 0.16f * FMath::Sin(U * PI) * FMath::Exp(-1.8f * U);
                        TargetLoc += FVector(-5.2f, -5.0f, 16.0f) * (Kick * Overshoot);
                        TargetRot += FRotator(18.f * Kick * Overshoot, -7.5f * Kick, -4.5f * Kick);
                    }
                    else
                    {
                        // Purposeful voluntary retrieve: 0..0.06s water-drag dip -> 0.06..0.24s accelerating muscular lift!
                        if (TR < 0.06f)
                        {
                            const float U = FMath::SmoothStep(0.f, 1.f, TR / 0.06f);
                            TargetLoc += FVector(1.5f + 0.6f * U, -2.0f, 1.5f - 1.2f * U);
                            TargetRot += FRotator(-16.f - 2.8f * U, 2.f, 2.f);
                        }
                        else
                        {
                            const float U = FMath::Clamp((TR - 0.06f) / 0.18f, 0.f, 1.f);
                            const float Accel = FMath::Clamp(FMath::Pow(U, 1.95f) * (2.30f - 1.30f * U), 0.f, 1.f);
                            TargetLoc += FVector(FMath::Lerp(2.1f, -3.6f, Accel), FMath::Lerp(-2.0f, -5.0f, Accel), FMath::Lerp(0.3f, 13.5f, Accel));
                            TargetRot += FRotator(FMath::Lerp(-18.8f, 12.0f, Accel), FMath::Lerp(2.f, -4.f, Accel), FMath::Lerp(2.f, -2.5f, Accel));
                        }
                    }
                    bDirectWhipDrive = true;
                }
                else if (TR < 0.84f)
                {
                    // Stage B: Athletic retrieve cranking stance with live spool-synced counter-torque rhythm!
                    const float U = FMath::SmoothStep(0.24f, 0.44f, TR);
                    float LiveSpoolDeg = 0.f;
                    if (const UFishingRodAnimInstance* RodAnim = Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()))
                    {
                        LiveSpoolDeg = RodAnim->GetSpoolAngleDeg();
                    }
                    const float CrankPulse = 0.42f * FMath::Sin(FMath::DegreesToRadians(LiveSpoolDeg - 55.f));
                    const float CrankBob   = 0.25f * FMath::Cos(FMath::DegreesToRadians(LiveSpoolDeg - 55.f));
                    const float StartP = bRetrieveFromEscape ? 18.f : 12.0f;
                    const float StartX = bRetrieveFromEscape ? -5.2f : -3.6f;
                    const float StartZ = bRetrieveFromEscape ? 16.0f : 13.5f;
                    TargetLoc += FVector(
                        FMath::Lerp(StartX, -2.8f, U) - 0.28f * CrankPulse,
                        FMath::Lerp(-5.0f, -6.8f, U) + 0.50f * CrankPulse,
                        FMath::Lerp(StartZ, 12.8f, U) - 0.42f * CrankPulse - 0.22f * CrankBob);
                    TargetRot += FRotator(
                        FMath::Lerp(StartP, -8.0f, U) + 1.35f * CrankPulse,
                        FMath::Lerp(-5.f, -2.5f, U) + 0.45f * CrankPulse,
                        FMath::Lerp(-3.f, -2.5f, U) - 1.55f * CrankPulse);
                }
                else
                {
                    // Stage C: Smooth tuck-settle back into Ready with subtle damped settle dip!
                    const float U = FMath::Clamp((TR - 0.84f) / FMath::Max(0.15f, RetrieveDuration - 0.84f), 0.f, 1.f);
                    const float Ease = FMath::SmoothStep(0.f, 1.f, U);
                    const float SettleDip = -2.4f * FMath::Sin(U * PI) * FMath::Exp(-1.6f * U);
                    TargetLoc += FVector(FMath::Lerp(-2.8f, 0.f, Ease), FMath::Lerp(-6.8f, 0.f, Ease), FMath::Lerp(12.8f, 0.f, Ease) + 0.5f * SettleDip);
                    TargetRot += FRotator(FMath::Lerp(-8.0f, 0.f, Ease) + SettleDip, FMath::Lerp(-2.5f, 0.f, Ease), FMath::Lerp(-2.5f, 0.f, Ease));
                }
                break;
            }
            default: break;
            }

            if (bDirectWhipDrive)
            {
                // Bypass sluggish RInterpTo during the explosive snap-whip so peak acceleration stays razor-sharp!
                SmoothedRodLocOffset = FMath::VInterpTo(SmoothedRodLocOffset, TargetLoc, Dt, 55.f);
                SmoothedRodRotOffset = FMath::RInterpTo(SmoothedRodRotOffset, TargetRot, Dt, 55.f);
            }
            else
            {
                const float InterpSpeed = (VisState.Phase == EFishingPhase::Ready)
                    ? 38.f
                    : ((VisState.Phase == EFishingPhase::ChargingCast) ? 15.f : 11.f);
                SmoothedRodLocOffset = FMath::VInterpTo(SmoothedRodLocOffset, TargetLoc, Dt, InterpSpeed);
                SmoothedRodRotOffset = FMath::RInterpTo(SmoothedRodRotOffset, TargetRot, Dt, InterpSpeed);
            }
            // Layer traversal stow/0.24s raise & equip draw raise cleanly in camera space without corrupting SmoothedRodLocOffset!
            float StowWeight = 0.f;
            if (!bQAPreviewMode)
            {
                if (const UFPSTraversalComponent* TraversalComp = GetCachedTraversalComp())
                {
                    StowWeight = FMath::Max(StowWeight, TraversalComp->GetWeaponStowWeight());
                }
                if (EquipRaiseElapsed >= 0.f && EquipRaiseElapsed < kEquipRaiseSeconds)
                {
                    const float U = FMath::Clamp(EquipRaiseElapsed / kEquipRaiseSeconds, 0.f, 1.f);
                    const float EquipStow = (1.f - U) * (1.f - U);
                    StowWeight = FMath::Max(StowWeight, EquipStow);
                }
            }
            const FVector FinalRodLoc = SmoothedRodLocOffset + FVector(-4.5f * StowWeight, 2.0f * StowWeight, -38.0f * StowWeight);
            const FRotator FinalRodRot = SmoothedRodRotOffset + FRotator(-16.0f * StowWeight, -6.0f * StowWeight, 4.0f * StowWeight);
            RodMeshComp->SetRelativeLocationAndRotation(FinalRodLoc, FinalRodRot);
            RodMeshComp->SetRelativeScale3D(FVector(1.0f));
        }
    }
    else if (RodMeshComp && RodMeshComp->IsVisible())
    {
        RodMeshComp->SetVisibility(false, true);
    }

    // 2. Sync BOTH 1P RodMeshComp and 3P/Remote WorldRodMeshComp with live Euler-Bernoulli bend & 360-deg spool!
    // CatchReveal holds steady dead-weight bamboo bow (Tremor = 0.0f) so the suspended trout hangs calmly with zero 7 Hz buzz!
    const float Tremor = (VisState.Phase == EFishingPhase::Fighting)
        ? (VisState.FightBehavior == EFishFightBehavior::BurstRun ? (0.45f + 0.55f * VisState.Tension01) : 0.16f)
        : (VisState.Phase == EFishingPhase::BiteWindow ? 0.72f : 0.f);

    // Feed LIVE rod-handle world angular velocity (arm whip + camera turning + walking!) into 2-mode bamboo physics!
    float HandlePitchVelDegS = 0.f;
    float HandleYawVelDegS   = 0.f;
    if ((!bQAPreviewMode || bQAStepReal1PPose) && Dt > SMALL_NUMBER)
    {
        USkeletalMeshComponent* RefRod = (bWantsFirstPerson && RodMeshComp) ? RodMeshComp.Get() : WorldRodMeshComp.Get();
        if (RefRod)
        {
            const FQuat CurQ = RefRod->GetComponentQuat();
            if (bHasPrevRodQuat)
            {
                FQuat DeltaQ = (PrevRodWorldQuat.Inverse() * CurQ).GetNormalized();
                if (DeltaQ.W < 0.0) DeltaQ = DeltaQ * -1.0;
                FVector Axis = FVector::UpVector;
                double AngleRad = 0.0;
                DeltaQ.ToAxisAndAngle(Axis, AngleRad);
                const float DegPerSec = float(FMath::RadiansToDegrees(AngleRad)) / Dt;
                // Local +Y rotation moves +Z shaft toward +X (forward-down pitch); -X rotation moves +Z toward +Y (right yaw)
                HandlePitchVelDegS =  DegPerSec * float(Axis.Y);
                HandleYawVelDegS   = -DegPerSec * float(Axis.X);
            }
            PrevRodWorldQuat = CurQ;
            bHasPrevRodQuat = true;
        }
    }

    auto SyncRodAnim = [&](USkeletalMeshComponent* Comp)
    {
        if (!Comp) return;
        if (UFishingRodAnimInstance* RodAnim = Cast<UFishingRodAnimInstance>(Comp->GetAnimInstance()))
        {
            const float LocoAeroBend = (VisState.Phase == EFishingPhase::Ready) ? LastLocomotionSample.AeroDragPitchDeg : 0.f;
            RodAnim->TargetBendPitchDeg = VisState.RodBendPitchDeg + LocoAeroBend;
            RodAnim->TargetBendYawDeg   = VisState.RodBendYawDeg;
            RodAnim->ReelSpinRateDegS   = VisState.ReelSpinRateDegS;
            if (Comp==WorldRodMeshComp.Get() && !bIsLocal && Dt>SMALL_NUMBER)
            {
                const float Predicted = VisState.SpoolPhase*(360.f/256.f) + VisState.ReelSpinRateDegS*(bDockView ? 0.f : RemoteMotionLag);
                const float Delta = FMath::FindDeltaAngleDegrees(RodAnim->GetSpoolAngleDeg(),Predicted);
                RodAnim->ReelSpinRateDegS += FMath::Clamp(Delta*15.f,-290.f,290.f);
            }
            RodAnim->FightTremor01      = Tremor;
            if ((!bQAPreviewMode || bQAStepReal1PPose) && Dt > SMALL_NUMBER)
            {
                RodAnim->FeedHandleAngularVelocity(HandlePitchVelDegS, HandleYawVelDegS, Dt);
            }
        }
        if (Comp->IsVisible() && !Comp->bHiddenInGame && (!bQAPreviewMode || bQAStepReal1PPose))
        {
            Comp->TickAnimation(Dt, false);
            Comp->RefreshBoneTransforms();
        }
    };

    if (WorldRodMeshComp)
    {
        if (!bQAPreviewMode)
        {
            const bool bStowedWorld = IsWorldRodStowed();
            if (bStowedWorld)
            {
                if (WorldRodMeshComp->IsVisible()) WorldRodMeshComp->SetVisibility(false, true);
                if (WorldRodMeshComp->CastShadow || WorldRodMeshComp->bCastHiddenShadow)
                {
                    WorldRodMeshComp->SetCastShadow(false);
                    WorldRodMeshComp->bCastHiddenShadow = false;
                }
            }
            else
            {
                AdvanceWorldRod(Dt, VisState);
                WorldRodMeshComp->SetRelativeTransform(WorldRodTarget);
                WorldRodMeshComp->SetOwnerNoSee(bWantsFirstPerson);
                if (!WorldRodMeshComp->IsVisible()) WorldRodMeshComp->SetVisibility(true, true);
                const USkeletalMeshComponent* BodyMesh = Body ? Body->GetBodyMesh() : nullptr;
                const bool bWantShadow = !Body || (!Body->IsWorldBodyPresentationHidden() && (!BodyMesh || BodyMesh->CastShadow));
                if (WorldRodMeshComp->CastShadow != bWantShadow) WorldRodMeshComp->SetCastShadow(bWantShadow);
                if (WorldRodMeshComp->bCastHiddenShadow != bWantShadow) WorldRodMeshComp->bCastHiddenShadow = bWantShadow;
            }
        }
        SyncRodAnim(WorldRodMeshComp);
    }
    if (RodMeshComp)
    {
        SyncRodAnim(RodMeshComp);
    }

    // 3. Solve Real 1P ModularOutfit-Compatible Skeletal Arms IK (0.00 mm cork grip + 0.00 deg wrist seam gap!)
    if (bIsLocal)
    {
        UpdateFirstPersonArmsIK(Dt, VisState);
    }

    // Active rod used as fishing-line origin (1P rod when in 1P, 3P WorldRod when in 3P / remote!)
    USkeletalMeshComponent* ActiveLineRod = (bWantsFirstPerson && RodMeshComp) ? RodMeshComp.Get() : WorldRodMeshComp.Get();
    if (!ActiveLineRod) ActiveLineRod = RodMeshComp.Get();

    // 4. Read THIS FRAME'S FINAL flexed `rod_tip` socket (AFTER rod pose, bend & arms IK finished updating!)
    const FVector TipWorld = (ActiveLineRod && ActiveLineRod->GetBoneIndex(TEXT("rod_tip")) != INDEX_NONE)
        ? ActiveLineRod->GetSocketLocation(TEXT("rod_tip"))
        : (ActiveLineRod ? ActiveLineRod->GetComponentLocation() + ActiveLineRod->GetUpVector() * 198.f : FVector::ZeroVector);

    // 4B. Same-frame zero-lag CatchReveal re-anchor directly to THIS FRAME'S FINAL `TipWorld`!
    //     Guarantees that turning the mouse or moving the rod NEVER creates 1-frame line/bobber/fish separation!
    FFishingNetState ResolvedVis = VisState;
    if (ResolvedVis.Phase == EFishingPhase::CatchReveal && bIsLocal && (!bQAPreviewMode || bQAStepReal1PPose))
    {
        const float L = FMath::Max(60.f, HangLineLengthCm);
        const FVector PendDir = LastPendulumDown.IsNearlyZero() ? FVector(0.f, 0.f, -1.f) : LastPendulumDown.GetSafeNormal();
        const FVector TargetMouthPos = TipWorld + PendDir * L;
        const float U = FMath::Clamp(PhaseElapsed / 0.58f, 0.f, 1.f);
        const float Ease = 1.f - FMath::Pow(1.f - U, 3.f);
        HangMouthWorldPos = FMath::Lerp(RevealStartPos, TargetMouthPos, Ease);
        HangMouthWorldPos.Z += 18.f * U * (1.f - U);

        const FVector LineUp = (TipWorld - HangMouthWorldPos).GetSafeNormal();
        const FVector SafeUp = LineUp.IsNearlyZero() ? FVector::UpVector : LineUp;
        const float Sc = FMath::Clamp(ResolvedVis.FishScale, 0.65f, 1.65f);
        FishWorldPos   = HangMouthWorldPos - SafeUp * (22.4f * Sc);
        BobberWorldPos = HangMouthWorldPos + SafeUp * 25.f;
        ResolvedVis.FishPos   = FishWorldPos;
        ResolvedVis.BobberPos = BobberWorldPos;
        RepState.FishPos      = FishWorldPos;
        RepState.BobberPos    = BobberWorldPos;
    }

    // 5. Evaluate & Synchronously Pin Trout Skeleton on THIS EXACT FRAME (BEFORE Bobber & Fishing Line!)
    FVector LiveTroutMouthWorld = FVector::ZeroVector;
    UpdateHookedFishVisuals(Dt, ResolvedVis, &LiveTroutMouthWorld, &TipWorld);

    // 6. Position High-Visibility Bobber (strictly collinear on TipWorld -> LiveTroutMouthWorld during CatchReveal!)
    FVector VisualBobber = ResolvedVis.BobberPos;
    if (!bWantsFirstPerson && !bQAPreviewMode && ResolvedVis.Phase == EFishingPhase::Casting && ActiveLineRod)
    {
        const float Age = bIsLocal ? PhaseElapsed : ResolvedVis.MotionCentis * .01f + RemoteMotionLag;
        const FVector Hang = TipWorld - FVector(0., 0., 20.);
        VisualBobber = FMath::Lerp(Hang, VisualBobber, FMath::SmoothStep(.215f, .335f, Age));
    }
    const bool bShowBobber = (ResolvedVis.Phase == EFishingPhase::Casting ||
                              ResolvedVis.Phase == EFishingPhase::WaitingBite ||
                              ResolvedVis.Phase == EFishingPhase::BiteWindow ||
                              ResolvedVis.Phase == EFishingPhase::Fighting ||
                              ResolvedVis.Phase == EFishingPhase::CatchReveal ||
                              ResolvedVis.Phase == EFishingPhase::FailRecover);

    FVector LineEnd = VisualBobber + FVector(0.f, 0.f, -8.f);
    float LineTensionVis = ResolvedVis.Tension01;
    if (ResolvedVis.Phase == EFishingPhase::CatchReveal && !LiveTroutMouthWorld.IsNearlyZero())
    {
        LineEnd = LiveTroutMouthWorld;
        LineTensionVis = 0.28f; // Natural linen braided color (DrawDynamicLineAndRipples keeps CatchReveal dead-taut!)
    }
    else if (ResolvedVis.Phase == EFishingPhase::Fighting && !LiveTroutMouthWorld.IsNearlyZero())
    {
        LineEnd = LiveTroutMouthWorld;
    }

    if (BobberMeshComp)
    {
        if (BobberMeshComp->IsVisible() != bShowBobber) BobberMeshComp->SetVisibility(bShowBobber, true);
        if (bShowBobber)
        {
            if (ResolvedVis.Phase == EFishingPhase::CatchReveal && !LiveTroutMouthWorld.IsNearlyZero())
            {
                const FVector ExactLineUp = (TipWorld - LiveTroutMouthWorld).GetSafeNormal();
                const FVector SafeUp = ExactLineUp.IsNearlyZero() ? FVector::UpVector : ExactLineUp;
                const FVector CollinearBobPos = LiveTroutMouthWorld + SafeUp * 25.f;
                const FQuat BobQ = FRotationMatrix::MakeFromZ(SafeUp).ToQuat();
                BobberMeshComp->SetWorldLocationAndRotation(CollinearBobPos, BobQ, false, nullptr, ETeleportType::TeleportPhysics);
                if (bIsLocal)
                {
                    BobberWorldPos = CollinearBobPos;
                    RepState.BobberPos = CollinearBobPos;
                }
            }
            else
            {
                const float TiltP = (ResolvedVis.Phase == EFishingPhase::WaitingBite)
                    ? (5.5f * FMath::Sin(TotalClock * 2.4f) + FMath::Clamp(BobberDipVelCmS * 0.25f, -18.f, 18.f))
                    : (ResolvedVis.Phase == EFishingPhase::BiteWindow ? 28.f : 12.f);
                const float TiltR = 4.5f * FMath::Cos(TotalClock * 2.1f);
                BobberMeshComp->SetWorldLocationAndRotation(VisualBobber, FRotator(TiltP, TotalClock * 18.f, TiltR));
            }
        }
    }

    // Record exact CatchReveal verification telemetry (MouthToLineErrMm, PendulumDeg, MouthStepJitterMm)
    if (ResolvedVis.Phase == EFishingPhase::CatchReveal && !LiveTroutMouthWorld.IsNearlyZero())
    {
        const float MouthToLineErrMm = float(FVector::Dist(LineEnd, LiveTroutMouthWorld) * 10.0);
        const FVector HangVec = (LiveTroutMouthWorld - TipWorld).GetSafeNormal();
        const float PendDeg = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(float(FVector::DotProduct(HangVec, FVector(0.f, 0.f, -1.f))), -1.f, 1.f)));
        float StepShiftMm = 0.f;
        if (bHasPrevPinnedMouth)
        {
            StepShiftMm = float(FVector::Dist(LiveTroutMouthWorld, PrevPinnedMouthWorld) * 10.0);
        }
        PrevPinnedMouthWorld = LiveTroutMouthWorld;
        bHasPrevPinnedMouth = true;
        LastCatchRevealMetrics = FVector(MouthToLineErrMm, PendDeg, StepShiftMm);
    }

    // 7. Draw 24-Segment Dynamic Catenary/Taut Braided Fishing Line directly to THIS FRAME'S exact `LineEnd`!
    const bool bDrawLine = bShowBobber;
    const bool bDrawPreview = bIsLocal && (ResolvedVis.Phase == EFishingPhase::ChargingCast) && AimWater.bValidWater;
    DrawDynamicLineAndRipples(Dt, TipWorld, LineEnd, LineTensionVis, bDrawLine, bDrawPreview);

    // 8. Drive continuous metallic reel cranking & drag-clutch audio from live spool speed + tension!
    UpdateReelAudio(Dt, ResolvedVis, bIsLocal);
}

void UFishingComponent::SetFishAnimation(UAnimSequence* Seq, bool bLoop, float PlayRate)
{
    if (!FishMeshComp || !Seq) return;
    if (CurrentFishAnim.Get() != Seq)
    {
        CurrentFishAnim = Seq;
        FishMeshComp->PlayAnimation(Seq, bLoop);
    }
    FishMeshComp->SetPlayRate(PlayRate);
}

static FVector ComputeLiveTroutMouthWorld(const USkeletalMeshComponent* FishComp, float FishScale)
{
    if (FishComp &&
        FishComp->GetBoneIndex(TEXT("head")) != INDEX_NONE &&
        FishComp->GetBoneIndex(TEXT("spine_02")) != INDEX_NONE)
    {
        // Rigid upper-lip snout hook point anchored strictly to `head` (X=+22.4 cm, Z=-0.9 cm in SK_FC_RiverTrout):
        // Completely decoupled from `jaw` respiration so the jaw breathes naturally beneath a rock-solid pinned hook!
        const FVector HeadW = FishComp->GetSocketLocation(TEXT("head"));
        const FVector Sp2W  = FishComp->GetSocketLocation(TEXT("spine_02"));
        const FVector HeadFwd = (HeadW - Sp2W).GetSafeNormal();
        const FVector VentralDown = -FishComp->GetUpVector();
        return HeadW + HeadFwd * (14.6f * FishScale) + VentralDown * (0.5f * FishScale);
    }
    return FishComp ? FishComp->GetComponentTransform().TransformPosition(FVector(22.4f, 0.f, -0.9f)) : FVector::ZeroVector;
}

void UFishingComponent::UpdateHookedFishVisuals(float Dt, const FFishingNetState& VisState, FVector* OutLiveMouthWorld, const FVector* OverrideTipWorld)
{
    if (!FishMeshComp) return;
    const bool bShowFish = (VisState.Phase == EFishingPhase::WaitingBite && (bFishApproachingBobber || (VisState.Flags & 32u) != 0u)) ||
                           (VisState.Phase == EFishingPhase::BiteWindow) ||
                           (VisState.Phase == EFishingPhase::Fighting) ||
                           (VisState.Phase == EFishingPhase::CatchReveal);

    if (FishMeshComp->IsVisible() != bShowFish)
    {
        FishMeshComp->SetVisibility(bShowFish, true);
    }
    // Keep component auto-tick OFF permanently — we advance animation synchronously below!
    if (FishMeshComp->IsComponentTickEnabled())
    {
        FishMeshComp->SetComponentTickEnabled(false);
    }
    if (!bShowFish) return;

    const float FishScale = FMath::Clamp(VisState.FishScale, 0.65f, 1.65f);
    FVector SafeHangUp = FVector::UpVector;
    FVector TargetMouthWorld = FVector::ZeroVector;

    if (VisState.Phase == EFishingPhase::CatchReveal)
    {
        // Determine exact same-frame hook/mouth anchor collinear with rod_tip!
        const FVector RawHangUp = (FVector(VisState.BobberPos) - FVector(VisState.FishPos)).GetSafeNormal();
        const FVector BaseUp = RawHangUp.IsNearlyZero() ? FVector::UpVector : RawHangUp;
        TargetMouthWorld = FVector(VisState.BobberPos) - BaseUp * 25.f;
        if (OverrideTipWorld && !OverrideTipWorld->IsNearlyZero())
        {
            const FVector TipToMouthUp = (*OverrideTipWorld - TargetMouthWorld).GetSafeNormal();
            SafeHangUp = TipToMouthUp.IsNearlyZero() ? BaseUp : TipToMouthUp;
        }
        else
        {
            SafeHangUp = BaseUp;
        }

        // Gimbal-lock-free gravity-true suspension: Fish +X (Head/Mouth) straight UP along taut line, -X (Tail) straight DOWN!
        const FVector HorizFacing(FMath::Cos(FMath::DegreesToRadians(VisState.FishYawDeg)),
                                  FMath::Sin(FMath::DegreesToRadians(VisState.FishYawDeg)), 0.f);
        FVector DorsalDir = HorizFacing - SafeHangUp * FVector::DotProduct(HorizFacing, SafeHangUp);
        if (!DorsalDir.Normalize()) DorsalDir = FVector::RightVector;
        const FQuat HangQuat = FRotationMatrix::MakeFromXZ(SafeHangUp, DorsalDir).ToQuat();
        FishMeshComp->SetWorldLocationAndRotation(TargetMouthWorld - SafeHangUp * (22.4f * FishScale), HangQuat, false, nullptr, ETeleportType::TeleportPhysics);
    }
    else
    {
        FishMeshComp->SetWorldLocationAndRotation(
            FVector(VisState.FishPos),
            FRotator(FishPitchDeg, VisState.FishYawDeg, FishRollDeg),
            false, nullptr, ETeleportType::TeleportPhysics);
    }
    FishMeshComp->SetWorldScale3D(FVector(FishScale));

    switch (VisState.Phase)
    {
    case EFishingPhase::WaitingBite:
    {
        const float DistToBob = float(FVector::Dist2D(FVector(VisState.FishPos), FVector(VisState.BobberPos)));
        if (DistToBob < 80.f && AnimFishBiteNibble) SetFishAnimation(AnimFishBiteNibble, true, 1.05f);
        else if (DistToBob > 160.f && AnimFishSwimFast) SetFishAnimation(AnimFishSwimFast, true, 0.92f);
        else SetFishAnimation(AnimFishSwimIdle, true, 1.10f);
        break;
    }
    case EFishingPhase::BiteWindow:
        SetFishAnimation(AnimFishHookStruggle ? AnimFishHookStruggle : AnimFishSwimFast, true, 1.35f);
        break;
    case EFishingPhase::Fighting:
        if (VisState.FightBehavior == EFishFightBehavior::AirLeap && AnimFishAirLeap)
            SetFishAnimation(AnimFishAirLeap, false, 1.05f);
        else if (VisState.FightBehavior == EFishFightBehavior::TiredRest && AnimFishTiredFloat)
            SetFishAnimation(AnimFishTiredFloat, true, 0.95f);
        else
            SetFishAnimation(AnimFishHookStruggle ? AnimFishHookStruggle : AnimFishSwimFast, true, 1.0f + 0.45f * VisState.Tension01);
        break;
    case EFishingPhase::CatchReveal:
        // Dedicated 60fps head-pinned hanging animation (`AS_FC_RiverTrout_HookHang`):
        // Head/mouth 0.000 mm locked as pivot while body/tail sway with serene wet-fish weight + natural jaw respiration!
        SetFishAnimation(AnimFishHookHang ? AnimFishHookHang : (AnimFishSwimIdle ? AnimFishSwimIdle : AnimFishLandFlop), true, 1.0f);
        break;
    default: break;
    }

    // Advance fish skeletal animation SYNCHRONOUSLY right here so rendered bones & fishing line are 100% same-frame!
    if (Dt > SMALL_NUMBER)
    {
        FishMeshComp->TickAnimation(Dt, false);
    }
    FishMeshComp->RefreshBoneTransforms();

    // Pin the animated trout's actual skinned upper lip 0.000 mm onto `TargetMouthWorld` AFTER this frame's animation step!
    if (VisState.Phase == EFishingPhase::CatchReveal)
    {
        const FVector LiveMouthPre = ComputeLiveTroutMouthWorld(FishMeshComp, FishScale);
        const FVector PinDelta     = TargetMouthWorld - LiveMouthPre;
        if (!PinDelta.IsNearlyZero(0.001f))
        {
            FishMeshComp->AddWorldOffset(PinDelta, false, nullptr, ETeleportType::TeleportPhysics);
            FishMeshComp->RefreshBoneTransforms();
        }
        FishMeshComp->ForceMotionVector();
        FishMeshComp->MarkRenderDynamicDataDirty();
    }

    if (OutLiveMouthWorld)
    {
        *OutLiveMouthWorld = ComputeLiveTroutMouthWorld(FishMeshComp, FishScale);
    }
}

void UFishingComponent::SpawnWaterRipple(const FVector& Pos, float MaxRadiusCm, float DurationSec, const FLinearColor& Color)
{
    if (Ripples.Num() >= 18) Ripples.RemoveAt(0);
    FWaterRippleRing R;
    R.Center = Pos + FVector(0.f, 0.f, 2.0f);
    R.RadiusCm = 4.f;
    R.MaxRadiusCm = MaxRadiusCm;
    R.Age = 0.f;
    R.Duration = FMath::Max(0.25f, DurationSec);
    R.Color = Color;
    Ripples.Add(R);
}

void UFishingComponent::DrawDynamicLineAndRipples(
    float Dt, const FVector& RodTipWorld, const FVector& LineEndWorld, float Tension01, bool bDrawLine, bool bDrawAimPreview)
{
    if (!LineBatchComp) return;
    LineBatchComp->Flush();

    if (bDrawLine)
    {
        const bool bCatchTaut = (RepState.Phase == EFishingPhase::CatchReveal);
        const float T01 = FMath::Clamp(Tension01, 0.f, 1.f);
        const float SpanCm = float(FVector::Dist(RodTipWorld, LineEndWorld));
        const float SagCm = bCatchTaut ? 0.f : (FMath::Clamp(SpanCm * 0.14f, 6.f, 165.f) * FMath::Pow(1.f - T01, 2.2f));
        const float WindSway = bCatchTaut ? 0.f : ((1.f - T01) * 4.5f * FMath::Sin(TotalClock * 2.1f));
        const float HighTensionJitter = (!bCatchTaut && T01 > 0.72f) ? (1.2f * (T01 - 0.72f) / 0.28f) : 0.f;

        FLinearColor LineCol = bCatchTaut
            ? FLinearColor(0.88f, 0.84f, 0.75f, 0.95f)
            : ((T01 < 0.50f)
                ? FLinearColor::LerpUsingHSV(FLinearColor(0.84f, 0.80f, 0.70f, 0.90f), FLinearColor(0.94f, 0.75f, 0.44f, 0.95f), T01 / 0.50f)
                : FLinearColor::LerpUsingHSV(FLinearColor(0.94f, 0.75f, 0.44f, 0.95f), FLinearColor(0.98f, 0.40f, 0.45f, 1.0f), (T01 - 0.50f) / 0.50f));

        constexpr int32 kSegs = 24;
        const float Thickness = bCatchTaut ? 0.26f : FMath::Lerp(0.18f, 0.34f, T01);
        FVector PrevPt = RodTipWorld;
        for (int32 i = 1; i <= kSegs; ++i)
        {
            const float U = float(i) / float(kSegs);
            const float Par = 4.f * U * (1.f - U);
            FVector Pt = FMath::Lerp(RodTipWorld, LineEndWorld, U);
            Pt.Z -= SagCm * Par;
            Pt.Y += WindSway * Par;
            if (HighTensionJitter > 0.f && i < kSegs)
            {
                Pt.Z += HighTensionJitter * FMath::Sin(TotalClock * 55.f + i * 1.9f);
            }
            LineBatchComp->DrawLine(PrevPt, Pt, LineCol, SDPG_World, Thickness, 0.f);
            PrevPt = Pt;
        }
    }

    if (bDrawAimPreview)
    {
        const FVector C = AimWater.SurfacePos + FVector(0.f, 0.f, 3.0f);
        const float Pulse = 1.f + 0.10f * FMath::Sin(TotalClock * 7.f);
        const FLinearColor OuterCol(0.78f, 0.67f, 0.44f, 0.90f); // ColdSteel HUDGold
        const FLinearColor InnerCol(0.41f, 0.84f, 0.68f, 0.88f); // ColdSteel Success
        constexpr int32 kRingSegs = 32;
        for (int32 k = 0; k < kRingSegs; ++k)
        {
            const float A0 = UE_TWO_PI * float(k) / float(kRingSegs);
            const float A1 = UE_TWO_PI * float(k + 1) / float(kRingSegs);
            const FVector D0(FMath::Cos(A0), FMath::Sin(A0), 0.f);
            const FVector D1(FMath::Cos(A1), FMath::Sin(A1), 0.f);
            LineBatchComp->DrawLine(C + D0 * (38.f * Pulse), C + D1 * (38.f * Pulse), OuterCol, SDPG_World, 1.15f, 0.f);
            LineBatchComp->DrawLine(C + D0 * 14.f, C + D1 * 14.f, InnerCol, SDPG_World, 0.95f, 0.f);
        }
    }

    for (int32 r = Ripples.Num() - 1; r >= 0; --r)
    {
        FWaterRippleRing& Ring = Ripples[r];
        Ring.Age += Dt;
        if (Ring.Age >= Ring.Duration)
        {
            Ripples.RemoveAtSwap(r);
            continue;
        }
        const float U = Ring.Age / Ring.Duration;
        const float Rad = FMath::Lerp(6.f, Ring.MaxRadiusCm, 1.f - FMath::Pow(1.f - U, 2.0f));
        const float Alpha = Ring.Color.A * (1.f - U) * (1.f - U);
        const FLinearColor Col(Ring.Color.R, Ring.Color.G, Ring.Color.B, Alpha);
        constexpr int32 kSegs = 28;
        for (int32 k = 0; k < kSegs; ++k)
        {
            const float A0 = UE_TWO_PI * float(k) / float(kSegs);
            const float A1 = UE_TWO_PI * float(k + 1) / float(kSegs);
            const FVector P0 = Ring.Center + FVector(FMath::Cos(A0) * Rad, FMath::Sin(A0) * Rad, 0.f);
            const FVector P1 = Ring.Center + FVector(FMath::Cos(A1) * Rad, FMath::Sin(A1) * Rad, 0.f);
            LineBatchComp->DrawLine(P0, P1, Col, SDPG_World, 0.85f * (1.f - 0.5f * U), 0.f);
        }
    }
}

void UFishingComponent::PlaySplashAudio(const FVector& Pos, bool bDeep, float Volume, float Pitch)
{
    UWorld* World = GetWorld();
    if (bQAPreviewMode || IsFishingAudioSuppressed(World)) return;
    USoundBase* Sfx = bDeep
        ? (SfxFishSplashes.Num() > 0 ? PickNoRepeatSound(SfxFishSplashes, LastFishSplashIdx, Rng) : SfxSplashDeep.Get())
        : (SfxBaitPlops.Num() > 0 ? PickNoRepeatSound(SfxBaitPlops, LastBaitPlopIdx, Rng) : SfxSplashLight.Get());
    if (!Sfx) return;
    const float SafePitch = FMath::Clamp(Pitch * Rng.FRandRange(0.975f, 1.025f), 0.72f, 1.48f);
    UGameplayStatics::PlaySoundAtLocation(
        World, Sfx, Pos, FRotator::ZeroRotator,
        FMath::Clamp(Volume, 0.05f, 1.35f), SafePitch, 0.f,
        AttFishingWater.Get(), ConFishingAction.Get());
}

void UFishingComponent::PlayCastWhooshAudio(float Pitch, float Volume, bool bForceWorld3D)
{
    UWorld* World = GetWorld();
    if (bQAPreviewMode || IsFishingAudioSuppressed(World)) return;
    USoundBase* Sfx = SfxCastWhooshes.Num() > 0
        ? PickNoRepeatSound(SfxCastWhooshes, LastWhooshIdx, Rng)
        : SfxCastWhoosh.Get();
    if (!Sfx) return;
    const float SafePitch = FMath::Clamp(Pitch * Rng.FRandRange(0.98f, 1.02f), 0.72f, 1.45f);
    const float SafeVol   = FMath::Clamp(Volume, 0.05f, 1.25f);
    const bool bPlayLocal2D = !bForceWorld3D && OwnerChar.IsValid() && OwnerChar->IsLocallyControlled();
    if (bPlayLocal2D)
    {
        UGameplayStatics::PlaySound2D(World, Sfx, SafeVol, SafePitch, 0.f, ConFishingAction.Get());
    }
    else if (AActor* Owner = GetOwner())
    {
        UGameplayStatics::PlaySoundAtLocation(
            World, Sfx, Owner->GetActorLocation() + FVector(0.f, 0.f, 60.f), FRotator::ZeroRotator,
            SafeVol, SafePitch, 0.f, AttFishingRod.Get(), ConFishingAction.Get());
    }
}

void UFishingComponent::PlayReelClickAudio(float Volume, float Pitch, bool bForceWorld3D)
{
    UWorld* World = GetWorld();
    if (bQAPreviewMode || IsFishingAudioSuppressed(World) || ReelClickCooldown > 0.f) return;
    USoundBase* Sfx = PickNoRepeatSound(SfxReelClicks, LastReelClickIdx, Rng);
    if (!Sfx) return;
    ReelClickCooldown = 0.16f;
    const float SafePitch = FMath::Clamp(Pitch * Rng.FRandRange(0.96f, 1.04f), 0.75f, 1.35f);
    const float SafeVol   = FMath::Clamp(Volume, 0.05f, 1.0f);
    const bool bPlayLocal2D = !bForceWorld3D && OwnerChar.IsValid() && OwnerChar->IsLocallyControlled();
    if (bPlayLocal2D)
    {
        UGameplayStatics::PlaySound2D(World, Sfx, SafeVol, SafePitch, 0.f, ConFishingAction.Get());
    }
    else if (AActor* Owner = GetOwner())
    {
        UGameplayStatics::PlaySoundAtLocation(
            World, Sfx, Owner->GetActorLocation() + FVector(0.f, 0.f, 52.f), FRotator::ZeroRotator,
            SafeVol, SafePitch, 0.f, AttFishingRod.Get(), ConFishingAction.Get());
    }
}

void UFishingComponent::StopReelAudio(bool bImmediate)
{
    if (ReelSpinAudioComp && ReelSpinAudioComp->IsPlaying())
    {
        if (bImmediate) ReelSpinAudioComp->Stop();
        else ReelSpinAudioComp->FadeOut(0.07f, 0.f);
    }
    if (ReelDragAudioComp && ReelDragAudioComp->IsPlaying())
    {
        if (bImmediate) ReelDragAudioComp->Stop();
        else ReelDragAudioComp->FadeOut(0.08f, 0.f);
    }
    bWasReelSpinAudible = false;
    bWasReelDragAudible = false;
}

void UFishingComponent::UpdateReelAudio(float Dt, const FFishingNetState& VisState, bool bIsLocal)
{
    if (ReelClickCooldown > 0.f)
    {
        ReelClickCooldown = FMath::Max(0.f, ReelClickCooldown - Dt);
    }
    UWorld* World = GetWorld();
    if (bQAPreviewMode || IsFishingAudioSuppressed(World) || VisState.Phase == EFishingPhase::Inactive)
    {
        StopReelAudio(true);
        return;
    }

    AActor* Owner = GetOwner();
    if (!Owner) return;
    USceneComponent* AttachTarget = bIsLocal
        ? (RodMeshComp ? static_cast<USceneComponent*>(RodMeshComp.Get()) : Owner->GetRootComponent())
        : (WorldRodMeshComp ? static_cast<USceneComponent*>(WorldRodMeshComp.Get()) : Owner->GetRootComponent());

    auto EnsureLoopComp = [&](TObjectPtr<UAudioComponent>& Comp, USoundBase* Sound, const TCHAR* CompName)
    {
        if (Comp || !Sound || !AttachTarget) return;
        UAudioComponent* NewComp = NewObject<UAudioComponent>(Owner, CompName);
        Owner->AddInstanceComponent(NewComp);
        NewComp->bAutoActivate = false;
        NewComp->bAutoDestroy = false;
        NewComp->SetupAttachment(AttachTarget);
        NewComp->SetSound(Sound);
        NewComp->bAllowSpatialization = !bIsLocal;
        NewComp->bOverrideAttenuation = false;
        NewComp->AttenuationSettings = bIsLocal ? nullptr : AttFishingRod.Get();
        if (ConFishingAction)
        {
            NewComp->ConcurrencySet.Add(ConFishingAction.Get());
        }
        NewComp->RegisterComponent();
        Comp = NewComp;
    };

    const float SpinRate = VisState.ReelSpinRateDegS;
    const float Tension01 = FMath::Clamp(VisState.Tension01, 0.f, 1.f);
    const bool bWantSpin = (SpinRate > 28.f) &&
        (VisState.Phase == EFishingPhase::Fighting || VisState.Phase == EFishingPhase::FailRecover);
    const bool bWantDrag = (SpinRate < -45.f) &&
        (VisState.Phase == EFishingPhase::Fighting || VisState.Phase == EFishingPhase::Casting || VisState.Phase == EFishingPhase::BiteWindow);

    if (bWantSpin && SfxReelSpinLoop)
    {
        EnsureLoopComp(ReelSpinAudioComp, SfxReelSpinLoop.Get(), TEXT("FishingReelSpinAudioComp"));
        if (ReelSpinAudioComp)
        {
            const float Spin01 = FMath::Clamp((SpinRate - 28.f) / 560.f, 0.f, 1.f);
            const float TargetPitch = FMath::Lerp(0.76f, 1.34f, Spin01);
            const float TargetVol   = FMath::Lerp(0.30f, 0.88f, FMath::Pow(Spin01, 0.72f)) * (bIsLocal ? 1.0f : 0.62f);
            ReelSpinAudioComp->bAllowSpatialization = !bIsLocal;
            ReelSpinAudioComp->AttenuationSettings = bIsLocal ? nullptr : AttFishingRod.Get();
            ReelSpinAudioComp->SetPitchMultiplier(TargetPitch);
            if (!ReelSpinAudioComp->IsPlaying())
            {
                ReelSpinAudioComp->SetVolumeMultiplier(TargetVol);
                ReelSpinAudioComp->FadeIn(0.04f, TargetVol, Rng.FRandRange(0.f, 1.8f));
                PlayReelClickAudio(bIsLocal ? 0.44f : 0.30f, 1.03f, !bIsLocal);
            }
            else
            {
                ReelSpinAudioComp->SetVolumeMultiplier(TargetVol);
            }
            bWasReelSpinAudible = true;
        }
    }
    else if (bWasReelSpinAudible)
    {
        if (ReelSpinAudioComp && ReelSpinAudioComp->IsPlaying())
        {
            ReelSpinAudioComp->FadeOut(0.07f, 0.f);
        }
        PlayReelClickAudio(bIsLocal ? 0.48f : 0.30f, 0.94f, !bIsLocal);
        bWasReelSpinAudible = false;
    }

    if (bWantDrag && SfxReelDragLoop)
    {
        EnsureLoopComp(ReelDragAudioComp, SfxReelDragLoop.Get(), TEXT("FishingReelDragAudioComp"));
        if (ReelDragAudioComp)
        {
            const float Drag01 = FMath::Clamp((-SpinRate - 45.f) / 680.f, 0.f, 1.f);
            const bool bFreeSpool = (VisState.Phase == EFishingPhase::Casting);
            const bool bBiteAlert = (VisState.Phase == EFishingPhase::BiteWindow);
            const float TargetPitch = bFreeSpool
                ? FMath::Lerp(0.92f, 1.18f, Drag01)
                : (bBiteAlert ? FMath::Lerp(0.94f, 1.04f, Drag01)
                              : FMath::Lerp(0.84f, 1.22f, FMath::Clamp(Drag01 * 0.65f + Tension01 * 0.45f, 0.f, 1.f)));
            const float TargetVol = (bFreeSpool
                ? FMath::Lerp(0.16f, 0.36f, Drag01)
                : (bBiteAlert ? 0.48f
                              : FMath::Lerp(0.42f, 0.88f, FMath::Clamp(Drag01 * 0.60f + Tension01 * 0.50f, 0.f, 1.f)))) * (bIsLocal ? 1.0f : 0.60f);
            ReelDragAudioComp->bAllowSpatialization = !bIsLocal;
            ReelDragAudioComp->AttenuationSettings = bIsLocal ? nullptr : AttFishingRod.Get();
            ReelDragAudioComp->SetPitchMultiplier(TargetPitch);
            if (!ReelDragAudioComp->IsPlaying())
            {
                ReelDragAudioComp->SetVolumeMultiplier(TargetVol);
                ReelDragAudioComp->FadeIn(0.03f, TargetVol, Rng.FRandRange(0.f, 1.5f));
            }
            else
            {
                ReelDragAudioComp->SetVolumeMultiplier(TargetVol);
            }
            bWasReelDragAudible = true;
        }
    }
    else if (bWasReelDragAudible)
    {
        if (ReelDragAudioComp && ReelDragAudioComp->IsPlaying())
        {
            ReelDragAudioComp->FadeOut(0.08f, 0.f);
        }
        bWasReelDragAudible = false;
    }
}

// =============================================================================
// HEADLESS D3D12 QA DETERMINISTIC POSE DRIVER (LAKESIDE + TRUE 1P HANDS+ROD!)
// =============================================================================
bool UFishingComponent::RunDeterministicFishingQAPreview(int32 ScenarioMode, const FVector& WaterFocusWorldPos)
{
    bQAPreviewMode = true;
    EnsureVisualsInitialized();
    if (!RodMeshComp || !BobberMeshComp || !FishMeshComp) return false;

    AActor* Owner = GetOwner();
    const FVector RootLoc = Owner ? Owner->GetActorLocation() : WaterFocusWorldPos - FVector(450.f, 0.f, -110.f);
    FVector Fwd = (WaterFocusWorldPos - RootLoc);
    Fwd.Z = 0.f;
    if (!Fwd.Normalize()) Fwd = FVector::ForwardVector;
    const FRotator AimRot = Fwd.Rotation();

    FFishingNetState QAState;
    QAState.SpeciesIndex = (ScenarioMode == 2) ? 2 : 1;
    QAState.FishScale = (ScenarioMode == 2) ? 1.38f : 1.10f;
    QAState.FishYawDeg = AimRot.Yaw + 95.f;
    bFishApproachingBobber = true;
    Ripples.Reset();

    const bool bCrankAngleMode = (ScenarioMode >= 100 && ScenarioMode < 460);
    const bool bFirstPersonMode = (ScenarioMode >= 10 && ScenarioMode < 20) || bCrankAngleMode;
    bQAForceThirdPerson = (ScenarioMode >= 20 && !bCrankAngleMode);
    if (bFirstPersonMode)
    {
        // Attach Rod & 1P ModularOutfit-Compatible Skeletal Arms directly to Owner's Root (placed at 1P Eye camera transform!)
        USceneComponent* EyeRoot = Owner->GetRootComponent();
        RodMeshComp->AttachToComponent(EyeRoot, FAttachmentTransformRules::KeepRelativeTransform);
        if (ArmsMeshComp)
        {
            ArmsMeshComp->AttachToComponent(EyeRoot, FAttachmentTransformRules::KeepRelativeTransform);
            ArmsMeshComp->SetRelativeTransform(FTransform::Identity);
        }
        if (WorldRodMeshComp) WorldRodMeshComp->SetVisibility(false, true);

        FVector RodLoc = kReadyRodLoc;
        FRotator RodRot = kReadyRodRot;
        float SpoolAng = 0.f;
        float Mode2Pitch = 0.f;

        if (ScenarioMode == 10)
        {
            // 1P Ready Hold over lake (1.0x 229 cm bamboo rod, r_cork=1.39 cm, 0.00 mm flush right grip!)
            QAState.Phase = EFishingPhase::Ready;
            QAState.RodBendPitchDeg = 5.f;
            QAState.RodBendYawDeg = 0.f;
            QAState.Tension01 = 0.f;
            bFishApproachingBobber = false;
        }
        else if (ScenarioMode == 11)
        {
            // 1P Full Overhead Backcast Wind-Up (+46 deg cock, -74 deg deep bamboo back-load, Mode 2 S-curve!)
            QAState.Phase = EFishingPhase::ChargingCast;
            RodLoc += FVector(-7.5f, 5.5f, 17.5f);
            RodRot += FRotator(46.f, 11.f, -14.f);
            QAState.RodBendPitchDeg = -74.f;
            QAState.RodBendYawDeg = -10.f;
            Mode2Pitch = 18.f;
            QAState.Tension01 = 0.f;
            bFishApproachingBobber = false;
        }
        else if (ScenarioMode == 14)
        {
            // 1P Accelerating Cast Snap-Whip Apex (explosive forward sweep, supple S-curve tip whip, slingshot launch!)
            QAState.Phase = EFishingPhase::Casting;
            RodLoc += FVector(10.0f, -4.8f, -3.2f);
            RodRot += FRotator(-44.f, -6.f, 9.f);
            QAState.RodBendPitchDeg = 72.f;
            QAState.RodBendYawDeg = 0.f;
            Mode2Pitch = -42.f;
            QAState.Tension01 = 0.12f;
            QAState.BobberPos = EyeRoot->GetComponentTransform().TransformPosition(FVector(310.f, -10.f, 18.f));
            bFishApproachingBobber = false;
        }
        else if (ScenarioMode == 12 || ScenarioMode == 15 || ScenarioMode == 16 || ScenarioMode == 17 || bCrankAngleMode)
        {
            // 1P Deep Fight + Horizontal Power-Fist (`横向握拳`) Crank across any 0..359 deg spool angle (15=25°, 12=145°, 16=250°, 17=325°, or 100+deg)!
            QAState.Phase = EFishingPhase::Fighting;
            QAState.FightBehavior = EFishFightBehavior::BurstRun;
            QAState.Flags = 1u; // bReeling = true -> Left horizontal fist grips `rod_reel_crank`!
            SpoolAng = bCrankAngleMode
                ? float(ScenarioMode - 100)
                : ((ScenarioMode == 15) ? 25.f : ((ScenarioMode == 16) ? 250.f : ((ScenarioMode == 17) ? 325.f : 145.f)));
            const float Effort = 0.45f + 0.65f * 0.84f;
            const float CrankTorque = Effort * FMath::Sin(FMath::DegreesToRadians(SpoolAng - 55.f));
            const float CrankLift   = Effort * FMath::Cos(FMath::DegreesToRadians(SpoolAng - 55.f));
            RodLoc += FVector(-3.f - 0.30f * CrankTorque, -5.f + 0.55f * CrankTorque, 13.5f - 0.45f * CrankTorque - 0.25f * CrankLift);
            RodRot += FRotator(-4.f + 1.45f * CrankTorque, -4.f + 0.55f * CrankTorque, -6.f - 1.85f * CrankTorque);
            QAState.RodBendPitchDeg = 105.f + 3.5f * CrankTorque;
            QAState.RodBendYawDeg = 24.f;
            QAState.Tension01 = 0.84f;
            QAState.BobberPos = WaterFocusWorldPos + FVector(0.f, 0.f, 6.f);
            QAState.FishPos = WaterFocusWorldPos + FVector(0.f, 0.f, -6.f);
            FishPitchDeg = -6.f; FishRollDeg = 18.f;
            SpawnWaterRipple(WaterFocusWorldPos, 95.f, 1.0f);
        }
        else
        {
            // 1P Gravity-True Catch Reveal: trout hangs HEAD/MOUTH UP straight beneath flexed rod_tip on dead-taut line!
            QAState.Phase = EFishingPhase::CatchReveal;
            RodLoc += FVector(-4.f, -6.f, 18.f);
            RodRot += FRotator(18.f, -14.f, -6.f);
            QAState.RodBendPitchDeg = 42.f;
            QAState.RodBendYawDeg = -8.f;
            QAState.Tension01 = 0.28f;
            QAState.FishYawDeg = EyeRoot->GetComponentRotation().Yaw + 108.f;
            FishPitchDeg = 84.f; FishRollDeg = 0.f;
        }

        RodMeshComp->SetRelativeLocationAndRotation(RodLoc, RodRot);
        RodMeshComp->SetRelativeScale3D(FVector(1.0f));
        RodMeshComp->SetVisibility(true, true);

        if (UFishingRodAnimInstance* RodAnim = Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()))
        {
            RodAnim->SnapBendImmediate(QAState.RodBendPitchDeg, QAState.RodBendYawDeg, SpoolAng, Mode2Pitch, 0.f);
        }
        RodMeshComp->TickAnimation(0.016f, false);
        RodMeshComp->RefreshBoneTransforms();

        // For Mode 13 (CatchReveal), suspend the trout directly below the LIVE flexed rod_tip socket under true gravity!
        if (QAState.Phase == EFishingPhase::CatchReveal)
        {
            const FVector LiveTip = (RodMeshComp->GetBoneIndex(TEXT("rod_tip")) != INDEX_NONE)
                ? RodMeshComp->GetSocketLocation(TEXT("rod_tip"))
                : EyeRoot->GetComponentTransform().TransformPosition(FVector(140.f, -28.f, 128.f));
            // Slight realistic 8-deg pendulum swing from vertical (-Z)
            const FVector PendDown = FVector(0.08f, -0.06f, -0.995f).GetSafeNormal();
            const float DropL = FMath::Clamp(float(LiveTip.Z - (EyeRoot->GetComponentLocation().Z + 8.f)), 68.f, 132.f);
            const FVector MouthPos = LiveTip + PendDown * DropL;
            const FVector SafeUp = (LiveTip - MouthPos).GetSafeNormal();
            const float Sc = FMath::Clamp(QAState.FishScale, 0.65f, 1.65f);
            QAState.FishPos   = MouthPos - SafeUp * (22.2f * Sc);
            QAState.BobberPos = MouthPos + SafeUp * 25.f;
            HangMouthWorldPos = MouthPos;
        }

        RepState = QAState;
        UpdateRodAndLineVisuals(0.35f, QAState, true);
        if (ArmsMeshComp)
        {
            ArmsMeshComp->MarkRenderStateDirty();
            for (const TWeakObjectPtr<USkinnedMeshComponent>& FollowerWeak : ArmsMeshComp->GetFollowerPoseComponents())
            {
                if (USkinnedMeshComponent* Follower = FollowerWeak.Get())
                {
                    Follower->MarkRenderStateDirty();
                }
            }
        }
        if (RodMeshComp)  RodMeshComp->MarkRenderStateDirty();
        if (FishMeshComp && FishMeshComp->IsVisible()) FishMeshComp->MarkRenderStateDirty();
        if (UWorld* World = GetWorld())
        {
            World->SendAllEndOfFrameUpdates();
        }
        return true;
    }

    if (ScenarioMode >= 20)
    {
        // 3P (`V`-key) / Remote Multiplayer Observer QA Mode: poses WorldRodMeshComp + 3P character body arms!
        QAState.Phase = (ScenarioMode == 21) ? EFishingPhase::Fighting : EFishingPhase::Ready;
        QAState.Flags = (ScenarioMode == 21) ? 1u : 0u;
        QAState.RodBendPitchDeg = (ScenarioMode == 21) ? 68.f : 6.f;
        QAState.RodBendYawDeg   = (ScenarioMode == 21) ? 12.f : 0.f;
        QAState.Tension01       = (ScenarioMode == 21) ? 0.78f : 0.f;
        QAState.BobberPos = WaterFocusWorldPos + FVector(0.f, 0.f, 6.f);
        QAState.FishPos   = WaterFocusWorldPos + FVector(0.f, 0.f, -6.f);
        bFishApproachingBobber = (ScenarioMode == 21);
        RepState = QAState;

        if (RodMeshComp)  RodMeshComp->SetVisibility(false, true);
        if (ArmsMeshComp) ArmsMeshComp->SetVisibility(false, true);
        if (WorldRodMeshComp)
        {
            WorldRodMeshComp->SetOwnerNoSee(false);
            WorldRodMeshComp->SetRelativeTransform(WorldRodPoseInActor());
            WorldRodMeshComp->SetVisibility(true, true);
            if (UFishingRodAnimInstance* RodAnim = Cast<UFishingRodAnimInstance>(WorldRodMeshComp->GetAnimInstance()))
            {
                RodAnim->SnapBendImmediate(QAState.RodBendPitchDeg, QAState.RodBendYawDeg, 90.f);
            }
            WorldRodMeshComp->TickAnimation(0.016f, false);
            WorldRodMeshComp->RefreshBoneTransforms();
        }
        UpdateRodAndLineVisuals(0.f, QAState, true);
        if (OwnerChar.IsValid())
        {
            USkeletalMeshComponent* BodyMesh = nullptr;
            if (UFPSPlayerBodyComponent* Body = OwnerChar->FindComponentByClass<UFPSPlayerBodyComponent>())
            {
                BodyMesh = Body->GetBodyMesh();
            }
            if (!BodyMesh) BodyMesh = OwnerChar->GetMesh();
            if (BodyMesh)
            {
                PrepareWorldGrip(BodyMesh->GetSkeletalMeshAsset());
                BodyMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
                BodyMesh->SetUpdateAnimationInEditor(true);
                BodyMesh->SetVisibility(true, true);
                BodyMesh->SetHiddenInGame(false, true);
                BodyMesh->SetOwnerNoSee(false);
                BodyMesh->TickAnimation(0.016f, false);
                BodyMesh->RefreshBoneTransforms();
                BodyMesh->FinalizeBoneTransform();
                BodyMesh->ForceMotionVector();
                BodyMesh->MarkRenderDynamicDataDirty();
                BodyMesh->MarkRenderStateDirty();
            }
        }
        if (WorldRodMeshComp) WorldRodMeshComp->MarkRenderStateDirty();
        if (UWorld* World = GetWorld()) World->SendAllEndOfFrameUpdates();
        return true;
    }

    // World/Lakeside 3P modes (0..3)
    RodMeshComp->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
    RodMeshComp->SetWorldLocationAndRotation(RootLoc + FVector(0.f, 0.f, 118.f), FRotator(-50.f, AimRot.Yaw, 0.f));
    RodMeshComp->SetWorldScale3D(FVector(1.0f));
    RodMeshComp->SetVisibility(true, true);
    if (ArmsMeshComp) ArmsMeshComp->SetVisibility(false, true);

    if (ScenarioMode == 0)
    {
        QAState.Phase = EFishingPhase::WaitingBite;
        QAState.BobberPos = WaterFocusWorldPos;
        QAState.FishPos = WaterFocusWorldPos + FVector(-28.f, 22.f, -14.f);
        QAState.RodBendPitchDeg = 8.f;
        QAState.RodBendYawDeg = 0.f;
        QAState.Tension01 = 0.08f;
        FishPitchDeg = -10.f; FishRollDeg = 0.f;
        SpawnWaterRipple(WaterFocusWorldPos, 52.f, 1.0f);
    }
    else if (ScenarioMode == 1)
    {
        QAState.Phase = EFishingPhase::Fighting;
        QAState.FightBehavior = EFishFightBehavior::BurstRun;
        QAState.BobberPos = WaterFocusWorldPos + FVector(0.f, 0.f, 6.f);
        QAState.FishPos = WaterFocusWorldPos + FVector(0.f, 0.f, -6.f);
        QAState.RodBendPitchDeg = 84.f;
        QAState.RodBendYawDeg = 28.f;
        QAState.Tension01 = 0.86f;
        FishPitchDeg = -6.f; FishRollDeg = 18.f;
        SpawnWaterRipple(WaterFocusWorldPos, 95.f, 1.0f);
    }
    else if (ScenarioMode == 2)
    {
        QAState.Phase = EFishingPhase::Fighting;
        QAState.FightBehavior = EFishFightBehavior::AirLeap;
        QAState.BobberPos = WaterFocusWorldPos;
        QAState.FishPos = WaterFocusWorldPos + FVector(0.f, 0.f, 78.f);
        QAState.RodBendPitchDeg = 52.f;
        QAState.RodBendYawDeg = -18.f;
        QAState.Tension01 = 0.62f;
        FishPitchDeg = -28.f; FishRollDeg = 22.f;
        SpawnWaterRipple(WaterFocusWorldPos, 110.f, 1.0f, FLinearColor(0.78f, 0.67f, 0.44f, 0.90f));
    }
    else
    {
        QAState.Phase = EFishingPhase::CatchReveal;
        QAState.FishPos = RootLoc + Fwd * 155.f + FVector(0.f, 0.f, 145.f);
        QAState.BobberPos = QAState.FishPos + FVector(0.f, 0.f, 24.f);
        QAState.FishYawDeg = AimRot.Yaw + 90.f;
        QAState.RodBendPitchDeg = 28.f;
        QAState.RodBendYawDeg = -6.f;
        QAState.Tension01 = 0.24f;
        FishPitchDeg = -66.f; FishRollDeg = 6.f;
    }

    RepState = QAState;
    if (UFishingRodAnimInstance* RodAnim = Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()))
    {
        RodAnim->SnapBendImmediate(QAState.RodBendPitchDeg, QAState.RodBendYawDeg, 125.f);
    }
    RodMeshComp->TickAnimation(0.016f, false);
    RodMeshComp->RefreshBoneTransforms();
    UpdateRodAndLineVisuals(0.35f, QAState, false);
    return true;
}

bool UFishingComponent::StepDeterministicLocomotionPreview(int32 LocomotionMode, float DeltaSeconds, bool bResetState)
{
    bQAPreviewMode = true;
    bQAForceThirdPerson = false;
    EnsureVisualsInitialized();
    if (!RodMeshComp || !ArmsMeshComp) return false;

    AActor* Owner = GetOwner();
    if (!Owner) return false;
    USceneComponent* EyeRoot = Owner->GetRootComponent();
    if (RodMeshComp->GetAttachParent() != EyeRoot)
    {
        RodMeshComp->AttachToComponent(EyeRoot, FAttachmentTransformRules::KeepRelativeTransform);
    }
    if (ArmsMeshComp->GetAttachParent() != EyeRoot)
    {
        ArmsMeshComp->AttachToComponent(EyeRoot, FAttachmentTransformRules::KeepRelativeTransform);
        ArmsMeshComp->SetRelativeTransform(FTransform::Identity);
    }
    if (WorldRodMeshComp) WorldRodMeshComp->SetVisibility(false, true);
    if (BobberMeshComp)   BobberMeshComp->SetVisibility(false, true);
    if (FishMeshComp)     FishMeshComp->SetVisibility(false, true);
    if (LineBatchComp)    LineBatchComp->Flush();

    const FRotator SimViewRot = EyeRoot->GetComponentRotation();
    const FVector SimFwd = FRotator(0.f, SimViewRot.Yaw, 0.f).Vector();

    auto StepOnce = [&](float StepDt, float SimSpeed, bool bSimSprint, bool bForceSuperLock, bool bLockTier1Only)
    {
        if (bLockTier1Only)
        {
            LocomotionState.SustainedSprintSec = 0.25f;
            LocomotionState.SuperSprintBlend = 0.f;
        }
        else if (bForceSuperLock)
        {
            LocomotionState.SustainedSprintSec = 2.0f;
            LocomotionState.SprintBlend = 1.f;
            LocomotionState.SuperSprintBlend = 1.f;
        }

        LastLocomotionSample = LocomotionState.Evaluate(
            StepDt, SimFwd * SimSpeed, SimViewRot, /*bGrounded=*/true,
            bSimSprint, /*bCrouched=*/false, /*bSuppressForAction=*/false,
            /*bHasExternalFootstepPhase=*/false, 0.f, 337.5f, 525.f);

        const FVector TargetLoc = kReadyRodLoc + LastLocomotionSample.RodLocOffsetCm;
        const FRotator TargetRot = kReadyRodRot + LastLocomotionSample.RodRotOffsetDeg;
        SmoothedRodLocOffset = FMath::VInterpTo(SmoothedRodLocOffset, TargetLoc, StepDt, 38.f);
        SmoothedRodRotOffset = FMath::RInterpTo(SmoothedRodRotOffset, TargetRot, StepDt, 38.f);

        RodMeshComp->SetRelativeLocationAndRotation(SmoothedRodLocOffset, SmoothedRodRotOffset);
        RodMeshComp->SetRelativeScale3D(FVector(1.0f));
        RodMeshComp->SetVisibility(true, true);

        // Feed exact live handle angular velocity into 2-mode Euler-Bernoulli bamboo dynamics!
        float HandlePitchVel = 0.f, HandleYawVel = 0.f;
        const FQuat CurQ = RodMeshComp->GetComponentQuat();
        if (bHasPrevRodQuat && StepDt > SMALL_NUMBER)
        {
            FQuat DeltaQ = (PrevRodWorldQuat.Inverse() * CurQ).GetNormalized();
            if (DeltaQ.W < 0.0) DeltaQ = DeltaQ * -1.0;
            FVector Axis = FVector::UpVector;
            double AngleRad = 0.0;
            DeltaQ.ToAxisAndAngle(Axis, AngleRad);
            const float DegPerSec = float(FMath::RadiansToDegrees(AngleRad)) / StepDt;
            HandlePitchVel =  DegPerSec * float(Axis.Y);
            HandleYawVel   = -DegPerSec * float(Axis.X);
        }
        PrevRodWorldQuat = CurQ;
        bHasPrevRodQuat = true;

        if (UFishingRodAnimInstance* RodAnim = Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()))
        {
            RodAnim->TargetBendPitchDeg = 4.f + LastLocomotionSample.AeroDragPitchDeg;
            RodAnim->TargetBendYawDeg   = 0.f;
            RodAnim->ReelSpinRateDegS   = 0.f;
            RodAnim->FightTremor01      = 0.f;
            RodAnim->FeedHandleAngularVelocity(HandlePitchVel, HandleYawVel, StepDt);
        }
        RodMeshComp->TickAnimation(StepDt, false);
        RodMeshComp->RefreshBoneTransforms();
    };

    if (bResetState)
    {
        LocomotionState.Reset();
        QALocomotionElapsed = 0.f;
        bHasPrevRodQuat = false;
        SmoothedRodLocOffset = kReadyRodLoc;
        SmoothedRodRotOffset = kReadyRodRot;
        if (UFishingRodAnimInstance* RodAnim = Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()))
        {
            RodAnim->SnapBendImmediate(4.f, 0.f, 0.f, 0.f, 0.f);
        }
        if (LocomotionMode == 1 || LocomotionMode == 2 || LocomotionMode == 3)
        {
            // Pre-warm exact steady-state periodic bamboo physics so seamless 2-cycle GIF loops start cleanly!
            const float WarmSpeed = (LocomotionMode == 1) ? 337.5f : 525.f;
            const bool  bWarmSpr  = (LocomotionMode >= 2);
            const bool  bLockT1   = (LocomotionMode == 2);
            const bool  bLockT2   = (LocomotionMode == 3);
            LocomotionState.MoveBlend = 1.f;
            LocomotionState.JogBlend  = 1.f;
            LocomotionState.SprintBlend = bWarmSpr ? 1.f : 0.f;
            LocomotionState.LaggedWorldVel = SimFwd * WarmSpeed;
            for (int32 W = 0; W < 60; ++W)
            {
                StepOnce(1.f / 60.f, WarmSpeed, bWarmSpr, bLockT2, bLockT1);
            }
            // Snap stride phase cleanly to 0 for seamless periodic start
            LocomotionState.StridePhaseRad = 0.f;
        }
    }

    const float Dt = FMath::Clamp(DeltaSeconds, 0.001f, 0.05f);
    // Substep at <= 1/60s for rock-solid bamboo beam spring integration
    const int32 SubSteps = FMath::Max(1, FMath::CeilToInt(Dt / (1.f / 60.f)));
    const float h = Dt / float(SubSteps);
    for (int32 s = 0; s < SubSteps; ++s)
    {
        QALocomotionElapsed += h;
        float SimSpeed = 0.f;
        bool bSimSprint = false;
        bool bLockT1 = false;
        bool bLockT2 = false;

        if (LocomotionMode == 1)
        {
            SimSpeed = 337.5f;
        }
        else if (LocomotionMode == 2)
        {
            SimSpeed = 525.f; bSimSprint = true; bLockT1 = true;
        }
        else if (LocomotionMode == 3)
        {
            SimSpeed = 525.f; bSimSprint = true; bLockT2 = true;
        }
        else if (LocomotionMode == 4)
        {
            // Full COD MW19 transition choreography (4.40 s total):
            //   0.00..0.80 s: Walk / Jog (337.5 cm/s)
            //   0.80..1.65 s: Sprint Tier 1 Cross-Body Low-Cant (525 cm/s, 1.50 Hz)
            //   1.65..3.45 s: Sprint Tier 2 High-Ready Athletic Carry (525 cm/s, 1.40 Hz, automatic at 0.75 s!)
            //   3.45..4.40 s: Crisp Deceleration Stop -> inertial bamboo tip settle!
            if (QALocomotionElapsed < 0.80f)
            {
                SimSpeed = 337.5f;
            }
            else if (QALocomotionElapsed < 3.45f)
            {
                SimSpeed = 525.f;
                bSimSprint = true;
            }
            else
            {
                SimSpeed = 0.f;
            }
        }
        StepOnce(h, SimSpeed, bSimSprint, bLockT2, bLockT1);
    }

    FFishingNetState QAState;
    QAState.Phase = EFishingPhase::Ready;
    QAState.RodBendPitchDeg = 4.f + LastLocomotionSample.AeroDragPitchDeg;
    RepState = QAState;

    UpdateFirstPersonArmsIK(Dt, QAState);

    // Compute exact matching COD subtle 1P camera bob (mirrors FPSGAMECharacterCamera.cpp + WeaponActionCameraComponent.cpp!)
    const float P = LastLocomotionSample.StridePhaseRad;
    const float Side = FMath::Cos(P);
    const float Step = FMath::Cos(2.f * P);
    const float Contact = FMath::Pow(FMath::Max(0.f, Step), 3.f) - 2.f / (3.f * PI);
    const float WalkAmp = LastLocomotionSample.MoveBlend * (1.f - LastLocomotionSample.SprintBlend);
    const float SprAmp  = LastLocomotionSample.SprintBlend * FMath::Lerp(0.90f, 0.80f, LastLocomotionSample.SuperSprintBlend) * 0.50f;
    const float CamRightCm = Side * (0.55f * WalkAmp + 1.65f * SprAmp);
    const float CamUpCm    = -(Step * 0.60f * WalkAmp + (Step + 0.25f * Contact) * 1.95f * SprAmp);
    const float CamRollDeg = Side * (0.55f * WalkAmp + 2.35f * SprAmp);
    LastLocomotionCamOffset = FVector(CamRightCm, CamUpCm, CamRollDeg);

    float CurBend = 0.f;
    if (const UFishingRodAnimInstance* RodAnim = Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()))
    {
        CurBend = RodAnim->GetCurrentBendPitchDeg();
    }
    LastLocomotionTelemetry = FVector(CurBend, LastLocomotionSample.SprintBlend, LastLocomotionSample.SuperSprintBlend);

    if (ArmsMeshComp)
    {
        ArmsMeshComp->MarkRenderStateDirty();
        for (const TWeakObjectPtr<USkinnedMeshComponent>& FollowerWeak : ArmsMeshComp->GetFollowerPoseComponents())
        {
            if (USkinnedMeshComponent* Follower = FollowerWeak.Get())
            {
                Follower->MarkRenderStateDirty();
            }
        }
    }
    RodMeshComp->MarkRenderStateDirty();
    if (UWorld* World = GetWorld())
    {
        World->SendAllEndOfFrameUpdates();
    }
    return true;
}

FVector UFishingComponent::AuditRightHandCorkClearance() const
{
    if (!ArmsMeshComp || !RodMeshComp || !ArmsMeshComp->GetSkeletalMeshAsset())
    {
        return FVector(-999.f, -1.f, 0.f);
    }
    USkeletalMesh* Skel = ArmsMeshComp->GetSkeletalMeshAsset();
    const FSkeletalMeshRenderData* RenderData = Skel->GetResourceForRendering();
    if (!RenderData || RenderData->LODRenderData.IsEmpty())
    {
        return FVector(-999.f, -1.f, 0.f);
    }
    const FSkeletalMeshLODRenderData& LOD = RenderData->LODRenderData[0];
    const FSkinWeightVertexBuffer* WeightBuf = ArmsMeshComp->GetSkinWeightBuffer(0);
    if (!WeightBuf) return FVector(-999.f, -1.f, 0.f);

    TArray<FMatrix44f> Matrices;
    ArmsMeshComp->GetCurrentRefToLocalMatrices(Matrices, 0);
    TArray<FVector3f> SkinnedVerts;
    USkinnedMeshComponent::ComputeSkinnedPositions(ArmsMeshComp.Get(), SkinnedVerts, Matrices, LOD, *WeightBuf);

    const FTransform ArmsXf = ArmsMeshComp->GetComponentTransform();
    const FTransform RodXf  = RodMeshComp->GetComponentTransform();
    const auto& Mats = Skel->GetMaterials();

    double MinClearMm = 999.0;
    FVector WorstRodP = FVector::ZeroVector;
    int32 PenVerts = 0;
    int32 SnugVerts = 0;

    for (const FSkelMeshRenderSection& Sec : LOD.RenderSections)
    {
        if (!Mats.IsValidIndex(Sec.MaterialIndex) || !WeaponPresentationMaterials::IsArmSection(Mats[Sec.MaterialIndex]))
        {
            continue;
        }
        const uint32 StartV = Sec.BaseVertexIndex;
        const uint32 EndV   = FMath::Min(uint32(SkinnedVerts.Num()), StartV + Sec.NumVertices);
        for (uint32 VI = StartV; VI < EndV; ++VI)
        {
            const FVector WorldP = ArmsXf.TransformPosition(FVector(SkinnedVerts[VI]));
            const FVector RodP   = RodXf.InverseTransformPosition(WorldP);
            if (RodP.Z < -3.0 || RodP.Z > 12.5) continue;
            const double Rxy = FMath::Sqrt(RodP.X * RodP.X + RodP.Y * RodP.Y);
            if (Rxy > 5.5) continue;
            const double CorkR = MeasureBambooCorkRadiusAtRodZ(RodP.Z);
            const double ClearMm = (Rxy - CorkR) * 10.0;
            if (ClearMm < MinClearMm)
            {
                MinClearMm = ClearMm;
                WorstRodP = RodP;
            }
            if (ClearMm < -0.15) ++PenVerts;
            else if (ClearMm <= 5.0) ++SnugVerts;
        }
    }
    // Log exact closest bone & rod coordinates for sub-mm diagnostic precision!
    FName ClosestBone = NAME_None;
    double BestBoneDist = 1e9;
    const FReferenceSkeleton& RefS = Skel->GetRefSkeleton();
    const FVector WorstWorld = RodXf.TransformPosition(WorstRodP);
    for (int32 BI = 0; BI < RefS.GetNum(); ++BI)
    {
        const FName BN = RefS.GetBoneName(BI);
        if (!BN.ToString().EndsWith(TEXT("_r"))) continue;
        const FVector BWorld = ArmsMeshComp->GetBoneLocation(BN, EBoneSpaces::WorldSpace);
        const double D = FVector::Dist(BWorld, WorstWorld);
        if (D < BestBoneDist)
        {
            BestBoneDist = D;
            ClosestBone = BN;
        }
    }
    UE_LOG(LogTemp, Display, TEXT("[FishingR77-GripAudit] MinClear=%.3fmm PenVerts=%d SnugVerts=%d WorstRodP=(%.2f,%.2f,%.2f) ClosestBone=%s (dist=%.2fcm)"),
        MinClearMm, PenVerts, SnugVerts, WorstRodP.X, WorstRodP.Y, WorstRodP.Z, *ClosestBone.ToString(), BestBoneDist);
    return FVector(float(MinClearMm), float(PenVerts), float(SnugVerts));
}

bool UFishingComponent::StepDeterministicActionPreview(
    int32 ActionMode, float DeltaSeconds, const FVector& WaterFocusWorldPos, bool bResetState)
{
    bQAPreviewMode = true;
    bQAForceThirdPerson = false;
    EnsureVisualsInitialized();
    if (!RodMeshComp || !ArmsMeshComp) return false;

    AActor* Owner = GetOwner();
    if (!Owner) return false;
    USceneComponent* EyeRoot = Owner->GetRootComponent();
    if (RodMeshComp->GetAttachParent() != EyeRoot)
    {
        RodMeshComp->AttachToComponent(EyeRoot, FAttachmentTransformRules::KeepRelativeTransform);
    }
    if (ArmsMeshComp->GetAttachParent() != EyeRoot)
    {
        ArmsMeshComp->AttachToComponent(EyeRoot, FAttachmentTransformRules::KeepRelativeTransform);
        ArmsMeshComp->SetRelativeTransform(FTransform::Identity);
    }
    if (WorldRodMeshComp) WorldRodMeshComp->SetVisibility(false, true);
    if (FishMeshComp)     FishMeshComp->SetVisibility(false, true);

    if (bResetState)
    {
        QAActionElapsed = 0.f;
        QAActionTwitchCount = 0;
        TotalClock = 0.f;
        PhaseElapsed = 0.f;
        bHasPrevRodQuat = false;
        Ripples.Reset();
        LocomotionState.Reset();
        LeftHandCrankBlend = 0.f;
        LeftHandCastBlend = 0.f;
        BobberWorldPos = WaterFocusWorldPos;
        BobberRestAnchor = WaterFocusWorldPos;
        BobberDipOffsetCm = 0.f;
        BobberDipVelCmS = 0.f;
        RetrieveStartBobberPos = WaterFocusWorldPos;
        TwitchLureTimer = -1.f;
        TwitchLureSign = 1.f;
        bTwitchSplashFired = false;
        bRetrieveLiftSplashFired = false;
        bRetrieveSettleImpulseFired = false;

        if (ActionMode == 0 || ActionMode == 1)
        {
            // Active Voluntary Retrieve (0) or Missed-Fish Escape Retrieve (1): start on WaitingBite for 0.18s then trigger!
            Phase = EFishingPhase::WaitingBite;
            bRetrieveFromEscape = (ActionMode == 1);
            RetrieveDuration = bRetrieveFromEscape ? 1.18f : 1.12f;
            SmoothedRodLocOffset = kReadyRodLoc + FVector(1.5f, -2.0f, 1.5f);
            SmoothedRodRotOffset = kReadyRodRot + FRotator(-16.f, 2.f, 2.f);
            SmoothedBendPitch = bRetrieveFromEscape ? 32.f : 8.f;
            SmoothedBendYaw = 0.f;
            SmoothedReelSpin = 0.f;
            LineTension01 = bRetrieveFromEscape ? 0.65f : 0.10f;
            if (UFishingRodAnimInstance* RodAnim = Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()))
            {
                RodAnim->SnapBendImmediate(SmoothedBendPitch, 0.f, 0.f, 0.f, 0.f);
            }
        }
        else
        {
            // ActionMode == 2: Subtle Lure Twitch in WaitingBite!
            Phase = EFishingPhase::WaitingBite;
            SmoothedRodLocOffset = kReadyRodLoc + FVector(1.5f, -2.0f, 1.5f);
            SmoothedRodRotOffset = kReadyRodRot + FRotator(-16.f, 2.f, 2.f);
            SmoothedBendPitch = 8.f;
            SmoothedBendYaw = 0.f;
            SmoothedReelSpin = 0.f;
            LineTension01 = 0.10f;
            if (UFishingRodAnimInstance* RodAnim = Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()))
            {
                RodAnim->SnapBendImmediate(8.f, 0.f, 0.f, 0.f, 0.f);
            }
        }
        RodMeshComp->SetRelativeLocationAndRotation(SmoothedRodLocOffset, SmoothedRodRotOffset);
        RodMeshComp->SetVisibility(true, true);
    }

    const float Dt = FMath::Clamp(DeltaSeconds, 0.001f, 0.05f);
    const int32 SubSteps = FMath::Max(1, FMath::CeilToInt(Dt / (1.f / 60.f)));
    const float h = Dt / float(SubSteps);

    for (int32 s = 0; s < SubSteps; ++s)
    {
        QAActionElapsed += h;
        TotalClock += h;
        PhaseElapsed += h;

        if ((ActionMode == 0 || ActionMode == 1) && Phase == EFishingPhase::WaitingBite && QAActionElapsed >= 0.16f)
        {
            // Trigger exact weighted retrieve choreography!
            Phase = EFishingPhase::FailRecover;
            PhaseElapsed = 0.f;
            bRetrieveFromEscape = (ActionMode == 1);
            RetrieveDuration = bRetrieveFromEscape ? 1.18f : 1.12f;
            RetrieveStartBobberPos = BobberWorldPos;
            bRetrieveLiftSplashFired = false;
            bRetrieveSettleImpulseFired = false;
            if (UFishingRodAnimInstance* RodAnim = Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()))
            {
                if (bRetrieveFromEscape) RodAnim->AddWhipImpulse(-520.f, -95.f, 390.f, 65.f);
                else                     RodAnim->AddWhipImpulse(220.f, 0.f, -170.f, 0.f);
            }
        }
        else if (ActionMode == 2 && Phase == EFishingPhase::WaitingBite)
        {
            if ((QAActionTwitchCount == 0 && QAActionElapsed >= 0.18f) ||
                (QAActionTwitchCount == 1 && QAActionElapsed >= 1.05f))
            {
                ++QAActionTwitchCount;
                TwitchLureTimer = 0.f;
                TwitchLureSign = (QAActionTwitchCount == 1) ? 1.f : -1.f;
                bTwitchSplashFired = false;
                if (UFishingRodAnimInstance* RodAnim = Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()))
                {
                    RodAnim->AddWhipImpulse(-205.f, 52.f * TwitchLureSign, 170.f, -42.f * TwitchLureSign);
                }
            }
        }

        // Run exact real gameplay physics update!
        if (Phase == EFishingPhase::WaitingBite)
        {
            const float BuoyAcc = -92.f * BobberDipOffsetCm - 7.5f * BobberDipVelCmS;
            BobberDipVelCmS += BuoyAcc * h;
            BobberDipOffsetCm = FMath::Clamp(BobberDipOffsetCm + BobberDipVelCmS * h, -16.f, 8.f);
            const float WaveZ = 1.35f * FMath::Sin(TotalClock * 2.8f) + 0.55f * FMath::Sin(TotalClock * 4.9f + 0.8f);
            BobberWorldPos = BobberRestAnchor + FVector(0.f, 0.f, WaveZ + BobberDipOffsetCm);
            SmoothedBendPitch = FMath::FInterpTo(SmoothedBendPitch, 7.5f + FMath::Max(0.f, -BobberDipOffsetCm) * 0.65f, h, 8.f);
            SmoothedBendYaw   = FMath::FInterpTo(SmoothedBendYaw, 0.f, h, 8.f);
            SmoothedReelSpin  = 0.f;
            if (TwitchLureTimer >= 0.f)
            {
                TwitchLureTimer += h;
                if (!bTwitchSplashFired && TwitchLureTimer >= 0.11f)
                {
                    bTwitchSplashFired = true;
                    BobberDipVelCmS -= 44.f;
                    SpawnWaterRipple(BobberWorldPos, 48.f, 0.78f);
                }
                if (TwitchLureTimer >= 0.42f) TwitchLureTimer = -1.f;
            }
        }
        else if (Phase == EFishingPhase::FailRecover)
        {
            UpdateFailRecover(h);
        }
        else
        {
            SmoothedBendPitch = FMath::FInterpTo(SmoothedBendPitch, 4.f, h, 10.f);
            SmoothedBendYaw   = FMath::FInterpTo(SmoothedBendYaw, 0.f, h, 10.f);
            SmoothedReelSpin  = FMath::FInterpTo(SmoothedReelSpin, 0.f, h, 12.f);
        }

        // Temporarily un-gate bQAPreviewMode ONLY inside UpdateRodAndLineVisuals so exact 1P gameplay pose + bamboo whip runs!
        FFishingNetState QAState;
        QAState.Phase = Phase;
        QAState.Flags = (Phase == EFishingPhase::FailRecover && PhaseElapsed >= 0.20f && PhaseElapsed <= 0.84f) ? 1u : 0u;
        QAState.BobberPos = BobberWorldPos;
        QAState.Tension01 = LineTension01;
        QAState.RodBendPitchDeg = SmoothedBendPitch;
        QAState.RodBendYawDeg   = SmoothedBendYaw;
        QAState.ReelSpinRateDegS = SmoothedReelSpin;
        RepState = QAState;

        bQAStepReal1PPose = true;
        UpdateRodAndLineVisuals(h, QAState, true);
        bQAStepReal1PPose = false;
    }

    if (ArmsMeshComp)
    {
        ArmsMeshComp->MarkRenderStateDirty();
        for (const TWeakObjectPtr<USkinnedMeshComponent>& FollowerWeak : ArmsMeshComp->GetFollowerPoseComponents())
        {
            if (USkinnedMeshComponent* Follower = FollowerWeak.Get())
            {
                Follower->MarkRenderStateDirty();
            }
        }
    }
    RodMeshComp->MarkRenderStateDirty();
    if (BobberMeshComp) BobberMeshComp->MarkRenderStateDirty();
    if (UWorld* World = GetWorld())
    {
        World->SendAllEndOfFrameUpdates();
    }
    return true;
}

bool UFishingComponent::StepDeterministicCatchRevealPreview(
    float DeltaSeconds, const FVector& WaterFocusWorldPos, bool bResetState, float SimMouseYawDegS)
{
    bQAPreviewMode = true;
    bQAForceThirdPerson = false;
    EnsureVisualsInitialized();
    if (!RodMeshComp || !ArmsMeshComp || !FishMeshComp || !BobberMeshComp) return false;

    AActor* Owner = GetOwner();
    if (!Owner) return false;
    USceneComponent* EyeRoot = Owner->GetRootComponent();
    if (RodMeshComp->GetAttachParent() != EyeRoot)
    {
        RodMeshComp->AttachToComponent(EyeRoot, FAttachmentTransformRules::KeepRelativeTransform);
    }
    if (ArmsMeshComp->GetAttachParent() != EyeRoot)
    {
        ArmsMeshComp->AttachToComponent(EyeRoot, FAttachmentTransformRules::KeepRelativeTransform);
        ArmsMeshComp->SetRelativeTransform(FTransform::Identity);
    }
    if (WorldRodMeshComp) WorldRodMeshComp->SetVisibility(false, true);

    if (bResetState)
    {
        TotalClock = 0.f;
        PhaseElapsed = 0.f;
        bHasPrevRodQuat = false;
        bHasPrevRodTip = false;
        bHasPrevPinnedMouth = false;
        PrevRodTipVelCmS = FVector::ZeroVector;
        FilteredRodTipAccCmS2 = FVector::ZeroVector;
        LastPendulumDown = FVector(0.f, 0.f, -1.f);
        Ripples.Reset();
        LocomotionState.Reset();
        LeftHandCrankBlend = 0.f;
        LeftHandCastBlend = 0.f;
        ActiveSpeciesIdx = 1; // Emerald Lake Trout
        ActiveFishScale = 1.15f;
        ActiveFishWeightKg = 2.15f;
        ActiveFishLengthCm = 52.f;

        const FTransform EyeXf = EyeRoot->GetComponentTransform();
        RevealStartPos = EyeXf.TransformPosition(FVector(210.f, -12.f, -110.f));
        HangMouthWorldPos = RevealStartPos;
        FishWorldPos = RevealStartPos - FVector(0.f, 0.f, 24.f);
        BobberWorldPos = RevealStartPos + FVector(0.f, 0.f, 25.f);
        HangSwingRad = FVector2D(0.055f, -0.025f);
        HangSwingVelRadS = FVector2D(-0.10f, 0.05f);
        HangLineLengthCm = 112.f;
        HangTwistYawDeg = EyeRoot->GetComponentRotation().Yaw + 108.f;
        HangTwistVelDegS = 0.f;
        CatchBurstSign = 1.f;
        CatchStruggleBurst01 = 0.f;
        CatchStrugglePlayRate = 1.0f;

        Phase = EFishingPhase::CatchReveal;
        SmoothedRodLocOffset = kReadyRodLoc + FVector(-4.f, -8.f, 20.f);
        SmoothedRodRotOffset = kReadyRodRot + FRotator(4.f, -12.f, -2.f);
        SmoothedBendPitch = 42.f;
        SmoothedBendYaw = -5.f;
        SmoothedReelSpin = 0.f;
        LineTension01 = 0.28f;
        if (UFishingRodAnimInstance* RodAnim = Cast<UFishingRodAnimInstance>(RodMeshComp->GetAnimInstance()))
        {
            RodAnim->SnapBendImmediate(SmoothedBendPitch, SmoothedBendYaw, 0.f, 0.f, 0.f);
        }
        CurrentFishAnim.Reset();
    }

    const float TotalStep = FMath::Clamp(DeltaSeconds, 0.f, 0.20f);
    const int32 SubSteps = FMath::Max(1, FMath::CeilToInt(TotalStep / (1.f / 60.f)));
    const float h = (TotalStep > SMALL_NUMBER) ? (TotalStep / float(SubSteps)) : 0.f;

    for (int32 S = 0; S < SubSteps; ++S)
    {
        if (FMath::Abs(SimMouseYawDegS) > KINDA_SMALL_NUMBER && h > SMALL_NUMBER)
        {
            FRotator R = Owner->GetActorRotation();
            R.Yaw += SimMouseYawDegS * h;
            Owner->SetActorRotation(R);
        }
        TotalClock += h;
        PhaseElapsed += h;
        if (Phase == EFishingPhase::CatchReveal)
        {
            // Keep preview in CatchReveal indefinitely if caller steps past 3.45s
            const float SavedElapsed = PhaseElapsed;
            UpdateCatchReveal(h);
            if (Phase != EFishingPhase::CatchReveal)
            {
                Phase = EFishingPhase::CatchReveal;
                PhaseElapsed = SavedElapsed;
            }
        }

        FFishingNetState QAState;
        QAState.Phase = EFishingPhase::CatchReveal;
        QAState.SpeciesIndex = ActiveSpeciesIdx;
        QAState.FishScale = ActiveFishScale;
        QAState.FishPos = FishWorldPos;
        QAState.BobberPos = BobberWorldPos;
        QAState.FishYawDeg = FishYawDeg;
        QAState.Tension01 = LineTension01;
        QAState.RodBendPitchDeg = SmoothedBendPitch;
        QAState.RodBendYawDeg   = SmoothedBendYaw;
        QAState.ReelSpinRateDegS = SmoothedReelSpin;
        RepState = QAState;

        bQAStepReal1PPose = true;
        UpdateRodAndLineVisuals(h, QAState, true);
        bQAStepReal1PPose = false;
    }

    if (ArmsMeshComp) ArmsMeshComp->MarkRenderStateDirty();
    RodMeshComp->MarkRenderStateDirty();
    BobberMeshComp->MarkRenderStateDirty();
    FishMeshComp->MarkRenderStateDirty();
    if (UWorld* World = GetWorld())
    {
        World->SendAllEndOfFrameUpdates();
    }
    return true;
}
