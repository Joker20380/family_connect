from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('console', '0015_technical_metadata_geoip')]
    operations = [
        migrations.CreateModel(name='ActivitySnapshot', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('source', models.CharField(max_length=32)),
            ('observed_at', models.DateTimeField()),
            ('imported_at', models.DateTimeField(auto_now_add=True)),
            ('digest', models.CharField(max_length=64, unique=True)),
            ('tcp_status', models.CharField(max_length=16)),
            ('tcp_connections', models.PositiveIntegerField(null=True)),
            ('tcp_clients', models.PositiveIntegerField(null=True)),
            ('mesh_status', models.CharField(max_length=16)),
            ('mesh_active', models.PositiveIntegerField(null=True)),
        ], options={'ordering': ['-observed_at', '-pk'], 'default_permissions': ('view',),
                    'indexes': [models.Index(fields=['source', 'observed_at'], name='console_activity_source_idx')]}),
        migrations.CreateModel(name='RegionSample', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('source', models.CharField(max_length=32)),
            ('observed_at', models.DateTimeField()),
            ('transport', models.CharField(max_length=4)),
            ('country', models.CharField(blank=True, max_length=2)),
            ('region', models.CharField(blank=True, max_length=160)),
            ('city', models.CharField(blank=True, max_length=160)),
            ('organization', models.CharField(blank=True, max_length=160)),
            ('clients', models.PositiveIntegerField()),
        ], options={'default_permissions': ('view',),
                    'indexes': [models.Index(fields=['observed_at'], name='console_region_observed_idx')]}),
        migrations.RunSQL('CREATE TRIGGER activity_immutable BEFORE UPDATE OR DELETE ON console_activitysnapshot '
            'FOR EACH ROW EXECUTE FUNCTION cp0_immutable_record();',
            'DROP TRIGGER activity_immutable ON console_activitysnapshot;'),
    ]
