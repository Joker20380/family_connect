"""GTK display-backed checks: geometry, state updates and asynchronous operations."""
import argparse
from concurrent.futures import Future
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from app import App,Adw,Dial,Gdk,Gtk,GLib,INNER,LOW,MAIN,TALL,WIDE,px
from gi.repository import Graphene


def pump(seconds=.08):
    context=GLib.MainContext.default();end=time.monotonic()+seconds
    while time.monotonic()<end:
        while context.pending():context.iteration(False)
        time.sleep(.001)


def settled_size(window):
    # Wayland acknowledges initial content-fit resizing asynchronously. Measure
    # invariance only after that startup negotiation, not after a fixed 80 ms.
    previous=None;stable=0;deadline=time.monotonic()+3
    while time.monotonic()<deadline:
        pump(.05)
        size=(window.get_width(),window.get_height())
        stable=stable+1 if size==previous and min(size)>0 else 0
        if stable>=4:return size
        previous=size
    raise AssertionError('Initial window geometry did not settle')


def parts(widget,kind=Gtk.Widget):
    """The parts of a page that are seen now."""
    child=widget.get_first_child()
    while child is not None:
        if child.get_mapped():
            if isinstance(child,kind):yield child
            yield from parts(child,kind)
        child=child.get_next_sibling()


def whole_text(label):
    """Every line of a label is seen, and it is not cut at its end."""
    layout=label.get_layout();width,height=layout.get_pixel_size()
    return label.get_height()>=height and not layout.is_ellipsized() and (label.get_wrap() or label.get_width()>=width)


def painted(window):
    """Waits for a whole frame after everything that was asked: then every part has its place."""
    context=GLib.MainContext.default();clock=window.get_frame_clock();done=[]
    while context.pending():context.iteration(False)
    ident=clock.connect('after-paint',lambda *_:done.append(True))
    try:
        clock.request_phase(Gdk.FrameClockPhase.AFTER_PAINT);end=time.monotonic()+5
        while not done:
            assert time.monotonic()<end,'No frame was drawn'
            context.iteration(False)
    finally:clock.disconnect(ident)


def words_apart(app,where):
    """The letters of every label lie inside the window and touch neither other letters nor the round button."""
    root=app.window.get_content();boxes=[]
    for label in parts(root,Gtk.Label):
        if not label.get_text().strip():continue
        _,box=label.get_layout().get_pixel_extents();left,top=label.get_layout_offsets()
        ok,corner=label.compute_point(root,Graphene.Point().init(left+box.x,top+box.y));assert ok
        boxes.append((label,corner.x,corner.y,corner.x+box.width,corner.y+box.height))
    for index,(label,left,top,right,bottom) in enumerate(boxes):
        assert left>=0 and right<=root.get_width()+1,f'Letters beside the window: {label.get_text()!r} {where}'
        for other,left_,top_,right_,bottom_ in boxes[:index]:
            if label.is_ancestor(app.body) and other.is_ancestor(app.body):
                assert right<=left_+1 or left>=right_-1 or bottom<=top_+1 or top>=bottom_-1,f'{label.get_text()!r} lies on {other.get_text()!r} {where}'
        for dial in parts(root,Dial):
            ok,rect=dial.compute_bounds(root);middle=rect.get_x()+rect.get_width()/2,rect.get_y()+rect.get_height()/2
            near=min(max(middle[0],left),right),min(max(middle[1],top),bottom)
            if label.is_ancestor(app.body):assert math.dist(middle,near)>=px(1.18*dial.radius)-1,f'{label.get_text()!r} lies on the wheel {where}'


def states(scale):
    """The main page and the route in every state, with a usual and with the longest message, in both languages and modes, and the main page of a lower window."""
    Adw.init();count=0
    usual=dict(active=False,failed=False,failure=None,refusal='',service_starting=False,auto_state=None,friends_registered=True,initializing=False)
    failure=dict(at=0,server='nl-amsterdam-1',protocol='tcp',code='timeout',text='-')
    app=App(smoke=True);app.present();settled_size(app.window)
    try:
        for ru in (True,False):
            for simple,high in ((False,HIGH),(True,HIGH),(False,property(lambda self:LOW))):
                App.high=high;app.ru=ru;app.driver=object();app.items=[];app.friends_owner_class=object;app.simple=simple;app.select_page('status')
                for state,network,values in (('off','wire',{}),('on','wire',dict(active=True)),('failed','wire',dict(failed=True,failure=failure)),('offline','none',{}),
                        ('busy','wifi',dict(service_starting=True,auto_state=dict(state='CONNECTING',desired_connected=True,generation=''))),
                        ('closed','wire',dict(friends_registered=False,refusal='access_rejected')),('silent','wire',dict(friends_registered=False,refusal='timeout')),
                        ('silent','wire',dict(active=None))):
                    for name,value in {**usual,**values}.items():setattr(app,name,value)
                    app.meter.kind=network
                    for text in ('',2*app.say('Выбор конкретного Амстердама доступен с AWG или TCP; MESH использует отдельный шлюз. ','Choose AWG or TCP for a specific Amsterdam server; MESH uses a separate gateway. ')):
                        app.detail_text=text
                        for page in ('status',) if simple or high is not HIGH else ('status','route'):
                            app.page=page;app.paint();painted(app.window);where=f'scale={scale} ru={ru} simple={simple} high={app.high} state={state} page={page} message={bool(text)}'
                            assert app.stand==state,f'{app.stand}: {where}'
                            assert (app.window.get_width(),app.window.get_height())==(px(WIDE),px(app.high)),f'Another size: {where}'
                            for label in parts(app.window.get_content(),Gtk.Label):assert whole_text(label),f'Clipped label: {label.get_text()!r} {where}'
                            words_apart(app,where);count+=1
                            if text:assert app.detail.get_mapped() and app.detail.get_text()==text,where
    finally:App.high=HIGH;app.active=False;app.auto_state=None;app.service_starting=False;app.close(True);pump()
    print(json.dumps({'gtk_states_passed':count,'scale':scale}),flush=True)


def regressions():
    Adw.init();app=App(smoke=True)
    class Driver:
        def profiles(self):return [('first','First'),('last','Last')]
        def active(self,ident):return ident=='last'
    try:
        import app as module
        original=module.backend;module.backend=Driver
        app.friends_owner_class=None  # Layout fixture never reads installed identity.
        try:driver,items,active=app.initialize()
        finally:module.backend=original
        assert app.driver is None and not app.items,'Worker mutated UI state'
        done=Future();done.set_result((driver,items,active))
        app.complete('initialized',done,0,None);app.present();pump()
        assert app.selected()=='last' and app.active is True
        size=settled_size(app.window);changes=app.widget_changes;renders=app.render_count
        for _ in range(20):app.paint()
        pump();assert app.widget_changes==changes and app.render_count==renders+1
        assert size==(app.window.get_width(),app.window.get_height())
        renders=app.render_count;app.set_detail('First');app.set_detail('Final');pump()
        assert app.detail.get_label()=='Final' and app.render_count==renders+1
        status=app.status.get_label();app.busy=True;app.paint();pump();assert app.status.get_label()==status;app.busy=False
        current=Future();current.set_result(True);changes=app.widget_changes
        app.complete('poll',current,app.revision,app.selected());pump();assert app.widget_changes==changes
        stale=Future();stale.set_result(False);app.revision+=1
        app.complete('poll',stale,app.revision-1,app.selected());pump();assert app.active is True
        failed=Future();failed.set_exception(RuntimeError('unavailable'))
        app.complete('poll',failed,app.revision,app.selected());pump();assert app.active is None and app.detail.get_visible()
        app.complete('poll',current,app.revision,app.selected());pump();assert app.active is True and not app.detail.get_visible()
        accepted=[];dialog=app.confirm('Test confirmation','Accept',lambda:accepted.append(True))
        # The question lies in the window itself; the page under it waits.
        assert dialog.is_ancestor(app.window) and not app.base.get_can_target() and Gtk.Window.get_toplevels().get_n_items()==1
        dialog.cancel_button.emit('clicked');pump();assert not accepted and app.confirmation is None
        started=threading.Event();release=threading.Event();action=threading.Event()
        class Slow:
            def active(self,ident):started.set();release.wait(3);return False
        app.driver=Slow();app.refresh();assert started.wait(1)
        app.submit(lambda:(action.set(),True)[1],'state');assert action.wait(1),'Foreground action waits behind poll'
        pump();release.set();pump();assert app.active is True,'Late poll replaced user action'
    finally:app.busy=False;app.close(True);pump()
    print('GTK state/poll/confirmation regressions passed',flush=True)


def layouts(scale):
    """Every page in both languages: without a message, with the longest one, on a screen without room for the whole world, on a low one, and the simple mode."""
    Adw.init();results=[];lower=dict(strip=LOW,low=480)
    for ru in (True,False):
        for case in ('usual','message','strip','low','simple'):
            App.high=property(lambda self:lower[case]) if case in lower else HIGH
            app=App(smoke=True);app.ru=ru;app.driver=object();app.items=[('demo','Family connection')];app.active=False;app.simple=case=='simple'
            if case in ('message','simple'):app.set_detail(app.t('error')+'\n'+app.t('error'))
            app.paint();app.present();pump(.15)
            try:
                size=(px(WIDE),px(lower.get(case,TALL)))
                assert not app.window.get_resizable() and settled_size(app.window)==size,f'Another size: scale={scale} case={case}'
                for page in ('status',) if case in ('simple','strip') else (*MAIN,*INNER):
                    app.select_page(page);pump(.06);where=f'scale={scale} ru={ru} case={case} page={page}'
                    assert (app.window.get_width(),app.window.get_height())==size,f'The page changed the window: {where}'
                    assert len(app.nav)==(0 if case=='simple' else 4) and all(button.get_mapped() for button in app.nav.values()),'Navigation disappeared'
                    if page=='messenger' and app.chat_pane is not None:
                        assert app.chat_pane.get_mapped() and app.chat_pane.get_width()==size[0]
                        continue
                    for name,widgets in app.pages.items():
                        if name!=page:assert all(not w.get_visible() for w in widgets),'Inactive section is visible'
                    assert app.scroll.get_hadjustment().get_upper()<=app.scroll.get_width()+1,f'Horizontal clipping: {where}'
                    placed=[]
                    for widget in parts(app.body,Gtk.Button):
                        ok,rect=widget.compute_bounds(app.body);assert ok
                        left,top,right,bottom=rect.get_x(),rect.get_y(),rect.get_x()+rect.get_width(),rect.get_y()+rect.get_height()
                        assert left>=0 and right<=app.body.get_width()+1,f'Horizontal clipping: {where}'
                        assert bottom-top>=px(48)-1,f'Too low to press: {bottom-top} {where}'
                        minimum,natural,_,_=widget.measure(Gtk.Orientation.HORIZONTAL,-1)
                        wide=right-left+widget.get_margin_start()+widget.get_margin_end()
                        assert wide>=minimum-1,f'Clipped button: actual={wide} minimum={minimum} {where}'
                        for other in placed:assert right<=other[0]+1 or left>=other[2]-1 or bottom<=other[1]+1 or top>=other[3]-1,f'Buttons lie on each other: {where}'
                        placed.append((left,top,right,bottom))
                    for label in parts(app.window.get_content(),Gtk.Label):
                        assert whole_text(label),f'Clipped label: {label.get_text()!r} {where}'
                    words_apart(app,where)
                    if case=='message' and page!='invite':assert app.detail.get_mapped() and app.detail.get_text()==app.detail_text,f'The message is not seen: {where}'
                if case!='simple':
                    app.select_page('about');pump();app.update_button.grab_focus();pump()
                    assert app.update_button.has_focus(),'Keyboard focus lost'
                results.append(dict(scale=scale,ru=ru,case=case))
            finally:app.close(True);pump()
    print(json.dumps({'gtk_layout_cases_passed':len(results),'scale':scale}),flush=True)


HIGH=App.high


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--scale',type=float);args=parser.parse_args()
    if args.scale:layouts(args.scale);states(args.scale)
    else:
        regressions()
        for scale in (1,1.5,2,2.5):
            env=dict(os.environ,GDK_SCALE=str(1 if scale<2 else 2),GDK_DPI_SCALE=str(scale/(1 if scale<2 else 2)))
            subprocess.run([sys.executable,__file__,'--scale',str(scale)],env=env,check=True,timeout=35)
        print('GTK: 40 layout cases passed',flush=True)
