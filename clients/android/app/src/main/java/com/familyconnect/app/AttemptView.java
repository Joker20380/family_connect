package com.familyconnect.app;

import android.app.Activity;
import android.widget.LinearLayout;
import com.google.gson.*;

final class AttemptView {
    static int message(ConnectionAttempts.Code code){
        switch(code){
            case CONFIG_NETWORK:return R.string.attempt_config_network;
            case CONFIG_SERVICE:return R.string.attempt_config_service;
            case CONFIG_CACHED:return R.string.attempt_config_cached;
            case ACCESS_DENIED:return R.string.attempt_access_denied;
            case CONFIG_INVALID:return R.string.attempt_config_invalid;
            case STORAGE_FAILED:return R.string.attempt_storage_failed;
            case SERVER_NO_REPLY:return R.string.attempt_server_no_reply;
            case CONNECTION_RESET:return R.string.attempt_connection_reset;
            case CONNECTION_REFUSED:return R.string.attempt_connection_refused;
            case TLS_FAILED:return R.string.attempt_tls_failed;
            case DNS_FAILED:return R.string.attempt_dns_failed;
            case DATA_STALLED:return R.string.attempt_data_stalled;
            case NETWORK_CHANGED:return R.string.attempt_network_changed;
            case CANCELLED:return R.string.attempt_cancelled;
            case NONE:return R.string.attempt_success;
            default:return R.string.failed;
        }
    }
    /** The same reason in two or three words, for the line under the state of the VPN. */
    static int brief(int message){
        int[][] pairs={{R.string.attempt_config_network,R.string.brief_config_network},{R.string.attempt_config_service,R.string.brief_config_service},{R.string.attempt_access_denied,R.string.brief_access_denied},
            {R.string.attempt_config_invalid,R.string.brief_config_invalid},{R.string.attempt_storage_failed,R.string.brief_storage_failed},{R.string.attempt_server_no_reply,R.string.brief_server_no_reply},
            {R.string.attempt_connection_reset,R.string.brief_connection_reset},{R.string.attempt_connection_refused,R.string.brief_connection_refused},{R.string.attempt_tls_failed,R.string.brief_tls_failed},
            {R.string.attempt_dns_failed,R.string.brief_dns_failed},{R.string.attempt_data_stalled,R.string.brief_data_stalled},{R.string.attempt_network_changed,R.string.brief_network_changed},{R.string.attempt_cancelled,R.string.brief_cancelled},{R.string.app_vpn_invalid,R.string.brief_apps_invalid}};
        for(int[] pair:pairs)if(pair[0]==message)return pair[1];
        return R.string.brief_unknown;
    }
    static ConnectionAttempts.Code reason(JsonObject attempt){
        if(attempt==null)return ConnectionAttempts.Code.INTERNAL;
        JsonArray events=attempt.getAsJsonArray("events");
        ConnectionAttempts.Code first=ConnectionAttempts.Code.valueOf(attempt.get("first_error").getAsString());
        for(int index=events.size()-1;index>=0;index--){
            JsonObject event=events.get(index).getAsJsonObject();
            if("TERMINATED".equals(event.get("stage").getAsString())&&!"NONE".equals(event.get("code").getAsString())){
                ConnectionAttempts.Code last=ConnectionAttempts.Code.valueOf(event.get("code").getAsString());
                return last==ConnectionAttempts.Code.ACCESS_DENIED||first==ConnectionAttempts.Code.NONE?last:first;
            }
        }
        return first;
    }
    /** Why an attempt has not worked; a connection whose data has stopped did not work either. */
    static ConnectionAttempts.Code cause(JsonObject attempt){return ConnectionAttempts.transferStalled(attempt)?ConnectionAttempts.Code.DATA_STALLED:reason(attempt);}
    /** What came of an attempt that is over, in a few words: why it has not worked or how it ended. */
    static int outcome(JsonObject attempt){
        if(ConnectionAttempts.failed(attempt)||ConnectionAttempts.transferStalled(attempt))return brief(message(cause(attempt)));
        // Only an answer through the VPN makes an attempt a connection; before it the person has just stopped the attempt.
        for(JsonElement raw:attempt.getAsJsonArray("events")){JsonObject event=raw.getAsJsonObject();if("DNS".equals(event.get("stage").getAsString())&&"OK".equals(event.get("result").getAsString()))return R.string.steps_done;}
        return R.string.brief_cancelled;
    }
    /** What went wrong in an attempt, in four lines, and what can be done about it. */
    static Sheet failure(Activity activity,JsonObject attempt,Runnable chooseMode,Runnable steps){
        ConnectionAttempts.Code code=cause(attempt);
        Sheet sheet=new Sheet(activity,activity.getString(R.string.fail_title),Moments.when(activity,attempt.get("started_at_ms").getAsLong()));
        summary(sheet,sheet.rows(),activity,attempt,attempt.get("gateway").getAsString(),code);
        if(code!=ConnectionAttempts.Code.ACCESS_DENIED)sheet.button(R.string.fail_other,true,chooseMode);
        sheet.button(R.string.diagnostics_send,false,()->Diagnostics.share(activity));sheet.button(R.string.fail_steps,false,steps);return sheet;
    }
    /** The first lines about an attempt: the server, the method and, when it has not worked, the reason with its code. */
    private static void summary(Sheet sheet,LinearLayout lines,Activity activity,JsonObject attempt,String gateway,ConnectionAttempts.Code code){
        String mode=attempt.get("mode").getAsString();
        if(!"UNKNOWN".equals(gateway))sheet.line(lines,R.string.pick_server,activity.getString(GatewayPicker.label(gateway)));
        sheet.line(lines,R.string.pick_method,"auto".equals(mode)?activity.getString(R.string.method_auto):TransportPresentation.label(mode));
        if(code!=ConnectionAttempts.Code.NONE){sheet.line(lines,R.string.fail_reason,activity.getString(message(code)));sheet.line(lines,R.string.fail_code,code.name());}
    }
    /** The whole course of an attempt for specialists: what was tried, what came of it and how long it took. The messages have a connection of their own, so they stand apart. */
    static Sheet steps(Activity activity,JsonObject attempt,Runnable stopMessages){
        Sheet sheet=new Sheet(activity,activity.getString(R.string.steps_title),attempt==null?activity.getString(R.string.attempt_none):activity.getString(R.string.steps_lead,Moments.when(activity,attempt.get("started_at_ms").getAsLong()),attempt.get("id").getAsString().substring(0,8)));
        LinearLayout rows=sheet.rows();ConnectionTerminal.Snapshot vpn=ConnectionTerminal.VPN.snapshot(),chat=ConnectionTerminal.CHAT.snapshot();
        if(attempt!=null)events(sheet,rows,activity,attempt);
        // Nothing could be written down, but the app still remembers the stages.
        else for(int index=0;index<vpn.lines.size();index++)stage(sheet,rows,activity,vpn,index);
        if(chat.attempt==0)sheet.step(rows,Sign.Shape.SQUARE,TerminalUi.MUTED,activity.getString(R.string.steps_messages),activity.getString(R.string.steps_messages_none),"");
        else{
            String[] names=activity.getResources().getStringArray(R.array.connection_terminal_stages);StringBuilder course=new StringBuilder();
            for(ConnectionTerminal.Stage stage:chat.lines){if(course.length()>0)course.append('\n');course.append(words(names[stage.ordinal()]));}
            Sign.Shape sign=!chat.finished?Sign.Shape.DIAMOND:chat.success?Sign.Shape.LAMP:Sign.Shape.CROSS;
            sheet.step(rows,sign,!chat.finished?TerminalUi.AMBER:chat.success?TerminalUi.MINT:TerminalUi.CORAL,activity.getString(R.string.steps_messages),result(activity,!chat.finished?ConnectionAttempts.Result.STARTED:chat.success?ConnectionAttempts.Result.OK:ConnectionAttempts.Result.FAILED),course);
            if(!chat.finished)sheet.button(R.string.steps_messages_stop,false,()->{if(ConnectionTerminal.CHAT.snapshot().attempt==chat.attempt)stopMessages.run();});
        }
        sheet.button(R.string.diagnostics_send,false,()->Diagnostics.share(activity));return sheet;
    }
    private static String result(Activity activity,ConnectionAttempts.Result result){return activity.getResources().getStringArray(R.array.attempt_results)[result.ordinal()].toLowerCase(Moments.locale(activity));}
    /** The words of a stage without the mark before them. */
    static String words(String stage){return stage.replaceFirst("^\\[ .. \\] ","");}
    private static void stage(Sheet sheet,LinearLayout rows,Activity activity,ConnectionTerminal.Snapshot vpn,int index){
        ConnectionTerminal.Stage stage=vpn.lines.get(index);String text=activity.getResources().getStringArray(R.array.connection_terminal_stages)[stage.ordinal()];
        ConnectionAttempts.Result result=text.startsWith("[ OK")?ConnectionAttempts.Result.OK:text.startsWith("[ !!")?ConnectionAttempts.Result.FAILED:text.startsWith("[ --")?ConnectionAttempts.Result.SKIPPED:ConnectionAttempts.Result.STARTED;
        sheet.step(rows,sign(result),ink(result),words(text),result==ConnectionAttempts.Result.STARTED?"":result(activity,result),"");
    }
    private static Sign.Shape sign(ConnectionAttempts.Result result){switch(result){case OK:return Sign.Shape.LAMP;case FAILED:return Sign.Shape.CROSS;case STARTED:return Sign.Shape.DIAMOND;default:return Sign.Shape.SQUARE;}}
    private static int ink(ConnectionAttempts.Result result){switch(result){case OK:return TerminalUi.MINT;case FAILED:return TerminalUi.CORAL;case STARTED:return TerminalUi.AMBER;default:return TerminalUi.MUTED;}}
    private static void events(Sheet sheet,LinearLayout rows,Activity activity,JsonObject attempt){
        JsonArray events=attempt.getAsJsonArray("events");String server=events.get(0).getAsJsonObject().get("gateway").getAsString();java.util.Locale locale=Moments.locale(activity);
        // An end that the person has asked for is not an error; the last stage tells about it.
        ConnectionAttempts.Code end=!"CONNECTED".equals(attempt.get("state").getAsString())||ConnectionAttempts.transferStalled(attempt)?cause(attempt):ConnectionAttempts.Code.NONE;
        summary(sheet,rows,activity,attempt,server,end==ConnectionAttempts.Code.CANCELLED?ConnectionAttempts.Code.NONE:end);
        String[] stages=activity.getResources().getStringArray(R.array.attempt_stages);
        for(int index=0;index<events.size();index++){
            JsonObject event=events.get(index).getAsJsonObject();String name=event.get("stage").getAsString();ConnectionAttempts.Result result=ConnectionAttempts.Result.valueOf(event.get("result").getAsString());
            // The beginning of a stage says nothing any more once its end is known.
            if(result==ConnectionAttempts.Result.STARTED&&follows(events,index,name))continue;
            if(!server.equals(event.get("gateway").getAsString())){server=event.get("gateway").getAsString();if(!"UNKNOWN".equals(server))sheet.line(rows,R.string.pick_server,activity.getString(GatewayPicker.label(server)));}
            long took=event.get("duration_ms").getAsLong();ConnectionAttempts.Code code=ConnectionAttempts.Code.valueOf(event.get("code").getAsString());
            StringBuilder more=new StringBuilder(android.text.format.DateFormat.getTimeFormat(activity).format(new java.util.Date(event.get("at_ms").getAsLong())));
            String transport=event.get("transport").getAsString();if(!"none".equals(transport))more.append(", ").append("auto".equals(transport)?activity.getString(R.string.method_auto):TransportPresentation.label(transport));
            if(event.get("http_status").getAsInt()!=0)more.append(", HTTP ").append(event.get("http_status").getAsInt());
            if(event.has("data_outcome"))more.append(", ").append(event.get("data_bytes").getAsLong()).append(" / 65536 B. ").append(activity.getResources().getStringArray(R.array.attempt_data_outcomes)[DataTransferProbe.Outcome.valueOf(event.get("data_outcome").getAsString()).ordinal()]);
            if(event.has("actor"))more.append(". ").append(activity.getResources().getStringArray(R.array.attempt_actors)[ConnectionAttempts.Actor.valueOf(event.get("actor").getAsString()).ordinal()]);
            if(code!=ConnectionAttempts.Code.NONE)more.append('\n').append(code.name()).append(": ").append(activity.getString(message(code)));
            sheet.step(rows,sign(result),ink(result),stages[ConnectionAttempts.Stage.valueOf(name).ordinal()],took==0?result(activity,result):activity.getString(R.string.steps_took,result(activity,result),String.format(locale,"%.1f",took/1000.0)),more);
        }
    }
    private static boolean follows(JsonArray events,int from,String stage){
        for(int index=from+1;index<events.size();index++)if(stage.equals(events.get(index).getAsJsonObject().get("stage").getAsString()))return true;
        return false;
    }
    static android.app.AlertDialog show(Activity activity,Runnable chooseMode){
        JsonObject attempt=Diagnostics.latestAttempt(activity);
        if(attempt==null)return new android.app.AlertDialog.Builder(activity).setTitle(R.string.attempt_last).setMessage(R.string.attempt_none).setPositiveButton(android.R.string.ok,null).show();
        StringBuilder text=new StringBuilder();
        text.append('#').append(attempt.get("id").getAsString().substring(0,8)).append(" · ").append(attempt.get("mode").getAsString().toUpperCase(java.util.Locale.ROOT)).append(" · ").append(attempt.get("gateway").getAsString()).append('\n');
        boolean stalled=ConnectionAttempts.transferStalled(attempt);
        ConnectionAttempts.Code code=stalled?ConnectionAttempts.Code.DATA_STALLED:reason(attempt);
        if(!stalled&&"CONNECTED".equals(attempt.get("state").getAsString()))text.append(activity.getString(R.string.on)).append("\n\n");
        else if(code!=ConnectionAttempts.Code.NONE)text.append(activity.getString(message(code))).append("\n").append(code.name()).append("\n\n");
        String[] stages=activity.getResources().getStringArray(R.array.attempt_stages),results=activity.getResources().getStringArray(R.array.attempt_results);
        java.text.DateFormat clock=android.text.format.DateFormat.getTimeFormat(activity);
        String server=attempt.get("gateway").getAsString();
        for(JsonElement raw:attempt.getAsJsonArray("events")){
            JsonObject event=raw.getAsJsonObject();ConnectionAttempts.Code eventCode=ConnectionAttempts.Code.valueOf(event.get("code").getAsString());
            if(!server.equals(event.get("gateway").getAsString())){server=event.get("gateway").getAsString();text.append(server).append('\n');}
            text.append(clock.format(new java.util.Date(event.get("at_ms").getAsLong()))).append(" · ").append(stages[ConnectionAttempts.Stage.valueOf(event.get("stage").getAsString()).ordinal()]);
            text.append(" · ").append(event.get("transport").getAsString().toUpperCase(java.util.Locale.ROOT)).append(" · ").append(results[ConnectionAttempts.Result.valueOf(event.get("result").getAsString()).ordinal()]);
            text.append(" · ").append(event.get("duration_ms").getAsLong()).append(" ms");
            if(event.get("http_status").getAsInt()!=0)text.append(" · HTTP ").append(event.get("http_status").getAsInt());
            if(event.has("actor"))text.append(" · ").append(activity.getResources().getStringArray(R.array.attempt_actors)[ConnectionAttempts.Actor.valueOf(event.get("actor").getAsString()).ordinal()]);
            if(event.has("data_outcome"))text.append(" · ").append(event.get("data_bytes").getAsLong()).append(" / 65536 B · ").append(activity.getResources().getStringArray(R.array.attempt_data_outcomes)[DataTransferProbe.Outcome.valueOf(event.get("data_outcome").getAsString()).ordinal()]);
            if(eventCode!=ConnectionAttempts.Code.NONE)text.append("\n").append(eventCode.name()).append(" · ").append(activity.getString(message(eventCode)));
            text.append('\n');
        }
        android.app.AlertDialog.Builder dialog=new android.app.AlertDialog.Builder(activity).setTitle(R.string.attempt_last).setMessage(text)
            .setPositiveButton(R.string.diagnostics_send,(ignored,which)->Diagnostics.share(activity)).setNegativeButton(android.R.string.cancel,null);
        if(chooseMode!=null&&(stalled||"FAILED".equals(attempt.get("state").getAsString()))&&code!=ConnectionAttempts.Code.ACCESS_DENIED)
            dialog.setNeutralButton(R.string.attempt_other_mode,(ignored,which)->chooseMode.run());
        return dialog.show();
    }
}
