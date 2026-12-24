"""Tests for order creation, focused on inventory (stock) enforcement.

The `createOrder` mutation lives in apps/graphql/mutations.py; these tests
exercise it through the GraphQL schema directly (no HTTP/CSRF needed). They
cover the stock rules introduced with the inventory rollout:

  - stock is decremented when an order is placed,
  - an order requesting more units than available is rejected (stock intact),
  - out-of-stock books cannot be ordered,
  - duplicate line items for the same book are aggregated before checking.
"""

from decimal import Decimal
from types import SimpleNamespace

from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import User
from apps.catalog.models import Book
from apps.graphql.api import schema
from apps.orders.models import Order, OrderItem

MUTATION = """
mutation (
  $email: String!, $firstName: String!, $lastName: String!,
  $street: String!, $city: String!, $postalCode: String!,
  $items: [OrderItemInput!]!
) {
  createOrder(
    email: $email, firstName: $firstName, lastName: $lastName,
    street: $street, city: $city, postalCode: $postalCode, items: $items
  ) {
    order { id subtotal discountTotal taxTotal totalPrice status itemCount }
  }
}
"""

BASE_VARIABLES = {
    "email": "reader@example.com",
    "firstName": "Ada",
    "lastName": "Lovelace",
    "street": "12 Book St",
    "city": "Cairo",
    "postalCode": "12345",
}


def make_book(stock, price="100.00", title="Test Book"):
    return Book.objects.create(
        title=title,
        stock=stock,
        price=Decimal(price),
        status="published",
    )


def run_create_order(items):
    variables = dict(BASE_VARIABLES, items=items)
    # A bare context has no `user`, so the mutation records a guest order.
    return schema.execute(MUTATION, variables=variables, context=SimpleNamespace())


class CreateOrderStockTests(TestCase):
    def test_decrements_stock_on_success(self):
        book = make_book(stock=10)
        result = run_create_order([{"bookId": str(book.id), "quantity": 3}])
        self.assertIsNone(result.errors)
        book.refresh_from_db()
        self.assertEqual(book.stock, 7)
        self.assertEqual(Order.objects.count(), 1)

    def test_totals_are_computed_server_side(self):
        book = make_book(stock=5, price="200.00")
        result = run_create_order([{"bookId": str(book.id), "quantity": 2}])
        order = result.data["createOrder"]["order"]
        # subtotal 400.00, no promo, 8% tax = 32.00, total 432.00
        self.assertEqual(Decimal(order["subtotal"]), Decimal("400.00"))
        self.assertEqual(Decimal(order["discountTotal"]), Decimal("0.00"))
        self.assertEqual(Decimal(order["taxTotal"]), Decimal("32.00"))
        self.assertEqual(Decimal(order["totalPrice"]), Decimal("432.00"))
        self.assertEqual(order["itemCount"], 1)

    def test_rejects_insufficient_stock_and_leaves_it_intact(self):
        book = make_book(stock=2)
        result = run_create_order([{"bookId": str(book.id), "quantity": 5}])
        self.assertIsNotNone(result.errors)
        self.assertIn("Only 2 left", result.errors[0].message)
        book.refresh_from_db()
        self.assertEqual(book.stock, 2)
        self.assertEqual(Order.objects.count(), 0)

    def test_rejects_out_of_stock(self):
        book = make_book(stock=0)
        result = run_create_order([{"bookId": str(book.id), "quantity": 1}])
        self.assertIsNotNone(result.errors)
        self.assertIn("out of stock", result.errors[0].message)
        self.assertEqual(Order.objects.count(), 0)

    def test_aggregates_duplicate_lines_before_checking_stock(self):
        book = make_book(stock=4)
        result = run_create_order(
            [
                {"bookId": str(book.id), "quantity": 3},
                {"bookId": str(book.id), "quantity": 2},
            ]
        )
        # 3 + 2 = 5 requested but only 4 in stock -> rejected.
        self.assertIsNotNone(result.errors)
        book.refresh_from_db()
        self.assertEqual(book.stock, 4)
        self.assertEqual(Order.objects.count(), 0)

    def test_exact_stock_is_allowed(self):
        book = make_book(stock=4)
        result = run_create_order([{"bookId": str(book.id), "quantity": 4}])
        self.assertIsNone(result.errors)
        book.refresh_from_db()
        self.assertEqual(book.stock, 0)

    def test_multiple_books_reserve_independently(self):
        a = make_book(stock=3, title="A")
        b = make_book(stock=1, title="B")
        result = run_create_order(
            [
                {"bookId": str(a.id), "quantity": 2},
                {"bookId": str(b.id), "quantity": 1},
            ]
        )
        self.assertIsNone(result.errors)
        a.refresh_from_db()
        b.refresh_from_db()
        self.assertEqual(a.stock, 1)
        self.assertEqual(b.stock, 0)

    def test_unknown_book_is_rejected(self):
        import uuid

        result = run_create_order([{"bookId": str(uuid.uuid4()), "quantity": 1}])
        self.assertIsNotNone(result.errors)
        self.assertEqual(Order.objects.count(), 0)


# --- Order visibility (myOrders / order) — see apps/graphql/orders.py ---

MY_ORDERS_QUERY = """
query {
  myOrders {
    id status totalPrice itemCount createdAt
    items { id quantity unitPrice book { id title } }
  }
}
"""

ORDER_QUERY = """
query ($id: Int!) {
  order(id: $id) {
    id status totalPrice itemCount
    items { id quantity unitPrice book { id title } }
  }
}
"""


def make_user(username="reader"):
    return User.objects.create_user(
        username=username, email=f"{username}@example.com", password="testpass12345"
    )


def make_order(user, book, quantity=1, created_at=None):
    order = Order.objects.create(
        user=user,
        email=user.email if user else "guest@example.com",
        first_name="Ada",
        last_name="Lovelace",
        street="12 Book St",
        city="Cairo",
        postal_code="12345",
    )
    OrderItem.objects.create(
        order=order, book=book, quantity=quantity, unit_price=book.price
    )
    if created_at is not None:
        Order.objects.filter(pk=order.pk).update(created_at=created_at)
    return order


class OrderVisibilityTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.other = make_user("other")
        self.book = make_book(stock=10)

    def test_my_orders_null_for_guests(self):
        result = schema.execute(MY_ORDERS_QUERY, context=SimpleNamespace())
        self.assertIsNone(result.errors)
        self.assertIsNone(result.data["myOrders"])

    def test_my_orders_lists_users_orders_newest_first(self):
        older = make_order(
            self.user, self.book, quantity=1,
            created_at=timezone.now() - timezone.timedelta(days=2),
        )
        newer = make_order(
            self.user, self.book, quantity=2,
            created_at=timezone.now() - timezone.timedelta(hours=1),
        )
        # Another user's order must not leak in.
        make_order(self.other, self.book, quantity=1)

        result = schema.execute(
            MY_ORDERS_QUERY, context=SimpleNamespace(user=self.user)
        )
        self.assertIsNone(result.errors)
        orders = result.data["myOrders"]
        self.assertEqual([o["id"] for o in orders], [str(newer.id), str(older.id)])
        self.assertEqual(orders[0]["itemCount"], 1)

    def test_my_orders_includes_line_items(self):
        make_order(self.user, self.book, quantity=3)
        result = schema.execute(
            MY_ORDERS_QUERY, context=SimpleNamespace(user=self.user)
        )
        items = result.data["myOrders"][0]["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["quantity"], 3)
        self.assertEqual(items[0]["book"]["title"], self.book.title)

    def test_order_requires_auth(self):
        order = make_order(self.user, self.book)
        result = schema.execute(
            ORDER_QUERY, variables={"id": order.id}, context=SimpleNamespace()
        )
        self.assertIsNotNone(result.errors)
        self.assertIn("Sign in", result.errors[0].message)

    def test_order_denied_for_other_user(self):
        order = make_order(self.user, self.book)
        result = schema.execute(
            ORDER_QUERY,
            variables={"id": order.id},
            context=SimpleNamespace(user=self.other),
        )
        self.assertIsNotNone(result.errors)
        self.assertIn("not found", result.errors[0].message.lower())

    def test_order_visible_to_owner(self):
        order = make_order(self.user, self.book, quantity=2)
        result = schema.execute(
            ORDER_QUERY,
            variables={"id": order.id},
            context=SimpleNamespace(user=self.user),
        )
        self.assertIsNone(result.errors)
        data = result.data["order"]
        self.assertEqual(data["id"], str(order.id))
        self.assertEqual(data["itemCount"], 1)
        self.assertEqual(data["items"][0]["quantity"], 2)

    def test_missing_order_is_not_found(self):
        result = schema.execute(
            ORDER_QUERY,
            variables={"id": 999999},
            context=SimpleNamespace(user=self.user),
        )
        self.assertIsNotNone(result.errors)
        self.assertIn("not found", result.errors[0].message.lower())
