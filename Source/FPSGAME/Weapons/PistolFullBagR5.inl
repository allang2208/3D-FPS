// In-memory legacy save objects only. Never load a player's slot or save to disk.
const TCHAR* Models[]={TEXT("ue_m1911"),TEXT("ue_pit_viper2011"),TEXT("ue_g18"),
    TEXT("ue_desert_eagle"),TEXT("ue_dan_wesson715"),TEXT("ue_rsh12")};
const TCHAR* Feeds[]={TEXT("m1911_polymer_ext_mag"),TEXT("ext_mag"),TEXT("g18_drum_50"),
    TEXT("ext_mag"),TEXT("dw715_speedloader"),TEXT("rsh12_speedloader_5")};
const TCHAR* Skins[]={TEXT("m1911_split_bolt"),TEXT("pit_viper_venom_bite"),TEXT("g18_pulse18"),
    TEXT("de50_ferro_mkiv"),TEXT(""),TEXT("")};
const auto RoundTrip=[](FColdSteelProfile& P)
{
    auto* Save=NewObject<UColdSteelProfileSave>();
    Save->Profile=P;
    TArray<uint8> Bytes;
    if(!UGameplayStatics::SaveGameToMemory(Save,Bytes)||!Bytes.Num())return false;
    const auto* Restored=Cast<UColdSteelProfileSave>(UGameplayStatics::LoadGameFromMemory(Bytes));
    if(!Restored)return false;
    P=Restored->Profile;
    return true;
};
const auto Identical=[](const TArray<FColdSteelItem>& Expected,const TArray<FColdSteelItem>& Actual)
{
    if(Expected.Num()!=Actual.Num())return false;
    TMap<FString,const FColdSteelItem*> ById;
    for(const auto& Item:Expected)
    {
        if(Item.InstanceId.IsEmpty()||ById.Contains(Item.InstanceId))return false;
        ById.Add(Item.InstanceId,&Item);
    }
    for(const auto& Item:Actual)
    {
        const FColdSteelItem* Wanted=nullptr;
        if(!ById.RemoveAndCopyValue(Item.InstanceId,Wanted)||!Wanted||
            !FColdSteelItem::StaticStruct()->CompareScriptStruct(Wanted,&Item,0))return false;
    }
    return ById.IsEmpty();
};
const auto RunFullBag=[&](int32 First,int32 Second,int32 Active,bool Extended)
{
    const FString Key=FString::Printf(TEXT("bag/%d/%d/%d/%s/"),First+1,Second+1,Active,Extended?TEXT("extended"):TEXT("normal"));
    FColdSteelProfile Legacy=Seed;
    Legacy.ActiveWeaponSlot=Active;Legacy.WarehouseLayoutVersion=1;Legacy.WarehousePages=1;
    if(Extended)
    {
        auto Pack=Model->CreateItem(TEXT("ue_pathfinder_backpack"));
        Pack.Place=1;Pack.Cell=14;Legacy.Items.Add(Pack);
    }
    const int32 Capacity=ColdSteelInventory::BagRows(Legacy.Items)*18;
    Check(Capacity==(Extended?126:72),Key+TEXT("actual bag rows"));
    for(int32 Cell=0;Cell<Capacity;++Cell)
    {
        auto Stack=Model->CreateItem(Cell%2?TEXT("seasoning_sugar"):TEXT("seasoning_salt"),1+Cell%73);
        Stack.Place=0;Stack.Cell=Cell;Stack.bLocked=(Cell%5==0);
        Legacy.Items.Add(MoveTemp(Stack));
    }
    auto Stashed=Model->CreateItem(TEXT("seasoning_salt"),17);
    Stashed.Place=4;Stashed.Cell=0;Legacy.Items.Add(Stashed);
    TMap<FString,FGunsmithParts> WantedParts;
    for(int32 Slot:{6,9})
    {
        const int32 Index=Slot==6?First:Second;
        if(Index<0)continue;
        auto Gun=Model->CreateItem(Models[Index]);
        Gun.Place=1;Gun.Cell=Slot+2;Gun.BackpackCell=13;
        Gun.Magazine=Slot==6?2:3;Gun.Reserve=Slot+21;Gun.VirtualMagazineAmmo=Slot==6?1:0;
        Gun.LoadedAmmoType=Model->AmmoDefinitionFor(Gun);
        Gun.bLocked=Slot==6;
        if(PistolAmmo::Revolver(Gun))PistolAmmo::SetCases(Gun,Gun.Magazine+1);
        TSharedPtr<FJsonObject> Data;
        if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Gun.Data),Data)||!Data)
        {Check(false,Key+TEXT("definition"));return;}
        auto Parts=MakeShared<FJsonObject>();
        FGunsmithParts Desired;
        Desired.Add(Index<4?TEXT("magazine"):TEXT("reload_device"),Feeds[Index]);
        Desired.Add(TEXT("tactical"),Slot==6?TEXT("blessed_laser"):TEXT("flashlight"));
        if(*Skins[Index])Desired.Add(TEXT("body"),Skins[Index]);
        for(const auto& K:Desired)Parts->SetStringField(K.Key,K.Value);
        Data->SetObjectField(TEXT("gunsmith_parts"),Parts);Data->SetNumberField(TEXT("gunsmith_version"),1);
        Gun.Data.Reset();FJsonSerializer::Serialize(Data.ToSharedRef(),TJsonWriterFactory<>::Create(&Gun.Data));
        WantedParts.Add(Gun.InstanceId,Desired);
        auto Book=Model->CreateItem(TEXT("ue_alchemy_spellbook"));Book.Place=1;Book.Cell=Slot;
        Legacy.Items.Add(Book);Legacy.Items.Add(Gun);
    }
    const auto PartsOK=[&](const FColdSteelProfile& P)
    {
        for(const auto& Entry:WantedParts)
        {
            const auto* Item=P.Items.FindByPredicate([&](const auto& I){return I.InstanceId==Entry.Key;});
            if(!Item||Item->LoadedAmmoType.IsEmpty())return false;
            const auto Installed=G->Installed(*Item);
            for(const auto& Pair:Entry.Value)
                if(Installed.FindRef(Pair.Key)!=Pair.Value||!G->Option(Item->Definition,Pair.Key,Pair.Value))return false;
        }
        return true;
    };
    bool Full=true;
    for(int32 Cell=0;Cell<Capacity;++Cell)Full&=ColdSteelInventory::Owner(Legacy.Items,0,Cell)!=INDEX_NONE;
    Check(Full&&PartsOK(Legacy),Key+TEXT("full occupied with active mods"));
    FString Reason;
    Check(!ColdSteelInventory::Validate(Legacy,Reason)&&Reason.Contains(TEXT("魔法书")),Key+TEXT("only legacy pair invalid"));
    const auto Original=Legacy.Items;
    auto Expected=Original;
    for(auto& Item:Expected)if(Item.Place==1&&Item.Cell!=14)
        Item.Cell+=Item.Cell==6||Item.Cell==9?2:-2;
    Check(RoundTrip(Legacy)&&Identical(Original,Legacy.Items),Key+TEXT("legacy deserialize"));
    for(bool Local:{true,false})
    {
        auto P=Legacy;
        const FString Prefix=Key+(Local?TEXT("local/"):TEXT("admission/"));
        bool Changed=false;
        const bool Migrated=Local?ColdSteelInventory::MigrateLegacyWoodFootprints(P,Changed,Reason):
            ColdSteelInventory::MigrateAuthoredGridFootprints(P,Changed,Reason);
        Check(Migrated&&Changed,Prefix+TEXT("migration ")+Reason);
        Check(Identical(Expected,P.Items)&&P.ActiveWeaponSlot==Active,Prefix+TEXT("only expected cells changed"));
        if(Local)Check(ColdSteelInventory::MigrateAuthoredGridFootprints(P,Changed,Reason),Prefix+TEXT("grid continuation"));
        Check(ColdSteelInventory::Validate(P,Reason)&&Identical(Expected,P.Items)&&PartsOK(P),Prefix+TEXT("valid items and modifications"));
        Check(RoundTrip(P)&&Identical(Expected,P.Items)&&PartsOK(P),Prefix+TEXT("resave reload"));
        bool WoodChanged=false,GridChanged=false;
        const bool Repeated=ColdSteelInventory::MigrateLegacyWoodFootprints(P,WoodChanged,Reason)&&
            ColdSteelInventory::MigrateAuthoredGridFootprints(P,GridChanged,Reason);
        Check(Repeated&&!WoodChanged&&!GridChanged&&ColdSteelInventory::Validate(P,Reason)&&
            Identical(Expected,P.Items)&&P.ActiveWeaponSlot==Active&&PartsOK(P),Prefix+TEXT("idempotent"));
    }
    // The comparison must reject same-length substitution and lost attachment data.
    auto Corrupt=Expected;Corrupt[1]=Corrupt[0];
    Check(!Identical(Expected,Corrupt),Key+TEXT("duplicate detected"));
    Corrupt=Expected;Corrupt.Last().Data.Reset();
    Check(!Identical(Expected,Corrupt),Key+TEXT("lost mod data detected"));
    Corrupt=Expected;Corrupt.Pop();
    Check(!Identical(Expected,Corrupt),Key+TEXT("missing item detected"));
};
for(int32 I=0;I<UE_ARRAY_COUNT(Models);++I)
{
    RunFullBag(I,INDEX_NONE,6,false);
    RunFullBag(INDEX_NONE,I,9,true);
    for(int32 J=0;J<UE_ARRAY_COUNT(Models);++J)
        RunFullBag(I,J,(I+J)%2?9:6,(I+J)%2!=0);
}
