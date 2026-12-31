"""Tests for order creation: stock enforcement and the FOLIO10 promo rule.

The `createOrder` mutation lives in apps/graphql/mutations.py; these tests
exercise it through the GraphQL schema directly (no HTTP/CSRF needed). They
cover the stock rules introduced with the inventory rollout:

  - stock is decremented when an order is placed,
  - an order requesting more units than available is rejected (stock intact),
  - out-of-stock books cannot be ordered,
  - duplicate line items for the same book are aggregated before checking,

and the server-side promo contract the storefront bag preview must mirror:

  - FOLIO10 (case-insensitive, trimmed) takes 10% off the subtotal,
  - any other promo code is ignored.
"""

from decimal import Decimal
from types import SimpleNamespace

from django.contrib import admin
from django.contrib.admin.models import CHANGE, LogEntry
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.catalog.models import Book
from apps.graphql.api import schema
from apps.orders.models import Order, OrderItem
from apps.orders.services import InvalidOrderTransition, transition_order

MUTATION = """
mutation (
  $email: String!, $firstName: String!, $lastName: String!,
  $street: String!, $city: String!, $postalCode: String!,
  $promoCode: String, $items: [OrderItemInput!]!
) {
  createOrder(
    email: $email, firstName: $firstName, lastName: $lastName,
    street: $street, city: $city, postalCode: $postalCode,
    promoCode: $promoCode, items: $items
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


def make_book(stock, price="100.00", title="Test Book", format="paperback"):
    return Book.objects.create(
        title=title,
        stock=stock,
        price=Decimal(price),
        status="published",
        format=format,
    )


def run_create_order(items, promo_code=None):
    variables = dict(BASE_VARIABLES, items=items)
    if promo_code is not None:
        variables["promoCode"] = promo_code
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


class CreateOrderEbookTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.book = make_book(stock=0, price="100.00", format="ebook")

    def test_ebook_order_requires_sign_in(self):
        result = run_create_order([{"bookId": str(self.book.id), "quantity": 1}])
        self.assertIsNotNone(result.errors)
        self.assertIn("Sign in to purchase digital books", result.errors[0].message)
        self.assertEqual(Order.objects.count(), 0)

    def test_signed_in_ebook_order_ignores_stock_and_caps_quantity(self):
        result = schema.execute(
            MUTATION,
            variables=dict(
                BASE_VARIABLES,
                items=[{"bookId": str(self.book.id), "quantity": 4}],
            ),
            context=SimpleNamespace(user=self.user),
        )
        self.assertIsNone(result.errors, result.errors)
        order = result.data["createOrder"]["order"]
        self.assertEqual(Decimal(order["subtotal"]), Decimal("100.00"))
        self.assertEqual(OrderItem.objects.get().quantity, 1)
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 0)

    def test_signed_in_ebook_order_succeeds_without_address(self):
        mutation = """
        mutation ($items: [OrderItemInput!]!) {
          createOrder(
            email: "reader@example.com", firstName: "Ada", lastName: "Lovelace",
            items: $items
          ) {
            order { id itemCount }
          }
        }
        """
        result = schema.execute(
            mutation,
            variables={"items": [{"bookId": str(self.book.id), "quantity": 1}]},
            context=SimpleNamespace(user=self.user),
        )
        self.assertIsNone(result.errors, result.errors)
        order = Order.objects.get()
        self.assertEqual(order.street, "")
        self.assertEqual(order.city, "")
        self.assertEqual(order.postal_code, "")


class CreateOrderPromoTests(TestCase):
    def test_folio10_applies_ten_percent_off_subtotal(self):
        book = make_book(stock=5, price="200.00")
        result = run_create_order(
            [{"bookId": str(book.id), "quantity": 2}], promo_code="  folio10  "
        )
        self.assertIsNone(result.errors)
        order = result.data["createOrder"]["order"]
        # subtotal 400.00, 10% promo = 40.00, 8% tax on subtotal = 32.00
        self.assertEqual(Decimal(order["subtotal"]), Decimal("400.00"))
        self.assertEqual(Decimal(order["discountTotal"]), Decimal("40.00"))
        self.assertEqual(Decimal(order["taxTotal"]), Decimal("32.00"))
        self.assertEqual(Decimal(order["totalPrice"]), Decimal("392.00"))

    def test_unknown_promo_code_is_ignored(self):
        book = make_book(stock=5, price="200.00")
        result = run_create_order(
            [{"bookId": str(book.id), "quantity": 2}], promo_code="READER20"
        )
        self.assertIsNone(result.errors)
        order = result.data["createOrder"]["order"]
        self.assertEqual(Decimal(order["discountTotal"]), Decimal("0.00"))
        self.assertEqual(Decimal(order["totalPrice"]), Decimal("432.00"))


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


# --- Admin fulfillment: status transitions + stock restoration --------------


class OrderTransitionServiceTests(TestCase):
    def setUp(self):
        self.book = make_book(stock=10, title="Restockable")

    def test_cancel_restores_stock_and_is_not_repeatable(self):
        result = run_create_order([{"bookId": str(self.book.id), "quantity": 3}])
        self.assertIsNone(result.errors)
        order = Order.objects.get()
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 7)

        transition_order(order, Order.Status.CANCELLED)
        order.refresh_from_db()
        self.book.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(self.book.stock, 10)

        with self.assertRaises(InvalidOrderTransition):
            transition_order(order, Order.Status.CANCELLED)
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 10)

    def test_restores_each_line_item(self):
        other = make_book(stock=2, title="Second")
        result = run_create_order(
            [
                {"bookId": str(self.book.id), "quantity": 3},
                {"bookId": str(other.id), "quantity": 2},
            ]
        )
        self.assertIsNone(result.errors)
        order = Order.objects.get()
        transition_order(order, Order.Status.CANCELLED)
        self.book.refresh_from_db()
        other.refresh_from_db()
        self.assertEqual(self.book.stock, 10)
        self.assertEqual(other.stock, 2)

    def test_fulfilled_order_cannot_be_cancelled(self):
        order = make_order(make_user(), self.book, quantity=2)
        transition_order(order, Order.Status.FULFILLED)
        with self.assertRaises(InvalidOrderTransition):
            transition_order(order, Order.Status.CANCELLED)
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 10)

    def test_pending_cannot_jump_to_fulfilled(self):
        order = make_order(make_user(), self.book, quantity=1)
        order.status = Order.Status.PENDING
        order.save(update_fields=["status"])
        with self.assertRaises(InvalidOrderTransition):
            transition_order(order, Order.Status.FULFILLED)
        transition_order(order, Order.Status.PLACED)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PLACED)

    def test_cancel_skips_deleted_book(self):
        order = make_order(make_user(), self.book, quantity=2)
        self.book.delete()
        request = RequestFactory().post("/admin/orders/order/")
        # Should not raise even though OrderItem.book is now NULL.
        transition_order(order, Order.Status.CANCELLED, request=request)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)

    def test_unknown_status_rejected(self):
        order = make_order(make_user(), self.book)
        with self.assertRaises(InvalidOrderTransition):
            transition_order(order, "shipped")

    def test_logs_change_with_actor_and_reason(self):
        actor = User.objects.create_superuser(
            username="admin", email="admin@example.com", password="secret12345"
        )
        order = make_order(make_user(), self.book, quantity=2)
        request = RequestFactory().post("/admin/orders/order/")
        request.user = actor
        transition_order(
            order, Order.Status.CANCELLED, request=request, reason="Customer request"
        )
        entry = LogEntry.objects.get()
        self.assertEqual(entry.user, actor)
        self.assertEqual(entry.action_flag, CHANGE)
        self.assertEqual(entry.object_id, str(order.pk))
        self.assertIn("Customer request", entry.change_message)


class OrderAdminTests(TestCase):
    def setUp(self):
        self.book = make_book(stock=10, title="Admin Book")
        self.superuser = User.objects.create_superuser(
            username="admin", email="admin@example.com", password="secret12345"
        )
        self.client.force_login(self.superuser)
        self.changelist_url = reverse("admin:orders_order_changelist")

    def test_cancel_and_restock_action_restores_stock(self):
        # Decrement as a real checkout would.
        result = run_create_order([{"bookId": str(self.book.id), "quantity": 3}])
        self.assertIsNone(result.errors)
        order = Order.objects.get()
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 7)

        response = self.client.post(
            self.changelist_url,
            {"action": "cancel_and_restock", "_selected_action": [str(order.pk)]},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        order.refresh_from_db()
        self.book.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(self.book.stock, 10)
        self.assertTrue(
            LogEntry.objects.filter(object_id=str(order.pk), action_flag=CHANGE).exists()
        )

    def test_mark_fulfilled_action_updates_status(self):
        order = make_order(make_user(), self.book, quantity=1)
        response = self.client.post(
            self.changelist_url,
            {"action": "mark_fulfilled", "_selected_action": [str(order.pk)]},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.FULFILLED)

    def test_change_form_rejects_illegal_transition(self):
        order = make_order(make_user(), self.book, quantity=1)
        order.status = Order.Status.PENDING
        order.save(update_fields=["status"])
        url = reverse("admin:orders_order_change", args=[order.pk])
        response = self.client.post(
            url,
            {
                "status": Order.Status.FULFILLED,
                "items-TOTAL_FORMS": "0",
                "items-INITIAL_FORMS": "0",
                "items-MIN_NUM_FORMS": "0",
                "items-MAX_NUM_FORMS": "1000",
            },
        )
        self.assertEqual(response.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertIn("Cannot change status", response.content.decode())

    def test_change_form_cancel_restores_stock(self):
        result = run_create_order([{"bookId": str(self.book.id), "quantity": 2}])
        self.assertIsNone(result.errors)
        order = Order.objects.get()
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 8)
        items = order.items.all()
        url = reverse("admin:orders_order_change", args=[order.pk])
        response = self.client.post(
            url,
            {
                "status": Order.Status.CANCELLED,
                "items-TOTAL_FORMS": str(items.count()),
                "items-INITIAL_FORMS": str(items.count()),
                "items-MIN_NUM_FORMS": "0",
                "items-MAX_NUM_FORMS": "1000",
                **{
                    f"items-{i}-{field}": (
                        order.pk if field == "order" else getattr(item, field)
                    )
                    for i, item in enumerate(items)
                    for field in ("id", "order", "book", "quantity", "unit_price")
                },
            },
        )
        self.assertEqual(response.status_code, 302)
        order.refresh_from_db()
        self.book.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(self.book.stock, 10)

    def test_bulk_action_requires_change_permission(self):
        staff = User.objects.create_user(
            username="viewer", email="viewer@example.com", password="secret12345",
            is_staff=True,
        )
        from django.contrib.auth.models import Permission

        staff.user_permissions.add(
            Permission.objects.get(codename="view_order"),
            Permission.objects.get(codename="view_orderitem"),
        )
        self.client.force_login(staff)
        order = make_order(make_user(), self.book, quantity=1)
        response = self.client.post(
            self.changelist_url,
            {"action": "cancel_and_restock", "_selected_action": [str(order.pk)]},
        )
        self.assertEqual(response.status_code, 403)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PLACED)

    def test_delete_restricted_to_superusers(self):
        staff = User.objects.create_superuser(
            username="staffadmin", email="staff@example.com", password="secret12345"
        )
        staff.is_superuser = False
        staff.save(update_fields=["is_superuser"])
        request = RequestFactory().post(self.changelist_url)
        request.user = staff
        self.assertFalse(admin.site._registry[Order].has_delete_permission(request))
        superuser_request = RequestFactory().post(self.changelist_url)
        superuser_request.user = self.superuser
        self.assertTrue(
            admin.site._registry[Order].has_delete_permission(superuser_request)
        )

