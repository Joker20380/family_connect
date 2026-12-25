"""Acceptance only, never in the application: an account as an earlier version left it on a phone.

The first messenger core makes it with the cipher of the Java key store, as the
application did before the second core. The other side of the conversation is a
synthetic account in a store of its own, with a key made for this run alone.
"""
import base64
import json
import os

from messenger.chat import Chat
from messenger.local import LocalChat, contact_card
from messenger.store import Store
from messenger.v2 import aead

from fc_chat_store import _JavaCipher
from fc_rns_transport import initialize


class _Synthetic:
    def __init__(self):
        self.key = os.urandom(32)

    def encrypt(self, nonce, data, aad):
        return aead.seal_portable(self.key, bytes(nonce), bytes(data), bytes(aad))

    def decrypt(self, nonce, data, aad):
        return aead.open_portable(self.key, bytes(nonce), bytes(data), bytes(aad))


def _deliver(sender, receiver, ident):
    token, raw = sender.store.begin_attempt(ident)
    sender.store.finish_attempt(ident, token, delivered=False, relayed=True)
    return receiver.receive(raw)


def make(directory, runtime_directory, cipher, other_directory, version):
    """Returns, as JSON, what the application showed before the update and the names of its messages.

    One contact with a name; a message that was sent and confirmed, one that
    came in and was read, one that came in and was not, a voice message and a
    text that still wait to be sent.
    """
    initialize(str(runtime_directory))
    local = LocalChat(str(directory), create=True, cipher=_JavaCipher(cipher), platform='android', version=version)
    other_store = None
    try:
        chat = local._chat
        chat.durable_delivery = True
        other_store = Store(str(other_directory), create=True, cipher=_Synthetic())
        other = Chat(other_store, durable_delivery=True)
        card = contact_card(other.public.hex())
        local.trust_contact(card['public'], card['fingerprint'])
        other.trust_contact(chat.public)
        address = other.address.hex()
        local.rename_contact(address, 'Подруга')
        sent = local.queue(address, 'Отправлено до обновления')
        _deliver(chat, other, sent)
        for receipt in other.store.pending_outbox():
            _deliver(other, chat, receipt)
        read = other.queue(chat.address, 'Прочитанное входящее')
        _deliver(other, chat, read)
        local.mark_inbox([read], 'read')
        unread = other.queue(chat.address, 'Новое входящее')
        _deliver(other, chat, unread)
        voice = local.queue_radio(address, base64.b64encode(os.urandom(8 * 25)).decode(), 7, True)
        waiting = local.queue(address, 'Ещё не ушло')
        return json.dumps(dict(address=address, profile=local.profile(), contacts=local.contacts(),
                               history=local.history(address, limit=100), sent=sent, read=read, unread=unread,
                               voice=voice, waiting=waiting), ensure_ascii=False)
    finally:
        local.close()
        if other_store is not None:
            other_store.close()
