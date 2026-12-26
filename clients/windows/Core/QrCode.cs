using System.Text;
namespace FamilyConnect;

/// <summary>
/// The QR code of an invitation link. A link always has the same length, so one size is enough: version 6 (41 × 41) with the correction level M, up to 106 bytes.
/// Only the link is drawn, never keys or VPN profiles.
/// </summary>
internal static class QrCode
{
    internal const int Size=41,Most=106;
    const int Blocks=4,Data=27,Correction=16;

    /// <summary>The dark squares, by row and column.</summary>
    internal static bool[,] Draw(string text){
        var bytes=Encoding.UTF8.GetBytes(text);if(bytes.Length is 0 or >Most)throw new ArgumentException("The link does not fit into the code",nameof(text));
        var words=Words(bytes);bool[,]? best=null;int least=int.MaxValue;
        for(int mask=0;mask<8;mask++){var square=Square(words,mask);int cost=Cost(square);if(cost<least){least=cost;best=square;}}
        return best!;
    }
    static byte[] Words(byte[] text){
        var bits=new List<bool>();void Add(int value,int count){for(int bit=count-1;bit>=0;bit--)bits.Add((value>>bit&1)==1);}
        Add(4,4);Add(text.Length,8);foreach(byte one in text)Add(one,8);
        Add(0,Math.Min(4,Blocks*Data*8-bits.Count));while(bits.Count%8!=0)bits.Add(false);
        var data=new byte[Blocks*Data];for(int i=0;i<bits.Count;i++)if(bits[i])data[i/8]|=(byte)(128>>i%8);
        for(int i=bits.Count/8,even=0;i<data.Length;i++,even^=1)data[i]=even==0?(byte)0xEC:(byte)0x11;
        // The four parts are mixed, so a spot on the code damages each of them a little.
        var parts=Enumerable.Range(0,Blocks).Select(part=>data[(part*Data)..((part+1)*Data)]).ToArray();var checks=parts.Select(Check).ToArray();
        return Enumerable.Range(0,Data).SelectMany(i=>parts.Select(part=>part[i])).Concat(Enumerable.Range(0,Correction).SelectMany(i=>checks.Select(check=>check[i]))).ToArray();
    }
    static int Times(int a,int b){int all=0;for(;b>0;b>>=1){if((b&1)==1)all^=a;a<<=1;if(a>255)a^=0x11D;}return all;}
    /// <summary>Reed–Solomon: the rest of the division by the product of (x - 2^i).</summary>
    static byte[] Check(byte[] data){
        var divisor=new int[Correction];divisor[^1]=1;
        for(int i=0,root=1;i<Correction;i++,root=Times(root,2))for(int j=0;j<Correction;j++)divisor[j]=Times(divisor[j],root)^(j+1<Correction?divisor[j+1]:0);
        var rest=new int[Correction];
        foreach(byte one in data){int lead=one^rest[0];Array.Copy(rest,1,rest,0,Correction-1);rest[^1]=0;for(int j=0;j<Correction;j++)rest[j]^=Times(divisor[j],lead);}
        return rest.Select(value=>(byte)value).ToArray();
    }
    static bool Covered(int mask,int row,int column)=>mask switch{0=>(row+column)%2==0,1=>row%2==0,2=>column%3==0,3=>(row+column)%3==0,4=>(row/2+column/3)%2==0,5=>row*column%2+row*column%3==0,6=>(row*column%2+row*column%3)%2==0,_=>((row+column)%2+row*column%3)%2==0};
    static bool[,] Square(byte[] words,int mask){
        var dark=new bool[Size,Size];var taken=new bool[Size,Size];
        void Set(int row,int column,bool value){if(row is >=0 and <Size&&column is >=0 and <Size){dark[row,column]=value;taken[row,column]=true;}}
        for(int i=0;i<Size;i++){Set(6,i,i%2==0);Set(i,6,i%2==0);}
        foreach(var (row,column) in new[]{(3,3),(3,Size-4),(Size-4,3)})
            for(int y=-4;y<=4;y++)for(int x=-4;x<=4;x++){int far=Math.Max(Math.Abs(x),Math.Abs(y));Set(row+y,column+x,far is not (2 or 4));}
        for(int y=-2;y<=2;y++)for(int x=-2;x<=2;x++)Set(34+y,34+x,Math.Max(Math.Abs(x),Math.Abs(y))!=1);
        // The level M and the mask, protected and written twice; one square beside them is always dark.
        int format=mask,rest=format;for(int i=0;i<10;i++)rest=rest<<1^(rest>>9)*0x537;int code=(format<<10|rest)^0x5412;
        for(int i=0;i<15;i++){
            bool on=(code>>i&1)==1;Set(i<6?i:i<8?i+1:Size-15+i,8,on);Set(8,i<8?Size-1-i:i==8?7:14-i,on);
        }
        Set(Size-8,8,true);
        // The bits go up and down in columns of two, from the right.
        int at=0;
        for(int right=Size-1;right>0;right-=2){
            if(right==6)right=5;
            for(int step=0;step<Size;step++)for(int side=0;side<2;side++){
                int column=right-side,row=(right+1&2)==0?Size-1-step:step;if(taken[row,column])continue;
                bool on=at<words.Length*8&&(words[at/8]>>7-at%8&1)==1;at++;dark[row,column]=on^Covered(mask,row,column);
            }
        }
        return dark;
    }
    /// <summary>How hard a code is to read; the mask with the lowest cost is taken.</summary>
    static int Cost(bool[,] dark){
        int cost=0,all=0;
        for(int turn=0;turn<2;turn++)for(int line=0;line<Size;line++){
            bool At(int i)=>turn==0?dark[line,i]:dark[i,line];
            for(int i=0,run=0;i<Size;i++){run=i>0&&At(i)==At(i-1)?run+1:1;if(run==5)cost+=3;else if(run>5)cost++;}
            for(int i=0;i+11<=Size;i++){
                bool Like(string pattern){for(int j=0;j<11;j++)if(At(i+j)!=(pattern[j]=='1'))return false;return true;}
                if(Like("10111010000")||Like("00001011101"))cost+=40;
            }
        }
        for(int row=0;row<Size;row++)for(int column=0;column<Size;column++){
            if(dark[row,column])all++;
            if(row>0&&column>0&&dark[row,column]==dark[row-1,column]&&dark[row,column]==dark[row,column-1]&&dark[row,column]==dark[row-1,column-1])cost+=3;
        }
        return cost+(int)(Math.Abs(all*20-Size*Size*10)/(double)(Size*Size))*10;
    }
}
