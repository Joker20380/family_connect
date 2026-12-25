package com.familyconnect.app;

/** What the map and the globe say about the VPN. Every state has its own sign and its own line, not only a colour. */
enum RouteSign {
    /** A ring, no line. */ OFF(Line.NONE,R.string.globe_off),
    /** Three dots. */ CONNECTING(Line.DASHES,R.string.globe_connecting),
    /** A tick. The line is whole only when the check through the VPN has passed. */ CONNECTED(Line.WHOLE,R.string.globe_connected),
    /** An exclamation mark: the VPN is on, but there is no answer through it. */ SILENT(Line.DASHES,R.string.globe_silent),
    /** A cross at the server and on the line. */ FAILED(Line.BROKEN,R.string.globe_failed),
    /** A cross, no line: the last connection is not closed yet. */ UNFINISHED(Line.NONE,R.string.globe_unfinished),
    /** A minus: the phone itself has no internet. */ OFFLINE(Line.NONE,R.string.globe_offline),
    /** No access yet, so there is no server to show. */ CLOSED(Line.NONE,0);

    enum Line{NONE,DASHES,WHOLE,BROKEN}
    final Line line;
    /** The words for TalkBack with a place for the name of the server; 0 when there is nothing to say. */
    final int words;
    RouteSign(Line line,int words){this.line=line;this.words=words;}

    static RouteSign of(String state,String health,boolean failed,boolean network,boolean access){
        switch(state){
            case "on":return "ok".equals(health)?CONNECTED:"unavailable".equals(health)?SILENT:CONNECTING;
            case "connecting":case "reconnecting":case "restoring":return CONNECTING;
            case "cleanup-required":return UNFINISHED;
            case "disconnecting":return OFF;
            default:return !access?CLOSED:!network?OFFLINE:failed||"failed".equals(state)?FAILED:OFF;
        }
    }
}
