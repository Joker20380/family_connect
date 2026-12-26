import sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from friends_ui import FriendsWindow
from gi.repository import Gtk,Adw,GLib
Adw.init()
class Owner:
 connected=[]
 def connect(self,country,driver,*,transport="tcp"):self.connected.append((country,driver,transport));return {'profile':'fctcp12345678','country':country,'transport':'tcp','sequence':2}
 def register(self,token=''):return {'device':'a'*32,'status':'active'}
 def referral(self):return {'url':'https://185.251.89.19:8443/invite/#'+'a'*64,'remaining':499}
 def configuration(self,country):
  class Configuration:sequence=2
  result=Configuration();result.country=country;return result
owner=Owner();driver=object();closed=[]
w=FriendsWindow(None,owner,driver=driver,on_close=lambda:closed.append(True));w.present()
def pump(until):
 end=time.monotonic()+5
 while not until() and time.monotonic()<end:
  while GLib.MainContext.default().iteration(False):pass
  time.sleep(.01)
 assert until()
w.activate.emit('clicked');pump(lambda:not w.busy);assert not w.code.get_mapped() and 'Доступ готов' in w.status.get_text()
w.share.emit('clicked');pump(lambda:not w.busy);assert w.copy.get_sensitive() and 'скачать' in w.status.get_text()
assert w.qr.get_sensitive()
w.qr.emit('clicked');pump(lambda:w.qr_window is not None)
qr=w.qr_window
end=time.monotonic()+.3
while time.monotonic()<end:
 while GLib.MainContext.default().iteration(False):pass
 time.sleep(.01)
from gi.repository import Gsk
paintable=Gtk.WidgetPaintable.new(qr);snapshot=Gtk.Snapshot()
paintable.snapshot(snapshot,qr.get_width(),qr.get_height());node=snapshot.to_node()
if node is not None and len(sys.argv)>1:
 renderer=Gsk.Renderer.new_for_surface(w.window.get_surface())
 try:renderer.render_texture(node,None).save_to_png(sys.argv[1]+'.qr.png')
 finally:renderer.unrealize()
assert qr.is_ancestor(w.content)
qr.get_last_child().emit('clicked');assert w.qr_window is None
w.prepare.emit('clicked');pump(lambda:not w.busy);assert 'сохранены' in w.status.get_text()
assert all('осси' not in w.region.get_model().get_string(index) for index in range(w.region.get_model().get_n_items()))
w.connect_button.emit('clicked');pump(lambda:not w.busy)
assert owner.connected==[('nl',driver,'tcp')] and 'проверен' in w.status.get_text()
w.transport.set_selected(1);w.connect_button.emit('clicked');pump(lambda:not w.busy)
assert owner.connected[-1]==('nl',driver,'awg')
# Busy close is rejected and duplicate network actions remain disabled.
w.busy=True;w.sensitivity();assert w.close() is True and not w.connect_button.get_sensitive()
w.busy=False;w.close_pending=False;w.back.set_label('Назад');w.sensitivity()
assert w.window.get_width()>=340
end=time.monotonic()+.5
while time.monotonic()<end:
 while GLib.MainContext.default().iteration(False):pass
 time.sleep(.01)
from gi.repository import Gsk
paintable=Gtk.WidgetPaintable.new(w.window.get_content())
snapshot=Gtk.Snapshot();paintable.snapshot(snapshot,w.window.get_width(),w.window.get_height())
node=snapshot.to_node()
if node is not None:
 renderer=Gsk.Renderer.new_for_surface(w.window.get_surface())
 try:renderer.render_texture(node,None).save_to_png(sys.argv[1]) if len(sys.argv)>1 else None
 finally:renderer.unrealize()
# Visible navigation remains reachable even when the content scrolls.
assert w.back.get_mapped() and w.back.get_sensitive()
w.back.emit('clicked');assert closed==[True] and w.closed
w.close();assert closed==[True]
# Escape returns to the parent; a close during work waits for completion.
from gi.repository import Gdk
import concurrent.futures
for ru in (True,False):
 done=[];dialog=FriendsWindow(None,owner,ru,on_close=lambda:done.append(True))
 dialog.present();dialog.busy=True;dialog.sensitivity()
 assert dialog.key_pressed(None,Gdk.KEY_Escape,0,0)
 assert dialog.close_pending and not dialog.closed
 future=concurrent.futures.Future();future.set_result(owner.referral())
 dialog.complete(future,'referral');assert dialog.closed and done==[True]
print('GTK invitation activation/referral/configuration/TCP and busy-close checks passed; no HTTP or VPN mutations.')

# Parent integration: startup recovery precedes profile discovery, and the page with the
# invitation leaves the profile alone; no installed identity or privileged helper is used.
import app as frontend
from layout_check import pump as settle
from provisioning.friends import FriendsError
import threading
calls=[];answers=[];gate=threading.Event();gate.set()
class Driver:
 def profiles(self):calls.append('profiles');return [('active','Active'),('inactive','Inactive')]
 def active(self,ident):return ident=='active'
class ParentOwner:
 def __init__(self,*args):pass
 def recover(self,driver):calls.append('recover')
 def register(self,token=''):calls.append('register');return {'status':'active'}
 def referral(self):
  calls.append('referral');assert gate.wait(5)
  answer=answers.pop(0) if answers else Owner().referral()
  if isinstance(answer,Exception):raise answer
  return answer
parent=frontend.App(smoke=True);parent.friends_owner_class=ParentOwner
original=frontend.backend;frontend.backend=Driver
try:
 driver,items,active=parent.initialize()
 assert calls==['recover','register','profiles'] and items[-1][0]=='active' and active
 started=concurrent.futures.Future();started.set_result((driver,items,active));parent.complete('initialized',started,parent.revision,None)
 parent.present();settle();assert parent.driver is driver and parent.active is True and parent.selected_id=='active'
 parent.initialize=lambda:calls.append('initialize') or (driver,items,active)
 # The page asks for the link by itself, once. Meanwhile neither the window nor the VPN is held up.
 calls.clear();gate.clear();parent.open_friends();settle();page=parent.friends_window
 assert parent.page=='invite' and page.busy and calls==['referral'] and not parent.busy
 assert page.content.is_ancestor(parent.scroll) and page.status.get_mapped() and page.status.get_text() in ('Готовим ссылку…','Preparing the link…')
 assert not page.picture.get_visible() and not page.copy.get_visible() and not page.share.get_visible()
 assert all(button.get_mapped() for button in parent.nav.values())
 gate.set();settle(.5)
 assert calls==['referral'] and not page.busy and page.picture.get_mapped() and page.copy.get_mapped() and not page.share.get_visible()
 assert '499' in page.remaining.get_text() and page.matrix is not None
 text=[];page.copy.emit('clicked')
 parent.window.get_clipboard().read_text_async(None,lambda board,result:text.append(board.read_text_finish(result)));settle(.2)
 assert text==[Owner().referral()['url']] and page.copy.get_label() in ('Скопировано','Copied')
 if len(sys.argv)>1:
  paintable=Gtk.WidgetPaintable.new(parent.window.get_content());snapshot=Gtk.Snapshot()
  paintable.snapshot(snapshot,parent.window.get_width(),parent.window.get_height())
  renderer=Gsk.Renderer.new_for_surface(parent.window.get_surface())
  try:renderer.render_texture(snapshot.to_node(),None).save_to_png(sys.argv[1]+'.parent.png')
  finally:renderer.unrealize()
 # Leaving the page forgets the link; the active profile is still the same and was not asked about again.
 parent.select_page('route');settle();assert parent.page=='route' and parent.friends_window is None
 assert page.closed and not page.url and page.matrix is None and page.content.get_parent() is None
 assert parent.body.is_ancestor(parent.scroll)
 assert not parent.busy and parent.selected_id=='active' and parent.active is True and calls==['referral']
 # A refused link names the reason and can be asked for again.
 for code,words in (('access_rejected',('Сначала нужен доступ','You need access')),('service_unavailable',('не отвечает','does not answer')),('cancelled',('не выполнено','Could not'))):
  answers.append(FriendsError(code));parent.open_friends();settle(.3);page=parent.friends_window
  assert any(word in page.status.get_text() for word in words) and page.share.get_mapped() and not page.copy.get_visible() and not page.picture.get_visible()
  page.share.emit('clicked');settle(.3);assert page.copy.get_mapped() and page.picture.get_mapped() and not page.share.get_visible()
  assert parent.key_pressed(None,Gdk.KEY_Escape,0,0) and parent.page=='settings';settle();assert page.closed and parent.friends_window is None
 # An answer that comes after the page was left changes nothing.
 gate.clear();parent.open_friends();settle();page=parent.friends_window;parent.select_page('status');gate.set();settle(.3)
 assert page.closed and not page.url and parent.friends_window is None and not parent.busy
 # Closing the app from this page: a running VPN is asked about first, then the app exits normally.
 parent.open_friends();settle(.3);parent.on_close();settle();assert parent.confirmation is not None and not parent.closed
 assert parent.key_pressed(None,Gdk.KEY_Escape,0,0) and parent.confirmation is None and parent.page=='invite'
 page=parent.friends_window;parent.active=False;parent.on_close();settle(.5);assert parent.closed and page.closed
finally:
 gate.set();frontend.backend=original;parent.busy=False;parent.close(True)
print('GTK parent startup recovery, invitation page, active selection and closing passed.')
