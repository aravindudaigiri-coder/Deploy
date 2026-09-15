from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import MinimumLengthValidator, UserAttributeSimilarityValidator, CommonPasswordValidator, validate_password
from django.core.exceptions import ValidationError

User = get_user_model()

class CustomUserCreationForm(UserCreationForm):
    ROLE_CHOICES = (
        ('customer', 'Customer'),
        ('staff', 'Staff'),
    )

    password1 = forms.CharField(
        label='Password',
        widget=forms.PasswordInput,
        help_text=(
            '<ul>'
            '<li>Your password can’t be too similar to your other personal information.</li>'
            '<li>Your password must contain at least 8 characters.</li>'
            '<li>Your password can’t be a commonly used password.</li>'
            '</ul>'
        )
    )

    role = forms.ChoiceField(
        choices=ROLE_CHOICES,
        initial='customer',
        widget=forms.Select()
    )

    staff_id = forms.CharField(
        required=False,
        label='Staff ID',
        widget=forms.TextInput(attrs={
            'placeholder': 'Enter any Staff ID'
        })
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'name', 'role', 'staff_id', 'password1', 'password2')

    def clean_password1(self):
        password = self.cleaned_data.get('password1')
        if password and len(password) < 8:
            raise ValidationError('Your password must contain at least 8 characters.')
        return password

    def _post_clean(self):
        forms.ModelForm._post_clean(self)
        password = self.cleaned_data.get('password1')
        if password:
            validators = [
                UserAttributeSimilarityValidator(),
                MinimumLengthValidator(min_length=8),
                CommonPasswordValidator(),
            ]
            try:
                validate_password(
                    password,
                    self.instance,
                    password_validators=validators
                )
            except ValidationError as error:
                self.add_error('password1', error)

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = self.cleaned_data.get('role', 'customer')
        if commit:
            user.save()
        return user