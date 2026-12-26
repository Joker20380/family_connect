"""Real GTK dialogs/buttons; broker execution mocked to avoid host changes in UI tests."""
from concurrent.futures import Future
import sys
import backend
from app import App,Adw,Gtk
from layout_check import pump

def main():
 Adw.init();sys.argv.append('--awg-pilot');app=App(smoke=True);app.ru=True;app.select_page('conn')
 app.active=False;app.items=[('wg','VPN')];app.selected_id='wg';app.present();app.paint();pump()
 original=(backend.tcp_updater_available,backend.install_tcp_component)
 calls=[];dialogs=[];confirm=app.confirm
 def capture(*args):
  dialog=confirm(*args);dialogs.append(dialog);return dialog
 app.confirm=capture
 try:
  backend.tcp_updater_available=lambda:False
  app.tcp_button.emit('clicked');pump();assert 'администратором' in app.detail_text
  backend.tcp_updater_available=lambda:True
  backend.install_tcp_component=lambda:calls.append(True) or True
  app.tcp_button.emit('clicked');pump();dialogs[-1].cancel_button.emit('clicked');pump();assert not calls
  app.tcp_button.emit('clicked');pump();dialogs[-1].accept_button.emit('clicked');pump(.4)
  assert calls==[True] and 'TCP установлен' in app.detail_text
  def cancelled():raise backend.AuthorizationError('cancelled')
  backend.install_tcp_component=cancelled
  app.tcp_button.emit('clicked');pump();dialogs[-1].accept_button.emit('clicked');pump(.4)
  assert 'отменена' in app.detail_text and app.active is False and not app.busy
  count=len(dialogs);app.active=True;app.paint();pump();assert not app.tcp_button.get_sensitive()
  app.install_tcp();assert len(dialogs)==count
  app.active=False;app.busy=True;app.paint();pump();assert not app.tcp_button.get_sensitive()
  app.busy=False;app.active=False;app.detail_text=''
  for ru in (True,False):
   app.ru=ru
   for page in ('conn','route','about'):
    app.select_page(page);app.paint();pump(.15)
    # Another language makes the parts of the window again, so they are asked for only now.
    buttons=dict(conn=(app.add,app.tcp_button),route=(app.check,),about=(app.update_button,))[page]
    previous=0
    for widget in buttons:
     assert widget.get_mapped(),page
     ok,rect=widget.compute_bounds(app.body);assert ok and rect.get_y()>=previous
     previous=rect.get_y()+rect.get_height()
     assert rect.get_x()>=0 and rect.get_x()+rect.get_width()<=app.body.get_width()+1
     minimum,_,_,_=widget.measure(Gtk.Orientation.HORIZONTAL,-1)
     assert rect.get_width()>=minimum
  print('TCP GTK: missing bootstrap, confirm/cancel, success, auth cancel and busy/connected guards passed')
 finally:
  backend.tcp_updater_available,backend.install_tcp_component=original
  if app.confirmation is not None:app.confirmation.cancel_button.emit('clicked')
  app.busy=False;app.close(True);pump()
if __name__=='__main__':main()
