"""Tests for the server-side cart GraphQL API (apps/graphql/cart.py).

Covers authentication gating, stock caps, quantity updates, removal, clearing,
and the sign-in merge that folds a guest's localStorage bag into the cart.
"""

from decimal import Decimal
from types import SimpleNamespace

from django.test import TestCase

from apps.accounts.models import User
from apps.cart.models import Cart, CartItem
from apps.catalog.models import Book
from apps.graphql.api import schema


def make_user(username="reader"):
    return User.objects.create_user(
        username=username, email=f"{username}@example.com", password="pass12345"
    )


def make_book(stock, price="100.00", title="Test Book", format="paperback"):
    return Book.objects.create(
        title=title,
        stock=stock,
        price=Decimal(price),
        status="published",
        format=format,
    )


def run(query, variables=None, user=None):
    return schema.execute(
        query, variables=variables or {}, context=SimpleNamespace(user=user)
    )


CART_FIELDS = "cart { id items { quantity book { id } } }"
ADD = """
mutation($bookId: UUID!, $quantity: Int!) {
  cartAdd(bookId: $bookId, quantity: $quantity) { cart { id items { quantity book { id } } } }
}
"""
SET_QTY = """
mutation($bookId: UUID!, $quantity: Int!) {
  cartSetQuantity(bookId: $bookId, quantity: $quantity) { cart { id items { quantity book { id } } } }
}
"""
REMOVE = """
mutation($bookId: UUID!) {
  cartRemove(bookId: $bookId) { cart { id items { quantity book { id } } } }
}
"""
CLEAR = """
mutation { cartClear { ok } }
"""
MERGE = """
mutation($items: [CartMergeItem!]!) {
  cartMerge(items: $items) { cart { id items { quantity book { id } } } }
}
"""


def quantities(result):
    """Map book_id -> quantity from a cartAdd/cartSetQuantity result."""
    data = result.data
    if "cartAdd" in data:
        items = data["cartAdd"]["cart"]["items"]
    elif "cartSetQuantity" in data:
        items = data["cartSetQuantity"]["cart"]["items"]
    else:
        items = []
    return {i["book"]["id"]: i["quantity"] for i in (items or [])}


class CartQueryTests(TestCase):
    def test_guest_has_no_server_cart(self):
        result = run("query { " + CART_FIELDS + " }", user=None)
        self.assertIsNone(result.errors)
        self.assertIsNone(result.data["cart"])

    def test_signed_in_user_gets_a_cart(self):
        user = make_user()
        result = run("query { " + CART_FIELDS + " }", user=user)
        self.assertIsNone(result.errors)
        self.assertIsNotNone(result.data["cart"])
        self.assertEqual(result.data["cart"]["items"], [])


class CartMutationTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.book = make_book(stock=10)

    def test_requires_authentication(self):
        result = run(ADD, {"bookId": str(self.book.id), "quantity": 1}, user=None)
        self.assertIsNotNone(result.errors)
        self.assertEqual(CartItem.objects.count(), 0)

    def test_add_increments_quantity(self):
        run(ADD, {"bookId": str(self.book.id), "quantity": 2}, user=self.user)
        result = run(ADD, {"bookId": str(self.book.id), "quantity": 3}, user=self.user)
        self.assertIsNone(result.errors)
        self.assertEqual(quantities(result)[str(self.book.id)], 5)

    def test_add_caps_at_stock(self):
        result = run(ADD, {"bookId": str(self.book.id), "quantity": 99}, user=self.user)
        self.assertIsNotNone(result.errors)
        self.assertIn("Only 10 left", result.errors[0].message)
        self.assertEqual(CartItem.objects.count(), 0)

    def test_ebook_is_never_stock_limited_and_holds_one_licence(self):
        ebook = make_book(
            stock=0, price="50.00", title="Ebook", format="ebook"
        )
        result = run(
            ADD, {"bookId": str(ebook.id), "quantity": 3}, user=self.user
        )
        self.assertIsNone(result.errors, result.errors)
        self.assertEqual(quantities(result)[str(ebook.id)], 1)
        again = run(
            ADD, {"bookId": str(ebook.id), "quantity": 2}, user=self.user
        )
        self.assertIsNone(again.errors, again.errors)
        self.assertEqual(quantities(again)[str(ebook.id)], 1)
        merge = run(
            MERGE,
            {"items": [{"bookId": str(ebook.id), "quantity": 9}]},
            user=self.user,
        )
        self.assertIsNone(merge.errors, merge.errors)
        items = merge.data["cartMerge"]["cart"]["items"]
        self.assertEqual(items[0]["quantity"], 1)

    def test_set_quantity(self):
        run(ADD, {"bookId": str(self.book.id), "quantity": 1}, user=self.user)
        result = run(
            SET_QTY, {"bookId": str(self.book.id), "quantity": 4}, user=self.user
        )
        self.assertIsNone(result.errors)
        self.assertEqual(quantities(result)[str(self.book.id)], 4)

    def test_set_quantity_to_zero_removes_line(self):
        run(ADD, {"bookId": str(self.book.id), "quantity": 2}, user=self.user)
        result = run(
            SET_QTY, {"bookId": str(self.book.id), "quantity": 0}, user=self.user
        )
        self.assertIsNone(result.errors)
        self.assertEqual(CartItem.objects.count(), 0)

    def test_remove(self):
        run(ADD, {"bookId": str(self.book.id), "quantity": 2}, user=self.user)
        result = run(REMOVE, {"bookId": str(self.book.id)}, user=self.user)
        self.assertIsNone(result.errors)
        self.assertEqual(CartItem.objects.count(), 0)

    def test_clear(self):
        run(ADD, {"bookId": str(self.book.id), "quantity": 2}, user=self.user)
        result = run(CLEAR, user=self.user)
        self.assertIsNone(result.errors)
        self.assertTrue(result.data["cartClear"]["ok"])
        self.assertEqual(CartItem.objects.count(), 0)

    def test_one_cart_per_user(self):
        run(ADD, {"bookId": str(self.book.id), "quantity": 1}, user=self.user)
        run(ADD, {"bookId": str(self.book.id), "quantity": 1}, user=self.user)
        self.assertEqual(Cart.objects.filter(user=self.user).count(), 1)


class CartMergeTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.book = make_book(stock=10, title="Merge Book")

    def test_merge_adds_guest_items(self):
        result = run(
            MERGE,
            {"items": [{"bookId": str(self.book.id), "quantity": 2}]},
            user=self.user,
        )
        self.assertIsNone(result.errors)
        items = result.data["cartMerge"]["cart"]["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["quantity"], 2)

    def test_merge_sums_with_existing_line(self):
        run(ADD, {"bookId": str(self.book.id), "quantity": 3}, user=self.user)
        result = run(
            MERGE,
            {"items": [{"bookId": str(self.book.id), "quantity": 4}]},
            user=self.user,
        )
        items = result.data["cartMerge"]["cart"]["items"]
        self.assertEqual(items[0]["quantity"], 7)

    def test_merge_caps_at_stock(self):
        result = run(
            MERGE,
            {"items": [{"bookId": str(self.book.id), "quantity": 999}]},
            user=self.user,
        )
        self.assertIsNone(result.errors)
        items = result.data["cartMerge"]["cart"]["items"]
        self.assertEqual(items[0]["quantity"], 10)

    def test_merge_skips_unknown_books(self):
        import uuid

        result = run(
            MERGE,
            {"items": [{"bookId": str(uuid.uuid4()), "quantity": 1}]},
            user=self.user,
        )
        self.assertIsNone(result.errors)
        self.assertEqual(CartItem.objects.count(), 0)

    def test_merge_requires_authentication(self):
        result = run(
            MERGE,
            {"items": [{"bookId": str(self.book.id), "quantity": 1}]},
            user=None,
        )
        self.assertIsNotNone(result.errors)
