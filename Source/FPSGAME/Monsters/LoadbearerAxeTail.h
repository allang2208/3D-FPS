#pragma once
#include "CoreMinimal.h"
#include "Components/StaticMeshComponent.h"

// Two short pendulums at the haft end. In contrast to the arm chain the welded
// pendant has no skeleton. Send local-space rotation deltas to the isolated material.
struct FLoadbearerAxeTail
{
    FVector Last[3]{};
    FVector Speed[3]{};
    double LastTime=-1.;
    bool bDriven=false;

    void Reset(UStaticMeshComponent& Mesh)
    {
        if(bDriven)
        {
            Mesh.SetCustomPrimitiveDataVector4f(0,FVector4f(0,0,0,1));
            Mesh.SetCustomPrimitiveDataVector4f(4,FVector4f(0,0,0,1));
        }
        bDriven=false;
        LastTime=-1.;
    }

    void Step(UStaticMeshComponent& Mesh,const FTransform& WorldFrame,double Now,double FloorZ)
    {
        static const FVector Rest[]={{-60.977765,3.451372,4.505573},{-71.999660,3.783011,1.956484},
            {-83.215343,21.858489,12.600521}};
        const FVector Pin=WorldFrame.TransformPosition(Rest[0]);
        const double Dt=Now-LastTime;
        if(LastTime<0. || Dt>.12 || FVector::DistSquared(Last[0],Pin)>FMath::Square(175.))
        {
            Reset(Mesh);
            for(int32 I=0;I<3;++I)
            {
                Last[I]=WorldFrame.TransformPosition(Rest[I]);
                Speed[I]=FVector::ZeroVector;
            }
            LastTime=Now;
            return;
        }
        if(Dt<=UE_SMALL_NUMBER)return;
        LastTime=Now;
        const int32 Steps=FMath::Clamp(FMath::CeilToInt(Dt*120.-.0001),1,12);
        const double H=Dt/Steps;
        const double Drag=FMath::Exp(-7.5*H);
        const FVector Origin=Last[0];
        const double Scale=WorldFrame.GetScale3D().GetAbsMax();
        for(int32 Step=1;Step<=Steps;++Step)
        {
            Last[0]=FMath::Lerp(Origin,Pin,double(Step)/Steps);
            for(int32 I=1;I<=2;++I)
            {
                const FVector Prior=Last[I];
                const FVector Axis=WorldFrame.TransformVectorNoScale(Rest[I]-Rest[I-1]).GetSafeNormal();
                const double L=FVector::Distance(Rest[I],Rest[I-1])*Scale;
                const FVector Aim=Last[I-1]+Axis*L;
                FVector Next=Prior+Speed[I]*(H*Drag)+(FVector(0.,0.,-980.)+(Aim-Prior)*(I==1?57.:30.))*(H*H);
                Next.Z=FMath::Max(Next.Z,FloorZ+3.*Scale);
                const FVector Toward=(Next-Last[I-1]).GetSafeNormal(UE_SMALL_NUMBER,Axis);
                const FQuat Q=FQuat::FindBetweenNormals(Axis,Toward);
                const double Angle=Q.GetAngle();
                const double MaxAngle=I==1?.98:1.45;
                const FVector Dir=Angle>MaxAngle?FQuat::Slerp(FQuat::Identity,Q,MaxAngle/Angle).RotateVector(Axis):Toward;
                Last[I]=Last[I-1]+Dir*L;
                Speed[I]=((Last[I]-Prior)/H).GetClampedToMaxSize(800.*Scale);
                if(Last[I].Z<FloorZ+4.*Scale)Speed[I]*=.56;
            }
        }
        for(int32 I=1;I<=2;++I)
        {
            const FVector Local=WorldFrame.InverseTransformVectorNoScale(Last[I]-Last[I-1]).GetSafeNormal();
            const FQuat Q=FQuat::FindBetweenNormals((Rest[I]-Rest[I-1]).GetSafeNormal(),Local);
            Mesh.SetCustomPrimitiveDataVector4f((I-1)*4,FVector4f(float(Q.X),float(Q.Y),float(Q.Z),float(Q.W)));
        }
        bDriven=true;
    }
};
