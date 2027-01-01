#include "RootseerLordMonster.h"
#include "RootseerLordAnimInstance.h"
#include "MonsterCombatComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Materials/MaterialInstanceDynamic.h"

void ARootseerLordMonster::BindRootedPoseLocal()
{
	USkeletalMeshComponent* Body = GetMesh();
	if (!Body || !Body->GetSkeletalMeshAsset() || !AnchoredRootsMID || WaistFinalized.IsValid()) return;
	WaistIndex = Body->GetBoneIndex(TEXT("trunk_mid"));
	if (WaistIndex == INDEX_NONE) return;
	RestWaistCS = Body->GetSkeletalMeshAsset()->GetRefSkeleton().GetBoneAbsoluteTransform(WaistIndex);
	WaistFinalized = Body->RegisterOnBoneTransformsFinalizedDelegate(
		FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateUObject(this, &ARootseerLordMonster::FollowFinalRootedPose));
}

void ARootseerLordMonster::FollowFinalRootedPose()
{
	if (!bUsePoseWaist || !bIsRootedTreeForm || !AnchoredRootsMesh || !AnchoredRootsMID
		|| !AnchoredRootsMesh->IsVisible() || !GetMesh() || WaistIndex == INDEX_NONE) return;
	const URootseerLordAnimInstance* Anim = GetRootseerAnim();
	if (!Anim || Anim->bControlFrozen) return;
	const FTransform& Body = GetMesh()->GetComponentTransform();
	const FTransform& Roots = AnchoredRootsMesh->GetComponentTransform();
	const FTransform Current = GetMesh()->GetBoneTransform(WaistIndex);
	const FQuat RestFrame = Body.GetRotation() * RestWaistCS.GetRotation();
	const FQuat Relative = (Current.GetRotation() * RestFrame.Inverse()).GetNormalized();
	FQuat Swing, Azimuth;
	Relative.ToSwingTwist(Body.GetUnitAxis(EAxis::Z), Swing, Azimuth);

	// Apply the final inclination to the original contact patch. All columns
	// are in world cm per local cm. Root yaw never enters the deformation.
	const FVector LocalPivot = Roots.InverseTransformVector(Body.TransformVector(
		RestWaistCS.GetLocation() - FVector(0,0,56)));
	const auto Delta = [&Roots, &Swing](const FVector& Local)
	{
		const FVector World = Roots.TransformVector(Local);
		return Swing.RotateVector(World) - World;
	};
	const FVector Shift = Current.GetLocation() - Roots.TransformPosition(LocalPivot);
	const FVector Columns[] = {
		Shift - Delta(LocalPivot),
		Delta(FVector::ForwardVector), Delta(FVector::RightVector), Delta(FVector::UpVector)
	};
	static const FName Params[] = {TEXT("WaistBias"), TEXT("WaistX"), TEXT("WaistY"), TEXT("WaistZ")};
	for (int32 I = 0; I < 4; ++I)
	{
		const FVector& V = Columns[I];
		if (LastWaistColumns[I].Equals(V,I == 0 ? .001 : .000005)) continue;
		AnchoredRootsMID->SetVectorParameterValue(Params[I], FLinearColor(V.X, V.Y, V.Z, 0.f));
		LastWaistColumns[I] = V;
	}
	// At the low end of the overlap, skinning has already applied the complete
	// swing. Undo only the part the stationary fan does not receive. The two
	// meshes then sample the same field at the same pre-bend position.
	if (!HangingMID) return;
	const float Engage = FMath::SmoothStep(.01f, .105f, Anim->RootedTreeAlpha);
	const FVector Inverse[] = {
		Engage * Columns[0],
		Engage * (Swing.UnrotateVector(FVector::ForwardVector) - FVector::ForwardVector),
		Engage * (Swing.UnrotateVector(FVector::RightVector) - FVector::RightVector),
		Engage * (Swing.UnrotateVector(FVector::UpVector) - FVector::UpVector),
		Body.GetLocation() - Roots.GetLocation(),
		Roots.GetUnitAxis(EAxis::Z) / FMath::Max(.001, Roots.GetScale3D().Z)
	};
	static const FName HangingParams[] = {TEXT("SeatBias"), TEXT("InverseX"), TEXT("InverseY"),
		TEXT("InverseZ"), TEXT("MeshToFan"), TEXT("HeightAxis")};
	for (int32 I = 0; I < 6; ++I)
	{
		const FVector& V = Inverse[I];
		if (LastHangingColumns[I].Equals(V, .000005)) continue;
		HangingMID->SetVectorParameterValue(HangingParams[I], FLinearColor(V.X, V.Y, V.Z, 0.f));
		LastHangingColumns[I] = V;
	}
}

void ARootseerLordMonster::UpdateRootedReactionLocal(URootseerLordAnimInstance& Anim)
{
	// Reaction state and hit counter already replicate. Keep damage, interruption
	// and control deadlines in the combat component. Only the visual handoff changes.
	if (!Combat || Anim.bControlFrozen) return;
	const bool bStun = Combat->bStunned || Combat->IsToughnessBroken() || StateElapsed > .60f;
	if (PresentedRootHit != Combat->HitReactions)
	{
		PresentedRootHit = Combat->HitReactions;
		if (StateElapsed > .09f && !(bStun && Anim.GetAnimState() == ERootseerLordAnimState::StunLoop))
			Anim.TransitionToState(ERootseerLordAnimState::HitReact, nullptr, .055f);
	}
	if (bStun && Anim.GetAnimState() == ERootseerLordAnimState::HitReact && Anim.PrimaryTime >= .17f)
		Anim.TransitionToState(ERootseerLordAnimState::StunLoop, nullptr, .17f);
}
