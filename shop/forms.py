from django import forms
from .models import UserAddress
from .models import ContactMessage

class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ['name', 'email', 'subject', 'message']


class AddressForm(forms.ModelForm):
    save_as_default_shipping = forms.BooleanField(required=False, initial=True, label="Save as default shipping")
    use_as_billing = forms.BooleanField(required=False, initial=True, label="Use shipping as billing")

    class Meta:
        model = UserAddress
        fields = ["full_name", "line1", "line2", "city", "state", "postal_code", "country", "phone"]

class BillingAddressForm(forms.ModelForm):
    class Meta:
        model = UserAddress
        fields = ["full_name", "line1", "line2", "city", "state", "postal_code", "country", "phone"]

class AddressSelectForm(forms.Form):
    shipping_address_id = forms.IntegerField(required=False, widget=forms.HiddenInput())
    billing_address_id = forms.IntegerField(required=False, widget=forms.HiddenInput())



class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ['name', 'email', 'subject', 'message']



class PromoCodeForm(forms.Form):
    code = forms.CharField(
        max_length=20,
        label='Enter Promo Code',
        widget=forms.TextInput(attrs={'placeholder': 'Promo Code'})
    )
