#pragma once

#include "CoreMinimal.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/Texture.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"

/**
 * Shared smooth arcane fade-out departure controller for rescued captive Elf NPCs
 * (AVillageElfMage & AVillageElfApprentice).
 *
 * Permanent character materials stay BLEND_Opaque for optimal Early-Z/Lumen cost in the Magic Shop.
 * When a captive begins its 1.85 s departure fade, Start() swaps transient dissolve MIDs derived from
 * M_ElfRescueDissolve (BLEND_Masked + Jimenez IGN dither + violet-gold recall shimmer) preserving each
 * slot's BaseColorTex, falling back seamlessly to per-slot RescueFade MIDs if already masked.
 */
struct FElfRescueFadeController
{
    static constexpr const TCHAR* DissolveMasterPath =
        TEXT("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/M_ElfRescueDissolve.M_ElfRescueDissolve");

    bool bActive = false;
    bool bCompleted = false;
    float Elapsed = 0.f;
    float Duration = 1.85f;
    TArray<TWeakObjectPtr<UMaterialInstanceDynamic>> FadeMIDs;
    TWeakObjectPtr<UPointLightComponent> RecallGlow;

    void ResetMIDs()
    {
        FadeMIDs.Reset();
    }

    void BindFadeMIDs(AActor& Owner, USkeletalMeshComponent* Body, float InitialFade)
    {
        if (!IsValid(Body)) return;
        FadeMIDs.Reset();
        const int32 NumMats = Body->GetNumMaterials();
        if (NumMats <= 0) return;

        UMaterialInterface* DissolveMaster = LoadObject<UMaterialInterface>(nullptr, DissolveMasterPath);
        FadeMIDs.Reserve(NumMats);
        for (int32 Idx = 0; Idx < NumMats; ++Idx)
        {
            UMaterialInterface* OrigMat = Body->GetMaterial(Idx);
            UMaterialInstanceDynamic* MID = nullptr;
            if (DissolveMaster && (!OrigMat || OrigMat->GetBlendMode() == BLEND_Opaque))
            {
                MID = UMaterialInstanceDynamic::Create(DissolveMaster, &Owner);
                if (MID)
                {
                    UTexture* BaseTex = nullptr;
                    if (OrigMat && OrigMat->GetTextureParameterValue(FHashedMaterialParameterInfo(TEXT("BaseColorTex")), BaseTex) && BaseTex)
                    {
                        MID->SetTextureParameterValue(TEXT("BaseColorTex"), BaseTex);
                        MID->SetScalarParameterValue(TEXT("UseBaseTex"), 1.f);
                    }
                    else
                    {
                        MID->SetScalarParameterValue(TEXT("UseBaseTex"), 0.f);
                    }
                    Body->SetMaterial(Idx, MID);
                }
            }
            else
            {
                MID = Body->CreateAndSetMaterialInstanceDynamic(Idx);
            }
            if (MID)
            {
                MID->SetScalarParameterValue(TEXT("RescueFade"), InitialFade);
                FadeMIDs.Add(MID);
            }
        }
    }

    void Start(AActor& Owner, USkeletalMeshComponent* Body, float InDuration = 1.85f)
    {
        if (bActive) return;
        bActive = true;
        bCompleted = false;
        Elapsed = 0.f;
        Duration = FMath::Max(0.4f, InDuration);

        // Immediately prevent re-interaction and pawn blocking while fading out.
        Owner.Tags.Remove(TEXT("WitchHut.Captive"));
        if (UCapsuleComponent* Capsule = Owner.FindComponentByClass<UCapsuleComponent>())
        {
            Capsule->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        }
        Owner.SetActorTickInterval(0.f);
        Owner.SetActorTickEnabled(true);

        if (Owner.GetNetMode() == NM_DedicatedServer || !IsValid(Body)) return;

        BindFadeMIDs(Owner, Body, 0.f);

        // Subtle lavender-gold arcane recall shimmer light (no shadows, zero lasting footprint).
        if (USceneComponent* Root = Owner.GetRootComponent())
        {
            auto* Light = NewObject<UPointLightComponent>(&Owner, TEXT("RescueRecallGlow"));
            if (Light)
            {
                Light->SetupAttachment(Root);
                Light->SetRelativeLocation(FVector(0.0, 0.0, 102.0));
                Light->SetMobility(EComponentMobility::Movable);
                Light->SetIntensityUnits(ELightUnits::Lumens);
                Light->SetIntensity(0.f);
                Light->SetLightColor(FLinearColor(0.62f, 0.42f, 1.0f, 1.0f));
                Light->SetAttenuationRadius(380.f);
                Light->SetCastShadows(false);
                Light->bUseInverseSquaredFalloff = false;
                Light->LightFalloffExponent = 2.0f;
                Light->VolumetricScatteringIntensity = 0.f;
                Light->RegisterComponent();
                RecallGlow = Light;
            }
        }
    }

    void Tick(AActor& Owner, USkeletalMeshComponent* Body, float DeltaTime)
    {
        if (!bActive || bCompleted) return;
        Elapsed += FMath::Max(0.f, DeltaTime);
        const float RawT = FMath::Clamp(Elapsed / Duration, 0.f, 1.f);
        const float Alpha = FMath::SmoothStep(0.f, 1.f, RawT);

        if (Owner.GetNetMode() != NM_DedicatedServer && IsValid(Body))
        {
            // Ensure MIDs exist even if skeletal mesh finished async-loading after fade began.
            if (FadeMIDs.IsEmpty() && Body->GetNumMaterials() > 0)
            {
                BindFadeMIDs(Owner, Body, Alpha);
            }
            for (const TWeakObjectPtr<UMaterialInstanceDynamic>& WeakMID : FadeMIDs)
            {
                if (UMaterialInstanceDynamic* MID = WeakMID.Get())
                {
                    MID->SetScalarParameterValue(TEXT("RescueFade"), Alpha);
                }
            }
            if (Alpha >= 0.55f && Body->CastShadow)
            {
                Body->SetCastShadow(false);
            }
            if (UPointLightComponent* Light = RecallGlow.Get())
            {
                const float Pulse = FMath::Sin(Alpha * PI);
                Light->SetIntensity(28.f * Pulse * Pulse);
            }
            if (RawT >= 1.f)
            {
                Body->SetVisibility(false, true);
                if (UPointLightComponent* Light = RecallGlow.Get())
                {
                    Light->SetVisibility(false);
                }
            }
        }

        if (RawT >= 1.f)
        {
            bCompleted = true;
            Owner.SetActorTickEnabled(false);
        }
    }
};
