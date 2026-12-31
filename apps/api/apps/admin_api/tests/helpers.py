"""Shared factories for admin API tests."""

import json
from decimal import Decimal
from io import StringIO

from django.contrib.auth.models import Group, Permission
from django.core.management import call_command
from django.db.models import F

from apps.accounts.models import User
from apps.catalog.enums import BookStatus
from apps.catalog.models import Book
from apps.orders.models import Order, OrderItem
from apps.reviews.enums import ReviewStatus
from apps.reviews.models import Review


def bootstrap_groups():
    call_command("bootstrap_admin_groups", stdout=StringIO())


def add_group(user, name):
    bootstrap_groups()
    user.groups.add(Group.objects.get(name=name))
    return user


def grant_perms(user, *codenames):
    perms = []
    for item in codenames:
        if "." in item:
            app_label, codename = item.split(".", 1)
            qs = Permission.objects.filter(
                content_type__app_label=app_label, codename=codename
            )
        else:
            qs = Permission.objects.filter(codename=item)
        perms.extend(qs)
    user.user_permissions.add(*perms)
    return user


def make_superuser(username="admin"):
    return User.objects.create_superuser(
        username=username,
        email=f"{username}@example.com",
        password="secret12345",
    )


def make_staff(username="staff", *codenames):
    user = User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password="secret12345",
        is_staff=True,
    )
    if codenames:
        grant_perms(user, *codenames)
    return user


def make_customer(username="reader"):
    return User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password="secret12345",
    )


def make_book(
    title="Test Book",
    *,
    stock=10,
    price="20.00",
    status=BookStatus.PUBLISHED,
    format="paperback",
    **kwargs,
):
    return Book.objects.create(
        title=title,
        stock=stock,
        price=Decimal(price) if price is not None else None,
        status=status,
        format=format,
        **kwargs,
    )


def make_order(
    *,
    status=Order.Status.PLACED,
    email="reader@example.com",
    book=None,
    quantity=1,
    user=None,
    total="20.00",
    decrement_stock=False,
):
    order = Order.objects.create(
        user=user,
        email=email,
        first_name="Ada",
        last_name="Lovelace",
        street="1 Book St",
        city="Cairo",
        postal_code="12345",
        country="United States",
        status=status,
        total_price=Decimal(total),
    )
    if book is not None or quantity:
        OrderItem.objects.create(
            order=order,
            book=book,
            quantity=quantity,
            unit_price=book.price if book is not None else Decimal("10.00"),
        )
    if book is not None and decrement_stock:
        Book.objects.filter(pk=book.pk).update(stock=F("stock") - quantity)
    return order


def make_review(
    book,
    user,
    *,
    status=ReviewStatus.PUBLISHED,
    rating=5,
    title="Great",
    body="A reader review with enough characters.",
):
    return Review.objects.create(
        book=book,
        user=user,
        rating=rating,
        title=title,
        body=body,
        status=status,
    )


def post_json(client, url, payload=None):
    return client.post(
        url,
        data=json.dumps(payload if payload is not None else {}),
        content_type="application/json",
    )


def patch_json(client, url, payload=None):
    return client.patch(
        url,
        data=json.dumps(payload if payload is not None else {}),
        content_type="application/json",
    )
