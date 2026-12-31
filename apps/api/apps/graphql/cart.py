"""Server-side cart for authenticated customers (apps/cart).

Guests keep their bag in localStorage (see apps/web StoreContext); this module
persists the cart on the server so it survives across sessions/devices and can
be validated before checkout. On sign-in the storefront merges the guest bag
into the server cart via `cartMerge`.

Stock is checked here as a UX guard (don't let the cart hold more than
exists), but the authoritative reservation happens in `createOrder`.
"""

import graphene
from django.db import transaction
from graphene_django import DjangoObjectType
from graphql import GraphQLError

from apps.cart.models import Cart, CartItem
from apps.catalog.models import Book

from .catalog.types import BookType


def _require_user(info):
    user = getattr(info.context, "user", None)
    if not user or not user.is_authenticated:
        raise GraphQLError("Sign in to use your cart.")
    return user


def _get_cart(user):
    cart, _created = Cart.objects.get_or_create(user=user)
    return cart


class CartItemType(DjangoObjectType):
    book = graphene.Field(BookType)

    class Meta:
        model = CartItem
        fields = ("id", "quantity")


class CartType(DjangoObjectType):
    items = graphene.List(CartItemType)

    def resolve_items(self, info):
        return self.items.select_related("book").all()

    class Meta:
        model = Cart
        fields = ("id",)


class CartQueries:
    cart = graphene.Field(CartType)

    @staticmethod
    def resolve_cart(root, info):
        # Guests have no server cart; the storefront falls back to localStorage.
        user = getattr(info.context, "user", None)
        if not user or not user.is_authenticated:
            return None
        return _get_cart(user)


def _set_quantity(cart, book, quantity):
    """Set the cart line for `book` to `quantity`.

    Ebooks are one personal licence per book and are never stock-limited.
    Physical formats keep the stock cap. `quantity <= 0` removes the line.
    """
    item = CartItem.objects.filter(cart=cart, book=book).first()
    if quantity <= 0:
        if item:
            item.delete()
        return None
    if book.is_ebook:
        quantity = 1
    else:
        stock = book.stock if book.stock is not None else 0
        if quantity > stock:
            raise GraphQLError(
                f"Only {stock} left of '{book.title}'."
                if stock > 0
                else f"'{book.title}' is out of stock."
            )
    if item:
        item.quantity = quantity
        item.save(update_fields=["quantity"])
    else:
        item = CartItem.objects.create(cart=cart, book=book, quantity=quantity)
    return item


class CartAdd(graphene.Mutation):
    cart = graphene.Field(CartType)

    class Arguments:
        book_id = graphene.UUID(required=True)
        quantity = graphene.Int(required=True, default_value=1)

    @staticmethod
    @transaction.atomic
    def mutate(root, info, book_id, quantity=1):
        user = _require_user(info)
        cart = _get_cart(user)
        book = Book.objects.filter(id=book_id).first()
        if book is None:
            raise GraphQLError("Book not found.")
        existing = CartItem.objects.filter(cart=cart, book=book).first()
        current = existing.quantity if existing else 0
        _set_quantity(cart, book, current + max(1, int(quantity)))
        return CartAdd(cart=cart)


class CartSetQuantity(graphene.Mutation):
    cart = graphene.Field(CartType)

    class Arguments:
        book_id = graphene.UUID(required=True)
        quantity = graphene.Int(required=True)

    @staticmethod
    @transaction.atomic
    def mutate(root, info, book_id, quantity):
        user = _require_user(info)
        cart = _get_cart(user)
        book = Book.objects.filter(id=book_id).first()
        if book is None:
            raise GraphQLError("Book not found.")
        _set_quantity(cart, book, int(quantity))
        return CartSetQuantity(cart=cart)


class CartRemove(graphene.Mutation):
    cart = graphene.Field(CartType)

    class Arguments:
        book_id = graphene.UUID(required=True)

    @staticmethod
    def mutate(root, info, book_id):
        user = _require_user(info)
        cart = _get_cart(user)
        CartItem.objects.filter(cart=cart, book_id=book_id).delete()
        return CartRemove(cart=cart)


class CartClear(graphene.Mutation):
    ok = graphene.Boolean(required=True)

    @staticmethod
    def mutate(root, info):
        user = _require_user(info)
        cart = _get_cart(user)
        cart.items.all().delete()
        return CartClear(ok=True)


class CartMergeItem(graphene.InputObjectType):
    book_id = graphene.UUID(required=True)
    quantity = graphene.Int(required=True, default_value=1)


class CartMerge(graphene.Mutation):
    """Merge guest bag items into the server cart (used right after sign-in).

    Quantities are summed with any existing line and capped at available stock.
    """

    cart = graphene.Field(CartType)

    class Arguments:
        items = graphene.List(CartMergeItem, required=True)

    @staticmethod
    @transaction.atomic
    def mutate(root, info, items):
        user = _require_user(info)
        cart = _get_cart(user)
        for item in items or []:
            book = Book.objects.filter(id=item["book_id"]).first()
            if book is None:
                continue  # skip unknown books rather than failing the merge
            existing = CartItem.objects.filter(cart=cart, book=book).first()
            current = existing.quantity if existing else 0
            target = current + max(1, int(item["quantity"]))
            if not book.is_ebook:
                stock = book.stock if book.stock is not None else 0
                target = min(target, stock)  # cap at stock, silently
            _set_quantity(cart, book, target)
        return CartMerge(cart=cart)


class CartMutations:
    cart_add = CartAdd.Field()
    cart_set_quantity = CartSetQuantity.Field()
    cart_remove = CartRemove.Field()
    cart_clear = CartClear.Field()
    cart_merge = CartMerge.Field()
