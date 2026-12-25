"""Synthetic presentation fixtures. No real contacts, devices or network."""
from copy import deepcopy


class ChatFixture:
    owns_notifications = True

    def __init__(self):
        self.cards = [dict(address='a1' * 16, name='Анна Лесная'), dict(address='b2' * 16, name='Михаил Северный')]
        self.messages = [
            dict(id='01' * 32, peer=self.cards[0]['address'], text='Привет! Встретимся завтра? 🌿', timestamp=1793008800, outgoing=False, status='received'),
            dict(id='02' * 32, peer=self.cards[0]['address'], text='Можно прогуляться в парке.', timestamp=1793008850, outgoing=False, status='received'),
            dict(id='03' * 32, peer=self.cards[0]['address'], text='Да, отличная идея! 🙂\nВозьму термос с чаем.', timestamp=1793008900, outgoing=True, status='recipient_stored', revision=1),
            dict(id='04' * 32, peer=self.cards[0]['address'], text='', kind='audio', duration_ms=12000, timestamp=1793095200, outgoing=False, status='received'),
            dict(id='05' * 32, peer=self.cards[0]['address'], text='До завтра! ✨', timestamp=1793095260, outgoing=True, status='queued'),
        ]
        self.unread = {self.cards[1]['address']: 1}
        self.unread_ids = set()     # Incoming messages of an open conversation that were not seen yet.
        self.files = {}
        self.voice = dict(mode=16, confirmed=[])
        self.abilities = {}         # By address: what the contact's application said, where it differs from the usual.
        # What the service says of the Meshtastic radio, and of delivery with each heartbeat.
        self.radio = dict(device=None, state='off', group=None, node=None, name=None, transmits=None, heard=None,
                          ports=[dict(path='/dev/serial/by-id/usb-RAK_4631-if00', port='ttyACM0', name='RAK4631')])
        self.delivery = {}
        self.revision = None        # A number makes the fixture an owner that tells its revision.
        self.calls = []
        self.open_count = self.close_count = 0
        self.fail_send = False
        self.heartbeats = []

    def open(self, create=False):
        self.open_count += 1
        return {}

    def tick(self, **kwargs):
        self.heartbeats.append(kwargs)
        return dict(self.delivery)

    def foreground(self, peer):
        self.visible_peer = peer

    def close(self):
        self.close_count += 1

    def page(self, address, before, limit):
        """As the second core pages: the newest ``limit`` messages, or those before the message numbered ``before``."""
        messages = [dict(message, seq=number, kind=message.get('kind', 'text')) for number, message in
                    enumerate((message for message in self.messages if message['peer'] == address), 1)]
        if before is not None:
            messages = [message for message in messages if message['seq'] < before]
        selected = deepcopy(messages[-limit:])
        return dict(messages=selected, before=selected[0]['seq'] if len(messages) > limit else None)

    def invoke(self, operation, **arguments):
        self.calls.append((operation, arguments))
        if operation == 'view':
            conversations = []
            for card in self.cards:
                messages = self.page(card['address'], None, 1)['messages']
                last = messages[-1] if messages else None
                abilities = dict(dict(files=True, audio_modes=[7, 8, 9, 16], radio=False), **self.abilities.get(card['address'], {}))
                conversations.append(dict(card, total=sum(message['peer'] == card['address'] for message in self.messages),
                                          unread=self.unread.get(card['address'], 0), last=last, **abilities))
            conversations.sort(key=lambda card: -(card['last'] or {}).get('timestamp', 0))
            page = None
            if arguments['address'] is not None:
                page = self.page(arguments['address'], None, 50)
                page['unread'] = [message['id'] for message in page['messages'] if message['id'] in self.unread_ids]
            return dict(revision=self.revision, conversations=conversations, events=dict(total=0, unread=0), page=page)
        if operation == 'visible_read':
            self.unread_ids -= {receipt['id'] for receipt in arguments['receipts']}
            return None
        if operation == 'page':
            return self.page(arguments['address'], arguments['before'], arguments['limit'])
        if operation == 'queue_file':
            ident = '%064x' % (0xf0 + len(self.files))
            self.files[ident] = arguments['data']
            self.messages.append(dict(id=ident, peer=arguments['address'], text=arguments['text'], kind='file',
                                      name=arguments['name'], size=len(arguments['data']) * 3 // 4,
                                      timestamp=1793095300, outgoing=True, status='queued'))
            return ident
        if operation == 'file':
            message = next(message for message in self.messages if message['id'] == arguments['message_id'])
            return dict(name=message['name'], size=message['size'], text=message['text'], data=self.files[message['id']])
        if operation == 'delete_message':
            self.messages = [message for message in self.messages if message['id'] != arguments['message_id']]
            return True
        if operation == 'delete_conversation':
            self.messages = [message for message in self.messages if message['peer'] != arguments['address']]
            return True
        if operation == 'contacts':
            return deepcopy(self.cards)
        if operation == 'history':
            messages = [message for message in self.messages if message['peer'] == arguments['address']]
            offset, limit = arguments['offset'], arguments['limit']
            return dict(messages=deepcopy(messages[offset:offset + limit]), total=len(messages),
                        next_offset=offset + limit if offset + limit < len(messages) else None)
        if operation == 'inbox_summary':
            return [dict(peer=self.cards[1]['address'], id='06' * 32, read=False, notified=False)]
        if operation == 'event_counts':
            return dict(total=0, unread=0)
        if operation == 'service_events_page':
            return dict(events=[], total=0, next_offset=None)
        if operation == 'voice_mode':
            self.voice['mode'] = arguments['mode']
        if operation == 'voice_confirm':
            self.voice['confirmed'].append(arguments['address'])
        if operation in ('voice_settings', 'voice_mode', 'voice_confirm'):
            return deepcopy(self.voice)
        if operation in ('queue_audio', 'queue_radio'):
            ident = '%064x' % (0xa0 + len(self.messages))
            self.messages.append(dict(id=ident, peer=arguments['address'], text='', kind='audio', duration_ms=1000,
                                      audio_mode=arguments.get('mode', 16), timestamp=1793095300, outgoing=True,
                                      status='queued'))
            return ident
        if operation == 'delivery_settings':
            return dict(background=False, notifications=False)
        if operation == 'radio_device':
            device = arguments['device']
            if device is not None and device.get('host') == 'not-a-host-':
                raise RuntimeError('invalid_input')
            self.radio.update(device=device and dict(device, channel=0), state='connecting' if device else 'off',
                              group=None, node=None, name=None, transmits=None, heard=None)
        if operation in ('radio_settings', 'radio_device'):
            return deepcopy(self.radio)
        if operation == 'queue':
            if self.fail_send:
                raise RuntimeError('message_not_saved')
            self.messages.append(dict(id='ff' * 32, peer=arguments['address'], text=arguments['text'], timestamp=1793095300, outgoing=True, status='queued'))
            return 'ff' * 32
        if operation == 'edit_message':
            message = next(message for message in self.messages if message['id'] == arguments['message_id'])
            message.update(text=arguments['text'], revision=message.get('revision', 0) + 1)
        if operation == 'rename_contact':
            card = next(card for card in self.cards if card['address'] == arguments['address'])
            card['name'] = arguments['name']
            return deepcopy(card)
        return None
