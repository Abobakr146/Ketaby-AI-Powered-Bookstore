from django.db import models


class Language(models.Model):
    code = models.CharField(
        max_length=3,
        primary_key=True
    )
    name = models.CharField(max_length=127)

    def __str__(self):
        return self.name