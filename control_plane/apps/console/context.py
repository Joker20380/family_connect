from django.utils import timezone

from . import panel, threads
from .collector import ACTIVE_SOURCES
from .models import InventorySnapshot, OperationSwitch


def operation_controls(request):
    if request.user.is_authenticated and request.user.is_staff:
        return {'operations_stopped': OperationSwitch.objects.filter(pk=1, stopped=True).exists(), 'bar': bar(request)}
    return {}


def bar(request):
    """What the frame of every page shows: the age of the data, Moscow time and the number of people waiting for an answer."""
    now = timezone.now()
    result = dict(clock=panel.clock(now), waiting=threads.waiting(request.user))
    if request.user.has_perm('console.view_inventorysnapshot'):
        observed = [InventorySnapshot.objects.filter(scope='production', source=source).order_by('-imported_at')
                    .values_list('observed_at', flat=True).first() for source in ACTIVE_SOURCES]
        result['fresh'] = panel.freshness(now, observed)
    return result
