from decimal import Decimal

import graphene
from django.db import IntegrityError, transaction
from django.db.models import F
from graphql import GraphQLError

from apps.catalog.models import Book
from apps.library.services.entitlements import (
    books_with_reader_assets,
    grant_for_order,
)
from apps.orders.models import Order, OrderItem
from apps.reviews.enums import ReviewStatus
from apps.reviews.models import Review, ReviewHelpfulVote
from apps.reviews.moderation import moderate_review_content

from .catalog.types import ReviewType
from .orders import OrderType

TAX_RATE = Decimal("0.08")
MIN_REVIEW_BODY_LENGTH = 10
MAX_REVIEW_BODY_LENGTH = 2000


class OrderItemInput(graphene.InputObjectType):
    book_id = graphene.UUID(required=True)
    quantity = graphene.Int(required=True)


def _require_user(info):
    user = getattr(info.context, "user", None)
    if not user or not user.is_authenticated:
        raise GraphQLError("Sign in to write a review.")
    return user


def _validate_review_fields(rating, title, body):
    if not 1 <= rating <= 5:
        raise GraphQLError("Rating must be between 1 and 5.")
    title = (title or "").strip()
    body = (body or "").strip()
    if len(title) > 127:
        raise GraphQLError("Review title must be 127 characters or fewer.")
    if len(body) < MIN_REVIEW_BODY_LENGTH:
        raise GraphQLError(
            f"Please write at least {MIN_REVIEW_BODY_LENGTH} characters."
        )
    if len(body) > MAX_REVIEW_BODY_LENGTH:
        raise GraphQLError(
            f"Review must be {MAX_REVIEW_BODY_LENGTH} characters or fewer."
        )
    return title, body


def _verified_purchase(user, book_id):
    return OrderItem.objects.filter(order__user=user, book_id=book_id).exists()


class CreateReview(graphene.Mutation):
    review = graphene.Field(ReviewType)

    class Arguments:
        book_id = graphene.UUID(required=True)
        rating = graphene.Int(required=True)
        title = graphene.String()
        body = graphene.String()

    @staticmethod
    def mutate(root, info, book_id, rating, title=None, body=None):
        user = _require_user(info)
        title, body = _validate_review_fields(rating, title, body)
        book = Book.objects.filter(id=book_id, status="published").first()
        if book is None:
            raise GraphQLError("Book not found.")
        if Review.objects.filter(user=user, book=book).exists():
            raise GraphQLError(
                "You already reviewed this book — edit your existing review."
            )
        moderation = moderate_review_content(title=title, body=body)
        try:
            with transaction.atomic():
                review = Review.objects.create(
                    book=book,
                    user=user,
                    rating=rating,
                    title=title,
                    body=body,
                    status=moderation.status,
                    moderation_reason=moderation.reason,
                    verified_purchase=_verified_purchase(user, book.id),
                )
        except IntegrityError:
            raise GraphQLError(
                "You already reviewed this book — edit your existing review."
            )
        return CreateReview(review=review)


class UpdateReview(graphene.Mutation):
    review = graphene.Field(ReviewType)

    class Arguments:
        review_id = graphene.ID(required=True)
        rating = graphene.Int(required=True)
        title = graphene.String()
        body = graphene.String()

    @staticmethod
    def mutate(root, info, review_id, rating, title=None, body=None):
        user = _require_user(info)
        title, body = _validate_review_fields(rating, title, body)
        try:
            review_id = int(review_id)
        except (TypeError, ValueError):
            raise GraphQLError("Invalid review ID.")
        review = Review.objects.filter(id=review_id, user=user).first()
        if review is None:
            raise GraphQLError("Review not found.")
        content_changed = review.title != title or review.body != body
        review.rating = rating
        review.title = title
        review.body = body
        update_fields = ["rating", "title", "body", "updated_at"]
        if content_changed:
            moderation = moderate_review_content(title=title, body=body)
            review.status = moderation.status
            review.moderation_reason = moderation.reason
            update_fields += ["status", "moderation_reason"]
        review.save(update_fields=update_fields)
        return UpdateReview(review=review)


class DeleteReview(graphene.Mutation):
    ok = graphene.Boolean(required=True)

    class Arguments:
        review_id = graphene.ID(required=True)

    @staticmethod
    def mutate(root, info, review_id):
        user = _require_user(info)
        try:
            review_id = int(review_id)
        except (TypeError, ValueError):
            raise GraphQLError("Invalid review ID.")
        deleted, _ = Review.objects.filter(id=review_id, user=user).delete()
        return DeleteReview(ok=deleted > 0)


class ReportReview(graphene.Mutation):
    """Pull a public review into the Django admin moderation queue."""

    ok = graphene.Boolean(required=True)

    class Arguments:
        review_id = graphene.ID(required=True)
        reason = graphene.String()

    @staticmethod
    def mutate(root, info, review_id, reason=None):
        _require_user(info)
        try:
            review_id = int(review_id)
        except (TypeError, ValueError):
            raise GraphQLError("Invalid review ID.")
        updated = Review.objects.filter(
            id=review_id, status=ReviewStatus.PUBLISHED
        ).update(
            status=ReviewStatus.PENDING,
            moderation_reason=(reason or "Reported by a reader")[:255],
        )
        return ReportReview(ok=updated > 0)


class ToggleReviewHelpful(graphene.Mutation):
    ok = graphene.Boolean(required=True)
    helpful_count = graphene.Int(required=True)
    marked_helpful = graphene.Boolean(required=True)

    class Arguments:
        review_id = graphene.ID(required=True)

    @staticmethod
    def mutate(root, info, review_id):
        user = _require_user(info)
        try:
            review_id = int(review_id)
        except (TypeError, ValueError):
            raise GraphQLError("Invalid review ID.")
        review = Review.objects.filter(
            id=review_id, status=ReviewStatus.PUBLISHED
        ).first()
        if review is None:
            raise GraphQLError("Review not found.")
        existing = ReviewHelpfulVote.objects.filter(
            review=review, user=user
        ).first()
        if existing:
            existing.delete()
            marked = False
        else:
            ReviewHelpfulVote.objects.get_or_create(review=review, user=user)
            marked = True
        return ToggleReviewHelpful(
            ok=True,
            helpful_count=ReviewHelpfulVote.objects.filter(review=review).count(),
            marked_helpful=marked,
        )


class CreateOrder(graphene.Mutation):
    order = graphene.Field(OrderType)

    class Arguments:
        email = graphene.String(required=True)
        first_name = graphene.String(required=True)
        last_name = graphene.String(required=True)
        # Ebooks need no shipping address; keep the fields optional for any
        # legacy physical orders and older clients.
        street = graphene.String(default_value="")
        city = graphene.String(default_value="")
        postal_code = graphene.String(default_value="")
        state = graphene.String(default_value="")
        country = graphene.String(default_value="United States")
        phone = graphene.String(default_value="")
        payment_method = graphene.String(default_value="card")
        promo_code = graphene.String(default_value="")
        items = graphene.List(OrderItemInput, required=True)

    @staticmethod
    @transaction.atomic
    def mutate(
        root, info, email, first_name, last_name, street="", city="",
        postal_code="", state="", country="United States", phone="",
        payment_method="card", promo_code="", items=None,
    ):
        if not items:
            raise GraphQLError("Your bag is empty.")
        # Aggregate requested quantities per book. Ebooks are personal
        # licences (one per book); physical formats keep quantity + stock rules.
        requested = {}  # book_id -> {"book": Book, "qty": int}
        for item in items:
            book = Book.objects.filter(id=item["book_id"]).first()
            if book is None:
                raise GraphQLError(f"Book {item['book_id']} was not found.")
            quantity = max(1, int(item["quantity"]))
            entry = requested.setdefault(book.id, {"book": book, "qty": 0})
            if book.is_ebook:
                entry["qty"] = 1
            else:
                entry["qty"] += quantity

        subtotal = Decimal("0")
        prepared = []
        for entry in requested.values():
            book = entry["book"]
            qty = entry["qty"]
            unit_price = book.price if book.price is not None else Decimal("0")
            subtotal += unit_price * qty
            prepared.append((book, qty, unit_price))

        # Digital purchases require an account so the purchase entitlement has
        # an owner and the ebook appears in their library. Legacy physical-only
        # orders keep working for guests. Checked server-side because the
        # checkout UI guard is only advisory.
        context_user = getattr(info.context, "user", None)
        signed_in_user = (
            context_user
            if context_user is not None
            and getattr(context_user, "is_authenticated", False)
            and getattr(context_user, "is_active", False)
            else None
        )
        has_ebook = any(entry["book"].is_ebook for entry in requested.values())
        if signed_in_user is None and (
            has_ebook
            or books_with_reader_assets(
                {entry["book"].id for entry in requested.values()}
            )
        ):
            raise GraphQLError("Sign in to purchase digital books.")

        # Ebooks are unlimited digital files: no stock check/reservation.
        # Legacy physical books keep their stock pre-check and atomic decrement.
        for entry in requested.values():
            book = entry["book"]
            if book.is_ebook:
                continue
            if book.stock < entry["qty"]:
                raise GraphQLError(
                    f"Only {book.stock} left of '{book.title}'."
                    if book.stock > 0
                    else f"'{book.title}' is out of stock."
                )

        # Server-side promo rule (mirrors the storefront): FOLIO10 = 10% off subtotal.
        discount_total = (
            (subtotal * Decimal("0.10")).quantize(Decimal("0.01"))
            if (promo_code or "").strip().upper() == "FOLIO10"
            else Decimal("0")
        )
        tax_total = (subtotal * TAX_RATE).quantize(Decimal("0.01"))
        order = Order.objects.create(
            user=signed_in_user,
            email=email,
            first_name=first_name,
            last_name=last_name,
            street=street or "",
            city=city or "",
            state=state or "",
            postal_code=postal_code or "",
            country=country or "United States",
            phone=phone or "",
            payment_method=payment_method or "card",
            subtotal=subtotal,
            discount_total=discount_total,
            tax_total=tax_total,
            total_price=subtotal - discount_total + tax_total,
        )
        OrderItem.objects.bulk_create(
            [
                OrderItem(order=order, book=book, quantity=qty, unit_price=unit_price)
                for book, qty, unit_price in prepared
            ]
        )
        # Reserve stock atomically for physical formats only. The conditional
        # filter only decrements when enough stock remains; a zero rowcount
        # means a concurrent checkout took it first, so roll the whole
        # transaction back.
        for entry in requested.values():
            book = entry["book"]
            if book.is_ebook:
                continue
            updated = Book.objects.filter(
                id=book.id, stock__gte=entry["qty"]
            ).update(stock=F("stock") - entry["qty"])
            if updated == 0:
                raise GraphQLError(
                    f"Only {book.stock} left of '{book.title}'."
                    if book.stock > 0
                    else f"'{book.title}' is out of stock."
                )
        # Same transaction as the order: signed-in digital orders receive
        # active purchase entitlements immediately so they appear in My library.
        grant_for_order(order)
        return CreateOrder(order=order)


class CatalogMutations:
    create_review = CreateReview.Field()
    update_review = UpdateReview.Field()
    delete_review = DeleteReview.Field()
    report_review = ReportReview.Field()
    toggle_review_helpful = ToggleReviewHelpful.Field()
    create_order = CreateOrder.Field()
