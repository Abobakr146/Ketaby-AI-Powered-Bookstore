from django.core.validators import MinValueValidator
from django.db import models

from apps.catalog.enums import BookStatus
from apps.catalog.models.author import Author
from apps.catalog.models.category import Category
from apps.catalog.models.publisher import Publisher
from apps.core.models.language import Language
from apps.core.models.timestamped import TimestampedModel


class Book(TimestampedModel):
    publisher = models.ForeignKey(
        Publisher,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="books"
    )
    author = models.ManyToManyField(
        Author,
        blank=True,
        related_name="books"
    )
    title = models.CharField(max_length=255)
    slug = models.SlugField(
        max_length=255,
        unique=True,
    )
    isbn = models.CharField(max_length=15)
    drm_protected = models.BooleanField(default=False)
    description = models.TextField(
        blank=True,
        null=True
    )
    language = models.ForeignKey(
        Language,
        on_delete=models.PROTECT,
        related_name="books"
    )
    edition = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1)]
    )
    publication_date = models.DateField(
        blank=True,
        null=True
    )
    cover_url = models.URLField(
        max_length=4096,
        blank=True,
        null=True
    )
    status = models.CharField(
        max_length=11,
        choices=BookStatus.choices,
        default=BookStatus.DRAFT
    )
    subscription_eligible = models.BooleanField(default=True)
    meta_data = models.JSONField(default=dict)
    category = models.ManyToManyField(
        Category,
        related_name="books"
    )

    def __str__(self):
        return self.title

