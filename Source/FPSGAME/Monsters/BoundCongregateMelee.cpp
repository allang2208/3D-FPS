#include "BoundCongregate.h"
#include "MonsterComboContact.h"
#include "MonsterMeleeFootwork.h"
#include "MonsterTargeting.h"
#include "BoundCongregateMeleeTiming.h"
#include "FPSCombatHealthComponent.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/IceWallCombat.h"
#include "../Skills/FPSIceWall.h"
#include "../Weapons/FPSImpactFXSubsystem.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimInstanceProxy.h"
#include "AnimationRuntime.h"
#include "Engine/SkeletalMesh.h"
#include "Misc/MemStack.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "Engine/OverlapResult.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"

bool ABoundCongregate::CanBite(APawn* Victim) const
{
    if(!BiteClip||!IsValid(Victim)||Clock()<NextBite)return false;
    const FVector D=Victim->GetActorLocation()-GetActorLocation();
    return D.Size2D()<=BiteTriggerRange&&FMath::Abs(D.Z)<180.f&&
        FMath::Abs(FMath::FindDeltaAngleDegrees(GetActorRotation().Yaw,D.Rotation().Yaw))<=35.f&&
        (HasSight(Victim)||IceWallCombat::BlockingWall(this,Victim,BiteTriggerRange));
}

bool ABoundCongregate::CanFlurry(APawn* Victim) const
{
    if(!FlurryClip||!IsValid(Victim)||Clock()<NextFlurry)return false;
    const FVector D=Victim->GetActorLocation()-GetActorLocation();
    return D.Size2D()<=FlurryRange&&FMath::Abs(D.Z)<170.f&&
        FMath::Abs(FMath::FindDeltaAngleDegrees(GetActorRotation().Yaw,D.Rotation().Yaw))<=45.f&&
        (HasSight(Victim)||IceWallCombat::BlockingWall(this,Victim,FlurryRange));
}

void ABoundCongregate::TickMelee(float Dt)
{
    using namespace BoundCongregateMeleeTiming;
    const float T=float(StateElapsed());
    const bool Flurry=NetState.State==EBoundCongregateState::Flurry;
    Sample(T);
    if(Flurry)
        while(NextFlurrySound<HitCount&&T>=Contacts[NextFlurrySound])
        {
            const int32 Beat=NextFlurrySound++;
            // Clients replay the same ground contact for local pooled effects;
            // authority settles damage through NextFlurryHit below.
            if(!HasAuthority()&&T-Contacts[Beat]<.2f)FlurryContact(Beat,T);
            if(GetNetMode()!=NM_DedicatedServer&&FlurrySound&&T-Contacts[Beat]<.2f)
            {ActionVoice->SetSound(FlurrySound);ActionVoice->SetVolumeMultiplier(Beat==HitCount-1?1.f:.65f);ActionVoice->Play();}
        }
    if(!HasAuthority())return;
    APawn* Victim=Target.Get();
    const auto* VictimHealth=Victim?Victim->FindComponentByClass<UFPSCombatHealthComponent>():nullptr;
    if(!IsValid(Victim)||(VictimHealth&&VictimHealth->IsDead()))
    {bContactConsumed=true;NextAttack=Clock()+.35f;SetState(EBoundCongregateState::Idle);return;}
    // Aim only while visibly loading; the committed strokes can be sidestepped.
    const float TurnUntil=Flurry?TurnEnd:BiteWindupEnd;
    if(T<TurnUntil)
        AttackYaw=FMath::FixedTurn(AttackYaw,(Victim->GetActorLocation()-GetActorLocation()).Rotation().Yaw,110.f*Dt);
    SetActorRotation(FRotator(0,AttackYaw,0));
    if(!Flurry&&!bContactConsumed&&T-Dt<BiteWindupEnd&&HasSight(Victim))
        MonsterMeleeSpacing::WindupStep(this,Victim,T-Dt,T,BiteWindupEnd,BiteTriggerRange-25.f,28.f);
    if(Flurry)
    {
        if(NextFlurryHit<HitCount)
        {
            // The last two palms share one impact. Recover separation lost
            // between the alternating hits without dragging planted hands.
            const bool Closing=NextFlurryHit==HitCount-1;
            const float Open=NextFlurryHit?Contacts[NextFlurryHit-1]+.02f:0.f;
            const float Plant=Contacts[NextFlurryHit]-Open-(Closing?.035f:.022f);
            MonsterMeleeSpacing::WindupStep(this,Victim,T-Dt-Open,T-Open,Plant,
                FMath::Min(FlurryRange-35.f,BiteTriggerRange-60.f),Closing?85.f:32.f,0.f,18.f);
        }
        while(NextFlurryHit<HitCount&&T>=Contacts[NextFlurryHit])
        {
            const int32 Beat=NextFlurryHit++;
            // Do not dump several old hits on the player after a long hitch.
            if(T-Contacts[Beat]>.2f)continue;
            FlurryContact(Beat,T);
            // A player parry/death callback may synchronously cancel the attack.
            if(NetState.State!=EBoundCongregateState::Flurry)return;
        }
    }
    else if(!bContactConsumed&&T>=BiteContactSeconds-.02f)
    {
        // V28 closes at .56 s, holds full extension until .65 s, then tears
        // back. Follow that short closing/hold interval instead of spending
        // the entire bite on one range query at .56 s.
        const float Close=BiteContactSeconds+.09f;
        if(T<=Close||(T-Dt<=Close&&T-Close<=.2f))
        {
            Sample(FMath::Min(T,Close));GetMesh()->TickAnimation(0,false);GetMesh()->RefreshBoneTransforms();Contact();
            if(NetState.State!=EBoundCongregateState::Bite)return;
            Sample(T);
        }
        if(T>=Close)bContactConsumed=true;
    }
    const UAnimSequence* Clip=Flurry?FlurryClip.Get():BiteClip.Get();
    if(T>=(Clip?Clip->GetPlayLength():Flurry?Duration:BiteDuration))
    {NextAttack=Clock()+.22f;SetState(EBoundCongregateState::Idle);}
}

void ABoundCongregate::FlurryContact(int32 Beat,float /*PlaybackTime*/)
{
    using namespace BoundCongregateMeleeTiming;
    const bool Finisher=Beat==HitCount-1;
    const float Damage=Finisher?FlurryFinisherDamage:FlurryDamage;
    const float Radius=FMath::Max(1.f,FlurryPalmRadius)+(Finisher?FinisherRadiusBonus:0.f);
    const FName Bones[]={TEXT("leg_L1_foot"),TEXT("leg_R1_foot"),TEXT("leg_L2_foot"),TEXT("leg_R2_foot")};
    // Evaluate against the live mesh's reference pose. Per-track extraction
    // omits the mesh's scale on unkeyed ancestors, and URO may leave rendered
    // sockets on a raised-palm frame. Neither is a valid gameplay sample.
    USkeletalMesh* MeshAsset=GetMesh()->GetSkeletalMeshAsset();
    if(!FlurryClip || !MeshAsset || !FlurryClip->GetSkeleton())return;
    const auto& Ref=MeshAsset->GetRefSkeleton();
    TArray<FBoneIndexType> Required;
    auto IncludeChain=[&](FName Bone)
    {
        const int32 Index=Ref.FindBoneIndex(Bone);
        for(int32 I=Index;I!=INDEX_NONE;I=Ref.GetParentIndex(I))
            Required.AddUnique(FBoneIndexType(I));
        return Index;
    };
    const int32 MawIndex=IncludeChain(TEXT("maw"));
    if(MawIndex==INDEX_NONE)return;
    int32 PalmIndices[4]={};
    for(int32 Limb=0;Limb<4;++Limb)
    {
        if(!(LimbMasks[Beat]&(1u<<Limb)))continue;
        PalmIndices[Limb]=IncludeChain(Bones[Limb]);
        if(PalmIndices[Limb]==INDEX_NONE)return;
    }
    Required.Sort();
    FVector Palms[4],Body;
    {
        FMemMark Mark(FMemStack::Get());
        FBoneContainer Container(Required,UE::Anim::FCurveFilterSettings(UE::Anim::ECurveFilterMode::DisallowAll),*MeshAsset);
        FCompactPose Pose;
        Pose.SetBoneContainer(&Container);
        Pose.ResetToRefPose();
        FBlendedCurve Curve;
        Curve.InitFrom(Container);
        UE::Anim::FStackAttributeContainer Attributes;
        FAnimationPoseData Data(Pose,Curve,Attributes);
        FlurryClip->GetAnimationPose(Data,FAnimExtractContext(double(Contacts[Beat]),false));
        FCSPose<FCompactPose> ComponentPose;
        ComponentPose.InitPose(Pose);
        auto Point=[&](int32 MeshIndex)
        {
            const auto Bone=Container.MakeCompactPoseIndex(FMeshPoseBoneIndex(MeshIndex));
            return GetMesh()->GetComponentTransform().TransformPosition(ComponentPose.GetComponentSpaceTransform(Bone).GetLocation());
        };
        Body=Point(MawIndex);
        for(int32 Limb=0;Limb<4;++Limb)
            if(LimbMasks[Beat]&(1u<<Limb))
                Palms[Limb]=Point(PalmIndices[Limb])+GetActorForwardVector()*10.f;
    }
    FCollisionQueryParams Q(SCENE_QUERY_STAT(CongregateGroundSlap),false,this);
    FCollisionObjectQueryParams FloorObjects;FloorObjects.AddObjectTypesToQuery(ECC_WorldStatic);FloorObjects.AddObjectTypesToQuery(ECC_WorldDynamic);
    // The union of two final palm circles remains one damage beat per player.
    TSet<APawn*> Damaged;
    TSet<AFPSIceWall*> DamagedWalls;
    auto StrikeCover=[&](const FHitResult& Block)
    {
        if(!HasAuthority())return;
        if(auto* Wall=Cast<AFPSIceWall>(Block.GetActor());Wall&&Wall->IsSolid()&&!DamagedWalls.Contains(Wall))
        {
            DamagedWalls.Add(Wall);
            UGameplayStatics::ApplyPointDamage(Wall,Damage,GetActorForwardVector(),Block,GetController(),this,UEnemyMeleeDamage::StaticClass());
        }
    };
    UCameraComponent* Camera=nullptr;
    UFPSImpactFXSubsystem* FX=nullptr;
    if(GetNetMode()!=NM_DedicatedServer)
    {
        FX=GetWorld()->GetSubsystem<UFPSImpactFXSubsystem>();
        if(const APawn* Viewer=UGameplayStatics::GetPlayerPawn(this,0))Camera=Viewer->FindComponentByClass<UCameraComponent>();
    }
    for(int32 Limb=0;Limb<4;++Limb)
    {
        if(!(LimbMasks[Beat]&(1u<<Limb)))continue;
        FHitResult Ground;
        // Only an actual nearby walkable surface can produce a ground slam.
        const bool FloorHit=GetWorld()->LineTraceSingleByObjectType(Ground,Palms[Limb]+FVector(0,0,20),Palms[Limb]-FVector(0,0,70),FloorObjects,Q);
#if WITH_EDITOR
        if(IsRunningCommandlet() && FParse::Param(FCommandLine::Get(),TEXT("LiveMelee")) && Target.IsValid())
        {
            UE_LOG(LogTemp,Display,TEXT("PALM_CONTACT beat=%d limb=%d local=%s floor=%s body=%s radius=%.1f range=%.1f dist=%.1f"),
                Beat,Limb,*(Palms[Limb]-GetNavAgentLocation()).ToString(),*GetNameSafe(Ground.GetActor()),*(Body-GetNavAgentLocation()).ToString(),
                Radius,FVector::Dist2D(Target->GetActorLocation(),GetActorLocation()),FVector::Dist2D(Target->GetActorLocation(),Palms[Limb]));
        }
#endif
        if(!FloorHit||
            !GetCharacterMovement()->IsWalkable(Ground)||!Ground.GetComponent()||
            Ground.GetComponent()->GetCollisionResponseToChannel(ECC_Pawn)!=ECR_Block)continue;
        const FVector Origin=Ground.ImpactPoint;
        FHitResult Cover;
        if(GetWorld()->LineTraceSingleByObjectType(Cover,Body,Origin+FVector(0,0,12),FloorObjects,Q))
        {StrikeCover(Cover);continue;}
        if(FX)FX->SpawnPounceLanding(Ground,GetActorForwardVector(),Radius,360.f,Camera,this,false);
        if(!HasAuthority())continue;
        TArray<FOverlapResult> Overlaps;
        GetWorld()->OverlapMultiByObjectType(Overlaps,Origin+FVector(0,0,GroundDamageHeight*.5f),FQuat::Identity,
            FCollisionObjectQueryParams(ECC_Pawn),FCollisionShape::MakeBox(FVector(Radius,Radius,GroundDamageHeight*.5f+20.f)),Q);
        for(const auto& Overlap:Overlaps)
        {
            auto* Victim=Cast<APawn>(MonsterTargeting::DamageRecipient(Overlap.GetActor()));
            if(!IsValid(Victim)||!MonsterTargeting::IsOpponentPawn(Victim)||Damaged.Contains(Victim))continue;
            const auto* VictimHealth=Victim->FindComponentByClass<UFPSCombatHealthComponent>();
            if(VictimHealth&&VictimHealth->IsDead())continue;
            const auto* ContactPawn=MonsterTargeting::ContactBody(Victim);
            float R=0,H=0;ContactPawn->GetSimpleCollisionCylinder(R,H);
            const FVector Center=ContactPawn->GetActorLocation();
            const float FeetZ=Center.Z-H;
            if(FVector::DistSquared2D(Origin,Center)>FMath::Square(Radius+R)||
                FeetZ-Origin.Z>GroundDamageHeight||FeetZ-Origin.Z< -25.f)continue;
            FCollisionQueryParams Sight=Q;Sight.AddIgnoredActor(Victim);Sight.AddIgnoredActor(ContactPawn);
            const FVector Contact(Center.X,Center.Y,FeetZ+FMath::Min(H,45.f));
            FHitResult Block;
            if(GetWorld()->LineTraceSingleByChannel(Block,Origin+FVector(0,0,15),Contact,ECC_Visibility,Sight))
            {StrikeCover(Block);continue;}
            const FVector Direction=(Contact-Origin).GetSafeNormal();
            FHitResult Hit;Hit.Location=Hit.ImpactPoint=Contact-Direction*R;Hit.ImpactNormal=-Direction;
            Damaged.Add(Victim);
            UGameplayStatics::ApplyPointDamage(Victim,Damage,Direction,Hit,GetController(),this,
                Finisher?UEnemyMeleeDamage::StaticClass():UMonsterComboContact::StaticClass());
            if(NetState.State!=EBoundCongregateState::Flurry)return;
        }
    }
}
