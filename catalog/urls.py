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
]