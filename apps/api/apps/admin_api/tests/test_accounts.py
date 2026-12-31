"""Admin API superuser-only accounts and addresses tests."""

from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import Address, User

from .helpers import (
    add_group,
    make_customer,
    make_staff,
    make_superuser,
    patch_json,
    post_json,
)


class AccountsApiTests(TestCase):
    def setUp(self):
        self.superuser = make_superuser()
        self.customer = make_customer("customer")
        self.users_url = reverse("admin-api-users")
        self.groups_names = {"Catalog & Orders Staff", "Moderators"}

    def test_non_superuser_is_forbidden_even_with_permissions(self):
        staff = grant_all_accounts_perms(make_staff("pii"))
        self.client.force_login(staff)
        self.assertEqual(self.client.get(self.users_url).status_code, 403)
        detail = reverse("admin-api-user-detail", args=[self.superuser.pk])
        self.assertEqual(self.client.get(detail).status_code, 403)
        self.assertEqual(
            patch_json(self.client, detail, {"isStaff": False}).status_code, 403
        )
        addresses = reverse("admin-api-addresses")
        self.assertEqual(self.client.get(addresses).status_code, 403)
        self.assertEqual(
            post_json(
                self.client,
                addresses,
                {
                    "userId": str(self.customer.pk),
                    "street": "1 St",
                    "city": "Cairo",
                    "postalCode": "123",
                    "country": "US",
                },
            ).status_code,
            403,
        )

    def test_users_list_search_filters_and_detail(self):
        add_group(make_staff("ops"), "Catalog & Orders Staff")
        self.client.force_login(self.superuser)
        response = self.client.get(self.users_url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertGreaterEqual(data["count"], 3)
        rows = {row["username"]: row for row in data["results"]}
        self.assertEqual(rows["admin"]["groups"], [])

        filtered = self.client.get(self.users_url, {"search": "ops"}).json()
        self.assertEqual(filtered["count"], 1)
        self.assertEqual(filtered["results"][0]["username"], "ops")
        self.assertEqual(filtered["results"][0]["groups"][0]["name"], "Catalog & Orders Staff")

        staff_only = self.client.get(self.users_url, {"is_staff": "true"}).json()
        self.assertEqual(
            {row["username"] for row in staff_only["results"]}, {"ops", "admin"}
        )
        self.assertEqual(
            self.client.get(self.users_url, {"is_staff": "maybe"}).status_code, 400
        )

        detail_url = reverse("admin-api-user-detail", args=[self.customer.pk])
        detail = self.client.get(detail_url).json()
        self.assertEqual(detail["user"]["username"], "customer")
        self.assertEqual(
            {group["name"] for group in detail["groups"]}, self.groups_names
        )

    def test_patch_user_fields_groups_and_self_lockout(self):
        from django.contrib.auth.models import Group

        staff = add_group(make_staff("ops"), "Catalog & Orders Staff")
        ops_group_id = staff.groups.get().pk
        moderators = Group.objects.get(name="Moderators")
        detail_url = reverse("admin-api-user-detail", args=[staff.pk])
        self.client.force_login(self.superuser)
        response = patch_json(
            self.client,
            detail_url,
            {
                "email": "ops@example.org",
                "firstName": "Ops",
                "lastName": "Person",
                "isActive": False,
                "groupIds": [ops_group_id, moderators.pk],
            },
        )
        self.assertEqual(response.status_code, 200, response.content)
        staff.refresh_from_db()
        self.assertEqual(staff.email, "ops@example.org")
        self.assertEqual(staff.first_name, "Ops")
        self.assertFalse(staff.is_active)
        self.assertEqual(
            set(staff.groups.values_list("name", flat=True)),
            self.groups_names,
        )

        self.assertEqual(
            patch_json(self.client, detail_url, {"email": "bad"}).status_code, 400
        )
        self.assertEqual(
            patch_json(self.client, detail_url, {"isStaff": "yes"}).status_code, 400
        )
        self.assertEqual(
            patch_json(self.client, detail_url, {"groupIds": [999999]}).status_code,
            400,
        )
        self.assertEqual(
            patch_json(self.client, detail_url, {"groupIds": "not-list"}).status_code,
            400,
        )

        own_url = reverse("admin-api-user-detail", args=[self.superuser.pk])
        for payload, field in (
            ({"isStaff": False}, "isStaff"),
            ({"isActive": False}, "isActive"),
            ({"isSuperuser": False}, "isSuperuser"),
        ):
            response = patch_json(self.client, own_url, payload)
            self.assertEqual(response.status_code, 400, payload)
            self.assertIn(field, response.json()["fields"])
        self.superuser.refresh_from_db()
        self.assertTrue(self.superuser.is_staff)
        self.assertTrue(self.superuser.is_active)
        self.assertTrue(self.superuser.is_superuser)

        # Another superuser may demote a superuser as long as one remains.
        second = make_superuser("secondadmin")
        self.client.force_login(second)
        response = patch_json(self.client, own_url, {"isSuperuser": False})
        self.assertEqual(response.status_code, 200, response.content)
        self.superuser.refresh_from_db()
        self.assertFalse(self.superuser.is_superuser)

    def test_addresses_crud_defaults_and_validation(self):
        self.client.force_login(self.superuser)
        url = reverse("admin-api-addresses")
        payload = {
            "userId": str(self.customer.pk),
            "label": "Home",
            "street": "1 Book St",
            "city": "Cairo",
            "state": "Cairo",
            "postalCode": "12345",
            "country": "us",
            "isDefault": True,
        }
        response = post_json(self.client, url, payload)
        self.assertEqual(response.status_code, 201, response.content)
        address = response.json()["address"]
        self.assertEqual(address["country"], "US")
        self.assertEqual(address["countryName"], "United States of America")
        self.assertEqual(address["user"]["username"], "customer")
        address_id = address["id"]
        detail_url = reverse("admin-api-address-detail", args=[address_id])

        second = post_json(
            self.client,
            url,
            {
                **payload,
                "label": "Work",
                "street": "2 Shelf Rd",
                "isDefault": True,
            },
        )
        self.assertEqual(second.status_code, 201)
        second_id = second.json()["address"]["id"]
        first_detail = self.client.get(detail_url).json()["address"]
        self.assertFalse(first_detail["isDefault"])
        second_detail_url = reverse("admin-api-address-detail", args=[second_id])
        self.assertTrue(
            self.client.get(second_detail_url).json()["address"]["isDefault"]
        )

        listed = self.client.get(url, {"search": "Shelf"}).json()
        self.assertEqual(listed["count"], 1)
        self.assertEqual(listed["results"][0]["label"], "Work")

        response = patch_json(
            self.client, detail_url, {"city": "Alexandria", "isDefault": True}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["address"]["city"], "Alexandria")
        self.assertTrue(
            self.client.get(detail_url).json()["address"]["isDefault"]
        )
        self.assertFalse(
            self.client.get(second_detail_url).json()["address"]["isDefault"]
        )

        for bad_payload, field in (
            ({**payload, "country": "ZZ"}, "country"),
            ({**payload, "street": ""}, "street"),
            ({**payload, "userId": "nope"}, "userId"),
            ({**payload, "isDefault": "yes"}, "isDefault"),
            (
                {
                    key: value
                    for key, value in payload.items()
                    if key not in ("street", "city", "postalCode", "country", "userId")
                },
                "userId",
            ),
        ):
            response = post_json(self.client, url, bad_payload)
            self.assertEqual(response.status_code, 400, bad_payload)
            self.assertIn(field, response.json().get("fields", {}), bad_payload)

        self.assertEqual(self.client.delete(detail_url).status_code, 200)
        self.assertFalse(Address.objects.filter(pk=address_id).exists())


def grant_all_accounts_perms(user):
    from django.contrib.auth.models import Permission

    perms = Permission.objects.filter(content_type__app_label="accounts")
    user.user_permissions.add(*perms)
    return user
