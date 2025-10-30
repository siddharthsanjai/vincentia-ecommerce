from django.contrib import admin
from django.utils import timezone
from .models import Product, Order, OrderItem, UserAddress, ContactMessage,PromoCode
import csv
from django.http import HttpResponse





# --- CSV Export Function ---
def export_orders_csv(modeladmin, request, queryset):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="orders.csv"'
    writer = csv.writer(response)
    writer.writerow(['Order ID', 'User', 'Status', 'Total Amount', 'Created At', 'Shipping Address'])
    for order in queryset:
        writer.writerow([
            order.id,
            order.user.username,
            order.status,
            order.total_amount,
            order.created_at,
            order.shipping_address
        ])
    return response


export_orders_csv.short_description = "Export Selected Orders as CSV"


# --- Product Admin ---
@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "price", "stock", "created_at")
    list_filter = ("created_at",)
    search_fields = ("name", "description")


# --- Order Admin ---
@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'status', 'total_amount', 'created_at', 'shipped_at', 'delivered_at')
    list_filter = ('status', 'created_at', 'shipped_at', 'delivered_at')
    search_fields = ('user__username', 'id')
    date_hierarchy = 'created_at'
    readonly_fields = ('created_at',)
    actions = [export_orders_csv, 'mark_shipped', 'mark_delivered', 'mark_canceled']

    def mark_shipped(self, request, queryset):
        updated = queryset.update(status="shipped", shipped_at=timezone.now())
        self.message_user(request, f"{updated} order(s) marked shipped.")

    def mark_delivered(self, request, queryset):
        updated = queryset.update(status="delivered", delivered_at=timezone.now())
        self.message_user(request, f"{updated} order(s) marked delivered.")

    def mark_canceled(self, request, queryset):
        updated = queryset.update(status="canceled")
        self.message_user(request, f"{updated} order(s) canceled.")


# --- OrderItem Admin ---
@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ("id", "order", "product", "quantity", "price")
    list_filter = ("order__created_at",)
    search_fields = ("product__name", "order__id")


# --- UserAddress Admin ---
@admin.register(UserAddress)
class UserAddressAdmin(admin.ModelAdmin):
    list_display = ("user", "full_name", "line1", "city", "postal_code",
                    "is_default_shipping", "is_default_billing", "created_at")
    list_filter = ("is_default_shipping", "is_default_billing", "created_at")
    search_fields = ("user__username", "full_name", "line1", "city", "postal_code")


# --- ContactMessage Admin ---
@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'subject', 'submitted_at')
    list_filter = ('submitted_at',)
    search_fields = ('name', 'email', 'subject', 'message')
    actions = ['mark_as_addressed']

    def mark_as_addressed(self, request, queryset):
        updated = queryset.update(subject='[ADDRESSED] ' + queryset.first().subject)
        self.message_user(request, f"{updated} message(s) marked as addressed.")
# --- PromoCode Admin ---
@admin.register(PromoCode)
class PromoCodeAdmin(admin.ModelAdmin):
    list_display = ('code', 'discount_percent', 'active', 'valid_from', 'valid_to', 'usage_limit', 'used_count')
    list_filter = ('active', 'valid_from', 'valid_to')
    search_fields = ('code',)
    actions = ['deactivate_promo_codes']


