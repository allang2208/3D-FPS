// Isolated commandlet. Exercise real authority handlers, not an RPC transport substitute.
FString AuditPath,AuditPayload;
TSharedPtr<FJsonObject> AuditCases;
if(!FParse::Value(*Params,TEXT("PistolAuthorityPlan="),AuditPath) ||
    !FFileHelper::LoadFileToString(AuditPayload,*AuditPath) ||
    !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(AuditPayload),AuditCases) ||
    !AuditCases || !AuditCases->HasTypedField<EJson::Array>(TEXT("cases")))
{
    Check(false,TEXT("invalid authority audit plan"));
}
else
{
    TSet<FString> Done;
    for(const auto& Record:AuditCases->GetArrayField(TEXT("cases")))
    {
        const auto J=Record->AsObject();
        const FString Key=J->GetStringField(TEXT("case_id"));
        Check(!Done.Contains(Key),Key+TEXT("/distinct"));
        Done.Add(Key);
        for(int32 Active:{6,9})
        {
            const FString Prefix=Key+FString::Printf(TEXT("/%d/"),Active);
            const int32 Aux=Active==6?8:11;
            TArray<FColdSteelItem> Loadout;
            for(int32 Side=0;Side<2;++Side)
            {
                const auto Id=J->GetStringField(Side?TEXT("off"):TEXT("main"));
                if(Id.IsEmpty())continue;
                auto Item=Model->CreateItem(Id);
                Item.Cell=Side?Aux:Active;Item.Place=1;
                if(ColdSteelInventory::IsDualPistol(Item))
                {
                    Item.Magazine=Side?3:2;Item.VirtualMagazineAmmo=0;
                    PistolAmmo::SetCases(Item,PistolAmmo::Revolver(Item)?(Id==TEXT("ue_rsh12")?5:6):Item.Magazine);
                }
                Loadout.Add(Item);
            }
            Configure(Loadout,100,Active);
            const bool Book=J->GetStringField(TEXT("main"))==TEXT("ue_alchemy_spellbook");
            for(const auto& Actual:Loadout)
            {
                if(!ColdSteelInventory::IsDualPistol(Actual))continue;
                const int32 Side=Actual.Cell==Aux?1:0;
                const FString Tag=Prefix+(Side?TEXT("L/"):TEXT("R/"));
                const auto& Id=Actual.InstanceId;
                const auto* Other=Shadow->Equipped(Side?Active:Aux);
                const FString Opposite=Other?Other->InstanceId:FString();
                const int32 OtherCount=Other?Other->Magazine:0;
                const auto* Equipped=Shadow->Equipped(Actual.Cell);
                Check(Equipped&&Equipped->InstanceId==Id&&Id!=Opposite,Tag+TEXT("instance"));
                if(!Equipped)continue;
                const FString Ammo=Shadow->AmmoDefinitionFor(*Equipped);
                const int64 Before=Shadow->PouchCount(Ammo);
                PS->ServerRememberPistolShot_Implementation(++Shot,Id,Active,1,Pawn);
                const auto* Paid=PS->RegisteredPistolShots.Find(Shot);
                const auto* Current=Shadow->FindItem(Id);
                const bool Debit=Paid&&Paid->Item.InstanceId==Id&&Current&&Current->Magazine==Actual.Magazine-1;
                Check(Book?(!Paid&&Current&&Current->Magazine==Actual.Magazine):Debit,Tag+(Book?TEXT("shot rejected"):TEXT("shot debited")));
                PS->ServerPistolReload_Implementation(++Control,Id,TEXT(""),Active,Pawn);
                const auto* Fresh=PS->PistolReloads.Find(Id);
                Check(Fresh&&(Book?Fresh->Rejected:Fresh->Active&&Fresh->Side==Side),Tag+(Book?TEXT("reload rejected"):TEXT("reload accepted")));
                Complete(Id);
                Current=Shadow->FindItem(Id);
                if(Current)
                {
                    const int32 Cap=G->CalculateItem(*Current,G->Installed(*Current)).Capacity;
                    Check(Book?(Current->Magazine==Actual.Magazine&&Shadow->PouchCount(Ammo)==Before):
                        Current->Magazine==Cap&&Shadow->PouchCount(Ammo)==Before-(Cap-Actual.Magazine+1),Tag+TEXT("reserve and magazine"));
                }else Check(false,Tag+TEXT("weapon disappeared"));
                if(!Opposite.IsEmpty())
                {
                    const auto* O=Shadow->FindItem(Opposite);
                    Check(O&&O->Magazine==OtherCount,Tag+TEXT("opposite unaffected"));
                }
                PS->ServerRememberPistolShot_Implementation(++Shot,Id,Active==6?9:6,1,Pawn);
                Check(!PS->RegisteredPistolShots.Contains(Shot),Tag+TEXT("inactive group rejected"));
            }
        }
    }
    Check(Done.Num()>0,TEXT("nonempty authority plan"));
}
