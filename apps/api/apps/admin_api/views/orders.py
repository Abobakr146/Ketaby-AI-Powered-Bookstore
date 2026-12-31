"""Staff API for orders and fulfillment transitions."""

from django.contrib.admin.models import DELETION
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.core.admin_policy import require_perm
from apps.core.admin_utils import log_model_action
from apps.orders.models import Order
from apps.orders.services import (
    ALLOWED_TRANSITIONS,
    InvalidOrderTransition,
    transition_order,
)

from ..decorators import ApiError, read_json, staff_api
from ..serializers import (
    get_page_params,
    iso,
    money,
    paged_payload,
    paginate_list,
    parse_date_query,
    parse_int_list,
)

DEFAULT_CANCEL_REASON = "Cancelled from admin; stock restored."
STATUS_ORDER = (
    Order.Status.PENDING,
    Order.Status.PLACED,
    Order.Status.FULFILLED,
    Order.Status.CANCELLED,
)
ORDER_SORTS = {
    "-created_at",
    "created_at",
    "-id",
    "id",
    "-total_price",
    "total_price",
    "-status",
    "status",
}


def allowed_transitions(status):
    allowed = ALLOWED_TRANSITIONS.get(status, set())
    return [candidate for candidate in STATUS_ORDER if candidate in allowed]


def _order_detail_queryset():
    return Order.objects.select_related("user").prefetch_related("items__book")


def serialize_order(order):
    user = order.user
    return {
        "id": order.pk,
        "status": order.status,
        "allowedTransitions": allowed_transitions(order.status),
        "email": order.email,
        "firstName": order.first_name,
        "lastName": order.last_name,
        "phone": order.phone,
        "street": order.street,
        "city": order.city,
        "state": order.state,
        "postalCode": order.postal_code,
        "country": order.country,
        "paymentMethod": order.payment_method,
        "subtotal": money(order.subtotal),
        "discountTotal": money(order.discount_total),
        "taxTotal": money(order.tax_total),
        "totalPrice": money(order.total_price),
        "createdAt": iso(order.created_at),
        "updatedAt": iso(order.updated_at),
        "user": (
            {
                "id": str(user.pk),
                "username": user.username,
                "email": user.email,
            }
            if user is not None
            else None
        ),
        "items": [
            {
                "id": item.pk,
                "quantity": item.quantity,
                "unitPrice": money(item.unit_price),
                "book": (
                    {
                        "id": str(item.book.pk),
                        "title": item.book.title,
                        "slug": item.book.slug,
                    }
                    if item.book is not None
                    else None
                ),
            }
            for item in order.items.all()
        ],
    }


def _serialize_order_row(order):
    return {
        "id": order.pk,
        "email": order.email,
        "firstName": order.first_name,
        "lastName": order.last_name,
        "status": order.status,
        "totalPrice": money(order.total_price),
        "itemCount": getattr(order, "item_count", None),
        "createdAt": iso(order.created_at),
    }


@staff_api
@require_GET
def orders_collection(request):
    require_perm(request.user, "orders.view_order")
    params = request.GET
    qs = Order.objects.annotate(item_count=Count("items"))

    search = (params.get("search") or "").strip()
    if search:
        query = Q(
            email__icontains=search
        ) | Q(first_name__icontains=search) | Q(last_name__icontains=search) | Q(
            street__icontains=search
        ) | Q(city__icontains=search) | Q(phone__icontains=search)
        numeric = search.lstrip("#")
        if numeric.isdigit():
            query |= Q(pk=int(numeric))
        qs = qs.filter(query)

    status = params.get("status") or ""
    if status:
        if status not in Order.Status.values:
            raise ApiError("Invalid status filter.")
        qs = qs.filter(status=status)

    payment_method = params.get("payment_method") or ""
    if payment_method:
        qs = qs.filter(payment_method=payment_method)

    created_after = parse_date_query(request, "created_after")
    if created_after is not None:
        qs = qs.filter(created_at__date__gte=created_after)
    created_before = parse_date_query(request, "created_before")
    if created_before is not None:
        qs = qs.filter(created_at__date__lte=created_before)

    sort = params.get("sort") or "-created_at"
    if sort not in ORDER_SORTS:
        raise ApiError("Invalid sort option.")
    qs = qs.order_by(sort, "-id")

    page, page_size = get_page_params(request)
    rows, count, total_pages = paginate_list(qs, page, page_size)
    return JsonResponse(
        paged_payload(
            [_serialize_order_row(order) for order in rows],
            count=count,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )
    )


@staff_api
@require_http_methods(["GET", "DELETE"])
def order_detail(request, pk):
    order = get_object_or_404(_order_detail_queryset(), pk=pk)
    if request.method == "GET":
        require_perm(request.user, "orders.view_order")
        return JsonResponse({"order": serialize_order(order)})

    if not request.user.is_superuser:
        raise PermissionDenied("Only superusers can delete orders.")
    log_model_action(request, order, DELETION, "Deleted via admin API.")
    order.delete()
    return JsonResponse({"ok": True})


def _parse_target_status(data):
    target = data.get("status")
    if not isinstance(target, str) or target not in Order.Status.values:
        raise ApiError("Unknown order status.")
    return target


def _cancel_reason(target, data):
    reason = str(data.get("reason") or "").strip()
    if target == Order.Status.CANCELLED and not reason:
        return DEFAULT_CANCEL_REASON
    return reason


@staff_api
@require_POST
def order_transition(request, pk):
    require_perm(request.user, "orders.change_order")
    data = read_json(request)
    target = _parse_target_status(data)
    reason = _cancel_reason(target, data)
    order = get_object_or_404(Order, pk=pk)
    warnings = []
    try:
        transition_order(
            order, target, request=request, reason=reason, warnings=warnings
        )
    except InvalidOrderTransition as exc:
        raise ApiError(str(exc), status=409, code="invalid_transition")
    updated = _order_detail_queryset().get(pk=pk)
    return JsonResponse(
        {"order": serialize_order(updated), "warnings": warnings}
    )


@staff_api
@require_POST
def orders_bulk_transition(request):
    require_perm(request.user, "orders.change_order")
    data = read_json(request)
    target = _parse_target_status(data)
    ids = list(
        dict.fromkeys(
            parse_int_list(data.get("ids"), message="Select at least one order.")
        )
    )
    reason = _cancel_reason(target, data)
    orders = {order.pk: order for order in Order.objects.filter(pk__in=ids)}
    updated = 0
    results = []
    errors = []
    warnings = []
    for order_id in ids:
        order = orders.get(order_id)
        if order is None:
            message = f"Order #{order_id} not found."
            results.append({"id": order_id, "ok": False, "error": message})
            errors.append(message)
            continue
        order_warnings = []
        try:
            transition_order(
                order,
                target,
                request=request,
                reason=reason,
                warnings=order_warnings,
            )
        except InvalidOrderTransition as exc:
            message = str(exc)
            results.append({"id": order_id, "ok": False, "error": message})
            errors.append(message)
        else:
            updated += 1
            results.append({"id": order_id, "ok": True})
            warnings.extend(order_warnings)
    return JsonResponse(
        {
            "updated": updated,
            "results": results,
            "errors": errors,
            "warnings": warnings,
        }
    )
