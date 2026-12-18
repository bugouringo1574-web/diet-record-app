from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User
from .models import DailyRecord


class LoginForm(AuthenticationForm):
    """ログインフォームクラス"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.update(
            {"class": "form-control", "placeholder": "ユーザー名"}
        )
        self.fields["password"].widget.attrs.update(
            {"class": "form-control", "placeholder": "パスワード"}
        )


class SignUpForm(UserCreationForm):
    """新規ユーザー登録フォームクラス"""

    class Meta:
        model = User
        fields = ("username",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({"class": "form-control"})


class DailyRecordForm(forms.ModelForm):
    """体重・食事記録の入力フォームクラス"""

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    class Meta:
        model = DailyRecord
        fields = [
            "recorded_date",
            "weight",
            "scale_image",
            "breakfast",
            "lunch",
            "dinner",
            "snack",
        ]
        labels = {
            "recorded_date": "日付",
            "weight": "体重 (kg)",
            "scale_image": "体重計の写真",
            "breakfast": "朝食",
            "lunch": "昼食",
            "dinner": "夕食",
            "snack": "間食",
        }
        widgets = {
            "recorded_date": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date", "class": "form-control"},
            ),
            "weight": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "step": "0.1",
                    "inputmode": "decimal",
                    "placeholder": "例: 55.2",
                }
            ),
            "scale_image": forms.ClearableFileInput(
                attrs={
                    "class": "form-control",
                    "accept": "image/*",
                }
            ),
            "breakfast": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 2,
                    "placeholder": "例: 白湯、納豆",
                }
            ),
            "lunch": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 2,
                    "placeholder": "例: サラダ、おにぎり",
                }
            ),
            "dinner": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 2,
                    "placeholder": "例: ご飯、味噌汁",
                }
            ),
            "snack": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 2,
                    "placeholder": "例: スタバ、お菓子",
                }
            ),
        }

    def clean_recorded_date(self):
        recorded_date = self.cleaned_data.get("recorded_date")
        if self.user and recorded_date:
            qs = DailyRecord.objects.filter(
                user=self.user,
                recorded_date=recorded_date,
            )
            if self.instance and self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise forms.ValidationError(
                    "この日付の記録はすでに登録されています。一覧の「編集」から更新してください。"
                )
        return recorded_date
