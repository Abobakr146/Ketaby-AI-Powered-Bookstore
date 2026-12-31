from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.text import slugify

from apps.catalog.enums import BookFormat, BookStatus
from apps.catalog.models.author import Author
from apps.catalog.models.category import Category
from apps.catalog.models.publisher import Publisher
from apps.core.models.language import Language
from apps.core.models.timestamped import TimestampedModel
from apps.core.models.uuid import UUIDModel


class Book(UUIDModel, TimestampedModel):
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
        blank=True,
    )
    isbn = models.CharField(max_length=32, blank=True, default="")
    drm_protected = models.BooleanField(default=False)
    description = models.TextField(
        blank=True,
        null=True
    )
    language = models.ForeignKey(
        Language,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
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
        blank=True,
        related_name="books"
    )
    # Fields the storefront (apps/web) needs beyond the original catalog schema.
    # Imported/Supabase books may leave price/pages unknown (NULL).
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )
    page_count = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(100000)],
    )
    format = models.CharField(
        max_length=20,
        choices=BookFormat.choices,
        default=BookFormat.EBOOK,
    )
    # Units available for purchase. Enforced at add-to-bag and checkout, and
    # decremented when an order is placed (restored if the payment is later
    # cancelled/fails). 0 means out of stock.
    stock = models.PositiveIntegerField(
        default=0,
        validators=[MinValueValidator(0)],
        help_text="Units available for purchase; 0 means out of stock.",
    )

    @property
    def is_ebook(self):
        return self.format == BookFormat.EBOOK

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:200] or "book"
            slug = base
            suffix = 2
            while Book.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{suffix}"
                suffix += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title
