"""Staff API for catalog taxonomy: authors, categories, publishers."""

from django.contrib.admin.models import ADDITION, CHANGE, DELETION
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils.text import slugify
from django.views.decorators.http import require_http_methods

from apps.catalog.models import Author, Category, Publisher
from apps.core.admin_policy import require_perm
from apps.core.admin_utils import log_model_action

from ..decorators import ApiError, read_json, staff_api
from ..serializers import get_page_params, iso, paged_payload, paginate_list


# --- Serialization ---------------------------------------------------------


def serialize_author(author):
    return {
        "id": author.pk,
        "name": author.name,
        "email": author.email,
        "photoUrl": author.photo_url,
        "about": author.about,
        "createdAt": iso(author.created_at),
        "updatedAt": iso(author.updated_at),
    }


def serialize_category(category):
    return {
        "id": category.pk,
        "name": category.name,
        "slug": category.slug,
        "parent": (
            {"id": category.parent_id, "name": category.parent.name}
            if category.parent_id
            else None
        ),
        "bookCount": getattr(category, "book_count", None),
        "createdAt": iso(category.created_at),
        "updatedAt": iso(category.updated_at),
    }


def serialize_publisher(publisher):
    return {
        "id": str(publisher.pk),
        "name": publisher.name,
        "websiteUrl": publisher.website_url,
        "photoUrl": publisher.photo_url,
        "about": publisher.about,
        "createdAt": iso(publisher.created_at),
        "updatedAt": iso(publisher.updated_at),
    }


# --- Field cleaning helpers ------------------------------------------------


def _clean_value(errors, key, model_field, raw, instance=None, *, allow_relative_url=False):
    if allow_relative_url and isinstance(raw, str) and raw.strip().startswith("/"):
        value = raw.strip()
        if len(value) > 4096:
            errors.setdefault(key, []).append(
                "Ensure this value has at most 4096 characters."
            )
            return None
        return value
    try:
        return model_field.clean(raw, instance)
    except ValidationError as exc:
        errors.setdefault(key, []).extend(exc.messages)
    except (TypeError, ValueError):
        errors.setdefault(key, []).append("Enter a valid value.")
    return None


def _clean_required_text(errors, key, model_field, raw, instance=None):
    if raw is None or not str(raw).strip():
        errors.setdefault(key, []).append("This field is required.")
        return None
    return _clean_value(errors, key, model_field, str(raw).strip(), instance)


def _clean_optional_text(errors, key, model_field, raw, instance=None):
    if raw is None:
        return ""
    return _clean_value(errors, key, model_field, str(raw), instance)


def _clean_optional_url(errors, key, model_field, raw):
    if raw is None or str(raw).strip() == "":
        return ""
    return _clean_value(
        errors, key, model_field, str(raw).strip(), allow_relative_url=True
    )


def _check_category_cycle(category, parent):
    node = parent
    seen = set()
    while node is not None:
        if category is not None and node.pk == category.pk:
            return True
        if node.pk in seen:
            return True
        seen.add(node.pk)
        node = node.parent
    return False


# --- Authors ---------------------------------------------------------------


@staff_api
@require_http_methods(["GET", "POST"])
def authors_collection(request):
    if request.method == "GET":
        require_perm(request.user, "catalog.view_author")
        qs = Author.objects.all()
        search = (request.GET.get("search") or "").strip()
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(email__icontains=search))
        qs = qs.order_by("name", "pk")
        page, page_size = get_page_params(request)
        rows, count, total_pages = paginate_list(qs, page, page_size)
        return JsonResponse(
            paged_payload(
                [serialize_author(author) for author in rows],
                count=count,
                page=page,
                page_size=page_size,
                total_pages=total_pages,
            )
        )

    require_perm(request.user, "catalog.add_author")
    return _save_author(request, read_json(request), instance=None, is_create=True)


@staff_api
@require_http_methods(["GET", "PATCH", "DELETE"])
def author_detail(request, pk):
    author = get_object_or_404(Author, pk=pk)
    if request.method == "GET":
        require_perm(request.user, "catalog.view_author")
        return JsonResponse({"author": serialize_author(author)})
    if request.method == "PATCH":
        require_perm(request.user, "catalog.change_author")
        return _save_author(
            request, read_json(request), instance=author, is_create=False
        )
    require_perm(request.user, "catalog.delete_author")
    log_model_action(request, author, DELETION, "Deleted via admin API.")
    author.delete()
    return JsonResponse({"ok": True})


def _save_author(request, data, *, instance, is_create):
    errors = {}
    values = {}
    if "name" in data or is_create:
        name = _clean_required_text(
            errors, "name", Author._meta.get_field("name"), data.get("name"), instance
        )
        if name is not None:
            values["name"] = name
    if "email" in data:
        raw = "" if data.get("email") is None else str(data.get("email")).strip()
        email = _clean_value(
            errors, "email", Author._meta.get_field("email"), raw, instance
        )
        if email is not None:
            values["email"] = email
    if "photoUrl" in data:
        photo = _clean_optional_url(
            errors, "photoUrl", Author._meta.get_field("photo_url"), data.get("photoUrl")
        )
        if photo is not None:
            values["photo_url"] = photo
    if "about" in data:
        about = _clean_optional_text(
            errors, "about", Author._meta.get_field("about"), data.get("about"), instance
        )
        if about is not None:
            values["about"] = about
    if errors:
        raise ApiError("Please correct the errors below.", fields=errors)
    if is_create:
        author = Author.objects.create(**values)
        log_model_action(request, author, ADDITION, "Added via admin API.")
        return JsonResponse({"author": serialize_author(author)}, status=201)
    for field_name, value in values.items():
        setattr(instance, field_name, value)
    instance.save()
    log_model_action(request, instance, CHANGE, "Changed via admin API.")
    return JsonResponse({"author": serialize_author(instance)})


# --- Categories ------------------------------------------------------------


@staff_api
@require_http_methods(["GET", "POST"])
def categories_collection(request):
    if request.method == "GET":
        require_perm(request.user, "catalog.view_category")
        qs = (
            Category.objects.select_related("parent")
            .annotate(book_count=Count("books", distinct=True))
            .order_by("name", "pk")
        )
        search = (request.GET.get("search") or "").strip()
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(slug__icontains=search))
        page, page_size = get_page_params(request)
        rows, count, total_pages = paginate_list(qs, page, page_size)
        return JsonResponse(
            paged_payload(
                [serialize_category(category) for category in rows],
                count=count,
                page=page,
                page_size=page_size,
                total_pages=total_pages,
            )
        )

    require_perm(request.user, "catalog.add_category")
    return _save_category(
        request, read_json(request), instance=None, is_create=True
    )


@staff_api
@require_http_methods(["GET", "PATCH", "DELETE"])
def category_detail(request, pk):
    category = get_object_or_404(
        Category.objects.select_related("parent").annotate(
            book_count=Count("books", distinct=True)
        ),
        pk=pk,
    )
    if request.method == "GET":
        require_perm(request.user, "catalog.view_category")
        return JsonResponse({"category": serialize_category(category)})
    if request.method == "PATCH":
        require_perm(request.user, "catalog.change_category")
        return _save_category(
            request, read_json(request), instance=category, is_create=False
        )
    require_perm(request.user, "catalog.delete_category")
    log_model_action(request, category, DELETION, "Deleted via admin API.")
    category.delete()
    return JsonResponse({"ok": True})


def _unique_category_slug(name, exclude_pk=None):
    base = slugify(name)[:200] or "category"
    candidate = base
    suffix = 2
    qs = Category.objects.all()
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    while qs.filter(slug=candidate).exists():
        candidate = f"{base}-{suffix}"
        suffix += 1
    return candidate


def _save_category(request, data, *, instance, is_create):
    errors = {}
    values = {}
    name = instance.name if instance is not None else ""
    if "name" in data or is_create:
        cleaned_name = _clean_required_text(
            errors,
            "name",
            Category._meta.get_field("name"),
            data.get("name"),
            instance,
        )
        if cleaned_name is not None:
            name = cleaned_name
            values["name"] = cleaned_name

    if "slug" in data:
        raw = data.get("slug")
        raw = "" if raw is None else str(raw).strip()
        if raw == "":
            if is_create:
                values["slug"] = _unique_category_slug(name, instance.pk if instance else None)
            else:
                errors.setdefault("slug", []).append("This field is required.")
        else:
            slug = _clean_value(
                errors, "slug", Category._meta.get_field("slug"), raw, instance
            )
            if slug is not None:
                duplicate = Category.objects.filter(slug=slug)
                if instance is not None:
                    duplicate = duplicate.exclude(pk=instance.pk)
                if duplicate.exists():
                    errors.setdefault("slug", []).append(
                        "Category with this Slug already exists."
                    )
                else:
                    values["slug"] = slug
    elif is_create:
        values["slug"] = _unique_category_slug(name)

    if "parentId" in data:
        raw = data.get("parentId")
        if raw in (None, ""):
            values["parent_id"] = None
        else:
            try:
                parent = Category.objects.get(pk=int(raw))
            except (Category.DoesNotExist, TypeError, ValueError):
                errors.setdefault("parentId", []).append("Select a valid parent category.")
            else:
                if instance is not None and parent.pk == instance.pk:
                    errors.setdefault("parentId", []).append(
                        "A category cannot be its own parent."
                    )
                elif _check_category_cycle(instance, parent):
                    errors.setdefault("parentId", []).append(
                        "Select a category that is not a descendant."
                    )
                else:
                    values["parent_id"] = parent.pk

    if errors:
        raise ApiError("Please correct the errors below.", fields=errors)
    if is_create:
        category = Category.objects.create(**values)
        log_model_action(request, category, ADDITION, "Added via admin API.")
        category = (
            Category.objects.select_related("parent")
            .annotate(book_count=Count("books", distinct=True))
            .get(pk=category.pk)
        )
        return JsonResponse({"category": serialize_category(category)}, status=201)
    for field_name, value in values.items():
        setattr(instance, field_name, value)
    instance.save()
    log_model_action(request, instance, CHANGE, "Changed via admin API.")
    instance = (
        Category.objects.select_related("parent")
        .annotate(book_count=Count("books", distinct=True))
        .get(pk=instance.pk)
    )
    return JsonResponse({"category": serialize_category(instance)})


# --- Publishers ------------------------------------------------------------


@staff_api
@require_http_methods(["GET", "POST"])
def publishers_collection(request):
    if request.method == "GET":
        require_perm(request.user, "catalog.view_publisher")
        qs = Publisher.objects.all()
        search = (request.GET.get("search") or "").strip()
        if search:
            qs = qs.filter(
                Q(name__icontains=search) | Q(website_url__icontains=search)
            )
        qs = qs.order_by("name", "pk")
        page, page_size = get_page_params(request)
        rows, count, total_pages = paginate_list(qs, page, page_size)
        return JsonResponse(
            paged_payload(
                [serialize_publisher(publisher) for publisher in rows],
                count=count,
                page=page,
                page_size=page_size,
                total_pages=total_pages,
            )
        )

    require_perm(request.user, "catalog.add_publisher")
    return _save_publisher(
        request, read_json(request), instance=None, is_create=True
    )


@staff_api
@require_http_methods(["GET", "PATCH", "DELETE"])
def publisher_detail(request, pk):
    publisher = get_object_or_404(Publisher, pk=pk)
    if request.method == "GET":
        require_perm(request.user, "catalog.view_publisher")
        return JsonResponse({"publisher": serialize_publisher(publisher)})
    if request.method == "PATCH":
        require_perm(request.user, "catalog.change_publisher")
        return _save_publisher(
            request, read_json(request), instance=publisher, is_create=False
        )
    require_perm(request.user, "catalog.delete_publisher")
    log_model_action(request, publisher, DELETION, "Deleted via admin API.")
    publisher.delete()
    return JsonResponse({"ok": True})


def _save_publisher(request, data, *, instance, is_create):
    errors = {}
    values = {}
    if "name" in data or is_create:
        name = _clean_required_text(
            errors,
            "name",
            Publisher._meta.get_field("name"),
            data.get("name"),
            instance,
        )
        if name is not None:
            values["name"] = name
    for key, field_name in (
        ("websiteUrl", "website_url"),
        ("photoUrl", "photo_url"),
    ):
        if key in data:
            url = _clean_optional_url(
                errors, key, Publisher._meta.get_field(field_name), data.get(key)
            )
            if url is not None:
                values[field_name] = url
    if "about" in data:
        about = _clean_optional_text(
            errors,
            "about",
            Publisher._meta.get_field("about"),
            data.get("about"),
            instance,
        )
        if about is not None:
            values["about"] = about
    if errors:
        raise ApiError("Please correct the errors below.", fields=errors)
    if is_create:
        publisher = Publisher.objects.create(**values)
        log_model_action(request, publisher, ADDITION, "Added via admin API.")
        return JsonResponse(
            {"publisher": serialize_publisher(publisher)}, status=201
        )
    for field_name, value in values.items():
        setattr(instance, field_name, value)
    instance.save()
    log_model_action(request, instance, CHANGE, "Changed via admin API.")
    return JsonResponse({"publisher": serialize_publisher(instance)})
