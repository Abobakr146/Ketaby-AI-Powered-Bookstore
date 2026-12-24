from decimal import Decimal

import graphene
from django.db import transaction
from django.db.models import F
from graphql import GraphQLError

from apps.catalog.models import Book
from apps.orders.models import Order, OrderItem
from apps.reviews.enums import ReviewStatus
from apps.reviews.models import Review

from .catalog.types import ReviewType
from .orders import OrderType

TAX_RATE = Decimal("0.08")


class OrderItemInput(graphene.InputObjectType):
    book_id = graphene.UUID(required=True)
    quantity = graphene.Int(required=True)


class CreateReview(graphene.Mutation):
    review = graphene.Field(ReviewType)

    class Arguments:
        book_id = graphene.UUID(required=True)
        rating = graphene.Int(required=True)
        title = graphene.String(required=True)
        body = graphene.String()

    @staticmethod
    def mutate(root, info, book_id, rating, title, body=None):
        user = getattr(info.context, "user", None)
        if not user or not user.is_authenticated:
            raise GraphQLError("Sign in to write a review.")
        if not 1 <= rating <= 5:
            raise GraphQLError("Rating must be between 1 and 5.")
        book = Book.objects.filter(id=book_id).first()
        if book is None:
            raise GraphQLError("Book not found.")
        review = Review.objects.create(
            book=book,
            user=user,
            rating=rating,
            title=title or book.title,
            body=body or "",
            status=ReviewStatus.PUBLISHED,
        )
        return CreateReview(review=review)


class CreateOrder(graphene.Mutation):
    order = graphene.Field(OrderType)

    class Arguments:
        email = graphene.String(required=True)
        first_name = graphene.String(required=True)
        last_name = graphene.String(required=True)
        street = graphene.String(required=True)
        city = graphene.String(required=True)
        postal_code = graphene.String(required=True)
        state = graphene.String(default_value="")
        country = graphene.String(default_value="United States")
        phone = graphene.String(default_value="")
        payment_method = graphene.String(default_value="card")
        promo_code = graphene.String(default_value="")
        items = graphene.List(OrderItemInput, required=True)

    @staticmethod
    @transaction.atomic
    def mutate(
        root, info, email, first_name, last_name, street, city, postal_code,
        state="", country="United States", phone="", payment_method="card",
        promo_code="", items=None,
    ):
        if not items:
            raise GraphQLError("Your bag is empty.")
        # Aggregate requested quantities per book. The storefront bag holds one
        # line per book, but stay correct if a book appears more than once.
        subtotal = Decimal("0")
        prepared = []
        requested = {}  # book_id -> {"book": Book, "qty": int}
        for item in items:
            book = Book.objects.filter(id=item["book_id"]).first()
            if book is None:
                raise GraphQLError(f"Book {item['book_id']} was not found.")
            quantity = max(1, int(item["quantity"]))
            unit_price = book.price if book.price is not None else Decimal("0")
            subtotal += unit_price * quantity
            prepared.append((book, quantity, unit_price))
            entry = requested.setdefault(book.id, {"book": book, "qty": 0})
            entry["qty"] += quantity

        # Friendly stock pre-check so the customer sees a useful message. The
        # authoritative reservation is the conditional decrement below (after the
        # order rows are written), so this only shapes the error text.
        for entry in requested.values():
            book = entry["book"]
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
        user = getattr(info.context, "user", None)
        order = Order.objects.create(
            user=user if user and user.is_authenticated else None,
            email=email,
            first_name=first_name,
            last_name=last_name,
            street=street,
            city=city,
            state=state or "",
            postal_code=postal_code,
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
        # Reserve stock atomically. The conditional filter only decrements when
        # enough stock remains; a zero rowcount means a concurrent checkout took
        # it first, so roll the whole transaction back.
        for entry in requested.values():
            book = entry["book"]
            updated = Book.objects.filter(
                id=book.id, stock__gte=entry["qty"]
            ).update(stock=F("stock") - entry["qty"])
            if updated == 0:
                raise GraphQLError(
                    f"Only {book.stock} left of '{book.title}'."
                    if book.stock > 0
                    else f"'{book.title}' is out of stock."
                )
        return CreateOrder(order=order)


class CatalogMutations:
    create_review = CreateReview.Field()
    create_order = CreateOrder.Field()
