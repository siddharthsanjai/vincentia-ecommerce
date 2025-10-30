from django.conf import settings
from django.urls import path
from django.views.generic import RedirectView
from . import views, admin_views
from django.conf.urls.static import static



urlpatterns = [
    path('', views.product_list, name='product_list'),
    path('cart/', views.cart_view, name='cart_view'),

    # Alias so old `{% url 'checkout' %}` doesn’t crash (temporary)
    path('checkout/', RedirectView.as_view(pattern_name='cart_checkout', permanent=False), name='checkout'),

    # Mock/Trial Payment Routes
    path('buy-now/<int:product_id>/', views.create_mock_payment, name='buy_now'),
    path('cart-checkout/', views.create_cart_mock_payment, name='cart_checkout'),
    path('process-payment/', views.process_mock_payment, name='process_payment'),
    path('payment/success/', views.payment_success, name='payment_success'),
    path('payment/cancel/', views.payment_cancel, name='payment_cancel'),
    path('debug-user/', views.debug_user, name='debug_user'),
    path('manual-checkout/', views.checkout, name='manual_checkout'),

    path('admin-dashboard/', admin_views.admin_dashboard, name='admin_dashboard'),
    path('checkout/address/', views.checkout_address, name='checkout_address'),
    path('checkout/review/', views.checkout_review, name='checkout_review'),
    path('cart/remove/<int:product_id>/', views.cart_remove, name='cart_remove'),
    path('cart/', views.cart_view, name='cart_detail'),
    path('cart/save-for-later/<int:product_id>/', views.save_for_later, name='save_for_later'),
    path('cart/move-to-cart/<int:product_id>/', views.move_to_cart, name='move_to_cart'),
    path('contact/', views.contact_us, name='contact_us'),
    path('about/', views.about, name='about'),
    path('collections/', views.collections_page, name='collections_page'),

]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)