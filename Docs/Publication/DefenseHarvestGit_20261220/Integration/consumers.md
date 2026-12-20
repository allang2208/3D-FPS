# 共用宿主接入片段

这些片段针对开发机的拆分版宿主。标题给出源文件名和当时的行号，按函数及上下文合入。片段可能位于函数内部，不能整页直接编译。完整的独立单元及可应用补丁另见[发布说明](../README.md)。

## Source/FPSGAME/Characters/FPSPlayerBodyGunEffects.cpp

第三人称音效、枪声变体及曳光优先级

第 243–243 行

```cpp
            LongGunAudio::AppendReloadPaths(C->ActiveInventoryWeaponDefinition,Parts,Paths);
```

第 331–343 行

```cpp
            ?Gunsmith->Installed(*Item):TMap<FString,FString>();
        EWeaponTracerStyle Style=Item && Item->InstanceId==E.Instance && Gunsmith && W.GunDefinition==FName(*Item->Definition)
            ?WeaponTracerStyle::FromParts(Item->Definition,InstalledParts):EWeaponTracerStyle::Standard;
        if(Style==EWeaponTracerStyle::Standard && Item && M4EnergyAccelerator::IsInstalledParts(Item->Definition,InstalledParts))
            if(const auto* Energy=Pawn?Pawn->FindComponentByClass<UM4EnergyAcceleratorComponent>():nullptr; Energy && Energy->IsSemiAutoMode())
                Style=EWeaponTracerStyle::EMRail;
        if(Style==EWeaponTracerStyle::Standard && Item && HK416HeavyHydraulic::IsInstalledParts(Item->Definition,InstalledParts))
            if(const auto* HeavyHyd=Pawn?Pawn->FindComponentByClass<UHK416HeavyHydraulicComponent>():nullptr; HeavyHyd && HeavyHyd->IsHeavyPierceActive())
                Style=EWeaponTracerStyle::EMRail;
        E.RedRidgeBeam.BeamStyle=static_cast<uint8>(Style);
        E.RedRidgeBeam.bPresent=E.Kind==EFPSGunEvent::Shot && E.Hand==0 && WeaponTracerStyle::IsBeam(Style)
            && !E.RedRidgeBeam.Position.ContainsNaN()
            && FVector::DistSquared(E.RedRidgeBeam.Position,Pawn->GetPawnViewLocation())<=FMath::Square(Reach);
```

第 454–458 行

```cpp
    TArray<FSoftObjectPath> Assets;
    // Keep the owner's take in the network allow-list, but preload only
    // its spatial counterpart on receivers. Handling paths pass through.
    for(const auto& S:W.GunSounds)
        Assets.AddUnique(LongGunAudio::WorldPath(W.GunDefinition,S.ToSoftObjectPath()));
```

第 508–512 行

```cpp
            SoundRef=E.bSuppressed&&!B.Definition.GunSuppressedSound.IsNull()?B.Definition.GunSuppressedSound:B.Definition.GunFireSound;
        if(!PistolBodyAudio::Allows(B.Definition,SoundRef,Shot))return true;
        if(Shot && !SoundRef.IsNull())
            SoundRef=TSoftObjectPtr<USoundBase>(LongGunAudio::WorldPath(B.Definition.GunDefinition,SoundRef.ToSoftObjectPath()));
        auto* Sound=SoundRef.Get();if(!SoundRef.IsNull()&&!Sound)return false;
```

第 548–554 行

```cpp
        const float Offset=Shot?0.f:E.StartTime;
        if(Offset>=Sound->GetDuration())return true;
        FSoundAttenuationSettings Settings;
        LongGunAudio::SpatialSettings(Settings,Shot,E.bSuppressed);
        if(Shot)
        {
            // Reuse a 4-voice rotating pool per remote hand -> ZERO NewObject<UAudioComponent> +
```

第 592–594 行

```cpp
    FFPSGunEvent E;E.Instance=Instance;E.SentAt=FiredAt;E.bAiming=Aiming;E.bSuppressed=Suppressed;
    E.PumpRate=PumpRate;E.Volume=LongGunAudio::TubeShotGain(Suppressed);QueueGunEvent(E);
}
```

## Source/FPSGAME/FPSGAMECharacterAssetsAudio.cpp

第一人称机械声时间点和音量

第 199–210 行

```cpp
    TArray<LongGunAudio::FCue> Cues;
    if (UsesOdenMotion())
        ASH12Oden::Cues(CueRole,[&](FString Path,float Time,float Gain)
        { Cues.Add({LongGunAudio::Asset(MoveTemp(Path)),Time,Gain}); });
    else LongGunAudio::MW19Cues(UsesMW19AKMMotion(),CueRole,Cues);
    for(const auto& Entry:Cues)
    {
        MechanicalCueTimes.Add(Entry.Time/SafeRate);
        MechanicalCueSounds.Add(GetCachedMechanicalSound(Entry.Path.ToString()));
        MechanicalCueGains.Add(Entry.Gain);
    }
}
```

第 330–330 行

```cpp
        Body->ReportGunMechanical(0,Sound,Volume*LongGunAudio::MechanicalGain(ActiveInventoryWeaponDefinition),StartTime);
```

## Source/FPSGAME/FPSGAMECharacterFiring.cpp

长枪开火、枪声变体与特殊曳光

第 393–393 行

```cpp
    const float WeaponAudioGain = IsRSH12Weapon()?1.f:LongGunAudio::Gain(ActiveInventoryWeaponDefinition);
```

第 515–520 行

```cpp
    const EWeaponTracerStyle BeamStyle = (bEnergySemiDischarge || bHeavyPierceShot)
        ? EWeaponTracerStyle::EMRail
        : WeaponTracerStyle::FromMesh(FName(*ActiveInventoryWeaponDefinition),AKMViewmodel);
    const bool bRedRidgeShot=BeamStyle==EWeaponTracerStyle::RedRidge;
    const bool bBeamShot=WeaponTracerStyle::IsBeam(BeamStyle);
    if (BeamStyle==EWeaponTracerStyle::Amethyst)
```

第 636–646 行

```cpp
    {
        const bool bMW19LastUnSuppressed = UsesMW19RifleMotion() && !IsMuzzleSuppressed() && MagazineAmmo == 0 && !MW19FireLastVariants.IsEmpty();
        const auto& ActiveVariants = bMW19LastUnSuppressed ? MW19FireLastVariants : RifleVariants;
        const int32 Variant=LongGunAudio::Pick(ActiveVariants.Num(),LastRifleFireVariant);
        // Overlapping short recording tails survive the next shot; concurrency bounds burst buildup.
        ShotSound=ActiveVariants[Variant];
        if(IsG18Weapon())
        {
            if(bIsAiming)
            {
                const auto& Take=IsMuzzleSuppressed()?G18X13Audio::SupADS01:G18X13Audio::FireADS01;
```

第 659–666 行

```cpp
                    FMath::Max(0.f,1.f-1.f/FMath::Max(.01f,ShotAnimationRate))/30.f);
            }
        }
        ReplicatedShotSound=ShotSound;
        ShotPitch=LongGunAudio::Pitch(ActiveInventoryWeaponDefinition);
        UGameplayStatics::PlaySound2D(this, ShotSound, AKMSource::FireVolume * WeaponAudioGain,
            ShotPitch, 0.0f, RifleFireConcurrency, this);
        // Each MW19 Fire / FireSup / FireLast asset is mastered as a single cohesive stereo one-shot;
```

## Source/FPSGAME/FPSGAMECharacterInitialization.cpp

装备武器时装入共用长枪声库

第 781–795 行

```cpp
    LongGunAudio::FBank EquippedShots;
    const bool bLongGunAudio=LongGunAudio::Resolve(ActiveInventoryWeaponDefinition,EquippedShots);
    FireSound=bLongGunAudio?nullptr:LoadAKMSound(TEXT("S_AKM_Fire"));
    if(IsRSH12Weapon())FireSound=LoadObject<USoundBase>(nullptr,*RSH12WeaponAssets::SoundPath(TEXT("Fire")));
    RevolverSpeedloaderSounds.Reset();
    if (bUseDanWesson715)
        for (const auto& Cue : DanWesson715WeaponAssets::SpeedloaderSoundCues)
            RevolverSpeedloaderSounds.Add(LoadObject<USoundBase>(nullptr, *DanWesson715WeaponAssets::SpeedloaderSoundPath(Cue.Name)));
    RifleFireVariants.Reset();
    RifleSuppressedVariants.Reset();
    LastRifleFireVariant = INDEX_NONE;
    const bool bM249Audio=M249WeaponAssets::Matches(AKMViewmodel);
    if(bLongGunAudio)
    {
        EquippedShots.Bind(FireSound,SuppressedFireSound,RifleFireVariants,RifleSuppressedVariants,MW19FireLastVariants);
```

## Source/FPSGAME/FPSGAMECharacterProfile.cpp

弹速、有效射程和开火间隔

第 483–488 行

```cpp
            WeaponHandling=Stats.Handling;BallisticRecoilScale=FWeaponHandling::ReferenceBallisticScale*WeaponHandling.RecoilScale;
            HipSpreadMultiplier=FMath::Max(0.f,static_cast<float>(Stats.Spread));
            const auto Flight=ColdSteelWeaponStats::Flight(Stats,Profile->AmmoRangeMultiplier(*I),Defaults->TraceDistance);
            ProjectileSpeedCM=Flight.SpeedCM;
            EffectiveWeaponRangeCM=Flight.EffectiveRangeCM;
            TraceDistance=Flight.TraceDistance;
```

第 519–522 行

```cpp
    ReloadDuration=ColdSteelWeaponStats::Reload(I,Profile,ReloadDuration);
    EmptyReloadDuration=ColdSteelWeaponStats::Reload(I,Profile,EmptyReloadDuration);
    BurstRecoverySeconds=ColdSteelWeaponStats::Interval(I,Profile,BurstRecoverySeconds);
    FireInterval=ColdSteelWeaponStats::Interval(I,Profile,FireInterval);
```

## Source/FPSGAME/FPSGAMECharacterReloadInput.cpp

装填声轨与枪械配件

第 352–364 行

```cpp
    {
        TMap<FString,FString> Parts;
        Parts.Add(TEXT("magazine"),bDrumInstalled?FString(TEXT("large_drum")):MagazineAttachmentId);
        TArray<LongGunAudio::FCue> Cues;
        LongGunAudio::ReloadCues(ActiveInventoryWeaponDefinition,Parts,bPendingEmptyReload,Cues);
        for(const auto& Cue:Cues)
        {
            const bool bSourceClock=bUsingM4Infima||HasLMG201ClothBox();
            MechanicalCueTimes.Add(bSourceClock?Cue.Time:ReloadRuntimeTime(Cue.Time));
            MechanicalCueSounds.Add(GetCachedMechanicalSound(Cue.Path.ToString()));
        }
    }
    if (bUsingM4Infima)
```

## Source/FPSGAME/FPSGAMEPlayerController.cpp

玩家选择、鼠标接管、拆除与抽屉会话

第 1026–1031 行

```cpp
    if(SmartTurretDrawer.IsValid())
    {
        if(Params.Event==IE_Pressed&&(Params.Key==EKeys::Escape||Params.Key==EKeys::E))
            SmartTurretDrawer->RequestClose();
        return Params.Event==IE_Released?Super::InputKey(Params):true;
    }
```

第 1129–1133 行

```cpp
        if(Params.Key==EKeys::MouseScrollUp||Params.Key==EKeys::MouseScrollDown)
        {
            if(ColdSteelHUD && ColdSteelHUD->HandleGateMenuScroll(Params.Key==EKeys::MouseScrollUp?-1:1))return true;
            if(auto* C=Cast<AFPSGAMECharacter>(GetPawn());C&&C->AdjustOpticMagnification(Params.Key==EKeys::MouseScrollUp?.5f:-.5f))return true;
        }
```

第 1161–1164 行

```cpp
            if(!UHorseRiderComponent::IsRiding(GetPawn()) && ColdSteelHUD && ColdSteelHUD->IsGateActionMenuOpen())
            {
                if(ColdSteelHUD->ExecuteGateMenuAction(this))return true;
            }
```

第 1397–1417 行

```cpp
    if(SmartTurretDrawer.IsValid())
    {
        const AVillageSmartTurret* Turret=ActiveSmartTurret.Get();
        const APawn* P=GetPawn();
        if(!IsLocalController()||!IsValid(Turret)||Turret->IsActorBeingDestroyed()||Turret->GetHealth()<=0.f||!IsValid(P)||SmartTurretViewer.Get()!=P
            ||FVector::DistSquared(P->GetActorLocation(),Turret->GetActorLocation())>FMath::Square(460.))
        {
            SmartTurretDrawer->RequestClose();
        }
    }
    // Both builder modes intentionally hold input. Recovering GameOnly here would
    // hide the cursor and steal Slate focus in the very frame that opened the drawer.
    if(IsLocalController() && (!VoxelBuilder || !VoxelBuilder->OwnsBuildCursor())
        &&!(ChapelDialogue&&ChapelDialogue->IsOpen())&&!IsDungeonRandomEventOpen()&&!IsGameMenuOpen()&&!AlchemyPanel&&!WoodworkingPanel&&!TailoringPanel&&!CookingPanel&&!ExpeditionPanel&&!GunsmithPanel&&!EnhancementPanel&&!SmartTurretDrawer.IsValid()
        &&(!ColdSteelHUD||(!ColdSteelHUD->IsWorldForging()&&!ColdSteelHUD->IsGunAssembly()))
        &&(!WeatherPanel||!WeatherPanel->IsPanelOpen())
        &&(!ColdSteelHUD||!ColdSteelHUD->IsInventoryOpen()))
    {
        auto* VP=GetWorld()?GetWorld()->GetGameViewport():nullptr;
        const bool bInputHeld=(VP&&VP->IgnoreInput())||IsMoveInputIgnored()||IsLookInputIgnored()
            ||(bShowMouseCursor&&!IsCursorOnlyInteraction());
```

第 1678–1747 行

```cpp
void AFPSGAMEPlayerController::RequestVillageRepair(AVillageDefenseSection* Section)
{
    APawn* Payer=GetPawn();
    if (!IsValid(Section) || !Section->NeedsPlayerRepair() || !Payer || bShowMouseCursor || BlocksOngoingActions(this)) return;
    auto* RepairCharacter=Cast<AFPSGAMECharacter>(Payer);
    if (RepairCharacter && RepairCharacter->IsAmmoWheelOpen()) return;
    const auto* Health=Payer->FindComponentByClass<UFPSCombatHealthComponent>();
    if (Health && Health->IsDead()) return;
    if (VillageRepairPawn.Get()!=Payer)
    {
        PendingVillageRepairs.Reset();
        RecentlyRepairedSection.Reset();
        VillageRepairPawn=Payer;
    }
    if (PendingVillageRepairs.FindKey(Section) ||
        (RecentlyRepairedSection.Get()==Section && FPlatformTime::Seconds()<RepairedSectionRetryTime)) return;
    // The prompt's cached enemy sample can lag the server when a hostile dies or moves away.
    if (RepairCharacter && !Section->HasNearbyRepairEnemy(Payer)) RepairCharacter->InterruptWeaponInspection();
    const uint32 RequestId=++VillageRepairRequestId;
    PendingVillageRepairs.Add(RequestId,Section);
    ServerRepairVillageDefense(Section,Payer,RequestId);
}

void AFPSGAMEPlayerController::ServerRepairVillageDefense_Implementation(AVillageDefenseSection* Section,APawn* RequestPawn,uint32 RequestId)
{
    APawn* Payer=GetPawn();
    if (!IsValid(Section) || !IsValid(Payer) || Payer!=RequestPawn || Section->GetWorld()!=GetWorld() || BlocksOngoingActions(this))
    {
        ClientVillageRepairResult(RequestId,false,FText::GetEmpty());
        return;
    }
    if (const auto* Health=Payer->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead())
    {
        ClientVillageRepairResult(RequestId,false,FText::GetEmpty());
        return;
    }
    if (!Section->NeedsPlayerRepair())
    {
        // Another player or an earlier request may have repaired it before replication arrived.
        ClientVillageRepairResult(RequestId,false,FText::GetEmpty());
        return;
    }
    if (!ColdSteelWorldInteraction::TraceUseTargets(this).CanSelectRepair(Section))
    {
        ClientVillageRepairResult(RequestId,false,FText::FromString(TEXT("请靠近并对准需要修复的城防设施。")));
        return;
    }
    FText Reason;
    const bool bRepaired=Section->TryRepair(Payer,Reason);
    if (bRepaired)
        Reason=FText::Format(NSLOCTEXT("VillageDefense","RepairPaid","已消耗 {0} 灵魂。"),FText::AsNumber(Section->GetRepairSoulCost()));
    ClientVillageRepairResult(RequestId,bRepaired,Reason);
}

void AFPSGAMEPlayerController::ClientVillageRepairResult_Implementation(uint32 RequestId,bool bRepaired,const FText& Message)
{
    TWeakObjectPtr<AVillageDefenseSection> Section;
    if (!PendingVillageRepairs.RemoveAndCopyValue(RequestId,Section) || !Section.IsValid() ||
        Section->GetWorld()!=GetWorld() || !VillageRepairPawn.IsValid() || VillageRepairPawn.Get()!=GetPawn()) return;
    if (bRepaired && Section->NeedsPlayerRepair())
    {
        // The receipt can beat health replication. A fresh collapse can also coalesce with that update.
        RecentlyRepairedSection=Section;
        RepairedSectionRetryTime=FPlatformTime::Seconds()+0.75;
    }
    if (Message.IsEmpty()) return;
    if(auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>())
        Model->PostNotice(bRepaired?TEXT("城防已修复"):TEXT("无法修复"),Message.ToString());
}
```

第 1793–1859 行

```cpp
void AFPSGAMEPlayerController::OpenSmartTurretDrawer(AVillageSmartTurret* Turret)
{
    if(!IsLocalController()||GetNetMode()==NM_DedicatedServer||!IsValid(Turret)||Turret->IsActorBeingDestroyed()||
        Turret->GetWorld()!=GetWorld()||Turret->GetHealth()<=0.f||IsInBuildMode()||!GetPawn())return;
    CloseSmartTurretDrawer();
    UGameViewportClient* VP=GetWorld()?GetWorld()->GetGameViewport():nullptr;
    if(!VP)return;
    UColdSteelStatusModel* Model=GetGameInstance()?GetGameInstance()->GetSubsystem<UColdSteelStatusModel>():nullptr;
    if(!IsValid(Model))return;
    const uint32 Session=++SmartTurretSession;
    TWeakObjectPtr<AFPSGAMEPlayerController> WeakPlayer=this;
    SmartTurretViewer=GetPawn();
    auto Resolve=[WeakPlayer,Session]()->AFPSGAMEPlayerController*
    {
        auto* PC=WeakPlayer.Get();
        return PC && PC->SmartTurretSession==Session && PC->SmartTurretDrawer.IsValid() ? PC : nullptr;
    };
    SAssignNew(SmartTurretDrawer,SSmartTurretDrawer)
        .Turret(Turret)
        .Model(Model)
        .OnMount_Lambda([Resolve,Session](const FString& InstanceId)
        {
            if(auto* PC=Resolve();PC && PC->ActiveSmartTurret.IsValid() && PC->SmartTurretViewer.IsValid())
                PC->ServerSmartTurretMount(PC->ActiveSmartTurret.Get(),InstanceId,PC->SmartTurretViewer.Get(),Session);
        })
        .OnUnmount_Lambda([Resolve,Session]()
        {
            if(auto* PC=Resolve();PC && PC->ActiveSmartTurret.IsValid() && PC->SmartTurretViewer.IsValid())
                PC->ServerSmartTurretUnmount(PC->ActiveSmartTurret.Get(),PC->SmartTurretViewer.Get(),Session);
        })
        .OnClose_Lambda([Resolve]()
        {
            if(auto* PC=Resolve())PC->CloseSmartTurretDrawer();
        });
    ActiveSmartTurret=Turret;
    VP->AddViewportWidgetContent(SmartTurretDrawer.ToSharedRef(),45);
    FlushPressedKeys();
    SetIgnoreMoveInput(true);
    SetIgnoreLookInput(true);
    bShowMouseCursor=true;
    FInputModeGameAndUI Mode;
    Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
    Mode.SetHideCursorDuringCapture(false);
    SetInputMode(Mode);
}

void AFPSGAMEPlayerController::CloseSmartTurretDrawer()
{
    if(SmartTurretDrawer.IsValid())
    {
        ++SmartTurretSession;
        SmartTurretDrawer->RequestClose();
        SmartTurretViewer.Reset();
        if(UGameViewportClient* VP=GetWorld()?GetWorld()->GetGameViewport():nullptr)
            VP->RemoveViewportWidgetContent(SmartTurretDrawer.ToSharedRef());
        SmartTurretDrawer.Reset();
        ActiveSmartTurret.Reset();
        if(IsLocalController()&&GetNetMode()!=NM_DedicatedServer)
        {
            FlushPressedKeys();
            SetIgnoreMoveInput(false);
            SetIgnoreLookInput(false);
            bShowMouseCursor=false;
            SetInputMode(FInputModeGameOnly());
        }
    }
}
```

第 1936–1963 行

```cpp
void AFPSGAMEPlayerController::ServerSmartTurretMount_Implementation(AVillageSmartTurret* Turret,const FString& ItemInstanceId,APawn* RequestPawn,uint32 Session)
{
    FString Message;
    const bool bOk=IsValid(RequestPawn)&&RequestPawn==GetPawn()&&IsValid(Turret)&&Turret->GetWorld()==GetWorld()&&Turret->ServerMountFromPlayer(RequestPawn,ItemInstanceId,Message);
    if(!bOk && Message.IsEmpty())Message=TEXT("智能机枪塔状态异常，装载失败。");
    ClientSmartTurretResult(Session,bOk,Message);
}

void AFPSGAMEPlayerController::ServerSmartTurretUnmount_Implementation(AVillageSmartTurret* Turret,APawn* RequestPawn,uint32 Session)
{
    FString Message;
    const bool bOk=IsValid(RequestPawn)&&RequestPawn==GetPawn()&&IsValid(Turret)&&Turret->GetWorld()==GetWorld()&&Turret->ServerUnmountToPlayer(RequestPawn,Message);
    if(!bOk && Message.IsEmpty())Message=TEXT("智能机枪塔状态异常，卸下失败。");
    ClientSmartTurretResult(Session,bOk,Message);
}

void AFPSGAMEPlayerController::ClientSmartTurretResult_Implementation(uint32 Session,bool bSuccess,const FString& Message)
{
    if(Session==SmartTurretSession && SmartTurretDrawer.IsValid() && ActiveSmartTurret.IsValid() && SmartTurretViewer.Get()==GetPawn())
    {
        SmartTurretDrawer->SetFeedback(bSuccess,Message);
        SmartTurretDrawer->QueueRefresh();
    }
    if(auto* Model=GetGameInstance()?GetGameInstance()->GetSubsystem<UColdSteelStatusModel>():nullptr)
    {
        if(!Message.IsEmpty())Model->PostNotice(bSuccess?TEXT("智能机枪塔"):TEXT("操作失败"),Message);
    }
}
```

## Source/FPSGAME/FPSGAMEPlayerController.h

机枪台查看者和当前会话

第 44–49 行

```cpp
    void OpenSmartTurretDrawer(class AVillageSmartTurret* Turret);
    void CloseSmartTurretDrawer();
    bool IsSmartTurretDrawerOpen() const { return SmartTurretDrawer.IsValid(); }
    UFUNCTION(Server,Reliable) void ServerSmartTurretMount(class AVillageSmartTurret* Turret,const FString& ItemInstanceId,APawn* RequestPawn,uint32 Session);
    UFUNCTION(Server,Reliable) void ServerSmartTurretUnmount(class AVillageSmartTurret* Turret,APawn* RequestPawn,uint32 Session);
    UFUNCTION(Client,Reliable) void ClientSmartTurretResult(uint32 Session,bool bSuccess,const FString& Message);
```

第 217–220 行

```cpp
    TSharedPtr<class SSmartTurretDrawer> SmartTurretDrawer;
    TWeakObjectPtr<class AVillageSmartTurret> ActiveSmartTurret;
    TWeakObjectPtr<APawn> SmartTurretViewer;
    uint32 SmartTurretSession=0;
```

## Source/FPSGAME/Multiplayer/ColdSteelPlayerProfileAdmission.cpp

服务器重连审查，防止旧上传覆盖已付费用

第 190–198 行

```cpp
            {
                const int64 Old=Prior.CampfireWorldReceipts.FindRef(ResumeKey);
                const bool bAcknowledged=bPortable&&Old==Resume&&Prior.NetworkProfileId==BoundProfileId
                    &&Guest.CampfireInventoryRevision==Prior.CampfireInventoryRevision
                    &&GuestProfile.ServerSoulCredits==Prior.ServerSoulCredits
                    &&GuestProfile.ServerSoulDebits==Prior.ServerSoulDebits
                    &&!ColdSteelProfileMerge::MissingDefenseReceipt(Prior,Guest);
                bUseOriginal=Old==Resume&&!bAcknowledged;
                if(bUseOriginal)return true;
```

第 404–421 行

```cpp
        const bool bMissingDefensePayment=ColdSteelProfileMerge::MissingDefenseReceipt(Prev,Adopted);
        if(bMissingDefensePayment)
        {
            Adopted.Souls=Prev.Souls;
            bForceOwnerMirror=true;
            ShadowMirrorTimer=3.f;
        }
        if(Adopted.CampfireInventoryRevision!=Prev.CampfireInventoryRevision || bMissingDefensePayment || bStaleMountBagUpload||RejectTailoredUpload||RejectFolioUpload)
        {
            // A stale upload must not undo a server-side purchase, dungeon reward or bridge debit.
            for(const auto& Receipt:Prev.CampfireWorldReceipts)
            {
                if(Receipt.Value>Adopted.CampfireInventoryRevision
                    &&(Receipt.Key==TEXT("ArtisanRefit")||Receipt.Key==TEXT("DungeonEventSouls")||Receipt.Key.StartsWith(TEXT("VillageDefenses_"))||Receipt.Key.StartsWith(TEXT("WarehouseUpgrade_"))))
                {
                    Adopted.Souls=Prev.Souls;
                    break;
                }
```

## Source/FPSGAME/Multiplayer/ColdSteelPlayerProfileSync.cpp

同版本的付款回执与客机库存合并

第 619–621 行

```cpp
    const bool bApplyDefensePayment=ColdSteelProfileMerge::MissingDefenseReceipt(Save->Profile,CurrentInventory);
    const bool bOlderInventory=Save->Profile.CampfireInventoryRevision<CurrentInventory.CampfireInventoryRevision
        || (!bApplyDefensePayment && ColdSteelProfileMerge::MissingDefenseReceipt(CurrentInventory,Save->Profile));
```

第 778–784 行

```cpp
    const auto* SessionSlots=GI->GetSubsystem<UColdSteelSaveSlots>();
    const bool bRecoverInventory=SessionSlots&&SessionSlots->RecoveringExchange()&&!bOlderInventory;
    const bool bCampfireInventoryChanged=bRecoverInventory||bApplyDefensePayment||Save->Profile.CampfireInventoryRevision!=CurrentInventory.CampfireInventoryRevision||
        (!bOlderInventory&&!EquipmentFolio::AllowsChange(Save->Profile.Items,CurrentInventory.Items,false,FolioReason));
    bool bLocalClean = false;
    if (bHasLastSent && !bOlderInventory && !bCampfireInventoryChanged && ReceivingMirrorCastSequence==LocalCastSequence
        && Save->Profile.SpellbookFocusManaLoss>=Model->SpellbookFocusManaLossTotal())
```

## Source/FPSGAME/NPC/ChapelDialogueComponent.cpp

共享工坊的显示、购买、库存回执和刷新

第 400–484 行

```cpp
uint64 UChapelDialogueComponent::WorkshopRanks() const
{
    const auto* Master=Cast<AVillageMasterArtisan>(LocalMerchant.Get());
    const auto* Village=Master?Master->Village():nullptr;
    const uint64 Replicated=Village?Village->GetSiegeRanks():uint64(0);
    uint64 Merged=0;
    for(int32 Idx=0;Idx<VillageSiegeUpgrades::CoreCount;++Idx)
    {
        const int32 Best=FMath::Max(VillageSiegeUpgrades::Rank(ConfirmedWorkshopRanks,Idx),VillageSiegeUpgrades::Rank(Replicated,Idx));
        Merged=VillageSiegeUpgrades::SetRank(Merged,Idx,Best);
    }
    return Merged;
}
uint64 UChapelDialogueComponent::WorkshopExtraRanks() const
{
    const auto* Master=Cast<AVillageMasterArtisan>(LocalMerchant.Get());
    const auto* Village=Master?Master->Village():nullptr;
    const uint64 Replicated=Village?Village->GetSiegeExtraRanks():uint64(0);
    const VillageSiegeUpgrades::FRanks Merged=VillageSiegeUpgrades::MergeRanks({0,ConfirmedWorkshopExtraRanks},{0,Replicated});
    return Merged.High;
}
VillageSiegeUpgrades::FRanks UChapelDialogueComponent::WorkshopAllRanks() const
{
    const auto* Master=Cast<AVillageMasterArtisan>(LocalMerchant.Get());
    const auto* Village=Master?Master->Village():nullptr;
    const auto Replicated=Village?Village->GetAllSiegeRanks():VillageSiegeUpgrades::FRanks{};
    return VillageSiegeUpgrades::MergeRanks({ConfirmedWorkshopRanks,ConfirmedWorkshopExtraRanks,ConfirmedOilDrawRank},Replicated);
}
VillageWorkshopPayment::FStock UChapelDialogueComponent::WorkshopStock() const
{
    const auto* GI=GetWorld()?GetWorld()->GetGameInstance():nullptr;
    const auto* Model=GI?GI->GetSubsystem<UColdSteelStatusModel>():nullptr;
    if(!Model)return {};
    const auto& Profile=Model->ProfileView();
    // The purchase receipt and the inventory mirror travel on different actor channels.
    // Never apply a second debit here or overwrite a newer local inventory with an old count.
    if(ConfirmedWorkshopStock.Revision>Profile.CampfireInventoryRevision ||
        (ConfirmedWorkshopStock.Revision==Profile.CampfireInventoryRevision && ConfirmedWorkshopDebits>Profile.ServerSoulDebits))
        return ConfirmedWorkshopStock;
    return VillageWorkshopPayment::Read(Profile);
}
int64 UChapelDialogueComponent::WorkshopBalance() const
{
    const auto* Model=GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if(!Model)return 0;
    const auto& Profile=Model->ProfileView();
    // The owner receipt can arrive before the normal replicated wallet mirror.
    return Model->SoulBalance()+FMath::Max<int64>(0,ConfirmedWorkshopCredits-Profile.ServerSoulCredits)
        -FMath::Max<int64>(0,ConfirmedWorkshopDebits-Profile.ServerSoulDebits);
}
void UChapelDialogueComponent::BuySiegeUpgrade(int32 Index,int32 ExpectedRank)
{
    if(!Screen || !IsMasterArtisan() || bPending)return;
    bPending=true;
    Message.Reset();
    OnChanged.Broadcast();
    ServerBuySiegeUpgrade(LocalSession,Index,ExpectedRank);
}
void UChapelDialogueComponent::ServerBuySiegeUpgrade_Implementation(uint32 Session,int32 Index,int32 ExpectedRank)
{
    const auto* PC=Cast<APlayerController>(GetOwner());
    const auto* Master=Cast<AVillageMasterArtisan>(AuthorityMerchant.Get());
    auto* Village=Master?Master->Village():nullptr;
    if(!Session || Session!=AuthoritySession || !PC || PC->GetPawn()!=AuthorityConversationPawn.Get() || !Village || !InReach(Master))
    {ClientResult(Session,false,TEXT("请靠近工匠大师重新交谈。"));return;}
    FText Reason;
    const bool Bought=Village->PurchaseSiegeUpgrade(PC->GetPawn(),Index,ExpectedRank,Reason);
    const auto* Wallet=ColdSteelAuthority::ForPawn(PC->GetPawn());
    const auto Stock=Wallet?VillageWorkshopPayment::Read(Wallet->ProfileView()):VillageWorkshopPayment::FStock{};
    ClientWorkshopResult(Session,Bought,Village->GetSiegeRanks(),Village->GetSiegeExtraRanks(),Village->GetAllSiegeRanks().OilDrawRank,Wallet?Wallet->ProfileView().ServerSoulCredits:0,
        Wallet?Wallet->ProfileView().ServerSoulDebits:0,Stock.Revision,Stock.Packs,Stock.Blueprints,
        Bought?TEXT("升级完成，村庄内的同类设施已生效。"):Reason.ToString());
}
void UChapelDialogueComponent::ClientWorkshopResult_Implementation(uint32 Session,bool Success,uint64 Ranks,uint64 ExtraRanks,uint8 OilRank,
    int64 Credits,int64 Debits,int64 InventoryRevision,int64 Packs,int64 Blueprints,const FString& Result)
{
    if(Session!=LocalSession || !IsMasterArtisan())return;
    ConfirmedWorkshopStock={Packs,Blueprints,InventoryRevision};
    ConfirmedWorkshopRanks=Ranks;
    ConfirmedWorkshopExtraRanks=ExtraRanks;
    ConfirmedOilDrawRank=OilRank;
    ConfirmedWorkshopCredits=Credits;
    ConfirmedWorkshopDebits=Debits;
    ClientResult_Implementation(Session,Success,Result);
}
```

第 700–703 行

```cpp
    ConfirmedWorkshopRanks=0;ConfirmedWorkshopExtraRanks=0;ConfirmedWorkshopCredits=0;ConfirmedWorkshopDebits=0;PreviousWorkshopRanks=MAX_uint64;PreviousWorkshopExtraRanks=MAX_uint64;PreviousWorkshopBlueprintCount=-1;
    ConfirmedOilDrawRank=0;PreviousOilDrawRank=MAX_uint8;
    ConfirmedWorkshopStock={};
    PreviousWorkshopPackCount=-1;
```

第 1416–1428 行

```cpp
        {
            const auto Ranks=WorkshopAllRanks();
            const int64 Balance=WorkshopBalance();
            const auto Stock=WorkshopStock();
            if(PreviousWorkshopRanks!=Ranks.Low || PreviousWorkshopExtraRanks!=Ranks.High || PreviousOilDrawRank!=Ranks.OilDrawRank ||
               PreviousWorkshopBalance!=Balance || PreviousWorkshopBlueprintCount!=Stock.Blueprints || PreviousWorkshopPackCount!=Stock.Packs)
            {
                PreviousWorkshopRanks=Ranks.Low;PreviousWorkshopExtraRanks=Ranks.High;PreviousOilDrawRank=Ranks.OilDrawRank;
                PreviousWorkshopBalance=Balance;
                PreviousWorkshopBlueprintCount=Stock.Blueprints;
                PreviousWorkshopPackCount=Stock.Packs;
                OnChanged.Broadcast();
            }
```

## Source/FPSGAME/NPC/ChapelDialogueComponent.h

工坊接口及权威答复

第 85–89 行

```cpp
    uint64 WorkshopRanks() const;
    uint64 WorkshopExtraRanks() const;
    VillageSiegeUpgrades::FRanks WorkshopAllRanks() const;
    VillageWorkshopPayment::FStock WorkshopStock() const;
    int64 WorkshopBalance() const;
```

第 193–202 行

```cpp
    int64 PreviousWorkshopBalance=-1;
    uint64 PreviousWorkshopRanks=MAX_uint64;
    uint64 ConfirmedWorkshopRanks=0;
    uint64 PreviousWorkshopExtraRanks=MAX_uint64;
    uint64 ConfirmedWorkshopExtraRanks=0;
    uint8 ConfirmedOilDrawRank=0;
    uint8 PreviousOilDrawRank=MAX_uint8;
    int64 PreviousWorkshopBlueprintCount=-1;
    int64 PreviousWorkshopPackCount=-1;
    VillageWorkshopPayment::FStock ConfirmedWorkshopStock;
```

第 264–266 行

```cpp
    UFUNCTION(Client,Reliable) void ClientWorkshopResult(uint32 Session,bool Success,uint64 Ranks,uint64 ExtraRanks,uint8 OilRank,
        int64 Credits,int64 Debits,int64 InventoryRevision,int64 Packs,int64 Blueprints,const FString& Result);
    UFUNCTION(Server,Reliable) void ServerBuySiegeUpgrade(uint32 Session,int32 Index,int32 ExpectedRank);
```

## Source/FPSGAME/Production/ProductionHarvestSubsystem.cpp

水岸实例拆分、流送时登记、批量移除、等待权威再生和导出

第 28–67 行

```cpp
// Some river cobbles share one nonblocking draw batch with hundreds of decorative
// instances. Move only the large transforms into a transient, collision-enabled batch.
UInstancedStaticMeshComponent* SplitHarvestCobbles(UInstancedStaticMeshComponent* Source)
{
    if(Source->ComponentHasTag(TEXT("HarvestShoreCobble")))return Source;
    TArray<int32> Remove;
    TArray<FTransform> WorldPoses;
    for(int32 I=Source->GetInstanceCount()-1;I>=0;--I)
    {
        FTransform Tf;
        if(!Source->GetInstanceTransform(I,Tf,true) ||
            !ProductionOreRocks::CanMineShore(*Source->GetStaticMesh(),Tf))continue;
        Remove.Add(I);
        WorldPoses.Add(Tf);
    }
    if(Remove.IsEmpty())return nullptr;
    AActor* Owner=Source->GetOwner();
    auto* Large=NewObject<UInstancedStaticMeshComponent>(Owner,NAME_None,RF_Transient);
    Large->ComponentTags.Add(TEXT("HarvestShoreCobble"));
    Owner->AddInstanceComponent(Large);
    Large->SetupAttachment(Owner->GetRootComponent());
    Large->SetMobility(EComponentMobility::Movable);
    Large->SetCanEverAffectNavigation(false);
    Large->SetStaticMesh(Source->GetStaticMesh());
    Large->SetCollisionProfileName(TEXT("BlockAll"));
    Large->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
    Large->SetGenerateOverlapEvents(false);
    Large->SetCullDistances(10500,14000);
    Large->SetVisibleInRayTracing(false);
    Large->bAffectDistanceFieldLighting=false;
    Large->SetCastShadow(true);
    Large->RegisterComponent();
    Large->AddInstances(WorldPoses,false,true,false);
    if(Large->GetInstanceCount()!=WorldPoses.Num() || !Source->RemoveInstances(Remove,true))
    {
        Large->DestroyComponent();
        return nullptr;
    }
    return Large;
}
```

第 265–272 行

```cpp
    if(!Profile)return;
    if(!Hills.IsValid())for(TActorIterator<ATemperateHillsWorld> It(GetWorld());It;++It){Hills=*It;break;}
    if(!Hills.IsValid())return;
    if(!RockAudioLoad)PrepareRockAudio();
    // Cache the original poses before the first replicated depletion, including on
    // a dedicated host where no local player pawn has been created yet.
    if(Hills->IsForestVillage() && (Hills->bReady || Hills->GetVillageSite().bPlaced))
        UpdatePcgRiverStones(Pawn?Pawn->GetActorLocation():Hills->GetStartLocation(),GetWorld()->GetTimeSeconds());
```

第 480–675 行

```cpp
bool UProductionHarvestSubsystem::OwnsSceneStone(const UStaticMeshComponent* Part,uint64 CandidateId) const
{
    const int32* Index=PcgStoneIndexByCandidate.Find(CandidateId);
    return Index && PcgStoneSites.IsValidIndex(*Index) && PcgStoneSites[*Index].Component.Get()==Part;
}

void UProductionHarvestSubsystem::OnForestOreDepleted(uint64 CandidateId)
{
    if(const int32* Idx=ForestOreIndexByCandidate.Find(CandidateId))
        if(ForestOrePresent.IsValidIndex(*Idx))ForestOrePresent[*Idx]=false;
    if(const int32* PcgIdx=PcgStoneIndexByCandidate.Find(CandidateId))
        if(PcgStoneSites.IsValidIndex(*PcgIdx))
        {
            FPcgStoneSite& Site=PcgStoneSites[*PcgIdx];
            Site.bPresent=false;
            if(auto* Part=Site.Component.Get();Part&&!Part->IsA<UInstancedStaticMeshComponent>())
            {
                Part->SetVisibility(false);
                Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            }
        }
}

void UProductionHarvestSubsystem::MarkForestOresDirty()
{
    bForestOreDirty=true;
    bPcgStonesDirty=true;
}

bool UProductionHarvestSubsystem::FindNearestLiveStreamStone(const FVector2D& From,FVector& OutPoint) const
{
    if(!bPcgStonesScanned||!Hills.IsValid())return false;
    double BestDistSq=DBL_MAX;
    bool bFound=false;
    for(const FPcgStoneSite& S:PcgStoneSites)
    {
        if(!S.bQuestStream || !S.bPresent || !S.Component.IsValid() || Hills->IsProductionDepleted(1,S.CandidateId))continue;
        const FVector Loc=S.Transform.GetLocation();
        const double DistSq=FVector2D::DistSquared(FVector2D(Loc),From);
        if(DistSq<BestDistSq)
        {
            BestDistSq=DistSq;
            OutPoint=Loc;
            bFound=true;
        }
    }
    return bFound;
}

void UProductionHarvestSubsystem::ClearPcgRiverStones()
{
    StoneLevels.Reset();
    bStoneWorldReady=false;
    PcgStoneSites.Reset();
    PcgStoneIndexByCandidate.Empty();
    bPcgStonesScanned=false;
    bPcgStonesDirty=false;
    NextPcgStoneRefresh=0.;
}

void UProductionHarvestSubsystem::UpdatePcgRiverStones(const FVector& Eye,double Now)
{
    UWorld* World=GetWorld();
    if(!World||!Hills.IsValid()||!Hills->IsForestVillage()||!Hills->WorldId.IsValid())return;
    if(Now<NextPcgStoneRefresh&&!bPcgStonesDirty&&bPcgStonesScanned)return;
    NextPcgStoneRefresh=Now+1.0;

    // Register authored instances as their levels become visible. The mesh and its scale
    // decide eligibility; neither the PCG theme nor the water body's location is a gate.
    if(!bStoneWorldReady && Hills->bReady)
    {
        StoneLevels.Reset(); // One more pass after fast entry has materialized the PCG payload.
        bStoneWorldReady=true;
    }
    for(auto It=StoneLevels.CreateIterator();It;++It)
        if(!It->IsValid()||!It->Get()->bIsVisible)It.RemoveCurrent();
    for(ULevel* Level:World->GetLevels())
    {
        if(!IsValid(Level)||!Level->bIsVisible||StoneLevels.Contains(Level))continue;
        StoneLevels.Add(Level);
        for(AActor* Actor:Level->Actors)
        {
            if(!IsValid(Actor)||Actor==Hills.Get()||Actor->IsHidden())continue;
            TInlineComponentArray<UStaticMeshComponent*> Parts(Actor);
            for(UStaticMeshComponent* Part:Parts)
            {
                if(!IsValid(Part)||!Part->GetStaticMesh()||Part->ComponentHasTag(TEXT("ForestHarvestOre"))||
                   Part->ComponentHasTag(TEXT("HarvestStump"))||!Part->IsVisible()||Part->bHiddenInGame)continue;
                auto* ISM=Cast<UInstancedStaticMeshComponent>(Part);
                if(!ISM && (Part->HasAnyFlags(RF_Transient) ||
                    (Part->Mobility==EComponentMobility::Movable&&!Actor->IsA<AStaticMeshActor>())))continue;
                UStaticMesh* Mesh=Part->GetStaticMesh();
                const auto Shore=ProductionOreRocks::ShoreRock(Mesh);
                const bool bShore=Shore!=ProductionOreRocks::EShoreRock::None;
                FString Ore;
                if(!bShore && (!ProductionOreRocks::ParseMineralFromMesh(Mesh,Ore)||!Ore.IsEmpty()))continue;
                if(ISM && bShore && !ISM->ComponentHasTag(TEXT("HarvestShoreCobble")) &&
                    (Shore==ProductionOreRocks::EShoreRock::Cobble || !ISM->IsQueryCollisionEnabled() ||
                     ISM->GetCollisionResponseToChannel(ECC_Visibility)!=ECR_Block))
                {
                    ISM=SplitHarvestCobbles(ISM);
                    if(!ISM)continue;
                    Part=ISM;
                }
                TArray<int32> Removed;
                const int32 Count=ISM?ISM->GetInstanceCount():1;
                bool bPrepared=false;
                for(int32 I=Count-1;I>=0;--I)
                {
                    FTransform Tf=Part->GetComponentTransform();
                    if(ISM&&!ISM->GetInstanceTransform(I,Tf,true))continue;
                    if(bShore&&!ProductionOreRocks::CanMineShore(*Mesh,Tf))continue;
                    const uint64 Id=ForestOreHarvest::EncodeCandidateId(ForestOreHarvest::MineralStone,Tf.GetLocation());
                    const int32* Existing=PcgStoneIndexByCandidate.Find(Id);
                    if(Existing && PcgStoneSites[*Existing].Component.IsValid())continue;
                    if(!bPrepared)
                    {
                        Part->SetCanEverAffectNavigation(false);
                        Part->bAffectDistanceFieldLighting=false;
                        Part->SetVisibleInRayTracing(false);
                        if(Part->GetCollisionResponseToChannel(ECC_Visibility)!=ECR_Block)
                            Part->SetCollisionProfileName(TEXT("BlockAll"));
                        if(!Part->IsQueryCollisionEnabled())
                            Part->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
                        bPrepared=true;
                    }
                    const int32 Index=Existing?*Existing:PcgStoneSites.AddDefaulted();
                    FPcgStoneSite& Site=PcgStoneSites[Index];
                    Site.Component=Part;
                    Site.CandidateId=Id;
                    Site.bQuestStream=!bShore&&Actor->IsA<AForestVillageRegion>();
                    Site.Transform=Tf;
                    Site.bPresent=!Hills->IsProductionDepleted(1,Id);
                    if(!Existing)PcgStoneIndexByCandidate.Add(Id,Index);
                    if(!Site.bPresent)
                    {
                        if(ISM)Removed.Add(I);
                        else OnForestOreDepleted(Id);
                    }
                }
                if(ISM && !Removed.IsEmpty())ISM->RemoveInstances(Removed,true);
            }
        }
    }
    if(!bPcgStonesScanned && !PcgStoneSites.IsEmpty())
    {
        Prepare(false);
        bPcgStonesScanned=true;
    }

    if(bPcgStonesDirty)
    {
        bPcgStonesDirty=false;
        // A late join can carry hundreds of removals. Resolve each instance batch
        // once before mutating its indices, rather than rescanning per spent rock.
        TMap<UInstancedStaticMeshComponent*,TSet<uint64>> RemoveByPart;
        for(FPcgStoneSite& S:PcgStoneSites)
        {
            if(!S.bPresent || !Hills->IsProductionDepleted(1,S.CandidateId))continue;
            OnForestOreDepleted(S.CandidateId);
            if(auto* Part=Cast<UInstancedStaticMeshComponent>(S.Component.Get()))
                RemoveByPart.FindOrAdd(Part).Add(S.CandidateId);
        }
        for(auto& Pair:RemoveByPart)
        {
            auto* Part=Pair.Key;
            TArray<int32> Indices;
            for(int32 Inst=Part->GetInstanceCount()-1;Inst>=0 && !Pair.Value.IsEmpty();--Inst)
            {
                FTransform Pose;
                if(Part->GetInstanceTransform(Inst,Pose,true) &&
                    Pair.Value.Remove(ForestOreHarvest::EncodeCandidateId(ForestOreHarvest::MineralStone,Pose.GetLocation())))
                    Indices.Add(Inst);
            }
            if(!Indices.IsEmpty())Part->RemoveInstances(Indices,true);
        }
    }

    const bool bSolo=World->GetNetMode()==NM_Standalone;
    for(FPcgStoneSite& S:PcgStoneSites)
    {
        if(S.bPresent || Hills->IsProductionDepleted(1,S.CandidateId))continue;
        if(bSolo && FVector::DistSquared2D(Eye,S.Transform.GetLocation())<4500.*4500.)continue;
        if(auto* Part=Cast<UInstancedStaticMeshComponent>(S.Component.Get()))
        {
            S.bPresent=Part->IsValidInstance(Part->AddInstance(S.Transform,true));
        }
        else if(UStaticMeshComponent* Single=S.Component.Get())
        {
            Single->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
            Single->SetVisibility(true);
            S.bPresent=true;
        }
    }
}
```

第 785–791 行

```cpp
#if WITH_EDITOR
FString UProductionHarvestSubsystem::ExportSurfaceHarvestTable(UObject* WorldContextObject)
{
    return ForestOreHarvest::BuildAuditJson(WorldContextObject?WorldContextObject->GetWorld():nullptr,false,true);
}
#endif
```

第 1058–1075 行

```cpp
    // Online the shared harvest ledger has already checked all observers.
    const bool bSolo=GetWorld()->GetNetMode()==NM_Standalone;
    for(int32 I=0;I<ForestOreSites.Num();++I)
    {
        if(ForestOrePresent[I] || PendingForestOreCollision.Contains(I))continue;
        const FForestOreSite& S=ForestOreSites[I];
        if(Hills->IsProductionDepleted(1,S.CandidateId))continue;
        if(bSolo && FVector::DistSquared2D(Eye,S.Transform.GetLocation())<4500.*4500.)continue;
        if(auto* Hism=EnsureHism(S.Mesh))
        {
            const int32 Instance=Hism->AddInstance(S.Transform,true);
            if(!Hism->IsValidInstance(Instance))continue;
            if(HasForestOreBody(*Hism,Instance))ForestOrePresent[I]=true;
            else PendingForestOreCollision.Add(I);
        }
    }
    CheckForestOreDiscovery(Eye);
}
```

## Source/FPSGAME/Production/ProductionHarvestSubsystem.h

采集点登记与预载，依赖完整丘陵流送框架

第 64–82 行

```cpp
    /** 丘陵地表矿脉采尽通知：清理已生成掩码，待满 7 游戏日且全员 >45 m 外后自动再生。 */
    void OnForestOreDepleted(uint64 CandidateId);
    bool OwnsSceneStone(const class UStaticMeshComponent* Part,uint64 CandidateId) const;
    /** 联机客户端收到采集镜像时标记地表矿脉同步脏位。 */
    void MarkForestOresDirty();
    /** 从已缓存的丘陵地表矿脉表 O(N) 查询最近未采尽露天铁矿（免重算生态网格）。 */
    bool FindNearestLiveForestIron(const FVector2D& From,FVector& OutPoint,uint64& OutCandidateId) const;
    /** 查询河流 PCG 中距 From 最近的未采尽溪流石块位置（用于主线任务三引导光柱）。 */
    bool FindNearestLiveStreamStone(const FVector2D& From,FVector& OutPoint) const;
    /** 汇总丘陵 14 处固定石/铁矿场的实时状态（供 M 键大地图矿点图标与持镐 28 m 感知复用）。 */
    bool GatherForestOrePileStates(TArray<FForestOrePileLiveState>& OutStates) const;
    /** 无头 QA 入口：在当前 L_ForestPathVillage 世界运行完整地表矿脉生成与安全审计，返回 JSON。 */
    UFUNCTION(BlueprintCallable, Category="Production|Audit", meta=(WorldContext="WorldContextObject"))
    static FString RunForestOreAudit(UObject* WorldContextObject, bool bSpawnPreviewMeshes = false);
#if WITH_EDITOR
    /** Read-only authoring data for the river/lake stone and surface mine catalogue. */
    UFUNCTION(BlueprintCallable, Category="Production|Authoring", meta=(WorldContext="WorldContextObject",DevelopmentOnly))
    static FString ExportSurfaceHarvestTable(UObject* WorldContextObject);
#endif
```

第 135–151 行

```cpp
    struct FPcgStoneSite
    {
        TWeakObjectPtr<class UStaticMeshComponent> Component;
        uint64 CandidateId = 0;
        FTransform Transform;
        bool bPresent = true;
        bool bQuestStream = false;
    };
    TArray<FPcgStoneSite> PcgStoneSites;
    TMap<uint64,int32> PcgStoneIndexByCandidate;
    TSet<TWeakObjectPtr<class ULevel>> StoneLevels;
    bool bStoneWorldReady = false;
    bool bPcgStonesScanned = false;
    bool bPcgStonesDirty = false;
    double NextPcgStoneRefresh = 0.;
    void UpdatePcgRiverStones(const FVector& Eye,double Now);
    void ClearPcgRiverStones();
```

## Source/FPSGAME/UI/ColdSteelCoopSave.cpp

跨存档域的个人交易凭证

第 102–106 行

```cpp
bool UColdSteelSaveSlots::PersonalReceipt(const FString& Key)
{
    return (Key.StartsWith(TEXT("village."))&&Key.Contains(TEXT(".lesson.")))
        ||Key==TEXT("MineCavern.R12.FirstClear.CrystalPlan.v1");
}
```

第 141–150 行

```cpp
    for(auto It=P.CampfireWorldReceipts.CreateIterator();It;++It)
        if(!PersonalReceipt(It.Key()))It.RemoveCurrent();
    const FString Ledger=Room+TEXT("Ledger.");
    if(bExisting)for(const auto& Entry:HomeReceipts)
        if(Entry.Key.StartsWith(Ledger))P.CampfireWorldReceipts.Add(Entry.Key.Mid(Ledger.Len()),Entry.Value);
    const int64 Epoch=FMath::Max(HomeReceipts.FindRef(Room+TEXT("Resume")),HomeReceipts.FindRef(TEXT("LocalCoop.GlobalResume")));
    if(Epoch>0)P.CampfireWorldReceipts.Add(TEXT("Coop.Resume"),Epoch);
    // Old unscoped profiles have a single set of counters. Only retain those
    // for an existing shadow, never for a brand new host.
    if(!bExisting||HomeReceipts.Contains(Room+TEXT("R"))||HomeReceipts.Contains(TEXT("LocalCoop.Version")))
```

第 169–186 行

```cpp
    auto GuestReceipts=MoveTemp(Copy.CampfireWorldReceipts);
    Copy.CampfireWorldReceipts=HomeReceipts;
    for(auto It=Copy.CampfireWorldReceipts.CreateIterator();It;++It)
        if(It.Key().StartsWith(Ledger)||PersonalReceipt(It.Key()))It.RemoveCurrent();
    for(const auto& Pair:GuestReceipts)
    {
        if(Pair.Key.StartsWith(TEXT("LocalCoop."))||Pair.Key.StartsWith(TEXT("Coop.")))continue;
        Copy.CampfireWorldReceipts.Add(PersonalReceipt(Pair.Key)?Pair.Key:Ledger+Pair.Key,Pair.Value);
    }
    Copy.CampfireWorldReceipts.Add(TEXT("LocalCoop.Version"),1);
    Copy.CampfireWorldReceipts.Add(Room+TEXT("R"),Copy.CampfireInventoryRevision);
    Copy.CampfireWorldReceipts.Add(Room+TEXT("C"),Copy.ServerSoulCredits);
    Copy.CampfireWorldReceipts.Add(Room+TEXT("D"),Copy.ServerSoulDebits);
    Copy.CampfireWorldReceipts.Add(Room+TEXT("SavedAt"),Copy.Generation);
    Copy.CampfireWorldReceipts.Remove(TEXT("Coop.Resume"));
    Copy.CampfireInventoryRevision=HomeRevision;
    Copy.ServerSoulCredits=HomeCredits;Copy.ServerSoulDebits=HomeDebits;
    if(HomeWorld)
```

## Source/FPSGAME/UI/ColdSteelHUDInteractHint.cpp

交互卡固定尺寸、自动折行和可选防御动作

第 71–170 行

```cpp
namespace
{
    // One physical width for ordinary prompts, progress, selection and confirmation.
    // All dimensions below are authored in 1:1 physical pixels inside UColdSteelPhysicalScaleHost
    // (live SDPIScaler = 1 / ViewportScale). NEVER bake ReferenceUnits(...) in BuildInteractHint.
    namespace InteractCardSpec
    {
        constexpr float TitleFontPx = 16.f;
        constexpr float ActionFontPx = 14.f;
        constexpr float MetaFontPx = 12.f;
        constexpr float KeycapPx = 20.f;
        constexpr float KeycapRadiusPx = 4.f;
        constexpr float KeycapGapPx = 8.f;
        constexpr float CardRadiusPx = ColdSteelUI::CardRadius; // 8px
        constexpr float BorderThicknessPx = 1.f;
        constexpr float PadXPx = 14.f;
        constexpr float PadYPx = 9.f;
        constexpr float RowGapPx = 5.f;
        constexpr float CardWidthPx = 320.f;
        constexpr float InnerWidthPx = CardWidthPx - 2.f * PadXPx;
        constexpr float ScreenMarginPx = 12.f;
        constexpr float ScrollSpacePx = 18.f;
        constexpr float MetaGapPx = 6.f;
        constexpr float KeySpacePx = KeycapPx + KeycapGapPx;
        constexpr float GateLeftPx = 8.f;
        constexpr float GateRightPx = 10.f;
        constexpr float GateLabelPx = 68.f;
        constexpr float GateFixedPx = GateLeftPx + GateRightPx + KeySpacePx + GateLabelPx + MetaGapPx;
        constexpr const TCHAR* ConfirmHint = TEXT("再次按 E · 滚轮取消");
        constexpr float FirstAidBarHeightPx = 7.f;
        constexpr float FirstAidBarTopGapPx = 7.f;
        constexpr float GateRowRadiusPx = 5.f;
        constexpr float GateRowGapPx = 4.f;
        constexpr float GateRowMinHeightPx = 30.f;
        constexpr float GateRailWidthPx = 2.5f;
        constexpr float CrosshairOffsetYPx = 56.f;

        static_assert(TitleFontPx == 16.f && ActionFontPx == 14.f && MetaFontPx == 12.f,
            "Cold Steel InteractCard typography is frozen to 16/14/12px (ColdSteelInteractCard20261128).");
        static_assert(KeycapPx == 20.f && PadXPx == 14.f && PadYPx == 9.f && InnerWidthPx == 292.f && CrosshairOffsetYPx == 56.f,
            "Keep the shared card width, padding, keycap and crosshair offset in physical pixels.");
    }

    // Approved Tier-A translucent frosted glass (#181A1D94, ~58% fill alpha; text & keycap remain 100% crisp).
    const FLinearColor InteractGlassTint = FLinearColor::FromSRGBColor(FColor(24, 26, 29, 148));
    const FLinearColor InteractBorderActive = FLinearColor::FromSRGBColor(FColor(222, 222, 222, 62));
    const FLinearColor InteractBorderMuted = FLinearColor::FromSRGBColor(FColor(222, 222, 222, 46));
    const FLinearColor InteractBorderDanger = FLinearColor::FromSRGBColor(FColor(232, 129, 147, 120));
    const FLinearColor InteractTextPrimary = FLinearColor::FromSRGBColor(FColor(238, 238, 238, 255));
    const FLinearColor InteractTextSecondary = FLinearColor::FromSRGBColor(FColor(194, 194, 194, 255));
    const FLinearColor InteractTextTertiary = FLinearColor::FromSRGBColor(FColor(156, 156, 156, 255));
    const FLinearColor InteractDangerSoft = FLinearColor::FromSRGBColor(FColor(232, 140, 154, 255));
    const FLinearColor InteractKeycapBg = FLinearColor::FromSRGBColor(FColor(20, 17, 12, 206));
    const FLinearColor InteractKeycapBorder = FLinearColor::FromSRGBColor(FColor(199, 170, 112, 196));
    const FLinearColor InteractRowSelectedBg = FLinearColor::FromSRGBColor(FColor(62, 53, 38, 168));
    const FLinearColor InteractRowSelectedBorder = FLinearColor::FromSRGBColor(FColor(199, 170, 112, 165));
    const FLinearColor InteractRowDisabledSelBg = FLinearColor::FromSRGBColor(FColor(38, 36, 36, 168));
    const FLinearColor InteractRowDisabledSelBorder = FLinearColor::FromSRGBColor(FColor(160, 160, 165, 96));
    const FLinearColor InteractRowIdleBg = FLinearColor::FromSRGBColor(FColor(18, 20, 22, 92));
    const FLinearColor InteractRowIdleBorder = FLinearColor::FromSRGBColor(FColor(222, 222, 222, 24));
    const FLinearColor InteractTextShadow = FLinearColor(0.f, 0.f, 0.f, 0.72f);

    void ApplyCrispShadow(UTextBlock* Text)
    {
        if(!Text)return;
        Text->SetShadowOffset(FVector2D(0.f, 1.f));
        Text->SetShadowColorAndOpacity(InteractTextShadow);
    }

    // Explicit wrap widths let Slate break lines on the first layout pass. AutoWrapText
    // alone uses the previous frame's allotted geometry, which changes on a menu switch.
    void SetHintWrap(UTextBlock* Text, float Width)
    {
        Width = FMath::Max(1.f, FMath::FloorToFloat(Width));
        if (Text && !FMath::IsNearlyEqual(Text->GetWrapTextAt(), Width))
            Text->SetWrapTextAt(Width);
    }

    void WrapHintPair(UTextBlock* Main, UTextBlock* Detail, float Width)
    {
        if (!Main || !Detail) return;
        if (Detail->GetVisibility() == ESlateVisibility::Collapsed)
        {
            SetHintWrap(Main, Width);
            return;
        }
        // Keep short pairs together. Either column may borrow the spare width of the other.
        const float Available = Width - InteractCardSpec::MetaGapPx - 2.f;
        float MainWidth = FMath::FloorToFloat(Available * .5f);
        if (FSlateApplication::IsInitialized() && FSlateApplication::Get().GetRenderer())
        {
            const auto Measure = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
            const float MainNeed = FMath::CeilToFloat(Measure->Measure(Main->GetText(), Main->GetFont()).X) + 2.f;
            const float DetailNeed = FMath::CeilToFloat(Measure->Measure(Detail->GetText(), Detail->GetFont()).X) + 2.f;
            MainWidth = FMath::Min(MainNeed, FMath::Max(MainWidth, Available - DetailNeed));
        }
        SetHintWrap(Main, MainWidth);
        SetHintWrap(Detail, Available - MainWidth);
    }
}
```

第 391–561 行

```cpp
    GateMenuBox = WidgetTree->ConstructWidget<UVerticalBox>();
    GateMenuBox->SetVisibility(ESlateVisibility::Collapsed);
    Content->AddChildToVerticalBox(GateMenuBox);
    GateMenuRowBorders.Reset();
    GateMenuRowRails.Reset();
    GateMenuRowKeyBoxes.Reset();
    GateMenuRowBadges.Reset();
    GateMenuRowLabels.Reset();
    GateMenuRowMetas.Reset();
    GateMenuConfirmSpaces.Reset();

    for(int32 OptionIndex = 0; OptionIndex < ColdSteelDefenseCard::MaxRows; ++OptionIndex)
    {
        auto* OptionCard = MakeSurface(InteractRowIdleBg, InteractCardSpec::GateRowRadiusPx, InteractRowIdleBorder, InteractCardSpec::BorderThicknessPx);
        OptionCard->SetPadding(FMargin(0.f));
        auto* OptionSlot = GateMenuBox->AddChildToVerticalBox(OptionCard);
        OptionSlot->SetPadding(FMargin(0.f, OptionIndex == 0 ? 0.f : InteractCardSpec::GateRowGapPx, 0.f, 0.f));

        auto* RowHeight = WidgetTree->ConstructWidget<USizeBox>();
        RowHeight->SetMinDesiredHeight(InteractCardSpec::GateRowMinHeightPx);
        OptionCard->SetContent(RowHeight);

        auto* RowOverlay = WidgetTree->ConstructWidget<UOverlay>();
        RowHeight->SetContent(RowOverlay);

        // 2.5px left Cold Steel gold focus rail for active row
        auto* Rail = MakeSurface(ColdSteelUI::HUDGoldLight, 1.f, FLinearColor::Transparent, 0.f);
        auto* RailSize = WidgetTree->ConstructWidget<USizeBox>();
        RailSize->SetWidthOverride(InteractCardSpec::GateRailWidthPx);
        Rail->SetContent(RailSize);
        auto* RailSlot = RowOverlay->AddChildToOverlay(Rail);
        RailSlot->SetHorizontalAlignment(HAlign_Left);
        RailSlot->SetVerticalAlignment(VAlign_Fill);
        RailSlot->SetPadding(FMargin(1.f, 4.f, 0.f, 4.f));

        auto* OptionRow = WidgetTree->ConstructWidget<UHorizontalBox>();
        auto* RowContentSlot = RowOverlay->AddChildToOverlay(OptionRow);
        RowContentSlot->SetHorizontalAlignment(HAlign_Fill);
        RowContentSlot->SetVerticalAlignment(VAlign_Center);
        RowContentSlot->SetPadding(FMargin(InteractCardSpec::GateLeftPx, 4.f, InteractCardSpec::GateRightPx, 4.f));

        // Fixed 20x20 slot keeps labels vertically aligned whether the keycap is visible or hidden
        auto* KeySlotBox = WidgetTree->ConstructWidget<USizeBox>();
        KeySlotBox->SetWidthOverride(InteractCardSpec::KeycapPx);
        KeySlotBox->SetHeightOverride(InteractCardSpec::KeycapPx);
        auto* KeyBoxSlot = OptionRow->AddChildToHorizontalBox(KeySlotBox);
        KeyBoxSlot->SetPadding(FMargin(0.f, 0.f, InteractCardSpec::KeycapGapPx, 0.f));
        KeyBoxSlot->SetVerticalAlignment(VAlign_Center);

        UTextBlock* OptBadge = nullptr;
        auto* OptKeyBox = MakeKeycap(OptBadge);
        KeySlotBox->SetContent(OptKeyBox);

        auto* Label = MakePhysicalText(FString(), InteractCardSpec::ActionFontPx, InteractTextPrimary);
        Label->SetMinDesiredWidth(InteractCardSpec::GateLabelPx);
        SetHintWrap(Label, InteractCardSpec::GateLabelPx);
        auto* LabelSlot = OptionRow->AddChildToHorizontalBox(Label);
        LabelSlot->SetVerticalAlignment(VAlign_Center);

        auto* Meta = MakePhysicalText(FString(), InteractCardSpec::MetaFontPx, ColdSteelUI::HUDGold);
        Meta->SetVisibility(ESlateVisibility::Collapsed);
        auto* Details = WidgetTree->ConstructWidget<UOverlay>();
        // Hidden still contributes to desired height. Reserve exactly the wrapped confirmation
        // height on the dismantle row so confirmation, cancellation and timeout cannot shift it.
        auto* ConfirmSpace = MakePhysicalText(FString(TEXT("· ")) + InteractCardSpec::ConfirmHint,
            InteractCardSpec::MetaFontPx, InteractTextSecondary);
        ConfirmSpace->SetVisibility(ESlateVisibility::Collapsed);
        Details->AddChildToOverlay(ConfirmSpace);
        Details->AddChildToOverlay(Meta)->SetVerticalAlignment(VAlign_Center);
        auto* OptMetaSlot = OptionRow->AddChildToHorizontalBox(Details);
        OptMetaSlot->SetPadding(FMargin(InteractCardSpec::MetaGapPx, 0.5f, 0.f, 0.f));
        OptMetaSlot->SetVerticalAlignment(VAlign_Center);

        GateMenuRowBorders.Add(OptionCard);
        GateMenuRowRails.Add(Rail);
        GateMenuRowKeyBoxes.Add(OptKeyBox);
        GateMenuRowBadges.Add(OptBadge);
        GateMenuRowLabels.Add(Label);
        GateMenuRowMetas.Add(Meta);
        GateMenuConfirmSpaces.Add(ConfirmSpace);
    }

    auto* OffsetWrapper = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("InteractHintOffsetBox"));
    OffsetWrapper->SetBrush(FSlateNoResource());
    OffsetWrapper->SetPadding(FMargin(0.f, InteractCardSpec::CrosshairOffsetYPx, 0.f, 0.f));
    OffsetWrapper->SetVisibility(ESlateVisibility::HitTestInvisible);
    OffsetWrapper->SetContent(Blur);

    auto* ScaleHost = WidgetTree->ConstructWidget<UColdSteelPhysicalScaleHost>(UColdSteelPhysicalScaleHost::StaticClass(), TEXT("InteractHintPhysicalScaleHost"));
    ScaleHost->SetVisibility(ESlateVisibility::HitTestInvisible);
    ScaleHost->SetContent(OffsetWrapper);

    auto* HintSlot = Root->AddChildToCanvas(ScaleHost);
    HintSlot->SetAnchors(FAnchors(0.5f, 0.5f));
    HintSlot->SetAlignment(FVector2D(0.5f, 0.f));
    HintSlot->SetPosition(FVector2D(0.f, 0.f));
    HintSlot->SetAutoSize(true);
    HintSlot->SetZOrder(38);
    InteractHintBlur = Blur;
}

void UColdSteelHUDWidget::CloseGateMenu()
{
    GateMenuTarget.Reset();
    GateMenuSelectedIndex = 0;
    GateMenuRowCount = 0;
    GateMenuLayout = 0;
    GateDismantleUntil = 0.;
    ConfirmedMountId.Reset();
    bGateOutsideMenu = false;
    GateDwellSeconds = 0.f;
    GateMenuGraceSeconds = 0.f;
    bGateMenuOpen = false;
    LastGateMenuSignature.Reset();
    if(GateMenuBox && GateMenuBox->GetVisibility() != ESlateVisibility::Collapsed)
        GateMenuBox->SetVisibility(ESlateVisibility::Collapsed);
    if(InteractHintMainRow && InteractHintMainRow->GetVisibility() != ESlateVisibility::HitTestInvisible)
        InteractHintMainRow->SetVisibility(ESlateVisibility::HitTestInvisible);
}

bool UColdSteelHUDWidget::HandleGateMenuScroll(int32 Direction)
{
    if(!IsGateActionMenuOpen() || GateMenuRowCount<2 || !Direction) return false;
    GateDismantleUntil = 0.;
    GateMenuSelectedIndex = (GateMenuSelectedIndex + (Direction > 0 ? 1 : -1) + GateMenuRowCount) % GateMenuRowCount;
    PlayButtonClick();
    return true;
}

bool UColdSteelHUDWidget::ExecuteGateMenuAction(AFPSGAMEPlayerController* PC)
{
    if(!IsGateActionMenuOpen() || !PC || !PC->GetPawn()) return false;
    auto* Section = GateMenuTarget.Get();
    APawn* Pawn=PC->GetPawn();
    const auto Focus=ColdSteelWorldInteraction::TraceUseTargets(PC);
    const bool bRiding=UHorseRiderComponent::IsRiding(Pawn);
    if(!IsValid(Section) || Focus.Target!=Section || PC->IsInBuildMode() || PC->bShowMouseCursor
        || AFPSGAMEPlayerController::BlocksOngoingActions(PC) || Focus.GateUse==EHighGateUse::Release
        || (bRiding && !bGateOutsideMenu)
        || (bGateOutsideMenu!=(Focus.GateUse==EHighGateUse::OutsideMenu && Section->GetHealth()>0.f)))
    {
        CloseGateMenu();
        return true;
    }
    const auto Menu=ColdSteelDefenseCard::Describe(*Section,*Pawn,bGateOutsideMenu,bRiding);
    if(Menu.Layout!=GateMenuLayout || !Menu.Rows.IsValidIndex(GateMenuSelectedIndex))
    {
        CloseGateMenu();
        return true;
    }
    const auto& Row=Menu.Rows[GateMenuSelectedIndex];
    if(!Row.bEnabled){GateDismantleUntil=0.;return true;}
    PlayButtonClick();
    if(Row.Action==ColdSteelDefenseCard::EAction::Dismantle)
    {
        const double Now=FPlatformTime::Seconds();
        const auto* Turret=Cast<AVillageSmartTurret>(Section);
        const FString MountId=Turret?Turret->GetMountedWeapon().InstanceId:FString();
        if(GateDismantleUntil<=Now || ConfirmedMountId!=MountId)
        {
            ConfirmedMountId=MountId;
            GateDismantleUntil=Now+ColdSteelDefenseCard::ConfirmSeconds;
            return true;
        }
        GateDismantleUntil=0.;
        GateMenuSelectedIndex=0;
    }
    ColdSteelDefenseCard::Execute(*PC,*Section,Row.Action);
    return true;
}
```

第 587–593 行

```cpp
    const bool bDefenseFocus = bWorldInteraction && (!PlayerHealth || !PlayerHealth->IsDead()) && !AFPSGAMEPlayerController::BlocksOngoingActions(PC);
    const auto Focus = bWorldInteraction ? ColdSteelWorldInteraction::TraceUseTargets(PC, ColdSteelWorldInteraction::DefaultUseReach, bDefenseFocus) : ColdSteelWorldInteraction::FUseTargets{};
    auto* Defense = bDefenseFocus ? Cast<AVillageDefenseSection>(Focus.Target) : nullptr;
    const bool bRepair = Defense && Focus.RepairTarget() == Defense;
    const bool bOperatingTarget = bOrdinaryUse && Cast<AVillageSiegeEngine>(Defense) && !bRepair;
    const bool bMechanism = Focus.GateUse == EHighGateUse::Release;
    const bool bOutsideGateMenu = Focus.GateUse == EHighGateUse::OutsideMenu && Cast<AHighVillageGate>(Focus.Target) != nullptr;
```

第 613–616 行

```cpp
    const bool bDefenseCard = Defense && bOrdinaryUse && !bResting && !bMechanism
        && !PC->GetOperatedObservatory() && !PC->IsSmartTurretDrawerOpen()
        && !UVillageOilCarry::IsStowingEquipment(Character)
        && ColdSteelDefenseCard::WantsDirectMenu(*Defense);
```

第 652–660 行

```cpp
    else if(bDefenseCard && !bRiding)
    {
        if(GateMenuTarget.Get()!=Defense || bGateOutsideMenu)
        {
            CloseGateMenu();
            GateMenuTarget=Defense;
        }
        bGateMenuOpen=true;
    }
```

第 690–819 行

```cpp
    {
        const FFurnitureFocusHint RestHint = Rest->UpdateFocusHint(
            bOrdinaryUse && !bOperatingTarget && !IsGateActionMenuOpen() && !bHorseUse && !ContainerFocus && !bAidTarget
            && !bRepair && !bMillKeeper && !bWarehouseKeeper && !bStableSeller && !bMaster && !bGunshop && !bObservatoryScientist);
        if(RestHint.IsValid())
        {
            Title = RestHint.Title;
            TitleSub = RestHint.SeatSub;
            Text = RestHint.Action;
            bAction = RestHint.bAction;
        }
    }

    // Width depends only on the physical viewport, never on selected text or interaction state.
    auto ResolveInnerWidth = [&]()
    {
        int32 ViewW = 0, ViewH = 0;
        if (PC) PC->GetViewportSize(ViewW, ViewH);
        const float Outer = ViewW > 0 ? FMath::Clamp(float(ViewW) - 2.f * InteractCardSpec::ScreenMarginPx,
            204.f, InteractCardSpec::CardWidthPx) : InteractCardSpec::CardWidthPx;
        return Outer - 2.f * InteractCardSpec::PadXPx;
    };
    auto ApplyCardShell = [&](bool bCardActionable, bool bCardDanger, bool bMultiOption, float InnerWidth)
    {
        if (!FMath::IsNearlyEqual(InteractHintMinWidthBox->GetWidthOverride(), InnerWidth))
            InteractHintMinWidthBox->SetWidthOverride(InnerWidth);
        const bool bShellVisualChanged = !bLastInteractHintVisualInit || bCardActionable != bLastInteractHintAction || bCardDanger != bLastInteractHintDanger;
        if(InteractHintSurface && bShellVisualChanged)
        {
            const FLinearColor BorderCol = bCardDanger ? InteractBorderDanger : (bCardActionable ? InteractBorderActive : InteractBorderMuted);
            InteractHintSurface->SetBrush(ColdSteelUI::RoundedBrush(InteractGlassTint, InteractCardSpec::CardRadiusPx, BorderCol, InteractCardSpec::BorderThicknessPx));
        }
        if(InteractHintChrome)
            InteractHintChrome->SetChromeState(bCardActionable, bCardDanger, bMultiOption, 1.f);
        if(InteractHintTitle && bShellVisualChanged)
        {
            const FLinearColor TitleCol = bCardDanger ? InteractDangerSoft : (bCardActionable ? ColdSteelUI::HUDGoldLight : ColdSteelUI::HUDGold);
            InteractHintTitle->SetColorAndOpacity(TitleCol);
        }
    };

    ColdSteelDefenseCard::FMenu Menu;
    if(IsGateActionMenuOpen())
    {
        Menu=ColdSteelDefenseCard::Describe(*GateMenuTarget.Get(),*PC->GetPawn(),bGateOutsideMenu,bRiding);
        if(GateMenuLayout!=Menu.Layout)
        {
            GateMenuLayout=Menu.Layout;
            GateMenuSelectedIndex=0;
            GateDismantleUntil=0.;
        }
        GateMenuRowCount=Menu.Rows.Num();
    }
    if(GateMenuRowCount>1 && IsGateActionMenuOpen())
    {
        Title=Menu.Title;
        TitleSub=Menu.Detail;
        const float InnerWidth = ResolveInnerWidth();
        const bool bWidthChanged = !FMath::IsNearlyEqual(InteractHintMinWidthBox->GetWidthOverride(), InnerWidth);
        const bool bLayoutTitle = bWidthChanged || !bLastInteractHintVisualInit
            || Title != LastInteractHintTitle || TitleSub != LastInteractHintTitleSub;
        auto& Choice=Menu.Rows[GateMenuSelectedIndex];
        if(GateDismantleUntil>0.)
            if(const auto* Turret=Cast<AVillageSmartTurret>(GateMenuTarget.Get());Turret && ConfirmedMountId!=Turret->GetMountedWeapon().InstanceId)
                GateDismantleUntil=0.;
        if(Choice.Action!=ColdSteelDefenseCard::EAction::Dismantle || !Choice.bEnabled || GateDismantleUntil<=FPlatformTime::Seconds())
            GateDismantleUntil=0.;
        const bool bConfirm=GateDismantleUntil>0.;
        if(bConfirm)
        {
            Choice.Label=TEXT("确认拆除");
            Choice.Meta=InteractCardSpec::ConfirmHint;
        }
        else if(Choice.Action==ColdSteelDefenseCard::EAction::Dismantle && Choice.bEnabled)
            Choice.Meta=TEXT("需确认");
        const FString Signature=Menu.Signature(GateMenuSelectedIndex);
        if(bWidthChanged || Signature != LastGateMenuSignature)
        {
            LastGateMenuSignature = Signature;
            for(int32 I=0; I<GateMenuRowBorders.Num(); ++I)
            {
                const bool bVisible=Menu.Rows.IsValidIndex(I);
                GateMenuRowBorders[I]->SetVisibility(bVisible?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
                if(!bVisible)continue;
                const auto& Option=Menu.Rows[I];
                const float MetaWidth = InnerWidth - InteractCardSpec::GateFixedPx - 2.f;
                SetHintWrap(GateMenuRowMetas[I], MetaWidth);
                SetHintWrap(GateMenuConfirmSpaces[I], MetaWidth);
                GateMenuConfirmSpaces[I]->SetVisibility(Option.Action==ColdSteelDefenseCard::EAction::Dismantle
                    ? ESlateVisibility::Hidden : ESlateVisibility::Collapsed);
                const bool bSelected = (I == GateMenuSelectedIndex);
                const bool bRowEnabled = Option.bEnabled;
                GateMenuRowBorders[I]->SetBrush(ColdSteelUI::RoundedBrush(
                    bSelected ? (bRowEnabled ? InteractRowSelectedBg : InteractRowDisabledSelBg) : InteractRowIdleBg,
                    InteractCardSpec::GateRowRadiusPx,
                    bSelected ? (bRowEnabled ? InteractRowSelectedBorder : InteractRowDisabledSelBorder) : InteractRowIdleBorder,
                    InteractCardSpec::BorderThicknessPx));
                if(GateMenuRowRails.IsValidIndex(I) && GateMenuRowRails[I])
                {
                    GateMenuRowRails[I]->SetVisibility(bSelected ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
                    if(bSelected)
                    {
                        GateMenuRowRails[I]->SetBrush(ColdSteelUI::RoundedBrush(
                            bRowEnabled ? ColdSteelUI::HUDGoldLight : InteractTextTertiary, 1.f, FLinearColor::Transparent, 0.f));
                    }
                }
                if(GateMenuRowKeyBoxes.IsValidIndex(I) && GateMenuRowKeyBoxes[I])
                {
                    GateMenuRowKeyBoxes[I]->SetVisibility((bSelected && bRowEnabled) ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Hidden);
                }
                if(GateMenuRowLabels.IsValidIndex(I) && GateMenuRowLabels[I])
                {
                    GateMenuRowLabels[I]->SetText(FText::FromString(Option.Label));
                    GateMenuRowLabels[I]->SetFont(ColdSteelUI::TextFont(InteractCardSpec::ActionFontPx * 0.75f,
                        bSelected ? ColdSteelUI::ETextWeight::SemiBold : ColdSteelUI::ETextWeight::Regular));
                    GateMenuRowLabels[I]->SetColorAndOpacity(bSelected
                        ? (bRowEnabled ? InteractTextPrimary : InteractTextTertiary)
                        : (bRowEnabled ? InteractTextSecondary : InteractTextTertiary));
                }
                if(GateMenuRowMetas.IsValidIndex(I) && GateMenuRowMetas[I])
                {
                    const bool bHasMeta = !Option.Meta.IsEmpty();
                    GateMenuRowMetas[I]->SetVisibility(bHasMeta ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
                    if(bHasMeta)
                    {
                        GateMenuRowMetas[I]->SetText(FText::FromString(TEXT("· ") + Option.Meta));
                        GateMenuRowMetas[I]->SetColorAndOpacity(Option.bGold
                            ? (bSelected ? ColdSteelUI::HUDGoldLight : ColdSteelUI::HUDGold)
                            : InteractDangerSoft);
                    }
```

第 1081–1098 行

```cpp

    const float InnerWidth = ResolveInnerWidth();
    const bool bWidthChanged = !FMath::IsNearlyEqual(InteractHintMinWidthBox->GetWidthOverride(), InnerWidth);
    const bool bLayoutTitle = bWidthChanged || !bLastInteractHintVisualInit
        || Title != LastInteractHintTitle || TitleSub != LastInteractHintTitleSub;
    const bool bLayoutAction = bWidthChanged || !bLastInteractHintVisualInit || bAction != bLastInteractHintAction
        || Text != LastInteractHintText || ActionMeta != LastInteractHintActionMeta;
    ApplyCardShell(bAction, bDanger, false, InnerWidth);

    if(Title != LastInteractHintTitle || !bLastInteractHintVisualInit)
    {
        InteractHintTitle->SetText(FText::FromString(Title));
        const auto TitleVis = Title.IsEmpty() ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible;
        if(InteractHintTitle->GetVisibility() != TitleVis) InteractHintTitle->SetVisibility(TitleVis);
        if(UWidget* TitleRow = InteractHintTitle->GetParent(); TitleRow && TitleRow->GetVisibility() != TitleVis)
            TitleRow->SetVisibility(TitleVis);
        LastInteractHintTitle = MoveTemp(Title);
    }
```

## Source/FPSGAME/UI/ColdSteelHUDWidget.h

卡片尺寸和多选择行状态

第 932–956 行

```cpp
    bool IsGateActionMenuOpen() const { return bGateMenuOpen && GateMenuTarget.IsValid(); }
    bool HandleGateMenuScroll(int32 Direction);
    bool ExecuteGateMenuAction(class AFPSGAMEPlayerController* PC);
    void CloseGateMenu();
private:
    UPROPERTY(Transient) TObjectPtr<UHorizontalBox> InteractHintMainRow;
    UPROPERTY(Transient) TObjectPtr<UVerticalBox> GateMenuBox;
    UPROPERTY(Transient) TArray<TObjectPtr<UBorder>> GateMenuRowBorders;
    UPROPERTY(Transient) TArray<TObjectPtr<UBorder>> GateMenuRowRails;
    UPROPERTY(Transient) TArray<TObjectPtr<UBorder>> GateMenuRowKeyBoxes;
    UPROPERTY(Transient) TArray<TObjectPtr<UTextBlock>> GateMenuRowBadges;
    UPROPERTY(Transient) TArray<TObjectPtr<UTextBlock>> GateMenuRowLabels;
    UPROPERTY(Transient) TArray<TObjectPtr<UTextBlock>> GateMenuRowMetas;
    UPROPERTY(Transient) TArray<TObjectPtr<UTextBlock>> GateMenuConfirmSpaces;
    TWeakObjectPtr<class AVillageDefenseSection> GateMenuTarget;
    float GateDwellSeconds = 0.f;
    float GateMenuGraceSeconds = 0.f;
    int32 GateMenuSelectedIndex = 0;
    int32 GateMenuRowCount = 0;
    uint32 GateMenuLayout = 0;
    double GateDismantleUntil = 0.;
    FString ConfirmedMountId;
    bool bGateOutsideMenu = false;
    bool bGateMenuOpen = false;
    FString LastGateMenuSignature;
```

## Source/FPSGAME/UI/ColdSteelProfileLoading.cpp

读档时采用目录的工程材料上限

第 78–82 行

```cpp
        const bool bTightenedStone = (I.Definition == TEXT("stone"));
        double CatalogMaxUses = 1.;
        const bool bMultiUse = CatalogData->TryGetNumberField(TEXT("maxUses"), CatalogMaxUses) && CatalogMaxUses > 1.;
        // Earlier engineering packs had a one-pack cap in both the instance and its JSON.
        if (!bMultiUse && !bTightenedStone && I.Definition!=EngineeringMaterials::Id) continue;
```

第 97–107 行

```cpp
        double CatStackMax = 1.;
        if (!CatalogData->TryGetNumberField(TEXT("maxStack"), CatStackMax))
            if (!CatalogData->TryGetNumberField(TEXT("stack_max"), CatStackMax)) CatStackMax = 1.;
        const int64 TargetStack = FMath::Max<int64>(1, int64(FMath::RoundToInt(CatStackMax)));
        if (I.StackMax != TargetStack) { I.StackMax = TargetStack; UsesChanged = true; }
        double StoredStack = 0.;
        if (!ItemData->TryGetNumberField(TEXT("stack_max"), StoredStack) || int64(FMath::RoundToInt(StoredStack)) != TargetStack)
        { ItemData->SetNumberField(TEXT("stack_max"), double(TargetStack)); UsesChanged = true; }
        if (!ItemData->TryGetNumberField(TEXT("maxStack"), StoredStack) || int64(FMath::RoundToInt(StoredStack)) != TargetStack)
        { ItemData->SetNumberField(TEXT("maxStack"), double(TargetStack)); UsesChanged = true; }
        if (UsesChanged)
```

## Source/FPSGAME/UI/ColdSteelProfileRuntime.cpp

读档和装枪时从武器定义刷新目录字段

第 58–90 行

```cpp

using namespace ColdSteelInventory;

// Refresh only catalog-owned fields. Never replace the instance JSON (parts,
// rolled affixes, enhancement, fire mode), item identity or loaded ammunition.
void ColdSteelWeaponStats::RefreshLongGun(FColdSteelItem& Item,const TMap<FString,FString>& Definitions)
{
    const auto* Definition=Definitions.Find(Item.Definition);
    if(!Definition || Item.Data==*Definition)return;
    TSharedPtr<FJsonObject> Data,Catalog;
    if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data),Data)||!Data
        ||!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(*Definition),Catalog)||!Catalog)return;
    bool Changed=false;
    for(const TCHAR* Field:{TEXT("weaponType"),TEXT("weaponTypeTag")})
    {
        FString Value,Old;
        if(Catalog->TryGetStringField(Field,Value)&&(!Data->TryGetStringField(Field,Old)||Old!=Value))
        {Data->SetStringField(Field,Value);Changed=true;}
    }
    for(const TCHAR* Field:{TEXT("critDamageBonus"),TEXT("innate_weakpoint_percent"),TEXT("innate_armor_penetration"),TEXT("critical_chance")})
    {
        double Value=0.,Old=0.;
        if(Catalog->TryGetNumberField(Field,Value))
        {
            if(!Data->TryGetNumberField(Field,Old)||Value!=Old){Data->SetNumberField(Field,Value);Changed=true;}
        }
        else if(Data->HasField(Field)){Data->RemoveField(Field);Changed=true;}
    }
    if(Changed)
    {
        FString Updated;
        if(FJsonSerializer::Serialize(Data.ToSharedRef(),TJsonWriterFactory<>::Create(&Updated)))Item.Data=MoveTemp(Updated);
    }
```

第 103–108 行

```cpp
        // Also migrate server shadows and inventory mirrors, retaining instance upgrades.
        if(ColdSteelWeaponStats::IsLongGun(Item.Definition))
        {
            ColdSteelWeaponStats::RefreshLongGun(Item,Definitions);
            continue;
        }
```

## Source/FPSGAME/UI/ColdSteelVillageTree.cpp

村庄科技树中的探照灯入口

第 108–108 行

```cpp
            TEXT("解锁弩炮、投石机、热油锅、引雷塔、机枪塔和自动探照灯建造。机械工坊向全村开放。"),true,TEXT("village_construction")},
```

## Source/FPSGAME/UI/ColdSteelWarehouseRules.h

个人仓库的工程材料堆叠上限

第 13–20 行

```cpp
    inline int64 EffectiveStackMax(const FColdSteelItem& Item, int32 StackPercent = 100)
    {
        if (Item.StackMax <= 1 || Item.bIncineratorAmmo || Item.StackMax >= 99999 || StackPercent <= 100
            || Item.Definition == EngineeringMaterials::Id)
            return Item.StackMax;
        return FMath::Min<int64>(9007199254740991ll,
            FMath::Max<int64>(Item.StackMax, (Item.StackMax * int64(StackPercent) + 50) / 100));
    }
```

## Source/FPSGAME/UI/ColdSteelWorldInteraction.cpp

交互射线、维修目标和防御设备提示

第 146–155 行

```cpp
AVillageDefenseSection* ColdSteelWorldInteraction::FUseTargets::RepairTarget() const
{
    auto* Section=Cast<AVillageDefenseSection>(Target);
    // Default E must never spend souls on a working machine just because it took a hit.
    return Section && Section->NeedsRepair() && CanSelectRepair(Section) ? Section : nullptr;
}
bool ColdSteelWorldInteraction::FUseTargets::CanSelectRepair(const AVillageDefenseSection* Section) const
{
    return IsValid(Section) && Target==Section && Section->NeedsPlayerRepair()
        && (!Section->IsA<AHighVillageGate>() || GateUse==EHighGateUse::Repair || GateUse==EHighGateUse::OutsideMenu);
```

第 803–841 行

```cpp
ColdSteelWorldInteraction::FInteractionHint ColdSteelWorldInteraction::ResolveInteractionHint(const AActor* Target,APawn* Viewer,EHighGateUse GateUse)
{
    // 准星统一半透冷钢卡片的唯一文案来源（2026-11-28 全场景格式与字号统一）。
    // 分派顺序与 PlayerController 的 E 键处理一致：先特异后泛化；空文本＝不显示浮窗。
    FInteractionHint Hint;
    if(!IsValid(Target))return Hint;
    if(const auto* Lamp=Cast<AVillageSearchlight>(Target);Lamp && Lamp->GetHealth()>0.f && !Lamp->ActorHasTag(TEXT("VoxelDetached")))
    {
        Hint.Title=TEXT("自动探照灯");
        Hint.bAction=false;
        if(!TownEnergy::Powered(Lamp))
        {
            Hint.bDanger=true;
            Hint.Text=TownEnergy::UnpoweredHint(Lamp);
        }
        else
        {
            Hint.Text=TEXT("供电中 · 自动搜索");
            Hint.ActionMeta=FString::Printf(TEXT("占用 %d 点能源"),TownEnergy::Units[TownEnergy::Search]);
        }
        return Hint;
    }
    if(const auto* Device=Cast<AVillageDefenseSection>(Target);Device && Device->GetHealth()>0.f &&
        !Device->ActorHasTag(TEXT("VoxelDetached")) && !TownEnergy::Powered(Device))
    {
        Hint.Title=TownEnergy::Name(TownEnergy::Group(Device));
        Hint.Text=TownEnergy::UnpoweredHint(Device);
        Hint.bAction=false;
        Hint.bDanger=true;
        return Hint;
    }
    if(const auto* Work=Cast<AVoxelBuildPrefabActor>(Target);Work && TownEnergy::Blocked(Work))
    {
        const FName K=Work->PrefabId();
        if(K==VoxelWorkbenchId||K==VoxelGunWorkbenchId||K==VoxelIncineratorId||K==VoxelCastingStationId||K==VoxelSmeltingFurnaceId||
            K==VoxelWoodworkingBenchId||K==VoxelTailoringBenchId||K==TEXT("potion_workbench")||K==TEXT("arcane_workbench")||
            K==TEXT("planting_bed")||K==VoxelCookingBenchId)
        {Hint.Title=TEXT("工作台停用");Hint.Text=TEXT("请先修复能源魔晶");Hint.bAction=false;return Hint;}
    }
```

第 848–882 行

```cpp
    if(const auto* Gate=Cast<AHighVillageGate>(Target); Gate && GateUse==EHighGateUse::Release)
    {
        Hint.Title=TEXT("铁栅拉杆");
        Hint.bAction=Gate->GetHealth()>0.f;
        if(!Hint.bAction)
        {
            Hint.Text=TEXT("已损毁，请先修复");
            Hint.bDanger=true;
        }
        else
        {
            Hint.Text=Gate->IsOpening()?TEXT("关门"):TEXT("开门");
        }
        return Hint;
    }
    if(const auto* Gate=Cast<AHighVillageGate>(Target); Gate && GateUse==EHighGateUse::OutsideMenu)
    {
        Hint.Title=TEXT("升降铁闸");
        if(Gate->NeedsRepair())
        {
            if(Gate->HasNearbyRepairEnemy(Viewer))
            {
                Hint.bAction=false;
                Hint.bDanger=true;
                Hint.Text=TEXT("附近有敌方，无法修复");
            }
            else
            {
                Hint.bAction=true;
                Hint.Text=TEXT("修复");
                Hint.ActionMeta=FString::Printf(TEXT("%d 灵魂"),Gate->GetRepairSoulCost());
                Hint.bMetaGold=true;
            }
            return Hint;
        }
```

第 888–959 行

```cpp
    if(const auto* Section=Cast<AVillageDefenseSection>(Target); Section && Section->NeedsRepair())
    {
        const auto* Carrier=Cast<AVoxelBuildPrefabActor>(Section->GetAttachParentActor());
        Hint.Title=Section->IsA<AVillageOilKettle>()?TEXT("热油锅"):
            Carrier && Carrier->PrefabId()==VillageBuildDefense::LightningSpire?TEXT("符文引雷塔"):
            Carrier && Carrier->PrefabId()==VillageBuildDefense::SmartTurret?TEXT("智能机枪塔"):
            Carrier && Carrier->PrefabId()==VillageBuildDefense::Searchlight?TEXT("自动探照灯"):
            Carrier && Carrier->PrefabId()==VillageBuildDefense::Ballista?TEXT("固定式弩炮"):
            Carrier && Carrier->PrefabId()==VillageBuildDefense::Trebuchet?TEXT("配重投石机"):
            Carrier && Carrier->PrefabId()==VillageBuildDefense::HighTower?TEXT("石砌高塔楼"):
            Section->IsA<AHighVillageGate>()?TEXT("升降铁闸"):
            Section->IsA<AHighVillageWall>()?TEXT("石砌高墙"):Section->IsA<AVillageDefenseStairs>()?TEXT("城墙石阶"):
            Section->IsA<AVillageDefenseGate>()?TEXT("村门"):TEXT("围墙");
        if(Section->HasNearbyRepairEnemy(Viewer))
        {
            Hint.Text=TEXT("附近有敌方，无法修复");
            Hint.bAction=false;
            Hint.bDanger=true;
            return Hint;
        }
        Hint.Text=TEXT("修复");
        Hint.ActionMeta=FString::Printf(TEXT("%d 灵魂"),Section->GetRepairSoulCost());
        Hint.bMetaGold=true;
        return Hint;
    }
    if(const auto* Kettle=Cast<AVillageOilKettle>(Target))
    {
        const auto* Carry=Viewer?Viewer->FindComponentByClass<UVillageOilCarry>():nullptr;
        FString Reason;
        Hint.Title=TEXT("热油锅");
        const int32 Remaining=Kettle->DrawCooldownRemaining();
        if(Remaining>0)
        {
            Hint.bAction=false;
            Hint.Text=FString::Printf(TEXT("共享冷却 %d 秒"),Remaining);
            return Hint;
        }
        Hint.bAction=Carry && Carry->CanTakeNow(&Reason);
        Hint.Text=Hint.bAction?TEXT("双手取油"):(Reason.IsEmpty()?TEXT("双手正忙"):Reason);
        return Hint;
    }
    if(const auto* Siege=Cast<AVillageSiegeEngine>(Target))
    {
        Hint.Title=Siege->DisplayName();
        Hint.bAction=Siege->CanOperate() && !Siege->IsOccupied();
        Hint.Text=Siege->IsOccupied()?TEXT("其他玩家正在操作"):Hint.bAction?TEXT("操作"):TEXT("器械暂不可用");
        return Hint;
    }
    if(const auto* Turret=Cast<AVillageSmartTurret>(Target))
    {
        Hint.Title=TEXT("智能机枪塔");
        Hint.bAction=Turret->GetHealth()>0.f;
        if(!Hint.bAction)
        {
            Hint.Text=TEXT("已损毁，请先修复");
            Hint.bDanger=true;
        }
        else if(Turret->HasMountedWeapon())
        {
            const FString GunName=ColdSteelInventory::Text(Turret->GetMountedWeapon(),TEXT("name"));
            Hint.Text=TEXT("管理枪械");
            Hint.ActionMeta=Turret->IsReloading()
                ?FString::Printf(TEXT("%s 换弹中"),*GunName)
                :FString::Printf(TEXT("%s %d/%d"),*GunName,Turret->GetCurrentAmmo(),Turret->GetMaxAmmo());
        }
        else
        {
            Hint.Text=TEXT("管理");
            Hint.ActionMeta=TEXT("未装载枪械");
        }
        return Hint;
    }
```

## Source/FPSGAME/UI/ColdSteelWorldInteraction.h

交互菜单目标声明

第 14–27 行

```cpp
    inline constexpr float DefaultUseReach = 250.f;
    inline constexpr float OutsideGateUseReach = 480.f;
    inline constexpr float MountedGateUseReach = 720.f;
    inline constexpr float OutsideGateDwellSeconds = 1.5f;
    /** Interaction reach stays at the player's eyes when the development camera pulls back. */
    void GetReachViewPoint(const APlayerController* Controller,FVector& Eye,FRotator& View);
    struct FUseTargets
    {
        AActor* Target = nullptr;
        EHighGateUse GateUse{};
        AVillageDefenseSection* RepairTarget() const;
        bool CanSelectRepair(const AVillageDefenseSection* Section) const;
        AActor* CounterResident = nullptr;
        AVillageDefenseSection* NearbyBreach = nullptr;
```

## Source/FPSGAME/UI/TransitLoadingSubsystem.cpp

切换地图后保留建造面板的指针

第 267–281 行

```cpp
void UTransitLoadingSubsystem::RestoreGameplayInput()
{
    auto* PC=UGameplayStatics::GetPlayerController(GetWorld(),0);
    if(!PC)PC=CursorController.Get();
    // FinishPreparation already handed input back. The player can open B during
    // the fade, before RemoveOverlay runs. Leave the new owner's UI-only mode intact.
    if(PC && !CursorController.IsValid())
        if(const auto* Builder=PC->FindComponentByClass<UVoxelBuildComponent>();Builder && Builder->OwnsBuildCursor())
            return;
    if(auto* VP=GetGameInstance()?GetGameInstance()->GetGameViewportClient():nullptr)
        VP->SetIgnoreInput(false);
    if(PC)
    {
        PC->ResetIgnoreInputFlags();
        PC->bShowMouseCursor=false;
```

## Source/FPSGAME/Weapons/WeaponOwnershipPreloadSubsystem.cpp

武器预载去重

第 397–406 行

```cpp
    LongGunAudio::FBank ShotBank;
    if(LongGunAudio::Resolve(Item.Definition,ShotBank))
    {
        ShotBank.AppendPaths(OutPaths);
        LongGunAudio::AppendReloadPaths(Item.Definition,Installed,OutPaths);
    }
    else
    {
        AddNormalizedPath(OutPaths,ColdSteelInventory::Text(Item,TEXT("fire_sound")));
        AddNormalizedPath(OutPaths,ColdSteelInventory::Text(Item,TEXT("suppressed_sound")));
```

## Source/FPSGAME/WorldGeneration/ForestOreHarvest.cpp

保留接地锚点、宽度与候选编号、导出表格

第 599–622 行

```cpp
            for (const FVector2D& Trunk : StandingTrunks)
                if (FVector2D::DistSquared(Trunk, At) < FMath::Square(TreeClear)) return false;

            const int32 Shape = ProductionOreRocks::Shape(Key);
            const UStaticMesh* Mesh = LoadedMeshes[MineralId][Shape];
            if (!Mesh) return false;

            const double GroundZ = Ctx.SampleHeight(At.X, At.Y);
            FTransform Pose = ProductionOreRocks::PlacementWithTier(*Mesh, Key, FVector(At.X, At.Y, GroundZ), Normal, bNearWater, bHeroPillar);
            const FBox Box = Mesh->GetBoundingBox();
            const bool bRooted = ProductionOreRocks::HasEmbeddedRoot(*Mesh);
            const double HeightCm = (bRooted ? FMath::Max(1.0, Box.Max.Z) : Box.GetSize().Z) * Pose.GetScale3D().Z;
            const double BurialCm = bRooted
                ? (bHeroPillar ? (bNearWater ? 15.0 : 11.0) : (bNearWater ? 11.0 : 8.0))
                : FMath::Clamp(HeightCm * (bNearWater ? 0.20 : 0.16), 8.0, 22.0);
            const double MaxRelief = bIronPit
                ? (bHeroPillar ? 98.0 : 74.0)
                : (bHeroPillar ? MaxHeroFootprintReliefCm : MaxFootprintReliefCm);

            const auto GroundSample = [&](const FVector& Probe, double& OutZ) -> bool
            {
                const FVector2D PXY(Probe.X, Probe.Y);
                if (!SafeBounds.IsInside(PXY)) return false;
                if (!bMineYard && (Ctx.Region->MapRoadWeight(PXY.X, PXY.Y) > 0.05 || IsInsideEastBridgePadded(PXY.X, PXY.Y))) return false;
```

第 649–654 行

```cpp
            const FVector ScaledSize = Box.GetSize() * Pose.GetScale3D();
            const double RadiusLimit=(bHeroPillar?148.:110.)*(bRooted?ProductionOreRocks::GraniteImportScale:1.);
            const double RockRadiusCm = FMath::Clamp(FMath::Max(ScaledSize.X, ScaledSize.Y) * (bRooted ? 0.44 : 0.50), 55.0, RadiusLimit);
            const FVector GroundCenter(At.X, At.Y, GroundZ);
            if (!IsClearOfStaticObstacles(Ctx, GroundCenter, RockRadiusCm + 42.0, FMath::Max(90.0, HeightCm + 30.0))) return false;
            if (!HasWalkableMiningApproach(Ctx, SafeBounds, At, GroundZ, RockRadiusCm)) return false;
```

第 815–838 行

```cpp
uint64 EncodeCandidateId(uint8 MineralId, const FVector& WorldLocation)
{
    const int32 X = FMath::Clamp(FMath::RoundToInt(WorldLocation.X), CoordMin, CoordMax);
    const int32 Y = FMath::Clamp(FMath::RoundToInt(WorldLocation.Y), CoordMin, CoordMax);
    return TagValue
        | (uint64(MineralId & 0xFu) << MineralShift)
        | ((uint64(uint32(X)) & CoordMask) << CoordBits)
        | (uint64(uint32(Y)) & CoordMask);
}

bool IsForestOreCandidate(uint64 CandidateId)
{
    return (CandidateId & TagMask) == TagValue;
}

bool DecodeCandidateId(uint64 CandidateId, uint8& OutMineralId, FVector2D& OutLocationXY)
{
    if (!IsForestOreCandidate(CandidateId)) return false;
    OutMineralId = uint8((CandidateId >> MineralShift) & 0xFu);
    if (OutMineralId >= MineralCount) return false;
    OutLocationXY = FVector2D(double(SignExtend28(CandidateId >> CoordBits)), double(SignExtend28(CandidateId)));
    return true;
}
```

第 860–866 行

```cpp
uint8 MineralIdForMesh(const UStaticMesh* Mesh, bool& bOutRecognized)
{
    FString Mineral;
    bOutRecognized = ProductionOreRocks::ParseMineralFromMesh(Mesh, Mineral);
    return bOutRecognized ? MineralIdForDefinition(Mineral) : MineralStone;
}
```

第 1030–1094 行

```cpp
    if(bTableOnly)
    {
        // Use the actual baked transforms and the same size, yield and hit rules as gameplay.
        // This path never spawns preview actors or alters the level.
        FProductionToolStats RefPick;
        RefPick.bPickaxe=true;
        RefPick.Damage.BasePhysical=20.;
        const double Damage=ProductionTreeHealth::StrikeDamage(RefPick);
        Root->SetNumberField(TEXT("damage"),Damage);
        Root->SetNumberField(TEXT("world_seed"),Ctx.WorldSeed);
        Root->SetNumberField(TEXT("rock_health_scale"),ProductionTreeHealth::RockHealthScale());
        Root->SetNumberField(TEXT("shore_min_span_cm"),ProductionOreRocks::ShoreMinSpanCm);
        TArray<TSharedPtr<FJsonValue>> Points;
        auto Record=[&](const UStaticMesh& Mesh,const FTransform& Pose,uint8 Mineral,int32 Pile,bool Hero)
        {
            const FVector P=Pose.GetLocation();
            const FVector Size=ProductionOreRocks::HarvestSize(Mesh,Pose);
            const FString Ore=OreDefinitionForMineral(Mineral);
            const double HP=ProductionTreeHealth::RockHealthForSize(Size,Ore);
            auto Row=MakeShared<FJsonObject>();
            Row->SetStringField(TEXT("mesh"),Mesh.GetPathName());
            Row->SetStringField(TEXT("id"),FString::Printf(TEXT("%016llx"),EncodeCandidateId(Mineral,P)));
            Row->SetNumberField(TEXT("x"),P.X);
            Row->SetNumberField(TEXT("y"),P.Y);
            Row->SetNumberField(TEXT("z"),P.Z);
            Row->SetNumberField(TEXT("width"),Size.X);
            Row->SetNumberField(TEXT("depth"),Size.Y);
            Row->SetNumberField(TEXT("height"),Size.Z);
            Row->SetNumberField(TEXT("hp"),HP);
            Row->SetNumberField(TEXT("hits"),ProductionTreeHealth::SwingsToFell(HP,Damage));
            Row->SetNumberField(TEXT("stone"),Ore.IsEmpty()?ProductionOreRocks::StoneYield(Size):1);
            Row->SetStringField(TEXT("ore"),Ore);
            Row->SetNumberField(TEXT("ore_count"),Ore.IsEmpty()?0:2);
            if(Pile!=INDEX_NONE)
            {
                const auto& Spec=FixedOrePiles[Pile];
                Row->SetStringField(TEXT("pile"),Spec.Code);
                Row->SetStringField(TEXT("zone"),Spec.Zone);
                Row->SetBoolField(TEXT("restored_only"),Spec.RequiredOutpostState!=0);
                Row->SetBoolField(TEXT("hero"),Hero);
            }
            Points.Add(MakeShared<FJsonValueObject>(Row));
        };
        TInlineComponentArray<UInstancedStaticMeshComponent*> Parts(Region);
        for(const UInstancedStaticMeshComponent* Part:Parts)
        {
            const UStaticMesh* SM=Part?Part->GetStaticMesh():nullptr;
            if(!SM)continue;
            FString Mineral;
            const bool Plain=ProductionOreRocks::ParseMineralFromMesh(SM,Mineral)&&Mineral.IsEmpty();
            if(!Plain && ProductionOreRocks::ShoreRock(SM)==ProductionOreRocks::EShoreRock::None)continue;
            for(int32 I=0;I<Part->GetInstanceCount();++I)
            {
                FTransform Tf;
                if(Part->GetInstanceTransform(I,Tf,true) && (Plain||ProductionOreRocks::CanMineShore(*SM,Tf)))
                    Record(*SM,Tf,MineralStone,INDEX_NONE,false);
            }
        }
        for(const FForestOreSite& Site:Sites)
            Record(*LoadedMeshes[Site.MineralId][Site.Shape],Site.Transform,Site.MineralId,Site.PileIndex,Site.bHeroPillar);
        Root->SetArrayField(TEXT("points"),Points);
        FString Result;
        FJsonSerializer::Serialize(Root,TJsonWriterFactory<>::Create(&Result));
        return Result;
    }
```

第 1150–1157 行

```cpp
        const FBox Box = SM->GetBoundingBox();
        const bool bRooted = ProductionOreRocks::HasEmbeddedRoot(*SM);
        const FVector ScaledSize = Box.GetSize() * S.Transform.GetScale3D();
        const double RadiusLimit=(S.bHeroPillar?148.:110.)*(S.MineralId==MineralStone?ProductionOreRocks::GraniteImportScale:1.);
        const double RockR = FMath::Clamp(FMath::Max(ScaledSize.X, ScaledSize.Y) * (bRooted ? 0.44 : 0.50), 55.0, RadiusLimit);
        const double VisH = (bRooted ? FMath::Max(1.0, Box.Max.Z) : Box.GetSize().Z) * S.Transform.GetScale3D().Z;
        if (!IsClearOfStaticObstacles(Ctx, FVector(XY, GroundZ), RockR + 42.0, FMath::Max(90.0, VisH + 30.0))) ++ObstacleViolations;
        if (!HasWalkableMiningApproach(Ctx, SafeBounds, XY, GroundZ, RockR)) ++ApproachViolations;
```

## Source/FPSGAME/WorldGeneration/ForestOreHarvest.h

地表采集候选编号接口

第 55–65 行

```cpp

    /** 本地客户端固定矿点探索发现持久化（按 ProfileId + WorldId 隔离，单机/听服/专服客机通用）。 */
    bool IsPileDiscovered(const FGuid& ProfileId, const FGuid& WorldId, const TCHAR* Code);
    bool MarkPileDiscovered(const FGuid& ProfileId, const FGuid& WorldId, const TCHAR* Code);

    /** Tag 0xB 无损编解码（±1342 km，1 cm 精度；与静态树 0xA / 白崖 0x5 / 铁脉 0x4956 互不冲突）。 */
    uint64 EncodeCandidateId(uint8 MineralId, const FVector& WorldLocation);
    bool IsForestOreCandidate(uint64 CandidateId);
    bool DecodeCandidateId(uint64 CandidateId, uint8& OutMineralId, FVector2D& OutLocationXY);

    /** MineralId <-> 资源定义字符串（0 -> ""，1 -> "iron_ore"，2 -> "copper_ore"，3 -> "silver_ore"，4 -> "gold_ore"）。 */
```

## Source/FPSGAME/WorldGeneration/TemperateHillsProduction.cpp

地表矿岩和水岸实例归属、采尽通知

第 58–103 行

```cpp
    {
        if (const auto* Part=Cast<UStaticMeshComponent>(Component);
            Part && (Part->ComponentHasTag(TEXT("ForestHarvestOre"))
                || (Part->GetOwner()!=this && !Part->ComponentHasTag(TEXT("HarvestStump")))))
        {
            bool bKnownOreMesh=false;
            const auto* ISM=Cast<UInstancedStaticMeshComponent>(Part);
            const UStaticMesh* RockMesh=Part->GetStaticMesh();
            const uint8 MineralId=ForestOreHarvest::MineralIdForMesh(RockMesh,bKnownOreMesh);
            const bool bShore=!bKnownOreMesh &&
                ProductionOreRocks::ShoreRock(RockMesh)!=ProductionOreRocks::EShoreRock::None;
            if (bKnownOreMesh || bShore)
            {
                const bool bDynamicOre = Part->ComponentHasTag(TEXT("ForestHarvestOre"));
                if (bDynamicOre ? !bReady : (!bReady && !GetVillageSite().bPlaced)) return false;
                FTransform Transform=Part->GetComponentTransform();
                if (ISM && !ISM->GetInstanceTransform(Hit.Item,Transform,true)) return false;
                if (bShore && !ProductionOreRocks::CanMineShore(*RockMesh,Transform)) return false;
                const uint64 CandidateId=ForestOreHarvest::EncodeCandidateId(MineralId,Transform.GetLocation());
                if (!bDynamicOre && MineralId==ForestOreHarvest::MineralStone)
                {
                    const auto* Harvest=GetWorld()->GetSubsystem<UProductionHarvestSubsystem>();
                    if(!Harvest||!Harvest->OwnsSceneStone(Part,CandidateId))return false;
                }
                if (IsProductionDepleted(1,CandidateId))
                {
                    Reason=TEXT("此处矿脉已经采尽");
                    return false;
                }
                const FString OreDef=ForestOreHarvest::OreDefinitionForMineral(MineralId);
                Resource.World=const_cast<ATemperateHillsWorld*>(this);
                Resource.Layer=1;
                Resource.Transform=Transform;
                Resource.Mesh=FSoftObjectPath(RockMesh);
                Resource.Seed=ForestOreHarvest::SeedFor(CandidateId,uint32(Seed));
                Resource.CandidateId=CandidateId;
                Resource.Id=ProductionResourceId(1,CandidateId);
                Resource.Name=ProductionOreRocks::DisplayNameForOre(OreDef);
                Resource.RequiredTool=TEXT("pickaxe");
                const FVector Size=ProductionOreRocks::HarvestSize(*RockMesh,Transform);
                Resource.MaxHealth=ProductionTreeHealth::RockHealthForSize(Size,OreDef);
                Resource.Rewards.Add(TEXT("stone"),OreDef.IsEmpty()?ProductionOreRocks::StoneYield(Size):1);
                if (!OreDef.IsEmpty()) Resource.Rewards.Add(OreDef,2);
                return true;
            }
        }
```

第 321–323 行

```cpp
    if (Resource.Layer==1 && ForestOreHarvest::IsForestOreCandidate(Resource.CandidateId))
        if (auto* Harvest=GetWorld()->GetSubsystem<UProductionHarvestSubsystem>())
            Harvest->OnForestOreDepleted(Resource.CandidateId);
```

## Tools/Production/author_ore_vein_meshes_v2.py

保留花岗岩所有权，限制旧版批量生成器的矿种

第 1009–1014 行

```cpp
    only_env = os.environ.get("ORE_ONLY_MINERALS", "").strip()
    ores = tuple(m for m in MINERALS if m != "Stone")
    active_minerals = tuple(m.strip() for m in only_env.split(",") if m.strip()) if only_env else ores
    if not active_minerals or not set(active_minerals).issubset(ores):
        raise ValueError("For plain stones use Tools/Production/GraniteHarvest, not the V2 generator.")
    # The shared original blend is read by the spider and cavern authoring tools.
```

## Tools/Production/import_ore_vein_assets_v2.py

旧版批量导入器排除普通花岗岩与专属材质

第 892–896 行

```cpp
    only_env = os.environ.get("ORE_ONLY_MINERALS", "").strip()
    active_minerals = tuple(m.strip() for m in only_env.split(",") if m.strip()) if only_env else MINERALS
    if not active_minerals or not set(active_minerals).issubset(MINERALS):
        raise ValueError("Use GraniteHarvest/import_stone.py for Stone.")
    iron_only = (active_minerals == ("Iron",))
```

第 941–945 行

```cpp
        for path in old_receipt.get(field, []):
            if ("HillsGraniteMV" in path or "MI_OreHost_Stone." in path) and path not in target:
                target.append(path)
    receipt = {
        **old_receipt,
```
