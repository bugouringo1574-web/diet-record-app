from django.shortcuts import render
from .models import DailyRecord


def index(request):
    """Dietアプリのトップページを表示するビュー"""
    posts = DailyRecord.objects.all()
    context = {
        "posts": posts,
    }
    return render(request, "posts/index.html", context)
