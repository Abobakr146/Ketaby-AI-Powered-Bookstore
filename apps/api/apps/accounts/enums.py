from django.db import models


class ReadingStatus(models.TextChoices):
    WANT_TO_READ = "want_to_read", "Want to read"
    CURRENTLY_READING = "currently_reading", "Currently reading"
    READ = "read", "Read"
