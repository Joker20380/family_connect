package com.familyconnect.app;

import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.util.Locale;
import org.junit.Test;
import static org.junit.Assert.*;

public class MomentsTest {
    private static final ZoneId PARIS=ZoneId.of("Europe/Paris");
    private static final Locale RUSSIAN=Locale.forLanguageTag("ru");
    private static final long NOW=at(2026,12,25,8);
    private static long at(int year,int month,int day,int hour){return ZonedDateTime.of(year,month,day,hour,0,0,0,PARIS).toEpochSecond();}

    @Test public void aDayIsToldInWords(){
        assertEquals("24 января",Moments.day(at(2027,1,24,12),NOW,RUSSIAN,PARIS));assertEquals("24 January",Moments.day(at(2027,1,24,12),NOW,Locale.UK,PARIS));
        assertEquals("1 мая",Moments.day(at(2027,5,1,0),NOW,RUSSIAN,PARIS));
    }
    @Test public void theYearIsToldOnlyWhenTheDayIsFarAway(){
        assertEquals("25 декабря 2027",Moments.day(at(2027,12,25,8),NOW,RUSSIAN,PARIS));assertEquals("25 December 2025",Moments.day(at(2025,12,25,8),NOW,Locale.UK,PARIS));
        assertEquals("21 октября",Moments.day(at(2027,10,21,8),NOW,RUSSIAN,PARIS));assertEquals("22 октября 2027",Moments.day(at(2027,10,22,8),NOW,RUSSIAN,PARIS));
    }
    @Test public void theDayIsThatOfThePlaceWhereThePhoneIs(){
        long evening=at(2026,12,31,23);assertEquals("31 декабря",Moments.day(evening,NOW,RUSSIAN,PARIS));assertEquals("1 января",Moments.day(evening,NOW,RUSSIAN,ZoneId.of("Europe/Moscow")));
    }
}
