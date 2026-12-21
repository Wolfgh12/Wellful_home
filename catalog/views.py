from decimal import Decimal
from io import BytesIO
import re
from urllib.parse import quote, urlparse

import barcode as pybarcode
from barcode.writer import ImageWriter
import qrcode
from qrcode.constants import ERROR_CORRECT_H
from reportlab.graphics import renderPDF
from reportlab.graphics.barcode import code128, qr as rl_qr
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from django.core.cache import cache
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.templatetags.static import static
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.contrib.auth.decorators import login_required, user_passes_test
from django.views.decorators.http import require_GET, require_POST
from django.contrib import messages
from django.db import transaction
from django.db.models import ProtectedError, Case, When, Value, IntegerField, Q
from django.db.models.functions import Lower
from .models import Category, Product, ProductImage, Order, OrderItem
from .forms import ProductCreateForm, QuickWhatsAppOrderForm

CANONICAL_SITE_URL = "https://wellfulhome.com/"
ALLOWED_QR_HOSTS = {"wellfulhome.com", "www.wellfulhome.com", "localhost", "127.0.0.1"}


def _get_client_ip(request):
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "unknown")


@require_GET
def site_qr_code(request):
    """
    Security-hardened QR generator:
    - Destination is strictly locked to CANONICAL_SITE_URL (zero open-redirect risk).
    - Per-IP rate-limited and cached in memory to prevent CPU abuse.
    """
    client_ip = _get_client_ip(request)
    rate_key = f"qr_rate:{client_ip}"
    hits = cache.get(rate_key, 0)
    if hits >= 60:
        return HttpResponse("Too many requests.", status=429)
    cache.set(rate_key, hits + 1, timeout=60)

    png_bytes = cache.get("wellfulhome_canonical_qr_png")
    if png_bytes is None:
        qr = qrcode.QRCode(
            version=None,
            error_correction=ERROR_CORRECT_H,
            box_size=14,
            border=4,
        )
        qr.add_data(CANONICAL_SITE_URL)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#064e3b", back_color="#ffffff").convert("RGB")
        buffer = BytesIO()
        img.save(buffer, format="PNG", optimize=True)
        png_bytes = buffer.getvalue()
        cache.set("wellfulhome_canonical_qr_png", png_bytes, timeout=86400)

    response = HttpResponse(png_bytes, content_type="image/png")
    response["Cache-Control"] = "public, max-age=86400"
    response["X-Content-Type-Options"] = "nosniff"
    if request.GET.get("download") == "1":
        response["Content-Disposition"] = 'attachment; filename="wellfulhome-qr.png"'
    else:
        response["Content-Disposition"] = 'inline; filename="wellfulhome-qr.png"'
    return response


def get_ordered_categories():
    return Category.objects.annotate(
        is_locked_order=Case(
            When(availability_status=Category.AvailabilityStatus.COMING_SOON, then=Value(1)),
            default=Value(0),
            output_field=IntegerField(),
        )
    ).order_by('is_locked_order', Lower('name'))


@require_GET
def home(request):
    return render(request, 'home.html')


@require_GET
def department_list(request):
    categories = get_ordered_categories().exclude(
        availability_status=Category.AvailabilityStatus.COMING_SOON
    )
    return render(request, 'catalog/departments.html', {
        'categories': categories,
    })


def product_list(request):
    categories = get_ordered_categories().exclude(
        availability_status=Category.AvailabilityStatus.COMING_SOON
    )
    products = (
        Product.objects.filter(is_active=True)
        .exclude(category__availability_status=Category.AvailabilityStatus.COMING_SOON)
        .select_related('category')
        .order_by('-created_at')
    )
    
    context = {
        'categories': categories,
        'products': products,
    }
    return render(request, 'catalog/product_list.html', context)


def category_detail(request, slug):
    category = get_object_or_404(Category, slug=slug)
    is_staff_user = request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser)
    if category.is_locked and not is_staff_user:
        messages.info(request, f"{category.name} is currently Coming Soon. Please check back shortly or contact our wholesale desk.")
        return redirect('home')

    products = (
        category.products.filter(is_active=True)
        .select_related('category')
        .order_by('-created_at')
    )
    all_categories = get_ordered_categories().exclude(
        availability_status=Category.AvailabilityStatus.COMING_SOON
    )
    
    context = {
        'category': category,
        'products': products,
        'all_categories': all_categories,
    }
    return render(request, 'catalog/category_detail.html', context)


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.select_related('category'),
        slug=slug,
        is_active=True
    )
    is_staff_user = request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser)
    if product.category.is_locked and not is_staff_user:
        messages.info(request, f"{product.category.name} is currently Coming Soon.")
        return redirect('home')

    related_products = (
        Product.objects.filter(category=product.category, is_active=True)
        .exclude(id=product.id)
        .order_by('-created_at')[:3]
    )

    # Track viewed product IDs in session (most recent first, up to 8 unique)
    viewed = request.session.get('viewed_product_ids', [])
    if product.id in viewed:
        viewed.remove(product.id)
    viewed.insert(0, product.id)
    request.session['viewed_product_ids'] = viewed[:8]
    request.session.modified = True

    order_form = QuickWhatsAppOrderForm()
    context = {
        'product': product,
        'related_products': related_products,
        'order_form': order_form,
        'pack_3d': _get_product_3d_config(product),
        'cart_data': _build_cart_payload(request),
    }
    return render(request, 'catalog/product_detail.html', context)


def _get_product_3d_config(product):
    """Return 3D viewer config for Wellfulcare Adult Briefs (M, L, XL), or None."""
    haystack = re.sub(r'[\-_/]+', ' ', f"{product.slug} {product.name} {product.sku}".lower())
    is_brief = 'diaper' in haystack or 'brief' in haystack
    if not is_brief:
        return None

    size_key = None
    if re.search(r'\b(xl|extra\s*large)\b', haystack):
        size_key = 'xl'
    elif re.search(r'\b(l|large)\b', haystack):
        size_key = 'l'
    elif re.search(r'\b(m|medium)\b', haystack):
        size_key = 'm'
    if not size_key:
        return None

    return {
        'size': size_key,
        'maskBarcode': False,
        'textures': {
            'm': static('images/products/3d/wellfulcare-m.jpg'),
            'l': static('images/products/3d/wellfulcare-l.jpg'),
            'xl': static('images/products/3d/wellfulcare-xl.jpg'),
        },
    }


@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
@require_POST
def admin_pillar_status_update(request, category_id):
    category = get_object_or_404(Category, id=category_id)
    new_status = request.POST.get('availability_status')
    valid_statuses = {choice[0] for choice in Category.AvailabilityStatus.choices}

    if new_status in valid_statuses:
        category.availability_status = new_status
        category.save(update_fields=['availability_status'])
        messages.success(
            request,
            f"Updated '{category.name}' ({category.get_pillar_type_display()}) to {category.get_availability_status_display()}."
        )
    else:
        messages.error(request, "Invalid pillar availability status selected.")

    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER')
    if next_url and url_has_allowed_host_and_scheme(
        url=next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)
    return redirect('accounts:admin_dashboard')

@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
def admin_product_create(request):
    initial_data = {}
    category_id = request.GET.get('category')
    if category_id:
        initial_data['category'] = category_id

    if request.method == 'POST':
        form = ProductCreateForm(request.POST, request.FILES)
        if form.is_valid():
            product = form.save()
            gallery_files = request.FILES.getlist('gallery_images')
            for img in gallery_files[:10]:
                ProductImage.objects.create(product=product, image=img)
            messages.success(request, f"Product '{product.name}' was successfully added to {product.category.name}!")
            return redirect('accounts:admin_dashboard')
    else:
        form = ProductCreateForm(initial=initial_data)

    categories = Category.objects.all().order_by('name')
    context = {
        'form': form,
        'categories': categories,
        'selected_category_id': category_id,
        'is_edit': False,
    }
    return render(request, 'catalog/admin_product_create.html', context)


@require_POST
def quick_order_checkout(request, product_id):
    product = get_object_or_404(Product.objects.select_related('category'), id=product_id, is_active=True)
    is_staff_user = request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser)
    if product.category.is_locked and not is_staff_user:
        messages.info(request, f"{product.category.name} is currently Coming Soon.")
        return redirect('home')
    form = QuickWhatsAppOrderForm(request.POST)

    if form.is_valid():
        customer_name = form.cleaned_data['customer_name']
        customer_phone = form.cleaned_data['customer_phone']
        customer_email = form.cleaned_data.get('customer_email')
        digital_address = form.cleaned_data['digital_address']
        google_maps_url = form.cleaned_data.get('google_maps_url', '')
        quantity = form.cleaned_data.get('quantity', 1)
        delivery_notes = form.cleaned_data.get('delivery_notes', '')

        total_amount = product.price_ghs * quantity

        order = Order.objects.create(
            user=request.user if request.user.is_authenticated else None,
            customer_name=customer_name,
            customer_email=customer_email or None,
            delivery_phone=customer_phone,
            digital_address=digital_address,
            google_maps_url=google_maps_url,
            delivery_notes=delivery_notes,
            total_amount_ghs=total_amount,
            status=Order.Status.PROCESSING,
        )

        OrderItem.objects.create(
            order=order,
            product=product,
            quantity=quantity,
            unit_price_ghs=product.price_ghs,
        )

        # Build personalized WhatsApp message payload
        msg_lines = [
            f"Hello Wellful Home! My name is *{customer_name}*.",
            f"I have placed Order *#{order.order_number}* on your website for:",
            f"• *{product.name}* (Qty: {quantity}) - *GHS {total_amount:.2f}*",
            f"• *GhanaPost GPS / Location:* {digital_address}",
        ]
        if google_maps_url:
            msg_lines.append(f"• *Live Google Maps Pin:* {google_maps_url}")
        msg_lines.append(f"• *Contact Phone:* {customer_phone}")
        if customer_email:
            msg_lines.append(f"• *Email:* {customer_email}")
        if delivery_notes:
            msg_lines.append(f"• *Delivery Landmark / Notes:* {delivery_notes}")
        msg_lines.append("Please confirm product availability and dispatch time!")

        encoded_message = quote("\n".join(msg_lines))
        return redirect(f"https://wa.me/233279355385?text={encoded_message}")

    messages.error(request, "Please verify your delivery details and submit again.")
    return redirect('catalog:product_detail', slug=product.slug)


# -----------------------------------------
# Session-Backed Mini-Cart (Server-Priced & CSRF/Rate-Limit Hardened)
# -----------------------------------------

CART_SESSION_KEY = 'wellful_cart'
CART_MAX_ITEMS = 25
CART_MAX_QTY_PER_ITEM = 999
ALLOWED_MAPS_PREFIXES = (
    'https://maps.google.com/',
    'https://www.google.com/maps/',
)


def _clean_single_line(value):
    return re.sub(r'[\r\n]+', ' ', str(value or '')).strip()


def _sanitize_maps_url(raw_url):
    cleaned = _clean_single_line(raw_url)
    if cleaned and cleaned.startswith(ALLOWED_MAPS_PREFIXES):
        return cleaned
    return ''


def _cart_json_response(payload, status=200):
    response = JsonResponse(payload, status=status)
    response['X-Content-Type-Options'] = 'nosniff'
    response['Cache-Control'] = 'no-store'
    return response


def _get_sanitized_cart_dict(request):
    raw = request.session.get(CART_SESSION_KEY, {})
    if not isinstance(raw, dict):
        return {}
    cleaned = {}
    for k, v in raw.items():
        if len(cleaned) >= CART_MAX_ITEMS:
            break
        if str(k).isdigit():
            try:
                qty = int(v)
            except (TypeError, ValueError):
                continue
            if 1 <= qty <= CART_MAX_QTY_PER_ITEM:
                cleaned[str(int(k))] = qty
    return cleaned


def _build_cart_payload(request):
    is_staff_user = request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser)
    cart_dict = _get_sanitized_cart_dict(request)
    if not cart_dict:
        return {
            'items': [],
            'item_count': 0,
            'total_qty': 0,
            'subtotal_ghs': '0.00',
            'subtotal_display': '0.00',
        }

    product_ids = [int(pid) for pid in cart_dict.keys()]
    qs = Product.objects.filter(id__in=product_ids, is_active=True).select_related('category')
    if not is_staff_user:
        qs = qs.exclude(category__availability_status=Category.AvailabilityStatus.COMING_SOON)
    products_map = {str(p.id): p for p in qs}

    items = []
    subtotal = Decimal('0.00')
    total_qty = 0
    pruned = False

    for pid_str, qty in cart_dict.items():
        prod = products_map.get(pid_str)
        if not prod:
            pruned = True
            continue
        unit_price = prod.price_ghs
        line_total = unit_price * qty
        subtotal += line_total
        total_qty += qty
        items.append({
            'id': prod.id,
            'name': prod.name,
            'sku': prod.sku,
            'url': reverse('catalog:product_detail', kwargs={'slug': prod.slug}),
            'update_url': reverse('catalog:cart_update', kwargs={'product_id': prod.id}),
            'remove_url': reverse('catalog:cart_remove', kwargs={'product_id': prod.id}),
            'image_url': prod.image.url if prod.image else '',
            'unit_price_ghs': f"{unit_price:.2f}",
            'unit_price_display': f"{unit_price:,.2f}",
            'quantity': qty,
            'line_total_ghs': f"{line_total:.2f}",
            'line_total_display': f"{line_total:,.2f}",
            'in_stock': prod.stock_quantity > 0,
        })

    if pruned:
        request.session[CART_SESSION_KEY] = {str(item['id']): item['quantity'] for item in items}
        request.session.modified = True

    return {
        'items': items,
        'item_count': len(items),
        'total_qty': total_qty,
        'subtotal_ghs': f"{subtotal:.2f}",
        'subtotal_display': f"{subtotal:,.2f}",
    }


def _safe_cart_redirect(request, fallback='catalog:product_list'):
    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER')
    if next_url and url_has_allowed_host_and_scheme(
        url=next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)
    return redirect(fallback)


@require_GET
def cart_detail_api(request):
    return _cart_json_response({'ok': True, 'cart': _build_cart_payload(request)})


@require_POST
def cart_add(request, product_id):
    if not _check_scan_rate_limit(request, bucket="cart_write", limit=90):
        return _cart_json_response({'ok': False, 'error': 'Too many updates. Please wait a moment.'}, status=429)

    product = get_object_or_404(Product.objects.select_related('category'), id=product_id, is_active=True)
    is_staff_user = request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser)
    if product.category.is_locked and not is_staff_user:
        return _cart_json_response({'ok': False, 'error': f"{product.category.name} is currently Coming Soon."}, status=403)

    try:
        qty = int(request.POST.get('quantity', 1))
    except (TypeError, ValueError):
        return _cart_json_response({'ok': False, 'error': 'Enter a valid whole number quantity.'}, status=400)

    if qty < 1 or qty > CART_MAX_QTY_PER_ITEM:
        return _cart_json_response({'ok': False, 'error': f'Quantity must be between 1 and {CART_MAX_QTY_PER_ITEM}.'}, status=400)

    cart = _get_sanitized_cart_dict(request)
    pid_str = str(product.id)
    if pid_str not in cart and len(cart) >= CART_MAX_ITEMS:
        return _cart_json_response({'ok': False, 'error': f'Your basket is limited to {CART_MAX_ITEMS} different products.'}, status=400)

    cart[pid_str] = min(cart.get(pid_str, 0) + qty, CART_MAX_QTY_PER_ITEM)
    request.session[CART_SESSION_KEY] = cart
    request.session.modified = True

    return _cart_json_response({
        'ok': True,
        'message': f"Added {qty} × {product.name} to your basket.",
        'cart': _build_cart_payload(request),
    })


@require_POST
def cart_update(request, product_id):
    if not _check_scan_rate_limit(request, bucket="cart_write", limit=90):
        return _cart_json_response({'ok': False, 'error': 'Too many updates. Please wait a moment.'}, status=429)

    try:
        qty = int(request.POST.get('quantity', 1))
    except (TypeError, ValueError):
        return _cart_json_response({'ok': False, 'error': 'Enter a valid whole number quantity.'}, status=400)

    cart = _get_sanitized_cart_dict(request)
    pid_str = str(product_id)

    if qty <= 0:
        cart.pop(pid_str, None)
    else:
        product = get_object_or_404(Product.objects.select_related('category'), id=product_id, is_active=True)
        is_staff_user = request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser)
        if product.category.is_locked and not is_staff_user:
            return _cart_json_response({'ok': False, 'error': f"{product.category.name} is currently Coming Soon."}, status=403)
        cart[pid_str] = min(qty, CART_MAX_QTY_PER_ITEM)

    request.session[CART_SESSION_KEY] = cart
    request.session.modified = True
    return _cart_json_response({'ok': True, 'cart': _build_cart_payload(request)})


@require_POST
def cart_remove(request, product_id):
    if not _check_scan_rate_limit(request, bucket="cart_write", limit=90):
        return _cart_json_response({'ok': False, 'error': 'Too many updates. Please wait a moment.'}, status=429)

    cart = _get_sanitized_cart_dict(request)
    cart.pop(str(product_id), None)
    request.session[CART_SESSION_KEY] = cart
    request.session.modified = True
    return _cart_json_response({'ok': True, 'cart': _build_cart_payload(request)})


@require_POST
def cart_clear(request):
    if not _check_scan_rate_limit(request, bucket="cart_write", limit=90):
        return _cart_json_response({'ok': False, 'error': 'Too many updates. Please wait a moment.'}, status=429)

    request.session.pop(CART_SESSION_KEY, None)
    request.session.modified = True
    return _cart_json_response({
        'ok': True,
        'message': 'All selected products have been removed.',
        'cart': _build_cart_payload(request),
    })


@require_POST
def cart_checkout(request):
    if not _check_scan_rate_limit(request, bucket="cart_checkout", limit=20):
        messages.error(request, "Too many order attempts. Please wait a minute and try again.")
        return _safe_cart_redirect(request)

    cart_dict = _get_sanitized_cart_dict(request)
    if not cart_dict:
        messages.error(request, "Your order basket is empty. Add at least one item before checking out.")
        return _safe_cart_redirect(request)

    # Supply dummy quantity=1 so QuickWhatsAppOrderForm validates contact/delivery fields cleanly
    post_data = request.POST.copy()
    post_data['quantity'] = '1'
    form = QuickWhatsAppOrderForm(post_data)
    if not form.is_valid():
        messages.error(request, "Please verify your delivery details and submit again.")
        return _safe_cart_redirect(request)

    is_staff_user = request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser)
    product_ids = [int(pid) for pid in cart_dict.keys()]
    qs = Product.objects.filter(id__in=product_ids, is_active=True).select_related('category')
    if not is_staff_user:
        qs = qs.exclude(category__availability_status=Category.AvailabilityStatus.COMING_SOON)
    products_map = {str(p.id): p for p in qs}

    line_entries = []
    grand_total = Decimal('0.00')
    for pid_str, qty in cart_dict.items():
        prod = products_map.get(pid_str)
        if not prod:
            continue
        unit_price = prod.price_ghs
        line_total = unit_price * qty
        grand_total += line_total
        line_entries.append((prod, qty, unit_price, line_total))

    if not line_entries:
        request.session[CART_SESSION_KEY] = {}
        request.session.modified = True
        messages.error(request, "The items in your basket are no longer available.")
        return _safe_cart_redirect(request)

    customer_name = _clean_single_line(form.cleaned_data['customer_name'])
    customer_phone = _clean_single_line(form.cleaned_data['customer_phone'])
    customer_email = _clean_single_line(form.cleaned_data.get('customer_email') or '')
    digital_address = _clean_single_line(form.cleaned_data['digital_address'])
    google_maps_url = _sanitize_maps_url(form.cleaned_data.get('google_maps_url', ''))
    delivery_notes = _clean_single_line(form.cleaned_data.get('delivery_notes', ''))

    with transaction.atomic():
        order = Order.objects.create(
            user=request.user if request.user.is_authenticated else None,
            customer_name=customer_name,
            customer_email=customer_email or None,
            delivery_phone=customer_phone,
            digital_address=digital_address,
            google_maps_url=google_maps_url,
            delivery_notes=delivery_notes,
            total_amount_ghs=grand_total,
            status=Order.Status.PROCESSING,
        )
        for prod, qty, unit_price, _line_total in line_entries:
            OrderItem.objects.create(
                order=order,
                product=prod,
                quantity=qty,
                unit_price_ghs=unit_price,
            )

    request.session[CART_SESSION_KEY] = {}
    request.session.modified = True

    msg_lines = [
        f"Hello Wellful Home! My name is *{customer_name}*.",
        f"I have placed Order *#{order.order_number}* on your website for:",
    ]
    for prod, qty, _unit_price, line_total in line_entries:
        msg_lines.append(f"• *{prod.name}* (SKU: {prod.sku} | Qty: {qty}) - *GHS {line_total:,.2f}*")
    msg_lines.extend([
        f"• *Order Total:* *GHS {grand_total:,.2f}*",
        f"• *GhanaPost GPS / Location:* {digital_address}",
    ])
    if google_maps_url:
        msg_lines.append(f"• *Live Google Maps Pin:* {google_maps_url}")
    msg_lines.append(f"• *Contact Phone:* {customer_phone}")
    if customer_email:
        msg_lines.append(f"• *Email:* {customer_email}")
    if delivery_notes:
        msg_lines.append(f"• *Delivery Landmark / Notes:* {delivery_notes}")
    msg_lines.append("Please confirm availability and dispatch time!")

    encoded_message = quote("\n".join(msg_lines))
    return redirect(f"https://wa.me/233279355385?text={encoded_message}")


@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
def admin_product_edit(request, product_id):
    product = get_object_or_404(Product, id=product_id)

    # Handle deletion of an individual gallery image
    delete_img_id = request.POST.get('delete_gallery_image_id')
    if delete_img_id:
        ProductImage.objects.filter(id=delete_img_id, product=product).delete()
        messages.success(request, "Gallery photo removed.")
        return redirect('catalog:admin_product_edit', product_id=product.id)

    if request.method == 'POST':
        form = ProductCreateForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            updated_product = form.save()
            gallery_files = request.FILES.getlist('gallery_images')
            current_count = product.gallery_images.count()
            available_slots = max(0, 10 - current_count)
            for img in gallery_files[:available_slots]:
                ProductImage.objects.create(product=updated_product, image=img)
            messages.success(request, f"Product '{updated_product.name}' was successfully updated!")
            return redirect('accounts:admin_dashboard')
    else:
        form = ProductCreateForm(instance=product)

    categories = Category.objects.all().order_by('name')
    context = {
        'form': form,
        'product': product,
        'categories': categories,
        'is_edit': True,
    }
    return render(request, 'catalog/admin_product_create.html', context)


@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
@require_POST
def admin_product_delete(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    product_name = product.name
    try:
        product.delete()
        messages.success(request, f"Product '{product_name}' was removed from the catalog.")
    except ProtectedError:
        messages.error(
            request, 
            f"Cannot delete '{product_name}' because it is linked to completed customer orders. Deselect 'Active on Storefront' to hide it instead."
        )
    return redirect('accounts:admin_dashboard')


# -----------------------------------------
# Hybrid Barcode, Product QR, Live Shop Scanner & Bulk A4 PDF Labels
# -----------------------------------------

def _check_scan_rate_limit(request, bucket="scan", limit=60):
    client_ip = _get_client_ip(request)
    rate_key = f"wf_rate:{bucket}:{client_ip}"
    hits = cache.get(rate_key, 0)
    if hits >= limit:
        return False
    cache.set(rate_key, hits + 1, timeout=60)
    return True


@require_GET
def barcode_scanner_page(request):
    """
    Live Phone Camera (1D Code 128 / EAN / UPC + 2D QR) & USB Scanner Price Checker.
    Automatically elevates display when viewed by authenticated Staff/Supreme Admin.
    """
    is_staff_user = request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser)
    return render(request, 'catalog/scanner.html', {
        'is_staff_user': is_staff_user,
    })


@require_GET
def api_barcode_lookup(request):
    """
    Hardened JSON lookup for scanned 1D barcodes, SKUs, or Wellful product QR URLs.
    - Public users only see active, unlocked storefront products & public GHS price.
    - Staff users also receive live warehouse stock & management links.
    """
    if not _check_scan_rate_limit(request, bucket="api_scan", limit=60):
        return JsonResponse({'found': False, 'error': 'Too many scan requests. Please wait a moment.'}, status=429)

    raw_code = (request.GET.get('code') or '').strip()
    if not raw_code or len(raw_code) > 255:
        return JsonResponse({'found': False, 'error': 'Invalid or empty barcode.'}, status=400)

    is_staff_user = request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser)
    base_qs = Product.objects.select_related('category')
    if not is_staff_user:
        base_qs = base_qs.filter(is_active=True).exclude(
            category__availability_status=Category.AvailabilityStatus.COMING_SOON
        )

    product = None

    # 1. If a Wellful Home product QR URL was scanned, extract slug safely
    if raw_code.startswith(('http://', 'https://')):
        parsed = urlparse(raw_code)
        host = (parsed.hostname or '').lower()
        if host in ALLOWED_QR_HOSTS:
            match = re.search(r'/catalog/product/([a-zA-Z0-9\-_]+)/?$', parsed.path)
            if match:
                product = base_qs.filter(slug=match.group(1)).first()
    else:
        # 2. Validate 1D barcode / SKU string against strict whitelist
        cleaned = raw_code.upper()
        if not re.fullmatch(r'[A-Z0-9\-_.]{2,64}', cleaned):
            return JsonResponse({'found': False, 'error': 'Unrecognized barcode format.'}, status=400)
        product = base_qs.filter(Q(barcode__iexact=cleaned) | Q(sku__iexact=cleaned)).first()

    if not product:
        return JsonResponse({'found': False, 'error': 'No matching product found in Wellful Home catalog.'}, status=404)

    payload = {
        'found': True,
        'name': product.name,
        'category': product.category.name,
        'sku': product.sku,
        'barcode': product.barcode or '',
        'price_ghs': f"{product.price_ghs:,.2f}",
        'in_stock': product.stock_quantity > 0,
        'description': product.description[:180],
        'image_url': product.image.url if product.image else '',
        'product_url': reverse('catalog:product_detail', kwargs={'slug': product.slug}),
        'is_staff_view': is_staff_user,
    }

    if is_staff_user:
        payload['stock_quantity'] = product.stock_quantity
        payload['is_active'] = product.is_active
        payload['edit_url'] = reverse('catalog:admin_product_edit', kwargs={'product_id': product.id})
        payload['label_pdf_url'] = f"{reverse('catalog:admin_bulk_labels_pdf')}?product_id={product.id}&copies=1"

    response = JsonResponse(payload)
    response['X-Content-Type-Options'] = 'nosniff'
    response['Cache-Control'] = 'no-store'
    return response


@require_GET
def product_qr_code(request, slug):
    """
    Canonical Product QR Code pointing strictly to https://wellfulhome.com/catalog/product/<slug>/.
    """
    if not _check_scan_rate_limit(request, bucket="prod_qr", limit=60):
        return HttpResponse("Too many requests.", status=429)

    product = get_object_or_404(Product.objects.select_related('category'), slug=slug)
    is_staff_user = request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser)
    if (not product.is_active or product.category.is_locked) and not is_staff_user:
        return HttpResponse("Product unavailable.", status=404)

    cache_key = f"wf_prod_qr_png:{product.id}:{product.slug}"
    png_bytes = cache.get(cache_key)
    if png_bytes is None:
        canonical_product_url = f"{CANONICAL_SITE_URL}catalog/product/{product.slug}/"
        qr_obj = qrcode.QRCode(
            version=None,
            error_correction=ERROR_CORRECT_H,
            box_size=12,
            border=3,
        )
        qr_obj.add_data(canonical_product_url)
        qr_obj.make(fit=True)
        img = qr_obj.make_image(fill_color="#064e3b", back_color="#ffffff").convert("RGB")
        buf = BytesIO()
        img.save(buf, format="PNG", optimize=True)
        png_bytes = buf.getvalue()
        cache.set(cache_key, png_bytes, timeout=3600)

    response = HttpResponse(png_bytes, content_type="image/png")
    response["Cache-Control"] = "public, max-age=3600"
    response["X-Content-Type-Options"] = "nosniff"
    if request.GET.get("download") == "1":
        response["Content-Disposition"] = f'attachment; filename="{product.slug}-qr.png"'
    else:
        response["Content-Disposition"] = f'inline; filename="{product.slug}-qr.png"'
    return response


@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
@require_GET
def admin_product_barcode_png(request, product_id):
    """
    Staff-only Code 128 PNG barcode image for dashboard preview or standalone printing.
    """
    product = get_object_or_404(Product, id=product_id)
    if not product.barcode:
        product.save()

    code128_cls = pybarcode.get_barcode_class('code128')
    bc = code128_cls(product.barcode, writer=ImageWriter())
    buf = BytesIO()
    bc.write(buf, options={
        'module_width': 0.35,
        'module_height': 14.0,
        'quiet_zone': 4.0,
        'font_size': 11,
        'text_distance': 4.0,
        'background': '#ffffff',
        'foreground': '#000000',
    })

    response = HttpResponse(buf.getvalue(), content_type="image/png")
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "no-store"
    if request.GET.get("download") == "1":
        response["Content-Disposition"] = f'attachment; filename="{product.sku}-barcode.png"'
    else:
        response["Content-Disposition"] = f'inline; filename="{product.sku}-barcode.png"'
    return response


@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
def admin_bulk_labels_pdf(request):
    """
    Staff-only A4 Hybrid Print-Sheet PDF Exporter (2 columns x 5 rows = 10 labels/page).
    Each label combines:
      - Wellful Home header & pillar tag
      - Product name & bold GHS price
      - Vector Code 128 barcode (for USB guns & /catalog/scan/ phone camera)
      - Vector Product QR code (for any smartphone camera -> instant price & specs page)
    """
    try:
        copies = int(request.POST.get('copies') or request.GET.get('copies') or 1)
    except (ValueError, TypeError):
        copies = 1
    copies = max(1, min(copies, 20))

    if request.method == 'POST':
        export_all = request.POST.get('export_all') == '1'
        if export_all:
            selected_products = list(
                Product.objects.filter(is_active=True).select_related('category').order_by('category__name', 'name')
            )
        else:
            raw_ids = request.POST.getlist('product_ids')
            valid_ids = [int(pid) for pid in raw_ids if str(pid).isdigit()]
            selected_products = list(
                Product.objects.filter(id__in=valid_ids).select_related('category').order_by('category__name', 'name')
            )
    else:
        single_id = request.GET.get('product_id')
        if single_id and str(single_id).isdigit():
            selected_products = list(
                Product.objects.filter(id=int(single_id)).select_related('category')
            )
        elif request.GET.get('all') == '1':
            selected_products = list(
                Product.objects.filter(is_active=True).select_related('category').order_by('category__name', 'name')
            )
        else:
            selected_products = []

    if not selected_products:
        messages.error(request, "Select at least one product to export hybrid labels.")
        return redirect('accounts:admin_dashboard')

    # Build expanded label queue (hard cap at 120 labels per PDF to prevent memory abuse)
    label_queue = []
    for prod in selected_products:
        if not prod.barcode:
            prod.save()
        for _ in range(copies):
            if len(label_queue) < 120:
                label_queue.append(prod)

    buf = BytesIO()
    pdf = canvas.Canvas(buf, pagesize=A4)
    pdf.setTitle("Wellful Home - Hybrid Barcode & QR Labels")

    page_w, page_h = A4
    margin_x = 10 * mm
    margin_y = 11 * mm
    cols = 2
    rows = 5
    gap_x = 4 * mm
    gap_y = 4 * mm
    card_w = (page_w - (2 * margin_x) - gap_x) / cols
    card_h = (page_h - (2 * margin_y) - ((rows - 1) * gap_y)) / rows

    emerald_dark = colors.HexColor("#064e3b")
    emerald_accent = colors.HexColor("#059669")
    border_grey = colors.HexColor("#d6d3d1")
    text_dark = colors.HexColor("#1c1917")
    text_muted = colors.HexColor("#57534e")

    per_page = cols * rows

    for idx, prod in enumerate(label_queue):
        slot = idx % per_page
        if idx > 0 and slot == 0:
            pdf.showPage()

        col = slot % cols
        row = slot // cols

        x = margin_x + col * (card_w + gap_x)
        y = page_h - margin_y - ((row + 1) * card_h) - (row * gap_y)

        # Outer Cut-Guide Card
        pdf.saveState()
        pdf.setStrokeColor(border_grey)
        pdf.setDash(2, 2)
        pdf.setLineWidth(0.6)
        pdf.roundRect(x, y, card_w, card_h, 3 * mm, stroke=1, fill=0)
        pdf.restoreState()

        # Top Emerald Brand Strip
        header_h = 7.5 * mm
        pdf.saveState()
        pdf.setFillColor(emerald_dark)
        pdf.roundRect(x, y + card_h - header_h, card_w, header_h, 2 * mm, stroke=0, fill=1)
        pdf.rect(x, y + card_h - header_h, card_w, 2.5 * mm, stroke=0, fill=1)
        pdf.setFillColor(colors.white)
        pdf.setFont("Helvetica-Bold", 7.5)
        pdf.drawString(x + 3 * mm, y + card_h - 5.1 * mm, "WELLFUL HOME")
        pdf.setFont("Helvetica", 6.5)
        pdf.drawRightString(x + card_w - 3 * mm, y + card_h - 5.1 * mm, prod.category.name[:24].upper())
        pdf.restoreState()

        # Left Content Zone: Product Title, Price, SKU, Vector Code 128 Barcode
        title_text = prod.name if len(prod.name) <= 34 else prod.name[:33] + "…"
        pdf.setFillColor(text_dark)
        pdf.setFont("Helvetica-Bold", 8.5)
        pdf.drawString(x + 3 * mm, y + card_h - 13 * mm, title_text)

        # Prominent GHS Price Tag
        pdf.setFillColor(emerald_accent)
        pdf.setFont("Helvetica-Bold", 13)
        pdf.drawString(x + 3 * mm, y + card_h - 20.5 * mm, f"GHS {prod.price_ghs:,.2f}")

        pdf.setFillColor(text_muted)
        pdf.setFont("Helvetica", 6.5)
        pdf.drawString(x + 3 * mm, y + card_h - 24.5 * mm, f"SKU: {prod.sku}")

        # Vector Code 128 Barcode (Auto-scaled to fit cleanly in left zone)
        bc_val = prod.barcode
        max_bc_w = 57 * mm
        bc_bar_w = 0.31 * mm
        bc_obj = code128.Code128(bc_val, barHeight=13.5 * mm, barWidth=bc_bar_w, lquiet=1.5 * mm, rquiet=1.5 * mm)
        if bc_obj.width > max_bc_w:
            scaled_w = max(bc_bar_w * (max_bc_w / bc_obj.width), 0.17 * mm)
            bc_obj = code128.Code128(bc_val, barHeight=13.5 * mm, barWidth=scaled_w, lquiet=1.5 * mm, rquiet=1.5 * mm)
        bc_obj.drawOn(pdf, x + 1.5 * mm, y + 6.5 * mm)

        # Human-Readable Barcode Number Under Bars
        pdf.setFillColor(text_dark)
        pdf.setFont("Courier-Bold", 7.5)
        pdf.drawString(x + 3.5 * mm, y + 2.8 * mm, bc_val)

        # Right Zone: Vector Product QR Code (Scannable by any normal smartphone camera)
        qr_url = f"{CANONICAL_SITE_URL}catalog/product/{prod.slug}/"
        qr_widget = rl_qr.QrCodeWidget(qr_url, barLevel='H')
        bounds = qr_widget.getBounds()
        qr_w = bounds[2] - bounds[0]
        qr_h = bounds[3] - bounds[1]
        qr_size = 25 * mm
        drawing = Drawing(qr_size, qr_size, transform=[qr_size / qr_w, 0, 0, qr_size / qr_h, 0, 0])
        drawing.add(qr_widget)
        qr_x = x + card_w - qr_size - 2.5 * mm
        qr_y = y + 7.5 * mm
        renderPDF.draw(drawing, pdf, qr_x, qr_y)

        # QR Caption
        pdf.setFillColor(emerald_dark)
        pdf.setFont("Helvetica-Bold", 6)
        pdf.drawCentredString(qr_x + (qr_size / 2), y + 4.3 * mm, "SCAN QR FOR SPECS")
        pdf.setFillColor(text_muted)
        pdf.setFont("Helvetica", 5.5)
        pdf.drawCentredString(qr_x + (qr_size / 2), y + 2.1 * mm, "wellfulhome.com")

    pdf.save()
    pdf_bytes = buf.getvalue()
    buf.close()

    filename = f"wellfulhome-{selected_products[0].sku}-label.pdf" if len(selected_products) == 1 else "wellfulhome-bulk-labels.pdf"
    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="{filename}"'
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "no-store"
    return response