// Isolated CPU-only world. Drive real replication callbacks, including property
// order permutations, without pretending to be a packet/latency or PIE test.
const auto Init=UWorld::InitializationValues().AllowAudioPlayback(false).CreatePhysicsScene(true)
    .RequiresHitProxies(false).CreateNavigation(false).CreateAISystem(false).ShouldSimulatePhysics(false).SetTransactional(false);
UWorld* W=UWorld::CreateWorld(EWorldType::Game,false,TEXT("LordCloseout"),nullptr,true,ERHIFeatureLevel::Num,&Init);
FActorSpawnParameters Spawn;
Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
Spawn.CustomPreSpawnInitialization=[](AActor* A){CastChecked<ACharacter>(A)->AutoPossessAI=EAutoPossessAI::Disabled;};
auto* Shooter=W->SpawnActor<ACharacter>(ACharacter::StaticClass(),FTransform(FVector(650.,0,113)),Spawn);
Shooter->Tags.Add(TEXT("Player"));Shooter->SetActorEnableCollision(false);
auto* Gun=NewObject<UFPSBallisticsComponent>(Shooter);Shooter->AddInstanceComponent(Gun);Gun->RegisterComponent();
Spawn.bDeferConstruction=true;
FTransform X(FVector(0,0,113));
auto* Widow=W->SpawnActor<AShadowWidowLord>(AShadowWidowLord::StaticClass(),X,Spawn);
if(!Widow||!Widow->PreparePresentation()){Log(TEXT("NO WIDOW"));return 10;}
Widow->FinishSpawning(X);
const FTransform SX(FVector(0,1320,130));
auto* Snake=W->SpawnActor<AChestSerpentElite>(AChestSerpentElite::StaticClass(),SX,Spawn);
if(!Snake||!Snake->PrepareClosedSpawn()){Log(TEXT("NO SNAKE"));return 11;}
Snake->FinishSpawning(SX);
FAssetCompilingManager::Get().FinishAllCompilation();
if(!Widow->IsActorInitialized())W->InitializeActorsForPlay(FURL());
if(!Widow->HasActorBegunPlay())Widow->DispatchBeginPlay();
if(!Snake->HasActorBegunPlay())Snake->DispatchBeginPlay();
W->TimeSeconds=30.;W->DeltaTimeSeconds=.02f;
for(ANurseZombie* N:{static_cast<ANurseZombie*>(Snake),static_cast<ANurseZombie*>(Widow)})
{
    const auto* Defaults=N->GetClass()->GetDefaultObject<ANurseZombie>();
    TArray<FSoftObjectPath> Refs;
    MonsterPreloadRegistry::GatherMonsterClassAuxiliaryPaths(N->GetClass(),Refs,false);
    for(const auto& Ref:Refs)Ref.TryLoad();
    Check(MonsterPreloadRegistry::ResolvePreloadedBodyMesh(Defaults)==N->GetMesh()->GetSkeletalMeshAsset(),N->GetName()+TEXT(" preloaded body"));
    Check(MonsterPreloadRegistry::AreCoreClipsReady(Defaults),N->GetName()+TEXT(" core clip lookup"));
}
const auto Call=[](AActor* Owner,const TCHAR* Fn){Owner->ProcessEvent(Owner->FindFunctionChecked(FName(Fn)),nullptr);};
const auto Flag=[](AActor* Owner,const TCHAR* Key,bool Val){FindFProperty<FBoolProperty>(Owner->GetClass(),Key)->SetPropertyValue_InContainer(Owner,Val);};
auto* Sk=Widow->GetMesh();auto* Asset=Sk->GetSkeletalMeshAsset();
const auto& Ref=Asset->GetRefSkeleton();
const int32 Id=Ref.FindBoneIndex(TEXT("Spine2"));
if(Id==INDEX_NONE)return 12;
FTransform Rest=Ref.GetRefBonePose()[Id];
for(int32 P=Ref.GetParentIndex(Id);P!=INDEX_NONE;P=Ref.GetParentIndex(P))Rest=Rest*Ref.GetRefBonePose()[P];
auto* Count=FindFProperty<FByteProperty>(Widow->GetClass(),TEXT("PlateCount"));
auto* Burst=FindFProperty<FStructProperty>(Widow->GetClass(),TEXT("PlateBurst"))->ContainerPtrToValuePtr<FShadowPlateBurst>(Widow);
Sk->bEnableUpdateRateOptimizations=false;Sk->SetAnimationMode(EAnimationMode::AnimationSingleNode);
auto Shoot=[&](bool Expected)
{
    const FTransform Frame=Rest.Inverse()*Sk->GetBoneTransform(Id);
    const FVector Aim=Frame.TransformPosition(FVector(Expected?0.:19.,25.,139.));
    const FVector Start(600.,Aim.Y,166.);
    const int32 Prior=Count->GetPropertyValue_InContainer(Widow);const float Hp=Widow->Health;
    FColdSteelSkillShot Training;FColdSteelShotEffects Effects;Training.ItemDefinition=TEXT("ue_qbz191");
    Gun->Launch(Start,(Aim-Start).GetSafeNormal(),35000.f,4000.f,8.f,nullptr,nullptr,3000.f,nullptr,false,false,0,1,0,1.f,false,&Training,&Effects);
    W->TimeSeconds+=.125;Gun->TickComponent(.125f,LEVELTICK_All,nullptr);
    const bool Guarded=Widow->Health==Hp&&Count->GetPropertyValue_InContainer(Widow)==(Prior+1)%5;
    return Expected?Guarded:(Widow->Health<Hp&&Prior==Count->GetPropertyValue_InContainer(Widow));
};
for(int L=0;L<4;++L)
{
    Sk->SetForcedLOD(L+1);Sk->UpdateLODStatus();
    Sk->PlayAnimation(Widow->IdleClip,false);Sk->SetPosition(.73f,false);Sk->TickAnimation(0,false);Sk->RefreshBoneTransforms();
    Sk->UpdateKinematicBonesToAnim(Sk->GetComponentSpaceTransforms(),ETeleportType::TeleportPhysics,false,EAllowKinematicDeferral::DisallowDeferral);
    Sk->UpdateChildTransforms();
    Check(Sk->GetPredictedLODLevel()==L,FString::Printf(TEXT("LOD requested=%d active=%d"),L,Sk->GetPredictedLODLevel()));
    Check(Shoot(true),FString::Printf(TEXT("chest deflection LOD%d"),L));
}
Check(Shoot(false),TEXT("torso outside plate still takes damage"));
Check(Shoot(true)&&Burst->Started>=0.&&!Burst->bFired,TEXT("5th contact arms warning and resets charge"));
Sk->SetForcedLOD(0);
auto* Closed=Cast<UStaticMeshComponent>(Snake->GetDefaultSubobjectByName(TEXT("DisguiseChest")));
Check(Snake->IsDisguised()&&Closed&&Closed->IsVisible()&&Closed->IsCollisionEnabled()&&!Snake->GetMesh()->IsVisible()&&!Snake->GetMesh()->IsComponentTickEnabled(),TEXT("F6 start closed, hidden rig not ticking"));
Check(!Snake->GetController(),TEXT("closed has no controller"));
auto Proxy=[&](AActor* A){A->SetRole(ROLE_SimulatedProxy);Check(!A->HasAuthority(),A->GetName()+TEXT(" simulated proxy"));};
Proxy(Snake);Proxy(Widow);
auto* Dial=FindFProperty<FStructProperty>(Widow->GetClass(),TEXT("Dial"))->ContainerPtrToValuePtr<FShadowSundialCue>(Widow);
auto* Cue=FindFProperty<FStructProperty>(Snake->GetClass(),TEXT("AttackCue"))->ContainerPtrToValuePtr<FChestSerpentAttackCue>(Snake);
const auto Match=[&](ANurseZombie* Actor,const TCHAR* Name,const TCHAR* Scenario)
{
    auto* Anim=Cast<UFatZombieAnimInstance>(Actor->GetMesh()->GetAnimInstance());
    const FString Playing=Anim&&Anim->ActiveClip?Anim->ActiveClip->GetName():TEXT("None");
    Check(Playing.EndsWith(Name),FString::Printf(TEXT("%s resolved=%s"),Scenario,*Playing));
};
for(int I=0;I<4;++I)
{
    Widow->State=ENurseState::Idle;Call(Widow,TEXT("OnRep_State"));
    *Dial=FShadowSundialCue{};Dial->Serial=uint16(I+1);Dial->Started=W->GetTimeSeconds()-.46;
    Dial->bSuture=I==1;Dial->bVeil=I==2;Dial->bCinder=I==3;
    if(I%2==0)Call(Widow,TEXT("OnRep_Dial"));
    Widow->State=ENurseState::Attack;Call(Widow,TEXT("OnRep_State"));
    if(I%2==1)Call(Widow,TEXT("OnRep_Dial"));
    const TCHAR* Expected[]={TEXT("Dial01"),TEXT("Suture02"),TEXT("Veil03"),TEXT("Cinder04")};
    Match(Widow,Expected[I],I%2?TEXT("state then dial"):TEXT("dial then state"));
}
Flag(Snake,TEXT("bRevealed"),true);Call(Snake,TEXT("OnRep_Revealed"));
Check(!Snake->IsDisguised()&&Closed&&!Closed->IsVisible()&&!Closed->IsCollisionEnabled()&&Snake->GetMesh()->IsVisible()&&Snake->GetMesh()->IsComponentTickEnabled(),TEXT("revealed replica swaps collision"));
for(int I=0;I<4;++I)
{
    Snake->State=ENurseState::Idle;Call(Snake,TEXT("OnRep_State"));
    Cue->Serial=uint8(I+1);Cue->Kind=EChestSerpentAttackKind(I);Cue->StartServerTime=W->GetTimeSeconds()-.52;
    if(I%2==0)Call(Snake,TEXT("OnRep_AttackCue"));
    Snake->State=ENurseState::Attack;Call(Snake,TEXT("OnRep_State"));
    if(I%2==1)Call(Snake,TEXT("OnRep_AttackCue"));
    const TCHAR* Expected[]={TEXT("JawBite"),TEXT("LungeBite"),TEXT("TailSweep"),TEXT("GroundSlam")};
    Match(Snake,Expected[I],I%2?TEXT("state then cue"):TEXT("cue then state"));
}
W->TimeSeconds+=1.4;Cue->Kind=EChestSerpentAttackKind::TailSweep;Cue->StartServerTime=W->GetTimeSeconds()-.45;
Call(Snake,TEXT("OnRep_AttackCue"));Match(Snake,TEXT("TailSweep"),TEXT("wrapped serial, changed start time"));
const float RemoteHP=Widow->Health;
const float ClientResult=UGameplayStatics::ApplyDamage(Widow,46.f,nullptr,Shooter,UDamageType::StaticClass());
Check(RemoteHP==Widow->Health&&ClientResult==0.f,TEXT("remote proxy rejects local damage"));
for(AActor* A:{static_cast<AActor*>(Snake),static_cast<AActor*>(Widow)})
{
    A->SetRole(ROLE_Authority);A->RouteEndPlay(EEndPlayReason::Destroyed);A->Destroy();
}
Shooter->Destroy();W->DestroyWorld(false);
