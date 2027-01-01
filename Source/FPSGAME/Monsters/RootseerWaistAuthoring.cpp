#include "RootseerLordMonster.h"

#if WITH_EDITOR
#include "RootseerLordAnimInstance.h"
#include "MonsterCombatComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/Base64.h"
#include "Misc/FileHelper.h"
#include "Rendering/SkeletalMeshModel.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "Serialization/BufferArchive.h"
#include "StaticMeshResources.h"

// Reference-space vertex data for a read-only replay of the saved assets.
// No changes to the original mesh, CPU access flags, maps or animation packages.
bool ARootseerLordMonster::ExportWaistGeometry(const FString& OutputDirectory)
{
	const auto* Skin = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Monsters/RootseerLord/Meshes/SK_RootseerLord.SK_RootseerLord"));
	const auto* Fan = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Monsters/RootseerLord/Meshes/SM_RootseerLord_AnchoredRoots.SM_RootseerLord_AnchoredRoots"));
	if (!Skin || !Fan || !Skin->GetImportedModel() || !Fan->GetRenderData()) return false;
	const auto& LODs = Skin->GetImportedModel()->LODModels;
	for (int32 L = 0; L < LODs.Num(); ++L)
	{
		const auto& LOD = LODs[L];
		FBufferArchive Bytes;
		int32 NV = LOD.NumVertices, NI = LOD.IndexBuffer.Num(), Count = 0, Influences = 0;
		for (const auto& S : LOD.Sections) Influences = FMath::Max(Influences,S.MaxBoneInfluences);
		if (Influences < 1 || Influences > 12) return false;
		Bytes << NV << NI << Influences;
		TArray<float> Vertices;
		const int32 Stride = 3 + Influences * 2;
		Vertices.SetNumZeroed(NV * Stride);
		for (const auto& S : LOD.Sections)
		{
			for (int32 VIndex = 0; VIndex < S.SoftVertices.Num(); ++VIndex)
			{
				const auto& V = S.SoftVertices[VIndex];
				float* Row = &Vertices[(S.BaseVertexIndex+VIndex)*Stride];
				Row[0]=V.Position.X; Row[1]=V.Position.Y; Row[2]=V.Position.Z;
				int32 N = 0;
				for (int32 I = 0; I < S.MaxBoneInfluences; ++I)
				{
					if (!V.InfluenceWeights[I]) continue;
					Row[3+N] = float(S.BoneMap[V.InfluenceBones[I]]);
					Row[3+Influences+N++] = float(V.InfluenceWeights[I]);
				}
				++Count;
			}
		}
		if (Count != NV) return false;
		Bytes.Serialize(Vertices.GetData(),Vertices.Num()*sizeof(float));
		for (uint32 Index : LOD.IndexBuffer) Bytes << Index;
		if (!FFileHelper::SaveArrayToFile(Bytes, *(OutputDirectory / FString::Printf(TEXT("body%d.bin"),L)))) return false;
	}
	const auto& Levels = Fan->GetRenderData()->LODResources;
	for (int32 L = 0; L < Levels.Num(); ++L)
	{
		const auto& LOD = Levels[L];
		const auto& VB = LOD.VertexBuffers;
		if (!VB.PositionVertexBuffer.GetVertexData() || VB.StaticMeshVertexBuffer.GetNumTexCoords()<2) return false;
		FBufferArchive Bytes;
		int32 NV = VB.PositionVertexBuffer.GetNumVertices(), NI = LOD.IndexBuffer.GetNumIndices();
		Bytes << NV << NI;
		for (int32 I=0; I<NV; ++I)
		{
			const auto P = VB.PositionVertexBuffer.VertexPosition(I);
			const auto N = VB.StaticMeshVertexBuffer.VertexTangentZ(I);
			const auto UV = VB.StaticMeshVertexBuffer.GetVertexUV(I,0);
			const auto Grow = VB.StaticMeshVertexBuffer.GetVertexUV(I,1);
			float Row[] = {P.X,P.Y,P.Z,N.X,N.Y,N.Z,UV.X,UV.Y,Grow.X,Grow.Y};
			Bytes.Serialize(Row,sizeof(Row));
		}
		for (int32 I=0; I<NI; ++I)
		{
			uint32 Index = LOD.IndexBuffer.GetIndex(I);
			Bytes << Index;
		}
		if (!FFileHelper::SaveArrayToFile(Bytes, *(OutputDirectory / FString::Printf(TEXT("roots%d.bin"),L)))) return false;
	}
	return true;
}

FString ARootseerLordMonster::SampleWaistMotion(FName Motion, float AtSeconds, float TargetYaw, float Dt, bool bReference)
{
	if (!GetWorld() || GetWorld()->IsGameWorld() || !GetMesh()) return {};
	EnsureAssetsLoaded();
	InitAnchoredRootsVisualsLocal();
	auto* Anim = GetRootseerAnim();
	if (!Anim || !AnchoredRootsMID || !AnchoredRootsMesh || (!bReference && !bUsePoseWaist)) return {};
	Anim->bReferenceRootMotion = bReference;
	if (bReference && bUsePoseWaist)
	{
		auto* Original = LoadObject<UMaterialInterface>(nullptr,
			TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_RootWood.M_RootseerLord_RootWood"));
		if (!Original) return {};
		AnchoredRootsMID = AnchoredRootsMesh->CreateDynamicMaterialInstance(0, Original);
		bUsePoseWaist = false;
	}
	const bool Planting = Motion == TEXT("Plant");
	const bool Dying = Motion == TEXT("Death");
	const bool Stun = Motion == TEXT("Stun");
	const bool Stagger = Motion == TEXT("Hit") || Stun;
	const bool Beam = Motion == TEXT("Laser");
	const bool Spore = Motion == TEXT("Spore");
	const bool Summon = Motion == TEXT("Summon");
	const bool Entangle = Motion == TEXT("Entangle");
	const float T = FMath::Max(0.f, AtSeconds);
	const double Now = GetServerClockSeconds();
	bIsRootedTreeForm = true;
	bRootedBurstPlayedLocal = true;
	bDeadRootedVisualsSettled = false;
	RootedStartServerTime = Now - (Planting ? T : FMath::Max(3.f,Anim->RootedTreeClock+Dt));
	RootedBaseYaw = float(GetActorRotation().Yaw);
	RootedUpperAimYaw = FMath::UnwindDegrees(RootedBaseYaw+TargetYaw);
	if (Combat) Combat->bStunned = Stun;
	const auto Next = Dying ? ERootseerLordState::Dead : Planting ? ERootseerLordState::Rooting
		: Stagger ? ERootseerLordState::Stagger : (Beam||Spore||Summon||Entangle)
		? ERootseerLordState::Attack : ERootseerLordState::Idle;
	if (State != Next || T < .0001f)
	{
		State = Next;
		if (Dying) Anim->TransitionToState(ERootseerLordAnimState::Death,nullptr,.08f);
		else if (bReference && Stagger)
			Anim->TransitionToState(Stun ? ERootseerLordAnimState::StunLoop : ERootseerLordAnimState::HitReact,nullptr,.1f);
		else ApplyStatePresentation(true);
	}
	StateElapsed = T;
	RootEntangleCastState.bActive = Entangle;
	RootEntangleCastState.StartServerTime = Now - T;
	UpdateRootedTreePresentationLocal(Dt);
	const float FireT = T - LaserChargeDuration;
	const float RecoverT = FireT - GetEffectiveLaserFireDuration();
	const bool Firing = Beam && FireT >= 0 && RecoverT < 0;
	Anim->SetLaserShakeState(Beam && FireT < 0 ? T/LaserChargeDuration : 0.f,
		Firing ? 1.f : Beam && RecoverT >= 0 ? .45f * FMath::Clamp(1.f-RecoverT/LaserRecoverDuration,0.f,1.f) : 0.f,
		Firing ? FMath::Square(1.f-FMath::Frac(FireT/LaserTickInterval)) : 0.f,T);
	const float After = T - SporeCastWindup;
	const float Shake = After < 0 ? FMath::SmoothStep(0.f,.22f,T)
		: .72f*FMath::Pow(1.f-FMath::Clamp(After/SporeCastRecover,0.f,1.f),1.8f);
	const float Burst = After < 0 ? .45f*FMath::Square(FMath::Clamp(1.f+After/(SporeCastWindup*.28f),0.f,1.f))
		: FMath::Pow(1.f-FMath::Clamp(After/.34f,0.f,1.f),1.6f);
	Anim->SetSporeShakeState(Spore?Shake:0.f, Spore?Burst:0.f,T);
	Anim->SetSummonCastState(Summon ? FMath::SmoothStep(0.f,.28f,T) *
		FMath::SmoothStep(0.f,.24f,SummonEyesCastDuration-T) : 0.f,T);
	GetMesh()->TickAnimation(Dt,false);
	GetMesh()->RefreshBoneTransforms();
	const auto& Inverses = GetMesh()->GetSkeletalMeshAsset()->GetRefBasesInvMatrix();
	if (Inverses.IsEmpty()) return {};
	FBufferArchive Bytes;
	for (int32 I = 0; I < Inverses.Num(); ++I)
	{
		FMatrix44f Skin = Inverses[I] * FMatrix44f(GetMesh()->GetBoneTransform(I).ToMatrixWithScale());
		Bytes.Serialize(&Skin,sizeof(Skin));
	}
	return FBase64::Encode(Bytes.GetData(),Bytes.Num());
}
#endif
