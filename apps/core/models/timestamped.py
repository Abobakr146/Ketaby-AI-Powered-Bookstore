from django.db import models
from django.db.models.functions import Now

class CreatedAtModel(models.Model):
    created_at = models.DateTimeField(
        auto_now_add=True,
        db_default=Now()
    )

    class Meta:
        abstract = True

class UpdatedAtModel(models.Model):
    created_at = models.DateTimeField(
        auto_now_add=True,
        db_default=Now()
    )

    class Meta:
        abstract = True

class TimestampedModel(CreatedAtModel, UpdatedAtModel):
    class Meta:
        abstract = True