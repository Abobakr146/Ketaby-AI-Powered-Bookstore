from django.db import models


class BookStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    PUBLISHED = "published", "Published"
    UNPUBLISHED = "unpublished", "Unpublished"
    BLOCKED = "blocked", "Blocked"


class BookFormat(models.TextChoices):
    PAPERBACK = "paperback", "Paperback"
    HARDCOVER = "hardcover", "Hardcover"
    EBOOK = "ebook", "Ebook"
    AUDIOBOOK = "audiobook", "Audio book"
