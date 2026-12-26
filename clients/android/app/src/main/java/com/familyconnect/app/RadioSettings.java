package com.familyconnect.app;

import android.content.Context;
import android.os.Build;
import android.widget.LinearLayout;

/** How voice messages are recorded: in normal quality or in one of the sparing test modes for a weak network. */
final class RadioSettings {
    /** The modes as the person sees them, from the best sound to the least data. */
    private static final int[] ORDER={16,9,8,7,4,3};
    static android.content.SharedPreferences preferences(Context context){return context.getSharedPreferences("exit-voice",Context.MODE_PRIVATE);}
    static int mode(Context context){return VoiceCompatibility.mode(preferences(context).getInt("mode",16),Build.VERSION.SDK_INT);}
    /** The place of a mode in the list. */
    static int place(int mode){for(int index=0;index<ORDER.length;index++)if(ORDER[index]==mode)return index;return 0;}
    static void attach(LinearLayout parent){
        Context context=parent.getContext();LinearLayout list=Rows.frame(parent);list.setTag("voice_modes");Rows.heading(list,R.string.voice_title);
        // An old Android records only the sparing modes.
        int[] modes=java.util.Arrays.stream(ORDER).filter(mode->java.util.Arrays.stream(VoiceCompatibility.modes(Build.VERSION.SDK_INT)).anyMatch(known->known==mode)).toArray();
        String[] names=context.getResources().getStringArray(R.array.voice_modes),notes=context.getResources().getStringArray(R.array.voice_modes_notes);
        Rows.Choice[] choice=new Rows.Choice[1];choice[0]=new Rows.Choice(list,index->{preferences(context).edit().putInt("mode",modes[index]).apply();choice[0].choose(index);});
        for(int index=0;index<modes.length;index++){choice[0].add(names[place(modes[index])],notes[place(modes[index])]);if(modes[index]==mode(context))choice[0].choose(index);}
        LinearLayout more=new LinearLayout(context);more.setOrientation(LinearLayout.VERTICAL);list.addView(more);
        Rows.say(more,context.getString(Build.VERSION.SDK_INT>=29?R.string.voice_note:R.string.radio_legacy_notice),12,TerminalUi.MUTED,11,6);
        Rows.say(more,context.getString(R.string.voice_light_note),12,TerminalUi.MUTED,0,13);
    }
}
