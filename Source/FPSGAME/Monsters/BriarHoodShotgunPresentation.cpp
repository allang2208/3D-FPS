#include "BriarHoodShotgunMonster.h"
#include "BriarHoodShotgunTiming.h"
#include "MonsterCombatComponent.h"
#include "MonsterCorpseRagdollComponent.h"
#include "MonsterRagdollPhysics.h"
#include "FatZombieAnimInstance.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Weapons/FPSWeaponFXComponent.h"
#include "../Weapons/OverUnder725Assets.h"
#include "../Weapons/WeaponTracerStyle.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimNodeSpaceConversions.h"
#include "Animation/AnimSequence.h"
#include "AnimNodes/AnimNode_PoseSnapshot.h"
#include "AnimNodes/AnimNode_SequenceEvaluator.h"
#include "AnimNodes/AnimNode_TwoWayBlend.h"
#include "BoneControllers/AnimNode_ModifyBone.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/GameInstance.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"

namespace
{
    FTransform ComputeCompactBoneCS(const FCompactPose& Pose, const FBoneContainer& Bones, FCompactPoseBoneIndex Idx)
    {
        FTransform Accum = FTransform::Identity;
        int32 Safety = 0;
        while (Idx != INDEX_NONE && Safety++ < 64)
        {
            Accum = Accum * Pose[Idx];
            Idx = Bones.GetParentBoneIndex(Idx);
        }
        return Accum;
    }

    /** Splits lower-body locomotion (pelvis + legs) from upper-body AimIdle / ReloadEmpty (spine_01+ & WPN_root+):
     *  - Applies smooth pelvis Z-axis orientation warping (±58 deg) so original garden-shears Walk/Run legs
     *    stride naturally along lateral left/right strafing and diagonal movement while actor faces the target.
     *  - Distributes counter-rotation cleanly across spine_01 (45%), spine_02 (35%), spine_03 (20%) so torso,
     *    head, arms, and 725 shotgun remain squared dead-center on the target without waist pinching.
     *  - Locks root-parented WPN_root rigidly to live Component-Space spine_03 (0.0000 mm hand-to-gun drift!). */
    struct FBriarShotgunUpperOverlayNode : FAnimNode_Base
    {
        FPoseLink BasePose;
        FPoseLink OverlayPose;
        float OverlayAlpha = 0.f;
        float PelvisWarpDeg = 0.f;

        FBoneReference PelvisRef;
        FBoneReference Spine01Ref;
        FBoneReference Spine02Ref;
        FBoneReference Spine03Ref;
        FBoneReference WpnRootRef;
        TArray<uint8> BoneFlags; // bit 0 = spine_01+, bit 1 = strict child of WPN_root
        FCompactPoseBoneIndex PelvisIdx = FCompactPoseBoneIndex(INDEX_NONE);
        FCompactPoseBoneIndex Spine01Idx = FCompactPoseBoneIndex(INDEX_NONE);
        FCompactPoseBoneIndex Spine02Idx = FCompactPoseBoneIndex(INDEX_NONE);
        FCompactPoseBoneIndex Spine03Idx = FCompactPoseBoneIndex(INDEX_NONE);
        FCompactPoseBoneIndex WpnRootIdx = FCompactPoseBoneIndex(INDEX_NONE);

        FBriarShotgunUpperOverlayNode()
        {
            PelvisRef.BoneName = TEXT("pelvis");
            Spine01Ref.BoneName = TEXT("spine_01");
            Spine02Ref.BoneName = TEXT("spine_02");
            Spine03Ref.BoneName = TEXT("spine_03");
            WpnRootRef.BoneName = TEXT("WPN_root");
        }

        virtual void Initialize_AnyThread(const FAnimationInitializeContext& Context) override
        {
            BasePose.Initialize(Context);
            OverlayPose.Initialize(Context);
        }

        virtual void CacheBones_AnyThread(const FAnimationCacheBonesContext& Context) override
        {
            BasePose.CacheBones(Context);
            OverlayPose.CacheBones(Context);

            const FBoneContainer& Bones = Context.AnimInstanceProxy->GetRequiredBones();
            PelvisRef.Initialize(Bones);
            Spine01Ref.Initialize(Bones);
            Spine02Ref.Initialize(Bones);
            Spine03Ref.Initialize(Bones);
            WpnRootRef.Initialize(Bones);
            PelvisIdx = PelvisRef.IsValidToEvaluate(Bones) ? PelvisRef.GetCompactPoseIndex(Bones) : FCompactPoseBoneIndex(INDEX_NONE);
            Spine01Idx = Spine01Ref.IsValidToEvaluate(Bones) ? Spine01Ref.GetCompactPoseIndex(Bones) : FCompactPoseBoneIndex(INDEX_NONE);
            Spine02Idx = Spine02Ref.IsValidToEvaluate(Bones) ? Spine02Ref.GetCompactPoseIndex(Bones) : FCompactPoseBoneIndex(INDEX_NONE);
            Spine03Idx = Spine03Ref.IsValidToEvaluate(Bones) ? Spine03Ref.GetCompactPoseIndex(Bones) : FCompactPoseBoneIndex(INDEX_NONE);
            WpnRootIdx = WpnRootRef.IsValidToEvaluate(Bones) ? WpnRootRef.GetCompactPoseIndex(Bones) : FCompactPoseBoneIndex(INDEX_NONE);

            const int32 NumCompact = Bones.GetCompactPoseNumBones();
            BoneFlags.Init(0, NumCompact);
            for (int32 I = 0; I < NumCompact; ++I)
            {
                FCompactPoseBoneIndex Cur(I);
                uint8 Flags = 0;
                int32 Guard = 0;
                while (Cur != INDEX_NONE && Guard++ < 64)
                {
                    if (Cur == Spine01Idx)
                    {
                        Flags |= 1u;
                        break;
                    }
                    if (Cur == WpnRootIdx && I != WpnRootIdx.GetInt())
                    {
                        Flags |= 2u;
                        break;
                    }
                    Cur = Bones.GetParentBoneIndex(Cur);
                }
                BoneFlags[I] = Flags;
            }
        }

        virtual void Update_AnyThread(const FAnimationUpdateContext& Context) override
        {
            BasePose.Update(Context);
            if (OverlayAlpha > KINDA_SMALL_NUMBER)
            {
                OverlayPose.Update(Context.FractionalWeight(OverlayAlpha));
            }
        }

        virtual void Evaluate_AnyThread(FPoseContext& Output) override
        {
            BasePose.Evaluate(Output);
            const float Alpha = FMath::Clamp(OverlayAlpha, 0.f, 1.f);
            const float WarpDeg = FMath::Clamp(PelvisWarpDeg, -62.f, 62.f);
            const bool bHasOverlay = (Alpha > KINDA_SMALL_NUMBER);
            const bool bHasWarp = (FMath::Abs(WarpDeg) > 0.25f);
            if ((!bHasOverlay && !bHasWarp) || Spine01Idx == INDEX_NONE)
            {
                return;
            }

            const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
            const int32 NumBones = Output.Pose.GetNumBones();
            if (BoneFlags.Num() != NumBones || !Spine01Idx.IsValid() || Spine01Idx.GetInt() >= NumBones)
            {
                return;
            }

            FPoseContext OverlayCtx(Output);
            if (bHasOverlay)
            {
                OverlayPose.Evaluate(OverlayCtx);
            }

            const bool bHasPelvis = (PelvisIdx != INDEX_NONE && PelvisIdx.GetInt() < NumBones);
            const bool bHasSpine02 = (Spine02Idx != INDEX_NONE && Spine02Idx.GetInt() < NumBones);
            const bool bHasChestLock = (Spine03Idx != INDEX_NONE && WpnRootIdx != INDEX_NONE
                && Spine03Idx.GetInt() < NumBones && WpnRootIdx.GetInt() < NumBones);

            // Capture unwarped Component-Space reference frames BEFORE rotating pelvis so spine counter-twist
            // keeps the upper torso & 725 aimed straight forward along ActorForward (0 deg error)!
            const FTransform BasePelvisCS = bHasPelvis ? ComputeCompactBoneCS(Output.Pose, Bones, PelvisIdx) : FTransform::Identity;
            const FTransform BaseSpine01CS = ComputeCompactBoneCS(Output.Pose, Bones, Spine01Idx);
            const FTransform BaseSpine02CS = bHasSpine02 ? ComputeCompactBoneCS(Output.Pose, Bones, Spine02Idx) : FTransform::Identity;
            const FTransform BaseSpine03CS = bHasChestLock ? ComputeCompactBoneCS(Output.Pose, Bones, Spine03Idx) : FTransform::Identity;
            const FTransform BaseWpnRootCS = bHasChestLock ? ComputeCompactBoneCS(Output.Pose, Bones, WpnRootIdx) : FTransform::Identity;

            const FTransform OvSpine01CS = bHasOverlay ? ComputeCompactBoneCS(OverlayCtx.Pose, Bones, Spine01Idx) : BaseSpine01CS;
            const FTransform OvSpine02CS = (bHasOverlay && bHasSpine02) ? ComputeCompactBoneCS(OverlayCtx.Pose, Bones, Spine02Idx) : BaseSpine02CS;
            const FTransform OvSpine03CS = (bHasOverlay && bHasChestLock) ? ComputeCompactBoneCS(OverlayCtx.Pose, Bones, Spine03Idx) : BaseSpine03CS;
            const FTransform OvWpnRootCS = (bHasOverlay && bHasChestLock) ? ComputeCompactBoneCS(OverlayCtx.Pose, Bones, WpnRootIdx) : BaseWpnRootCS;

            // 1. Apply smooth lower-body pelvis orientation warp so legs stride along actual strafe velocity!
            const float WarpRad = FMath::DegreesToRadians(WarpDeg);
            if (bHasWarp && bHasPelvis)
            {
                const FQuat WarpQ(FVector::UpVector, WarpRad);
                const FCompactPoseBoneIndex PelvisParentIdx = Bones.GetParentBoneIndex(PelvisIdx);
                const FTransform PelvisParentCS = ComputeCompactBoneCS(Output.Pose, Bones, PelvisParentIdx);
                const FQuat TargetPelvisCSRot = (WarpQ * BasePelvisCS.GetRotation()).GetNormalized();
                const FQuat LocalPelvisRot = (PelvisParentCS.GetRotation().Inverse() * TargetPelvisCSRot).GetNormalized();
                Output.Pose[PelvisIdx].SetRotation(LocalPelvisRot);
            }

            // 2. Blend spine_01 / spine_02 / spine_03 with smooth distributed counter-rotation (45% / 35% / 20%)
            //    so hips can turn up to ±58 deg sideways while shoulders/chest stay 100% locked onto target!
            auto ApplySpineMeshRot = [&](FCompactPoseBoneIndex Idx, const FTransform& BaseCS, const FTransform& OvCS, float ResidualWarpFraction)
            {
                const FCompactPoseBoneIndex ParentIdx = Bones.GetParentBoneIndex(Idx);
                const FTransform LiveParentCS = ComputeCompactBoneCS(Output.Pose, Bones, ParentIdx);
                const FQuat ForwardCSRot = bHasOverlay
                    ? FQuat::Slerp(BaseCS.GetRotation(), OvCS.GetRotation(), Alpha).GetNormalized()
                    : BaseCS.GetRotation();
                const FQuat ResidualQ = bHasWarp ? FQuat(FVector::UpVector, WarpRad * ResidualWarpFraction) : FQuat::Identity;
                const FQuat TargetCSRot = (ResidualQ * ForwardCSRot).GetNormalized();
                const FQuat LocalRot = (LiveParentCS.GetRotation().Inverse() * TargetCSRot).GetNormalized();

                FTransform Blended = Output.Pose[Idx];
                if (bHasOverlay)
                {
                    Blended.SetTranslation(FMath::Lerp(Output.Pose[Idx].GetTranslation(), OverlayCtx.Pose[Idx].GetTranslation(), Alpha));
                    Blended.SetScale3D(FMath::Lerp(Output.Pose[Idx].GetScale3D(), OverlayCtx.Pose[Idx].GetScale3D(), Alpha));
                }
                Blended.SetRotation(LocalRot);
                Output.Pose[Idx] = Blended;
            };

            if (bHasSpine02 && bHasChestLock)
            {
                ApplySpineMeshRot(Spine01Idx, BaseSpine01CS, OvSpine01CS, 0.55f);
                ApplySpineMeshRot(Spine02Idx, BaseSpine02CS, OvSpine02CS, 0.20f);
                ApplySpineMeshRot(Spine03Idx, BaseSpine03CS, OvSpine03CS, 0.00f);
            }
            else
            {
                ApplySpineMeshRot(Spine01Idx, BaseSpine01CS, OvSpine01CS, 0.00f);
            }

            // 3. Blend all remaining upper-body descendants (neck, head, arms, hands, 30 fingers) & WPN_root children locally.
            if (bHasOverlay)
            {
                const int32 S1 = Spine01Idx.GetInt();
                const int32 S2 = bHasSpine02 ? Spine02Idx.GetInt() : -1;
                const int32 S3 = bHasChestLock ? Spine03Idx.GetInt() : -1;
                for (int32 I = 0; I < NumBones; ++I)
                {
                    if (I == S1 || I == S2 || I == S3) continue;
                    if (BoneFlags[I] != 0)
                    {
                        const FCompactPoseBoneIndex Idx(I);
                        const FTransform BaseT = Output.Pose[Idx];
                        Output.Pose[Idx].Blend(BaseT, OverlayCtx.Pose[Idx], Alpha);
                    }
                }
            }

            // 4. Re-anchor root-parented WPN_root rigidly onto LIVE Output spine_03 -> 0.0000 mm hand-to-gun drift
            //    even during pelvis orientation warping and mid-transition overlay crossfades!
            if (bHasChestLock)
            {
                const FTransform LiveSpine03CS = ComputeCompactBoneCS(Output.Pose, Bones, Spine03Idx);
                const FCompactPoseBoneIndex WpnParentIdx = Bones.GetParentBoneIndex(WpnRootIdx);
                const FTransform LiveWpnParentCS = ComputeCompactBoneCS(Output.Pose, Bones, WpnParentIdx);

                const FTransform BaseWpnInChest = BaseWpnRootCS.GetRelativeTransform(BaseSpine03CS);
                const FTransform BaseWpnLocal = (BaseWpnInChest * LiveSpine03CS).GetRelativeTransform(LiveWpnParentCS);

                if (bHasOverlay)
                {
                    const FTransform OvWpnInChest = OvWpnRootCS.GetRelativeTransform(OvSpine03CS);
                    const FTransform OvWpnLocal = (OvWpnInChest * LiveSpine03CS).GetRelativeTransform(LiveWpnParentCS);
                    Output.Pose[WpnRootIdx].Blend(BaseWpnLocal, OvWpnLocal, Alpha);
                }
                else
                {
                    Output.Pose[WpnRootIdx] = BaseWpnLocal;
                }
            }
        }
    };

    struct FBriarShotgunAnimProxy : FAnimInstanceProxy
    {
        FAnimNode_PoseSnapshot Previous;
        FAnimNode_SequenceEvaluator_Standalone Outgoing;
        FAnimNode_TwoWayBlend Source;
        FAnimNode_SequenceEvaluator_Standalone Current;
        FAnimNode_TwoWayBlend Transition;
        FAnimNode_SequenceEvaluator_Standalone ReloadEval;
        FBriarShotgunUpperOverlayNode UpperOverlay;
        FAnimNode_ConvertLocalToComponentSpace ToComponent;
        FAnimNode_ModifyBone LowerRecoil;
        FAnimNode_ModifyBone UpperRecoil;
        FAnimNode_ConvertComponentToLocalSpace ToLocal;

        explicit FBriarShotgunAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance)
        {
            Previous.Mode = ESnapshotSourceMode::SnapshotPin;
            Source.A.SetLinkNode(&Previous);
            Source.B.SetLinkNode(&Outgoing);
            Transition.A.SetLinkNode(&Source);
            Transition.B.SetLinkNode(&Current);
            UpperOverlay.BasePose.SetLinkNode(&Transition);
            UpperOverlay.OverlayPose.SetLinkNode(&ReloadEval);
            ToComponent.LocalPose.SetLinkNode(&UpperOverlay);
            LowerRecoil.ComponentPose.SetLinkNode(&ToComponent);
            UpperRecoil.ComponentPose.SetLinkNode(&LowerRecoil);
            ToLocal.ComponentPose.SetLinkNode(&UpperRecoil);
            LowerRecoil.BoneToModify.BoneName = TEXT("spine_01");
            UpperRecoil.BoneToModify.BoneName = TEXT("spine_02");
            for (auto* Node : {&LowerRecoil, &UpperRecoil})
            {
                Node->RotationMode = BMM_Additive;
                Node->RotationSpace = BCS_ComponentSpace;
                Node->Alpha = 1.f;
            }
        }

        virtual FAnimNode_Base* GetCustomRootNode() override { return &ToLocal; }
        virtual void GetCustomNodes(TArray<FAnimNode_Base*>& Nodes) override
        {
            Nodes.Append({&Previous, &Outgoing, &Source, &Current, &Transition, &ReloadEval, &UpperOverlay, &ToComponent, &LowerRecoil, &UpperRecoil, &ToLocal});
        }

        virtual void PreUpdate(UAnimInstance* Instance, float DeltaSeconds) override
        {
            FAnimInstanceProxy::PreUpdate(Instance, DeltaSeconds);
            const auto* Data = CastChecked<UBriarShotgunAnimInstance>(Instance);
            const float TransitionAlpha = Data->PreviousPose.bIsValid ? Data->BlendAlpha : 1.f;
            if (!FAnimWeight::IsFullWeight(TransitionAlpha))
            {
                Previous.Snapshot = Data->PreviousPose;
            }
            Outgoing.SetSequence(Data->OutgoingLoop.Get());
            Outgoing.SetShouldLoop(true);
            Outgoing.SetTeleportToExplicitTime(true);
            Outgoing.SetExplicitTime(Data->OutgoingLoopTime);
            Source.Alpha = Data->OutgoingLoop ? 1.f : 0.f;

            Current.SetSequence(Data->ActiveClip);
            Current.SetShouldLoop(Data->bLooping);
            Current.SetTeleportToExplicitTime(true);
            Current.SetExplicitTime(Data->ClipTime);
            Transition.Alpha = TransitionAlpha;

            ReloadEval.SetSequence(Data->UpperOverlayClip.Get());
            ReloadEval.SetShouldLoop(false);
            ReloadEval.SetTeleportToExplicitTime(true);
            ReloadEval.SetExplicitTime(Data->UpperOverlayTime);
            UpperOverlay.OverlayAlpha = (Data->UpperOverlayClip && Data->UpperOverlayAlpha > KINDA_SMALL_NUMBER)
                ? Data->UpperOverlayAlpha
                : 0.f;
            UpperOverlay.PelvisWarpDeg = Data->PelvisWarpDeg;

            const float Angle = Data->HitRotationVector.Size();
            const FVector Axis = Angle > SMALL_NUMBER ? Data->HitRotationVector / Angle : FVector::RightVector;
            LowerRecoil.Rotation = FQuat(Axis, Angle * .65f).Rotator();
            UpperRecoil.Rotation = FQuat(Axis, Angle * .35f).Rotator();
        }
    };
}

void UBriarShotgunAnimInstance::SetUpperOverlay(UAnimSequence* Clip, float TimeSeconds, float Alpha, float PelvisWarpDegrees)
{
    UpperOverlayClip = Clip;
    UpperOverlayTime = Clip ? FMath::Clamp(TimeSeconds, 0.f, Clip->GetPlayLength()) : 0.f;
    UpperOverlayAlpha = Clip ? FMath::Clamp(Alpha, 0.f, 1.f) : 0.f;
    PelvisWarpDeg = FMath::Clamp(PelvisWarpDegrees, -62.f, 62.f);
}

FAnimInstanceProxy* UBriarShotgunAnimInstance::CreateAnimInstanceProxy()
{
    return new FBriarShotgunAnimProxy(this);
}

void UBriarShotgunAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy)
{
    delete static_cast<FBriarShotgunAnimProxy*>(Proxy);
}

void ABriarHoodShotgunMonster::OnRep_Cue()
{
    if (!HasAuthority() && GetWorld())
    {
        const uint32 Token = (uint32(Cue.Serial) << 16) | Cue.SampleMs;
        if (ReceivedSampleAt < 0. || SampleToken != Token)
        {
            SampleToken = Token;
            ReceivedSampleAt = GetWorld()->GetTimeSeconds();
        }
    }
    if (!bLoaded || !GetWorld()) return;

    const UGameInstance* CueGI = GetGameInstance();
    const bool bIsDedicated = (GetNetMode() == NM_DedicatedServer) || IsRunningDedicatedServer() || (CueGI && CueGI->IsDedicatedServerInstance());

    // 1. Sync independent upper-body moving reload audio/state BEFORE checking base Cue.Serial early-return!
    if (Cue.bReloading != bPresentedReloading || Cue.ReloadSerial != PresentedReloadSerial)
    {
        const bool bNewReload = Cue.bReloading && (!bPresentedReloading || Cue.ReloadSerial != PresentedReloadSerial);
        bPresentedReloading = Cue.bReloading;
        PresentedReloadSerial = Cue.ReloadSerial;
        if (bNewReload)
        {
            const float ReloadAge = FMath::Max(0.f, float(Clock() - Cue.ReloadStart));
            const int32 ReloadIdx = ClipIndexFor(EBriarShotgunAction::ReloadEmpty);
            PresentedOverlayClip = Clips.IsValidIndex(ReloadIdx) ? Clips[ReloadIdx].Get() : nullptr;
            PresentedOverlayTime = ReloadAge;
            // Late-joining clients snap overlay weight in immediately and skip stale opening sound.
            if (ReloadAge > 0.28f)
            {
                PresentedOverlayAlpha = 1.f;
            }
            else if (!bIsDedicated && Attenuation)
            {
                if (IsValid(ReloadVoice)) ReloadVoice->FadeOut(.05f, 0.f);
                if (auto* Wave = Waves.FindRef(TEXT("reload_empty")).Get())
                {
                    const FVector At = GetMesh()->DoesSocketExist(TEXT("WPN_root"))
                        ? GetMesh()->GetSocketLocation(TEXT("WPN_root"))
                        : GetActorLocation();
                    ReloadVoice = UGameplayStatics::SpawnSoundAttached(
                        Wave, GetMesh(), TEXT("WPN_root"), At, EAttachLocation::KeepWorldPosition,
                        true, .95f, 1.f, 0.f, Attenuation);
                }
            }
        }
        else if (!Cue.bReloading)
        {
            if (IsValid(ReloadVoice)) ReloadVoice->FadeOut(.06f, 0.f);
            ReloadVoice = nullptr;
        }
    }

    if (bPresented && Cue.Serial == PresentedSerial) return;

    const float Age = FMath::Max(0.f, float(Clock() - Cue.Start));
    if (IsValid(ActionVoice)) ActionVoice->FadeOut(.065f, 0.f);
    ActionVoice = nullptr;
    PresentedSerial = Cue.Serial;
    PresentedAge = Age;
    GetMesh()->bEnableUpdateRateOptimizations = !Attacking() && !Cue.bReloading && Cue.Action != EBriarShotgunAction::Death;
    bPresented = true;

    if (Cue.Action == EBriarShotgunAction::Death)
    {
        if (IsValid(ReloadVoice)) ReloadVoice->FadeOut(.05f, 0.f);
        ReloadVoice = nullptr;
        PresentedOverlayAlpha = 0.f;
        PresentedOverlayClip = nullptr;
        PresentedPelvisWarpDeg = 0.f;
        GetMesh()->bPauseAnims = false;
        GetCharacterMovement()->DisableMovement();
        GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        GetMesh()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
        if (bIsDedicated)
        {
            // Stop skeletal mesh tick immediately; Tick() retires ActorTick once Cue.SampleMs passes DeathLength
            // so late-joining clients settle silently instead of replaying a stale ghost ragdoll.
            GetMesh()->SetComponentTickEnabled(false);
            return;
        }
        Corpse->PrepareDeath(GetMesh());
    }

    AudioTime = Age <= .16f ? -.001f : Age;
    StrideTime = 0.f;
    Present(Age);
}

void ABriarHoodShotgunMonster::Present(float Age)
{
    auto* Anim = Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance());
    const int32 Idx = ClipIndexFor(Cue.Action);
    if (!Anim || !Clips.IsValidIndex(Idx)) return;
    auto* Clip = Clips[Idx].Get();
    if (!Clip) return;

    PresentedAction = Cue.Action;
    if (Cue.bAlreadyDown && Anim->ActiveClip) return;

    const bool bLoop =
        IsLocomotionAction(Cue.Action) ||
        Cue.Action == EBriarShotgunAction::Stun ||
        Cue.Action == EBriarShotgunAction::AimSingle ||
        Cue.Action == EBriarShotgunAction::AimDouble;

    FMonsterClipTransition Settings;
    Settings.StartTime = bLoop ? FMath::Fmod(Age, FMath::Max(.001f, Clip->GetPlayLength())) : Age;
    Settings.bContinueOutgoingLoop = bLoop;

    float Blend = 0.08f;
    if (Cue.Action == EBriarShotgunAction::FireSingle || Cue.Action == EBriarShotgunAction::FireDouble)
    {
        Blend = 0.04f;
    }
    else if (Cue.Action == EBriarShotgunAction::AimSingle || Cue.Action == EBriarShotgunAction::AimDouble)
    {
        Blend = 0.14f;
    }
    else if (bLoop)
    {
        Blend = 0.15f;
    }

    Anim->TransitionTo(Clip, bLoop, true, Blend, Settings);
    StrideTime = Settings.StartTime;
    if (bLoop && Age <= .16f) AudioTime = -.001f;
    if (bLoop && Age > .16f) AudioTime = StrideTime;
}

void ABriarHoodShotgunMonster::UpdatePresentation(float Dt, float Age)
{
    const UGameInstance* PresGI = GetGameInstance();
    const bool bIsDedicated = (GetNetMode() == NM_DedicatedServer) || IsRunningDedicatedServer() || (PresGI && PresGI->IsDedicatedServerInstance());
    if (bIsDedicated && IsMonsterDead()) return;

    // Pause visual animation while hard-frozen or petrified, strictly exempted when dead so
    // lethal hits on frozen targets still fall and transition to ragdoll cleanly!
    const auto* Status = Combat ? Combat->ResolveStatusComponent() : nullptr;
    const bool bHardFrozen = !IsMonsterDead() && Status && (Status->IsFrozen() || Status->IsPetrified());
    if (GetMesh() && GetMesh()->bPauseAnims != bHardFrozen)
    {
        GetMesh()->bPauseAnims = bHardFrozen;
    }
    if (bHardFrozen) return;

    auto* Anim = Cast<UBriarShotgunAnimInstance>(GetMesh()->GetAnimInstance());
    if (!Anim) return;
    if (!bPresented || PresentedAction != Cue.Action || !Anim->ActiveClip) Present(Age);
    if (!Anim->ActiveClip) return;

    const float Length = FMath::Max(.001f, Anim->ActiveClip->GetPlayLength());
    const bool bMove =
        Cue.Action == EBriarShotgunAction::Walk ||
        Cue.Action == EBriarShotgunAction::Run ||
        Cue.Action == EBriarShotgunAction::StrafeLeft ||
        Cue.Action == EBriarShotgunAction::StrafeRight ||
        Cue.Action == EBriarShotgunAction::Backpedal;
    const bool bLoop =
        bMove ||
        Cue.Action == EBriarShotgunAction::Idle ||
        Cue.Action == EBriarShotgunAction::Stun ||
        Cue.Action == EBriarShotgunAction::AimSingle ||
        Cue.Action == EBriarShotgunAction::AimDouble;

    // Compute smooth lower-body pelvis orientation warp + forward/reverse stride direction while facing target
    // (mirrors UnknownHumanoid: ActorYaw faces target, original Walk/Run legs orient smoothly along lateral velocity!).
    float StrideDirSign = 1.f;
    float TargetPelvisWarpDeg = 0.f;
    const FVector Vel = GetVelocity();
    const float Speed = Vel.Size2D();
    if (Cue.bCombatFacing && bMove && !IsMonsterDead() && Speed > 12.f)
    {
        const FVector LocalVel = GetActorQuat().UnrotateVector(Vel);
        const float MoveAngleDeg = FMath::RadiansToDegrees(FMath::Atan2(LocalVel.Y, LocalVel.X));
        if (FMath::Abs(MoveAngleDeg) <= 115.f)
        {
            StrideDirSign = 1.f;
            TargetPelvisWarpDeg = FMath::Clamp(MoveAngleDeg, -58.f, 58.f);
        }
        else
        {
            StrideDirSign = -1.f;
            const float BackResidual = FRotator::NormalizeAxis(MoveAngleDeg - (MoveAngleDeg >= 0.f ? 180.f : -180.f));
            TargetPelvisWarpDeg = FMath::Clamp(BackResidual, -48.f, 48.f);
        }
    }
    const bool bHardCutOverlay = (Cue.Action >= EBriarShotgunAction::Hit) || IsMonsterDead();
    PresentedPelvisWarpDeg = bHardCutOverlay
        ? 0.f
        : FMath::FInterpTo(PresentedPelvisWarpDeg, TargetPelvisWarpDeg, Dt, 12.f);

    // Update independent upper-body overlay (ReloadEmpty while reloading; AimIdle shouldered combat carry while strafing!)
    {
        const int32 ReloadIdx = ClipIndexFor(EBriarShotgunAction::ReloadEmpty);
        const int32 AimIdx = ClipIndexFor(EBriarShotgunAction::AimSingle);
        UAnimSequence* ReloadClip = Clips.IsValidIndex(ReloadIdx) ? Clips[ReloadIdx].Get() : nullptr;
        UAnimSequence* AimClip = Clips.IsValidIndex(AimIdx) ? Clips[AimIdx].Get() : nullptr;

        UAnimSequence* DesiredClip = nullptr;
        float DesiredTime = 0.f;
        float BlendInSec = BriarShotgunTiming::CombatAimOverlayBlendIn;
        float BlendOutSec = BriarShotgunTiming::CombatAimOverlayBlendOut;

        if (!bHardCutOverlay && IsLocomotionAction(Cue.Action))
        {
            if (Cue.bReloading && ReloadClip)
            {
                DesiredClip = ReloadClip;
                DesiredTime = FMath::Clamp(FMath::Max(0.f, float(Clock() - Cue.ReloadStart)), 0.f, ReloadClip->GetPlayLength());
                BlendInSec = BriarShotgunTiming::ReloadOverlayBlendIn;
                BlendOutSec = BriarShotgunTiming::ReloadOverlayBlendOut;
            }
            else if (Cue.bCombatFacing && AimClip)
            {
                DesiredClip = AimClip;
                DesiredTime = FMath::Fmod(FMath::Max(0.f, Age), FMath::Max(.001f, AimClip->GetPlayLength()));
                BlendInSec = BriarShotgunTiming::CombatAimOverlayBlendIn;
                BlendOutSec = BriarShotgunTiming::CombatAimOverlayBlendOut;
            }
        }

        if (bHardCutOverlay)
        {
            PresentedOverlayAlpha = 0.f;
            PresentedOverlayClip = nullptr;
            Anim->SetUpperOverlay(nullptr, 0.f, 0.f, 0.f);
        }
        else if (DesiredClip && DesiredClip == PresentedOverlayClip)
        {
            PresentedOverlayTime = DesiredTime;
            PresentedOverlayAlpha = FMath::Min(1.f, PresentedOverlayAlpha + Dt / FMath::Max(0.02f, BlendInSec));
            const float SmoothAlpha = FMath::SmoothStep(0.f, 1.f, PresentedOverlayAlpha);
            Anim->SetUpperOverlay(PresentedOverlayClip, PresentedOverlayTime, SmoothAlpha, PresentedPelvisWarpDeg);
        }
        else if (PresentedOverlayClip && PresentedOverlayAlpha > 0.04f)
        {
            // Smoothly fade out outgoing overlay (e.g. ReloadEmpty -> AimIdle or -> out-of-combat) before switching clip (0 snap!).
            PresentedOverlayAlpha = FMath::Max(0.f, PresentedOverlayAlpha - Dt / FMath::Max(0.02f, BlendOutSec));
            const float SmoothAlpha = FMath::SmoothStep(0.f, 1.f, PresentedOverlayAlpha);
            Anim->SetUpperOverlay(SmoothAlpha > KINDA_SMALL_NUMBER ? PresentedOverlayClip : nullptr,
                PresentedOverlayTime, SmoothAlpha, PresentedPelvisWarpDeg);
            if (PresentedOverlayAlpha <= 0.04f)
            {
                PresentedOverlayClip = DesiredClip;
                PresentedOverlayTime = DesiredTime;
            }
        }
        else
        {
            PresentedOverlayClip = DesiredClip;
            PresentedOverlayTime = DesiredTime;
            if (PresentedOverlayClip)
            {
                PresentedOverlayAlpha = FMath::Min(1.f, Dt / FMath::Max(0.02f, BlendInSec));
                const float SmoothAlpha = FMath::SmoothStep(0.f, 1.f, PresentedOverlayAlpha);
                Anim->SetUpperOverlay(PresentedOverlayClip, PresentedOverlayTime, SmoothAlpha, PresentedPelvisWarpDeg);
            }
            else
            {
                PresentedOverlayAlpha = 0.f;
                Anim->SetUpperOverlay(nullptr, 0.f, 0.f, PresentedPelvisWarpDeg);
            }
        }
    }

    PresentedAge = FMath::Max(PresentedAge, Age);
    float T = FMath::Min(PresentedAge, Length);
    if (bLoop)
    {
        if (bMove)
        {
            const float RefSpeed = (Cue.Action == EBriarShotgunAction::Walk)
                ? BriarShotgunTiming::WalkAnimRefSpeed
                : BriarShotgunTiming::RunAnimRefSpeed;
            StrideTime += Dt * StrideDirSign * FMath::Clamp(Speed / FMath::Max(1.f, RefSpeed), 0.20f, 1.85f);
            StrideTime = FMath::Fmod(StrideTime, Length);
            if (StrideTime < 0.f) StrideTime += Length;
        }
        else
        {
            StrideTime = PresentedAge;
        }
        T = FMath::Fmod(StrideTime, Length);
        if (T < 0.f) T += Length;
        if (StrideDirSign > 0.f && T < AudioTime && AudioTime - T > Length * .5f) AudioTime = -.001f;
        else if (StrideDirSign < 0.f && T > AudioTime && T - AudioTime > Length * .5f) AudioTime = Length + .001f;
    }

    if (!Cue.bAlreadyDown) Anim->SetCombatTime(T);
    if (!bIsDedicated)
    {
        if (StrideDirSign >= 0.f && T >= AudioTime)
        {
            StepAudio(AudioTime, T);
            AudioTime = T;
        }
        else if (StrideDirSign < 0.f && T <= AudioTime)
        {
            StepAudio(T, AudioTime);
            AudioTime = T;
        }
    }

    if (Cue.Action != EBriarShotgunAction::Death) return;
    // Late-join / re-relevance guard: an already-finished death settles quietly at the final pose
    // instead of launching a stale ghost ragdoll drop seconds after death.
    if (Age >= Length && !Corpse->WasAttempted())
    {
        Corpse->FreezeAnimatedPose(GetMesh());
        SetActorTickEnabled(false);
        return;
    }
    const bool bHandoff = Age >= Length * MonsterCombatTuning::DeathAnimationFraction || Cue.bAlreadyDown;
    if (!Corpse->WasAttempted())
    {
        if (!Cue.bAlreadyDown) Corpse->RecordDeathPose(GetMesh(), Dt);
        if (bHandoff && Corpse->Start(GetMesh(), FVector::ZeroVector, true)) return;
    }
    if (Age >= Length || Cue.bAlreadyDown)
    {
        Corpse->FreezeAnimatedPose(GetMesh());
        SetActorTickEnabled(false);
    }
}

void ABriarHoodShotgunMonster::Sound(FName Id, FVector Point, float Gain, float Pitch, bool bFollow)
{
    const UGameInstance* SndGI = GetGameInstance();
    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer() || (SndGI && SndGI->IsDedicatedServerInstance()) || !Attenuation) return;
    auto* Wave = Waves.FindRef(Id).Get();
    if (!Wave) return;
    if (bFollow)
    {
        if (IsValid(ActionVoice)) ActionVoice->FadeOut(.06f, 0.f);
        ActionVoice = UGameplayStatics::SpawnSoundAttached(
            Wave, GetMesh(), NAME_None, Point, EAttachLocation::KeepWorldPosition, true, Gain, Pitch, 0.f, Attenuation);
    }
    else
    {
        UGameplayStatics::PlaySoundAtLocation(this, Wave, Point, Gain, Pitch, 0.f, Attenuation);
    }
}

void ABriarHoodShotgunMonster::MulticastShotBurst_Implementation(
    uint16 Serial, FVector_NetQuantize MuzzlePos, FVector_NetQuantizeNormal AimDir, bool bDoubleBarrel, uint16 SpreadSeed)
{
    const UGameInstance* ShotGI = GetGameInstance();
    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer() || (ShotGI && ShotGI->IsDedicatedServerInstance()) || !GetWorld()) return;

    FVector VisualMuzzle = MuzzlePos;
    if (bLoaded && GetMesh() && GetMesh()->DoesSocketExist(TEXT("WPN_SOCKET_Muzzle")))
    {
        const FVector LocalMuz = GetMesh()->GetSocketLocation(TEXT("WPN_SOCKET_Muzzle"));
        if (!LocalMuz.ContainsNaN() && FVector::DistSquared(LocalMuz, MuzzlePos) < FMath::Square(140.f))
        {
            VisualMuzzle = LocalMuz;
        }
    }

    const FVector Dir = FVector(AimDir).GetSafeNormal();
    const FRotator AimRot = Dir.Rotation();
    const FVector LowerMuzzle = bDoubleBarrel ? ComputeLowerMuzzleLocation(VisualMuzzle, Dir) : VisualMuzzle;

    static const FName ShotIds[4] = {TEXT("shot_1"), TEXT("shot_2"), TEXT("shot_3"), TEXT("shot_4")};
    const int32 PickA = int32(SpreadSeed % 4u);
    Sound(ShotIds[PickA], VisualMuzzle, bDoubleBarrel ? 1.12f : 1.0f, bDoubleBarrel ? 0.93f : FMath::FRandRange(0.96f, 1.04f));
    if (bDoubleBarrel)
    {
        Sound(ShotIds[(PickA + 1) % 4], LowerMuzzle, 0.85f, 0.86f);
    }

    if (!WeaponFX) return;
    if (!WeaponFX->IsReady())
    {
        WeaponFX->SetWorldGunSuppressed(false);
        WeaponFX->SetWorldGunType(FName(OverUnder725::Id), false, false, FTransform::Identity);
        WeaponFX->InitializeWorldTracers(false);
        WeaponFX->PrewarmShotFX();
    }

    // Authentic 725 break-open Niagara muzzle flash & smoke impulse on upper (+ lower on paired blast) barrels.
    WeaponFX->OnShotAtMuzzle(false, FTransform(AimRot, VisualMuzzle), 1.f, 0.f, nullptr, EWeaponTracerStyle::Standard, true, true);
    if (bDoubleBarrel)
    {
        WeaponFX->OnShotAtMuzzle(false, FTransform(AimRot, LowerMuzzle), 1.f, 0.f, nullptr, EWeaponTracerStyle::Standard, true, false);
    }

    // Replay ALL 12 (single) / 24 (double = 2x12) pellets with the exact latest ue_725 CapsuleTracer profile
    // and deterministic 1:1 spread directions matching server authority.
    const int32 TotalPellets = bDoubleBarrel ? FMath::Max(1, DoublePelletCount) : FMath::Max(1, SinglePelletCount);
    const int32 ImpactStride = bDoubleBarrel ? 2 : 1; // Up to 12 rich surface/flesh impact bursts per volley
    FRandomStream Stream(int32(SpreadSeed) + 725);
    const float PatternTwistRad = Stream.FRandRange(0.f, 2.f * PI);

    FCollisionQueryParams Query(SCENE_QUERY_STAT(BriarShotgunTracer), false, this);
    Query.bReturnPhysicalMaterial = true;
    Query.bReturnFaceIndex = true;

    TArray<FHitResult> DelayedImpacts;
    DelayedImpacts.Reserve(12);
    float DelayedDistSum = 0.f;

    for (int32 P = 0; P < TotalPellets; ++P)
    {
        const FVector BarrelOrigin = (bDoubleBarrel && P >= OverUnder725::PelletCount) ? LowerMuzzle : VisualMuzzle;
        const FVector RayDir = ComputePelletDirection(Dir, P, bDoubleBarrel, PatternTwistRad, Stream);
        const FVector TraceEnd = BarrelOrigin + RayDir * BriarShotgunTiming::MaxPelletTraceRange;

        FHitResult Hit;
        const bool bHit = RangedAttackQuery::TraceToPlayer(GetWorld(), this, Hit, BarrelOrigin, TraceEnd, 3.f, Query);
        const FVector EndPos = bHit ? Hit.ImpactPoint : TraceEnd;
        WeaponFX->PlayWorldTracer(
            BarrelOrigin,
            EndPos,
            BriarShotgunTiming::PelletVisualSpeed,
            false,
            0.f,
            false,
            bHit ? &Hit : nullptr,
            false,
            false);

        if (bHit && (P % ImpactStride) == 0)
        {
            const float Dist = FVector::Distance(BarrelOrigin, Hit.ImpactPoint);
            if (Dist <= 550.f)
            {
                WeaponFX->OnRoundImpact(Hit, false, false, nullptr);
            }
            else
            {
                DelayedImpacts.Add(Hit);
                DelayedDistSum += Dist;
            }
        }
    }

    if (!DelayedImpacts.IsEmpty())
    {
        const float AvgDist = DelayedDistSum / float(DelayedImpacts.Num());
        const float ImpactDelay = FMath::Clamp(AvgDist / BriarShotgunTiming::PelletVisualSpeed, 0.015f, 0.085f);
        TWeakObjectPtr<UFPSWeaponFXComponent> WeakFX(WeaponFX);
        FTimerHandle ImpactTimer;
        GetWorld()->GetTimerManager().SetTimer(
            ImpactTimer,
            FTimerDelegate::CreateLambda([WeakFX, Hits = MoveTemp(DelayedImpacts)]()
            {
                if (UFPSWeaponFXComponent* FX = WeakFX.Get())
                {
                    for (const FHitResult& H : Hits)
                    {
                        FX->OnRoundImpact(H, false, false, nullptr);
                    }
                }
            }),
            ImpactDelay,
            false);
    }
}

void ABriarHoodShotgunMonster::MulticastBashContact_Implementation(uint16 Serial, FVector_NetQuantize ContactPoint)
{
    const UGameInstance* BashGI = GetGameInstance();
    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer() || (BashGI && BashGI->IsDedicatedServerInstance())) return;
    Sound(TEXT("melee_hit_01"), ContactPoint, 1.05f, FMath::FRandRange(0.90f, 0.98f));
    Sound(TEXT("Contact"), ContactPoint, 0.85f, FMath::FRandRange(0.88f, 0.96f));
}

void ABriarHoodShotgunMonster::StepAudio(float From, float To)
{
    using namespace BriarShotgunTiming;
    auto Plays = [&](float Frame) { return From * Hz < Frame && To * Hz >= Frame; };
    const FVector Origin = GetActorLocation();

    auto Foley = [&](float Frame, FName Id, float Volume, float Pitch = 1.f, FName Bone = NAME_None, bool Follow = false)
    {
        if (!Plays(Frame)) return;
        const FVector At = (!Bone.IsNone() && GetMesh()->DoesSocketExist(Bone))
            ? GetMesh()->GetSocketLocation(Bone)
            : Origin;
        Sound(Id, At, Volume, Pitch, Follow);
    };
    auto Foot = [&](float Frame, bool bLeft, float Level)
    {
        Foley(Frame, bLeft ? TEXT("StepA") : TEXT("StepB"), Level,
            Cue.Action == EBriarShotgunAction::Run ? 1.10f : 1.0f,
            bLeft ? TEXT("foot_l") : TEXT("foot_r"));
    };

    switch (Cue.Action)
    {
        case EBriarShotgunAction::Idle:
            Foley(18, TEXT("Breath"), .30f, 1.f, TEXT("head"), true);
            break;
        case EBriarShotgunAction::Walk:
            Foot(1, false, .45f);
            Foot(43, true, .45f);
            break;
        case EBriarShotgunAction::Run:
        case EBriarShotgunAction::StrafeLeft:
        case EBriarShotgunAction::StrafeRight:
        case EBriarShotgunAction::Backpedal:
            Foot(1, false, .62f);
            Foot(25, true, .62f);
            break;
        case EBriarShotgunAction::AimSingle:
            Foley(1, TEXT("ads_in"), .78f, 1.0f, TEXT("WPN_root"));
            break;
        case EBriarShotgunAction::AimDouble:
            Foley(1, TEXT("ads_in"), .88f, 0.88f, TEXT("WPN_root"));
            Foley(6, TEXT("Breath"), .68f, 0.84f, TEXT("head"), true);
            break;
        case EBriarShotgunAction::ReloadEmpty:
            Foley(0, TEXT("reload_empty"), .95f, 1.0f, TEXT("WPN_root"), true);
            break;
        case EBriarShotgunAction::MeleeBash:
            Foley(4, TEXT("Grunt"), .76f, 0.92f, TEXT("head"));
            Foley(18, TEXT("melee_miss_01"), .92f, 0.90f, TEXT("WPN_root"));
            Foot(21, true, .78f);
            break;
        case EBriarShotgunAction::Hit:
            Foley(0, TEXT("Grunt"), .66f, 1.12f, TEXT("head"));
            break;
        case EBriarShotgunAction::Stun:
            Foley(2, TEXT("Breath"), .55f, .86f, TEXT("head"), true);
            break;
        case EBriarShotgunAction::Knockdown:
            Foley(0, TEXT("Grunt"), .78f, .8f, TEXT("head"));
            Foley(33, TEXT("Body"), .86f, .96f, TEXT("pelvis"));
            Foley(48, TEXT("Drop"), .72f, .92f, TEXT("WPN_root"));
            break;
        case EBriarShotgunAction::GetUp:
            Foley(38, TEXT("Grunt"), .53f, .84f, TEXT("head"));
            Foley(74, TEXT("ads_out"), .52f, .90f, TEXT("WPN_root"));
            Foot(92, false, .53f);
            Foot(113, true, .51f);
            break;
        case EBriarShotgunAction::Death:
            Foley(0, TEXT("Fall"), .85f, 1.f, TEXT("head"));
            if (!Cue.bAlreadyDown)
            {
                Foley(36, TEXT("Drop"), .88f, .92f, TEXT("WPN_root"));
                Foley(67, TEXT("Body"), 1.f, .9f, TEXT("pelvis"));
            }
            break;
        default:
            break;
    }
}
