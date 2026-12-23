package com.familyconnect.app;
import org.junit.Test;
import static org.junit.Assert.*;
public class ControlXhttpProfileTest {
    static final String GOOD="{\"type\":\"vless-xhttp-tls-v1\",\"server\":\"192.0.2.1\",\"port\":443,\"id\":\"00000000-0000-4000-8000-000000000001\",\"server_name\":\"edge.example.com\",\"path\":\"/fc_test_only_path_1234/\",\"mode\":\"packet-up\"}";
    @Test public void explicitProfileRoundTrip()throws Exception {
        assertEquals(GOOD,TcpProfile.validate(GOOD));
        assertEquals(GOOD,ProfileValidator.validate(GOOD,Transport.TCP));
    }
    @Test public void refusesExtraOptionsAndDuplicateFields()throws Exception {
        for(String extra:new String[]{"\"mode\":\"packet-up\",","\"allowInsecure\":true,","\"public_key\":\"key\",","\"downloadSettings\":{},"})
            assertThrows(Exception.class,()->TcpProfile.validate(GOOD.replace("{","{"+extra)));
    }
    @Test public void strictPathAndMode()throws Exception {
        for(String path:new String[]{"/","/short/","/../fc_test_only_path_1234/","/fc_test_only_path_1234/?a=b","/fc_test_only_path_1234%2f/","/"+"a".repeat(129)+"/"})
            assertThrows(Exception.class,()->TcpProfile.validate(GOOD.replace("/fc_test_only_path_1234/",path)));
        for(String mode:new String[]{"auto","stream-one","stream-up"})
            assertThrows(Exception.class,()->TcpProfile.validate(GOOD.replace("packet-up",mode)));
    }
    @Test public void http2AndHttp3ProfilesRoundTrip()throws Exception {
        for(String type:new String[]{"vless-xhttp-h2-v1","vless-xhttp-h3-v1"})for(String mode:new String[]{"stream-one","packet-up"}){
            String profile=GOOD.replace("vless-xhttp-tls-v1",type).replace("packet-up",mode);
            assertEquals(profile,TcpProfile.validate(profile));
            assertEquals(profile,ProfileValidator.validate(profile,Transport.TCP));
            assertEquals(type.equals("vless-xhttp-h3-v1"),TcpProfile.isQuic(TcpProfile.parse(profile)));
        }
        assertFalse(TcpProfile.isQuic(TcpProfile.parse(GOOD)));
    }
    @Test public void http2AndHttp3RefuseUnboundedOptions()throws Exception {
        for(String type:new String[]{"vless-xhttp-h2-v1","vless-xhttp-h3-v1"}){
            String profile=GOOD.replace("vless-xhttp-tls-v1",type);
            for(String mode:new String[]{"auto","stream-up",""})
                assertThrows(Exception.class,()->TcpProfile.validate(profile.replace("packet-up",mode)));
            for(String extra:new String[]{"\"allowInsecure\":true,","\"alpn\":\"h3\",","\"public_key\":\"key\",","\"quicParams\":{},"})
                assertThrows(Exception.class,()->TcpProfile.validate(profile.replace("{","{"+extra)));
            assertThrows(Exception.class,()->TcpProfile.validate(profile.replace("192.0.2.1","127.0.0.1")));
        }
        for(String type:new String[]{"vless-xhttp-h1-v1","vless-xhttp-h3-v2","vless-xhttp-h3"})
            assertThrows(Exception.class,()->TcpProfile.validate(GOOD.replace("vless-xhttp-tls-v1",type)));
    }
}
