from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from .forms import CustomUserCreationForm, UserProfileForm
from .models import UserProfile
from shop.models import Order

from shop.models import UserAddress, Order



def register_view(request):
    if request.method == 'POST':
        user_form = CustomUserCreationForm(request.POST)
        profile_form = UserProfileForm(request.POST)
        if user_form.is_valid() and profile_form.is_valid():
            user = user_form.save()
            profile = profile_form.save(commit=False)
            profile.user = user
            profile.save()
            login(request, user)
            return redirect('profile')
    else:
        user_form = CustomUserCreationForm()
        profile_form = UserProfileForm()
    return render(request, 'accounts/register.html', {
        'form': user_form,
        'profile_form': profile_form
    })

@login_required
def profile_view(request):
    try:
        profile = UserProfile.objects.get(user=request.user)
    except UserProfile.DoesNotExist:
        profile = UserProfile.objects.create(user=request.user)
    
    if request.method == 'POST':
        form = UserProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profile updated successfully!')
            return redirect('profile')
    else:
        form = UserProfileForm(instance=profile)
    
    return render(request, 'accounts/profile.html', {
        'form': form,
        'profile': profile
    })

@login_required
def orders_list(request):
    """Display user's order history"""
    user_orders = Order.objects.filter(user=request.user).order_by('-created_at')
    
    # Add pagination
    paginator = Paginator(user_orders, 10)  # Show 10 orders per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'accounts/orders_list.html', {
        'orders': page_obj,
        'page_obj': page_obj
    })

@login_required
def order_detail(request, order_id):
    """Display detailed view of a specific order"""
    order = get_object_or_404(Order, pk=order_id, user=request.user)
    order_items = order.items.all()
    
    return render(request, 'accounts/order_detail.html', {
        'order': order,
        'order_items': order_items
    })

@login_required
def dashboard(request):
    user = request.user
    # Get recent orders (limit to last 5)
    orders = Order.objects.filter(user=user).order_by('-created_at')[:5]
    # Get default address if exists
    address = UserAddress.objects.filter(user=user, is_default_shipping=True).first()
    return render(request, 'accounts/dashboard.html', {
        'user': user,
        'orders': orders,
        'address': address,
    })
