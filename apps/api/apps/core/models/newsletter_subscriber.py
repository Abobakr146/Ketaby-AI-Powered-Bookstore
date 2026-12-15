from django.db import models

from apps.core.models.timestamped import TimestampedModel


class NewsletterSubscriber(TimestampedModel):
    email = models.EmailField(unique=True)

    def __str__(self):
        return self.email
