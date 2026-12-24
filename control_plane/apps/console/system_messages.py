import hashlib
import json
import uuid

from django import forms
from django.core import signing
from django.db import transaction
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_POST, require_safe

from . import panel
from .models import AuditRecord, SystemMessage
from .views import staff


KINDS = [('information', 'Информация'), ('maintenance', 'Технические работы'),
         ('server_change', 'Изменение серверов'), ('update', 'Обновление')]
PLATFORMS = [('android', 'Android'), ('windows', 'Windows'), ('linux', 'Linux')]


class MessageForm(forms.Form):
    title = forms.CharField(label='Заголовок', max_length=160)
    body = forms.CharField(label='Текст', max_length=4000, widget=forms.Textarea)
    kind = forms.ChoiceField(label='Тип', choices=KINDS, initial='information')
    platforms = forms.MultipleChoiceField(label='Платформы', choices=PLATFORMS,
                                         initial=['android', 'windows', 'linux'],
                                         widget=forms.CheckboxSelectMultiple)
    days = forms.IntegerField(label='Срок в ленте, дней', min_value=1, max_value=365, initial=30)

    def clean(self):
        values = super().clean()
        if 'body' in values:
            values['body'] = values['body'].replace('\r\n', '\n')  # a browser sends every line break as two characters
        platforms = values.get('platforms', [])
        if len(set(platforms)) != len(platforms):
            self.add_error('platforms', 'Платформы не должны повторяться.')
        for field, limit in [('title', 160), ('body', 4000)]:
            text = values.get(field, '')
            try:
                invalid = len(text.encode('utf-16-le')) // 2 > limit
            except UnicodeError:
                invalid = True
            if invalid or any(ord(char) < 32 and char not in '\n\t' for char in text):
                self.add_error(field, 'Недопустимый текст или превышена длина.')
        return values


def payload(message):
    return dict(id=message.pk.hex, title=message.title, body=message.body,
                kind=message.kind, platforms=message.platforms, days=message.days)


def digest(message):
    return hashlib.sha256(json.dumps(payload(message), sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def audit(message, action):
    AuditRecord.objects.create(actor=message.created_by, action='system.' + action,
                               target=message.pk.hex, details=dict(digest=digest(message)))


def page(request, *, status=200, **values):
    """The writing form or the chosen announcement on one side, everything already sent on the other."""
    return render(request, 'console/announcements.html', dict(dict(
        production_page=True, section='messages', tab='news', now=timezone.now(),
        records=SystemMessage.objects.select_related('created_by').order_by('-created_at')[:100]), **values), status=status)


def new_token(request):
    return signing.dumps(dict(id=uuid.uuid4().hex, actor=request.user.pk), salt='system-draft')


@staff('view_system_messages')
@require_safe
def index(request):
    writing = dict(form=MessageForm(), token=new_token(request)) if request.user.has_perm('console.send_system_message') else {}
    return page(request, **writing)


@staff('send_system_message')
@staff('view_system_messages')
@require_safe
def compose(request):
    return page(request, form=MessageForm(), token=new_token(request))


@staff('send_system_message')
@staff('view_system_messages')
@require_POST
@sensitive_post_parameters('body', 'title', 'token')
def preview(request):
    token = request.POST.get('token', '')
    try:
        values = signing.loads(token, salt='system-draft', max_age=1800)
        if values['actor'] != request.user.pk:
            raise signing.BadSignature
        ident = uuid.UUID(hex=values['id'])
    except (signing.BadSignature, KeyError, TypeError, ValueError):
        return HttpResponseBadRequest('Форма устарела. Откройте новую форму.')
    form = MessageForm(request.POST)
    if not form.is_valid():
        return page(request, form=form, token=token, status=400)
    with transaction.atomic():
        message, created = SystemMessage.objects.get_or_create(pk=ident, defaults=dict(
            created_by=request.user, **form.cleaned_data))
        if message.created_by_id != request.user.pk or any(
                getattr(message, field) != value for field, value in form.cleaned_data.items()):
            return HttpResponseBadRequest('Этот ID уже закреплён за другим текстом. Откройте новую форму.')
        if created:
            audit(message, 'preview')
    return redirect('console:system_message', ident=message.pk)


@staff('view_system_messages')
@require_safe
def detail(request, ident):
    message = get_object_or_404(SystemMessage, pk=ident)
    token = signing.dumps(dict(id=message.pk.hex, actor=request.user.pk, digest=digest(message)), salt='system-send')
    return page(request, message=message, token=token, audience=[dict(PLATFORMS).get(name, name) for name in message.platforms],
        kind=dict(KINDS).get(message.kind, message.kind), term=panel.plural(message.days, 'день', 'дня', 'дней'),
        can_send=message.created_by_id == request.user.pk and message.status in ('draft', 'unknown', 'refused'))


@staff('send_system_message')
@staff('view_system_messages')
@require_POST
def send(request, ident):
    with transaction.atomic():
        message = get_object_or_404(SystemMessage.objects.select_for_update(), pk=ident)
        try:
            values = signing.loads(request.POST.get('token', ''), salt='system-send', max_age=1800)
            if (values != dict(id=message.pk.hex, actor=request.user.pk, digest=digest(message))
                    or message.created_by_id != request.user.pk or request.POST.get('confirm') != 'public'):
                raise signing.BadSignature
        except (signing.BadSignature, TypeError, ValueError):
            return HttpResponseBadRequest('Нужно подтвердить предпросмотр под исходным аккаунтом.')
        if message.status in ('draft', 'unknown', 'refused'):
            message.status = 'queued'
            message.save(update_fields=['status', 'updated_at'])
            audit(message, 'queued')
    return redirect('console:system_message', ident=message.pk)
