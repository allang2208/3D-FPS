#include "BelltailSerpentLord.h"
#include "BelltailDrum.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace BelltailDrum
{
	constexpr TCHAR RingPath[] = TEXT("/Game/Monsters/BelltailSerpent/TailDrum/SM_Belltail_DrumRing.SM_Belltail_DrumRing");
	constexpr TCHAR SoundPath[] = TEXT("/Game/Monsters/ChainWatcher/Audio/SW_ChainWatcher_GroundSlam_Impact.SW_ChainWatcher_GroundSlam_Impact");

	void DrawRing(UStaticMeshComponent* Ring, UMaterialInstanceDynamic* Material, const FVector& At,
		float Radius, float Height, float Time, float Opacity, int32 Chain, bool bCue)
	{
		if (!Material || Opacity <= .001f || Radius <= 0.f)
		{
			if (Ring->IsVisible()) Ring->SetVisibility(false);
			return;
		}
		static const FName Pulse(TEXT("Pulse"));
		Material->SetVectorParameterValue(Pulse, FLinearColor(Time, Opacity, float(Chain), bCue ? 1.f : 0.f));
		Ring->SetWorldTransform(FTransform(FQuat::Identity, At, FVector(Radius*.01, Radius*.01, Height)));
		if (!Ring->IsVisible()) Ring->SetVisibility(true);
	}
}

void ABelltailSerpentLord::GatherDrumPaths(TArray<FSoftObjectPath>& Out)
{
	Out.AddUnique(FSoftObjectPath(BelltailDrum::RingPath));
	Out.AddUnique(FSoftObjectPath(BelltailDrum::SoundPath));
}

void ABelltailSerpentLord::PrepareDrum()
{
	auto* Surface = Cast<UStaticMesh>(FSoftObjectPath(BelltailDrum::RingPath).ResolveObject());
	if (!Surface || !Surface->GetMaterial(0)) return;
	auto MakeRing = [this, Surface](FName Name)
	{
		auto* Ring = NewObject<UStaticMeshComponent>(this, Name, RF_Transient);
		Ring->SetupAttachment(GetRootComponent());
		Ring->SetAbsolute(true, true, true);
		Ring->SetStaticMesh(Surface);
		Ring->SetGenerateOverlapEvents(false);
		Ring->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Ring->SetCanEverAffectNavigation(false);
		Ring->SetCastShadow(false);
		Ring->SetReceivesDecals(false);
		Ring->SetVisibleInRayTracing(false);
		Ring->bAffectDistanceFieldLighting = false;
		Ring->SetVisibility(false);
		Ring->SetCullDistance(6200.f);
		Ring->RegisterComponent();
		return Ring;
	};
	DrumFront = MakeRing(TEXT("DrumFront"));
	DrumCue = MakeRing(TEXT("DrumBellCue"));
	DrumFrontMaterial = DrumFront->CreateDynamicMaterialInstance(0);
	DrumCueMaterial = DrumCue->CreateDynamicMaterialInstance(0);
	DrumSound = Cast<USoundBase>(FSoftObjectPath(BelltailDrum::SoundPath).ResolveObject());
	if (DrumSound)
	{
		DrumAttenuation = NewObject<USoundAttenuation>(this);
		auto& Att = DrumAttenuation->Attenuation;
		Att.bAttenuate = Att.bSpatialize = true;
		Att.AttenuationShapeExtents = FVector(480,0,0);
		Att.FalloffDistance = 2400.f;
	}
}

void ABelltailSerpentLord::PresentDrum()
{
	using namespace BelltailDrum;
	const double Now = Clock();
	const double Frame = (Now - Motion.Start) * 60.;
	const int32 Index = WindowIndex(Frame);
	const float BreakAge = float(Now - Drum.BrokenAt);
	const bool bBreak = Drum.BrokenAt >= 0. && BreakAge >= 0.f && BreakAge < .62f &&
		Motion.Move == EMove::Stun_WeakpointOpen;
	if (IsMonsterDead() || (!bBreak && (Motion.Move != EMove::TailDrum || Drum.Serial != Motion.Serial ||
		Index < 0 || Index >= Count || Frame >= Duration * 60.)))
	{
		if (DrumFront->IsVisible()) DrumFront->SetVisibility(false);
		if (DrumCue->IsVisible()) DrumCue->SetVisibility(false);
		return;
	}

	const float Phase = bBreak ? 0.f : float(Frame - Contact(Index));
	const float Time = Phase / 60.f;
	const int32 Chain = bBreak ? 3 : Streak(Drum.CounterMask, Index);
	const FVector Ground = FVector(Drum.Origin) + FVector(0,0,3);
	// One transient per contact, including the third counter if the pose
	// switched directly to stun. Never replay old beats on a late join.
	if (DrumSound && (bBreak ? BreakAge < .13f : Time >= 0.f && Time < .13f))
	{
		if (DrumSoundSerial != Drum.Serial)
		{
			DrumSoundSerial = Drum.Serial;
			LastSoundBeat = INDEX_NONE;
		}
		const int32 Impact = bBreak ? FMath::FloorLog2(uint32(Drum.CounterMask)) : Index;
		if (Impact > LastSoundBeat)
		{
			LastSoundBeat = Impact;
			UGameplayStatics::PlaySoundAtLocation(this, DrumSound, Ground, Chain ? .48f : .79f,
				Impact % 2 ? .986f : 1.012f, 0.f, DrumAttenuation);
		}
	}
	if (Chain)
	{
		// Reverse the ring at the hammer; the only outward echo is at the bell.
		const float Age = bBreak ? BreakAge : FMath::Max(0.f, Time);
		const float Fade = 1.f - FMath::SmoothStep(.08f, bBreak ? .62f : .49f, Age);
		DrawRing(DrumFront, DrumFrontMaterial, Ground, (90.f+Chain*23.f)*Fade, .65f+Chain*.26f, Age, Fade, Chain, false);
		DrawRing(DrumCue, DrumCueMaterial, Drum.BellCenter, 135.f+Age*(215.f+Chain*123.f), .8f,
			Age, Fade, Chain, true);
		return;
	}

	// The luminous band on the bronze is visible for exactly the playable window.
	const bool bWindow = Phase < HalfWindow;
	const float Ease = FMath::SmoothStep(-float(HalfWindow), 0.f, Phase);
	DrawRing(DrumCue, DrumCueMaterial, Drum.BellCenter, 148.f-26.f*Ease, .66f, Time,
		Drum.bHasBell && bWindow ? .72f + .28f*Ease : 0.f, 0, true);
	float Radius = WaveRadius(Phase);
	float Height = 1.f, Alpha = 1.f;
	if (Phase < 0.f)
	{
		Radius = 138.f - 92.f*Ease;
		Height = .29f;
		Alpha = .34f+.42f*Ease;
	}
	else if (bWindow)
	{
		const float T = Phase / HalfWindow;
		Radius = FMath::Lerp(46.f, SeedRadius, T);
		Height = 1.f + .45f*(1.f-T);
	}
	else if (Phase >= HalfWindow + Travel) Alpha = 0.f;
	DrawRing(DrumFront, DrumFrontMaterial, Ground, Radius, Height, Time, Alpha, 0, bWindow);
}
