package com.familyconnect.app;

import com.google.gson.*;
import org.bouncycastle.crypto.params.Ed25519PublicKeyParameters;
import org.bouncycastle.crypto.signers.Ed25519Signer;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import static com.familyconnect.app.ControlJson.*;

/**
 * The catalogue of the servers of the signed list (schema 4): the TCP and AWG templates and the network of addresses of
 * every server, signed with the key of the earlier templates. It comes only in the authenticated reply to
 * {@code /friends/server-configuration/<id>}. The two built-in servers keep schema 3 and the earlier request; this check
 * is for the servers that the application learned from the list. An older catalogue, or another one with the same
 * sequence, is refused.
 */
final class ServerCatalog {
    static final byte[] DOMAIN=ControlFriendsCatalog.DOMAIN;
    static final int MAX_SERVERS=ServerList.MAX_SERVERS;
    private static final Pattern ENDPOINT=Pattern.compile("(?m)^Endpoint = ([0-9.]+):[0-9]+$");
    private static final Pattern NETWORK=Pattern.compile("10\\.([1-9][0-9]{0,2})\\.0\\.0/16");
    private static final Pattern ADDRESS=Pattern.compile("10\\.([0-9]{1,3})\\.([0-9]{1,3})\\.([0-9]{1,3})/32");

    /** The templates of one server: they hold no credential of a device. */
    static final class Entry {
        final JsonObject tcp;final String awg;final int network;
        Entry(JsonObject tcp,String awg,int network){this.tcp=tcp;this.awg=awg;this.network=network;}
    }

    final long sequence;
    final String digest;
    final Map<String,Entry> servers;
    private ServerCatalog(long sequence,String digest,Map<String,Entry> servers){this.sequence=sequence;this.digest=digest;this.servers=Collections.unmodifiableMap(servers);}

    private static int octet(String value){int number=Integer.parseInt(value);require(number<=255&&Integer.toString(number).equals(value));return number;}

    /** A catalogue envelope as it came. Throws on anything but a catalogue of schema 4 that this application may use. */
    static ServerCatalog verify(byte[] raw,byte[] anchor,long floor,String previousHash)throws Exception{
        require(raw.length>0&&raw.length<=16384&&anchor.length==32&&floor>=0);
        JsonObject envelope=parse(raw).getAsJsonObject();fields(envelope,"payload signature");
        byte[] payload=ControlProtocol.base64(text(envelope.get("payload")),true);
        byte[] signature=ControlProtocol.base64(text(envelope.get("signature")),true);require(payload.length>0&&payload.length<=8192&&signature.length==64);
        Ed25519Signer verifier=new Ed25519Signer();verifier.init(false,new Ed25519PublicKeyParameters(anchor,0));
        verifier.update(DOMAIN,0,DOMAIN.length);verifier.update(payload,0,payload.length);require(verifier.verifySignature(signature));
        JsonObject value=parse(payload).getAsJsonObject();fields(value,"schema sequence access gateways");
        require(integer(value.get("schema"),1)==4&&text(value.get("access")).equals("invite-test"));
        long sequence=integer(value.get("sequence"),1);require(sequence>=floor&&sequence<=9007199254740991L);
        String digest=ControlProtocol.hash(payload);
        if(previousHash!=null){require(previousHash.matches("[0-9a-f]{64}"));require(sequence!=floor||digest.equals(previousHash));}
        require(value.get("gateways").isJsonArray());JsonArray gateways=value.getAsJsonArray("gateways");require(gateways.size()>=1&&gateways.size()<=MAX_SERVERS);
        Map<String,Entry> servers=new LinkedHashMap<>();Set<String> hosts=new HashSet<>();
        for(JsonElement element:gateways){
            fields(element,"country tcp awg gateway_id network");JsonObject gateway=element.getAsJsonObject();
            String target=text(gateway.get("gateway_id"));require(ServerList.ident(target)&&!servers.containsKey(target));
            require(text(gateway.get("country")).equals(target.substring(0,2)));
            Matcher network=NETWORK.matcher(text(gateway.get("network")));require(network.matches());int second=octet(network.group(1));require(second<255);
            require(gateway.get("tcp").isJsonObject());JsonObject tcp=gateway.getAsJsonObject("tcp");fields(tcp,"type server port id public_key server_name short_id");
            require(text(tcp.get("type")).equals("vless-reality-v1")&&text(tcp.get("id")).equals("DEVICE_CREDENTIAL"));
            JsonObject sample=tcp.deepCopy();sample.addProperty("id","11111111-1111-4111-8111-111111111111");TcpProfile.validate(sample.toString());
            String host=text(tcp.get("server"));
            String template=text(gateway.get("awg"));require(template.getBytes(StandardCharsets.UTF_8).length<=8192);
            require(template.split("LOCAL_DEVICE_KEY",-1).length==2&&template.split("ASSIGNED_ADDRESS",-1).length==2);
            require(Pattern.compile("(?m)^PrivateKey = LOCAL_DEVICE_KEY$").matcher(template).find()&&Pattern.compile("(?m)^Address = ASSIGNED_ADDRESS$").matcher(template).find());
            require(template.contains("HeaderProtectionKey = ")&&template.contains("ContentPaddingAddition = "));
            byte[] key=new byte[32];Arrays.fill(key,(byte)1);
            ProfileValidator.validate(template.replace("LOCAL_DEVICE_KEY",Base64.getEncoder().encodeToString(key)).replace("ASSIGNED_ADDRESS","10."+second+".0.2/32"),Transport.AWG);
            // One server, one address: both ways of a server lead to it, and no two servers share one.
            Matcher endpoint=ENDPOINT.matcher(template);require(endpoint.find()&&endpoint.group(1).equals(host)&&!endpoint.find()&&hosts.add(host));
            servers.put(target,new Entry(tcp,template,second));
        }
        return new ServerCatalog(sequence,digest,servers);
    }

    /** The two profiles of this device for one server. They hold the credentials of the device: never in logs. */
    static final class Configuration {
        final String ident,country,digest,address,tcp,awg;final long sequence;
        Configuration(String ident,long sequence,String digest,String address,String tcp,String awg){this.ident=ident;this.country=ident.substring(0,2);this.sequence=sequence;this.digest=digest;this.address=address;this.tcp=tcp;this.awg=awg;}
        @Override public String toString(){return "ServerConfiguration("+ident+", "+sequence+")";}
    }

    /** The reply to {@code /friends/server-configuration/<target>}, turned into the two profiles of this device. */
    static Configuration verifyConfiguration(JsonObject reply,byte[] anchor,String device,String target,byte[] wireguardKey,long floor,String previousHash)throws Exception{
        require(ServerList.ident(target)&&wireguardKey!=null&&wireguardKey.length==32);
        fields(reply,"device country address tcp_id catalog gateway_id");
        require(text(reply.get("device")).equals(device)&&text(reply.get("gateway_id")).equals(target)&&text(reply.get("country")).equals(target.substring(0,2)));
        ServerCatalog catalog=verify(reply.getAsJsonObject("catalog").toString().getBytes(StandardCharsets.UTF_8),anchor,floor,previousHash);
        Entry entry=catalog.servers.get(target);require(entry!=null);
        String address=text(reply.get("address"));Matcher parts=ADDRESS.matcher(address);require(parts.matches());
        int second=octet(parts.group(1)),third=octet(parts.group(2)),fourth=octet(parts.group(3));
        require(second==entry.network&&!(third==0&&fourth<=1)&&!(third==255&&fourth==255));
        String credential=text(reply.get("tcp_id"));require(credential.matches("[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")&&!credential.equals("00000000-0000-0000-0000-000000000000"));
        JsonObject tcp=entry.tcp.deepCopy();tcp.addProperty("id",credential);
        String awg=ProfileValidator.validate(entry.awg.replace("LOCAL_DEVICE_KEY",Base64.getEncoder().encodeToString(wireguardKey)).replace("ASSIGNED_ADDRESS",address),Transport.AWG);
        return new Configuration(target,catalog.sequence,catalog.digest,address,TcpProfile.validate(tcp.toString()),awg);
    }
}
