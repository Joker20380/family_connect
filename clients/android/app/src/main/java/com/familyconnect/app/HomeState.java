package com.familyconnect.app;

/** What the main screen says about the VPN: the name of the state, one line of explanation and the words inside the round button, for both views. */
enum HomeState {
    OFF(RouteSign.OFF,WheelArt.Sign.OPEN,R.string.tag_off,R.string.home_off,R.string.home_off_note,R.string.wheel_off,R.string.wheel_connect,R.string.home_off,R.string.easy_off_hint,R.string.wheel_connect),
    CONNECTING(RouteSign.CONNECTING,WheelArt.Sign.OPEN,R.string.tag_connecting,R.string.home_connecting,R.string.home_connecting_note,R.string.wheel_wait,R.string.wheel_connecting,R.string.easy_connecting,R.string.easy_wait_hint,R.string.wheel_cancel),
    RESTORING(RouteSign.CONNECTING,WheelArt.Sign.OPEN,R.string.tag_connecting,R.string.home_restoring,R.string.home_connecting_note,R.string.wheel_wait,R.string.wheel_connecting,R.string.easy_connecting,R.string.easy_wait_hint,R.string.wheel_cancel),
    DISCONNECTING(RouteSign.OFF,WheelArt.Sign.OPEN,R.string.tag_disconnecting,R.string.home_disconnecting,R.string.home_wait_note,R.string.wheel_wait,R.string.wheel_disconnecting,R.string.easy_disconnecting,R.string.easy_wait_hint,R.string.wheel_please_wait),
    CONNECTED(RouteSign.CONNECTED,WheelArt.Sign.CLOSED,R.string.tag_on,R.string.home_on,R.string.home_on_note,R.string.wheel_on,R.string.wheel_disconnect,R.string.home_on,R.string.easy_on_hint,R.string.wheel_disconnect),
    /** The first check through the VPN is not finished yet. */
    CHECKING(RouteSign.CONNECTING,WheelArt.Sign.CLOSED,R.string.tag_on,R.string.home_on,R.string.home_check_note,R.string.wheel_on,R.string.wheel_disconnect,R.string.home_on,R.string.easy_check_hint,R.string.wheel_disconnect),
    /** The VPN is on, but no answer or no data comes through it. */
    SILENT(RouteSign.SILENT,WheelArt.Sign.CLOSED,R.string.tag_silent,R.string.home_silent,R.string.home_silent_note,R.string.wheel_on,R.string.wheel_disconnect,R.string.easy_silent,R.string.easy_silent_hint,R.string.wheel_disconnect),
    /** The connection has failed and nothing is left of it. */
    FAILED(RouteSign.FAILED,WheelArt.Sign.CROSS,R.string.tag_failed,R.string.home_failed,0,R.string.wheel_off,R.string.wheel_again,R.string.easy_failed,R.string.easy_failed_hint,R.string.wheel_again),
    /** The connection has failed, but it still has to be closed by hand. */
    STUCK(RouteSign.FAILED,WheelArt.Sign.CROSS,R.string.tag_failed,R.string.home_failed,0,R.string.wheel_stop,R.string.wheel_disconnect,R.string.easy_failed,R.string.easy_stuck_hint,R.string.wheel_disconnect),
    UNFINISHED(RouteSign.UNFINISHED,WheelArt.Sign.CROSS,R.string.tag_unfinished,R.string.home_unfinished,R.string.home_unfinished_note,R.string.wheel_stop,R.string.wheel_disconnect,R.string.easy_unfinished,R.string.easy_unfinished_hint,R.string.wheel_disconnect),
    OFFLINE(RouteSign.OFFLINE,WheelArt.Sign.NO_NETWORK,R.string.tag_offline,R.string.home_offline,R.string.home_offline_note,R.string.wheel_off,R.string.wheel_no_network,R.string.home_offline,R.string.easy_offline_hint,R.string.wheel_no_network),
    CLOSED(RouteSign.CLOSED,WheelArt.Sign.OPEN,R.string.tag_closed,R.string.home_closed,R.string.home_closed_note,R.string.wheel_get,R.string.wheel_access,R.string.home_closed,R.string.easy_closed_hint,R.string.wheel_get),
    /** The service is being asked whether this phone has access. */
    ASKING(RouteSign.CLOSED,WheelArt.Sign.OPEN,R.string.tag_closed,R.string.home_asking,R.string.home_wait_note,R.string.wheel_wait,R.string.wheel_checking,R.string.home_asking,R.string.easy_wait_hint,R.string.wheel_please_wait);

    final RouteSign route;final WheelArt.Sign sign;
    /** One word for the top of the Route screen. */
    final int tag;
    /** note is 0 when the reason of the failure is told instead. */
    final int title,note,word,act,easyTitle,easyHint,easyAct;
    HomeState(RouteSign route,WheelArt.Sign sign,int tag,int title,int note,int word,int act,int easyTitle,int easyHint,int easyAct){
        this.route=route;this.sign=sign;this.tag=tag;this.title=title;this.note=note;this.word=word;this.act=act;this.easyTitle=easyTitle;this.easyHint=easyHint;this.easyAct=easyAct;
    }
    static HomeState of(String state,String health,boolean failed,boolean network,boolean access,boolean asking){
        switch(state){
            case "restoring":case "reconnecting":return RESTORING;
            case "disconnecting":return DISCONNECTING;
            case "failed":return STUCK;
            case "on":return failed||"unavailable".equals(health)?SILENT:"ok".equals(health)?CONNECTED:CHECKING;
        }
        switch(RouteSign.of(state,health,failed,network,access)){
            case CONNECTING:return CONNECTING;
            case UNFINISHED:return UNFINISHED;
            case FAILED:return FAILED;
            case OFFLINE:return OFFLINE;
            case CLOSED:return asking?ASKING:CLOSED;
            default:return OFF;
        }
    }
    /** The VPN is being switched: the runner goes round and a second tap stops it. */
    boolean busy(){return this==CONNECTING||this==RESTORING;}
    boolean on(){return this==CONNECTED||this==CHECKING||this==SILENT;}
    /** A tap ends the connection or an attempt at it. */
    boolean ends(){return on()||busy()||this==DISCONNECTING||this==STUCK||this==UNFINISHED;}
    /** There is access, so there is a server to show and to choose. */
    boolean open(){return this!=CLOSED&&this!=ASKING;}
    /** The connection has failed: the reason is told instead of a note. */
    boolean broken(){return this==FAILED||this==STUCK;}
    /** The choice of another method is worth a hint now. */
    boolean advice(){return broken()||this==SILENT;}
}
