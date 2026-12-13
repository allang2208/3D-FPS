#include "SpellbookComponent.h"
#include "SpellbookAuthoredGrip.h"
#include "SpellbookCarryTuning.h"
#include "SpellbookAuthoredStrike.h"
#include "SpellbookQuickCombatMotion.h"
#include "SpellbookFocusMotion.h"
#include "SpellbookBookOrientation.h"
#include "../../Skills/FPSQuickCombatComponent.h"
#include "../Staff/StaffWeaponComponent.h"
#include "../Shield/OffhandShieldComponent.h"
#include "../Staff/StaffCatalog.h"
#include "../../FPSGAMECharacter.h"
#include "../../FPSGAMEPlayerController.h"
#include "../../UI/ColdSteelStatusModel.h"
#include "../../Movement/FPSFootstepAudioComponent.h"
#include "../../Movement/FPSDoorPushComponent.h"
#include "../../Movement/PlayerKnockdownComponent.h"
#include "../../Monsters/FPSCombatHealthComponent.h"
#include "../../Items/FPSPotionUseComponent.h"
#include "../../Skills/FPSFireballComponent.h"
#include "../../Characters/FPSPlayerBodyComponent.h"
#include "../../Characters/FPSModularOutfitComponent.h"
#include "Camera/CameraComponent.h"
#include "Animation/AnimSequence.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Rendering/SkeletalMeshRenderData.h"

namespace
{
const FSoftObjectPath ArmsPath(TEXT("/Game/Characters/ModularOutfit20260924/BarePalmV7/M4/SK_M4_BareArmsV7.SK_M4_BareArmsV7"));
const FSoftObjectPath BookPath(TEXT("/Game/Weapons/SpellbookEvildeer20261009/Meshes/SM_Spellbook_Alchemy_Closed.SM_Spellbook_Alchemy_Closed"));
const FSoftObjectPath FocusBookPath(TEXT("/Game/Weapons/SpellbookEvildeer20261009/PagesV1/Meshes/SK_Spellbook_Alchemy_16Pages.SK_Spellbook_Alchemy_16Pages"));
const FSoftObjectPath OpenPath(TEXT("/Game/Weapons/SpellbookEvildeer20261009/PagesV1/Animations/A_Spellbook_16Pages_Open.A_Spellbook_16Pages_Open"));
const FSoftObjectPath FlipPath(TEXT("/Game/Weapons/SpellbookEvildeer20261009/PagesV1/Animations/A_Spellbook_16Pages_Flip.A_Spellbook_16Pages_Flip"));
const FSoftObjectPath GoldPath(TEXT("/Game/Weapons/SpellbookEvildeer20261009/Effects/M_Spellbook_GoldOrbit.M_Spellbook_GoldOrbit"));
}

void USpellbookArmsMeshComponent::CachePose()
{
    auto* Mesh=GetSkeletalMeshAsset();if(!Mesh||CachedMesh.Get()==Mesh)return;
    CachedMesh=Mesh;FocusKeys.Reset();FocusEntry.Reset();
    const auto& Ref=Mesh->GetRefSkeleton();Reference=Ref.GetRefBonePose();
    for(int32 I=0;I<Reference.Num();++I)if(Ref.GetParentIndex(I)>=0)Reference[I]=Reference[I]*Reference[Ref.GetParentIndex(I)];
    MirrorBones=SpellbookHandMirror::Build(Ref,Reference);
    const int32 Wrist=Ref.FindBoneIndex(TEXT("hand_r"));
    for(const auto& Pair:MirrorBones)if(Pair.Right==Wrist)
        MainBookGrip=SpellbookHandMirror::RightGrip(SpellbookBookOrientation::InHand(),Pair);
    namespace Grip=SpellbookAuthoredGrip;
    LeftBones.Reset();RightBones.Reset();
    for(const auto* Name:Grip::ArmNames)LeftBones.Add(Ref.FindBoneIndex(Name));
    const int32 Right=Ref.FindBoneIndex(TEXT("clavicle_r"));
    for(int32 I=0;I<Reference.Num();++I)if(Right>=0&&(I==Right||Ref.BoneIsChildOf(I,Right)))RightBones.Add(I);
    for(int32 K=0;K<Grip::PoseCount;++K)
    {
        CarryKeys[K]=Ref.GetRefBonePose();
        for(int32 B=0;B<Grip::BoneCount;++B)if(const int32 I=LeftBones[B];I>=0)
        {
            const int32 Parent=Ref.GetParentIndex(I);
            const FVector Scale=Parent>=0?Reference[Parent].GetScale3D():FVector::OneVector;
            CarryKeys[K][I].SetLocation(Grip::Poses[K][B].Position/Scale);
            CarryKeys[K][I].SetRotation(Grip::Poses[K][B].Rotation.GetNormalized());
        }
    }
    CachePistolSupport();
    StrikeKeys.SetNum(SpellbookAuthoredStrike::KeyCount);StrikeEntry.Reset();
    for(int32 K=0;K<StrikeKeys.Num();++K)
    {
        StrikeKeys[K]=Ref.GetRefBonePose();
        for(int32 B=0;B<Grip::BoneCount;++B)if(const int32 I=LeftBones[B];I>=0)
        {
            const int32 Parent=Ref.GetParentIndex(I);
            const FVector Scale=Parent>=0?Reference[Parent].GetScale3D():FVector::OneVector;
            const auto& Key=SpellbookAuthoredStrike::Poses[K][B];
            StrikeKeys[K][I].SetLocation(Key.Position/Scale);
            StrikeKeys[K][I].SetRotation(Key.Rotation.GetNormalized());
        }
    }
}

FTransform USpellbookArmsMeshComponent::GetCarryHandInCamera()
{
    CachePose();
    const auto* Mesh=GetSkeletalMeshAsset();if(!Mesh)return FTransform::Identity;
    const auto& Ref=Mesh->GetRefSkeleton();
    const int32 Wrist=Ref.FindBoneIndex(TEXT("hand_l"));
    if(!CarryKeys[0].IsValidIndex(Wrist))return FTransform::Identity;
    FTransform Hand=CarryKeys[0][Wrist];
    for(int32 Parent=Ref.GetParentIndex(Wrist);Parent>=0;Parent=Ref.GetParentIndex(Parent))
        Hand=Hand*CarryKeys[0][Parent];
    Hand.SetScale3D(FVector::OneVector);
    Hand.AddToTranslation(FVector(0,0,-SpellbookCarryTuning::LowerCm)+CarryOffset);
    return Hand;
}

void USpellbookArmsMeshComponent::CaptureQuickCombatEntry(uint32 Serial)
{
    CachePose();const auto* Mesh=GetSkeletalMeshAsset();
    const auto* Camera=GetOwner()?GetOwner()->FindComponentByClass<UCameraComponent>():nullptr;
    const auto* View=UPlayerKnockdownComponent::ViewmodelFrame(GetOwner(),Camera,this);
    const auto& Pose=GetComponentSpaceTransforms();
    if(!Mesh||!View||Pose.Num()!=Reference.Num())return;
    auto InCamera=Reference;const auto& Ref=Mesh->GetRefSkeleton();
    const FVector Offset=FVector(0,0,-SpellbookCarryTuning::LowerCm)+CarryOffset;
    for(const int32 I:LeftBones)if(I>=0)
    {
        InCamera[I]=(Pose[I]*GetComponentTransform()).GetRelativeTransform(View->GetComponentTransform());
        InCamera[I].AddToTranslation(-Offset);
    }
    StrikeEntry=CarryKeys[0];
    for(const int32 I:LeftBones)if(I>=0)
    {
        const int32 Parent=Ref.GetParentIndex(I);
        const auto Local=Parent>=0?InCamera[I].GetRelativeTransform(InCamera[Parent]):InCamera[I];
        StrikeEntry[I].SetLocation(Local.GetLocation());
        StrikeEntry[I].SetRotation(Local.GetRotation().GetNormalized());
    }
    StrikeSerial=Serial;
}

void USpellbookArmsMeshComponent::ApplyQuickCombat(TArray<FTransform>& LocalPose)
{
    const auto* Quick=GetOwner()?GetOwner()->FindComponentByClass<UFPSQuickCombatComponent>():nullptr;
    if(!Quick||Quick->GetStyle()!=EQuickCombatStyle::SpellbookPush||!Quick->IsOccupyingLeftHand()||StrikeKeys.IsEmpty())return;
    namespace Strike=SpellbookAuthoredStrike;
    if(StrikeSerial!=Quick->GetActionSerial()||StrikeEntry.Num()!=LocalPose.Num())
    {StrikeSerial=Quick->GetActionSerial();StrikeEntry=LocalPose;}
    const float Age=SpellbookQuickCombatMotion::SourceTime(Quick->GetActionAge());int32 A=0;
    while(A<Strike::KeyCount-2&&Age>=Strike::Times[A+1])++A;
    const float Alpha=FMath::Clamp((Age-Strike::Times[A])/(Strike::Times[A+1]-Strike::Times[A]),0.f,1.f);
    const float EntryWeight=1.f-FMath::SmoothStep(0.f,Strike::Cock,Age);
    const float Return=FMath::SmoothStep(Strike::Recover,Strike::Length,Age);
    for(const int32 I:LeftBones)if(I>=0)
    {
        FTransform Target,Mixed;Target.Blend(StrikeKeys[A][I],StrikeKeys[A+1][I],Alpha);
        // Remove the live gait offset gradually; never snap into a frozen idle key.
        const FQuat Delta=StrikeEntry[I].GetRotation()*StrikeKeys[0][I].GetRotation().Inverse();
        Target.SetRotation((FQuat::Slerp(FQuat::Identity,Delta,EntryWeight)*Target.GetRotation()).GetNormalized());
        Target.AddToTranslation((StrikeEntry[I].GetLocation()-StrikeKeys[0][I].GetLocation())*EntryWeight);
        Mixed.Blend(Target,LocalPose[I],Return);LocalPose[I]=Mixed;
    }
}

void USpellbookArmsMeshComponent::FinalizeBoneTransform()
{
    CachePose();auto* Mesh=GetSkeletalMeshAsset();
    const auto* Camera=GetOwner()?GetOwner()->FindComponentByClass<UCameraComponent>():nullptr;
    auto& Pose=GetEditableComponentSpaceTransforms();
    if(Mesh&&Camera&&Pose.Num()==Reference.Num())
    {
        const auto& Ref=Mesh->GetRefSkeleton();
        namespace Grip=SpellbookAuthoredGrip;
        Pose=CarryKeys[0];
        // Keep the shared unarmed/offhand stride clock, but settle the book
        // around the photo grip with a smaller whole-arm gait envelope.
        const float Sample=FMath::Fmod(StridePhase/(2.f*PI)*Grip::Samples+Grip::Samples,float(Grip::Samples));
        const int32 A=FMath::FloorToInt(Sample),B=(A+1)%Grip::Samples;
        const float Alpha=Sample-A;
        const float Variation=.972f+.018f*FMath::Sin(MotionTime*.71f)+.010f*FMath::Sin(MotionTime*1.13f+.8f);
        const float CarryWeight=MoveWeight*Variation*FMath::Lerp(SpellbookCarryTuning::WalkScale,SpellbookCarryTuning::RunScale,RunWeight);
        // Focus owns the complete chain. Keep sampling the live gait only as
        // the destination for closing, never underneath the active gesture.
        const bool FocusOwnsPose=FocusPoseTime>=0.f&&FocusPoseWeight>0.f;
        if(!FocusOwnsPose||bFocusReturning)for(const int32 I:LeftBones)if(I>=0)
        {
            FTransform Walk,Run,Gait,Mixed;
            Walk.Blend(CarryKeys[1+A][I],CarryKeys[1+B][I],Alpha);
            Run.Blend(CarryKeys[1+Grip::Samples+A][I],CarryKeys[1+Grip::Samples+B][I],Alpha);
            Gait.Blend(Walk,Run,RunWeight);Mixed.Blend(Pose[I],Gait,CarryWeight);Pose[I]=Mixed;
        }
        ApplyPistolSupport(Pose);
        ApplyFocusPose(Pose);ApplyQuickCombat(Pose);
        for(int32 I=0;I<Pose.Num();++I)if(Ref.GetParentIndex(I)>=0)Pose[I]=Pose[I]*Pose[Ref.GetParentIndex(I)];
        const auto* Frame=UPlayerKnockdownComponent::ViewmodelFrame(GetOwner(),Camera,this);
        const FTransform ToMesh=Frame->GetComponentTransform().GetRelativeTransform(GetComponentTransform());
        const FVector LowCarry(0,0,-SpellbookCarryTuning::LowerCm);
        const auto* Spellbook=GetOwner()->FindComponentByClass<USpellbookComponent>();
        const FTransform Sway=Spellbook?Spellbook->FocusHandSway(FocusPoseTime):FTransform::Identity;
        const FVector Pivot=LeftBones.Num()>0&&LeftBones[0]>=0?Pose[LeftBones[0]].GetLocation():FVector::ZeroVector;
        for(const int32 I:LeftBones)if(I>=0)
        {
            // Move the full support chain together; never twist the wrist
            // or alter the accepted open-hand finger pose for reading sway.
            const FVector Position=Pivot+Sway.TransformPosition(Pose[I].GetLocation()-Pivot);
            Pose[I].SetLocation(ToMesh.TransformPosition(Position+LowCarry+CarryOffset));
            Pose[I].SetRotation((ToMesh.GetRotation()*Sway.GetRotation()*Pose[I].GetRotation()).GetNormalized());
        }
        const FTransform Hidden(FQuat::Identity,FVector::ZeroVector,FVector::ZeroVector);
        if(Spellbook&&Spellbook->IsMainHandEquipped())
        {
            const FTransform FromMesh=ToMesh.Inverse();
            FVector BashOffset=FVector::ZeroVector,BashPivot=FVector::ZeroVector;
            FQuat BashTurn=FQuat::Identity;
            const auto* Shield=UOffhandShieldComponent::Find(GetOwner());
            const bool bBashClear=Shield&&Shield->GetSpellbookBashClearance(BashOffset,BashTurn,BashPivot);
            for(const auto& Pair:MirrorBones)
            {
                FTransform CamBone=SpellbookHandMirror::CameraBone(Pose[Pair.Left]*FromMesh,Pair);
                if(bBashClear)
                {
                    CamBone.SetLocation(BashPivot+BashTurn.RotateVector(CamBone.GetLocation()-BashPivot)+BashOffset);
                    CamBone.SetRotation((BashTurn*CamBone.GetRotation()).GetNormalized());
                }
                Pose[Pair.Right]=CamBone*ToMesh;
            }
            for(const auto& Pair:MirrorBones)Pose[Pair.Left]=Hidden;
        }
        else for(const int32 I:RightBones)Pose[I]=Hidden;
    }
    // This rig also owns the existing lower/use/raise consumable transition.
    Super::FinalizeBoneTransform();
}

USpellbookComponent::USpellbookComponent()
{PrimaryComponentTick.bCanEverTick=true;PrimaryComponentTick.TickGroup=TG_PostPhysics;}

void USpellbookComponent::BeginPlay()
{
    Super::BeginPlay();auto* Pawn=Cast<AFPSGAMECharacter>(GetOwner());
    if(!Pawn){SetComponentTickEnabled(false);return;}
    // Dedicated servers still advance gameplay focus, without loading visual assets.
    if(GetNetMode()==NM_DedicatedServer)return;
    Camera=Pawn->FindComponentByClass<UCameraComponent>();if(!Camera.IsValid())return;
    AddTickPrerequisiteActor(Pawn);AddTickPrerequisiteComponent(Pawn->GetCharacterMovement());
    // Sample the current gun wrist after its animation, ADS and recoil update.
    if(Pawn->AKMViewmodel)AddTickPrerequisiteComponent(Pawn->AKMViewmodel);
    Footsteps=Pawn->FindComponentByClass<UFPSFootstepAudioComponent>();
    if(Footsteps.IsValid())AddTickPrerequisiteComponent(Footsteps.Get());
    if(auto* Outfit=Pawn->FindComponentByClass<UFPSModularOutfitComponent>())Outfit->AddTickPrerequisiteComponent(this);
    if(auto* Body=Pawn->FindComponentByClass<UFPSPlayerBodyComponent>())Body->AddTickPrerequisiteComponent(this);
    if(auto* Potion=Pawn->FindComponentByClass<UFPSPotionUseComponent>())Potion->AddTickPrerequisiteComponent(this);
    Arms=NewObject<USpellbookArmsMeshComponent>(Pawn,TEXT("SpellbookV7LeftArm"));
    Pawn->AddInstanceComponent(Arms);Arms->SetupAttachment(Camera.Get());
    Arms->SetCollisionEnabled(ECollisionEnabled::NoCollision);Arms->SetCanEverAffectNavigation(false);
    Arms->SetOnlyOwnerSee(true);Arms->SetCastShadow(false);Arms->bReceivesDecals=false;
    Arms->SetVisibility(false);Arms->RegisterComponent();Arms->SetComponentTickEnabled(false);
    Arms->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Arms->SetBoundsScale(2.f);
    Book=NewObject<UStaticMeshComponent>(Pawn,TEXT("OffhandAlchemySpellbook"));
    Pawn->AddInstanceComponent(Book);Book->SetupAttachment(Camera.Get());
    Book->SetCollisionEnabled(ECollisionEnabled::NoCollision);Book->SetCanEverAffectNavigation(false);
    Book->SetOnlyOwnerSee(true);Book->SetCastShadow(false);Book->bReceivesDecals=false;
    Book->SetVisibility(false);Book->RegisterComponent();
    if(Pawn->GetGameInstance())Model=Pawn->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if(Model.IsValid())EquipmentChanged=Model->OnChanged.AddUObject(this,&USpellbookComponent::RefreshEquipment);
    RefreshEquipment();
}

void USpellbookComponent::RefreshEquipment()
{
    if(UsesNetFocusAuthority())return;
    const bool WasMain=bMainHand;
    bool Active=false;bEquipmentResolved=false;bFocusPair=false;bMainHand=false;
    const auto* Pawn=Cast<AFPSGAMECharacter>(GetOwner());
    if(Model.IsValid()&&Pawn&&Pawn->IsLocallyControlled())
    {
        const auto State=Model->Snapshot();const auto* Item=Model->Equipped(State.ActiveWeaponSlot==6?8:11);
        Active=Item&&Item->Definition==TEXT("ue_alchemy_spellbook")&&!Model->ActiveProductionTool();
        const auto* Primary=Model->Equipped(State.ActiveWeaponSlot);
        bFocusPair=Active&&Primary&&ColdSteelStaff::IsStaff(*Primary);
        bMainHand=!Active&&Primary&&ColdSteelInventory::IsAlchemySpellbook(*Primary)&&!Model->ActiveProductionTool();
        Active|=bMainHand;
        bEquipmentResolved=true;
    }
    if(!bFocusPair)CancelFocus();
    FocusMoveMultiplier=bFocusPair&&Model.IsValid()?Model->SpellbookFocusMovementMultiplier():1.f;
    if(Active==bEquipped&&WasMain==bMainHand)return;
    bEquipped=Active;Locomotion.Reset();
    if(!Arms||!Book)return;
    if(!Active)
    {
        Arms->ComponentTags.Remove(TEXT("PreloadModularOutfit"));
        if(Load){Load->CancelHandle();Load.Reset();}UpdateVisibility();return;
    }
    Arms->ComponentTags.AddUnique(TEXT("PreloadModularOutfit"));
    if(ArmsPath.ResolveObject()&&BookPath.ResolveObject()&&FocusBookPath.ResolveObject()&&OpenPath.ResolveObject()&&FlipPath.ResolveObject()&&GoldPath.ResolveObject())ApplyAssets();
    else Load=UAssetManager::GetStreamableManager().RequestAsyncLoad(TArray<FSoftObjectPath>{ArmsPath,BookPath,FocusBookPath,OpenPath,FlipPath,GoldPath},
        FStreamableDelegate::CreateUObject(this,&USpellbookComponent::ApplyAssets));
}

void USpellbookComponent::ApplyAssets()
{
    if(!bEquipped||!Arms||!Book)return;
    auto* Skin=Cast<USkeletalMesh>(ArmsPath.ResolveObject());auto* Mesh=Cast<UStaticMesh>(BookPath.ResolveObject());
    if(!Skin||!Mesh)return;
    Arms->SetSkeletalMesh(Skin);Book->SetStaticMesh(Mesh);
    if(!FocusBook)CreateFocusMeshes();
    CreateFocusGold(Cast<UMaterialInterface>(GoldPath.ResolveObject()));
    OpenClip=Cast<UAnimSequence>(OpenPath.ResolveObject());FlipClip=Cast<UAnimSequence>(FlipPath.ResolveObject());
    if(FocusBook&&FocusWorldBook)if(auto* Animated=Cast<USkeletalMesh>(FocusBookPath.ResolveObject()))
    {
        FocusBook->SetSkeletalMesh(Animated);FocusBook->SetAnimationMode(EAnimationMode::AnimationSingleNode);
        FocusWorldBook->SetSkeletalMesh(Animated);FocusWorldBook->SetLeaderPoseComponent(FocusBook);
        PageBones.Reset();ClosePageDeltas.Reset();
        const auto& BookRef=Animated->GetRefSkeleton();
        for(int32 I=0;I<BookRef.GetNum();++I)
            if(BookRef.GetBoneName(I).ToString().StartsWith(TEXT("Page_")))PageBones.Add(I);
    }
    if(const auto* Render=Skin->GetResourceForRendering())for(int32 L=0;L<Render->LODRenderData.Num();++L)
        for(int32 S=0;S<Render->LODRenderData[L].RenderSections.Num();++S)
        {
            const int32 M=Render->LODRenderData[L].RenderSections[S].MaterialIndex;
            const FString N=Skin->GetMaterials()[M].MaterialSlotName.ToString().ToLower();
            const bool Hand=!N.Contains(TEXT("handguard"))&&(N.Contains(TEXT("skin"))||N.Contains(TEXT("manny"))||
                N.Contains(TEXT("bare"))||N.Contains(TEXT("glove"))||N.Contains(TEXT("sleeve"))||N==TEXT("hand")||N==TEXT("hands")||N.EndsWith(TEXT("_hands")));
            Arms->ShowMaterialSection(M,S,Hand,L);
        }
    Arms->UnHideBoneByName(bMainHand?TEXT("clavicle_r"):TEXT("clavicle_l"));
    Arms->HideBoneByName(bMainHand?TEXT("clavicle_l"):TEXT("clavicle_r"),EPhysBodyOp::PBO_None);
    Arms->TickAnimation(0.f,false);Arms->RefreshBoneTransforms();
    PlaceClosedBook();
    UpdateVisibility();
}

void USpellbookComponent::PlaceClosedBook()
{
    FTransform Hand=Arms->GetSocketTransform(bMainHand?TEXT("hand_r"):TEXT("hand_l"));
    Hand.SetScale3D(FVector::OneVector);
    Book->SetWorldTransform((bMainHand?Arms->MainBookGrip:SpellbookBookOrientation::InHand())*Hand);
}

bool USpellbookComponent::OwnsLeftHand() const {return !bMainHand&&CanPresentBook();}

bool USpellbookComponent::CanPresentBook() const
{
    const auto* Pawn=Cast<AFPSGAMECharacter>(GetOwner());
    if(!bEquipped||!Pawn||!Pawn->IsLocallyControlled()||!Arms||!Arms->GetSkeletalMeshAsset()||!Book||!Book->GetStaticMesh())return false;
    const auto* PC=Cast<APlayerController>(Pawn->GetController());
    // UI input ownership must not give the equipped book's arm back to another rig.
    // Quick combat keeps its separate CanStartQuickCombatPriority input gate.
    if(!PC||Pawn->IsTraversing()||Pawn->IsSwitchingWeapon())return false;
    if(Pawn->GetOffhandReloadPhase()==EOffhandReloadPhase::Reload)return false;
    if(Pawn->IsOffhandReloadArmExiting())return false;
    // Main-hand reload/inspection/melee temporarily needs its native support
    // arm. The equipment identity remains unchanged while presentation yields.
    if(Pawn->HasInventoryWeapon()&&((Pawn->IsReloading()&&Pawn->GetOffhandReloadPhase()!=EOffhandReloadPhase::Raise)||Pawn->WeaponState==EAKMWeaponState::Equipping||Pawn->WeaponState==EAKMWeaponState::Inspecting||Pawn->WeaponState==EAKMWeaponState::QuickCombat))return false;
    if(const auto* Health=Pawn->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return false;
    return true;
}

void USpellbookComponent::UpdateVisibility()
{
    if(!Arms||!Book)return;
    const auto* Potion=GetOwner()->FindComponentByClass<UFPSPotionUseComponent>();
    const bool Stowed=Potion&&Potion->IsOffhandWeaponHidden();
    const bool Show=CanPresentBook()&&!(bMainHand&&Stowed&&Potion->IsTwoHanded());
    const bool ShowBook=Show&&(bMainHand||(!Stowed&&!Cast<AFPSGAMECharacter>(GetOwner())->IsDoorPushActive()));
    if(Arms->IsVisible()!=Show)Arms->SetVisibility(Show);
    const bool Floating=ShowBook&&IsFocusActive()&&bFocusDetached;
    if(Book->IsVisible()!=(ShowBook&&!Floating))Book->SetVisibility(ShowBook&&!Floating);
    if(FocusBook&&FocusBook->IsVisible()!=Floating)FocusBook->SetVisibility(Floating);
    // The body presentation owns the world copy in both F6 and remote views.
    // The old leader-pose copy was permanently OwnerNoSee and never replicated.
    if(FocusWorldBook&&FocusWorldBook->IsVisible())FocusWorldBook->SetVisibility(false);
    ShowFocusGold(Floating&&GoldFade>UE_SMALL_NUMBER);
}

void USpellbookComponent::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick)
{
    Super::TickComponent(Delta,Type,Tick);
    const auto* Pawn=Cast<AFPSGAMECharacter>(GetOwner());if(!Pawn)return;
    if(UsesNetFocusAuthority()){AdvanceNetFocus();return;}
    if(!Pawn->IsLocallyControlled())return;
    if(!bEquipmentResolved)RefreshEquipment();
    if(!bEquipped){if(Arms)Arms->UpdatePistolSupport(Delta,false);return;}
    AdvanceFocus(Delta);
    if(Arms)Arms->UpdatePistolSupport(Delta,!bMainHand);
    UpdateVisibility();if(!Arms||!Arms->IsVisible())return;
    const auto* Potion=Pawn->FindComponentByClass<UFPSPotionUseComponent>();
    const auto* Staff=Pawn->FindComponentByClass<UStaffWeaponComponent>();
    const auto* Magic=Pawn->FindComponentByClass<UFPSFireballComponent>();
    const bool FocusTransition=IsFocusActive()&&(bFocusClosing||bFocusInterrupted||FocusAge<SpellbookFocusMotion::OpenLength);
    const bool Action=IsQuickCombatActive()||FocusTransition||Pawn->IsOffhandReloadActive()||(Potion&&Potion->IsActive())||(Staff&&Staff->IsEquipped()&&Staff->IsBusy())||(Magic&&Magic->IsGestureActive())||Pawn->IsDoorPushActive()||UPlayerKnockdownComponent::IsKnockedDown(Pawn);
    Locomotion.Update(*Pawn,Footsteps.Get(),Delta,Action);
    Arms->StridePhase=Locomotion.StridePhase();Arms->MoveWeight=Locomotion.MoveWeight()*(Pawn->bIsCrouched?.6f:1.f);
    Arms->RunWeight=Locomotion.RunWeight();Arms->MotionTime=Locomotion.MotionTime();
    const float Lower=FMath::Max(Pawn->GetOffhandReloadLowerWeight(),Potion&&Potion->IsStowingOffhand()?Potion->OffhandLowerWeight():0.f);
    Arms->CarryOffset=bMainHand?FVector::ZeroVector:FVector(-7,-3,-42)*Lower;
    Arms->TickAnimation(0.f,false);Arms->RefreshBoneTransforms();
    // Same-frame rigid contact, including the native hand's scale-100 import.
    PlaceClosedBook();
    PresentFocusBook();UpdateVisibility();
}

bool USpellbookComponent::IsQuickCombatActive() const
{
    const auto* Quick=GetOwner()?GetOwner()->FindComponentByClass<UFPSQuickCombatComponent>():nullptr;
    return Quick&&Quick->GetStyle()==EQuickCombatStyle::SpellbookPush&&Quick->IsOccupyingLeftHand();
}

bool USpellbookComponent::BeginQuickCombat()
{
    auto* Pawn=Cast<AFPSGAMECharacter>(GetOwner());
    if(!Pawn||!Pawn->CanStartQuickCombatPriority()||!OwnsLeftHand())return false;
    if(IsFocusActive())return false;
    if(!Book->IsVisible())return false;
    auto* Quick=Pawn->FindComponentByClass<UFPSQuickCombatComponent>();if(!Quick)return false;
    Arms->CaptureQuickCombatEntry(Quick->GetActionSerial()+1u);
    Pawn->InterruptActionsForPriority(false);Pawn->ExitSprintForWeapon();
    Quick->ConfigureForSpellbookPush();return Quick->BeginAction();
}

void USpellbookComponent::AdvanceActionBeforeCamera(float Delta)
{
    if(Arms)Arms->AdvancePistolSupport(Delta,IsEquipped());
    // Advance the shared clock once, including its impact tail after recovery.
    if(auto* Quick=GetOwner()->FindComponentByClass<UFPSQuickCombatComponent>();Quick&&Quick->GetStyle()==EQuickCombatStyle::SpellbookPush)
        Quick->AdvanceAction(Delta);
}

bool USpellbookComponent::GetQuickCombatStrikeProbe(FVector& Origin)
{
    if(!IsQuickCombatActive()||!OwnsLeftHand())return false;
    // The action clock is held at Contact while resolving this exact authored pose.
    Arms->TickAnimation(0.f,false);Arms->RefreshBoneTransforms();
    FTransform Hand=Arms->GetSocketTransform(TEXT("hand_l"));Hand.SetScale3D(FVector::OneVector);
    const FTransform Frame=SpellbookAuthoredGrip::BookInHand*Hand;
    Book->SetWorldTransform(SpellbookBookOrientation::HalfTurn*Frame);
    Origin=Frame.TransformPosition(SpellbookAuthoredStrike::ContactPointBookCM);return true;
}

void USpellbookComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    CancelFocus();
    if(Model.IsValid()&&EquipmentChanged.IsValid())Model->OnChanged.Remove(EquipmentChanged);
    if(Load)Load->CancelHandle();Super::EndPlay(Reason);
}
