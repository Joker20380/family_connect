package com.familyconnect.app;

import android.app.Activity;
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
