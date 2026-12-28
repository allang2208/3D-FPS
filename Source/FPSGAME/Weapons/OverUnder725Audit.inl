// Runs only inside the audit commandlet's temporary world and profile.
// Calls the same player-state endpoints used by a remote owner, without a socket.
auto Factory=Model->CreateItem(OverUnder725::Id);
Factory.Place=1;Factory.Cell=6;Factory.Magazine=2;Factory.VirtualMagazineAmmo=0;
Factory.LoadedAmmoType=TEXT("ammo_12g");
Base.Items={Factory};Model->Current=Base;
auto* PC725=World->SpawnActor<APlayerController>();
PC725->SetAsLocalPlayerController();
auto* OwnerPS725=World->SpawnActor<AColdSteelPlayerState>();
PC725->SetPlayerState(OwnerPS725);
auto* Local725=World->SpawnActor<AFPSGAMECharacter>(FVector(0,0,500),FRotator::ZeroRotator);
PC725->Possess(Local725);
Local725->GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
Local725->DispatchBeginPlay();Model->CurrentPawn=Local725;Local725->ApplyColdSteelProfile(Model);
auto* Controller725=World->SpawnActor<ASkillAuditRemoteController>();
auto* State725=World->SpawnActor<AColdSteelPlayerState>();
auto* Remote725=World->SpawnActor<AFPSGAMECharacter>(FVector(0,1000,500),FRotator::ZeroRotator);
State725->SetOwner(Controller725);Controller725->SetPlayerState(State725);
Controller725->Possess(Remote725);Remote725->SetPlayerState(State725);
auto* Shadow725=Model->CreateShadowModel(Base);
State725->ShadowModel=Shadow725;Remote725->NetShadowProfile=Shadow725;Shadow725->CurrentPawn=Remote725;
Remote725->GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
Remote725->DispatchBeginPlay();
const auto Configure725=[&](const TCHAR* Grip,const TCHAR* Stock,bool Short,bool Quick,const TCHAR* Sight,const TCHAR* Light)
{
    auto Gun=Factory;
    TSharedPtr<FJsonObject> Data;
    if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Gun.Data),Data)||!Data)Data=MakeShared<FJsonObject>();
    auto P=MakeShared<FJsonObject>();
    P->SetStringField(TEXT("underbarrel"),Grip);P->SetStringField(TEXT("stock"),Stock);
    P->SetStringField(TEXT("barrel"),Short?OverUnder725::ShortBarrel:TEXT("false"));
    P->SetStringField(TEXT("reload_device"),Quick?OverUnder725::QuickLoad:TEXT("false"));
    P->SetStringField(TEXT("optic"),Sight);P->SetStringField(TEXT("tactical"),Light);
    Data->SetObjectField(TEXT("gunsmith_parts"),P);Data->SetNumberField(TEXT("gunsmith_version"),1);
    Data->SetBoolField(OverUnder725::ModeKey,true);
    Gun.Data.Reset();FJsonSerializer::Serialize(Data.ToSharedRef(),TJsonWriterFactory<>::Create(&Gun.Data));
    return Gun;
};
auto Equip725=[&](const FColdSteelItem& Gun,int32 Reserve=100)
{
    State725->Super90Reload.Active=false;State725->Super90NextFireTime=0;
    Shadow725->Current=Base;Shadow725->Current.Items={Gun};
    Shadow725->Current.AmmoPouch.Add(TEXT("ammo_12g"),Reserve);
    Remote725->ApplyColdSteelProfile(Shadow725);Remote725->Ballistics->Rounds.Reset();
};
Equip725(Factory);
for(const TCHAR* Path:{OverUnder725::MeshPath,OverUnder725::ShortMeshPath,OverUnder725::Carrier,OverUnder725::ShortCarrier})
{
    const auto* Mesh725=LoadObject<USkeletalMesh>(nullptr,Path);
    bool Valid=Mesh725&&Mesh725->GetLODNum()==4;
    FString Thresholds;
    float Last=MAX_flt;
    if(Mesh725)for(int32 L=0;L<Mesh725->GetLODNum();++L)
    {
        const auto* Info=Mesh725->GetLODInfo(L);
        const float Size=Info?Info->ScreenSize.Default:0.f;
        Thresholds+=FString::Printf(TEXT(" %.4f"),Size);
        Valid&=Size>0.f&&Size<Last;
        Last=Size;
    }
    Check(Valid,FString(Path)+TEXT(" LOD screens")+Thresholds);
}
Check(Remote725->HasAuthority()&&!Remote725->IsLocallyControlled()&&Remote725->Is725Weapon()&&Remote725->MagazineCapacity==2,
    TEXT("725 remote authority uses its own two-chamber weapon"));
const auto FactoryStats=G->CalculateItem(Factory,G->Installed(Factory));
auto Kit725=Configure725(TEXT("false"),OverUnder725::Stockless,true,true,TEXT("false"),TEXT("false"));
const auto KitStats=G->CalculateItem(Kit725,G->Installed(Kit725));
Check(KitStats.Capacity==2&&KitStats.Recoil>FactoryStats.Recoil&&KitStats.Handling.Stability<FactoryStats.Handling.Stability
    &&KitStats.Spread<FactoryStats.Spread&&KitStats.ADS<FactoryStats.ADS&&KitStats.EmptyReload<FactoryStats.EmptyReload,
    TEXT("short, stockless, fast reload change handling in the intended direction"));
auto* Body725=Remote725->FindComponentByClass<UFPSPlayerBodyComponent>();
const TCHAR* Grips725[]={TEXT("vertical_foregrip"),TEXT("tactical_vertical_foregrip"),TEXT("canted_foregrip"),TEXT("prism_handstop"),TEXT("angled_foregrip"),TEXT("false"),TEXT("vertical_foregrip"),TEXT("false")};
const TCHAR* Stocks725[]={TEXT("725_stockless"),TEXT("725_xuanyu"),TEXT("skeleton"),TEXT("core_stock"),TEXT("qr_performance"),TEXT("tactical_telescopic"),TEXT("legendary_adjustable_tactical_stock"),TEXT("false")};
const TCHAR* Sights725[]={TEXT("panoramic_red_dot"),TEXT("holographic"),TEXT("prism_scope_2x"),TEXT("eoth_holographic"),TEXT("kv_scope_4x"),TEXT("thermal_scope"),TEXT("lpvo_1_6x"),TEXT("false")};
const TCHAR* Devices725[]={TEXT("flashlight"),TEXT("laser"),TEXT("blessed_laser"),TEXT("false")};
for(int32 Index=0;Index<8;++Index)
{
    const TCHAR* Grip=Grips725[Index];
    const TCHAR* Stock=Stocks725[Index];
    const bool Short=Index%2==0;
    const TCHAR* Device=Devices725[Index%4];
    auto Gun=Configure725(Grip,Stock,Short,true,Sights725[Index],Device);
    Equip725(Gun);
    const FString Label=FString::Printf(TEXT("%s %s %s "),Grip,Stock,Sights725[Index]);
    const auto* Mesh=Remote725->AKMViewmodel->GetSkeletalMeshAsset();
    Check(Mesh&&Mesh->GetPathName()==OverUnder725::BarrelMesh(Short?OverUnder725::ShortBarrel:TEXT("false"),Stock)
        &&Remote725->b725QuickLoad&&Remote725->Is725Paired(),Label+TEXT("receiver and saved modes"));
    if(!Body725||!Body725->Character.IsValid()){Check(false,Label+TEXT("missing world body"));continue;}
    Body725->CaptureEquipment();
    const auto* W=Body725->ReplicatedWeapons.FindByPredicate([&](const FFPSBodyWeapon& V){return V.ItemInstance==Gun.InstanceId;});
    if(!W){Check(false,Label+TEXT("missing replicated weapon"));continue;}
    const FString ExpectedGrip=OverUnder725::GripPath(Grip);
    FString Family=Super90ForegripAssets::Family(Grip);
    if(Family==TEXT("tactical_vertical"))Family=TEXT("vertical");
    const FString Pose=Family.IsEmpty()?OverUnder725::AnimationPath(TEXT("idle")):OverUnder725::GripReference(*Family);
    Check(W->HoldClip.ToSoftObjectPath().ToString()==Pose,Label+TEXT("world support hand"));
    int32 Grips=0,Rears=0,Optics=0,Lights=0;
    bool Correct=true;
    const auto Spec=OverUnder725::Optic(Sights725[Index]);
    const FString DeviceMesh=OverUnder725::DevicePath(Device);
    for(const auto& Part:W->Parts)
    {
        const auto Path=Part.Mesh.ToSoftObjectPath();
        const FString Name=Path.ToString();
        if(Name.Contains(TEXT("/OverUnder725/Foregrips/")))
        {++Grips;Correct&=Part.bVisible&&Name==ExpectedGrip&&Part.Socket==OverUnder725::ForearmBone;}
        if(Name.Contains(TEXT("/OverUnder725/Stocks/")))
        {++Rears;Correct&=Part.bVisible&&OverUnder725::RearPath(Stock)&&Name==OverUnder725::RearPath(Stock);}
        if(!Spec.Body.IsEmpty()&&(Path.GetLongPackageName()==Spec.Body||Name==Spec.Body||Path.GetLongPackageName()==Spec.Base||Path.GetLongPackageName()==Spec.Control))
        {++Optics;Correct&=Part.bVisible&&Part.Socket==OverUnder725::BarrelJoint;}
        if(!DeviceMesh.IsEmpty()&&Path.GetLongPackageName()==DeviceMesh)
        {++Lights;Correct&=Part.bVisible&&Part.Socket==OverUnder725::BarrelJoint;}
    }
    Check(Correct&&Grips==int32(!ExpectedGrip.IsEmpty())&&Rears==int32(OverUnder725::RearPath(Stock)!=nullptr)
        &&Optics==(Spec.Body.IsEmpty()?0:Spec.Control.IsEmpty()?2:3)&&Lights==int32(!DeviceMesh.IsEmpty()),
        Label+FString::Printf(TEXT("replicated parts grip=%d stock=%d optic=%d device=%d"),Grips,Rears,Optics,Lights));
}
uint32 Seq725=0;
const auto Shoot725=[&](uint32 Seq,bool Pair,APawn* Source)
{
    const FVector Eye=Remote725->GetPawnViewLocation();
    State725->ServerSuper90Shot_Implementation(Seq,Factory.InstanceId,Eye,Eye+FVector(50,0,0),FVector::ForwardVector,true,World->GetTimeSeconds(),Source,Pair);
};
for(const TCHAR* Ammo:{TEXT("ammo_12g"),TEXT("ammo_12g_flechette"),TEXT("ammo_12g_slug")})
for(bool Pair:{false,true})
{
    auto Gun=Factory;Gun.LoadedAmmoType=Ammo;Gun.VirtualMagazineAmmo=1;
    Equip725(Gun);
    const int32 Debit=Pair?2:1;
    const int32 Expected=Debit*(FString(Ammo)==TEXT("ammo_12g_slug")?1:12);
    const FString Label=FString::Printf(TEXT("%s x%d "),Ammo,Debit);
    Shoot725(++Seq725,Pair,Remote725);
    float Damage=0;bool Valid=true;
    for(const auto& R:Remote725->Ballistics->Rounds)
    {
        Damage+=R.Damage;
        Valid&=!R.bCosmeticOnly&&R.Training.FiredRounds==Debit&&R.Training.FireSequence==Seq725;
        if(Expected<=2)Valid&=R.Direction.Equals(FVector::ForwardVector,1.e-4);
    }
    const auto* After=Shadow725->FindItem(Gun.InstanceId);
    Check(Valid&&Remote725->Ballistics->ActiveCount()==Expected&&FMath::IsNearlyEqual(Damage,Remote725->DamagePerShot*Debit,.02f),
        Label+TEXT("authority projectiles, spread, damage and shot metadata"));
    Check(After&&After->Magazine==2-Debit&&After->VirtualMagazineAmmo==0,Label+TEXT("virtual first and exact debit"));
    State725->Super90NextFireTime=0;Shoot725(Seq725,Pair,Remote725);
    Check(Remote725->Ballistics->ActiveCount()==Expected&&Shadow725->FindItem(Gun.InstanceId)->Magazine==2-Debit,Label+TEXT("duplicate request ignored"));
}
auto One725=Factory;One725.Magazine=1;Equip725(One725);
Shoot725(++Seq725,true,Remote725);Shoot725(++Seq725,false,Local725);
Check(Remote725->Ballistics->ActiveCount()==0&&Shadow725->FindItem(Factory.InstanceId)->Magazine==1,TEXT("reject pair with one shell and stale pawn"));
Shoot725(++Seq725,false,Remote725);
Check(Remote725->Ballistics->ActiveCount()==12&&Shadow725->FindItem(Factory.InstanceId)->Magazine==0,TEXT("single fallback"));
for(bool Quick:{false,true})
for(int32 Reserve:{1,2})
{
    auto Gun=Quick?Kit725:Factory;Gun.Magazine=0;Equip725(Gun,Reserve);
    const FString Label=FString::Printf(TEXT("reload quick=%d count=%d "),Quick,Reserve);
    const uint32 StartRevision=State725->Super90Revision;
    State725->ServerSuper90Reload_Implementation(++Seq725,Gun.InstanceId,FString(),Remote725);
    auto& Reload=State725->Super90Reload;
    auto* Clip=Remote725->Get725ReloadClip(true,Reserve);
    Check(Reload.Active&&Reload.Count==Reserve&&Clip&&Clip->GetPathName()==OverUnder725::AnimationPath(OverUnder725::ReloadName(Quick,true,Reserve))
        &&FMath::IsNearlyEqual(Reload.Duration,Clip->GetPlayLength()/Reload.Rate,.001f),Label+TEXT("clip and duration"));
    if(!Reload.Active)continue;
    const double Contact=OverUnder725::Seat(0,Quick,Reserve==2)/Reload.Rate;
    Reload.Started=World->GetTimeSeconds()-Contact+.01;State725->TickSuper90Authority(0.f);
    Check(Shadow725->FindItem(Gun.InstanceId)->Magazine==0,Label+TEXT("no debit before contact"));
    Reload.Started=World->GetTimeSeconds()-Contact-.01;State725->TickSuper90Authority(0.f);
    Check(Shadow725->FindItem(Gun.InstanceId)->Magazine==(Quick?Reserve:1)&&State725->Super90Revision==StartRevision+1,Label+TEXT("single transaction on first contact"));
    Reload.Started=World->GetTimeSeconds()-Reload.Duration-.01;State725->TickSuper90Authority(0.f);
    Check(!Reload.Active&&Shadow725->FindItem(Gun.InstanceId)->Magazine==Reserve&&Shadow725->PouchCount(TEXT("ammo_12g"))==0
        &&!WeaponReloadStages::NeedsCycle(*Shadow725->FindItem(Gun.InstanceId)),Label+TEXT("finished without pump or free ammo"));
}
auto Empty725=Factory;Empty725.Magazine=0;Equip725(Empty725);
State725->ServerSuper90Reload_Implementation(++Seq725,Factory.InstanceId,FString(),Remote725);
auto& Cycle725=State725->Super90Reload;
Cycle725.Started=World->GetTimeSeconds()-1.6/Cycle725.Rate;
State725->ServerSuper90Cancel_Implementation(++Seq725,false,Remote725);
Check(!Cycle725.Active&&Shadow725->FindItem(Factory.InstanceId)->Magazine==1&&Shadow725->PouchCount(TEXT("ammo_12g"))==99,TEXT("interruption preserves only seated shell"));
Kit725.VirtualMagazineAmmo=1;Equip725(Kit725);
State725->ServerSuper90Reload_Implementation(++Seq725,Factory.InstanceId,TEXT("ammo_12g_slug"),Remote725);
Cycle725.Started=World->GetTimeSeconds()-Cycle725.Duration-.01;State725->TickSuper90Authority(0.f);
Check(Shadow725->PouchCount(TEXT("ammo_12g"))==101&&Shadow725->PouchCount(TEXT("ammo_12g_slug"))==98
    &&Shadow725->FindItem(Factory.InstanceId)->LoadedAmmoType==TEXT("ammo_12g_slug"),TEXT("switch refunds only physical shells"));
FSuper90NetAmmoState Ack725;Ack725.SourcePawn=Local725;Ack725.PouchCounts={100,100,100};Ack725.PouchDelta={0,0,0};
Ack725.InventoryRevision=Model->InventoryRevision();Ack725.Revision=1;
auto& Mag725=Ack725.Magazines.AddDefaulted_GetRef();
Mag725.Instance=Factory.InstanceId;Mag725.Ammo=TEXT("ammo_12g");Mag725.Count=2;
OwnerPS725->Super90ClientPawn=Local725;OwnerPS725->Super90PredictedShots.Add({2,Factory.InstanceId,2});
Ack725.Acknowledged=1;OwnerPS725->ClientSuper90Ammo_Implementation(Ack725);
Check(Model->FindItem(Factory.InstanceId)->Magazine==0,TEXT("outstanding paired prediction replayed once"));
Ack725.Acknowledged=2;Ack725.Rejected=true;OwnerPS725->ClientSuper90Ammo_Implementation(Ack725);
Check(Model->FindItem(Factory.InstanceId)->Magazine==2&&OwnerPS725->Super90PredictedShots.IsEmpty(),TEXT("rejected pair refunded"));
Ack725.SourcePawn=Remote725;Mag725.Count=0;OwnerPS725->ClientSuper90Ammo_Implementation(Ack725);
Check(Model->FindItem(Factory.InstanceId)->Magazine==2,TEXT("old life cannot overwrite owner"));
auto Report725=MakeShared<FJsonObject>();
Report725->SetNumberField(TEXT("checks"),Rows.Num());Report725->SetNumberField(TEXT("failures"),Failures);
Report725->SetArrayField(TEXT("results"),Rows);
FString Json725;FJsonSerializer::Serialize(Report725,TJsonWriterFactory<>::Create(&Json725));
const FString Path725=FPaths::ProjectDir()/TEXT("Work/AutumnPheasant_20261227/Closeout_R1/authority.json");
IFileManager::Get().MakeDirectory(*FPaths::GetPath(Path725),true);
const bool Saved725=FFileHelper::SaveStringToFile(Json725,*Path725,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
Model->CurrentPawn.Reset();Shadow725->CurrentPawn.Reset();
for(TActorIterator<AActor> It(World);It;++It)if(It->HasActorBegunPlay())
{
    It->RouteEndPlay(EEndPlayReason::Quit);
    TInlineComponentArray<UActorComponent*> Components;It->GetComponents(Components);
    for(auto* Component:Components)if(Component->HasBegunPlay())Component->EndPlay(EEndPlayReason::Quit);
}
GI->Shutdown();GEngine->DestroyWorldContext(World);World->DestroyWorld(false);GI->RemoveFromRoot();
FCommandLine::Set(*Original);
return Failures||!Saved725?1:0;
