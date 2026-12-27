"""Django admin moderation queue for reader reviews."""

from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.db.models import Case, Count, IntegerField, Value, When
from django.utils.translation import ngettext

from apps.reviews.enums import ReviewStatus
from apps.reviews.models import Review, ReviewHelpfulVote
from apps.reviews.services import moderate_reviews


class ReviewHelpfulVoteInline(admin.TabularInline):
    model = ReviewHelpfulVote
    extra = 0
    can_delete = False
    readonly_fields = ("user", "created_at")
    list_select_related = ("user",)

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "book",
        "user",
        "rating",
        "status",
        "moderation_note",
        "verified_purchase",
        "helpful_vote_count",
        "created_at",
    )
    list_filter = ("status", "verified_purchase", "rating", "created_at")
    search_fields = ("title", "body", "user__username", "book__title")
    list_select_related = ("book", "user")
    readonly_fields = (
        "created_at",
        "updated_at",
        "verified_purchase",
        "moderation_reason",
        "helpful_vote_count",
    )
    inlines = [ReviewHelpfulVoteInline]
    actions = ("publish_reviews", "mark_pending", "reject_reviews")
    ordering = ("-created_at",)

    def get_ordering(self, request):
        # Pending first, then newest; an explicit changelist sort overrides this.
        if request.GET.get("o"):
            return super().get_ordering(request)
        return ("queue_priority", "-created_at")

    @admin.display(description="Moderation note")
    def moderation_note(self, obj):
        return obj.moderation_reason or "—"

    @admin.display(description="Helpful", ordering="helpful_votes_num")
    def helpful_vote_count(self, obj):
        count = getattr(obj, "helpful_votes_num", None)
        return obj.helpful_votes.count() if count is None else count

    def get_queryset(self, request):
        # Start from the manager directly: ModelAdmin.get_queryset would apply
        # `queue_priority` ordering before the annotation below exists.
        return (
            self.model._default_manager.get_queryset()
            .select_related("book", "user")
            .annotate(
                helpful_votes_num=Count("helpful_votes", distinct=True),
                queue_priority=Case(
                    When(status=ReviewStatus.PENDING, then=Value(0)),
                    When(status=ReviewStatus.PUBLISHED, then=Value(1)),
                    default=Value(2),
                    output_field=IntegerField(),
                ),
            )
        )

    def has_delete_permission(self, request, obj=None):
        return bool(request.user and request.user.is_superuser)

    def _moderate(self, request, queryset, target_status, label):
        if not self.has_change_permission(request):
            raise PermissionDenied
        count = moderate_reviews(
            queryset, target_status, request=request, label=label
        )
        self.message_user(
            request,
            ngettext(
                "%d review marked %s.", "%d reviews marked %s.", count
            )
            % (count, target_status),
            level=messages.SUCCESS,
        )

    @admin.action(description="Publish selected reviews")
    def publish_reviews(self, request, queryset):
        return self._moderate(request, queryset, ReviewStatus.PUBLISHED, "Publish reviews")

    @admin.action(description="Move selected reviews to pending")
    def mark_pending(self, request, queryset):
        return self._moderate(request, queryset, ReviewStatus.PENDING, "Mark reviews pending")

    @admin.action(description="Reject selected reviews")
    def reject_reviews(self, request, queryset):
        return self._moderate(request, queryset, ReviewStatus.REJECTED, "Reject reviews")


@admin.register(ReviewHelpfulVote)
class ReviewHelpfulVoteAdmin(admin.ModelAdmin):
    list_display = ("id", "review", "user", "created_at")
    list_filter = ("created_at",)
    list_select_related = ("review", "user")
    readonly_fields = ("created_at", "updated_at")
