def cart_count(request):
    """Context processor to make cart count available in all templates"""
    cart = request.session.get('cart', {})
    cart_count = sum(cart.values())
    return {'cart_count': cart_count}
