package com.familyconnect.app;

import android.animation.TimeAnimator;
import android.animation.ValueAnimator;
import android.app.Activity;
import android.content.Context;
import android.content.res.ColorStateList;
import android.content.res.Configuration;
import android.graphics.*;
import android.graphics.drawable.*;
import android.view.*;
import android.widget.*;

/** The common look of all screens: colours, letters, thin frames, the top and the bottom of a screen, and the round button. */
final class TerminalUi {
    static final int BACKGROUND=0xff071211,SURFACE=0xff102321,FRAME=0xff416861,LINE=0xff2b4944;
    static final int TEXT=0xffe2eee8,MUTED=0xffa4bab2,MINT=0xffa8dfce,AMBER=0xffdbb674,CORAL=0xffe78c80;
    /** The load of a server, and the same when there is little left of it. */
    static final int LOAD=0xff59d69d,HOT=0xffffa34d;
    /** What is chosen in a list, the main button of a window, and what cannot be pressed or is not lit. */
    static final int CHOSEN=0xff183b33,FILL=0xff102e24,FAINT=0xff66867a,UNLIT=0xff355751;
    static final int SWITCH_ON=MINT,SWITCH_OFF=AMBER;
    private static final int PRESS=0x44a8dfce;
    static final float STROKE_FINE=.5f,STROKE_DETAIL=.65f,STROKE_FRAME=1f;
    /** From this font size of the phone on, texts stand below each other instead of side by side. */
    static final float LARGE=1.5f;
    private static Typeface dots,solid;

    static float stroke(Context context,float width){return Math.max(.5f,width*context.getResources().getDisplayMetrics().density);}
    static int dp(Context context,float value){return Math.round(value*context.getResources().getDisplayMetrics().density);}
    static boolean large(Context context){return context.getResources().getConfiguration().fontScale>=LARGE;}
    static boolean aside(Context context){return context.getResources().getConfiguration().orientation==Configuration.ORIENTATION_LANDSCAPE;}

    static String version(Context context) {
        try { return context.getPackageManager().getPackageInfo(context.getPackageName(),0).versionName; }
        catch (android.content.pm.PackageManager.NameNotFoundException impossible) { return ""; }
    }
    /** Colour of a state. A sign and words always say the same: the colour alone never does. */
    static int ink(RouteSign sign){
        switch(sign){case CONNECTED:return MINT;case FAILED:case UNFINISHED:return CORAL;case OFFLINE:return MUTED;default:return AMBER;}
    }

    /* ---------- letters ---------- */

    /** Dotted letters: the name of a screen and the state of the VPN. */
    static Typeface dots(Context context){if(dots==null)dots=context.getResources().getFont(R.font.fc_matrix);return dots;}
    /** The same letters without gaps between the dots, for small sizes: the name of the app and the words in the round button. */
    static Typeface solid(Context context){if(solid==null)solid=context.getResources().getFont(R.font.fc_matrix_solid);return solid;}
    /** Pixels of a text. Small letters follow the font size of the phone in full. A title grows by the same step only, so that it does not push the rest off the screen. */
    static float size(Context context,float size){
        float scale=context.getResources().getConfiguration().fontScale;
        return (Math.min(size,14)*scale+Math.max(0,size-14))*context.getResources().getDisplayMetrics().density;
    }
    static void textStyle(TextView view,float size,int color) {
        view.setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX,size(view.getContext(),size));view.setTextColor(color);
        view.setTypeface(Typeface.create("sans-serif",Typeface.NORMAL));view.setIncludeFontPadding(true);
    }
    /** A text without spare space around it. */
    static TextView text(Context context,float size,int color){
        TextView text=new TextView(context);textStyle(text,size,color);text.setIncludeFontPadding(false);return text;
    }
    static TextView dotted(Context context,float size,int color){
        TextView text=new FitText(context);textStyle(text,size,color);text.setTypeface(dots(context));text.setAllCaps(true);text.setIncludeFontPadding(false);return text;
    }
    /** The name of a row or a window: large, and still never torn apart in the middle of a word. */
    static TextView whole(Context context,CharSequence words,float size,int color){
        FitText text=new FitText(context);text.least=.6f;textStyle(text,size,color);text.setIncludeFontPadding(false);text.setText(words);
        // Android goes to a new line after a hyphen only when it may hyphenate, and earlier versions cannot be relied on in this.
        if(android.os.Build.VERSION.SDK_INT>=28&&words.toString().indexOf('-')>=0){text.gaps="\\s+|(?<=-)";text.setHyphenationFrequency(android.text.Layout.HYPHENATION_FREQUENCY_NORMAL);}
        return text;
    }
    /** Its letters get smaller when the longest word is wider than the place: words are never cut in the middle. */
    static final class FitText extends TextView {
        private float wanted,longest;private String gaps="\\s+";
        /** The smallest part of the size that can still be read. A word that needs less, as the technical name of an application, keeps the whole size and is torn apart. */
        private float least;
        FitText(Context context){super(context);}
        private float widest(String[] parts,float size){
            android.text.TextPaint paint=new android.text.TextPaint(getPaint());paint.setTextSize(size);float widest=0;
            for(String part:parts)widest=Math.max(widest,paint.measureText(part));
            return widest;
        }
        @Override protected void onMeasure(int width,int height){
            if(wanted==0||Math.abs(getTextSize()-wanted)>.01f&&getTextSize()!=longest)wanted=getTextSize();
            float room=MeasureSpec.getSize(width)-getPaddingLeft()-getPaddingRight(),size=wanted;
            if(MeasureSpec.getMode(width)!=MeasureSpec.UNSPECIFIED&&room>0){
                CharSequence shown=getTransformationMethod()==null?getText():getTransformationMethod().getTransformation(getText(),this);
                String[] parts=getMaxLines()==1?new String[]{shown.toString()}:shown.toString().split(gaps);float widest=widest(parts,wanted);
                // The width does not follow the size exactly, so the result is measured again.
                if(widest>room)for(size=(float)Math.floor(wanted*room/widest);size>1&&widest(parts,size)>room;)size--;
                if(size<wanted*least)size=wanted;
            }
            if(size!=getTextSize()){longest=size;setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX,size);}
            super.onMeasure(width,height);
        }
    }

    /* ---------- the screen ---------- */

    /** The page of a screen, one thing below another. */
    static LinearLayout dashboard(Activity activity) {
        LinearLayout page=new LinearLayout(activity);page.setOrientation(LinearLayout.VERTICAL);show(activity,page);return page;
    }
    static ScreenLayout show(Activity activity,View page){
        activity.getWindow().setStatusBarColor(BACKGROUND);activity.getWindow().setNavigationBarColor(BACKGROUND);
        activity.getWindow().getDecorView().setSystemUiVisibility(0);
        ScreenLayout root=new ScreenLayout(activity,page);install(activity,root);return root;
    }
    static void install(Activity activity,View root){
        int left=root.getPaddingLeft(),top=root.getPaddingTop(),right=root.getPaddingRight(),bottom=root.getPaddingBottom();
        if(android.os.Build.VERSION.SDK_INT>=35)root.setOnApplyWindowInsetsListener((view,insets)->{
            Insets bars=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout()|WindowInsets.Type.ime());
            View navigation=root.findViewWithTag("exit_navigation");if(navigation!=null&&(activity instanceof ChatActivity||activity instanceof AppVpnActivity))navigation.setVisibility(insets.isVisible(WindowInsets.Type.ime())?View.GONE:View.VISIBLE);
            root.setPadding(left+bars.left,top+bars.top,right+bars.right,bottom+bars.bottom);return insets;
        });
        activity.setContentView(root);root.requestApplyInsets();enter(root);
    }
    /** Neither the phone nor the settings of the app ask for a still screen. */
    static boolean moves(Context context){return ValueAnimator.areAnimatorsEnabled()&&context.getSharedPreferences(FriendsActivity.class.getName(),Context.MODE_PRIVATE).getBoolean("motion",true);}
    static void enter(View view) {
        if(!moves(view.getContext()))return;
        view.setAlpha(.72f);view.setTranslationY(dp(view.getContext(),3));
        view.animate().alpha(1).translationY(0).setDuration(140).start();
        view.addOnAttachStateChangeListener(new View.OnAttachStateChangeListener(){
            public void onViewAttachedToWindow(View target){}
            public void onViewDetachedFromWindow(View target){target.animate().cancel();target.setAlpha(1);target.setTranslationY(0);}
        });
    }

    /** A page and the four sections of the app: below it or, on a phone that lies on its side, at its left. */
    static final class ScreenLayout extends ViewGroup {
        private final View page;private final boolean aside;
        private View menu;
        ScreenLayout(Context context,View page){
            super(context);this.page=page;aside=aside(context);setBackgroundColor(BACKGROUND);
            setPadding(dp(context,12),dp(context,8),dp(context,12),dp(context,4));addView(page);
        }
        void menu(View view){if(menu!=null)removeView(menu);menu=view;addView(menu);}
        @Override protected void onMeasure(int widthSpec,int heightSpec){
            int width=Math.max(0,MeasureSpec.getSize(widthSpec)-getPaddingLeft()-getPaddingRight()),height=Math.max(0,MeasureSpec.getSize(heightSpec)-getPaddingTop()-getPaddingBottom());
            if(menu!=null&&menu.getVisibility()!=GONE){
                if(aside){exact(menu,dp(getContext(),76),height);width=Math.max(0,width-dp(getContext(),88));}
                else{menu.measure(MeasureSpec.makeMeasureSpec(width,MeasureSpec.EXACTLY),MeasureSpec.makeMeasureSpec(height,MeasureSpec.AT_MOST));height-=menu.getMeasuredHeight();}
            }
            exact(page,width,height);setMeasuredDimension(MeasureSpec.getSize(widthSpec),MeasureSpec.getSize(heightSpec));
        }
        @Override protected void onLayout(boolean changed,int left,int top,int right,int bottom){
            int x=getPaddingLeft(),y=getPaddingTop();
            if(menu!=null&&menu.getVisibility()!=GONE){
                int at=aside?y:y+page.getMeasuredHeight();menu.layout(x,at,x+menu.getMeasuredWidth(),at+menu.getMeasuredHeight());
                if(aside)x+=dp(getContext(),88);
            }
            page.layout(x,y,x+page.getMeasuredWidth(),y+page.getMeasuredHeight());
            // A low window keeps its place for the content: with a keyboard, on a side of a phone or in very large letters the fixed top goes away.
            View header=page instanceof LinearLayout&&((LinearLayout)page).getChildCount()>1?((LinearLayout)page).getChildAt(0):null;
            if(header==null||!"screen_header".equals(header.getTag()))return;
            int room=bottom-top-getPaddingTop()-getPaddingBottom(),shown=room<dp(getContext(),420)||getResources().getConfiguration().fontScale>=1.3f&&room<dp(getContext(),560)?GONE:VISIBLE;
            if(header.getVisibility()!=shown)post(()->header.setVisibility(shown));
        }
    }
    static void exact(View view,int width,int height){view.measure(View.MeasureSpec.makeMeasureSpec(Math.max(0,width),View.MeasureSpec.EXACTLY),View.MeasureSpec.makeMeasureSpec(Math.max(0,height),View.MeasureSpec.EXACTLY));}

    /* ---------- the top of a screen ---------- */

    private static LinearLayout top(Context context){
        LinearLayout header=new LinearLayout(context);header.setGravity(Gravity.CENTER_VERTICAL);header.setMinimumHeight(dp(context,52));
        header.setPadding(dp(context,9),0,dp(context,12),0);header.setBackground(frame(context,BACKGROUND,FRAME));header.setTag("screen_header");return header;
    }
    /** Three amber marks. */
    static View marks(Context context,int width,int height,float mark){
        View marks=new View(context){
            private final Paint paint=new Paint();
            @Override protected void onDraw(Canvas canvas){paint.setColor(AMBER);float d=getResources().getDisplayMetrics().density;for(float y=0;y<getHeight();y+=mark*1.7f*d)canvas.drawRect(0,y,getWidth(),y+mark*d,paint);}
        };
        marks.setLayoutParams(new LinearLayout.LayoutParams(dp(context,width),dp(context,height)));return marks;
    }
    static void brand(LinearLayout header,int logo,int size){
        Context context=header.getContext();ImageView mark=new ImageView(context);mark.setImageResource(R.drawable.ic_brand);
        LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(dp(context,logo),dp(context,logo));place.leftMargin=place.rightMargin=dp(context,10);header.addView(mark,place);
        TextView name=new TextView(context);name.setText("Tact VPN");name.setTypeface(solid(context));name.setTextColor(TEXT);name.setIncludeFontPadding(false);name.setSingleLine(true);
        name.setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX,dp(context,size));header.addView(name);
    }
    /** The top of a screen with the logo and the name of the app. */
    static void dashboardHeader(LinearLayout page) {
        Context context=page.getContext();LinearLayout header=top(context);header.addView(marks(context,4,18,4));brand(header,28,18);page.addView(header,new LinearLayout.LayoutParams(-1,-2));
    }
    /** The top of a screen with its name in dotted letters. */
    static LinearLayout titleHeader(LinearLayout page,int title){
        Context context=page.getContext();LinearLayout header=top(context);header.addView(marks(context,4,18,4));
        TextView name=dotted(context,22,TEXT);name.setMaxLines(1);name.setText(title);if(android.os.Build.VERSION.SDK_INT>=28)name.setAccessibilityHeading(true);
        LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(0,-2,1);place.leftMargin=dp(context,10);header.addView(name,place);
        page.addView(header,new LinearLayout.LayoutParams(-1,-2));return header;
    }

    /* ---------- the bottom of a screen ---------- */

    /** The four sections of the app, a frame for each. The letters are of one size and always fit. */
    private static final class Sections extends LinearLayout {
        private final Paint paint=new Paint();private final int selected;
        Sections(Context context,int selected,Runnable... actions){
            super(context);this.selected=selected;setTag("exit_navigation");setWillNotDraw(false);setOrientation(aside(context)?VERTICAL:HORIZONTAL);setBackgroundColor(BACKGROUND);
            int[] names={R.string.dashboard_status,R.string.dashboard_chats,R.string.dashboard_route_short,R.string.dashboard_settings_short};
            int[] icons={R.drawable.ic_menu_home,R.drawable.ic_menu_chats,R.drawable.ic_menu_route,R.drawable.ic_menu_settings};
            for(int index=0;index<4;index++){
                Button button=new Button(context);textStyle(button,10.5f,index==selected?AMBER:MUTED);button.setText(names[index]);button.setSelected(index==selected);button.setAllCaps(false);
                button.setMaxLines(1);button.setMinWidth(0);button.setMinimumWidth(0);button.setMinHeight(0);button.setMinimumHeight(dp(context,56));button.setIncludeFontPadding(false);button.setStateListAnimator(null);
                Drawable icon=context.getDrawable(icons[index]);icon.setTint(index==selected?AMBER:MINT);button.setCompoundDrawablesWithIntrinsicBounds(null,icon,null,null);button.setCompoundDrawablePadding(dp(context,4));
                button.setBackground(ripple(index==selected?new ColorDrawable(SURFACE):null));button.setPadding(dp(context,2),dp(context,9),dp(context,2),dp(context,6));
                Runnable action=actions[index];button.setOnClickListener(view->action.run());
                addView(button,getOrientation()==VERTICAL?new LayoutParams(-1,0,1):new LayoutParams(0,-2,1));
            }
        }
        @Override protected void onMeasure(int width,int height){
            Context context=getContext();float d=getResources().getDisplayMetrics().density,wanted=Math.min(15.5f*d,size(context,10.5f)),widest=1;
            android.text.TextPaint letters=new android.text.TextPaint(((Button)getChildAt(0)).getPaint());letters.setTextSize(wanted);
            for(int index=0;index<4;index++)widest=Math.max(widest,letters.measureText(((Button)getChildAt(index)).getText().toString()));
            float room=(getOrientation()==VERTICAL?1:.25f)*MeasureSpec.getSize(width)-6*d,size=widest>room?wanted*room/widest:wanted;
            for(int index=0;index<4;index++){Button button=(Button)getChildAt(index);if(Math.abs(button.getTextSize()-size)>.01f)button.setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX,size);}
            super.onMeasure(width,height);
            // In a high cell the sign and the word stay together in its middle.
            if(getOrientation()==VERTICAL)for(int index=0;index<4;index++){
                Button button=(Button)getChildAt(index);int words=button.getLineHeight()+button.getCompoundDrawablePadding()+button.getCompoundDrawables()[1].getIntrinsicHeight(),free=Math.max(0,(button.getMeasuredHeight()-words)/2);
                if(button.getPaddingTop()!=free){button.setPadding(button.getPaddingLeft(),free,button.getPaddingRight(),free);exact(button,button.getMeasuredWidth(),button.getMeasuredHeight());}
            }
        }
        @Override protected void dispatchDraw(Canvas canvas){
            super.dispatchDraw(canvas);float d=stroke(getContext(),STROKE_FRAME);paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(d);
            for(int turn=0;turn<2;turn++)for(int index=0;index<4;index++){
                if((index==selected)!=(turn==1))continue;
                View cell=getChildAt(index);boolean first=index==0,column=getOrientation()==VERTICAL;paint.setColor(turn==1?AMBER:FRAME);
                canvas.drawRect(cell.getLeft()-(first||column?0:d)+d/2,cell.getTop()-(first||!column?0:d)+d/2,cell.getRight()-d/2,cell.getBottom()-d/2,paint);
            }
        }
    }
    static void tabs(View page,Activity activity,int selected){
        ((ScreenLayout)page.getParent()).menu(new Sections(activity,selected,()->goTab(activity,0),()->goTab(activity,1),()->goTab(activity,2),()->goTab(activity,3)));
    }
    static void goTab(Activity activity,int tab) {
        if(activity instanceof FriendsActivity){((FriendsActivity)activity).navigate(tab);return;}
        if(tab==1&&activity instanceof ChatActivity)return;
        android.content.Intent intent=new android.content.Intent(activity,tab==1?ChatActivity.class:FriendsActivity.class);
        intent.addFlags(android.content.Intent.FLAG_ACTIVITY_REORDER_TO_FRONT|android.content.Intent.FLAG_ACTIVITY_SINGLE_TOP);intent.putExtra("tab",tab);activity.startActivity(intent);
        // A page of the settings is left for good; only the chats go on behind the other screens.
        if(!(activity instanceof ChatActivity))activity.finish();
    }

    /* ---------- parts of a page ---------- */

    static LinearLayout screen(Activity activity, String subtitle) {
        LinearLayout root=dashboard(activity);dashboardHeader(root);
        ScrollView scroll=new ScrollView(activity);scroll.setFillViewport(true);
        LinearLayout column=new LinearLayout(activity);column.setOrientation(LinearLayout.VERTICAL);
        int p=dp(activity,4);column.setPadding(p,dp(activity,10),p,dp(activity,12));scroll.addView(column,new ScrollView.LayoutParams(-1,-2));
        root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        TextView title=label(column,subtitle,14,MINT);title.setGravity(Gravity.START);
        // The managed technical launcher has no Friends activity in its manifest.
        if(activity.getPackageName().endsWith(".friends"))tabs(root,activity,activity instanceof ChatActivity?1:3);
        return column;
    }
    static LinearLayout section(LinearLayout parent, String title) {
        Context context = parent.getContext();
        LinearLayout panel = new LinearLayout(context); panel.setOrientation(LinearLayout.VERTICAL);
        panel.setPadding(dp(context, 14), dp(context, 10), dp(context, 14), dp(context, 14));
        panel.setBackground(frame(context, SURFACE, FRAME));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, -2); params.bottomMargin = dp(context, 8);
        parent.addView(panel, params);
        if (title != null) label(panel, title, 12, AMBER);
        return panel;
    }
    static TextView compactLabel(LinearLayout root,String value,float size,int color) {
        TextView text=text(root.getContext(),size,color);text.setText(value);text.setPadding(0,dp(root.getContext(),5),0,dp(root.getContext(),5));
        root.addView(text,new LinearLayout.LayoutParams(-1,-2));return text;
    }
    static TextView label(LinearLayout parent, String text, float size, int color) {
        TextView view = new TextView(parent.getContext()); textStyle(view, size, color);
        view.setText(text); view.setGravity(Gravity.START); view.setLineSpacing(dp(view.getContext(), 3), 1);
        view.setPadding(0, dp(view.getContext(), 7), 0, dp(view.getContext(), 7));
        parent.addView(view, new LinearLayout.LayoutParams(-1, -2)); return view;
    }
    /** A thin outline: its colour says what the button is for. */
    static void outline(Button button,int ink,int fill){
        Context context=button.getContext();textStyle(button,14,ink);button.setAllCaps(false);button.setLetterSpacing(.02f);button.setStateListAnimator(null);
        button.setTextColor(new ColorStateList(new int[][]{new int[]{-android.R.attr.state_enabled},new int[]{}},new int[]{FAINT,ink}));
        StateListDrawable frames=new StateListDrawable();frames.addState(new int[]{-android.R.attr.state_enabled},frame(context,Color.TRANSPARENT,LINE));frames.addState(new int[]{},frame(context,fill,ink==TEXT?FRAME:ink));
        button.setBackground(ripple(frames));button.setMinHeight(dp(context,48));button.setMinimumHeight(dp(context,48));button.setPadding(dp(context,12),dp(context,8),dp(context,12),dp(context,8));
    }
    static void actionStyle(Button button) { outline(button,TEXT,Color.TRANSPARENT); }
    static Button button(LinearLayout parent, int resource, Runnable action) {
        Button button = new Button(parent.getContext()); button.setText(resource); actionStyle(button);
        button.setOnClickListener(v -> action.run());
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, -2); params.topMargin = dp(parent.getContext(), 10);
        parent.addView(button, params); return button;
    }
    static Drawable ripple(Drawable content){return new RippleDrawable(ColorStateList.valueOf(PRESS),content,new ColorDrawable(Color.WHITE));}

    static void picker(Spinner spinner, String[] items) {
        Context context = spinner.getContext();
        spinner.setAdapter(new ArrayAdapter<String>(context, android.R.layout.simple_spinner_dropdown_item, items) {
            private View style(View view) {
                TextView text = (TextView) view; textStyle(text, 15, TEXT);
                text.setSingleLine(false); text.setMaxLines(3); text.setBackgroundColor(Color.TRANSPARENT);
                text.setMinHeight(dp(context, 52)); text.setGravity(Gravity.CENTER_VERTICAL);
                text.setPadding(dp(context, 12), dp(context, 10), dp(context, 12), dp(context, 10));
                return text;
            }
            @Override public View getView(int position, View view, ViewGroup parent) {
                TextView selected = (TextView) style(super.getView(position, view, parent));
                selected.append("  ▾"); return selected;
            }
            @Override public View getDropDownView(int position, View view, ViewGroup parent) { return style(super.getDropDownView(position, view, parent)); }
        });
        spinner.setBackground(frame(context, SURFACE, FRAME));
        spinner.setPopupBackgroundDrawable(frame(context, SURFACE, FRAME));
    }

    /** A scale of thin marks. */
    static void ticks(Canvas canvas,Paint paint,float width,float height,int count,int lit,int ink){
        float step=width/count;paint.setStyle(Paint.Style.FILL);
        for(int index=0;index<count;index++){paint.setColor(index<lit?ink:UNLIT);float x=Math.round(index*step);canvas.drawRect(x,0,x+Math.max(1,Math.round(step*.25f)),height,paint);}
    }
    static Drawable frame(Context context, int fill, int stroke) { return new TerminalFrame(context,fill,stroke); }
    static Drawable backdrop(Context context){return new ColorDrawable(BACKGROUND);}

    private static final class TerminalFrame extends Drawable {
        private final Paint paint=new Paint();
        private final float line;private final int fill,stroke;
        TerminalFrame(Context context,int fill,int stroke){line=stroke(context,STROKE_FRAME);this.fill=fill;this.stroke=stroke;}
        @Override public void draw(Canvas canvas){
            Rect bounds=getBounds();paint.setStyle(Paint.Style.FILL);paint.setColor(fill);if(Color.alpha(fill)>0)canvas.drawRect(bounds,paint);
            paint.setStyle(Paint.Style.STROKE);paint.setColor(stroke);paint.setStrokeWidth(line);canvas.drawRect(bounds.left+line/2,bounds.top+line/2,bounds.right-line/2,bounds.bottom-line/2,paint);
        }
        @Override public void setAlpha(int alpha){}
        @Override public void setColorFilter(ColorFilter filter){}
        @Override public int getOpacity(){return PixelFormat.TRANSLUCENT;}
    }

    /* ---------- the round button ---------- */

    /** Turns the VPN on and off. Its marks move only after a tap and stop by themselves; at rest nothing is drawn again. */
    static final class Dial extends View {
        /** Seconds in which the colours of a new state come. */
        private static final float FADE=.6f;
        private final WheelArt art;private final WheelMotion clock=new WheelMotion();private final TimeAnimator timer=new TimeAnimator();
        private final boolean simple;
        private boolean motion=true;
        private String state="off",first="",second="";private HomeState look=HomeState.OFF;
        /** What is drawn now and what it was when the state has changed. */
        private int ink,oldInk;private float[] light=new float[WheelArt.LIGHTS],oldLight=light;private float changed=FADE,radius;
        private int lit;private boolean hot;
        Dial(Context context){this(context,false);}
        /** simple: the wheel of the simple mode; its word is larger, because it is alone. */
        Dial(Context context,boolean simple){
            super(context);this.simple=simple;art=new WheelArt(simple,solid(context));setClickable(true);setFocusable(true);
            setDefaultFocusHighlightEnabled(false);
            timer.setTimeListener((animator,total,step)->{clock.advance(step/1000f);changed=Math.min(FADE,changed+step/1000f);blend();if(!clock.moving()&&changed>=FADE)timer.cancel();});
            describe();blend();
        }
        /** The radius of the ring of sections in dp. Without it the wheel fills its place. */
        void radius(float dp){if(radius!=dp){radius=dp;invalidate();}}
        /** The load of the server lies on the sections: the whole circle is 100 %. */
        void load(ServerLoadPresentation load){
            int filled=load.filled(Wheel.SECTIONS);if(lit==filled&&hot==load.warning())return;
            lit=filled;hot=load.warning();invalidate();
        }
        int lit(){return lit;}
        @Override public CharSequence getAccessibilityClassName(){return Button.class.getName();}
        private void describe(){
            java.util.Locale locale=getResources().getConfiguration().getLocales().get(0);
            first=(simple?getContext().getString(look.easyAct):getContext().getString(look.word)).toUpperCase(locale);
            // The words «get access» take two lines in both modes.
            second=(simple?look==HomeState.CLOSED?getContext().getString(R.string.wheel_access):"":getContext().getString(look.act)).toUpperCase(locale);
            // Without access the button does not connect, and TalkBack says so.
            setContentDescription(look==HomeState.CLOSED?getContext().getString(R.string.friends_activate):getContext().getString(Ui60Presentation.action(state)));
            if(android.os.Build.VERSION.SDK_INT>=30)setStateDescription(getContext().getString(simple?look.easyTitle:look.title));
        }
        void setMotion(boolean enabled){motion=enabled;if(!motion)settle();}
        void update(String state,String health){show(state,HomeState.of(state,health,false,true,true,false));}
        void show(String state,HomeState next){
            if(this.state.equals(state)&&look==next)return;
            oldInk=ink;oldLight=light;changed=0;this.state=state;look=next;describe();run();
        }
        /** Something has been chosen that starts a connection or changes the next one: three rounds. */
        void wind(){clock.start();run();}
        private void run(){
            if(!motion||!isAttachedToWindow()||getWindowVisibility()!=VISIBLE||!isShown()||!ValueAnimator.areAnimatorsEnabled())settle();
            else if(!timer.isStarted())timer.start();
        }
        /** Everything stands where it was going. */
        private void settle(){timer.cancel();clock.end();changed=FADE;blend();}
        private void blend(){
            float part=changed/FADE;float[] to=WheelArt.lights(look),now=new float[to.length];
            for(int index=0;index<now.length;index++)now[index]=oldLight[index]+(to[index]-oldLight[index])*part;
            light=now;ink=mix(oldInk,ink(look.route),part);invalidate();
        }
        private static int mix(int from,int to,float part){
            if(part>=1)return to;
            return Color.rgb(Math.round(Color.red(from)+(Color.red(to)-Color.red(from))*part),Math.round(Color.green(from)+(Color.green(to)-Color.green(from))*part),Math.round(Color.blue(from)+(Color.blue(to)-Color.blue(from))*part));
        }
        boolean moving(){return timer.isStarted();}
        @Override protected void onDetachedFromWindow(){settle();super.onDetachedFromWindow();}
        @Override protected void onWindowVisibilityChanged(int visibility){super.onWindowVisibilityChanged(visibility);if(visibility!=VISIBLE)settle();}
        @Override protected void onVisibilityChanged(View view,int visibility){super.onVisibilityChanged(view,visibility);if(timer.isStarted()&&!isShown())settle();}
        @Override protected void drawableStateChanged(){super.drawableStateChanged();invalidate();}
        @android.annotation.SuppressLint("ClickableViewAccessibility") // View dispatches native click/accessibility actions.
        @Override public boolean onTouchEvent(MotionEvent event){
            if(event.getActionMasked()==MotionEvent.ACTION_DOWN&&Math.hypot(event.getX()-getWidth()/2f,event.getY()-getHeight()/2f)>Math.min(getWidth(),getHeight())*.47f)return false;
            return super.onTouchEvent(event);
        }
        /** A tap that starts something gives three rounds; one that ends the connection lets the round finish. */
        @Override public boolean performClick(){if(look.ends())clock.finish();else clock.start();run();return super.performClick();}
        @Override protected void onDraw(Canvas canvas){
            float d=getResources().getDisplayMetrics().density;art.size(radius>0?radius:Wheel.fitting(Math.min(getWidth(),getHeight())/d),large(getContext()));
            canvas.save();canvas.translate(getWidth()/2f,getHeight()/2f);canvas.scale(d,d);
            art.draw(canvas,clock,ink,light,look.open()&&look!=HomeState.OFFLINE?lit:0,hot?HOT:LOAD,isPressed()||isFocused());
            art.words(canvas,look.sign,first,second,look==HomeState.CLOSED,ink);canvas.restore();
        }
    }
}
