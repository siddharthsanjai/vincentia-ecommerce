from django.shortcuts import render
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Sum, Count, Q
from django.utils import timezone
from datetime import datetime, timedelta
from .models import Product, Order
from django.contrib.auth.models import User

@staff_member_required
def admin_dashboard(request):
    # Get current date for filtering
    now = timezone.now()
    today = now.date()
    week_ago = today - timedelta(days=7)
    month_ago = today - timedelta(days=30)
    
    # Basic statistics
    total_products = Product.objects.count()
    total_users = User.objects.count()
    total_orders = Order.objects.count()
    
    # Revenue statistics
    total_revenue = Order.objects.filter(
        status__in=['delivered', 'shipped']
    ).aggregate(Sum('total_amount'))['total_amount__sum'] or 0
    
    weekly_revenue = Order.objects.filter(
        created_at__date__gte=week_ago,
        status__in=['delivered', 'shipped']
    ).aggregate(Sum('total_amount'))['total_amount__sum'] or 0
    
    monthly_revenue = Order.objects.filter(
        created_at__date__gte=month_ago,
        status__in=['delivered', 'shipped']
    ).aggregate(Sum('total_amount'))['total_amount__sum'] or 0
    
    # Low stock products
    low_stock_products = Product.objects.filter(stock__lte=10).order_by('stock')
    
    # Recent orders
    recent_orders = Order.objects.select_related('user').order_by('-created_at')[:10]
    
    # Order status breakdown
    order_status_counts = Order.objects.values('status').annotate(
        count=Count('id')
    ).order_by('status')
    
    context = {
        'total_products': total_products,
        'total_users': total_users,
        'total_orders': total_orders,
        'total_revenue': total_revenue,
        'weekly_revenue': weekly_revenue,
        'monthly_revenue': monthly_revenue,
        'low_stock_products': low_stock_products,
        'recent_orders': recent_orders,
        'order_status_counts': order_status_counts,
    }
    
    return render(request, 'admin/dashboard.html', context)
