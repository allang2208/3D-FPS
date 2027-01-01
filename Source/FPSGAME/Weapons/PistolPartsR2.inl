// This branch is entered only on a disposable PistolBody commandlet profile.
// No refit transaction is committed and no player's save is used.
FString AuditFile,Payload;
TSharedPtr<FJsonObject> Plan;
auto* Shop=GI->GetSubsystem<UGunsmithSystem>();
auto* Dual=Pawn->DualPistols.Get();
if(!Shop||!Dual||!FParse::Value(*Params,TEXT("PistolPartsPlan="),AuditFile)||
   !FFileHelper::LoadFileToString(Payload,*AuditFile)||
   !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Payload),Plan)||
   !Plan||!Plan->HasTypedField<EJson::Array>(TEXT("cases")))
{
    Check(TEXT("Missing loadout plan"),false);
}
else
{
    const auto Apply=[&](const FColdSteelProfile& Next)
    {
        Pawn->CancelOffhandReload();
        Dual->InterruptActions();
        const auto HasBook=[](const FColdSteelProfile& P)
        {
            return P.Items.ContainsByPredicate([](const auto& I){return I.Place==1&&ColdSteelInventory::IsAlchemySpellbook(I);});
        };
        const bool BookChanged=HasBook(Next)||HasBook(Model->Current);
        Model->Current=Next;
        Pawn->ApplyColdSteelProfile(Model);
        // A direct profile fixture does not broadcast the inventory change on its own.
        if(BookChanged)Model->NotifyChanged();
        FlushAsyncLoading();
        Dual->InterruptActions();
        Pawn->WeaponState=EAKMWeaponState::Idle;
        Pawn->ActiveActionAnimation=nullptr;
        Pawn->bIsSprinting=false;
        Pawn->bIsAiming=false;
        Pawn->UpdateActionPose(0.f);
        if(Dual->IsActive())
        {
            for(int32 Hand=Dual->IsPair()?0:1;Hand<2;++Hand)
            {
                if(!Dual->Hand(Hand).Mesh||!Dual->Hand(Hand).Anim)continue;
                Dual->Pose(Hand,0.f);TickPose(Dual->Hand(Hand).Mesh.Get());
            }
        }
    };
    const auto View=[&](int32 Side)->USkeletalMeshComponent*
    {
        if(Side==1)return Dual->IsActive()?Dual->Hand(1).Mesh.Get():nullptr;
        return Dual->IsPair()?Dual->Hand(0).Mesh.Get():Pawn->HasInventoryWeapon()?Pawn->AKMViewmodel.Get():nullptr;
    };
    const auto Attached=[&](int32 Side)
    {
        TArray<FString> Paths;
        if(auto* Rig=View(Side))
        {
            TArray<USceneComponent*> Children;Rig->GetChildrenComponents(true,Children);
            for(auto* Child:Children)
                if(auto* Mesh=Cast<UStaticMeshComponent>(Child);IsValid(Mesh)&&Mesh->GetStaticMesh()&&Mesh->IsVisible())
                    Paths.AddUnique(Mesh->GetStaticMesh()->GetPathName());
        }
        Paths.Sort();return Paths;
    };
    const auto MeshPath=[&](int32 Side)
    {
        auto* Mesh=View(Side);
        return Mesh?GetPathNameSafe(Mesh->GetSkeletalMeshAsset()):FString();
    };
    const auto Partner=[&](const FColdSteelItem* Primary,const FColdSteelItem* Off)->bool
    {
        if(Primary && ColdSteelInventory::IsAlchemySpellbook(*Primary))
        {
            auto* B=Pawn->FindComponentByClass<USpellbookComponent>();
            return B && B->IsMainHandEquipped() && !Dual->IsActive();
        }
        if(Off&&ColdSteelInventory::IsShield(*Off))
        {
            auto* S=Pawn->FindComponentByClass<UOffhandShieldComponent>();
            return S&&S->IsEquipped()&&Model->ActiveShield()&&Model->ActiveShield()->InstanceId==Off->InstanceId;
        }
        if(Off&&ColdSteelInventory::IsAlchemySpellbook(*Off))return Pawn->HasOffhandSpellbook();
        if(Off&&ColdSteelInventory::IsWoodenTorch(*Off))
        {
            auto* T=Pawn->FindComponentByClass<UWoodenTorchComponent>();
            return T&&T->HoldsLeft()&&T->LeftInstance()==Off->InstanceId;
        }
        if(Off&&ColdSteelInventory::UsesKukriMoveset(*Off))
        {
            auto* K=Pawn->FindComponentByClass<UOffhandKukriComponent>();
            return K&&K->IsEquipped();
        }
        if(Primary&&ColdSteelInventory::IsWoodenTorch(*Primary))
        {
            auto* T=Pawn->FindComponentByClass<UWoodenTorchComponent>();
            return T&&T->HoldsRight()&&(Dual->IsOffhandOnly()&&!Dual->IsTwoHandedLone());
        }
        if(Primary&&ColdSteelInventory::IsStaff(*Primary))
        {
            auto* S=Pawn->FindComponentByClass<UStaffWeaponComponent>();
            return S&&S->IsEquipped()&&(Dual->IsOffhandOnly()&&!Dual->IsTwoHandedLone());
        }
        if(Primary&&ColdSteelInventory::UsesKukriMoveset(*Primary))
        {
            auto* K=Pawn->FindComponentByClass<UKukriWeaponComponent>();
            return K&&K->IsEquipped()&&Dual->IsMeleePair();
        }
        return true;
    };
    int32 Index=0;uint32 Serial=100;
    for(const auto& Entry:Plan->GetArrayField(TEXT("cases")))
    {
        const auto Job=Entry->AsObject();
        const FString Label=Job->GetStringField(TEXT("case_id"));
        const FString Combination=Job->GetStringField(TEXT("pair"));
        const FString Slot=Job->GetStringField(TEXT("slot"));
        const FString Part=Job->GetStringField(TEXT("part"));
        const FString Skin=Job->GetStringField(TEXT("body"));
        const int32 Side=int32(Job->GetNumberField(TEXT("side")));
        const bool Base=Slot.IsEmpty();
        const FString Prefix=FString::Printf(TEXT("%04d/%s/%s/%d/%s/"),Index,*Label,*Combination,Side,*Skin);
        ++Index;
        const int32 Active=Base?6:(Index%2?6:9),Aux=Active==6?8:11;
        FColdSteelProfile OriginalProfile=Seed;OriginalProfile.ActiveWeaponSlot=Active;
        const auto Row=MakeShared<FJsonObject>();
        Row->SetStringField(TEXT("case"),Label);Row->SetStringField(TEXT("pair"),Combination);
        Row->SetStringField(TEXT("part"),Part);Row->SetStringField(TEXT("skin"),Skin);
        Row->SetNumberField(TEXT("side"),Side);Row->SetNumberField(TEXT("active"),Active);
        const int32 Before=Failures;
        for(int32 Hand=0;Hand<2;++Hand)
        {
            const FString Id=Job->GetStringField(Hand?TEXT("off"):TEXT("main"));
            if(Id.IsEmpty())continue;
            auto Item=Model->CreateItem(Id);Item.Cell=Hand?Aux:Active;Item.Place=1;
            if(ColdSteelInventory::IsDualPistol(Item)){Item.Magazine=Hand?3:2;Item.VirtualMagazineAmmo=0;}
            Check(Prefix+TEXT("slot compatible"),ColdSteelInventory::CanEquip(Item,Item.Cell));
            OriginalProfile.Items.Add(Item);
        }
        Check(Prefix+TEXT("carried ammo"),PistolCheckR2::SeedReserves(Model,OriginalProfile,100));
        const bool MarkerTest=Part==SmartMarkerLauncher::Id && FParse::Param(*Params,TEXT("MarkerCycle"));
        if(MarkerTest)
        {
            Check(Prefix+TEXT("two markers in carried stock"),ColdSteelInventory::Insert(OriginalProfile.Items,Model->CreateItem(TEXT("g18_pulse_marker"),2)));
        }
        auto Trial=OriginalProfile;
        const int32 Cell=Side?Aux:Active;
        const auto Find=[&](FColdSteelProfile& P){return P.Items.FindByPredicate([&](const FColdSteelItem& I){return I.Place==1&&I.Cell==Cell;});};
        if(!Base)
        {
            auto* Item=Find(Trial);
            if(!Item||!Shop->Option(Item->Definition,Slot,Part))
            {Check(Prefix+TEXT("missing host or option"),false);Row->SetBoolField(TEXT("ok"),false);Observations.Add(MakeShared<FJsonValueObject>(Row));continue;}
            TSharedPtr<FJsonObject> Data;
            FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item->Data),Data);
            if(!Data)Data=MakeShared<FJsonObject>();
            auto Selected=MakeShared<FJsonObject>();
            if(!Skin.IsEmpty()&&Skin!=TEXT("false"))Selected->SetStringField(TEXT("body"),Skin);
            Selected->SetStringField(Slot,Part);
            Data->SetObjectField(TEXT("gunsmith_parts"),Selected);Data->SetNumberField(TEXT("gunsmith_version"),1);
            Item->Data.Reset();FJsonSerializer::Serialize(Data.ToSharedRef(),TJsonWriterFactory<>::Create(&Item->Data));
            if(Shop->IsStaff(Item->Definition))*Item=ColdSteelStaff::Resolve(*Item);
            const auto Parts=Shop->Installed(*Item);
            Check(Prefix+TEXT("resolved item"),Parts.FindRef(Slot)==Part);
            if(!Skin.IsEmpty()&&Skin!=TEXT("false"))Check(Prefix+TEXT("receiver retained"),Parts.FindRef(TEXT("body"))==Skin);
            const auto Stats=Shop->Calculate(Item->Definition,Parts);
            Check(Prefix+TEXT("stats applied"),Stats.ActiveParts>0&&FMath::IsFinite(Stats.Interval));
            Row->SetNumberField(TEXT("active_parts"),Stats.ActiveParts);
            if(Part==FullAutoTrigger::Part)
            {
                const bool Installed=FullAutoTrigger::Installed(Item->Definition,Parts);
                Check(Prefix+TEXT("automatic default"),Installed&&FullAutoTrigger::Automatic(*Item,Installed));
                auto Copy=*Item;
                Data->SetStringField(FullAutoTrigger::ModeKey,TEXT("semi"));
                Copy.Data.Reset();FJsonSerializer::Serialize(Data.ToSharedRef(),TJsonWriterFactory<>::Create(&Copy.Data));
                Check(Prefix+TEXT("instance selector"),!FullAutoTrigger::Automatic(Copy,Installed)&&FullAutoTrigger::Automatic(*Item,Installed));
                if(DesertEagleFerro::IsInstalledParts(Item->Definition,Parts))
                {
                    auto Cannon=*Item;
                    const bool bSingleSelected=DesertEagleFerro::SetSingle(Cannon,true)&&DesertEagleFerro::SingleSelected(Cannon);
                    Check(Prefix+TEXT("hand cannon single shot"),bSingleSelected&&!FullAutoTrigger::Automatic(Cannon,Installed&&!bSingleSelected));
                }
            }
        }
        Apply(Trial);
        const auto* Main=Model->Equipped(Active);
        const auto* Off=Model->Equipped(Aux);
        const bool MainGun=Main&&ColdSteelInventory::IsDualPistol(*Main);
        const bool OtherGun=Off&&ColdSteelInventory::IsDualPistol(*Off);
        const bool MainBook=Main&&ColdSteelInventory::IsAlchemySpellbook(*Main);
        const bool Pair=MainGun&&OtherGun;
        Check(Prefix+TEXT("partner active"),Partner(Main,Off));
        Check(Prefix+TEXT("carrier"),Pawn->IsDualWieldingPistols()==Pair&&Pawn->HasOffhandPistol()==(OtherGun&&!MainBook));
        if(MainGun)Check(Prefix+TEXT("active gun"),Pawn->GetActiveWeaponInstance()==Main->InstanceId);
        if(OtherGun&&!MainBook&&Dual->IsActive())
        {
            for(int32 H=Pair?0:1;H<2;++H)
            {
                const auto& V=Dual->Hand(H);const auto* Equipped=H?Off:Main;
                const bool Match=Equipped&&V.Item.InstanceId==Equipped->InstanceId&&V.Rounds==Equipped->Magazine;
                Check(Prefix+FString::Printf(TEXT("hand %d bound"),H),Match&&V.Mesh&&V.Anim&&V.Clips.FindRef(TEXT("fire"))&&V.Clips.FindRef(TEXT("idle")));
                if(!Base&&H==Side)Check(Prefix+TEXT("instance modification"),Shop->Installed(V.Item).FindRef(Slot)==Part);
                if(!Base&&H!=Side&&Equipped)Check(Prefix+TEXT("opposite unchanged"),Shop->Installed(V.Item).FindRef(Slot)!=Part);
                if(V.Mesh)Check(Prefix+TEXT("muzzle"),V.Mesh->DoesSocketExist(TEXT("WPN_SOCKET_Muzzle")));
                if(!Base&&H==Side&&Slot==TEXT("reload_device"))Check(Prefix+TEXT("loader selected"),V.Speedloader);
                if(!Base&&H==Side&&Part==TEXT("legendary_full_auto_trigger"))
                    Check(Prefix+TEXT("selector by instance"),V.SelectableAutomatic==!(DesertEagleFerro::IsInstalledParts(V.Item.Definition,Shop->Installed(V.Item))&&DesertEagleFerro::SingleSelected(V.Item)));
            }
            if(Pair)Check(Prefix+TEXT("distinct hands"),View(0)&&View(1)&&View(0)!=View(1)&&Main->InstanceId!=Off->InstanceId);
        }
        Row->SetStringField(TEXT("right"),MeshPath(0));Row->SetStringField(TEXT("left"),MeshPath(1));
        if(!Base)
        {
            const auto* Equipped=Model->Equipped(Cell);
            Check(Prefix+TEXT("active option"),Equipped&&Shop->Installed(*Equipped).FindRef(Slot)==Part);
            Row->SetStringField(TEXT("children"),FString::Join(Attached(Side),TEXT("|")));
            if(Slot==TEXT("tactical"))
            {
                auto* Mesh=View(Side);
                if(Part==SmartMarkerLauncher::Id)
                {
                    const auto* Port=SmartMarkerLauncher::On(Mesh);
                    Check(Prefix+TEXT("marker port"),Port&&Port->GetStaticMesh()&&Port->GetComponentTransform().IsValid());
#if __has_include("G18HuntComponent.h")
                    if(Pawn->Hunt)Check(Prefix+TEXT("marker selector"),Pawn->Hunt->FireModes(Side).bLauncher);
                    else Check(Prefix+TEXT("missing marker controller"),false);
#else
                    Check(Prefix+TEXT("marker selector requires G18HuntComponent"),false);
#endif
                }
                else
                {
                    TArray<USceneComponent*> Children;
                    if(Mesh)Mesh->GetChildrenComponents(true,Children);
                    bool Matched=false;
                    for(auto* Child:Children)
                    {
                        auto* M=Cast<UStaticMeshComponent>(Child);
                        if(!M||!M->IsVisible()||!M->GetStaticMesh()||!M->DoesSocketExist(TEXT("Emitter"))||!M->DoesSocketExist(TEXT("AimGuide")))continue;
                        const FString Name=M->GetStaticMesh()->GetName();
                        const TCHAR* Expected=Part==TEXT("laser")?TEXT("SM_RL01_"):Part==TEXT("flashlight")?TEXT("SM_FL01_"):TEXT("SM_BL01_");
                        if(!Name.StartsWith(Expected))continue;
                        const FVector Origin=M->GetSocketLocation(TEXT("Emitter")),Ray=M->GetSocketLocation(TEXT("AimGuide"))-Origin;
                        Matched=!Origin.ContainsNaN()&&!Ray.ContainsNaN()&&Ray.Size()>.001;
                        Row->SetStringField(TEXT("origin"),Origin.ToString());Row->SetStringField(TEXT("direction"),Ray.GetSafeNormal().ToString());
                    }
                    Check(Prefix+TEXT("tactical emitter and axis"),Matched);
                }
            }
        }
        if(Base && !MainBook)
        {
            Body->DisplayState=Body->SampleLocalState();Body->CaptureEquipment();
            if(Pair)
            {
                auto Packet=Body->SampleLocalState();
                Body->CaptureMotion(Packet);Packet.PresentationSampledAt=Body->ServerClock();
                Body->AcceptBodyPresentation(Packet,++Serial);
                const auto Received=Body->SampleRemoteAuthorityState();
                Check(Prefix+TEXT("remote identity"),Received.bDual&&Received.WeaponInstance==Main->InstanceId&&Received.OffhandInstance==Off->InstanceId);
                Check(Prefix+TEXT("two world rigs"),Body->MotionBindings.Num()==2);
            }
        }
        if(MainGun&&!OtherGun&&Off)
        {
            const FString OffId=Off->InstanceId;
            Check(Prefix+TEXT("lower gate"),Pawn->TryBeginOffhandReload()&&Pawn->IsOffhandReloadTransition()&&Pawn->OffhandReload.Offhand==OffId);
            Row->SetNumberField(TEXT("lower"),Pawn->OffhandReload.LowerDuration);
            Pawn->OffhandReload.StartedAt-=Pawn->OffhandReload.LowerDuration+.01;
            if(Base)
            {
                // Move only this fixture's clocks. The same input, insertion, and recovery handlers as in play own the changes.
                const FString MainId=Main->InstanceId;
                const int32 BeforeMag=Main->Magazine;
                const FString AmmoId=Model->AmmoDefinitionFor(*Main);
                const int64 StartReserve=Model->PouchCount(AmmoId);
                Pawn->AdvanceOffhandReload();
                Check(Prefix+TEXT("reload after lower"),Pawn->IsReloading()&&Pawn->OffhandReload.Phase==EOffhandReloadPhase::Reload);
                if(Pawn->IsReloading())
                {
                    const float Duration=Pawn->WeaponStateDuration;
                    for(int32 Step=1;Step<=20 && Pawn->IsReloading();++Step)
                    {
                        Pawn->WeaponStateElapsed=Duration*Step/20.f;
                        Pawn->WeaponActionStartedAt=World->GetTimeSeconds()-Pawn->WeaponStateElapsed;
                        if(!Pawn->AdvanceReloadStages())break;
                    }
                    if(Pawn->IsReloading())Pawn->FinishReload();
                }
                const auto* After=Model->FindItem(MainId);
                Check(Prefix+TEXT("real insertion and reserve"),After&&After->Magazine>BeforeMag&&After->Magazine<=Pawn->MagazineCapacity&&
                    StartReserve-Model->PouchCount(AmmoId)==After->Magazine-BeforeMag);
                Row->SetNumberField(TEXT("inserted"),After?After->Magazine-BeforeMag:-1);
            }
            else Pawn->ReturnOffhandAfterReload();
            Check(Prefix+TEXT("return gate"),Pawn->GetOffhandReloadPhase()==EOffhandReloadPhase::Raise);
            Row->SetNumberField(TEXT("raise"),Pawn->OffhandReload.RaiseDuration);
            Pawn->OffhandReload.StartedAt-=Pawn->OffhandReload.RaiseDuration+.01;
            Pawn->AdvanceOffhandReload();
            Check(Prefix+TEXT("same offhand restored"),!Pawn->IsOffhandReloadActive()&&Model->Equipped(Aux)&&Model->Equipped(Aux)->InstanceId==OffId);
        }
        if(Base)
        {
            auto Alternate=Trial;Alternate.ActiveWeaponSlot=Active==6?9:6;Apply(Alternate);
            Check(Prefix+TEXT("empty set"),!Dual->IsActive()&&!Pawn->IsLoneOffhandPistol()&&!Pawn->IsOffhandReloadActive());
            if(!MainGun&&Job->GetStringField(TEXT("main")).IsEmpty())
            {
                auto Blocked=Trial;
                auto Tool=Model->CreateItem(TEXT("tool_pickaxe"));Tool.Place=1;Tool.Cell=Active;Blocked.Items.Add(Tool);
                Apply(Blocked);
                Check(Prefix+TEXT("tool blocks pistol"),Model->ActiveProductionTool()&&!Dual->IsActive()&&!Pawn->IsLoneOffhandPistol());
            }
            Apply(Trial);
            Check(Prefix+TEXT("group restored"),Partner(Model->Equipped(Active),Model->Equipped(Aux))&&Pawn->HasOffhandPistol()==(OtherGun&&!MainBook));
        }
        else
        {
#if __has_include("G18HuntComponent.h")
            if(MarkerTest && Pawn->Hunt)
            {
                const auto* Shooter=Model->Equipped(Cell);
                const FString FiringInstance=Shooter?Shooter->InstanceId:FString();
                const int32 PriorMagazine=Shooter?Shooter->Magazine:-1;
                const auto Stock=[&]()
                {
                    int64 Count=0;
                    for(const auto& I:Model->Items())if(I.Definition==TEXT("g18_pulse_marker")&&I.Place==0)Count+=I.Count;
                    return Count;
                };
                const auto AdvanceFeed=[&](int32 Frames)
                {
                    for(int32 F=0;F<Frames;++F)
                    {
                        ++GFrameCounter;
                        // RunPistolBodyReview suspends pawn ticking. Advance the real staff
                        // action clock that runs before the game's camera pass.
                        if(!Pawn->IsActorTickEnabled())
                            if(auto* HeldStaff=Pawn->FindComponentByClass<UStaffWeaponComponent>();HeldStaff&&HeldStaff->IsEquipped())
                                HeldStaff->AdvanceActionBeforeCamera(1.f/30.f);
                        World->Tick(LEVELTICK_All,1.f/30.f);
                    }
                };
                AdvanceFeed(3);
                int32 GateFrames=0;
                while(GateFrames<180 && (Pawn->IsSwitchingWeapon() || Dual->IsEquipping() || Pawn->IsSprinting() ||
                    (Side==1 && Pawn->IsCastBlockingLeftHandAction()) || Pawn->IsChoosingAmmo() || Pawn->IsTraversing()))
                {
                    AdvanceFeed(1);
                    ++GateFrames;
                }
                Row->SetNumberField(TEXT("gate_frames"),GateFrames);
                Row->SetBoolField(TEXT("blocked_cast"),Pawn->IsCastBlockingLeftHandAction());
                Row->SetBoolField(TEXT("blocked_equip"),Dual->IsEquipping());
                Row->SetBoolField(TEXT("switching"),Pawn->IsSwitchingWeapon());
                Check(Prefix+TEXT("switch completed before marker input"),!Pawn->IsSwitchingWeapon());
                const bool Toggle=Pawn->Hunt->Toggle(Side);
                Check(Prefix+TEXT("entered marker feed"),Toggle);
                int64 Remainder=0;bool Chambered=false;
                for(int32 F=0;F<180 && !Chambered;++F)
                {
                    AdvanceFeed(1);
                    Pawn->Hunt->MarkerStock(Side,Remainder,Chambered);
                }
                Check(Prefix+TEXT("one round seated with no debit"),Chambered&&Remainder==1&&Stock()==2);
                // Seating reserves a marker. The independent hand needs a different
                // amount of time for closing and recovery on each pistol family.
                FG18AmmoView Feed;
                int32 ReadyFrames=0;
                while(ReadyFrames<180 && !((Pawn->Hunt->ReadFeed(Side,Feed)) && !Feed.Loading && Feed.Chamber==1))
                {
                    AdvanceFeed(1);
                    ++ReadyFrames;
                }
                Row->SetNumberField(TEXT("return_frames"),ReadyFrames);
                Row->SetStringField(TEXT("feed_state"),Feed.State);
                Row->SetBoolField(TEXT("launcher_present"),Pawn->Hunt->FireModes(Side).bLauncher);
                Check(Prefix+TEXT("seated and returned"),ReadyFrames<180 && Chambered);
                bool Held=true;
                const bool Fired=Chambered && Pawn->Hunt->FireMarker(FiringInstance,View(Side),Held);
                AdvanceFeed(3);
                const auto* Post=Model->FindItem(FiringInstance);
                Check(Prefix+TEXT("marker paid exactly once without firearm ammo"),Fired&&Stock()==1&&Post&&Post->Magazine==PriorMagazine&&!Pawn->Hunt->AwaitingMarker(FiringInstance));
                Row->SetNumberField(TEXT("remaining_markers"),double(Stock()));
            }
#else
            if(MarkerTest)Check(Prefix+TEXT("marker cycle requires G18HuntComponent"),false);
#endif
            const auto* Raw=Find(OriginalProfile);
            const FString OriginalId=Raw?Raw->InstanceId:FString();
            const FString Factory=Raw?Shop->Installed(*Raw).FindRef(Slot):FString();
            Apply(OriginalProfile);
            const auto* Restored=Model->Equipped(Cell);
            Check(Prefix+TEXT("factory restored"),Restored&&Restored->InstanceId==OriginalId&&Shop->Installed(*Restored).FindRef(Slot)==Factory);
            Row->SetStringField(TEXT("after"),FString::Join(Attached(Side),TEXT("|")));
            if(Dual->IsActive() && (Side==1||Dual->IsPair()) && Restored && ColdSteelInventory::IsDualPistol(*Restored))
            {
                const auto& CurrentHand=Dual->Hand(Side);
                Check(Prefix+TEXT("no stale hand recipe"),CurrentHand.Item.InstanceId==OriginalId && Shop->Installed(CurrentHand.Item).FindRef(Slot)==Factory);
            }
            Row->SetStringField(TEXT("restored_mesh"),MeshPath(Side));
            if(Slot==TEXT("tactical")&&Part==SmartMarkerLauncher::Id)
                Check(Prefix+TEXT("marker detached"),!SmartMarkerLauncher::On(View(Side)));
        }
        Row->SetBoolField(TEXT("ok"),Failures==Before);
        Observations.Add(MakeShared<FJsonValueObject>(Row));
    }
    Check(TEXT("nonempty trials"),Index>0,Index);
}
