package com.familyconnect.app;

import android.content.Context;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.time.temporal.ChronoUnit;
import java.util.Locale;

/** Days and times in plain words, in the language of the app. */
final class Moments {
    static LocalDate date(long seconds,ZoneId zone){return Instant.ofEpochSecond(seconds).atZone(zone).toLocalDate();}
    /** «24 января». The year is told only when the day is so far away that it could be misunderstood. */
    static String day(long seconds,long now,Locale locale,ZoneId zone){
        LocalDate day=date(seconds,zone);
        return DateTimeFormatter.ofPattern(Math.abs(ChronoUnit.DAYS.between(date(now,zone),day))>300?"d MMMM yyyy":"d MMMM",locale).format(day);
    }
    /** The app speaks Russian or English, whatever the language of the phone is. */
    static Locale locale(Context context){return context.getResources().getConfiguration().getLocales().get(0).getLanguage().equals("ru")?Locale.forLanguageTag("ru"):Locale.UK;}
    static String day(Context context,long seconds){return day(seconds,System.currentTimeMillis()/1000,locale(context),ZoneId.systemDefault());}
    static String time(Context context,long milliseconds){return android.text.format.DateFormat.getTimeFormat(context).format(new java.util.Date(milliseconds));}
    /** «Сегодня, 22:31» or «24 декабря, 22:31». */
    static String when(Context context,long milliseconds){
        ZoneId zone=ZoneId.systemDefault();boolean today=date(milliseconds/1000,zone).equals(date(System.currentTimeMillis()/1000,zone));
        return today?context.getString(R.string.today_at,time(context,milliseconds)):context.getString(R.string.day_at,day(context,milliseconds/1000),time(context,milliseconds));
    }
    /** The same inside a sentence about a check: «Проверено сегодня в 22:10.» */
    static String checked(Context context,long milliseconds){
        ZoneId zone=ZoneId.systemDefault();boolean today=date(milliseconds/1000,zone).equals(date(System.currentTimeMillis()/1000,zone));
        return today?context.getString(R.string.sub_checked_today,time(context,milliseconds)):context.getString(R.string.sub_checked_day,day(context,milliseconds/1000),time(context,milliseconds));
    }
}
