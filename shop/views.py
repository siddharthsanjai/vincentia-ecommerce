from multiprocessing import context
from urllib import request
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import HttpResponseBadRequest, HttpResponse
from django.conf import settings
from .forms import ContactForm
from django.core.mail import send_mail
from decimal import Decimal
import random
import time
from .models import Product, Order, OrderItem, UserAddress,PromoCode, Collection
from decimal import Decimal
from django.shortcuts import render, redirect
from django.contrib import messages
import random
from .forms import PromoCodeForm

 




# If you created forms.py as suggested:
try:
    from .forms import AddressForm, BillingAddressForm
except Exception:
    AddressForm = None
    BillingAddressForm = None

# ============== Helpers ==============

def _get_cart(request):
    return request.session.get('cart', {})

def _set_cart(request, cart):
    request.session['cart'] = cart

def _cart_count(cart):
    return sum(cart.values())

def _build_cart_items(cart):
    """
    Returns: (cart_items:list, total_price:decimal)
    cart_items: [{product, quantity}]
    """
    products = Product.objects.filter(id__in=cart.keys())
    cart_items = []
    total_price = Decimal('0.00')
    for product in products:
        qty = int(cart.get(str(product.id), 0))
        if qty <= 0:
            continue
        total_price += (product.price * qty)
        cart_items.append({'product': product, 'quantity': qty})
    return cart_items, total_price

def _snapshot_address_to_order(order, addr_dict):
    """
    Safely copy checkout_address snapshots from session into Order fields if they exist.
    This will not error if structured fields are not yet added to the Order model.
    """
    if not addr_dict:
        return
    ship = addr_dict.get("shipping", {}) or {}
    bill = addr_dict.get("billing", {}) or {}

    # Helper to set fields if present on model
    def set_if_has(obj, field, value):
        if hasattr(obj, field):
            setattr(obj, field, value or "")

    # Shipping snapshot
    set_if_has(order, "shipping_full_name", ship.get("full_name"))
    set_if_has(order, "shipping_line1", ship.get("line1"))
    set_if_has(order, "shipping_line2", ship.get("line2"))
    set_if_has(order, "shipping_city", ship.get("city"))
    set_if_has(order, "shipping_state", ship.get("state"))
    set_if_has(order, "shipping_postal_code", ship.get("postal_code"))
    set_if_has(order, "shipping_country", ship.get("country"))
    set_if_has(order, "shipping_phone", ship.get("phone"))

    # Billing snapshot (fallback to shipping if blank)
    set_if_has(order, "billing_full_name", bill.get("full_name", ship.get("full_name")))
    set_if_has(order, "billing_line1", bill.get("line1", ship.get("line1")))
    set_if_has(order, "billing_line2", bill.get("line2", ship.get("line2")))
    set_if_has(order, "billing_city", bill.get("city", ship.get("city")))
    set_if_has(order, "billing_state", bill.get("state", ship.get("state")))
    set_if_has(order, "billing_postal_code", bill.get("postal_code", ship.get("postal_code")))
    set_if_has(order, "billing_country", bill.get("country", ship.get("country")))
    set_if_has(order, "billing_phone", bill.get("phone", ship.get("phone")))

# ============== Catalog & Cart ==============

def product_list(request):
    products = Product.objects.all()
    # Handle add-to-cart post
    if request.method == 'POST':
        product_id = request.POST.get('product_id')
        try:
            quantity = int(request.POST.get('quantity', 1))
        except (TypeError, ValueError):
            quantity = 1

        if not product_id:
            messages.error(request, "Invalid product.")
            return redirect('product_list')

        # Ensure product exists
        get_object_or_404(Product, id=product_id)

        cart = _get_cart(request)
        cart[str(product_id)] = cart.get(str(product_id), 0) + max(quantity, 1)
        _set_cart(request, cart)
        messages.success(request, "Item added to bag.")
        return redirect('product_list')

    cart = _get_cart(request)
    cart_count = _cart_count(cart)
    return render(request, 'shop/product_list.html', {
        'products': products,
        'cart_count': cart_count
    })

def cart_view(request):
    cart = _get_cart(request)
    cart_items, total_price = _build_cart_items(cart)
    cart_count = _cart_count(cart)
    saved = request.session.get('saved', {})
    promo_form = PromoCodeForm()
    
    if request.method == 'POST':
        promo_form = PromoCodeForm(request.POST)
        if promo_form.is_valid():
            # Your promo code logic here
            pass  # (leave your handling for code as before)
    saved_items = []
    if saved:
        for product in Product.objects.filter(id__in=saved.keys()):
            qty = int(saved.get(str(product.id), 0))
            if qty > 0:
                saved_items.append({
                    'product': product,
                    'quantity': qty
                })
    # Promo code form setup
    promo_form = PromoCodeForm()
    discount = Decimal('0.00')
    if request.method == "POST":
        promo_form = PromoCodeForm(request.POST)
        if promo_form.is_valid():
            promo_code_text = promo_form.cleaned_data["code"].strip()
            if promo_code_text:
                try:
                    promo = PromoCode.objects.get(code=promo_code_text)
                    if promo.is_valid():
                        discount = (total_price * promo.discount_percent) / 100
                        total_price -= discount
                        promo.increment_usage()
                        messages.success(request, f"Promo applied: {promo.discount_percent}% off!")
                    else:
                        messages.error(request, "Promo code is expired or inactive.")
                except PromoCode.DoesNotExist:
                    messages.error(request, "Invalid promo code.")

    return render(request, 'shop/cart.html', {
        'cart_items': cart_items,
        'total_price': total_price,
        'promo_form': promo_form,
        'cart_count': cart_count,
        'saved_items': saved_items,
        'subtotal': total_price + discount,
        'discount': discount,
    })


def checkout(request):
    # Manual placeholder success path (not used by mock flow)
    if request.method == 'POST':
        request.session['cart'] = {}
        return render(request, 'shop/checkout_success.html')
    return redirect('cart_view')

# ============== Address + Review Steps ==============

@login_required
def checkout_address(request):
    """
    Collect or select shipping/billing addresses and save them before payment.
    Forms: AddressForm, BillingAddressForm
    """

    cart = _get_cart(request)
    if not cart:
        messages.error(request, "Your bag is empty.")
        return redirect('cart_view')

    if not AddressForm or not BillingAddressForm:
        messages.error(request, "Address forms are not set up yet. Please add forms.py as provided.")
        return redirect('cart_view')

    # STEP 4: Prefill saved default addresses for logged‑in users
    if request.method == "GET":
        existing_shipping = UserAddress.objects.filter(user=request.user, is_default_shipping=True).first()
        existing_billing = UserAddress.objects.filter(user=request.user, is_default_billing=True).first()

        if existing_shipping:
            shipping_form = AddressForm(instance=existing_shipping, prefix="ship")
        else:
            shipping_form = AddressForm(prefix="ship")

        if existing_billing:
            billing_form = BillingAddressForm(instance=existing_billing, prefix="bill")
        else:
            billing_form = BillingAddressForm(prefix="bill")

    else:  # POST
        shipping_form = AddressForm(request.POST, prefix="ship")
        billing_form = BillingAddressForm(request.POST, prefix="bill")

        # Validation — safe order
        if shipping_form.is_valid():
            use_as_billing = shipping_form.cleaned_data.get("use_as_billing")

            if use_as_billing or billing_form.is_valid():
                # Save shipping form
                ship = shipping_form.save(commit=False)
                ship.user = request.user
                ship.save()

                # Save billing form
                if use_as_billing:
                    bill = ship
                else:
                    bill = billing_form.save(commit=False)
                    bill.user = request.user
                    bill.save()

                # Handle default flags
                if shipping_form.cleaned_data.get('save_as_default_shipping'):
                    UserAddress.objects.filter(user=request.user).update(is_default_shipping=False)
                    ship.is_default_shipping = True
                    ship.save()

                if not use_as_billing and billing_form.cleaned_data.get('save_as_default_billing'):
                    UserAddress.objects.filter(user=request.user).update(is_default_billing=False)
                    bill.is_default_billing = True
                    bill.save()

                # Save a snapshot to the session
                request.session["checkout_address"] = {
                    "shipping": {
                        "full_name": getattr(ship, "full_name", ""),
                        "line1": getattr(ship, "line1", ""),
                        "line2": getattr(ship, "line2", ""),
                        "city": getattr(ship, "city", ""),
                        "state": getattr(ship, "state", ""),
                        "postal_code": getattr(ship, "postal_code", ""),
                        "country": getattr(ship, "country", ""),
                        "phone": getattr(ship, "phone", ""),
                    },
                    "billing": {
                        "full_name": getattr(bill, "full_name", getattr(ship, "full_name", "")),
                        "line1": getattr(bill, "line1", getattr(ship, "line1", "")),
                        "line2": getattr(bill, "line2", getattr(ship, "line2", "")),
                        "city": getattr(bill, "city", getattr(ship, "city", "")),
                        "state": getattr(bill, "state", getattr(ship, "state", "")),
                        "postal_code": getattr(bill, "postal_code", getattr(ship, "postal_code", "")),
                        "country": getattr(bill, "country", getattr(ship, "country", "")),
                        "phone": getattr(bill, "phone", getattr(ship, "phone", "")),
                    },
                }
                request.session.modified = True
                return redirect('checkout_review')
        else:
            messages.error(request, "Please correct address details.")

    return render(request, 'shop/checkout_address.html', {
        "shipping_form": shipping_form,
        "billing_form": billing_form,
    })


@login_required
def checkout_review(request):
    """
    Step 2: Show read-only address + cart summary, then continue to the mock payment page.
    """
    data = request.session.get("checkout_address")
    if not data:
        return redirect('checkout_address')

    cart = _get_cart(request)
    items, total = _build_cart_items(cart)
    promo_code = request.session.get('promo_code')
    promo_discount = request.session.get('promo_discount', 0)
    promo_percent = request.session.get('promo_percent', 0)
    return render(request, 'shop/checkout_review.html', {
        "addresses": data,
        "cart_items": items,
        "total_price": total - Decimal(promo_discount),
        "promo_code": promo_code,
        "promo_discount": promo_discount,
        "promo_percent": promo_percent,
    })



# ============== Trial/Mock Payments ==============


def create_mock_payment(request, product_id):
    """
    Creates a mock "single product" payment page.
    """
    product = get_object_or_404(Product, id=product_id)
    context = {
        'product': product,
        'amount': product.price,
        'payment_id': f'mock_pay_{random.randint(10000, 99999)}',
        'order_id': f'order_{random.randint(10000, 99999)}',
    }
    return render(request, 'shop/mock_checkout.html', context)

# views.py

def create_cart_mock_payment(request):
    # Guard: force address step first
    if not request.session.get("checkout_address"):
        messages.info(request, "Please add your shipping/billing address first.")
        return redirect('checkout_address')

    cart = _get_cart(request)
    if not cart:
        messages.error(request, "Your bag is empty.")
        return redirect('cart_view')

    products = Product.objects.filter(id__in=cart.keys())
    total_amount = Decimal('0.00')

    for p in products:
        qty = int(cart.get(str(p.id), 0))
        if qty > 0:
            total_amount += (p.price * qty)

    # Prepare default product representation for checkout summary
    primary = products.first()
    product_like = {
        "name": primary.name if primary else "Bag total",
        "description": "Cart checkout total",
        "price": total_amount,
    }

    # Promo Code logic
    discount = Decimal('0.00')
    if request.method == "POST":
        promo_code_text = request.POST.get("promo_code", "").strip()
        if promo_code_text:
            try:
                promo = PromoCode.objects.get(code=promo_code_text)
                if promo.is_valid():
                    discount = (total_amount * promo.discount_percent) / 100
                    total_amount -= discount
                    promo.increment_usage()
                    messages.success(request, f"Promo applied: {promo.discount_percent}% off!")
                else:
                    messages.error(request, "Promo code is expired or inactive.")
            except PromoCode.DoesNotExist:
                messages.error(request, "Invalid promo code.")

    context = {
        "product": product_like,  # mock_checkout expects this structure
        "amount": total_amount,  # total after discount
        "discount": discount,
        "payment_id": f"mock_pay_{random.randint(10000, 99999)}",
        "order_id": f"order_{random.randint(10000, 99999)}",
    }

    return render(request, "shop/mock_checkout.html", context)
    


# def create_cart_mock_payment(request):
#     # Enforce address step first
#     if not request.session.get("checkout_address"):
#         messages.info(request, "Please add your shipping/billing address first.")
#         return redirect('checkout_address')
#     # existing code continues...


# def create_cart_mock_payment(request):
#     """
#     Creates a mock "cart" payment page.
#     """
#     cart = _get_cart(request)
#     if not cart:
#         messages.error(request, "Your bag is empty.")
#         return redirect('cart_view')

#     products = Product.objects.filter(id__in=cart.keys())
#     total_amount = Decimal('0.00')
#     cart_items = []
#     for product in products:
#         qty = int(cart.get(str(product.id), 0))
#         if qty <= 0:
#             continue
#         line_total = product.price * qty
#         total_amount += line_total
#         cart_items.append({
#             'product': product,
#             'quantity': qty,
#             'total': line_total
#         })

#     context = {
#         'cart_items': cart_items,
#         'total_amount': total_amount,
#         'payment_id': f'mock_pay_{random.randint(10000, 99999)}',
#         'order_id': f'order_{random.randint(10000, 99999)}',
#     }
#     return render(request, 'shop/cart_mock_checkout.html', context)

def process_mock_payment(request):
    """Process mock payment with detailed debugging and authentication check"""
    print("\n" + "="*60)
    print("🔍 MOCK PAYMENT DEBUG START")
    print("="*60)

    # Debug request info
    print(f"Request method: {request.method}")
    print(f"User: {request.user}")
    print(f"User authenticated: {request.user.is_authenticated}")
    print(f"POST data: {dict(request.POST)}")
    print(f"Session data: {dict(request.session)}")

    if request.method != 'POST':
        print("❌ Not POST request - redirecting")
        return redirect('product_list')

    if not request.user.is_authenticated:
        print("❌ User not authenticated - redirecting to login")
        messages.error(request, 'Please log in to place an order.')
        return redirect('login')

    # Simulate processing
    time.sleep(1)
    success = random.random() < 0.95
    print(f"Mock payment success: {success}")

    if not success:
        print("❌ Mock payment failed")
        messages.error(request, 'Payment failed. Please try again.')
        return render(request, 'shop/payment_failed.html')

    # Get form data
    payment_id = request.POST.get('payment_id', f'mock_pay_{random.randint(10000, 99999)}')
    amount = request.POST.get('amount', '0')
    product_id = request.POST.get('product_id')

    print(f"Payment ID: {payment_id}")
    print(f"Amount (raw): '{amount}'")
    print(f"Product ID: '{product_id}'")

    # Parse amount
    try:
        amount_val = Decimal(str(amount)) if amount else Decimal('0.00')
        print(f"Amount (parsed): {amount_val}")
    except (TypeError, ValueError) as e:
        print(f"❌ Error parsing amount: {e}")
        amount_val = Decimal('0.00')

    created_order = None
    addr = request.session.get("checkout_address", {})

    print(f"\n🔍 User authentication check: {request.user.is_authenticated}")
    if request.user.is_authenticated:
        print("✅ User is authenticated - proceeding with order creation")

        # Get cart
        cart = request.session.get('cart', {})
        print(f"Cart from session: {cart}")

        try:
            print("\n🔍 CREATING ORDER...")
            # Create order with pending_payment first
            addr = request.session.get("checkout_address", {})
            shipping = addr.get("shipping", {})

            shipping_addr_formatted = (
                f"{shipping.get('full_name', '')}\n"
                f"{shipping.get('line1', '')}, {shipping.get('line2', '')}\n"
                f"{shipping.get('city', '')}, {shipping.get('state', '')} {shipping.get('postal_code', '')}\n"
                f"{shipping.get('country', '')}\n"
                f"Phone: {shipping.get('phone', '')}"
            )
            created_order = Order.objects.create(
                user=request.user,
                total_amount=amount_val,
                status='pending_payment',
                shipping_address=shipping_addr_formatted,
            )

            # Snapshot structured addresses if fields exist
            _snapshot_address_to_order(created_order, addr)
            created_order.save()

            print(f"✅ ORDER CREATED! ID: {created_order.id}")
            print(f"   User: {created_order.user.username}")
            print(f"   Amount: Rs {created_order.total_amount}")
            print(f"   Status: {created_order.status}")

            # Create order items
            items_created = 0
            if cart:
                print(f"\n🔍 Processing CART with {len(cart)} items")
                products = Product.objects.filter(id__in=cart.keys())
                print(f"Found {products.count()} products in database")
                for product in products:
                    quantity = int(cart.get(str(product.id), 0))
                    print(f"   Product: {product.name} (ID: {product.id})")
                    print(f"   Quantity: {quantity}")
                    print(f"   Price: Rs {product.price}")
                    if quantity > 0:
                        order_item = OrderItem.objects.create(
                            order=created_order,
                            product=product,
                            quantity=quantity,
                            price=product.price
                        )
                        items_created += 1
                        print(f"   ✅ OrderItem created: ID {order_item.id}")

            elif product_id:
                print(f"\n🔍 Processing SINGLE PRODUCT: {product_id}")
                try:
                    product = Product.objects.get(id=product_id)
                    print(f"   Product found: {product.name}")
                    print(f"   Price: Rs {product.price}")
                    order_item = OrderItem.objects.create(
                        order=created_order,
                        product=product,
                        quantity=1,
                        price=product.price
                    )
                    items_created += 1
                    print(f"   ✅ OrderItem created: ID {order_item.id}")
                except Product.DoesNotExist:
                    print(f"   ❌ Product {product_id} not found!")
            else:
                print("⚠️ No cart items AND no product_id - no items to add!")

            print(f"\n✅ TOTAL ORDER ITEMS CREATED: {items_created}")

            # Advance lifecycle to 'processing' after mock success
            created_order.status = 'processing'
            created_order.save(update_fields=["status"])

            # Verify order was saved properly
            try:
                verification_order = Order.objects.get(id=created_order.id)
                verification_items = verification_order.items.all()
                print(f"✅ ORDER VERIFICATION:")
                print(f"   Order exists: Yes (ID: {verification_order.id})")
                print(f"   Items count: {verification_items.count()}")
                for item in verification_items:
                    print(f"   - {item.product.name} x{item.quantity} = Rs {item.price}")
            except Order.DoesNotExist:
                print("❌ ORDER VERIFICATION FAILED - Order not found after creation!")

        except Exception as e:
            print(f"❌ EXCEPTION during order creation: {e}")
            import traceback
            traceback.print_exc()
            messages.error(request, f'Error creating order: {str(e)}')
            return redirect('cart_view')
    else:
        print("❌ User not authenticated - no order created")

    # Clear snapshots and cart after success
    request.session.pop("checkout_address", None)
    if 'cart' in request.session:
        del request.session['cart']
        print("✅ Cart cleared from session")

    print("🔍 Rendering success page...")
    print("="*60 + "\n")

    messages.success(request, 'Payment successful! Thank you for your purchase.')
    return render(request, 'shop/payment_success.html', {
        'payment_id': payment_id,
        'transaction_id': f'txn_{random.randint(100000, 999999)}',
        'order': created_order
    })

def payment_success(request):
    return render(request, 'shop/payment_success.html')

def payment_cancel(request):
    messages.info(request, 'Payment was cancelled. Your items are still in your bag.')
    return render(request, 'shop/payment_cancel.html')

# ============== Test Function ==============

def test_order_creation(request):
    """Test function to manually create an order"""
    if request.user.is_authenticated:
        try:
            test_order = Order.objects.create(
                user=request.user,
                total_amount=Decimal('99.99'),
                status='pending_payment',
                shipping_address='Test Address 123'
            )
            first_product = Product.objects.first()
            if first_product:
                OrderItem.objects.create(
                    order=test_order,
                    product=first_product,
                    quantity=1,
                    price=first_product.price
                )
            messages.success(request, f'Test order created successfully! Order ID: {test_order.id}')
        except Exception as e:
            messages.error(request, f'Error creating test order: {str(e)}')
    else:
        messages.error(request, 'Please log in first.')
    return redirect('product_list')

# ============== User Orders ==============

@login_required
def orders_list(request):
    user_orders = Order.objects.filter(user=request.user).order_by('-created_at')
    paginator = Paginator(user_orders, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    return render(request, 'accounts/orders_list.html', {
        'orders': page_obj,
        'page_obj': page_obj
    })

@login_required
def order_detail(request, order_id):
    order = get_object_or_404(Order, pk=order_id, user=request.user)
    order_items = order.items.all()
    return render(request, 'accounts/order_detail.html', {
        'order': order,
        'order_items': order_items
    })

def debug_user(request):
    """Simple debug view to check user status"""
    return HttpResponse(f"""
    <h2>User Debug Info</h2>
    <p>User: {request.user}</p>
    <p>Authenticated: {request.user.is_authenticated}</p>
    <p>User ID: {getattr(request.user, 'id', 'None')}</p>
    <p>Session Keys: {list(request.session.keys())}</p>
    <a href="/admin/">Go to Admin</a>
    """)


def cart_remove(request, product_id):
    cart = request.session.get('cart', {})
    product_id_str = str(product_id)
    if product_id_str in cart:
        del cart[product_id_str]
        request.session['cart'] = cart
        request.session.modified = True    # Ensures session updates are saved
    return redirect('cart_detail') # or your cart page url name

def save_for_later(request, product_id):
    cart = request.session.get('cart', {})
    saved = request.session.get('saved', {})
    product_id_str = str(product_id)
    # Move from cart to saved
    if product_id_str in cart:
        saved[product_id_str] = cart[product_id_str]
        del cart[product_id_str]
        request.session['cart'] = cart
        request.session['saved'] = saved
        request.session.modified = True
    return redirect('cart_detail')  # or your cart view's url name
def move_to_cart(request, product_id):
    cart = request.session.get('cart', {})
    saved = request.session.get('saved', {})
    product_id_str = str(product_id)
    # Move from saved to cart
    if product_id_str in saved:
        cart[product_id_str] = saved[product_id_str]
        del saved[product_id_str]
        request.session['cart'] = cart
        request.session['saved'] = saved
        request.session.modified = True
    return redirect('cart_detail')  # or your cart view's url name





def contact_us(request):
    success = False
    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_valid():
            contact = form.save()  # Store in DB
            # Send notification email
            send_mail(
                subject=f"New Contact Message: {contact.subject}",
                message=(
                    f"You have received a new message from Vincentia Contact Form.\n\n"
                    f"Name: {contact.name}\n"
                    f"Email: {contact.email}\n"
                    f"Subject: {contact.subject}\n\n"
                    f"Message:\n{contact.message}\n\n"
                    "— Vincentia Automated Notification"
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[settings.DEFAULT_FROM_EMAIL],
                fail_silently=True,  # Avoid site crash if email fails
            )
            success = True
    else:
        form = ContactForm()

    return render(request, "shop/contact_us.html", {"form": form, "success": success})


def about(request):
    return render(request, "shop/about.html")



def collections_page(request):
    collections = Collection.objects.all()
    return render(request, "shop/collections.html", {"collections": collections})



