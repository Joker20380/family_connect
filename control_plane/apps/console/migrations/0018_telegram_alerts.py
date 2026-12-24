from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('console', '0017_telegram_support')]
    operations = [migrations.AddField(model_name='telegramchat', name='alerts', field=models.BooleanField(default=False))]
