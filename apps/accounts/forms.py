from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordResetForm
from django.contrib.auth.password_validation import validate_password

from apps.accounts.models import User


class CustomAuthenticationForm(AuthenticationForm):
    """Cho phép đăng nhập bằng cả tên đăng nhập (username) hoặc email."""

    def clean(self):
        identifier = (self.cleaned_data.get("username") or "").strip()
        if "@" in identifier:
            matched = User.objects.filter(email__iexact=identifier).first()
            if matched is not None:
                self.cleaned_data["username"] = matched.username
        return super().clean()


class CustomPasswordResetForm(PasswordResetForm):
    """Cho phép cả tài khoản đăng nhập bằng Google đặt mật khẩu mới qua email."""

    def get_users(self, email):
        return User.objects.filter(email__iexact=email, is_active=True)


class RegisterForm(forms.Form):
    username = forms.CharField(max_length=150, label="Tên đăng nhập")
    email = forms.EmailField(label="Email")
    first_name = forms.CharField(max_length=150, required=False, label="Tên")
    last_name = forms.CharField(max_length=150, required=False, label="Họ")
    password = forms.CharField(widget=forms.PasswordInput, label="Mật khẩu")
    confirm_password = forms.CharField(widget=forms.PasswordInput, label="Xác nhận mật khẩu")

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Tên đăng nhập này đã được sử dụng.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Email này đã được đăng ký.")
        return email

    def clean_password(self):
        password = self.cleaned_data["password"]
        validate_password(password)
        return password

    def clean(self):
        cleaned = super().clean()
        pw = cleaned.get("password")
        confirm = cleaned.get("confirm_password")
        if pw and confirm and pw != confirm:
            self.add_error("confirm_password", "Xác nhận mật khẩu không khớp.")
        return cleaned
