#include "MothFilament.h"
#include "CrimsonAntlerMoth.h"
#include "MonsterTargeting.h"
#include "../Skills/MagicOcclusion.h"
#include "Components/SkeletalMeshComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "DynamicMeshBuilder.h"
#include "Materials/MaterialInterface.h"
#include "PrimitiveSceneProxy.h"
#include "RenderingThread.h"
#include "SceneView.h"

void UMothExposure::Pulse(APawn* Pawn,bool bSong)
{
	Recipient=Pawn;
	if(bSong) AmberTime=.92f;
	else MistTime=.70f;
	EnableModifier();
}

bool UMothExposure::ModifyCamera(float Dt,FMinimalViewInfo& InOutPOV)
{
	AmberTime=FMath::Max(0.f,AmberTime-Dt);
	MistTime=FMath::Max(0.f,MistTime-Dt);
	if(!CameraOwner || !Recipient.IsValid() || GetViewTarget()!=Recipient.Get() ||
		!Recipient->IsLocallyControlled() || (AmberTime<=0 && MistTime<=0))
	{
		AmberTime=MistTime=0.f;
		DisableModifier(true);
		return false;
	}
	const bool bAmber=AmberTime>0;
	const float U=bAmber ? AmberTime/.92f : MistTime/.70f;
	const float Weight=FMath::SmoothStep(0.f,.68f,U)*(1.f-FMath::SmoothStep(.88f,1.f,U));
	FPostProcessSettings PP;
	PP.bOverride_SceneColorTint=true;
	PP.bOverride_SceneFringeIntensity=true;
	PP.bOverride_VignetteIntensity=true;
	PP.SceneColorTint=bAmber?FLinearColor(1.13f,.87f,.57f):FLinearColor(1.06f,.76f,.95f);
	PP.SceneFringeIntensity=bAmber?2.35f:.90f;
	PP.VignetteIntensity=bAmber?.83f:.66f;
	CameraOwner->AddCachedPPBlend(PP,Weight*(bAmber?.72f:.43f));
	return false;
}

struct FMothInkFrame
{
	struct FPoint { FVector3f P; FVector2f UV; FColor Ink; };
	struct FFlake { FVector3f P; float X,Y,Angle; FColor Ink; };
	TArray<FPoint> Strips;
	TArray<FFlake> Dust;

	template<class Emit>
	void Vertices(const FVector& Camera,Emit Add) const
	{
		for (const FPoint& Pt : Strips) Add(Pt);
		for (const auto& F : Dust)
		{
			const FVector3f View=(FVector3f(Camera)-F.P).GetSafeNormal();
			const FVector3f Side=FVector3f::CrossProduct(FVector3f::UpVector,View).GetSafeNormal(1.e-7f,FVector3f::RightVector);
			const FVector3f Up=FVector3f::CrossProduct(View,Side);
			float S,C;
			FMath::SinCos(&S,&C,F.Angle);
			const FVector3f X=(Side*C+Up*S)*F.X, Y=(Up*C-Side*S)*F.Y;
			Add(FPoint{F.P-X-Y,{-1,-1},F.Ink}); Add(FPoint{F.P+X-Y,{1,-1},F.Ink});
			Add(FPoint{F.P+X+Y,{1,1},F.Ink}); Add(FPoint{F.P-X+Y,{-1,1},F.Ink});
		}
	}
};

namespace MothPaint
{
using V=FVector;
using FramePtr=TSharedPtr<const FMothInkFrame,ESPMode::ThreadSafe>;
using State=ECrimsonAntlerMothState;
static const FColor Rose(255,13,30), Gold(255,141,32), Silk(255,172,118), Plum(110,10,105), Lilac(195,80,245);
static const FName Bones[]={TEXT("thorax"),TEXT("head"),TEXT("antenna_l_02"),TEXT("antenna_r_02"),
	TEXT("wing_l_04"),TEXT("wing_r_04"),TEXT("leg_fore_l_03"),TEXT("leg_fore_r_03")};
static float Fade(float T,float Begin,float Peak,float End)
{
	return FMath::SmoothStep(Begin,Peak,T)*(1.f-FMath::SmoothStep(Peak,End,T));
}
static V Rad(float A){return V(FMath::Cos(A),FMath::Sin(A),0);}
static V Vertical(float A){return V(0,FMath::Cos(A),FMath::Sin(A));}
static float Seed(int32 I){return FMath::Frac(.75487766f*float(1+I));}
static FColor Shade(FColor C,float K)
{
	C.A=uint8(255.f*FMath::Clamp(K,0.f,1.f));
	return C;
}

struct FBrush
{
	FMothInkFrame& Out;
	void Flake(const V& P,float X,float Y,float Angle,FColor C,float K)
	{
		if (K>.004f) Out.Dust.Add({FVector3f(P),X,Y,Angle,Shade(C,K)});
	}
	void Strand(const V& A,const V& B,const V& Wa,const V& Wb,FColor C,float Ka,float Kb)
	{
		if (Ka<.004f && Kb<.004f) return;
		Out.Strips.Add({FVector3f(A-Wa),{0,-1},Shade(C,Ka)});
		Out.Strips.Add({FVector3f(A+Wa),{0,1},Shade(C,Ka)});
		Out.Strips.Add({FVector3f(B+Wb),{0,1},Shade(C,Kb)});
		Out.Strips.Add({FVector3f(B-Wb),{0,-1},Shade(C,Kb)});
	}
	void Stroke(const V& A,const V& B,const V& W,FColor C,float K)
	{
		if (K<=.004f) return;
		const V Bend=V::CrossProduct((B-A).GetSafeNormal(),W)*.73;
		auto Point=[&](float S){return A+(B-A)*S+Bend*(4*S*(1-S));};
		for(int I=0;I<9;++I)
		{
			const float U=I/9.f,R=(I+1)/9.f;
			const float P=FMath::Sin(PI*U),Q=FMath::Sin(PI*R);
			const V X=Point(U),Y=Point(R);
			Strand(X,Y,W*P,W*Q,C,K*P*.66f,K*Q*.66f);
			Strand(X,Y,W*(.18*P),W*(.18*Q),Silk,K*P*.92f,K*Q*.92f);
		}
	}
	void Burst(V P,float T,float Life,int Count,float Size,float FlakeScale=2.2f)
	{
		if (T<0 || T>=Life) return;
		for(int32 I=0;I<Count;++I)
		{
			const float R=Seed(I), A=I*2.39996f, U=T/Life;
			const V D=Vertical(A)*(.31+R*.69)+V(.48*FMath::Sin(I*1.34f),0,.24);
			Flake(P+D*Size*(1.-.87*FMath::Square(1.-U))-V(0,0,36*FlakeScale*U*U),(1.1f+R)*FlakeScale,(3.5f+R*2.3f)*FlakeScale,A+U*7,
				I%3?Gold:Rose,(1.f-U)*.70f);
		}
	}
	void Gesture(State Mode,float T,TConstArrayView<V> Points,const ACrimsonAntlerMoth& M)
	{
		if (Points.Num()!=UE_ARRAY_COUNT(Bones)) return;
		const float Sc = FMath::Max(1.f, M.BodyScale);
		const float Flk = FMath::Clamp(Sc * 0.78f, 1.f, 2.8f);
		const V Chest=Points[0]+V(16*Sc,0,-1*Sc);
		if (Mode==State::AttackAntlerRam)
		{
			const float Load=Fade(T,.08f,.415f,.56f);
			for(int S=0;S<2;++S)
			{
				const V P=Points[2+S];
				Flake(P,17*Flk,17*Flk,0,Rose,Load*.49f);
				Stroke(Points[1],P,V(0,0,3*Sc),Rose,Load);
				Stroke(P-V(56*Sc,0,4*Sc),P+V(21*Sc,0,-2*Sc),V(0,0,7*Sc),Rose,Fade(T,.34f,.455f,.56f));
			}
			Burst((Points[2]+Points[3])*.5+V(23*Sc,0,0),T-M.AntlerRamHitStart,.26f,36,80*Sc,Flk);
		}
		else if (Mode==State::AttackMeleeSweep)
		{
			for(int J=0;J<2;++J)
			{
				const float D=T-(J?M.MeleeSweepHit2Time:M.MeleeSweepHit1Time);
				const float K=Fade(D,-.113f,.005f,.178f);
				if (K<.001f) continue;
				const float Sign=J?1.f:-1.f;
				const V Tip=Points[4+J];
				Flake(Tip,16*Flk,16*Flk,0,Rose,K*.42f);
				const float Lead=FMath::Clamp(.58f+D*5.6f,0.f,1.f);
				const float Outward=FMath::SmoothStep(-.04f,.14f,D);
				const float Size=((J?136.f:122.f)+44.f*Outward)*Sc;
				const V Pivot(Chest.X*.22f, 0.f, Chest.Z);
				for(int I=0;I<32;++I)
				{
					const float U=I/32.f, W=U+1.f/32;
					auto Arc=[&](float X)
					{
						const float A=Sign*(1.43f-2.86f*X);
						return Pivot + Rad(A)*(Size+14*Sc*FMath::Sin(PI*X))+V(0,0,(42-68*X+10*J)*Sc);
					};
					auto Falloff=[&](float X){return K*FMath::SmoothStep(-.045f,.13f,Lead-X)*FMath::Sin(PI*X);};
					const float Weight=Falloff(U),Next=Falloff(W);
					const V Width(0,0,(J?18:13)*Sc);
					Strand(Arc(U),Arc(W),Width,Width,Rose,Weight*.59f,Next*.59f);
					Strand(Arc(U),Arc(W),Width*.16,Width*.16,Silk,Weight,Next);
					Strand(Pivot+(Arc(U)-Pivot)*.93,Pivot+(Arc(W)-Pivot)*.93,Width*.13,Width*.13,Gold,Weight*.39f,Next*.39f);
					if (I%2==0) Flake(Arc(U)+V(0,0,(Seed(I)*42-17)*Sc),2*Flk,5*Flk,2*U,Gold,Weight);
				}
				Burst(Pivot+V((J?145:130)*Sc,0,12*Sc),D,.24f,26,72*Sc,Flk);
			}
		}
		else if (Mode==State::AttackDive)
		{
			const float K=Fade(T,.315f,.572f,.75f);
			for(int J=0;J<2;++J)
			{
				const float S=J?1.f:-1.f;
				const V P=Points[J+4];
				const V Q=Points[J+6];
				Stroke(P+V(-115*Sc,16*S*Sc,72*Sc)*K,P,V(2*Sc,0,4*Sc),Rose,.61f*K);
				Flake(Q,14*Flk,14*Flk,0,Gold,.39f*K);
				const float Cut=Fade(T,.498f,.622f,.775f);
				const V End(Chest.X+(98+34*Cut)*Sc,-S*48*Sc,Chest.Z-52*Sc);
				const V Start=Q+V(-10*Sc,S*24*Sc,58*Sc);
				auto Rake=[&](float X){return Start+(End-Start)*X+V(42*Sc,12*S*Sc,18*Sc)*FMath::Sin(PI*X);};
				for(int I=0;I<14;++I)
				{
					const float U=I/14.f,W=(I+1)/14.f;
					const float A=FMath::Sin(PI*U)*Cut,B=FMath::Sin(PI*W)*Cut;
					const V Width(4*Sc,S*10*Sc,-9*Sc);
					Strand(Rake(U),Rake(W),Width*A,Width*B,Rose,A,B);
					Strand(Rake(U),Rake(W),Width*(.23*A),Width*(.23*B),Silk,A,B);
				}
			}
			Burst(V(Chest.X+105*Sc,0,Chest.Z-40*Sc),T-M.DiveHitStart,.30f,42,84*Sc,Flk);
		}
		else if (Mode==State::AttackWingGust)
		{
			const float K=Fade(T,.15f,M.WingGustPrimaryHitTime,.66f)+.73f*Fade(T,.72f,M.WingGustFollowupHitTime,1.09f);
			for(int J=0;J<2;++J)
			{
				const V Tip=Points[4+J];
				Stroke(Chest,Tip,V(0,0,8*Sc),Rose,K*.80f);
				for(int I=0;I<20;++I)
				{
					const float U=Seed(I),A=T*8+I*2.4f;
					Flake(FMath::Lerp(Chest,Tip,double(U))+Vertical(A)*(17*Sc),1.8f*Flk,5*Flk,A,I%2?Gold:Rose,K*.72f);
				}
				Burst(Tip,T-M.WingGustPrimaryHitTime,.23f,26,76*Sc,Flk);
				Burst(Tip,T-M.WingGustFollowupHitTime,.19f,18,54*Sc,Flk);
			}
		}
		else if (Mode==State::SkillLullaby)
		{
			const float U=FMath::Clamp((T-M.LullabyVfxTime)/FMath::Max(.001f,M.LullabyReleaseTime-M.LullabyVfxTime),0.f,1.f);
			const float K=FMath::SmoothStep(.0f,.08f,U)*(1.f-FMath::SmoothStep(M.LullabyReleaseTime,M.LullabyReleaseTime+.065f,T));
			if(K<.002f) return;
			Flake(Chest,29*Sc,29*Sc,0,Gold,(.29f+.24f*U)*K);
			Flake(Chest,11*Sc,11*Sc,0,Silk,K);
			Flake(Chest,37*Sc,2*Sc,0,Gold,K*.8f);
			for(int I=0;I<64;++I)
			{
				const float P=FMath::Frac(U*2.7f+Seed(I)),A=I*2.4f+4*P;
				Flake(Chest+Vertical(A)*(96*Sc*(1-P)*(1-P)+10*Sc)+V((4-20*P)*Sc,0,0),1.5f*Flk,4*Flk,A,I%3?Gold:Lilac,K*FMath::Sin(PI*P)*.84f);
				for(int J=0;J<2;++J)
				{
					const float B=I*PI/32;
					const float Radius=(14+(J?50:28)*(1-U)+2*FMath::Sin(T*19))*Sc;
					const V D=Vertical(B), E=Vertical(B+PI/32);
					const float Alpha=K*(.32f+.19f*FMath::Sin(6*B+T*7));
					Strand(Chest+D*Radius,Chest+E*Radius,D*(2*Sc),E*(2*Sc),J?Lilac:Gold,Alpha,Alpha);
				}
			}
		}
	}

	void Field(const FMothField& F,double Now,const FTransform& LocalToWorld,TArrayView<const float> Stops)
	{
		if (!F.Alive(Now)) return;
		const V Center=LocalToWorld.InverseTransformPosition(F.Origin);
		const float T=F.Age(Now), U=T/F.Duration;
		const float Yaw=FMath::DegreesToRadians(F.Yaw-float(LocalToWorld.Rotator().Yaw));
		const bool bMist=F.Kind==4, Song=F.Kind==3;
		const float Arc=bMist?PI:FMath::DegreesToRadians(F.HalfAngle);
		const float Radius=bMist?F.Radius:F.Reach(Now);
		const float K=FMath::SmoothStep(0.f,.055f,T)*(1.f-FMath::SmoothStep(.87f,1.f,U));
		auto Edge=[&](float P)
		{
			if(!Stops.Num()) return F.Radius;
			const float Index=FMath::Clamp(P,0.f,1.f)*(Stops.Num()-1);
			const int J=FMath::Min(FMath::FloorToInt(Index),Stops.Num()-2);
			return FMath::Lerp(Stops[J],Stops[J+1],Index-J);
		};
		auto Ray=[&](float P){return Rad(Yaw+Arc*(2*P-1));};
		if (bMist)
		{
			for (int I=0;I<84;++I)
			{
				const float P=FMath::Frac(Seed(I)+.029f*T),H=FMath::Frac(.31831f*I+.27f);
				const float Limit=Edge(P);
				const float R=FMath::Min(Limit,Radius)*FMath::Sqrt(H)*.92f;
				const V Pos=Center+Ray(P)*R+V(0,0,-72+26*FMath::Sin(T*2+I*.85f));
				const float Size=FMath::Min(138.f+48*Seed(I*3),Limit-R+20.f);
				Flake(Pos,Size,Size*.72f,P*6+T*.18f,I%3?Plum:Rose,K*.102f);
				Flake(Pos+V(0,0,28+58*FMath::Sin(T*2.3f+I)),3.2f,6.8f,P*5+T,I%3?Lilac:Gold,K*.63f);
			}
			for(int I=0;I<96;++I)
			{
				const float P=I/96.f,Q=(I+1)/96.f;
				if (Edge(P)+1.f<Radius || Edge(Q)+1.f<Radius) continue;
				const V A=Center+Ray(P)*Radius-V(0,0,108),B=Center+Ray(Q)*Radius-V(0,0,108);
				const float W=K*(.24f+.13f*FMath::Sin(37.7f*P+T*5.f));
				Strand(A,B,Ray(P)*16,Ray(Q)*16,Lilac,W,W);
			}
			return;
		}
		const float Power=K*(F.Kind==2?.68f:1.f);
		for(int Layer=0;Layer<(Song?3:2);++Layer)
		{
			auto Point=[&](float P)
			{
				const float A=2*PI*P;
				const float Z=Song?24*FMath::Sin(A*2+Layer*.77f+U*5)+44*(1-Layer):
					(40*FMath::Sin(A*1.5f+Layer+U*3)+28-56*Layer);
				return Center+Ray(P)*FMath::Max(0.f,Radius-Layer*(Song?82:58))+V(0,0,Z);
			};
			for(int I=0;I<64;++I)
			{
				const float P=I/64.f,Q=(I+1)/64.f;
				if(Edge(P)<Radius || Edge(Q)<Radius) continue;
				const float Alpha=Power*(Layer? .49f:.9f)*FMath::Pow(FMath::Max(0.f,FMath::Sin(P*PI)),.46f);
				const V A=Point(P),B=Point(Q);
				const V WA=V(0,0,28)-Ray(P)*38,WB=V(0,0,28)-Ray(Q)*38;
				Strand(A,B,WA,WB,Song?(Layer?Lilac:Gold):Rose,Alpha*.7f,Alpha*.7f);
				Strand(A,B,WA*.18,WB*.18,Song?Silk:Gold,Alpha,Alpha);
				if (Layer==0)
				{
					const V Dust=A-Ray(P)*Seed(I)*FMath::Min(Radius*.73f,180.f)+V(0,0,64*FMath::Sin(I*3.64f+T*5));
					Flake(Dust,3.6f,12.f,9*P+U*4,I%2?Gold:Silk,Power*.76f);
				}
			}
		}
		// Seen almost head-on in first person. Vertical rings ride the same leading edge.
		if (Song) for(int J=0;J<3;++J)
		{
			const V Right=Rad(Yaw+PI*.5f);
			const V P=Center+Rad(Yaw)*FMath::Max(0.f,Radius-J*82);
			const float Size=FMath::Min(Radius*.38f,80+260*U)*(1.f-.19f*J);
			auto D=[&](float A){return Right*FMath::Cos(A)+V(0,0,FMath::Sin(A));};
			for (int I=0;I<64;++I)
			{
				const V A=D(I*PI/32),B=D((I+1)*PI/32);
				if(Edge(.5f)<Radius) continue;
				Strand(P+A*Size,P+B*Size,A*12,B*12,J?Lilac:Gold,Power*.67f,Power*.67f);
			}
		}
	}
};

class FInkProxy final : public FPrimitiveSceneProxy
{
	const FMaterialRenderProxy* Mat;
	FMaterialRelevance Usage;
public:
	FramePtr Frame;
	FInkProxy(UMothFilament* C,UMaterialInterface* M,FramePtr Data)
		:FPrimitiveSceneProxy(C),Mat(M->GetRenderProxy()),Usage(M->GetRelevance_Concurrent(GetScene().GetShaderPlatform())),Frame(Data){}
	virtual SIZE_T GetTypeHash() const override {static uint8 Token;return reinterpret_cast<SIZE_T>(&Token);}
	virtual uint32 GetMemoryFootprint() const override {return sizeof(*this)+(Frame?Frame->Strips.GetAllocatedSize()+Frame->Dust.GetAllocatedSize():0);}
	virtual FPrimitiveViewRelevance GetViewRelevance(const FSceneView* View) const override
	{
		FPrimitiveViewRelevance R;
		R.bDrawRelevance=IsShown(View); R.bDynamicRelevance=true;
		R.bRenderInMainPass=ShouldRenderInMainPass();Usage.SetPrimitiveViewRelevance(R);return R;
	}
	virtual void GetDynamicMeshElements(const TArray<const FSceneView*>& Views,const FSceneViewFamily& Family,
		uint32 Mask,FMeshElementCollector& Collector) const override
	{
		if (!Frame) return;
		const int N=Frame->Strips.Num()+Frame->Dust.Num()*4;
		if (!N) return;
		for(int I=0;I<Views.Num();++I)
		{
			if(!(Mask&(1u<<I)))continue;
			FDynamicMeshBuilder Mesh(Family.GetFeatureLevel());
			Mesh.ReserveVertices(N);Mesh.ReserveTriangles(N/2);
			Frame->Vertices(GetLocalToWorld().InverseTransformPosition(Views[I]->ViewMatrices.GetViewOrigin()),[&](const FMothInkFrame::FPoint& Pt){
				Mesh.AddVertex(Pt.P,Pt.UV,FVector3f(1,0,0),FVector3f(0,1,0),FVector3f(0,0,1),Pt.Ink);
			});
			for(int J=0;J<N;J+=4){ Mesh.AddTriangle(J,J+1,J+2);Mesh.AddTriangle(J,J+2,J+3); }
			Mesh.GetMesh(GetLocalToWorld(),Mat,SDPG_World,true,false,I,Collector);
		}
	}
};
}

UMothFilament::UMothFilament()
{
	PrimaryComponentTick.bCanEverTick=true;
	PrimaryComponentTick.bStartWithTickEnabled=false;
	PrimaryComponentTick.TickGroup=TG_PostUpdateWork;
	SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetGenerateOverlapEvents(false);
	SetCanEverAffectNavigation(false);
	CastShadow=false;
	bVisibleInRayTracing=false;
	bReceivesDecals=false;
	bAffectDistanceFieldLighting=false;
	LDMaxDrawDistance=14000;
	SetVisibility(false);
}
FPrimitiveSceneProxy* UMothFilament::CreateSceneProxy()
{
	auto* Mat=GetMaterial(0);
	return Mat&&Packet ? new MothPaint::FInkProxy(this,Mat,Packet) : nullptr;
}
FBoxSphereBounds UMothFilament::CalcBounds(const FTransform& T) const
{
	const double R=bWideBounds?2600.:850.;
	return FBoxSphereBounds(FBox(FVector(-R,-R,-350),FVector(R,R,850))).TransformBy(T);
}
void UMothFilament::SendRenderDynamicData_Concurrent()
{
	Super::SendRenderDynamicData_Concurrent();
	if(auto* Proxy=static_cast<MothPaint::FInkProxy*>(GetSceneProxy()))
	{
		ENQUEUE_RENDER_COMMAND(MothSilkFrame)([Proxy,Data=Packet](FRHICommandListImmediate&) mutable
		{ Proxy->Frame=MoveTemp(Data); });
	}
}
void UMothFilament::Clear()
{
	if (Packet){ SetVisibility(false);Packet.Reset(); }
	for(auto& Entry:Scratch) Entry.Reset();
	SetComponentTickEnabled(false);
}

void UMothFilament::TickComponent(float Dt,ELevelTick TickType,FActorComponentTickFunction* Fn)
{
	Super::TickComponent(Dt,TickType,Fn);
	using namespace MothPaint;
	const auto* M=Cast<ACrimsonAntlerMoth>(GetOwner());
	if(!M || M->IsMonsterDead()) {Clear();return;}
	const double Now=M->CurrentSyncedServerTime();
	const bool Broken=M->StateRep.bBrokenSong && M->MotionAge()<.35f;
	if(!M->IsAttackingState() && !Broken && !M->Front.Alive(Now) && !M->Pollen.Alive(Now)){Clear();return;}
	const bool Wide=M->Front.Alive(Now) || M->Pollen.Alive(Now);
	if(bWideBounds!=Wide)
	{
		bWideBounds=Wide;
		UpdateBounds();
		MarkRenderTransformDirty();
	}
	TSharedPtr<FMothInkFrame,ESPMode::ThreadSafe> New;
	for(auto& Entry:Scratch)
	{
		if(!Entry) Entry=MakeShared<FMothInkFrame,ESPMode::ThreadSafe>();
		if(!Entry.IsUnique()) continue;
		New=Entry; New->Strips.Reset(); New->Dust.Reset(); break;
	}
	if(!New) New=MakeShared<FMothInkFrame,ESPMode::ThreadSafe>();
	FBrush Brush{*New};
	const FTransform Basis=GetComponentTransform();
	if (M->IsAttackingState() || Broken)
	{
		TArray<FVector,TInlineAllocator<UE_ARRAY_COUNT(Bones)>> Anchors;
		for(FName Bone:Bones) Anchors.Add(Basis.InverseTransformPosition(M->GetMesh()->GetSocketLocation(Bone)));
		Brush.Gesture(M->State,M->MotionAge(),Anchors,*M);
		if(Broken) Brush.Burst(Anchors[0]+V(16*M->BodyScale,0,0),M->MotionAge(),.35f,68,128*M->BodyScale,FMath::Clamp(M->BodyScale*.78f,1.f,2.8f));
	}
	for(int Id=0;Id<2;++Id)
	{
		const FMothField& Field=Id?M->Pollen:M->Front;
		if(!Field.Alive(Now)) continue;
		if(CachedStart[Id]!=Field.Start)
		{
			// Only sample at launch. Exact per-target cover tests remain authoritative.
			CachedStart[Id]=Field.Start;
			FCollisionQueryParams Query(SCENE_QUERY_STAT(MothFxOcclusion),false,M);
			TArray<APawn*> Pawns;
			MonsterTargeting::GatherAreaOpponents(GetWorld(),Field.Origin,Field.Radius+100,Pawns);
			for(APawn* Pawn:Pawns)
			{
				Query.AddIgnoredActor(Pawn);
				if(const APawn* Body=MonsterTargeting::ContactBody(Pawn)) Query.AddIgnoredActor(Body);
			}
			const int Count=Id?32:16;
			Limits[Id].Reset(Count+1);
			for(int I=0;I<=Count;++I)
			{
				const FVector Ray=Rad(FMath::DegreesToRadians(Field.Yaw+(Id?180.f:Field.HalfAngle)*(2.f*I/Count-1.f)));
				FHitResult Hit;
				const bool HitWall=MagicOcclusion::TraceBlocker(GetWorld(),Field.Origin,Field.Origin+Ray*Field.Radius,Query,Hit,M);
				Limits[Id].Add(HitWall?float(Hit.Distance):Field.Radius);
			}
		}
		Brush.Field(Field,Now,Basis,Limits[Id]);
	}
	const bool First=!Packet;
	Packet=New;
	if(First){ SetVisibility(true);MarkRenderStateDirty(); }
	else MarkRenderDynamicDataDirty();
}

#if WITH_EDITOR
TArray<float> UMothFilament::PreviewQuads(int32 Action,float Age,const TArray<FVector>& Anchors,FVector Camera)
{
	using namespace MothPaint;
	const auto& M=*GetDefault<ACrimsonAntlerMoth>();
	FMothInkFrame Frame;
	FBrush Brush{Frame};
	Brush.Gesture(State(Action),Age,Anchors,M);
	auto Wave=[&](int Kind,float Start,float Radius,float Angle,float Length)
	{
		FMothField F;
		F.Kind=Kind;F.Start=Start;F.Radius=Radius;F.HalfAngle=Angle;F.Duration=Length;
		if(Kind==4) F.Origin=FVector(860,0,-35);
		Brush.Field(F,Age,FTransform::Identity,TArrayView<const float>());
	};
	if (State(Action)==State::AttackWingGust)
	{
		Wave(1,M.WingGustPrimaryHitTime,M.WingGustConeRange,M.WingGustHalfArcDeg,MothStroke::GustTravel);
		Wave(2,M.WingGustFollowupHitTime,M.WingGustConeRange*.9f,M.WingGustHalfArcDeg*.92f,MothStroke::GustTravel);
		Wave(4,M.WingGustPrimaryHitTime+860.f/M.WingGustConeRange*MothStroke::GustTravel,M.WingGustMistRadius,180,M.WingGustMistDuration);
	}
	if(State(Action)==State::SkillLullaby)
		Wave(3,M.LullabyReleaseTime,M.LullabyWaveRange,M.LullabyHalfArcDeg,MothStroke::SongTravel);
	TArray<float> Values;
	Values.Reserve(9*(Frame.Strips.Num()+4*Frame.Dust.Num()));
	Frame.Vertices(Camera,[&](const FMothInkFrame::FPoint& P){
		Values.Append({P.P.X,P.P.Y,P.P.Z,P.UV.X,P.UV.Y,P.Ink.R/255.f,P.Ink.G/255.f,P.Ink.B/255.f,P.Ink.A/255.f});
	});
	return Values;
}
#endif
