package com.familyconnect.app;

import com.google.gson.*;
import org.bouncycastle.crypto.params.Ed25519PublicKeyParameters;
import org.bouncycastle.crypto.signers.Ed25519Signer;
import java.nio.charset.StandardCharsets;
import java.util.*;
import static com.familyconnect.app.ControlJson.*;

/**
 * The servers that the application offers, from the public list signed with the key of the server templates. The list
 * names the servers and their places and holds no address, key or credential. An application that has never fetched one
 * offers the servers it was built with. An older list, or another list with the same sequence, is refused.
 */
final class ServerList {
    static final byte[] DOMAIN="family-connect/server-list/v1\0".getBytes(StandardCharsets.US_ASCII);
    static final int MAX_SERVERS=16;
    /** Two letters of the country, a place, a number: nl-amsterdam-1, de-frankfurt-12. */
    static boolean ident(String value){return value!=null&&value.matches("[a-z]{2}-[a-z]{2,20}-[1-9][0-9]?");}

    static final class Server {
        final String ident,country,nameRu,nameEn;final double latitude,longitude;
        Server(String ident,String nameRu,String nameEn,double latitude,double longitude){this.ident=ident;this.country=ident.substring(0,2);this.nameRu=nameRu;this.nameEn=nameEn;this.latitude=latitude;this.longitude=longitude;}
        String name(boolean russian){return russian?nameRu:nameEn;}
    }
    /** What every application offers before it has seen a list. */
    static final ServerList BUILT_IN=new ServerList(0,"",List.of(
        new Server("nl-amsterdam-1","Амстердам 1","Amsterdam 1",52.37,4.9),new Server("nl-amsterdam-2","Амстердам 2","Amsterdam 2",52.37,4.9)));

    private static volatile ServerList current=BUILT_IN;
    /** The list the application offers now: the last one verified, or the built-in one. */
    static ServerList current(){return current;}
    static void offer(ServerList list){current=list==null?BUILT_IN:list;}

    final long sequence;
    final String digest;
    final List<Server> servers;
    private ServerList(long sequence,String digest,List<Server> servers){this.sequence=sequence;this.digest=digest;this.servers=Collections.unmodifiableList(servers);}

    Server find(String target){for(Server server:servers)if(server.ident.equals(target))return server;return null;}
    String[] idents(){String[] result=new String[servers.size()];for(int index=0;index<result.length;index++)result[index]=servers.get(index).ident;return result;}

    private static String name(JsonElement value){
        String name=text(value);require(!name.isEmpty()&&name.codePointCount(0,name.length())<=40&&name.equals(name.trim())&&!name.contains("  "));
        require(java.text.Normalizer.isNormalized(name,java.text.Normalizer.Form.NFC));
        // Letters, digits, a space, a hyphen and a full stop: nothing that could draw a control, a link or another direction of writing.
        for(int index=0;index<name.length();){
            int point=name.codePointAt(index);index+=Character.charCount(point);int type=Character.getType(point);
            require(point==' '||point=='-'||point=='.'||type==Character.UPPERCASE_LETTER||type==Character.LOWERCASE_LETTER||type==Character.TITLECASE_LETTER||type==Character.OTHER_LETTER||type==Character.DECIMAL_DIGIT_NUMBER);
        }
        return name;
    }
    private static double number(JsonElement value,double limit){
        require(value!=null&&value.isJsonPrimitive()&&value.getAsJsonPrimitive().isNumber());
        String raw=value.getAsString();require(raw.matches("-?(0|[1-9][0-9]{0,2})(\\.[0-9]{1,6})?"));
        double number=Double.parseDouble(raw);require(number>=-limit&&number<=limit);return number;
    }

    /** A list as it was fetched. Throws on anything but a list that this application may show. */
    static ServerList verify(byte[] raw,byte[] anchor,long floor,String previousHash)throws Exception{
        require(raw.length>0&&raw.length<=16384&&anchor.length==32&&floor>=0);
        JsonObject envelope=parse(raw).getAsJsonObject();fields(envelope,"payload signature");
        byte[] payload=ControlProtocol.base64(text(envelope.get("payload")),true);
        byte[] signature=ControlProtocol.base64(text(envelope.get("signature")),true);require(payload.length>0&&payload.length<=8192&&signature.length==64);
        Ed25519Signer verifier=new Ed25519Signer();verifier.init(false,new Ed25519PublicKeyParameters(anchor,0));
        verifier.update(DOMAIN,0,DOMAIN.length);verifier.update(payload,0,payload.length);require(verifier.verifySignature(signature));
        JsonObject value=parse(payload).getAsJsonObject();fields(value,"schema sequence servers");
        require(integer(value.get("schema"),1)==1);
        long sequence=integer(value.get("sequence"),1);require(sequence>=floor&&sequence<=9007199254740991L);
        String digest=ControlProtocol.hash(payload);
        if(previousHash!=null){require(previousHash.matches("[0-9a-f]{64}"));require(sequence!=floor||digest.equals(previousHash));}
        require(value.get("servers").isJsonArray());JsonArray listed=value.getAsJsonArray("servers");require(listed.size()>=1&&listed.size()<=MAX_SERVERS);
        List<Server> servers=new ArrayList<>();Set<String> seen=new HashSet<>();
        for(JsonElement element:listed){
            fields(element,"id country name place");JsonObject item=element.getAsJsonObject();
            String target=text(item.get("id"));require(ident(target)&&seen.add(target)&&text(item.get("country")).equals(target.substring(0,2)));
            fields(item.get("name"),"ru en");JsonObject names=item.getAsJsonObject("name");
            require(item.get("place").isJsonArray());JsonArray place=item.getAsJsonArray("place");require(place.size()==2);
            servers.add(new Server(target,name(names.get("ru")),name(names.get("en")),number(place.get(0),90),number(place.get(1),180)));
        }
        return new ServerList(sequence,digest,servers);
    }
}
