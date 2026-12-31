"""Staff API for catalog inventory: books, filters, bulk actions, taxonomy."""

from decimal import Decimal, InvalidOperation

from django.contrib.admin.models import ADDITION, CHANGE, DELETION
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET, require_http_methods

from apps.catalog.enums import BookFormat, BookStatus
from apps.catalog.models import Author, Book, Category, Publisher
from apps.catalog.services import (
    BULK_ACTIONS,
    LOW_STOCK_THRESHOLD,
    bulk_apply,
    publication_warnings,
)
from apps.core.admin_policy import (
    BOOK_IMPORT_FIELDS_API,
    has_perm,
    require_perm,
)
from apps.core.admin_utils import log_bulk_action, log_model_action
from apps.core.models import Language

from ..decorators import ApiError, read_json, staff_api
from ..serializers import (
    get_page_params,
    iso,
    money,
    paged_payload,
    paginate_list,
    parse_bool_query,
    parse_uuid_list,
)

BOOK_SORTS = {
    "title",
    "-title",
    "status",
    "-status",
    "price",
    "-price",
    "stock",
    "-stock",
    "updated_at",
    "-updated_at",
    "created_at",
    "-created_at",
}


# --- Serialization ---------------------------------------------------------


def _book_queryset():
    return Book.objects.select_related("publisher", "language").prefetch_related(
        "author", "category"
    )


def serialize_book(book):
    return {
        "id": str(book.pk),
        "title": book.title,
        "slug": book.slug,
        "isbn": book.isbn,
        "description": book.description,
        "status": book.status,
        "format": book.format,
        "price": money(book.price),
        "stock": book.stock,
        "coverUrl": book.cover_url,
        "subscriptionEligible": book.subscription_eligible,
        "drmProtected": book.drm_protected,
        "metaData": book.meta_data,
        "pageCount": book.page_count,
        "edition": book.edition,
        "publicationDate": (
            book.publication_date.isoformat() if book.publication_date else None
        ),
        "publisher": (
            {"id": str(book.publisher_id), "name": book.publisher.name}
            if book.publisher_id
            else None
        ),
        "language": (
            {"code": book.language.code, "name": book.language.name}
            if book.language_id
            else None
        ),
        "authors": [
            {"id": author.pk, "name": author.name} for author in book.author.all()
        ],
        "categories": [
            {"id": category.pk, "name": category.name, "slug": category.slug}
            for category in book.category.all()
        ],
        "updatedAt": iso(book.updated_at),
        "createdAt": iso(book.created_at),
    }


def _meta_options():
    return {
        "statuses": [
            {"value": value, "label": label} for value, label in BookStatus.choices
        ],
        "formats": [
            {"value": value, "label": label} for value, label in BookFormat.choices
        ],
        "languages": [
            {"code": language.code, "name": language.name}
            for language in Language.objects.order_by("name")
        ],
    }


def _book_options():
    options = _meta_options()
    options.update(
        {
            "publishers": [
                {"id": str(publisher.pk), "name": publisher.name}
                for publisher in Publisher.objects.order_by("name")
            ],
            "authors": [
                {"id": author.pk, "name": author.name}
                for author in Author.objects.order_by("name")
            ],
            "categories": [
                {"id": category.pk, "name": category.name, "slug": category.slug}
                for category in Category.objects.order_by("name")
            ],
        }
    )
    return options


def _readonly_fields(request, instance):
    fields = []
    if instance is not None:
        fields.append("slug")
    if not request.user.is_superuser:
        fields.extend(BOOK_IMPORT_FIELDS_API)
    return fields


# --- Payload validation ----------------------------------------------------


def _whole(value):
    if isinstance(value, bool):
        raise ValueError("boolean is not a number")
    if isinstance(value, float) and not value.is_integer():
        raise ValueError("fractional stock")
    if isinstance(value, str):
        stripped = value.strip()
        if stripped == "":
            raise ValueError("empty number")
        dec = Decimal(stripped)
        if not dec.is_finite() or dec != dec.to_integral_value():
            raise ValueError("fractional stock")
    return value


def _decimal(value):
    if isinstance(value, bool):
        raise ValueError("boolean is not a price")
    return Decimal(str(value).strip())


def _clean_book_payload(request, data, *, instance=None):
    """Validate and split a book payload into model fields + M2M lists."""
    is_create = instance is None
    is_superuser = bool(request.user.is_superuser)
    errors = {}
    cleaned = {}

    if not is_superuser:
        attempted = [key for key in BOOK_IMPORT_FIELDS_API if key in data]
        if attempted:
            raise ApiError(
                "You do not have permission to edit import-managed fields: "
                + ", ".join(attempted)
                + ".",
                status=403,
                code="forbidden_fields",
            )
    if (
        not is_create
        and "slug" in data
        and str(data.get("slug") or "") != instance.slug
    ):
        raise ApiError(
            "The slug is read-only after creation.",
            status=403,
            code="readonly_field",
        )

    def clean_field(payload_key, field_name, raw, *, transform=None):
        model_field = Book._meta.get_field(field_name)
        try:
            value = transform(raw) if transform else raw
            cleaned[field_name] = model_field.clean(value, instance)
        except ValidationError as exc:
            errors.setdefault(payload_key, []).extend(exc.messages)
        except (TypeError, ValueError, InvalidOperation, ArithmeticError):
            errors.setdefault(payload_key, []).append("Enter a valid value.")

    if "title" in data or is_create:
        raw = data.get("title")
        if raw is None or not str(raw).strip():
            errors.setdefault("title", []).append("This field is required.")
        else:
            clean_field("title", "title", str(raw).strip())
    if "isbn" in data:
        raw = data.get("isbn")
        clean_field("isbn", "isbn", "" if raw is None else str(raw))
    if "description" in data:
        raw = data.get("description")
        if raw is None or raw == "":
            cleaned["description"] = None
        else:
            clean_field("description", "description", str(raw))
    for payload_key, field_name in (
        ("status", "status"),
        ("format", "format"),
    ):
        if payload_key in data:
            raw = data.get(payload_key)
            if raw is None or raw == "":
                errors.setdefault(payload_key, []).append(
                    "This field is required."
                )
            else:
                clean_field(payload_key, field_name, raw)
    if "edition" in data:
        raw = data.get("edition")
        if raw is None or raw == "":
            if not is_create:
                errors.setdefault("edition", []).append(
                    "Enter a whole number."
                )
        else:
            clean_field("edition", "edition", raw, transform=_whole)
    if "price" in data:
        raw = data.get("price")
        if raw is None or raw == "":
            cleaned["price"] = None
        else:
            clean_field("price", "price", raw, transform=_decimal)
    if "pageCount" in data:
        raw = data.get("pageCount")
        if raw is None or raw == "":
            cleaned["page_count"] = None
        else:
            clean_field("pageCount", "page_count", raw, transform=_whole)
    if "stock" in data:
        raw = data.get("stock")
        if raw is None or raw == "":
            if not is_create:
                errors.setdefault("stock", []).append("Enter a whole number.")
        else:
            clean_field("stock", "stock", raw, transform=_whole)
    if "publicationDate" in data:
        raw = data.get("publicationDate")
        if raw is None or raw == "":
            cleaned["publication_date"] = None
        else:
            clean_field("publicationDate", "publication_date", str(raw))
    if "coverUrl" in data:
        raw = data.get("coverUrl")
        if raw is None or raw == "":
            cleaned["cover_url"] = None
        elif not isinstance(raw, str):
            errors.setdefault("coverUrl", []).append("Enter a valid URL.")
        else:
            raw = raw.strip()
            if raw.startswith("/"):
                if len(raw) > 4096:
                    errors.setdefault("coverUrl", []).append(
                        "Ensure this value has at most 4096 characters."
                    )
                else:
                    cleaned["cover_url"] = raw
            else:
                clean_field("coverUrl", "cover_url", raw)
    if "drmProtected" in data:
        clean_field("drmProtected", "drm_protected", data.get("drmProtected"))
    if "subscriptionEligible" in data:
        clean_field(
            "subscriptionEligible",
            "subscription_eligible",
            data.get("subscriptionEligible"),
        )
    if "metaData" in data:
        raw = data.get("metaData")
        if raw is None:
            raw = {}
        if not isinstance(raw, dict):
            errors.setdefault("metaData", []).append("Enter a JSON object.")
        else:
            cleaned["meta_data"] = raw
    if is_create and "slug" in data:
        raw = data.get("slug")
        if raw not in (None, ""):
            clean_field("slug", "slug", str(raw).strip())

    if "publisherId" in data:
        raw = data.get("publisherId")
        if raw in (None, ""):
            cleaned["publisher_id"] = None
        else:
            try:
                publisher = Publisher.objects.get(pk=raw)
            except (
                Publisher.DoesNotExist,
                ValidationError,
                ValueError,
                TypeError,
            ):
                errors.setdefault("publisherId", []).append(
                    "Select a valid publisher."
                )
            else:
                cleaned["publisher_id"] = publisher.pk
    if "languageCode" in data:
        raw = data.get("languageCode")
        if raw in (None, ""):
            cleaned["language_id"] = None
        else:
            if Language.objects.filter(pk=str(raw)).exists():
                cleaned["language_id"] = str(raw)
            else:
                errors.setdefault("languageCode", []).append(
                    "Select a valid language."
                )

    authors = None
    if "authorIds" in data:
        raw = data.get("authorIds")
        if not isinstance(raw, list):
            errors.setdefault("authorIds", []).append("Select valid authors.")
        else:
            try:
                author_ids = [int(item) for item in raw]
            except (TypeError, ValueError):
                errors.setdefault("authorIds", []).append(
                    "Select valid authors."
                )
            else:
                rows = list(Author.objects.filter(pk__in=author_ids))
                if len({author.pk for author in rows}) != len(set(author_ids)):
                    errors.setdefault("authorIds", []).append(
                        "One or more authors no longer exist."
                    )
                else:
                    authors = rows

    categories = None
    if "categoryIds" in data:
        raw = data.get("categoryIds")
        if not isinstance(raw, list):
            errors.setdefault("categoryIds", []).append(
                "Select valid categories."
            )
        else:
            try:
                category_ids = [int(item) for item in raw]
            except (TypeError, ValueError):
                errors.setdefault("categoryIds", []).append(
                    "Select valid categories."
                )
            else:
                rows = list(Category.objects.filter(pk__in=category_ids))
                if len({category.pk for category in rows}) != len(
                    set(category_ids)
                ):
                    errors.setdefault("categoryIds", []).append(
                        "One or more categories no longer exist."
                    )
                else:
                    categories = rows

    if errors:
        raise ApiError(
            "Please correct the errors below.", status=400, fields=errors
        )
    return cleaned, authors, categories


def _save_book(request, data, *, instance=None):
    is_create = instance is None
    was_published = bool(
        instance is not None and instance.status == BookStatus.PUBLISHED
    )
    cleaned, authors, categories = _clean_book_payload(
        request, data, instance=instance
    )
    try:
        with transaction.atomic():
            if is_create:
                book = Book(**cleaned)
                book.save()
            else:
                book = instance
                for field_name, value in cleaned.items():
                    setattr(book, field_name, value)
                book.save()
            if authors is not None:
                book.author.set(authors)
            if categories is not None:
                book.category.set(categories)
    except IntegrityError:
        raise ApiError(
            "A record with this value already exists.",
            status=400,
            fields={"slug": ["A book with this slug already exists."]},
        ) from None

    log_model_action(
        request,
        book,
        ADDITION if is_create else CHANGE,
        "Changed via admin API.",
    )
    warnings = []
    if book.status == BookStatus.PUBLISHED and not was_published:
        warnings = publication_warnings([book])
    return _book_queryset().get(pk=book.pk), warnings


# --- Views -----------------------------------------------------------------


@staff_api
@require_GET
def books_meta(request):
    require_perm(request.user, "catalog.view_book")
    return JsonResponse(_meta_options())


@staff_api
@require_GET
def books_options(request):
    if not (
        has_perm(request.user, "catalog.view_book")
        or has_perm(request.user, "catalog.add_book")
    ):
        require_perm(request.user, "catalog.view_book")
    return JsonResponse(_book_options())


@staff_api
@require_http_methods(["GET", "POST"])
def books_collection(request):
    if request.method == "GET":
        require_perm(request.user, "catalog.view_book")
        return _books_list(request)
    require_perm(request.user, "catalog.add_book")
    data = read_json(request)
    book, warnings = _save_book(request, data)
    return JsonResponse(
        {"book": serialize_book(book), "warnings": warnings}, status=201
    )


def _books_list(request):
    params = request.GET
    qs = _book_queryset()

    search = (params.get("search") or "").strip()
    if search:
        qs = qs.filter(
            Q(title__icontains=search)
            | Q(isbn__icontains=search)
            | Q(slug__icontains=search)
            | Q(author__name__icontains=search)
            | Q(publisher__name__icontains=search)
        ).distinct()

    status = params.get("status") or ""
    if status:
        if status not in BookStatus.values:
            raise ApiError("Invalid status filter.")
        qs = qs.filter(status=status)

    format_value = params.get("format") or ""
    if format_value:
        if format_value not in BookFormat.values:
            raise ApiError("Invalid format filter.")
        qs = qs.filter(format=format_value)

    language = params.get("language") or ""
    if language:
        qs = qs.filter(language_id=language)

    subscription_eligible = parse_bool_query(
        params.get("subscription_eligible"), "subscription_eligible"
    )
    if subscription_eligible is not None:
        qs = qs.filter(subscription_eligible=subscription_eligible)

    stock_level = params.get("stock_level") or ""
    if stock_level:
        if stock_level == "all_low":
            qs = qs.filter(stock__lte=LOW_STOCK_THRESHOLD)
        elif stock_level == "out":
            qs = qs.filter(stock=0)
        elif stock_level == "low":
            qs = qs.filter(stock__gte=1, stock__lte=LOW_STOCK_THRESHOLD)
        elif stock_level == "in":
            qs = qs.filter(stock__gte=LOW_STOCK_THRESHOLD + 1)
        else:
            raise ApiError("Invalid stock level filter.")

    price_state = params.get("price_state") or ""
    if price_state:
        if price_state == "missing":
            qs = qs.filter(price__isnull=True)
        elif price_state == "priced":
            qs = qs.filter(price__isnull=False)
        else:
            raise ApiError("Invalid price filter.")

    sort = params.get("sort") or "-updated_at"
    if sort not in BOOK_SORTS:
        raise ApiError("Invalid sort option.")
    qs = qs.order_by(sort)

    page, page_size = get_page_params(request)
    rows, count, total_pages = paginate_list(qs, page, page_size)
    return JsonResponse(
        paged_payload(
            [serialize_book(book) for book in rows],
            count=count,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )
    )


@staff_api
@require_http_methods(["GET", "PATCH", "DELETE"])
def book_detail(request, pk):
    book = get_object_or_404(
        Book.objects.select_related("publisher", "language").prefetch_related(
            "author", "category"
        ),
        pk=pk,
    )
    if request.method == "GET":
        require_perm(request.user, "catalog.view_book")
        return JsonResponse(
            {
                "book": serialize_book(book),
                "options": _book_options(),
                "readOnlyFields": _readonly_fields(request, book),
            }
        )
    if request.method == "PATCH":
        require_perm(request.user, "catalog.change_book")
        data = read_json(request)
        updated, warnings = _save_book(request, data, instance=book)
        return JsonResponse({"book": serialize_book(updated), "warnings": warnings})

    require_perm(request.user, "catalog.delete_book")
    title = book.title
    log_model_action(request, book, DELETION, "Deleted via admin API.")
    book.delete()
    return JsonResponse({"ok": True, "deleted": title})


@staff_api
@require_http_methods(["POST"])
def books_bulk(request):
    require_perm(request.user, "catalog.change_book")
    data = read_json(request)
    action = data.get("action")
    if action not in BULK_ACTIONS:
        raise ApiError("Unknown bulk operation.")
    ids = parse_uuid_list(data.get("ids"), message="Select at least one book.")
    value = data.get("value")
    result = bulk_apply(ids, action, value)
    selected = Book.objects.filter(pk__in=ids)
    log_bulk_action(request, Book, selected, result["label"])
    return JsonResponse(result)


@staff_api
@require_GET
def books_bulk_preview(request):
    require_perm(request.user, "catalog.view_book")
    raw_values = request.GET.getlist("ids")
    raw_ids = []
    for chunk in raw_values:
        raw_ids.extend(part for part in chunk.split(",") if part)
    if not raw_ids:
        raise ApiError("No books selected.")
    ids = parse_uuid_list(raw_ids, message="No books selected.")
    qs = Book.objects.filter(pk__in=ids).order_by("title")
    count = qs.count()
    books = [
        {
            "id": str(book.pk),
            "title": book.title,
            "stock": book.stock,
            "price": money(book.price),
        }
        for book in qs[:25]
    ]
    return JsonResponse(
        {"total": count, "books": books, "remaining": max(0, count - 25)}
    )
