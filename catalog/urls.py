from django.urls import path
from . import views

app_name = 'catalog'

urlpatterns = [
    path('', views.product_list, name='product_list'),
    path('departments/', views.department_list, name='department_list'),
    path('qr/', views.site_qr_code, name='site_qr_code'),
    path('scan/', views.barcode_scanner_page, name='barcode_scanner'),
    path('api/scan-lookup/', views.api_barcode_lookup, name='api_barcode_lookup'),
    path('category/<slug:slug>/', views.category_detail, name='category_detail'),
    path('product/<slug:slug>/', views.product_detail, name='product_detail'),
    path('product/<slug:slug>/qr.png', views.product_qr_code, name='product_qr_code'),
    path('product/<int:product_id>/quick-order/', views.quick_order_checkout, name='quick_order_checkout'),
    path('portal/pillar/<int:category_id>/status/', views.admin_pillar_status_update, name='admin_pillar_status_update'),
    path('portal/product/add/', views.admin_product_create, name='admin_product_create'),
    path('portal/product/<int:product_id>/edit/', views.admin_product_edit, name='admin_product_edit'),
    path('portal/product/<int:product_id>/delete/', views.admin_product_delete, name='admin_product_delete'),
    path('portal/product/<int:product_id>/barcode.png', views.admin_product_barcode_png, name='admin_product_barcode_png'),
    path('portal/labels/pdf/', views.admin_bulk_labels_pdf, name='admin_bulk_labels_pdf'),
    path('cart/', views.cart_detail_api, name='cart_detail_api'),
    path('cart/add/<int:product_id>/', views.cart_add, name='cart_add'),
    path('cart/update/<int:product_id>/', views.cart_update, name='cart_update'),
    path('cart/remove/<int:product_id>/', views.cart_remove, name='cart_remove'),
    path('cart/clear/', views.cart_clear, name='cart_clear'),
    path('cart/checkout/', views.cart_checkout, name='cart_checkout'),
]