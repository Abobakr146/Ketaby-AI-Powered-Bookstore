from django.db import models
from django.utils.text import slugify

from apps.core.models.timestamped import TimestampedModel


class JournalArticle(TimestampedModel):
    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True, blank=True)
    issue_label = models.CharField(max_length=127, blank=True, default="")
    headline = models.CharField(max_length=255)
    dek = models.TextField(blank=True, default="")
    body = models.TextField(blank=True, default="")
    quote = models.TextField(blank=True, default="")
    quote_attribution = models.CharField(max_length=255, blank=True, default="")
    is_published = models.BooleanField(default=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:200] or "article"
            slug = base
            suffix = 2
            while (
                JournalArticle.objects.filter(slug=slug).exclude(pk=self.pk).exists()
            ):
                slug = f"{base}-{suffix}"
                suffix += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title
