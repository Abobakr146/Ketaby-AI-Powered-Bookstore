"""Admin API catalog, bulk action, and taxonomy tests."""

from decimal import Decimal

from django.contrib.admin.models import CHANGE, LogEntry
from django.test import TestCase
from django.urls import reverse

from apps.catalog.enums import BookStatus
from apps.catalog.models import Author, Book, Category, Publisher
from apps.core.models import Language

from .helpers import (
    add_group,
    grant_perms,
    make_book,
    make_customer,
    make_staff,
    make_superuser,
    patch_json,
    post_json,
)


class CatalogApiTestCase(TestCase):
    def setUp(self):
        self.superuser = make_superuser()
        self.staff = add_group(make_staff("staff"), "Catalog & Orders Staff")
        self.viewer = grant_perms(make_staff("viewer"), "catalog.view_book")
        self.reader = make_customer()
        self.out = make_book("Out Book", stock=0)
        self.low = make_book("Low Book", stock=5)
        self.in_stock = make_book("In Stock Book", stock=6)
        self.no_price = make_book("Unpriced Book", stock=3, price=None, status="draft")


class BookListApiTests(CatalogApiTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.superuser)
        self.url = reverse("admin-api-books")

    def _titles(self, params=None):
        response = self.client.get(self.url, params or {})
        self.assertEqual(response.status_code, 200)
        return [row["title"] for row in response.json()["results"]]

    def test_low_stock_and_price_filters(self):
        self.assertEqual(self._titles({"stock_level": "out"}), ["Out Book"])
        self.assertEqual(
            set(self._titles({"stock_level": "low"})),
            {"Low Book", "Unpriced Book"},
        )
        self.assertEqual(self._titles({"stock_level": "in"}), ["In Stock Book"])
        self.assertEqual(
            set(self._titles({"stock_level": "all_low"})),
            {"Out Book", "Low Book", "Unpriced Book"},
        )
        self.assertEqual(
            self._titles({"price_state": "missing"}), ["Unpriced Book"]
        )
        self.assertEqual(
            set(self._titles({"price_state": "priced"})),
            {"Out Book", "Low Book", "In Stock Book"},
        )
        self.assertEqual(self._titles({"status": "draft"}), ["Unpriced Book"])

    def test_search_by_author_and_publisher_deduplicates(self):
        author = Author.objects.create(name="Ada Byron")
        publisher = Publisher.objects.create(name="Analytical Press")
        self.low.author.add(author)
        self.low.publisher = publisher
        self.low.save()
        response = self.client.get(self.url, {"search": "Ada Byron"})
        data = response.json()
        self.assertEqual(data["count"], 1)
        self.assertEqual([row["title"] for row in data["results"]], ["Low Book"])
        response = self.client.get(self.url, {"search": "Analytical Press"})
        self.assertEqual(response.json()["count"], 1)

    def test_list_pagination_sort_and_validation(self):
        response = self.client.get(
            self.url, {"page_size": 2, "sort": "title"}
        )
        data = response.json()
        self.assertEqual(data["count"], 4)
        self.assertEqual(data["pageSize"], 2)
        self.assertEqual(data["totalPages"], 2)
        self.assertEqual(
            [row["title"] for row in data["results"]],
            ["In Stock Book", "Low Book"],
        )
        page2 = self.client.get(
            self.url, {"page_size": 2, "sort": "title", "page": 2}
        ).json()
        self.assertEqual(
            [row["title"] for row in page2["results"]],
            ["Out Book", "Unpriced Book"],
        )
        # Out-of-range page returns an empty page, not an error.
        empty = self.client.get(self.url, {"page": 99}).json()
        self.assertEqual(empty["results"], [])
        # Page size is capped.
        capped = self.client.get(self.url, {"page_size": 500}).json()
        self.assertEqual(capped["pageSize"], 100)
        for params in (
            {"sort": "bogus"},
            {"status": "bogus"},
            {"format": "bogus"},
            {"stock_level": "bogus"},
            {"price_state": "bogus"},
            {"subscription_eligible": "maybe"},
        ):
            self.assertEqual(
                self.client.get(self.url, params).status_code, 400, params
            )

    def test_read_only_user_can_list(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(self.url).status_code, 200)
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(self.url).status_code, 403)


class BookDetailAndMutationApiTests(CatalogApiTestCase):
    def setUp(self):
        super().setUp()
        self.detail_url = reverse("admin-api-book-detail", args=[self.low.pk])

    def test_detail_readonly_fields_and_options(self):
        self.client.force_login(self.staff)
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["book"]["title"], "Low Book")
        self.assertEqual(data["book"]["price"], "20.00")
        self.assertEqual(
            set(data["readOnlyFields"]),
            {"slug", "metaData", "drmProtected", "subscriptionEligible"},
        )
        self.assertIn("statuses", data["options"])
        self.assertIn("authors", data["options"])
        self.assertIn("publishers", data["options"])
        self.assertIn("categories", data["options"])
        self.assertIn("languages", data["options"])

        self.client.force_login(self.superuser)
        data = self.client.get(self.detail_url).json()
        self.assertEqual(data["readOnlyFields"], ["slug"])

        meta = self.client.get(reverse("admin-api-books-meta"))
        self.assertEqual(meta.status_code, 200)
        self.assertIn("languages", meta.json())
        options = self.client.get(reverse("admin-api-books-options"))
        self.assertIn("authors", options.json())

    def test_view_only_and_non_staff_cannot_mutate(self):
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(self.detail_url).status_code, 200)
        self.assertEqual(
            patch_json(self.client, self.detail_url, {"title": "Nope"}).status_code,
            403,
        )
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(self.detail_url).status_code, 403)

    def test_staff_patch_restrictions_and_validation(self):
        self.client.force_login(self.staff)
        response = patch_json(self.client, self.detail_url, {"title": "Renamed"})
        self.assertEqual(response.status_code, 200)
        self.low.refresh_from_db()
        self.assertEqual(self.low.title, "Renamed")

        for payload in (
            {"metaData": {"a": 1}},
            {"drmProtected": True},
            {"subscriptionEligible": False},
        ):
            response = patch_json(self.client, self.detail_url, payload)
            self.assertEqual(response.status_code, 403)
            self.assertEqual(response.json()["code"], "forbidden_fields")

        response = patch_json(self.client, self.detail_url, {"slug": "changed"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "readonly_field")
        self.low.refresh_from_db()
        self.assertNotEqual(self.low.slug, "changed")

        for payload, field in (
            ({"price": "-1"}, "price"),
            ({"stock": -1}, "stock"),
            ({"stock": 2.5}, "stock"),
            ({"pageCount": 0}, "pageCount"),
            ({"publicationDate": "not-a-date"}, "publicationDate"),
            ({"publisherId": "not-a-uuid"}, "publisherId"),
            ({"languageCode": "zzz"}, "languageCode"),
            ({"status": "bogus"}, "status"),
            ({"authorIds": [99999]}, "authorIds"),
            ({"categoryIds": [99999]}, "categoryIds"),
        ):
            response = patch_json(self.client, self.detail_url, payload)
            self.assertEqual(response.status_code, 400, payload)
            self.assertIn(field, response.json().get("fields", {}), payload)

        response = patch_json(self.client, self.detail_url, {"coverUrl": "/api/b2/x/cover/"})
        self.assertEqual(response.status_code, 200, response.content)
        self.low.refresh_from_db()
        self.assertEqual(self.low.cover_url, "/api/b2/x/cover/")

    def test_superuser_can_edit_import_fields_and_publish_warns(self):
        Book.objects.filter(pk=self.low.pk).update(status="draft")
        self.low.refresh_from_db()
        self.client.force_login(self.superuser)
        response = patch_json(
            self.client,
            self.detail_url,
            {
                "metaData": {"source": "test"},
                "drmProtected": True,
                "subscriptionEligible": False,
                "price": None,
                "stock": 0,
                "status": "published",
            },
        )
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertTrue(data["warnings"])
        self.assertIn("no price or no stock", data["warnings"][0])
        self.low.refresh_from_db()
        self.assertEqual(self.low.meta_data, {"source": "test"})
        self.assertTrue(self.low.drm_protected)
        self.assertFalse(self.low.subscription_eligible)
        self.assertIsNone(self.low.price)

        # The slug stays read-only even for superusers.
        response = patch_json(self.client, self.detail_url, {"slug": "new-slug"})
        self.assertEqual(response.status_code, 403)

    def test_create_book_full_payload_and_warnings(self):
        eng = Language.objects.create(code="eng", name="English")
        publisher = Publisher.objects.create(name="Press")
        author = Author.objects.create(name="Ada")
        category = Category.objects.create(name="Engineering", slug="engineering")
        self.client.force_login(self.superuser)
        url = reverse("admin-api-books")
        response = post_json(
            self.client,
            url,
            {
                "title": "New Book",
                "isbn": "978-1",
                "description": "Desc",
                "authorIds": [author.pk],
                "categoryIds": [category.pk],
                "publisherId": str(publisher.pk),
                "languageCode": eng.pk,
                "edition": 2,
                "publicationDate": "2024-05-01",
                "coverUrl": "/api/b2/new-book/cover/",
                "status": "published",
                "format": "hardcover",
                "price": "29.99",
                "pageCount": 320,
                "stock": 4,
                "drmProtected": True,
                "subscriptionEligible": False,
                "metaData": {"k": "v"},
            },
        )
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual(data["book"]["slug"], "new-book")
        self.assertEqual(data["book"]["price"], "29.99")
        self.assertEqual(data["book"]["publicationDate"], "2024-05-01")
        self.assertEqual(data["book"]["authors"][0]["name"], "Ada")
        self.assertEqual(data["book"]["categories"][0]["slug"], "engineering")
        self.assertEqual(data["book"]["publisher"]["name"], "Press")
        self.assertEqual(data["book"]["language"]["code"], "eng")
        self.assertEqual(data["book"]["metaData"], {"k": "v"})
        self.assertEqual(data["warnings"], [])
        created = Book.objects.get(pk=data["book"]["id"])
        self.assertEqual(list(created.author.all()), [author])
        self.assertEqual(list(created.category.all()), [category])
        self.assertEqual(created.publisher, publisher)
        self.assertEqual(created.language, eng)

        # Publishing an incomplete new book warns.
        response = post_json(
            self.client,
            url,
            {"title": "Broken New", "status": "published", "price": None, "stock": 0},
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.json()["warnings"])

        # Explicit duplicate slug is a field error.
        response = post_json(
            self.client,
            url,
            {"title": "Another", "slug": "new-book"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("slug", response.json()["fields"])

    def test_staff_add_permission_but_no_import_fields(self):
        add_staff = make_staff("adder")
        grant_perms(
            add_staff,
            "catalog.view_book",
            "catalog.add_book",
            "catalog.change_book",
        )
        self.client.force_login(add_staff)
        url = reverse("admin-api-books")
        response = post_json(self.client, url, {"title": "Staff Book"})
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["book"]["slug"], "staff-book")
        response = post_json(
            self.client, url, {"title": "No", "metaData": {"x": 1}}
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "forbidden_fields")

    def test_delete_permissions(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.delete(self.detail_url).status_code, 403)
        self.client.force_login(self.superuser)
        response = self.client.delete(self.detail_url)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Book.objects.filter(pk=self.low.pk).exists())


class BookBulkApiTests(CatalogApiTestCase):
    def setUp(self):
        super().setUp()
        self.bulk_url = reverse("admin-api-books-bulk")

    def test_status_actions_warn_and_audit_log(self):
        self.client.force_login(self.staff)
        response = post_json(
            self.client,
            self.bulk_url,
            {"action": "publish", "ids": [str(self.no_price.pk)]},
        )
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data["updated"], 1)
        self.assertTrue(data["warnings"])
        self.assertIn("no price or no stock", data["warnings"][0])
        self.no_price.refresh_from_db()
        self.assertEqual(self.no_price.status, "published")
        entry = LogEntry.objects.filter(
            content_type__app_label="catalog", object_id=str(self.no_price.pk)
        ).first()
        self.assertIsNotNone(entry)
        self.assertEqual(entry.user, self.staff)
        self.assertEqual(entry.action_flag, CHANGE)
        self.assertIn("Publish", entry.change_message)

        for action, expected in (
            ("unpublish", "unpublished"),
            ("block", "blocked"),
            ("draft", "draft"),
        ):
            response = post_json(
                self.client,
                self.bulk_url,
                {"action": action, "ids": [str(self.in_stock.pk)]},
            )
            self.assertEqual(response.status_code, 200)
            self.in_stock.refresh_from_db()
            self.assertEqual(self.in_stock.status, expected)

    def test_value_actions_and_validation(self):
        self.client.force_login(self.staff)
        ids = [str(self.in_stock.pk)]
        response = post_json(
            self.client, self.bulk_url, {"action": "restock", "ids": ids, "value": 5}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["label"], "Restock by 5")
        self.in_stock.refresh_from_db()
        self.assertEqual(self.in_stock.stock, 11)

        response = post_json(
            self.client,
            self.bulk_url,
            {"action": "set_stock", "ids": ids, "value": 12},
        )
        self.assertEqual(response.status_code, 200)
        self.in_stock.refresh_from_db()
        self.assertEqual(self.in_stock.stock, 12)

        response = post_json(
            self.client,
            self.bulk_url,
            {"action": "set_price", "ids": ids, "value": "39.50"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["label"], "Set price to 39.50")
        self.in_stock.refresh_from_db()
        self.assertEqual(self.in_stock.price, Decimal("39.50"))

        for payload in (
            {"action": "set_stock", "ids": ids, "value": -1},
            {"action": "restock", "ids": ids, "value": 1.5},
            {"action": "set_price", "ids": ids, "value": "-3"},
            {"action": "set_price", "ids": ids, "value": "abc"},
            {"action": "bogus", "ids": ids},
            {"action": "restock", "ids": [], "value": 1},
            {"action": "restock", "ids": ["not-a-uuid"], "value": 1},
        ):
            response = post_json(self.client, self.bulk_url, payload)
            self.assertEqual(response.status_code, 400, payload)
        self.in_stock.refresh_from_db()
        self.assertEqual(self.in_stock.stock, 12)
        self.assertEqual(self.in_stock.price, Decimal("39.50"))

    def test_bulk_requires_change_permission(self):
        self.client.force_login(self.viewer)
        response = post_json(
            self.client,
            self.bulk_url,
            {"action": "unpublish", "ids": [str(self.in_stock.pk)]},
        )
        self.assertEqual(response.status_code, 403)
        self.in_stock.refresh_from_db()
        self.assertEqual(self.in_stock.status, BookStatus.PUBLISHED)

    def test_bulk_preview(self):
        self.client.force_login(self.staff)
        url = reverse("admin-api-books-bulk-preview")
        ids = f"{self.out.pk},{self.low.pk}"
        response = self.client.get(url, {"ids": ids})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["total"], 2)
        self.assertEqual({row["title"] for row in data["books"]}, {"Out Book", "Low Book"})
        self.assertEqual(data["remaining"], 0)
        self.assertEqual(self.client.get(url).status_code, 400)


class TaxonomyApiTests(TestCase):
    def setUp(self):
        self.superuser = make_superuser()
        self.staff = add_group(make_staff("staff"), "Catalog & Orders Staff")

    def test_author_crud_and_permissions(self):
        self.client.force_login(self.superuser)
        url = reverse("admin-api-authors")
        response = post_json(
            self.client,
            url,
            {
                "name": "Ada Byron",
                "email": "ada@example.com",
                "photoUrl": "/media/ada.jpg",
                "about": "Mathematician",
            },
        )
        self.assertEqual(response.status_code, 201, response.content)
        author_id = response.json()["author"]["id"]
        detail = reverse("admin-api-author-detail", args=[author_id])

        response = self.client.get(url, {"search": "Ada"})
        self.assertEqual(response.json()["count"], 1)

        self.client.force_login(self.staff)
        response = patch_json(self.client, detail, {"about": "Updated"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["author"]["about"], "Updated")
        self.assertEqual(post_json(self.client, url, {"name": "New"}).status_code, 403)
        self.assertEqual(self.client.delete(detail).status_code, 403)

        self.client.force_login(self.superuser)
        self.assertEqual(
            patch_json(self.client, detail, {"email": "not-an-email"}).status_code,
            400,
        )
        self.assertEqual(self.client.delete(detail).status_code, 200)
        self.assertFalse(Author.objects.filter(pk=author_id).exists())

    def test_category_slug_parent_cycle_and_book_count(self):
        self.client.force_login(self.superuser)
        url = reverse("admin-api-categories")
        response = post_json(self.client, url, {"name": "Engineering"})
        self.assertEqual(response.status_code, 201, response.content)
        parent = response.json()["category"]
        self.assertEqual(parent["slug"], "engineering")

        dup = post_json(
            self.client, url, {"name": "Other", "slug": "engineering"}
        )
        self.assertEqual(dup.status_code, 400)
        self.assertIn("slug", dup.json()["fields"])

        child = post_json(
            self.client, url, {"name": "Civil", "slug": "civil", "parentId": parent["id"]}
        ).json()["category"]
        self.assertEqual(child["parent"]["id"], parent["id"])

        parent_detail = reverse("admin-api-category-detail", args=[parent["id"]])
        # Self-parent and descendant cycles are rejected.
        self.assertEqual(
            patch_json(self.client, parent_detail, {"parentId": parent["id"]}).status_code,
            400,
        )
        self.assertEqual(
            patch_json(self.client, parent_detail, {"parentId": child["id"]}).status_code,
            400,
        )

        book = make_book("Categorized")
        book.category.add(parent["id"])
        listed = self.client.get(url, {"search": "Engineer"}).json()["results"][0]
        self.assertEqual(listed["bookCount"], 1)

        self.assertEqual(self.client.delete(parent_detail).status_code, 200)

    def test_publisher_crud_and_validation(self):
        self.client.force_login(self.superuser)
        url = reverse("admin-api-publishers")
        response = post_json(
            self.client,
            url,
            {
                "name": "Analytical Press",
                "websiteUrl": "https://press.example.com",
            },
        )
        self.assertEqual(response.status_code, 201, response.content)
        publisher_id = response.json()["publisher"]["id"]
        detail = reverse("admin-api-publisher-detail", args=[publisher_id])
        self.assertEqual(
            patch_json(self.client, detail, {"websiteUrl": "not a url"}).status_code,
            400,
        )
        self.assertEqual(self.client.get(url, {"search": "Analytical"}).json()["count"], 1)
        self.assertEqual(self.client.delete(detail).status_code, 200)
