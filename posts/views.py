from decimal import Decimal
from django.contrib.auth import login as auth_login
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.views import LoginView
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import ListView, CreateView, UpdateView, DeleteView
from .models import DailyRecord
from .forms import DailyRecordForm, LoginForm, SignUpForm


def build_avatar_progress(weights):
    """スタート体重からの減量幅（500g刻み）に応じてステージ1〜7を計算する"""
    step_kg = Decimal("0.5")
    if not weights:
        return {
            "stage": 1,
            "image": "images/stage_1.png",
            "start_weight": None,
            "current_weight": None,
            "lost_kg": Decimal("0.0"),
            "has_loss": False,
            "next_step_g": 500,
        }

    start_weight = weights[0]
    current_weight = weights[-1]
    diff = start_weight - current_weight

    if diff <= Decimal("0"):
        stage = 1
        lost_kg = Decimal("0.0")
        has_loss = False
    else:
        steps = int(diff // step_kg)
        stage = min(1 + steps, 7)
        lost_kg = diff
        has_loss = True

    if stage < 7:
        next_target_weight = start_weight - (step_kg * stage)
        remaining_kg = current_weight - next_target_weight
        next_step_g = int((remaining_kg * 1000).quantize(Decimal("1")))
    else:
        next_step_g = 0

    return {
        "stage": stage,
        "image": f"images/stage_{stage}.png",
        "start_weight": start_weight,
        "current_weight": current_weight,
        "lost_kg": lost_kg,
        "has_loss": has_loss,
        "next_step_g": next_step_g,
    }


class CustomLoginView(LoginView):
    """カスタムスタイル適用のログインクラスビュー"""

    authentication_form = LoginForm
    template_name = "registration/login.html"
    redirect_authenticated_user = True


class SignUpView(CreateView):
    """新規ユーザー登録クラスビュー（登録後すぐログイン）"""

    form_class = SignUpForm
    template_name = "registration/signup.html"
    success_url = reverse_lazy("posts:index")

    def form_valid(self, form):
        response = super().form_valid(form)
        auth_login(self.request, self.object)
        return response


class RecordListView(LoginRequiredMixin, ListView):
    """ログイン中ユーザーの記録一覧・推移グラフ・7段階イラストを表示するクラスビュー"""

    model = DailyRecord
    template_name = "posts/index.html"
    context_object_name = "records"

    def get_queryset(self):
        return DailyRecord.objects.filter(user=self.request.user).order_by(
            "-recorded_date"
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        weight_records = list(
            DailyRecord.objects.filter(
                user=self.request.user,
                weight__isnull=False,
            )
            .order_by("recorded_date")
            .only("recorded_date", "weight")
        )
        context["chart_data"] = {
            "labels": [r.recorded_date.strftime("%m/%d") for r in weight_records],
            "weights": [float(r.weight) for r in weight_records],
        }
        context["avatar"] = build_avatar_progress([r.weight for r in weight_records])
        return context


class RecordCreateView(LoginRequiredMixin, CreateView):
    """体重・食事記録を新規登録するクラスビュー"""

    model = DailyRecord
    form_class = DailyRecordForm
    template_name = "posts/record_form.html"
    success_url = reverse_lazy("posts:index")

    def get_initial(self):
        initial = super().get_initial()
        initial["recorded_date"] = timezone.localdate()
        return initial

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.instance.user = self.request.user
        return super().form_valid(form)


class OwnerOnlyMixin(UserPassesTestMixin):
    """投稿者本人以外は 403 Forbidden を返す認可ガード"""

    def test_func(self):
        return self.get_object().user == self.request.user


class RecordUpdateView(LoginRequiredMixin, OwnerOnlyMixin, UpdateView):
    """体重・食事記録を編集するクラスビュー（本人限定）"""

    model = DailyRecord
    form_class = DailyRecordForm
    template_name = "posts/record_form.html"
    success_url = reverse_lazy("posts:index")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class RecordDeleteView(LoginRequiredMixin, OwnerOnlyMixin, DeleteView):
    """体重・食事記録を削除するクラスビュー（本人限定・確認画面＋POST削除）"""

    model = DailyRecord
    template_name = "posts/record_confirm_delete.html"
    context_object_name = "record"
    success_url = reverse_lazy("posts:index")
