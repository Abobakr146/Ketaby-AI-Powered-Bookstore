"""Order visibility for customers (apps/orders).

`myOrders` lists the signed-in user's orders, newest first; `order(id)` returns
a single order, owner-only. Guest orders (placed without signing in) have no
user attached, so they never appear here — the storefront shows the confirmation
once at checkout instead.

The `OrderType` here is shared with the `createOrder` mutation (imported in
apps/graphql/mutations.py), so both return the same shape.
"""

import graphene
from graphene_django import DjangoObjectType
from graphql import GraphQLError

from apps.orders.models import Order, OrderItem

from .catalog.types import BookType


class OrderItemType(DjangoObjectType):
    book = graphene.Field(BookType)

    class Meta:
        model = OrderItem
        fields = ("id", "quantity", "unit_price")


class OrderType(DjangoObjectType):
    item_count = graphene.Int(required=True)
    items = graphene.List(OrderItemType)

    def resolve_items(self, info):
        items = list(self.items.select_related("book").all())
        books = [item.book for item in items if item.book is not None]
        if books:
            # Batch viewer access flags for all ordered books (avoids one
            # access query per line when the storefront asks for readerAccess).
            from .reader import attach_reader_access

            attach_reader_access(books, getattr(info.context, "user", None))
        return items

    def resolve_item_count(self, info):
        return self.items.count()

    class Meta:
        model = Order
        fields = (
            "id",
            "email",
            "first_name",
            "last_name",
            "street",
            "city",
            "state",
            "postal_code",
            "country",
            "phone",
            "payment_method",
            "subtotal",
            "discount_total",
            "tax_total",
            "total_price",
            "status",
            "created_at",
            "item_count",
            "items",
        )


def _require_user(info):
    user = getattr(info.context, "user", None)
    if not user or not user.is_authenticated:
        raise GraphQLError("Sign in to view your orders.")
    return user


class OrderQueries:
    my_orders = graphene.List(OrderType)
    # Order.id is an auto-increment integer (Book.id is a UUID).
    order = graphene.Field(OrderType, id=graphene.Int(required=True))

    @staticmethod
    def resolve_my_orders(root, info):
        # Guests have no server-side history; the storefront hides the section.
        user = getattr(info.context, "user", None)
        if not user or not user.is_authenticated:
            return None
        return (
            Order.objects.filter(user=user)
            .prefetch_related("items__book")
            .order_by("-created_at", "-id")
        )

    @staticmethod
    def resolve_order(root, info, id):
        user = _require_user(info)
        order = (
            Order.objects.filter(id=id)
            .prefetch_related("items__book")
            .first()
        )
        if order is None or order.user_id != user.id:
            # Same message for missing and foreign: don't leak existence.
            raise GraphQLError("Order not found.")
        return order
