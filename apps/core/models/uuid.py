import uuid

from django.db import models
from django.contrib.postgres.functions import RandomUUID

class UUIDModel(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4(),
        db_default=RandomUUID(),
        editable=False
    )

    class Meta:
        abstract = True
