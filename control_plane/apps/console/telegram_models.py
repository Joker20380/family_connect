import uuid

from django.conf import settings
from django.db import models


class TelegramBot(models.Model):
    """The only row holds the place in the queue of Telegram and the last sign of life."""
    username = models.CharField(max_length=64, blank=True)
    next_update = models.BigIntegerField(default=0)
    seen_at = models.DateTimeField(null=True)

    class Meta:
        default_permissions = ()


class TelegramChat(models.Model):
    chat = models.BigIntegerField(unique=True)
    name = models.CharField(max_length=160, blank=True)
    username = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    changed_at = models.DateTimeField(db_index=True)
    alerts = models.BooleanField(default=False)  # The operator hears of new messages here.

    class Meta:
        default_permissions = ()


class TelegramMessage(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    chat = models.ForeignKey(TelegramChat, on_delete=models.CASCADE, related_name='messages')
    outgoing = models.BooleanField()
    automatic = models.BooleanField(default=False)
    text = models.TextField()
    update = models.BigIntegerField(null=True, unique=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True)
    status = models.CharField(max_length=16, choices=[
        ('received', 'Получено'), ('queued', 'В очереди'), ('sending', 'Отправляется'),
        ('sent', 'Доставлено в Telegram'), ('refused', 'Telegram отказал: возможно, человек заблокировал бота'),
        ('unknown', 'Неизвестно, дошло ли сообщение')])
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        default_permissions = ()
        ordering = ['created_at']
