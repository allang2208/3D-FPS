#include "PotionUseMotion.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonSerializer.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

void FPotionUseMotion::Load(bool bMana,const TCHAR* Definition)
{
    FoodBiteTrack.Reset();
    FString Text;TSharedPtr<FJsonObject> Root;
    if(!FFileHelper::LoadFileToString(Text,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/potion_use_motion.json"))) ||
        !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Root))return;
    const auto Vec=[](const TSharedPtr<FJsonObject>& O,const TCHAR* Name,FVector& V)
    {
        const TArray<TSharedPtr<FJsonValue>>* A=nullptr;
        if(O->TryGetArrayField(Name,A)&&A->Num()==3)V=FVector((*A)[0]->AsNumber(),(*A)[1]->AsNumber(),(*A)[2]->AsNumber());
    };
    const auto Family=Root->GetObjectField(Definition?Definition:(bMana?TEXT("mp_potion"):TEXT("hp_potion")));
    const auto Times=Family->HasField(TEXT("times"))?Family->GetObjectField(TEXT("times")):Root->GetObjectField(TEXT("times"));
    Grab=Times->GetNumberField(TEXT("grab"));Uncap=Times->GetNumberField(TEXT("uncap"));
    DrinkStart=Times->GetNumberField(TEXT("drink_start"));DrinkEnd=Times->GetNumberField(TEXT("drink_end"));
    Contact=Times->GetNumberField(TEXT("contact"));Release=Times->GetNumberField(TEXT("release"));
    Recover=Times->GetNumberField(TEXT("recover"));Duration=Times->GetNumberField(TEXT("duration"));
    Vec(Root,TEXT("shoulder"),Shoulder);Vec(Root,TEXT("elbow_pole"),Pole);
    Vec(Family,TEXT("grip_in_palm"),GripInPalm);GripHeight=Family->GetNumberField(TEXT("grip_height"));
    bHasObjectGrip=Family->HasField(TEXT("grip_in_object"));
    ObjectGrip=FVector::ZeroVector;Vec(Family,TEXT("grip_in_object"),ObjectGrip);
    bTwoHanded=false;Family->TryGetBoolField(TEXT("two_handed"),bTwoHanded);
    bIndependentRightHand=false;Family->TryGetBoolField(TEXT("independent_right_hand"),bIndependentRightHand);
    LeftObjectScale=1.f;if(Family->HasField(TEXT("left_object_scale")))LeftObjectScale=FMath::Clamp(float(Family->GetNumberField(TEXT("left_object_scale"))),0.1f,4.f);
    RightObjectScale=1.f;if(Family->HasField(TEXT("right_object_scale")))RightObjectScale=FMath::Clamp(float(Family->GetNumberField(TEXT("right_object_scale"))),0.1f,4.f);
    SecondSwallowTime=-1.f;if(Family->HasField(TEXT("second_swallow_time")))SecondSwallowTime=float(Family->GetNumberField(TEXT("second_swallow_time")));
    BowlDrinkTime=-1.f;if(Family->HasField(TEXT("bowl_drink_time")))BowlDrinkTime=float(Family->GetNumberField(TEXT("bowl_drink_time")));
    RightObjectGrip=FVector::ZeroVector;Vec(Family,TEXT("right_grip_in_object"),RightObjectGrip);Vec(Family,TEXT("right_grip_in_palm"),RightGripInPalm);
    bHasBiteInObject=Family->HasField(TEXT("bite_in_object"));
    BiteInObject=FVector::ZeroVector;Vec(Family,TEXT("bite_in_object"),BiteInObject);
    FVector ObjectEuler=FVector::ZeroVector,RightObjectEuler=FVector::ZeroVector;
    Vec(Family,TEXT("object_rotation"),ObjectEuler);Vec(Family,TEXT("right_object_rotation"),RightObjectEuler);
    ObjectRotation=FRotator(ObjectEuler.X,ObjectEuler.Y,ObjectEuler.Z).Quaternion();
    RightObjectRotation=FRotator(RightObjectEuler.X,RightObjectEuler.Y,RightObjectEuler.Z).Quaternion();
    FVector PalmEuler=FVector::ZeroVector,RightPalmEuler=FVector::ZeroVector;
    Vec(Family,TEXT("palm_rotation"),PalmEuler);Vec(Family,TEXT("right_palm_rotation"),RightPalmEuler);
    PalmRotation=FRotator(PalmEuler.X,PalmEuler.Y,PalmEuler.Z).Quaternion();
    RightPalmRotation=FRotator(RightPalmEuler.X,RightPalmEuler.Y,RightPalmEuler.Z).Quaternion();
    bOpensContainer=true;Family->TryGetBoolField(TEXT("opens_container"),bOpensContainer);
    const auto ReadLocalRotations=[](const TSharedPtr<FJsonObject>& O,FPotionDigitPose& D)
    {
        D.bHasLocalRotations=false;
        D.KeyRotations.Reset();
        const TArray<TSharedPtr<FJsonValue>>* Rotations=nullptr;
        if(O->TryGetArrayField(TEXT("local_rotations"),Rotations)&&Rotations->Num()==3)
        {
            bool Valid=true;
            for(int32 I=0;I<3;++I)
            {
                const TArray<TSharedPtr<FJsonValue>>* Q=nullptr;
                if(!(*Rotations)[I]->TryGetArray(Q)||Q->Num()!=4){Valid=false;break;}
                D.LocalRotations[I]=FQuat((*Q)[0]->AsNumber(),(*Q)[1]->AsNumber(),(*Q)[2]->AsNumber(),(*Q)[3]->AsNumber()).GetNormalized();
            }
            if(Valid)D.bHasLocalRotations=true;
        }
        const TArray<TSharedPtr<FJsonValue>>* KeysArray=nullptr;
        if(O->TryGetArrayField(TEXT("key_rotations"),KeysArray))
        {
            for(const auto& Val:*KeysArray)
            {
                const auto KO=Val->AsObject();
                const TArray<TSharedPtr<FJsonValue>>* KRot=nullptr;
                if(!KO||!KO->TryGetArrayField(TEXT("rotations"),KRot)||KRot->Num()!=3)continue;
                FPotionDigitKey Key;Key.Time=float(KO->GetNumberField(TEXT("time")));
                bool Valid=true;
                for(int32 I=0;I<3;++I)
                {
                    const TArray<TSharedPtr<FJsonValue>>* Q=nullptr;
                    if(!(*KRot)[I]->TryGetArray(Q)||Q->Num()!=4){Valid=false;break;}
                    Key.Rotations[I]=FQuat((*Q)[0]->AsNumber(),(*Q)[1]->AsNumber(),(*Q)[2]->AsNumber(),(*Q)[3]->AsNumber()).GetNormalized();
                }
                if(Valid)D.KeyRotations.Add(Key);
            }
            if(!D.KeyRotations.IsEmpty())D.bHasLocalRotations=true;
        }
    };
    Digits.Reset();
    for(const auto& Pair:Family->GetObjectField(TEXT("digits"))->Values)
    {
        FPotionDigitPose D;Vec(Pair.Value->AsObject(),TEXT("spread"),D.Spread);Vec(Pair.Value->AsObject(),TEXT("flex"),D.Flex);
        Pair.Value->AsObject()->TryGetBoolField(TEXT("preserve_native_roll"),D.bPreserveNativeRoll);
        ReadLocalRotations(Pair.Value->AsObject(),D);
        Digits.Add(FName(*Pair.Key),D);
    }
    RightDigits.Reset();
    const TSharedPtr<FJsonObject>* RightDigitData=nullptr;
    if(Family->TryGetObjectField(TEXT("right_digits"),RightDigitData))
        for(const auto& Pair:(*RightDigitData)->Values)
        {
            FPotionDigitPose D;Vec(Pair.Value->AsObject(),TEXT("spread"),D.Spread);Vec(Pair.Value->AsObject(),TEXT("flex"),D.Flex);
            Pair.Value->AsObject()->TryGetBoolField(TEXT("preserve_native_roll"),D.bPreserveNativeRoll);
            ReadLocalRotations(Pair.Value->AsObject(),D);
            RightDigits.Add(FName(*Pair.Key),D);
        }
    const TSharedPtr<FJsonObject>* RightThumbData=nullptr;
    bHasRightThumb=Family->TryGetObjectField(TEXT("right_thumb"),RightThumbData);
    if(bHasRightThumb)
    {
        RightThumb.bPreserveNativeRoll=false;
        (*RightThumbData)->TryGetBoolField(TEXT("preserve_native_roll"),RightThumb.bPreserveNativeRoll);
        Vec(*RightThumbData,TEXT("spread"),RightThumb.Spread);
        Vec(*RightThumbData,TEXT("flex"),RightThumb.Flex);
        ReadLocalRotations(*RightThumbData,RightThumb);
    }
    Keys.Reset();
    for(const auto& Value:(Family->HasField(TEXT("keys"))?Family->GetArrayField(TEXT("keys")):Root->GetArrayField(TEXT("keys"))))
    {
        const auto O=Value->AsObject();FPotionMotionKey K;FVector Euler;
        K.Time=O->GetNumberField(TEXT("time"));Vec(O,TEXT("grip"),K.Grip);Vec(O,TEXT("rotation"),Euler);
        K.Rotation=FRotator(Euler.X,Euler.Y,Euler.Z).Quaternion();Keys.Add(K);
    }
    RightKeys.Reset();
    const TArray<TSharedPtr<FJsonValue>>* RightKeyArray=nullptr;
    if(Family->TryGetArrayField(TEXT("right_keys"),RightKeyArray))
    {
        for(const auto& Value:*RightKeyArray)
        {
            const auto O=Value->AsObject();FPotionMotionKey K;FVector Euler=FVector::ZeroVector;
            K.Time=O->GetNumberField(TEXT("time"));Vec(O,TEXT("grip"),K.Grip);Vec(O,TEXT("rotation"),Euler);
            K.Rotation=FRotator(Euler.X,Euler.Y,Euler.Z).Quaternion();RightKeys.Add(K);
        }
    }
}

void FPotionUseMotion::PrepareFirstPersonFood(const FVector& MeshTop)
{
    if(Keys.IsEmpty()||bIndependentRightHand)return;
    BiteFromGrip=ObjectRotation.RotateVector((bHasBiteInObject?BiteInObject:MeshTop)-ObjectGripPoint());
    const FTransform ContactGrip=GripAt(Contact);
    const FVector ContactBite=ContactGrip.TransformPosition(BiteFromGrip);
    const bool ReturnsForward=GripAt(Release).TransformPosition(BiteFromGrip).X>ContactBite.X+1.;
    FoodBiteTrack.Reset(Keys.Num());
    for(auto& Key:Keys)
    {
        FVector Bite=Key.Grip+Key.Rotation.RotateVector(BiteFromGrip);
        // Several original single-hand tracks return the food up to 23 cm
        // forward after the bite. Lower it out of view at its contact depth;
        // preserve the wrist/food angle so a long loaf cannot pivot into the eye.
        if(ReturnsForward&&Key.Time>Contact)
        {
            Bite.X=ContactBite.X;
            Bite.Z=FMath::Min(Bite.Z,ContactBite.Z);
            Key.Rotation=ContactGrip.GetRotation();
        }
        FoodBiteTrack.Add(Bite);
    }
}

FTransform FPotionUseMotion::GripAt(float Age) const
{
    if(Keys.IsEmpty())return FTransform::Identity;
    const bool Food=FoodBiteTrack.Num()==Keys.Num();
    const bool Monotone=Food||bIndependentRightHand;
    const auto Position=[&](int32 J){return Food?FoodBiteTrack[J]:Keys[J].Grip;};
    const auto Grip=[&](const FQuat& Rotation,const FVector& Point)
    {
        return FTransform(Rotation,Food?Point-Rotation.RotateVector(BiteFromGrip):Point);
    };
    for(int32 I=1;I<Keys.Num();++I)if(Age<=Keys[I].Time)
    {
        const auto& A=Keys[I-1];const auto& B=Keys[I];
        const float T=FMath::Clamp((Age-A.Time)/FMath::Max(.001f,B.Time-A.Time),0.f,1.f);
        // Hermite tangents carry the bottle through the lift and throw. The
        // drinking plateau has stationary keys, so the rim stays by the mouth.
        const auto Tangent=[&](int32 J)
        {
            if(J==0||J==Keys.Num()-1)return FVector::ZeroVector;
            const FVector Before=Position(J)-Position(J-1),After=Position(J+1)-Position(J);
            if(Before.IsNearlyZero(.01)||After.IsNearlyZero(.01))return FVector::ZeroVector;
            if(!Monotone)return (Before+After)/(Keys[J+1].Time-Keys[J-1].Time);
            // Stationary/extremal coordinates at the lips must not overshoot
            // between keys. Steffen's monotone cubic slope also handles
            // the uneven key spacing without flattening a continuing lift.
            const double PrevTime=Keys[J].Time-Keys[J-1].Time,NextTime=Keys[J+1].Time-Keys[J].Time;
            const FVector In=Before/PrevTime,Out=After/NextTime;
            const FVector Mean=(In*NextTime+Out*PrevTime)/(PrevTime+NextTime);
            FVector Slope=FVector::ZeroVector;
            for(int32 Axis=0;Axis<3;++Axis)
                if(In[Axis]*Out[Axis]>0.)
                    Slope[Axis]=FMath::Sign(In[Axis])*FMath::Min3(2.*FMath::Abs(In[Axis]),2.*FMath::Abs(Out[Axis]),FMath::Abs(Mean[Axis]));
            return Slope;
        };
        const FVector P=FMath::CubicInterp(Position(I-1),Tangent(I-1)*(B.Time-A.Time),Position(I),Tangent(I)*(B.Time-A.Time),T);
        return Grip(FQuat::Slerp(A.Rotation,B.Rotation,Ease(T)).GetNormalized(),P);
    }
    return Grip(Keys.Last().Rotation,Position(Keys.Num()-1));
}
FTransform FPotionUseMotion::RightGripAt(float Age) const
{
    if(RightKeys.IsEmpty())return FTransform::Identity;
    for(int32 I=1;I<RightKeys.Num();++I)if(Age<=RightKeys[I].Time)
    {
        const auto& A=RightKeys[I-1];const auto& B=RightKeys[I];
        const float T=FMath::Clamp((Age-A.Time)/FMath::Max(.001f,B.Time-A.Time),0.f,1.f);
        const auto Tangent=[&](int32 J)
        {
            if(J==0||J==RightKeys.Num()-1)return FVector::ZeroVector;
            const FVector Before=RightKeys[J].Grip-RightKeys[J-1].Grip,After=RightKeys[J+1].Grip-RightKeys[J].Grip;
            if(Before.IsNearlyZero(.01)||After.IsNearlyZero(.01))return FVector::ZeroVector;
            const double PrevTime=RightKeys[J].Time-RightKeys[J-1].Time,NextTime=RightKeys[J+1].Time-RightKeys[J].Time;
            const FVector In=Before/PrevTime,Out=After/NextTime;
            const FVector Mean=(In*NextTime+Out*PrevTime)/(PrevTime+NextTime);
            FVector Slope=FVector::ZeroVector;
            for(int32 Axis=0;Axis<3;++Axis)
                if(In[Axis]*Out[Axis]>0.)
                    Slope[Axis]=FMath::Sign(In[Axis])*FMath::Min3(2.*FMath::Abs(In[Axis]),2.*FMath::Abs(Out[Axis]),FMath::Abs(Mean[Axis]));
            return Slope;
        };
        const FVector P=FMath::CubicInterp(A.Grip,Tangent(I-1)*(B.Time-A.Time),B.Grip,Tangent(I)*(B.Time-A.Time),T);
        return FTransform(FQuat::Slerp(A.Rotation,B.Rotation,Ease(T)).GetNormalized(),P);
    }
    return FTransform(RightKeys.Last().Rotation,RightKeys.Last().Grip);
}
FTransform FPotionUseMotion::BottleAt(float Age) const
{
    const FTransform G=GripAt(Age);
    const FQuat Rotation=G.GetRotation()*ObjectRotation;
    return FTransform(Rotation,G.GetLocation()-Rotation.RotateVector(ObjectGripPoint()*LeftObjectScale),FVector(LeftObjectScale));
}
FTransform FPotionUseMotion::ObjectFromPalm(const FTransform& PalmWorld) const
{
    const FQuat Rotation=PalmWorld.GetRotation()*PalmBasis().Inverse()*ObjectRotation;
    return FTransform(Rotation,PalmWorld.TransformPosition(GripInPalm)-Rotation.RotateVector(ObjectGripPoint()*LeftObjectScale),FVector(LeftObjectScale));
}
FTransform FPotionUseMotion::RightObjectFromPalm(const FTransform& RightPalmWorld) const
{
    const FQuat Rotation=RightPalmWorld.GetRotation()*PalmBasis(true).Inverse()*RightObjectRotation;
    return FTransform(Rotation,RightPalmWorld.TransformPosition(RightGripInPalm)-Rotation.RotateVector(RightObjectGrip*RightObjectScale),FVector(RightObjectScale));
}
FQuat FPotionUseMotion::PalmBasis(bool bRight) const
{
    return FRotationMatrix::MakeFromXZ(FVector::ForwardVector,bRight?-FVector::RightVector:FVector::RightVector).ToQuat()*
        (bRight?RightPalmRotation:PalmRotation);
}
FTransform FPotionUseMotion::PalmAt(float Age) const
{
    const FTransform G=GripAt(Age);
    const FQuat Palm=G.GetRotation()*PalmBasis();
    return FTransform(Palm,G.GetLocation()-Palm.RotateVector(GripInPalm));
}
FTransform FPotionUseMotion::RightPalmAt(float Age) const
{
    const FTransform G=RightGripAt(Age);
    const FQuat Palm=G.GetRotation()*PalmBasis(true);
    return FTransform(Palm,G.GetLocation()-Palm.RotateVector(RightGripInPalm));
}
float FPotionUseMotion::Layer(float Age) const
{
    return Ease(Age/Grab)*(1.f-Ease((Age-Recover)/(Duration-Recover)));
}
FQuat FPotionDigitPose::SampleLocalRotation(int32 Segment,float Age,float Closure) const
{
    if(Segment<0||Segment>2)return FQuat::Identity;
    if(KeyRotations.IsEmpty())return FQuat::Slerp(FQuat::Identity,LocalRotations[Segment],Closure).GetNormalized();
    FQuat Target=KeyRotations[0].Rotations[Segment];
    if(Age<=KeyRotations[0].Time)Target=KeyRotations[0].Rotations[Segment];
    else if(Age>=KeyRotations.Last().Time)Target=KeyRotations.Last().Rotations[Segment];
    else
    {
        for(int32 I=1;I<KeyRotations.Num();++I)
        {
            if(Age<=KeyRotations[I].Time)
            {
                const float T=FMath::Clamp((Age-KeyRotations[I-1].Time)/FMath::Max(.001f,KeyRotations[I].Time-KeyRotations[I-1].Time),0.f,1.f);
                Target=FQuat::Slerp(KeyRotations[I-1].Rotations[Segment],KeyRotations[I].Rotations[Segment],FPotionUseMotion::Ease(T)).GetNormalized();
                break;
            }
        }
    }
    return FQuat::Slerp(FQuat::Identity,Target,Closure).GetNormalized();
}

float FPotionUseMotion::FingerClosure(float Age) const
{
    // A two-hand food stays grasped until its visibility window has ended.
    const float OpenAt=bTwoHanded||!FoodBiteTrack.IsEmpty()?Release:Release-.025f;
    return Ease((Age-Grab*.42f)/(Grab*.58f))*(1.f-Ease((Age-OpenAt)/.08f));
}
