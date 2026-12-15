import graphene
from graphene_django import DjangoObjectType

from apps.core.models import JournalArticle


class JournalArticleType(DjangoObjectType):
    class Meta:
        model = JournalArticle
        fields = (
            "id",
            "slug",
            "title",
            "issue_label",
            "headline",
            "dek",
            "body",
            "quote",
            "quote_attribution",
        )


class ContentQueries:
    journal_articles = graphene.List(JournalArticleType)

    @staticmethod
    def resolve_journal_articles(root, info):
        return JournalArticle.objects.filter(is_published=True).order_by("-created_at")
