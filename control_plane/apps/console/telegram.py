import uuid
from datetime import timedelta

from django.core import signing
from django.db import transaction
from django.db.models import OuterRef, Subquery
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_POST, require_safe

from . import threads
from .models import AuditRecord, TelegramBot, TelegramChat, TelegramMessage
from .views import staff


def valid(text):
    """Telegram takes 4096 UTF-16 units."""
    try:
        return bool(text.strip()) and '\0' not in text and len(text.encode('utf-16-le')) // 2 <= 4096
    except UnicodeError:
        return False


def overview():
    bot = TelegramBot.objects.first()
    # The greeting answers nobody, so it does not count as the last word.
    last = TelegramMessage.objects.filter(chat=OuterRef('pk'), automatic=False).order_by('-created_at')
    chats = list(TelegramChat.objects.annotate(answered=Subquery(last.values('outgoing')[:1])).order_by('-changed_at')[:200])
    for chat in chats:
        chat.waiting = chat.answered is False
    return dict(bot=bot, chats=chats,
                alive=bool(bot and bot.seen_at and timezone.now() - bot.seen_at < timedelta(minutes=2)))


def conversation(request, chat, *, error=None, token=None, text='', auto=False):
    if token is None:
        token = signing.dumps(dict(chat=chat.pk, actor=request.user.pk, id=uuid.uuid4().hex), salt='telegram-send')
    return render(request, 'console/messages.html', dict(threads.frame(request, timezone.now(), key=str(chat.pk)),
        production_page=True, section='messages', talk='telegram', auto=auto, chat=chat, error=error, token=token, text=text,
        records=reversed(chat.messages.select_related('created_by').order_by('-created_at')[:500])),
        status=400 if error else 200)


@staff('view_support_messages')
@require_safe
def history(request, pk):
    return conversation(request, get_object_or_404(TelegramChat, pk=pk))


@staff('send_support_message')
@staff('view_support_messages')
@require_POST
@sensitive_post_parameters('text', 'token')
def send(request, pk):
    chat = get_object_or_404(TelegramChat, pk=pk)
    token, text = request.POST.get('token', ''), request.POST.get('text', '').replace('\r\n', '\n')
    try:
        values = signing.loads(token, salt='telegram-send', max_age=1800)
        if values['chat'] != chat.pk or values['actor'] != request.user.pk:
            raise signing.BadSignature
        ident = uuid.UUID(hex=values['id'])
    except (signing.BadSignature, KeyError, TypeError, ValueError):
        return conversation(request, chat, error='Форма истекла или изменена. Отправьте ещё раз.', text=text)
    if not valid(text):
        return conversation(request, chat, error='Нужен непустой текст до 4096 знаков.', token=token, text=text)
    with transaction.atomic():
        message, created = TelegramMessage.objects.get_or_create(pk=ident, defaults=dict(
            chat=chat, outgoing=True, text=text, created_by=request.user, status='queued'))
        if message.chat_id != chat.pk or message.text != text:
            return conversation(request, chat, error='Этот ответ уже отправлен с другим текстом. Откройте переписку заново.', text=text)
        if created:
            TelegramChat.objects.filter(pk=chat.pk).update(changed_at=timezone.now())
            AuditRecord.objects.create(actor=request.user, action='telegram.queued', target=ident.hex, details=dict(chat=chat.pk))
    return redirect('console:telegram_history', pk=chat.pk)


@staff('send_support_message')
@staff('view_support_messages')
@require_POST
def retry(request, pk, ident):
    with transaction.atomic():
        message = get_object_or_404(TelegramMessage.objects.select_for_update(), pk=ident, chat=pk, outgoing=True)
        if message.status not in ('unknown', 'refused'):
            return HttpResponseBadRequest('Это сообщение не нужно отправлять ещё раз.')
        message.status = 'queued'
        message.save(update_fields=['status'])
        AuditRecord.objects.create(actor=request.user, action='telegram.retry', target=ident.hex, details=dict(chat=pk))
    return redirect('console:telegram_history', pk=pk)


@staff('send_support_message')
@staff('view_support_messages')
@require_POST
def alerts(request, pk):
    with transaction.atomic():
        chat = get_object_or_404(TelegramChat.objects.select_for_update(), pk=pk)
        chat.alerts = request.POST.get('alerts') == 'on'
        chat.save(update_fields=['alerts'])
        AuditRecord.objects.create(actor=request.user, action='telegram.alerts', target=str(pk), details=dict(on=chat.alerts))
    return redirect('console:telegram_history', pk=pk)
