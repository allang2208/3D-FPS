#include "M4TacticalSprintComponent.h"
#include "ASH12Oden.h"
#include "M16MW19.h"
#include "ASH12SprintLift.h"
#include "M4A1MW19Assets.h"
#include "AKMMW19Assets.h"
#include "Saiga12KWeaponAssets.h"
#include "HK416WeaponAssets.h"
#include "LMG201Attachments.h"
#include "LMG201WeaponAssets.h"
#include "FPSGunplayAnimInstance.h"
#include "WeaponGripProfile.h"
#include "Animation/AnimSequence.h"
#include "ASH12WeaponAssets.h"
#include "M16WeaponAssets.h"
#include "M16Attachments.h"
#include "A762WeaponAssets.h"
#include "SVDWeaponAssets.h"
#include "M24WeaponAssets.h"
#include "Super90WeaponAssets.h"
#include "TubeShotgunAssets.h"
#include "PKMLowpolyWeaponAssets.h"
#include "M249WeaponAssets.h"
#include "A762Attachments.h"
#include "SVDAttachments.h"
#include "PKMAttachments.h"
#include "../FPSGAMECharacter.h"

UM4TacticalSprintComponent::UM4TacticalSprintComponent()
{
    PrimaryComponentTick.bCanEverTick = false;
}

void UM4TacticalSprintComponent::Configure(ERifleSprintWeapon Weapon)
{
    Reset();
    const auto* Character=Cast<AFPSGAMECharacter>(GetOwner());
    const bool bMW19 = Character && Character->UsesMW19RifleMotion();
    const bool bMW19AKM = Character && Character->UsesMW19AKMMotion();
    const TCHAR* OdenFamily = Character && Character->UsesOdenMotion() ? ASH12Oden::Family(Character->AKMViewmodel) : nullptr;
    const FString M16Group = Character && Character->UsesM16Motion()
        ? M16MW19::Group(Character->AppliedWeaponVisualParts) : FString();
    const FString SaigaGroup = Character && Character->IsSaiga12KWeapon()
        ? Saiga12KWeaponAssets::Grip(Character->AppliedWeaponVisualParts.FindRef(TEXT("underbarrel"))) : FString();
    const FString MW19Prefix = !SaigaGroup.IsEmpty() ? FString(Saiga12KWeaponAssets::MotionRoot)+SaigaGroup+TEXT("/")
        : !M16Group.IsEmpty() ? FString::Printf(TEXT("%s/%s/"),M16MW19::Root,*M16Group) : OdenFamily ? FString::Printf(TEXT("%s/%s/"),ASH12Oden::Root,OdenFamily) : bMW19
        ? FString::Printf(TEXT("%s/%s/"),
            bMW19AKM ? AKMMW19Assets::Root : M4A1MW19Assets::Root,
            bMW19AKM ? AKMMW19Assets::FamilyFolder(Character->ActiveInventoryWeaponDefinition) : M4A1MW19Assets::FamilyFolder(Character->ActiveInventoryWeaponDefinition))
        : FString();
    const bool bHadMW19 = !Clips.IsEmpty() && Clips[0] && (Clips[0]->GetPathName().StartsWith(TEXT("/Game/Weapons/M4A1_MW19_R8/"))
        || Clips[0]->GetPathName().StartsWith(TEXT("/Game/Weapons/AKM_MW19_R1/"))
        || Clips[0]->GetPathName().StartsWith(Saiga12KWeaponAssets::MotionRoot)
        || Clips[0]->GetPathName().StartsWith(M16MW19::Root)
        || Clips[0]->GetPathName().StartsWith(ASH12Oden::Root));
    const bool bMW19FamilyChanged = bMW19 != bHadMW19 || (bMW19 && (Clips.IsEmpty() || !Clips[0] || !Clips[0]->GetPathName().StartsWith(MW19Prefix)));
    const bool bHK416=Character&&Character->IsHK416Weapon();
    const bool bHadHK416=!Clips.IsEmpty()&&Clips[0]&&Clips[0]->GetPathName().StartsWith(TEXT("/Game/Weapons/HK416/"));
    const bool bA762=Character && Character->ActiveInventoryWeaponDefinition==A762WeaponAssets::Definition;
    const bool bHadA762=!Clips.IsEmpty() && Clips[0] && Clips[0]->GetPathName().StartsWith(TEXT("/Game/Weapons/A762/"));
    const bool bLMG=Character && Character->ActiveInventoryWeaponDefinition==LMG201WeaponAssets::Definition;
    const bool bHadLMG=!Clips.IsEmpty() && Clips[0] && Clips[0]->GetPathName().StartsWith(TEXT("/Game/Weapons/LMG201/"));
    if (CurrentWeapon != Weapon || bMW19FamilyChanged || bA762!=bHadA762 || bLMG!=bHadLMG || bHK416!=bHadHK416)
    {
        Clips.Reset();
        SuperSprintClips.Reset();
    }
    CurrentWeapon = Weapon;
    CurrentGrip = EM4SprintGrip::Base;
    bMW19DualTier = bMW19;
    bEnabled = Weapon != ERifleSprintWeapon::None;
    if (!bEnabled || !Clips.IsEmpty()) return;
    if (bMW19)
    {
        const FString& Def = Character->ActiveInventoryWeaponDefinition;
        auto MW19Anim = [&](const TCHAR* Clip) -> UAnimSequence*
        {
            if (Def == Saiga12KWeaponAssets::Definition)
                return LoadObject<UAnimSequence>(nullptr, *Saiga12KWeaponAssets::AnimationPath(Clip,SaigaGroup));
            const FString Path = !M16Group.IsEmpty() ? M16MW19::Path(M16Group,Clip) : OdenFamily ? ASH12Oden::Path(OdenFamily,Clip) : bMW19AKM ? AKMMW19Assets::AnimationPath(Def, Clip) : M4A1MW19Assets::AnimationPath(Def, Clip);
            return LoadObject<UAnimSequence>(nullptr, *Path);
        };
        UAnimSequence* InClip = MW19Anim(TEXT("sprint_in"));
        UAnimSequence* LoopClip = MW19Anim(TEXT("sprint_loop"));
        UAnimSequence* OutClip = MW19Anim(TEXT("sprint_out"));
        for (int32 Grip = 0; Grip < 6; ++Grip)
        {
            Clips.Add(InClip);
            Clips.Add(LoopClip);
            Clips.Add(OutClip);
        }
        SuperSprintClips.Add(MW19Anim(TEXT("super_sprint_in")));
        SuperSprintClips.Add(MW19Anim(TEXT("super_sprint_loop")));
        SuperSprintClips.Add(MW19Anim(TEXT("super_sprint_out")));
        return;
    }
    if(Weapon==ERifleSprintWeapon::M249)
    {
        for(const TCHAR* Role:{TEXT("sprint_enter"),TEXT("sprint_loop"),TEXT("sprint_exit")})
            Clips.Add(LoadObject<UAnimSequence>(nullptr,*M249WeaponAssets::AnimationPath(Role)));
        const auto BaseClips=Clips;
        for(int32 Grip=1;Grip<6;++Grip) Clips.Append(BaseClips);
        return;
    }
    if(Weapon==ERifleSprintWeapon::M24)
    {
        // Magazine length changes reload contact only. Reuse these three native
        // sequences for every grip index, independent of the reload-only layer.
        for(int32 Grip=0;Grip<6;++Grip)
            for(const TCHAR* Role:{TEXT("sprint_enter"),TEXT("sprint_loop"),TEXT("sprint_exit")})
                Clips.Add(LoadObject<UAnimSequence>(nullptr,*M24WeaponAssets::AnimationPath(Role)));
        return;
    }
    const auto* Shared=Character?Character->WeaponGripProfileFor(EM4SprintGrip::Angled):nullptr;
    const bool bNeedsDrum=Weapon==ERifleSprintWeapon::M4||Weapon==ERifleSprintWeapon::M16||bHK416;
    if(Shared&&(!bNeedsDrum||Character->WeaponGripProfileFor(EM4SprintGrip::Drum)))
    {
        TArray<TObjectPtr<UAnimSequence>> SharedClips;
        for(int32 Grip=0;Grip<6;++Grip)
            for(const TCHAR* Role:{TEXT("sprint_enter"),TEXT("sprint_loop"),TEXT("sprint_exit")})
            {
                const auto* Profile=Character->WeaponGripProfileFor(static_cast<EM4SprintGrip>(Grip));
                const auto* Layer=(Profile?Profile:Shared)->FindAction(Role);
                // A missing attachment profile keeps the complete legacy sprint set.
                if((Grip>=2&&!Profile)||!Layer){SharedClips.Reset();break;}
                SharedClips.Add(Profile?Layer->Playback():Layer->Base.Get());
            }
        if(SharedClips.Num()==18){Clips=MoveTemp(SharedClips);return;}
    }
    if (Weapon==ERifleSprintWeapon::M870)
    {
        for(int32 Grip=0;Grip<6;++Grip)
            for(const TCHAR* Role:{TEXT("sprint_enter"),TEXT("sprint_loop"),TEXT("sprint_exit")})
                Clips.Add(LoadObject<UAnimSequence>(nullptr,*M870WeaponAssets::AnimationPath(Role)));
        return;
    }
    if (Weapon==ERifleSprintWeapon::Super90)
    {
        // Native base motion; installed foregrips apply their matching sparse
        // entry/return layers in the existing animation profile channels.
        for(int32 Grip=0;Grip<6;++Grip)
            for(const TCHAR* Role:{TEXT("enter"),TEXT("loop"),TEXT("exit")})
                Clips.Add(LoadObject<UAnimSequence>(nullptr,*Super90WeaponAssets::SprintAnimationPath(Role)));
        return;
    }
    if (bHK416)
    {
        for (const TCHAR* Family:{TEXT("base"),TEXT("drum"),TEXT("angled"),TEXT("vertical"),TEXT("canted"),TEXT("prism")})
            for (const TCHAR* Kind:{TEXT("sprint_enter"),TEXT("sprint_loop"),TEXT("sprint_exit")})
                Clips.Add(LoadObject<UAnimSequence>(nullptr,*HK416WeaponAssets::AnimationPath(Kind,Family)));
        return;
    }

    if (bLMG)
    {
        for(const TCHAR* Family:{TEXT("base"),TEXT("base"),TEXT("angled"),TEXT("vertical"),TEXT("canted"),TEXT("prism")})
            for(const TCHAR* Clip:{TEXT("sprint_enter"),TEXT("sprint_loop"),TEXT("sprint_exit")})
                Clips.Add(LoadObject<UAnimSequence>(nullptr,*(FCString::Strcmp(Family,TEXT("base"))==0?LMG201WeaponAssets::AnimationPath(Clip):LMG201Attachments::AnimationPath(Family,Clip))));
        return;
    }
    if (Weapon==ERifleSprintWeapon::SVD)
    {
        int32 GripIndex=0;
        for(const TCHAR* Family:{TEXT("base"),TEXT("base"),TEXT("angled"),TEXT("vertical"),TEXT("canted"),TEXT("prism")})
        {
            const bool bShared=FCString::Strcmp(Family,TEXT("base"))==0
                ||(Character&&Character->WeaponGripProfileFor(static_cast<EM4SprintGrip>(GripIndex)));
            for(const TCHAR* Clip:{TEXT("sprint_enter"),TEXT("sprint_loop"),TEXT("sprint_exit")})
                Clips.Add(LoadObject<UAnimSequence>(nullptr,*(bShared?SVDWeaponAssets::AnimationPath(Clip):SVDAttachments::AnimationPath(Family,Clip))));
            ++GripIndex;
        }
        return;
    }
    if (Weapon==ERifleSprintWeapon::PKM)
    {
        for (const TCHAR* Family:{TEXT("base"),TEXT("base"),TEXT("angled"),TEXT("vertical"),TEXT("canted"),TEXT("prism")})
            for (const TCHAR* Clip:{TEXT("sprint_enter"),TEXT("sprint_loop"),TEXT("sprint_exit")})
                Clips.Add(LoadObject<UAnimSequence>(nullptr,*(FCString::Strcmp(Family,TEXT("base"))==0?PKMLowpolyWeaponAssets::AnimationPath(Clip):PKMAttachments::AnimationPath(Family,Clip))));
        return;
    }
    if (bA762)
    {
        for (const TCHAR* Family:{TEXT("base"),TEXT("base"),TEXT("angled"),TEXT("vertical"),TEXT("canted"),TEXT("prism")})
            for (const TCHAR* Clip:{TEXT("sprint_enter"),TEXT("sprint_loop"),TEXT("sprint_exit")})
                Clips.Add(LoadObject<UAnimSequence>(nullptr,*(FCString::Strcmp(Family,TEXT("base"))==0
                    ?A762WeaponAssets::AnimationPath(Clip):A762Attachments::AnimationPath(Family,Clip))));
        return;
    }
    if (Weapon == ERifleSprintWeapon::M16)
    {
        const TCHAR* Families[]={TEXT("base"),TEXT("drum"),TEXT("angled"),TEXT("vertical"),TEXT("canted"),TEXT("prism")};
        const TCHAR* BaseKinds[]={TEXT("sprint_enter"),TEXT("sprint_loop"),TEXT("sprint_exit")};
        const TCHAR* Kinds[]={TEXT("SprintEnter"),TEXT("SprintLoop"),TEXT("SprintExit")};
        for (int32 Grip=0; Grip<6; ++Grip)
            for (int32 Kind=0; Kind<3; ++Kind)
                Clips.Add(LoadObject<UAnimSequence>(nullptr,*(Grip==0?M16WeaponAssets::AnimationPath(BaseKinds[Kind]):M16Attachments::AnimationPath(Families[Grip],Kinds[Kind]))));
        return;
    }
    if (Weapon == ERifleSprintWeapon::ASH12)
    {
        for (const TCHAR* Grip : {TEXT("base"), TEXT("base"), TEXT("angled"), TEXT("vertical"), TEXT("canted"), TEXT("prism")})
            for (const TCHAR* Kind : {TEXT("Enter"), TEXT("Loop"), TEXT("Exit")})
                Clips.Add(LoadObject<UAnimSequence>(nullptr, *ASH12WeaponAssets::SprintAnimationPath(Kind, Grip)));
        return;
    }
    const TCHAR* WeaponName = Weapon == ERifleSprintWeapon::AKM ? TEXT("AKM") : TEXT("QBZ191");
    for (const TCHAR* Grip : {TEXT("Base"), TEXT("Drum"), TEXT("Angled"), TEXT("Vertical"), TEXT("Canted"), TEXT("Prism")})
        for (const TCHAR* Kind : {TEXT("Enter"), TEXT("Loop"), TEXT("Exit")})
        {
            // Only M4 has a distinct drum support idle. The other rifles keep
            // their base support grip with a drum, matching their idle layer.
            const TCHAR* RifleGrip = FCString::Strcmp(Grip, TEXT("Drum")) == 0 ? TEXT("Base") : Grip;
            const FString Path = Weapon == ERifleSprintWeapon::M4
                ? FString::Printf(TEXT("/Game/Weapons/M4TacticalSprint20260915/%s/A_M4_TacticalSprint_%s_%s"), Grip, Grip, Kind)
                : FString::Printf(TEXT("/Game/Weapons/RifleTacticalSprint20260915/%s/%s/A_%s_TacticalSprint_%s_%s"),
                    WeaponName, RifleGrip, WeaponName, RifleGrip, Kind);
            Clips.Add(LoadObject<UAnimSequence>(nullptr, *Path));
        }
}

void UM4TacticalSprintComponent::Reset()
{
    Progress = Phase = StrideWeight = 0.f;
    SustainedSprintSeconds = SuperBlend = 0.f;
    bEntering = bMW19SuperSprint = false;
    MW19State = EMW19SprintState::Inactive;
    MW19StateTime = MW19LoopTime = MW19SuperLoopTime = 0.f;
    MW19FromClip = nullptr;
    MW19FromTime = MW19CrossfadeAge = MW19CrossfadeDur = 0.f;
    MW19ExitRate = 1.f;
    MW19CamPhase = 0.f;
    bMW19CamPhaseValid = false;
}

float UM4TacticalSprintComponent::GetMW19CameraSprintPhase(float FallbackPhase) const
{
    return (bMW19DualTier && bMW19CamPhaseValid) ? MW19CamPhase : FallbackPhase;
}

float UM4TacticalSprintComponent::GetMW19CameraSprintAmplitudeScale() const
{
    if (!bMW19DualTier) return 1.f;
    // Slightly calmer, weightier camera bob during high-ready tactical sprint to match the slower 1.40 Hz arm cadence.
    return FMath::Lerp(0.90f, 0.80f, FMath::Clamp(SuperBlend, 0.f, 1.f));
}

void UM4TacticalSprintComponent::PrepareMW19EntryFromLocomotion(UAnimSequence* PrevClip, float PrevTime, float PrevWeight)
{
    if (!bMW19DualTier || MW19State != EMW19SprintState::Inactive || !PrevClip || PrevWeight <= 0.08f) return;
    MW19FromClip = PrevClip;
    MW19FromTime = PrevTime;
    MW19CrossfadeAge = 0.f;
    MW19CrossfadeDur = 0.12f;
}

UAnimSequence* UM4TacticalSprintComponent::Clip(int32 Kind) const
{
    const int32 Index = static_cast<int32>(CurrentGrip) * 3 + Kind;
    return Clips.IsValidIndex(Index) ? Clips[Index].Get() : nullptr;
}

bool UM4TacticalSprintComponent::OwnsPose() const
{
    return bEnabled && Clip(0) && Clip(1) && Clip(2);
}

void UM4TacticalSprintComponent::Advance(float DeltaSeconds, bool bWeaponReady,
    bool bSprintRequested, EM4SprintGrip Grip, float StridePhase, float GroundWeight, bool bWeaponActionExit)
{
    if (CurrentGrip != Grip)
    {
        Reset();
        CurrentGrip = Grip;
    }
    if (!bWeaponReady || !OwnsPose())
    {
        Reset();
        return;
    }
    bEntering = bSprintRequested;
    const float Dt = FMath::Max(0.f, DeltaSeconds);
    Phase = FMath::Fmod(StridePhase, 2.f * PI) / (2.f * PI);
    StrideWeight = FMath::Clamp(GroundWeight, 0.f, 1.f);

    if (bMW19DualTier)
    {
        UAnimSequence* InClip = Clip(0);
        UAnimSequence* LoopClip = Clip(1);
        UAnimSequence* OutClip = Clip(2);
        const bool bHasSuperClips = SuperSprintClips.Num() == 3
            && SuperSprintClips[0] && SuperSprintClips[1] && SuperSprintClips[2];
        UAnimSequence* SuperLoop = bHasSuperClips ? SuperSprintClips[1].Get() : nullptr;
        UAnimSequence* SuperOut = bHasSuperClips ? SuperSprintClips[2].Get() : nullptr;
        const float InLen = FMath::Max(0.05f, InClip->GetPlayLength());
        const float LoopLen = FMath::Max(0.05f, LoopClip->GetPlayLength());
        const float OutLen = FMath::Max(0.05f, OutClip->GetPlayLength());
        const float SuperLoopLen = SuperLoop ? FMath::Max(0.05f, SuperLoop->GetPlayLength()) : 2.f;
        const float SuperOutLen = SuperOut ? FMath::Max(0.05f, SuperOut->GetPlayLength()) : 0.8f;
        const auto* RifleOwner = Cast<AFPSGAMECharacter>(GetOwner());
        const bool bSaigaLift = RifleOwner && RifleOwner->IsSaiga12KWeapon() && bHasSuperClips;
        const bool bStagedLift = bSaigaLift || ((CurrentWeapon == ERifleSprintWeapon::ASH12 || CurrentWeapon == ERifleSprintWeapon::M16) && bHasSuperClips);
        const float SuperRaiseDur = bStagedLift ? ASH12SprintLift::Duration : 0.30f;
        // Slower, weightier natural tactical cadence (aligned to camera bob & left-arm pendulum):
        //   SprintLoop (~1.50 Hz) & SuperLoop (~1.40 Hz = 0.71s/cycle, down from frantic 2.16 Hz!)
        const float SprintLoopRate = FMath::Lerp(0.70f, 0.82f, StrideWeight);
        const float SuperLoopRate  = FMath::Lerp(0.62f, 0.72f, StrideWeight);
        // Exact phase offset of super_sprint_loop right-sway / left-arm apex (+79.3 deg = 1.384 rad)
        constexpr float SuperLoopPhi0 = 1.384f;
        if (!bMW19CamPhaseValid)
        {
            MW19CamPhase = StridePhase;
            bMW19CamPhaseValid = true;
        }

        if (MW19CrossfadeDur > 0.f)
        {
            MW19CrossfadeAge += Dt;
            if (MW19CrossfadeAge >= MW19CrossfadeDur)
            {
                MW19FromClip = nullptr;
                MW19CrossfadeDur = 0.f;
                MW19CrossfadeAge = 0.f;
            }
        }

        auto BeginSprintOut = [&](UAnimSequence* From, float FromT, float StartT, float FadeDur)
        {
            MW19FromClip = From;
            MW19FromTime = FromT;
            MW19CrossfadeAge = 0.f;
            MW19CrossfadeDur = From ? FadeDur : 0.f;
            MW19State = EMW19SprintState::SprintOut;
            MW19StateTime = FMath::Clamp(StartT, 0.f, OutLen);
            const float Rem = FMath::Max(0.02f, OutLen - MW19StateTime);
            MW19ExitRate = bWeaponActionExit ? FMath::Max(1.f, Rem / 0.16f) : 1.f;
            bMW19SuperSprint = false;
            SuperBlend = 0.f;
        };

        auto BeginSuperOut = [&](UAnimSequence* From, float FromT, float FadeDur)
        {
            MW19FromClip = From;
            MW19FromTime = FromT;
            MW19CrossfadeAge = 0.f;
            MW19CrossfadeDur = From ? FadeDur : 0.f;
            MW19State = EMW19SprintState::SuperOut;
            MW19StateTime = 0.f;
            MW19ExitRate = bWeaponActionExit ? FMath::Max(1.f, SuperOutLen / 0.18f) : 1.f;
            bMW19SuperSprint = true;
            SuperBlend = 1.f;
        };

        switch (MW19State)
        {
        case EMW19SprintState::Inactive:
            MW19CamPhase = StridePhase;
            if (bEntering)
            {
                MW19State = EMW19SprintState::SprintIn;
                MW19StateTime = 0.f;
                MW19LoopTime = 0.f;
                MW19SuperLoopTime = 0.f;
                SustainedSprintSeconds = 0.f;
                SuperBlend = 0.f;
                bMW19SuperSprint = false;
                Progress = 0.01f;
            }
            else
            {
                MW19FromClip = nullptr;
                MW19CrossfadeDur = 0.f;
                Progress = 0.f;
                bMW19SuperSprint = false;
                SuperBlend = 0.f;
                SustainedSprintSeconds = 0.f;
            }
            break;

        case EMW19SprintState::SprintIn:
            MW19CamPhase += Dt * (2.f * PI * 1.48f) * FMath::Clamp(StrideWeight, 0.3f, 1.f);
            if (!bEntering)
            {
                const float InFrac = FMath::Clamp(MW19StateTime / InLen, 0.f, 1.f);
                BeginSprintOut(InClip, MW19StateTime, (1.f - InFrac) * OutLen, 0.09f);
                Progress = FMath::Max(0.01f, InFrac);
                break;
            }
            MW19StateTime += Dt;
            Progress = FMath::Clamp(MW19StateTime / InLen, 0.01f, 1.f);
            if (MW19StateTime >= InLen)
            {
                // sprint_in[-1] matches sprint_loop[0] within 0.03 cm / 0.0 deg: zero-pop handoff!
                MW19State = EMW19SprintState::SprintLoop;
                MW19LoopTime = FMath::Fmod(MW19StateTime - InLen, LoopLen);
                MW19StateTime = 0.f;
                MW19FromClip = nullptr;
                MW19CrossfadeDur = 0.f;
                Progress = 1.f;
            }
            break;

        case EMW19SprintState::SprintLoop:
            if (!bEntering)
            {
                BeginSprintOut(LoopClip, MW19LoopTime, 0.f, 0.08f);
                Progress = 1.f;
                break;
            }
            MW19LoopTime = FMath::Fmod(MW19LoopTime + Dt * SprintLoopRate, LoopLen);
            MW19CamPhase += Dt * SprintLoopRate * (8.f * PI / LoopLen);
            Progress = 1.f;
            if (StrideWeight > 0.35f)
            {
                SustainedSprintSeconds += Dt;
                if (bHasSuperClips && SustainedSprintSeconds >= 0.75f)
                {
                    MW19State = EMW19SprintState::SuperRaise;
                    MW19StateTime = 0.f;
                    // Phase-lock super_sprint_loop entry to current camera stride phase -> ZERO jump!
                    const float Wrapped = FMath::Fmod(FMath::Fmod(MW19CamPhase - SuperLoopPhi0, 2.f * PI) + 2.f * PI, 2.f * PI);
                    MW19SuperLoopTime = (Wrapped / (8.f * PI)) * SuperLoopLen;
                    MW19FromClip = nullptr;
                    MW19CrossfadeDur = 0.f;
                    bMW19SuperSprint = true;
                    SuperBlend = 0.f;
                }
            }
            break;

        case EMW19SprintState::SuperRaise:
            // Reverse the exact in-flight hand-open path when the player lets go mid-lift.
            // Keep the two loop clocks in place so a new press starts from this same pose.
            if (bSaigaLift && !bEntering)
            {
                MW19StateTime=FMath::Max(0.f,MW19StateTime-Dt*(bWeaponActionExit ? 2.6f : 1.48f));
                SuperBlend=MW19StateTime/SuperRaiseDur;
                if (MW19StateTime<=UE_SMALL_NUMBER)
                    BeginSprintOut(LoopClip,MW19LoopTime,0.f,.12f);
                break;
            }
            if (bStagedLift && (!bEntering || Progress < 1.f))
            {
                // Fade the actual two-input pose, never replace it with either
                // loop on the first frame of an interrupted lift. If sprint is
                // immediately resumed, pick up the same pose before advancing.
                const float Fade = bEntering ? .14f : (bWeaponActionExit ? .16f : .26f);
                Progress = FMath::Clamp(Progress + (bEntering ? Dt : -Dt) / Fade, 0.f, 1.f);
                if (!bEntering && Progress <= UE_SMALL_NUMBER) Reset();
                break;
            }
            if (!bEntering)
            {
                if (MW19StateTime < SuperRaiseDur * 0.45f || !SuperOut)
                    BeginSprintOut(LoopClip, MW19LoopTime, 0.f, 0.12f);
                else
                    BeginSuperOut(SuperLoop, MW19SuperLoopTime, 0.12f);
                Progress = 1.f;
                break;
            }
            MW19StateTime += Dt;
            MW19LoopTime = FMath::Fmod(MW19LoopTime + Dt * SprintLoopRate * (bStagedLift ? 1.f : .5f), LoopLen);
            MW19SuperLoopTime = FMath::Fmod(MW19SuperLoopTime + Dt * SuperLoopRate, SuperLoopLen);
            MW19CamPhase += Dt * SuperLoopRate * (8.f * PI / SuperLoopLen);
            SuperBlend = FMath::Clamp(MW19StateTime / SuperRaiseDur, 0.f, 1.f);
            Progress = 1.f;
            if (MW19StateTime >= SuperRaiseDur)
            {
                // Seamless handoff into SuperLoop at exact MW19SuperLoopTime (alpha just reached 1.0!)
                MW19State = EMW19SprintState::SuperLoop;
                MW19StateTime = 0.f;
                SuperBlend = 1.f;
                bMW19SuperSprint = true;
            }
            break;

        case EMW19SprintState::SuperLoop:
            if (!bEntering)
            {
                if (SuperOut)
                    BeginSuperOut(SuperLoop, MW19SuperLoopTime, 0.09f);
                else
                    BeginSprintOut(LoopClip, MW19LoopTime, 0.f, 0.09f);
                Progress = 1.f;
                break;
            }
            MW19SuperLoopTime = FMath::Fmod(MW19SuperLoopTime + Dt * SuperLoopRate, SuperLoopLen);
            MW19CamPhase = (MW19SuperLoopTime / SuperLoopLen) * 8.f * PI + SuperLoopPhi0;
            SuperBlend = 1.f;
            bMW19SuperSprint = true;
            Progress = 1.f;
            break;

        case EMW19SprintState::SprintOut:
            if (bEntering)
            {
                MW19FromClip = OutClip;
                MW19FromTime = MW19StateTime;
                MW19CrossfadeAge = 0.f;
                MW19CrossfadeDur = 0.10f;
                const float RemainingFrac = FMath::Clamp(1.f - MW19StateTime / OutLen, 0.f, 1.f);
                MW19State = EMW19SprintState::SprintIn;
                MW19StateTime = RemainingFrac * InLen;
                SustainedSprintSeconds = 0.f;
                Progress = FMath::Max(0.01f, RemainingFrac);
                break;
            }
            if (bWeaponActionExit)
            {
                const float Rem = FMath::Max(0.02f, OutLen - MW19StateTime);
                MW19ExitRate = FMath::Max(MW19ExitRate, Rem / 0.16f);
            }
            MW19StateTime += Dt * MW19ExitRate;
            Progress = FMath::Clamp(1.f - MW19StateTime / OutLen, 0.f, 1.f);
            if (MW19StateTime >= OutLen)
                Reset();
            break;

        case EMW19SprintState::SuperOut:
            if (bSaigaLift && bEntering && SuperLoop)
            {
                // Recapture the running pose along the same groove, even at partial finger contact.
                MW19StateTime=FMath::Max(0.f,MW19StateTime-Dt*1.55f);
                Progress=FMath::Clamp(1.f-MW19StateTime/SuperOutLen,0.f,1.f);
                if (MW19StateTime<=UE_SMALL_NUMBER)
                {
                    MW19FromClip=SuperOut;
                    MW19FromTime=MW19CrossfadeAge=0.f;
                    MW19CrossfadeDur=.10f;
                    MW19State=EMW19SprintState::SuperLoop;
                    bMW19SuperSprint=true;
                    SuperBlend=1.f;
                }
                break;
            }
            if (bEntering && SuperLoop)
            {
                MW19FromClip = SuperOut;
                MW19FromTime = MW19StateTime;
                MW19CrossfadeAge = 0.f;
                MW19CrossfadeDur = 0.14f;
                MW19State = EMW19SprintState::SprintIn;
                MW19StateTime = 0.f;
                SustainedSprintSeconds = 0.f;
                bMW19SuperSprint = false;
                SuperBlend = 0.f;
                Progress = 0.01f;
                break;
            }
            if (bWeaponActionExit)
            {
                const float Rem = FMath::Max(0.02f, SuperOutLen - MW19StateTime);
                MW19ExitRate = FMath::Max(MW19ExitRate, Rem / 0.18f);
            }
            MW19StateTime += Dt * MW19ExitRate;
            Progress = FMath::Clamp(1.f - MW19StateTime / SuperOutLen, 0.f, 1.f);
            if (MW19StateTime >= SuperOutLen)
                Reset();
            break;
        }
        return;
    }

    // Legacy non-MW19 rifle sprint path (unchanged).
    const float Duration = !bEntering && bWeaponActionExit ? .16f : (bEntering ? Clip(0) : Clip(2))->GetPlayLength();
    Progress = FMath::Clamp(Progress + (bEntering ? 1.f : -1.f) * Dt / FMath::Max(Duration, UE_SMALL_NUMBER), 0.f, 1.f);
}

void UM4TacticalSprintComponent::Apply(UFPSGunplayAnimInstance& Animation) const
{
    if (!OwnsPose()) return;
    if (bMW19DualTier)
    {
        if (MW19State == EMW19SprintState::Inactive) return;

        UAnimSequence* ActiveClip = nullptr;
        float ActiveTime = 0.f;
        float OutAlpha = 1.f;
        const bool bHasSuperClips = SuperSprintClips.Num() == 3
            && SuperSprintClips[0] && SuperSprintClips[1] && SuperSprintClips[2];

        switch (MW19State)
        {
        case EMW19SprintState::SprintIn:
            ActiveClip = Clip(0);
            ActiveTime = FMath::Min(MW19StateTime, ActiveClip->GetPlayLength());
            break;
        case EMW19SprintState::SprintLoop:
            ActiveClip = Clip(1);
            ActiveTime = MW19LoopTime;
            break;
        case EMW19SprintState::SuperRaise:
            if (bHasSuperClips)
            {
                const auto* RifleOwner=Cast<AFPSGAMECharacter>(GetOwner());
                if (CurrentWeapon == ERifleSprintWeapon::ASH12 || CurrentWeapon == ERifleSprintWeapon::M16
                    || (RifleOwner && RifleOwner->IsSaiga12KWeapon()))
                {
                    // Carry -> authored receiver-specific raise -> phase-locked M4/HK416 swing.
                    // The shared middle sample is identical when the two evaluators exchange roles.
                    const float T=MW19StateTime;
                    UAnimSequence* Raise=SuperSprintClips[0].Get();
                    const float At=FMath::Min(Raise->GetPlayLength(), T*ASH12SprintLift::SourceRate);
                    Animation.SprintAlpha=FMath::SmoothStep(0.f,1.f,Progress);
                    if (T < ASH12SprintLift::CarryEnd)
                    {
                        Animation.SprintClip=Clip(1);
                        Animation.SprintTime=MW19LoopTime;
                        Animation.SprintLoopClip=Raise;
                        Animation.SprintLoopTime=At;
                        Animation.SprintLoopAlpha=FMath::SmoothStep(0.f,ASH12SprintLift::CarryEnd,T);
                    }
                    else
                    {
                        Animation.SprintClip=Raise;
                        Animation.SprintTime=At;
                        Animation.SprintLoopClip=SuperSprintClips[1];
                        Animation.SprintLoopTime=MW19SuperLoopTime;
                        Animation.SprintLoopAlpha=FMath::SmoothStep(ASH12SprintLift::LoopStart,ASH12SprintLift::Duration,T);
                    }
                    return;
                }
                // Existing phase-locked crossfade for the other MW19 rifles.
                Animation.SprintClip = Clip(1);
                Animation.SprintTime = MW19LoopTime;
                Animation.SprintAlpha = 1.f;
                Animation.SprintLoopClip = SuperSprintClips[1];
                Animation.SprintLoopTime = MW19SuperLoopTime;
                Animation.SprintLoopAlpha = FMath::SmoothStep(0.f, 1.f, SuperBlend);
                return;
            }
            ActiveClip = Clip(1);
            ActiveTime = MW19LoopTime;
            break;
        case EMW19SprintState::SuperLoop:
            // Pure super_sprint_loop alone: NEVER mixed with sprint_loop when StrideWeight fluctuates!
            ActiveClip = bHasSuperClips ? SuperSprintClips[1].Get() : Clip(1);
            ActiveTime = bHasSuperClips ? MW19SuperLoopTime : MW19LoopTime;
            break;
        case EMW19SprintState::SprintOut:
            ActiveClip = Clip(2);
            ActiveTime = FMath::Min(MW19StateTime, ActiveClip->GetPlayLength());
            OutAlpha = FMath::SmoothStep(0.f, 0.10f, Progress);
            break;
        case EMW19SprintState::SuperOut:
            ActiveClip = bHasSuperClips ? SuperSprintClips[2].Get() : Clip(2);
            ActiveTime = FMath::Min(MW19StateTime, ActiveClip->GetPlayLength());
            OutAlpha = FMath::SmoothStep(0.f, 0.10f, Progress);
            break;
        default:
            return;
        }

        if (!ActiveClip) return;
        if (MW19FromClip && MW19CrossfadeDur > UE_SMALL_NUMBER && MW19CrossfadeAge < MW19CrossfadeDur)
        {
            // Smooth C2 grip-space crossfade from previous locomotion/state clip into ActiveClip.
            Animation.SprintClip = MW19FromClip;
            Animation.SprintTime = FMath::Min(MW19FromTime, MW19FromClip->GetPlayLength());
            Animation.SprintAlpha = OutAlpha;
            Animation.SprintLoopClip = ActiveClip;
            Animation.SprintLoopTime = ActiveTime;
            Animation.SprintLoopAlpha = FMath::SmoothStep(0.f, MW19CrossfadeDur, MW19CrossfadeAge);
        }
        else
        {
            Animation.SprintClip = ActiveClip;
            Animation.SprintTime = ActiveTime;
            Animation.SprintAlpha = OutAlpha;
            Animation.SprintLoopClip = nullptr;
            Animation.SprintLoopAlpha = 0.f;
            Animation.SprintLoopTime = 0.f;
        }
        return;
    }
    // Evaluate one canonical track in both directions. Switching between two
    // separately sampled clips could move the arm when reversing mid-transition.
    Animation.SprintClip = Clip(0);
    Animation.SprintTime = Progress * Animation.SprintClip->GetPlayLength();
    // Start/end at the selected grip, with a short fade to its breathing pose.
    Animation.SprintAlpha = FMath::SmoothStep(0.f, .15f, Progress);
    Animation.SprintLoopClip = Clip(1);
    Animation.SprintLoopTime = Phase * Clip(1)->GetPlayLength();
    // Crossfade once the rifle is mostly raised: mixing a fully upright loop
    // with a low intermediate pose bends the hand away from its rigid grip.
    Animation.SprintLoopAlpha = FMath::SmoothStep(.65f, 1.f, Progress) * StrideWeight;
}
