package android.os;
public class ParcelFileDescriptor implements AutoCloseable {
    private boolean closed;
    public static ParcelFileDescriptor fromFd(int descriptor)throws java.io.IOException{return new ParcelFileDescriptor();}
    public java.io.FileDescriptor getFileDescriptor(){return new java.io.FileDescriptor();}
    public int getFd(){if(closed)throw new AssertionError();return 100;}
    public void close(){closed=true;}
}
