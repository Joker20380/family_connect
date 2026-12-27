package com.familyconnect.app;

import org.junit.Test;
import static org.junit.Assert.*;

public class GatewayPickerTest {
    @Test public void everyModeShowsTheSamePhysicalServersInTheSameOrder(){
        for(String transport:new String[]{"auto","awg","tcp","telemost"}){
            assertArrayEquals(ControlFriendsCatalog.GATEWAYS.toArray(new String[0]),GatewayPicker.targets(transport));
            for(String target:GatewayPicker.targets(transport)){
                assertEquals(target,GatewayPicker.target(target,"nl-amsterdam-1",transport));
                assertEquals(target,GatewayPicker.target(target,"nl-amsterdam-2",transport));
            }
        }
    }

    @Test public void legacyCountryPreferencesRecoverTheSavedNodeAndRussiaBecomesAmsterdam(){
        for(String transport:new String[]{"auto","awg","tcp","telemost"}){
            assertEquals("nl-amsterdam-1",GatewayPicker.target("nl","",transport));
            assertEquals("nl-amsterdam-1",GatewayPicker.target("nl","unknown",transport));
            assertEquals("nl-amsterdam-2",GatewayPicker.target("nl","nl-amsterdam-2",transport));
            assertEquals("nl-amsterdam-2",GatewayPicker.target("ru","nl-amsterdam-2",transport));
            assertEquals("nl-amsterdam-1",GatewayPicker.target("ru","",transport));
        }
    }

    @Test public void russiaIsNotOfferedAndASavedChoiceOfItIsKnown(){
        assertTrue(GatewayPicker.retired("ru"));for(String kept:new String[]{null,"","nl","nl-amsterdam-1","nl-amsterdam-2"})assertFalse(GatewayPicker.retired(kept));
        for(String transport:new String[]{"auto","awg","tcp","telemost"})assertFalse(java.util.Arrays.asList(GatewayPicker.targets(transport)).contains("ru"));
        assertFalse(GatewayPicker.available("ru","telemost"));
        assertFalse(GatewayPicker.meshSupported("ru"));
        assertFalse(GatewayPicker.meshSupported("unknown"));
        for(String transport:new String[]{"auto","awg","tcp"})assertTrue(GatewayPicker.available("ru",transport));
        for(String target:new String[]{null,"nl","nl-amsterdam-1","nl-amsterdam-2"})assertTrue(GatewayPicker.meshSupported(target));
    }

    @Test public void choicesAreFreshAndComeFromTheAdmittedGatewayRegistry(){
        GatewayPicker.targets("telemost")[0]="unknown";
        assertEquals("nl-amsterdam-1",GatewayPicker.targets("auto")[0]);
        assertEquals(ControlFriendsCatalog.GATEWAYS.size(),GatewayPicker.targets("auto").length);
        for(String gateway:ControlFriendsCatalog.GATEWAYS)assertTrue(java.util.Arrays.asList(GatewayPicker.targets("auto")).contains(gateway));
    }

    @Test public void autoAndMeshRefreshBothServersAndOtherModesOnlyThePrimaryChatCache(){
        for(String transport:new String[]{"auto","telemost"}){
            // MESH goes on through the other server when the chosen one does not answer.
            for(String target:new String[]{"nl-amsterdam-2","nl-amsterdam-1","nl",null})
                assertArrayEquals(new String[]{"nl-amsterdam-1","nl-amsterdam-2"},GatewayPicker.readinessTargets(target,transport));
            for(String target:new String[]{"ru","unknown"})
                assertArrayEquals(new String[]{"nl-amsterdam-1"},GatewayPicker.readinessTargets(target,transport));
        }
        for(String transport:new String[]{"awg","tcp","unknown",null})
            assertArrayEquals(new String[]{"nl-amsterdam-1"},GatewayPicker.readinessTargets("nl-amsterdam-2",transport));
    }

    @Test public void everyServerHasItsOwnNameAndItsCountry(){
        java.util.Set<Integer> names=new java.util.HashSet<>();
        for(String target:GatewayPicker.targets("auto"))assertTrue(target,names.add(GatewayPicker.label(target)));
        assertEquals(GatewayPicker.country("nl-amsterdam-1"),GatewayPicker.country("nl-amsterdam-2"));
        assertNotEquals(GatewayPicker.country("nl-amsterdam-1"),GatewayPicker.country("ru"));
        // The service itself chooses the server of an old profile, so no number is made up for it.
        assertFalse(names.contains(GatewayPicker.label("nl")));
    }

    @Test public void aServerOfTheListIsOfferedWithoutMeshAndAVanishedChoiceMovesToTheFirst()throws Exception{
        ServerList.offer(ServerListTest.threeServers());
        try{
            for(String transport:new String[]{"auto","awg","tcp","telemost"}){
                assertArrayEquals(new String[]{"nl-amsterdam-1","nl-amsterdam-2","de-frankfurt-1"},GatewayPicker.targets(transport));
                assertEquals("de-frankfurt-1",GatewayPicker.target("de-frankfurt-1","nl-amsterdam-2",transport));
                assertEquals("de-frankfurt-1",GatewayPicker.target("nl","de-frankfurt-1",transport));
                // A choice of a server taken out of the list, or of «Россия», becomes the first server.
                assertEquals("nl-amsterdam-1",GatewayPicker.target("de-berlin-1","de-berlin-1",transport));
                assertEquals("nl-amsterdam-1",GatewayPicker.target("ru","",transport));
                assertArrayEquals(new String[]{"nl-amsterdam-1"},GatewayPicker.readinessTargets("de-frankfurt-1",transport));
            }
            assertTrue(GatewayPicker.retired("de-berlin-1"));assertTrue(GatewayPicker.retired("ru"));
            for(String kept:new String[]{null,"","nl","nl-amsterdam-1","nl-amsterdam-2","de-frankfurt-1","unknown"})assertFalse(String.valueOf(kept),GatewayPicker.retired(kept));
            assertFalse(GatewayPicker.meshSupported("de-frankfurt-1"));assertFalse(GatewayPicker.available("de-frankfurt-1","telemost"));
            for(String transport:new String[]{"auto","awg","tcp"})assertTrue(GatewayPicker.available("de-frankfurt-1",transport));
            assertEquals(R.string.gateway_assigned,GatewayPicker.label("de-frankfurt-1"));
        }finally{ServerList.offer(null);}
        // Without the list a server of it is one that is not offered.
        assertTrue(GatewayPicker.retired("de-frankfurt-1"));assertEquals("nl-amsterdam-1",GatewayPicker.target("de-frankfurt-1","de-frankfurt-1","awg"));
    }

    @Test public void readinessChoicesCannotMutateOtherScopes(){
        GatewayPicker.readinessTargets("nl-amsterdam-2","auto")[0]="ru";
        assertArrayEquals(new String[]{"nl-amsterdam-1","nl-amsterdam-2"},GatewayPicker.readinessTargets("nl-amsterdam-2","telemost"));
    }
}
