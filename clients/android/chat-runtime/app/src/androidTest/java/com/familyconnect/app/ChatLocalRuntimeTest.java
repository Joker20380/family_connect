package com.familyconnect.app;

import android.content.Context;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.KeyStore;
import java.util.Arrays;
import org.junit.Test;
import org.junit.runner.RunWith;
import static org.junit.Assert.*;

@RunWith(AndroidJUnit4.class)
public class ChatLocalRuntimeTest {
    static Context context() {
        Context context = InstrumentationRegistry.getInstrumentation().getTargetContext();
        if (!context.getPackageName().equals("com.familyconnect.chatchecks"))
            throw new AssertionError("Only the isolated chat acceptance app is allowed");
        return context;
    }
    static File root() { return context().getNoBackupFilesDir(); }
    static void reset() throws Exception {
        KeyStore keys = KeyStore.getInstance("AndroidKeyStore"); keys.load(null);
        keys.deleteEntry("family-connect-chat-store-v1");
        for (String name : new String[]{"chat-store", "chat-other", "chat-store-key.enc", "chat-store-key.enc.bak", "chat-store-key.enc.new", "chat-receipt.json"})
            remove(new File(root(), name));
    }
    private static void remove(File path) throws Exception {
        File[] children = path.listFiles();
        if (children != null) for (File child : children) remove(child);
        Files.deleteIfExists(path.toPath());
    }
    static JsonObject args(String... pairs) {
        JsonObject result = new JsonObject();
        for (int i = 0; i < pairs.length; i += 2) result.addProperty(pairs[i], pairs[i + 1]);
        return result;
    }
    static JsonObject peer(ChatLocalAndroid chat) throws Exception {
        char[] chars = new char[128]; Arrays.fill(chars, '1');
        return chat.call("preview_contact", args("public", new String(chars))).getAsJsonObject();
    }
    static void trust(ChatLocalAndroid chat, JsonObject peer) throws Exception {
        chat.call("trust_contact", args("public", peer.get("public").getAsString(),
            "fingerprint", peer.get("fingerprint").getAsString()));
    }
    static JsonObject history(ChatLocalAndroid chat, JsonObject peer) throws Exception {
        JsonObject args = args("address", peer.get("address").getAsString());
        args.addProperty("offset", 0); args.addProperty("limit", 50);
        return chat.call("history", args).getAsJsonObject();
    }
    static void refused(boolean create) throws Exception {
        try (ChatLocalAndroid unexpected = ChatLocalAndroid.open(context(), create)) { fail("Account unexpectedly opened"); }
        catch (ChatLocalAndroid.ChatException expected) { assertEquals("store_unavailable", expected.code); }
    }

    @Test public void deliveryOwnershipClosesAndReopensWithoutNetwork() throws Exception {
        reset();
        for (int attempt = 0; attempt < 2; attempt++) {
            try (ChatLocalAndroid chat = ChatLocalAndroid.open(context(), attempt == 0)) {
                String anchor = peer(chat).get("public").getAsString();
                chat.configureDelivery("127.0.0.1", 4243, anchor);
                chat.deliveryUpdate(false, true);
                JsonObject state = chat.call("delivery_state", args()).getAsJsonObject();
                assertTrue(state.get("attached").getAsBoolean());
                assertEquals(0, state.get("attempts").getAsInt());
                assertFalse(state.get("running").getAsBoolean());
                chat.deliveryUpdate(false, false);
            }
        }
        reset();
    }

    @Test public void keystoreBridgeResumeAndCorruption() throws Exception {
        reset();
        JsonObject profile, peer; String id;
        try (ChatLocalAndroid chat = ChatLocalAndroid.open(context(), true)) {
            var python = PythonRuntimeAndroid.get(context());
            assertEquals("1.5.1", python.getModule("RNS").get("__version__").toString());
            assertEquals("internal", python.getModule("RNS.Cryptography.Provider").callAttr("backend").toString());
            profile = chat.call("profile", args()).getAsJsonObject();
            peer = peer(chat); trust(chat, peer);
            id = chat.call("queue", args("address", peer.get("address").getAsString(), "text", "История 🙂 :)")).getAsString();
            assertEquals(1, history(chat, peer).get("total").getAsInt());
            try { ChatLocalAndroid.open(context(), false); fail("Second owner admitted"); }
            catch (ChatLocalAndroid.ChatException expected) { assertEquals("busy", expected.code); }
        }
        try (ChatLocalAndroid chat = ChatLocalAndroid.open(context(), false)) {
            assertEquals(profile, chat.call("profile", args()));
            var message = history(chat, peer).getAsJsonArray("messages").get(0).getAsJsonObject();
            assertEquals(id, message.get("id").getAsString());
            assertEquals("История 🙂 :)", message.get("text").getAsString());
            assertEquals("queued", message.get("status").getAsString());
            assertFalse(message.has("packed")); assertFalse(message.has("attempt"));
        }
        byte[] database = Files.readAllBytes(new File(root(), "chat-store/history2.sqlite").toPath());
        assertFalse(new String(database, StandardCharsets.UTF_8).contains("История"));
        File envelope = new File(root(), "chat-store-key.enc");
        byte[] raw = Files.readAllBytes(envelope.toPath()); raw[raw.length - 1] ^= 1;
        Files.write(envelope.toPath(), raw);
        refused(false); refused(true);
        assertArrayEquals(database, Files.readAllBytes(new File(root(), "chat-store/history2.sqlite").toPath()));
        reset();
    }

    @Test public void accountOfAnEarlierVersionOpensWithItsConversation() throws Exception {
        reset();
        // The key and the cipher are the application's own; the account is made by the core that earlier versions ran.
        JsonObject before;
        byte[] key = new ChatKeyVault(context()).create();
        try (ChatStoreCipher cipher = new ChatStoreCipher(key)) {
            Arrays.fill(key, (byte) 0);
            before = JsonParser.parseString(PythonRuntimeAndroid.get(context()).getModule("fc_earlier_account").callAttr("make",
                new File(root(), "chat-store").getAbsolutePath(), new File(root(), "rns-control").getAbsolutePath(), cipher,
                new File(root(), "chat-other").getAbsolutePath(), 129).toString()).getAsJsonObject();
        } finally { Arrays.fill(key, (byte) 0); }
        File first = new File(root(), "chat-store/history.sqlite"), second = new File(root(), "chat-store/history2.sqlite");
        byte[] left = Files.readAllBytes(first.toPath());
        assertFalse(second.exists());
        String address = before.get("address").getAsString();
        JsonArray was = before.getAsJsonObject("history").getAsJsonArray("messages");
        assertEquals(5, was.size());
        String added;
        try (ChatLocalAndroid chat = ChatLocalAndroid.open(context(), false)) {
            assertEquals(before.get("profile"), chat.call("profile", args()));
            assertEquals(before.get("contacts"), chat.call("contacts", args()));
            JsonArray now = history(chat, before).getAsJsonArray("messages");
            assertEquals(was.size(), now.size());
            for (int i = 0; i < was.size(); i++)
                for (String field : new String[]{"id", "text", "outgoing", "status"})
                    assertEquals(field, was.get(i).getAsJsonObject().get(field), now.get(i).getAsJsonObject().get(field));
            JsonArray unread = chat.call("inbox", args()).getAsJsonArray();
            assertEquals(1, unread.size());
            assertEquals(before.get("unread"), unread.get(0).getAsJsonObject().get("id"));
            JsonObject voice = chat.call("audio", args("message_id", before.get("voice").getAsString())).getAsJsonObject();
            assertEquals(7, voice.get("mode").getAsInt());
            assertEquals(1000, voice.get("duration_ms").getAsInt());
            added = chat.call("queue", args("address", address, "text", "После обновления")).getAsString();
        }
        // The store of the earlier version is only read: an application that is rolled back still finds what it had.
        assertArrayEquals(left, Files.readAllBytes(first.toPath()));
        assertTrue(second.exists());
        assertFalse(new String(Files.readAllBytes(second.toPath()), StandardCharsets.UTF_8).contains("После обновления"));
        try (ChatLocalAndroid chat = ChatLocalAndroid.open(context(), false)) {
            JsonArray now = history(chat, before).getAsJsonArray("messages");
            assertEquals(6, now.size());
            assertEquals(before.get("waiting"), now.get(4).getAsJsonObject().get("id"));
            assertEquals(added, now.get(5).getAsJsonObject().get("id").getAsString());
        }
        assertArrayEquals(left, Files.readAllBytes(first.toPath()));
        reset();
    }

    @Test public void theStoreTellsOfAChangeAndGivesTheScreenItsWindowFilesAndDeleting() throws Exception {
        reset();
        ChatLocalAndroid closed;
        java.util.concurrent.atomic.AtomicInteger told = new java.util.concurrent.atomic.AtomicInteger();
        try (ChatLocalAndroid chat = ChatLocalAndroid.open(context(), true)) {
            closed = chat;
            JsonObject peer = peer(chat); trust(chat, peer);
            String address = peer.get("address").getAsString();
            // The store calls the application by itself after a change, on the thread that made it.
            chat.watch(new ChatStoreListener(told::incrementAndGet));
            long before = chat.call("revision", args()).getAsLong();
            assertEquals(0, told.get());
            String first = chat.call("queue", args("address", address, "text", "Первое")).getAsString();
            assertEquals(1, told.get());
            assertTrue(chat.call("revision", args()).getAsLong() > before);
            // One request brings the conversations and, for an open one, a window of its messages.
            JsonObject list = args("address", null); list.add("end", com.google.gson.JsonNull.INSTANCE); list.addProperty("pages", 1);
            JsonObject chats = chat.call("view", list).getAsJsonObject();
            assertTrue(chats.get("page").isJsonNull());
            JsonObject card = chats.getAsJsonArray("conversations").get(0).getAsJsonObject();
            assertEquals(address, card.get("address").getAsString());
            assertEquals(1, card.get("total").getAsInt()); assertEquals(0, card.get("unread").getAsInt());
            assertEquals(first, card.getAsJsonObject("last").get("id").getAsString());
            // A small file under a name as a file manager gives it, with a caption.
            byte[] data = new byte[3000]; new java.security.SecureRandom().nextBytes(data);
            String file = chat.call("queue_file", args("address", address, "name", "отчёт/2026.pdf",
                "data", java.util.Base64.getEncoder().encodeToString(data), "text", "Подпись")).getAsString();
            assertEquals(2, told.get());
            JsonObject saved = chat.call("file", args("message_id", file)).getAsJsonObject();
            assertEquals("отчёт_2026.pdf", saved.get("name").getAsString());
            assertEquals(3000, saved.get("size").getAsInt()); assertEquals("Подпись", saved.get("text").getAsString());
            assertArrayEquals(data, java.util.Base64.getDecoder().decode(saved.get("data").getAsString()));
            JsonObject open = args("address", address); open.add("end", com.google.gson.JsonNull.INSTANCE); open.addProperty("pages", 2);
            JsonObject page = chat.call("view", open).getAsJsonObject().getAsJsonObject("page");
            assertTrue(page.get("before").isJsonNull());
            JsonArray messages = page.getAsJsonArray("messages");
            assertEquals(2, messages.size());
            assertEquals(first, messages.get(0).getAsJsonObject().get("id").getAsString());
            JsonObject shown = messages.get(1).getAsJsonObject();
            assertEquals("file", shown.get("kind").getAsString()); assertEquals("отчёт_2026.pdf", shown.get("name").getAsString());
            assertEquals(3000, shown.get("size").getAsInt()); assertEquals("Подпись", shown.get("text").getAsString());
            assertTrue(shown.get("seq").getAsLong() > messages.get(0).getAsJsonObject().get("seq").getAsLong());
            // A window that ends before the file holds the first message alone.
            open.addProperty("end", shown.get("seq").getAsLong()); open.addProperty("pages", 1);
            messages = chat.call("view", open).getAsJsonObject().getAsJsonObject("page").getAsJsonArray("messages");
            assertEquals(1, messages.size()); assertEquals(first, messages.get(0).getAsJsonObject().get("id").getAsString());
            // Nothing here is unread; deleting touches this device only and is told like any other change.
            assertEquals(0, chat.call("mark_conversation", args("address", address, "flag", "read")).getAsInt());
            assertTrue(chat.call("delete_message", args("message_id", first)).getAsBoolean());
            assertEquals(3, told.get());
            assertEquals(1, chat.call("delete_conversation", args("address", address)).getAsInt());
            chats = chat.call("view", list).getAsJsonObject();
            assertEquals(1, chats.getAsJsonArray("conversations").size());
            assertEquals(0, chats.getAsJsonArray("conversations").get(0).getAsJsonObject().get("total").getAsInt());
            assertTrue(told.get() > 3);
        }
        try { closed.watch(new ChatStoreListener(told::incrementAndGet)); fail("A closed store took a listener"); }
        catch (ChatLocalAndroid.ChatException expected) { assertEquals("closed", expected.code); }
        // The store that is opened next is listened to anew: the application registers itself at every opening.
        int earlier = told.get();
        try (ChatLocalAndroid chat = ChatLocalAndroid.open(context(), false)) {
            JsonObject peer = peer(chat);
            chat.call("queue", args("address", peer.get("address").getAsString(), "text", "Без слушателя"));
            assertEquals(earlier, told.get());
        }
        reset();
    }

    @Test public void theVoiceModesThatTheApplicationNamesReachTheStoreAsTheSameNumbers() throws Exception {
        reset();
        com.chaquo.python.PyObject bridge = PythonRuntimeAndroid.get(context()).getModule("fc_chat_store");
        // An array of Java numbers is read by the store as the same numbers.
        assertEquals("(3, 4, 7, 8, 9, 16)", bridge.callAttr("voice_modes", new int[]{16, 7, 8, 9, 3, 4}).toString());
        assertEquals("(7, 8, 9, 16)", bridge.callAttr("voice_modes", new int[]{9, 8, 7, 16}).toString());
        for (int[] wrong : new int[][]{{}, {16, 7, 8}, {3, 4, 7, 8, 9}, {16, 7, 8, 9, 5}, {16, 7, 8, 9, 9}, {16, 7, 8, 9, -1}, {16, 7, 8, 9, 48}}) {
            // The store refuses a list that an application could not have meant...
            try { bridge.callAttr("voice_modes", wrong); fail("The store took " + Arrays.toString(wrong)); }
            catch (com.chaquo.python.PyException expected) { assertTrue(expected.getMessage(), expected.getMessage().contains("runtime_context_unavailable")); }
            // ...and its owner does not begin with one: no key is made that would be left without a store.
            try (ChatLocalAndroid unexpected = ChatLocalAndroid.open(context(), true, wrong)) { fail("An account was made with " + Arrays.toString(wrong)); }
            catch (ChatLocalAndroid.ChatException expected) { assertEquals("runtime_context_unavailable", expected.code); }
            assertFalse(ChatLocalAndroid.hasState(context()));
        }
        com.google.gson.JsonElement profile; String waiting;
        try (ChatLocalAndroid chat = ChatLocalAndroid.open(context(), true, new int[]{16, 7, 8, 9, 3, 4})) {
            profile = chat.call("profile", args());
            JsonObject peer = peer(chat); trust(chat, peer);
            // A second at 700 bit/s is 25 frames of four bytes. This contact has not said that its application plays
            // the mode, so the store keeps the recording and waits; the application records at 1600 bit/s for such a one.
            byte[] frames = new byte[100]; new java.security.SecureRandom().nextBytes(frames);
            JsonObject light = args("address", peer.get("address").getAsString(), "audio", java.util.Base64.getEncoder().encodeToString(frames));
            light.addProperty("mode", 3); light.addProperty("confirmed", true);
            waiting = chat.call("queue_radio", light).getAsString();
            JsonObject voice = chat.call("audio", args("message_id", waiting)).getAsJsonObject();
            assertEquals(3, voice.get("mode").getAsInt()); assertEquals(1000, voice.get("duration_ms").getAsInt());
            assertArrayEquals(frames, java.util.Base64.getDecoder().decode(voice.get("audio").getAsString()));
            JsonObject kept = history(chat, peer).getAsJsonArray("messages").get(0).getAsJsonObject();
            assertEquals(waiting, kept.get("id").getAsString()); assertEquals("contact_update", kept.get("hold").getAsString());
            // Frames of another size are not this mode, and a number that is no mode is not recorded under.
            light.addProperty("audio", java.util.Base64.getEncoder().encodeToString(new byte[101]));
            try { chat.call("queue_radio", light); fail("Torn frames were taken"); }
            catch (ChatLocalAndroid.ChatException expected) { assertEquals("invalid_input", expected.code); }
            light.addProperty("audio", java.util.Base64.getEncoder().encodeToString(frames)); light.addProperty("mode", 5);
            try { chat.call("queue_radio", light); fail("An unknown mode was taken"); }
            catch (ChatLocalAndroid.ChatException expected) { assertEquals("invalid_input", expected.code); }
        }
        // The account is the same whatever the application names at a later opening, also when it names nothing.
        for (int[] named : new int[][]{{16, 7, 8, 9}, null, {16, 3, 4, 7, 8, 9}})
            try (ChatLocalAndroid chat = ChatLocalAndroid.open(context(), false, named)) {
                assertEquals(profile, chat.call("profile", args()));
                assertEquals(3, chat.call("audio", args("message_id", waiting)).getAsJsonObject().get("mode").getAsInt());
            }
        reset();
    }

    @Test public void orphanAndMissingDatabaseNeverRegenerate() throws Exception {
        reset();
        assertFalse(ChatLocalAndroid.hasState(context()));
        try (ChatLocalAndroid chat = ChatLocalAndroid.open(context(), true)) { chat.call("profile", args()); }
        Files.delete(new File(root(), "chat-store/history2.sqlite").toPath());
        assertTrue(ChatLocalAndroid.hasState(context()));
        refused(false); refused(true);
        assertFalse(new File(root(), "chat-store/history2.sqlite").exists());
        reset();
        byte[] key = new ChatKeyVault(context()).create(); Arrays.fill(key, (byte) 0);
        assertTrue(ChatLocalAndroid.hasState(context()));
        refused(false); refused(true);
        assertFalse(new File(root(), "chat-store").exists());
        reset();
    }

    @Test public void missingWrappingKeyDoesNotReplaceHistory() throws Exception {
        reset();
        try (ChatLocalAndroid chat = ChatLocalAndroid.open(context(), true)) { chat.call("profile", args()); }
        byte[] before = Files.readAllBytes(new File(root(), "chat-store/history2.sqlite").toPath());
        KeyStore keys = KeyStore.getInstance("AndroidKeyStore"); keys.load(null);
        keys.deleteEntry("family-connect-chat-store-v1");
        assertTrue(ChatLocalAndroid.hasState(context()));
        refused(false); refused(true);
        assertFalse(keys.containsAlias("family-connect-chat-store-v1"));
        assertArrayEquals(before, Files.readAllBytes(new File(root(), "chat-store/history2.sqlite").toPath()));
        reset();
    }
}
