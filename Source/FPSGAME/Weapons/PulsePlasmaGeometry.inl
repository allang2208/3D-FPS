// Surface charge and the immutable vertex buffer for the P18 ion burst.
namespace Pulse18Plasma
{
using namespace UE::Geometry;

static int32 AddPoint(FDynamicMesh3& Geo,const FVector& P,float U,float V)
{
    const int32 Index=Geo.AppendVertex(P);
    // The material is unlit. Explicit attributes keep the single UV overlay
    // stable when only vertex positions change.
    Geo.Attributes()->PrimaryNormals()->AppendElement(FVector3f(0.f,0.f,1.f));
    Geo.Attributes()->PrimaryUV()->AppendElement(FVector2f(U,V));
    return Index;
}
static void Triangle(FDynamicMesh3& Geo,int32 A,int32 B,int32 C)
{
    const int32 Id=Geo.AppendTriangle(A,B,C);
    if(Id<0)return;
    Geo.Attributes()->PrimaryNormals()->SetTriangle(Id,FIndex3i(A,B,C));
    Geo.Attributes()->PrimaryUV()->SetTriangle(Id,FIndex3i(A,B,C));
}

// The pre-burst charge still hugs the victim. Only the five small
// surface folds are used here; all released particles have their own shader.
static void ChargeMesh(FDynamicMesh3& Geo)
{
    FRandomStream Rng(18261);
    constexpr int32 Across=8,Deep=7,Pieces=5;
    for(int32 I=0;I<Pieces;++I)
    {
        const double Angle=(I+Rng.FRandRange(-.24f,.24f))*UE_DOUBLE_TWO_PI/Pieces;
        const double Width=Rng.FRandRange(.89f,1.42f)*UE_DOUBLE_TWO_PI/Pieces;
        const double Reach=Rng.FRandRange(.77f,1.04f);
        const double Loft=Rng.FRandRange(.57f,1.f)*.68;
        const double Twist=.37+Rng.FRandRange(-.18f,.18f);
        const int32 Start=Geo.VertexCount();
        for(int32 Row=0;Row<=Deep;++Row)
        {
            const double V=double(Row)/Deep;
            const double Bend=V*2.52;
            for(int32 Col=0;Col<=Across;++Col)
            {
                const double U=double(Col)/Across;
                const double Crest=FMath::Sin(UE_DOUBLE_PI*U);
                const double A=Angle+Width*(U-.5)*(.65+.44*V)+Twist*(V*.68+V*V*.32);
                const double Wrinkle=.046*FMath::Sin(9.*A+Bend)+.028*FMath::Cos(16.*A-1.5*Bend);
                const double D=Reach*(.085+.62*V+.36*FMath::Sin(Bend*.91)+Wrinkle)*(.80+.20*Crest);
                const double Z=.045+Loft*(.32-.32*FMath::Cos(Bend)+.35*FMath::Sin(Bend))*(.38+.62*Crest)+Wrinkle;
                AddPoint(Geo,FVector(D*FMath::Cos(A),D*FMath::Sin(A),Z),float(I+.998*U),float(V));
                if(!Col||!Row)continue;
                const int32 K=Start+Row*(Across+1)+Col;
                Triangle(Geo,K-Across-2,K-Across-1,K);
                Triangle(Geo,K-Across-2,K,K-1);
            }
        }
    }
}

// Rest position and UV encoding are paired with Game_R30/motion.hlsl.
// A symmetric 8 x 8 x 5 lattice keeps the CPU culling bounds valid across
// the whole flight, without having to update any vertex buffer each frame.
// The material subtracts the lattice offset and places every quad in world
// space relative to the contact. Never inherit a gun's rotation or scale.
static void IonMesh(FDynamicMesh3& Geo)
{
    constexpr int32 Count=320;
    for(int32 I=0;I<Count;++I)
    {
        const FVector Home(96.*(I%8)-336.,96.*((I/8)%8)-336.,168.*(I/64)-336.);
        const int32 First=Geo.VertexCount();
        const float Code=float(I*2);
        AddPoint(Geo,Home+FVector(-1.,-1.,0.),Code,0.f);
        AddPoint(Geo,Home+FVector( 1.,-1.,0.),Code+1.f,0.f);
        AddPoint(Geo,Home+FVector( 1., 1.,0.),Code+1.f,1.f);
        AddPoint(Geo,Home+FVector(-1., 1.,0.),Code,1.f);
        Triangle(Geo,First,First+1,First+2);
        Triangle(Geo,First,First+2,First+3);
    }
}
}
