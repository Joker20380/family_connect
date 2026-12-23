"""Strict import of anonymous per-node connection counts and city totals."""
from datetime import datetime, timedelta, timezone as utc
import hashlib
import json
import re

from django.db import transaction

from control.friends import geoip
from .collector import ACTIVE_SOURCES
from .inventory import fields, require, timestamp
from .models import ActivitySnapshot, RegionSample

REGION_RETENTION = timedelta(days=180)
REGION_TEXT = ('region', 'city', 'organization')


def count(value):
    require(type(value) is int and 0 <= value <= 1_000_000)


@transaction.atomic
def ingest(data):
    fields(data, 'schema source observed_at tcp_status tcp_connections tcp_clients mesh_status mesh_active regions')
    require(type(data['schema']) is int and data['schema'] == 1)
    require(type(data['source']) is str and data['source'] in ACTIVE_SOURCES)
    require(type(data['observed_at']) is int and 0 <= data['observed_at'] < 253402300799)
    observed = timestamp(datetime.fromtimestamp(data['observed_at'], utc.utc).isoformat())
    for status, names in (('tcp_status', ('tcp_connections', 'tcp_clients')), ('mesh_status', ('mesh_active',))):
        require(data[status] in ('ok', 'not_running', 'unavailable'))
        for name in names:
            count(data[name]) if data[status] == 'ok' else require(data[name] is None)
    require(data['tcp_status'] != 'ok' or data['tcp_clients'] <= data['tcp_connections'])
    require(type(data['regions']) is list and len(data['regions']) <= 2000)
    seen = set()
    for row in data['regions']:
        fields(row, 'transport country region city organization clients')
        require(row['transport'] in ('AWG', 'TCP'))
        require(row['country'] is None or type(row['country']) is str and re.fullmatch('[A-Z]{2}', row['country']))
        for name in REGION_TEXT:
            require(row[name] is None or type(row[name]) is str and geoip.text(row[name]) == row[name])
        count(row['clients'])
        require(row['clients'] > 0)
        key = tuple(row[name] for name in ('transport', 'country', *REGION_TEXT))
        require(key not in seen)
        seen.add(key)
    digest = hashlib.sha256(json.dumps(data, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    snapshot, created = ActivitySnapshot.objects.get_or_create(digest=digest, defaults=dict(observed_at=observed,
        **{name: data[name] for name in ('source', 'tcp_status', 'tcp_connections', 'tcp_clients',
                                         'mesh_status', 'mesh_active')}))
    if created:
        RegionSample.objects.bulk_create(RegionSample(source=data['source'], observed_at=observed,
            **{name: value if value is not None else '' for name, value in row.items()}) for row in data['regions'])
        RegionSample.objects.filter(observed_at__lt=observed - REGION_RETENTION).delete()
    return snapshot
