from django import template
from django.utils import timezone

from .. import panel

register = template.Library()


@register.filter
def when(value):
    """«сегодня, 22:28» in Moscow time."""
    return panel.when(value, timezone.now()) if value else ''


@register.filter
def since(value):
    return panel.since(value, timezone.now()) if value else ''


@register.filter
def brief(value):
    return panel.brief(value, timezone.now()) if value else ''


@register.filter
def day(value):
    return panel.date_text(value, timezone.now()) if value else ''


@register.filter
def clock(value):
    return panel.clock(value) if value else ''


@register.filter
def size(value):
    return '' if value is None else panel.size(value)


@register.filter
def decimal(value, digits=1):
    return '' if value is None else panel.decimal(value, digits)


@register.filter
def capital(value):
    return panel.capital(value or '')
