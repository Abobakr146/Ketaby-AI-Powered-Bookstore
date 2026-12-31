"""Staff API for review moderation and helpful votes."""

from decimal import Decimal, InvalidOperation

from django.contrib.admin.models import CHANGE, DELETION
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Case, Count, IntegerField, Q, Value, When
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.core.admin_policy import require_perm
from apps.core.admin_utils import log_model_action
from apps.reviews.enums import ReviewStatus
from apps.reviews.models import Review, ReviewHelpfulVote
from apps.reviews.services import moderate_reviews

from ..decorators import ApiError, read_json, staff_api
from ..serializers import (
    get_page_params,
    iso,
    paged_payload,
    paginate_list,
    parse_bool_query,
    parse_date_query,
    parse_int_list,
)

MODERATION_ACTIONS = {
    "publish": (ReviewStatus.PUBLISHED, "Publish reviews"),
    "pending": (ReviewStatus.PENDING, "Mark reviews pending"),
    "reject": (ReviewStatus.REJECTED, "Reject reviews"),
}

REVIEW_SORTS = {
    "created_at": ("created_at",),
    "-created_at": ("-created_at",),
    "rating": ("rating", "-created_at"),
    "-rating": ("-rating", "-created_at"),
    "helpful": ("-helpful_count_ann", "-created_at"),
    "-helpful": ("helpful_count_ann", "-created_at"),
}


def _review_list_queryset():
    return (
        Review.objects.select_related("book", "user")
        .annotate(helpful_count_ann=Count("helpful_votes", distinct=True))
        .annotate(
            queue_priority=Case(
                When(status=ReviewStatus.PENDING, then=Value(0)),
                When(status=ReviewStatus.PUBLISHED, then=Value(1)),
                default=Value(2),
                output_field=IntegerField(),
            )
        )
    )


def _review_detail_queryset():
    return Review.objects.select_related("book", "user").prefetch_related(
        "helpful_votes__user"
    )


def serialize_review(review):
    helpful_count = getattr(review, "helpful_count_ann", None)
    if helpful_count is None:
        helpful_count = review.helpful_votes.count()
    return {
        "id": review.pk,
        "rating": review.rating,
        "title": review.title,
        "body": review.body,
        "status": review.status,
        "verifiedPurchase": review.verified_purchase,
        "moderationReason": review.moderation_reason,
        "helpfulCount": helpful_count,
        "createdAt": iso(review.created_at),
        "updatedAt": iso(review.updated_at),
        "book": {
            "id": str(review.book_id),
            "title": review.book.title,
            "slug": review.book.slug,
        },
        "user": {
            "id": str(review.user_id),
            "username": review.user.username,
        },
    }


def serialize_review_detail(review):
    data = serialize_review(review)
    data["helpfulVotes"] = [
        {
            "id": vote.pk,
            "user": {"id": str(vote.user_id), "username": vote.user.username},
            "createdAt": iso(vote.created_at),
        }
        for vote in review.helpful_votes.all()
    ]
    return data


def _parse_moderation_action(data):
    action = data.get("action")
    if not isinstance(action, str) or action not in MODERATION_ACTIONS:
        raise ApiError("Unknown moderation action.")
    return MODERATION_ACTIONS[action]


@staff_api
@require_GET
def reviews_collection(request):
    require_perm(request.user, "reviews.view_review")
    params = request.GET
    qs = _review_list_queryset()

    search = (params.get("search") or "").strip()
    if search:
        qs = qs.filter(
            Q(title__icontains=search)
            | Q(body__icontains=search)
            | Q(user__username__icontains=search)
            | Q(book__title__icontains=search)
        )

    status = params.get("status") or ""
    if status:
        if status not in ReviewStatus.values:
            raise ApiError("Invalid status filter.")
        qs = qs.filter(status=status)

    verified = parse_bool_query(params.get("verified_purchase"), "verified_purchase")
    if verified is not None:
        qs = qs.filter(verified_purchase=verified)

    rating_raw = params.get("rating") or ""
    if rating_raw:
        try:
            rating = int(rating_raw)
        except ValueError:
            raise ApiError("Invalid rating filter.") from None
        if rating not in (1, 2, 3, 4, 5):
            raise ApiError("Invalid rating filter.")
        qs = qs.filter(rating=rating)

    created_after = parse_date_query(request, "created_after")
    if created_after is not None:
        qs = qs.filter(created_at__date__gte=created_after)
    created_before = parse_date_query(request, "created_before")
    if created_before is not None:
        qs = qs.filter(created_at__date__lte=created_before)

    sort = params.get("sort") or ""
    if sort:
        order_by = REVIEW_SORTS.get(sort)
        if order_by is None:
            raise ApiError("Invalid sort option.")
        qs = qs.order_by(*order_by, "-id")
    else:
        qs = qs.order_by("queue_priority", "-created_at", "-id")

    page, page_size = get_page_params(request)
    rows, count, total_pages = paginate_list(qs, page, page_size)
    return JsonResponse(
        paged_payload(
            [serialize_review(review) for review in rows],
            count=count,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )
    )


@staff_api
@require_http_methods(["GET", "PATCH", "DELETE"])
def review_detail(request, pk):
    review = get_object_or_404(_review_detail_queryset(), pk=pk)
    if request.method == "GET":
        require_perm(request.user, "reviews.view_review")
        return JsonResponse({"review": serialize_review_detail(review)})

    if request.method == "PATCH":
        require_perm(request.user, "reviews.change_review")
        data = read_json(request)
        return _update_review_content(request, review, data)

    if not request.user.is_superuser:
        raise PermissionDenied("Only superusers can delete reviews.")
    log_model_action(request, review, DELETION, "Deleted via admin API.")
    review.delete()
    return JsonResponse({"ok": True})


def _update_review_content(request, review, data):
    errors = {}
    updates = {}
    if "rating" in data:
        raw = data.get("rating")
        try:
            if isinstance(raw, bool):
                raise ValueError
            dec = Decimal(str(raw))
            if not dec.is_finite() or dec != dec.to_integral_value():
                raise ValueError
            rating = int(dec)
            Review._meta.get_field("rating").clean(rating, review)
        except (ValueError, TypeError, InvalidOperation, ValidationError) as exc:
            if isinstance(exc, ValidationError):
                errors.setdefault("rating", []).extend(exc.messages)
            else:
                errors.setdefault("rating", []).append(
                    "Enter a rating between 1 and 5."
                )
        else:
            updates["rating"] = rating
    if "title" in data:
        raw = data.get("title")
        try:
            updates["title"] = Review._meta.get_field("title").clean(
                "" if raw is None else str(raw), review
            )
        except ValidationError as exc:
            errors.setdefault("title", []).extend(exc.messages)
    if "body" in data:
        raw = data.get("body")
        try:
            updates["body"] = Review._meta.get_field("body").clean(
                "" if raw is None else str(raw), review
            )
        except ValidationError as exc:
            errors.setdefault("body", []).extend(exc.messages)
    if errors:
        raise ApiError("Please correct the errors below.", fields=errors)
    for field_name, value in updates.items():
        setattr(review, field_name, value)
    if updates:
        review.save(update_fields=[*updates.keys(), "updated_at"])
        log_model_action(request, review, CHANGE, "Changed review content.")
    review = get_object_or_404(_review_detail_queryset(), pk=review.pk)
    return JsonResponse({"review": serialize_review_detail(review)})


@staff_api
@require_POST
def review_moderate(request, pk):
    require_perm(request.user, "reviews.change_review")
    data = read_json(request)
    target_status, label = _parse_moderation_action(data)
    review = get_object_or_404(_review_detail_queryset(), pk=pk)
    moderate_reviews(
        Review.objects.filter(pk=review.pk),
        target_status,
        request=request,
        label=label,
    )
    review = _review_detail_queryset().get(pk=review.pk)
    return JsonResponse({"updated": 1, "review": serialize_review_detail(review)})


@staff_api
@require_POST
def reviews_bulk(request):
    require_perm(request.user, "reviews.change_review")
    data = read_json(request)
    target_status, label = _parse_moderation_action(data)
    ids = parse_int_list(data.get("ids"), message="Select at least one review.")
    ids = list(dict.fromkeys(ids))
    queryset = Review.objects.filter(pk__in=ids)
    updated = moderate_reviews(
        queryset, target_status, request=request, label=label
    )
    return JsonResponse({"updated": updated})


@staff_api
@require_GET
def helpful_votes_collection(request):
    require_perm(request.user, "reviews.view_reviewhelpfulvote")
    qs = ReviewHelpfulVote.objects.select_related("review", "user").order_by(
        "-created_at", "-id"
    )
    search = (request.GET.get("search") or "").strip()
    if search:
        query = Q(user__username__icontains=search)
        if search.isdigit():
            query |= Q(review_id=int(search))
        qs = qs.filter(query)
    page, page_size = get_page_params(request)
    rows, count, total_pages = paginate_list(qs, page, page_size)
    results = [
        {
            "id": vote.pk,
            "review": {
                "id": vote.review_id,
                "title": vote.review.title,
                "status": vote.review.status,
            },
            "user": {
                "id": str(vote.user_id),
                "username": vote.user.username,
            },
            "createdAt": iso(vote.created_at),
        }
        for vote in rows
    ]
    return JsonResponse(
        paged_payload(
            results,
            count=count,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )
    )
