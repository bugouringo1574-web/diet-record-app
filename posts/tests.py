import io
import shutil
import tempfile
from decimal import Decimal
from PIL import Image
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from .models import DailyRecord
from .views import build_avatar_progress


class DailyRecordCRUDTests(TestCase):
    def setUp(self):
        self.temp_media = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.temp_media)
        self.override.enable()
        self.user = User.objects.create_user(username="alice", password="password123")
        self.other = User.objects.create_user(username="bob", password="password123")

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.temp_media, ignore_errors=True)

    def _make_test_image(self, name="scale.jpg"):
        buf = io.BytesIO()
        Image.new("RGB", (80, 60), color=(229, 107, 140)).save(buf, format="JPEG")
        return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")

    def test_avatar_7_stages_every_500g(self):
        p0 = build_avatar_progress([])
        self.assertEqual(p0["stage"], 1)
        self.assertEqual(p0["image"], "images/stage_1.png")

        cases = [
            ("56.3", 1, 800),
            ("56.0", 1, 500),
            ("55.6", 1, 100),
            ("55.5", 2, 500),
            ("55.0", 3, 500),
            ("54.5", 4, 500),
            ("54.0", 5, 500),
            ("53.5", 6, 500),
            ("53.0", 7, 0),
            ("51.8", 7, 0),
        ]
        for current_str, expected_stage, expected_next_g in cases:
            prog = build_avatar_progress([Decimal("56.0"), Decimal(current_str)])
            self.assertEqual(prog["stage"], expected_stage)
            self.assertEqual(prog["image"], f"images/stage_{expected_stage}.png")
            self.assertEqual(prog["next_step_g"], expected_next_g)

    def test_auth_login_logout_signup_and_403_guard(self):
        # 1. 未ログイン時はログイン画面へリダイレクトされ、ヘッダーにログイン・新規登録ボタンがあること
        res = self.client.get(reverse("posts:index"))
        self.assertEqual(res.status_code, 302)
        login_res = self.client.get(reverse("login"))
        self.assertEqual(login_res.status_code, 200)
        self.assertContains(login_res, "ログイン")
        self.assertContains(login_res, "新規登録")

        # 2. ログイン成功後にトップページへ飛び、ヘッダーにログアウトボタンがあること
        res = self.client.post(
            reverse("login"),
            {"username": "alice", "password": "password123"},
        )
        self.assertRedirects(res, reverse("posts:index"))
        index_res = self.client.get(reverse("posts:index"))
        self.assertContains(index_res, "ログアウト")

        # 3. alice が記録を作成
        self.client.post(
            reverse("posts:create"),
            {"recorded_date": "2026-12-15", "weight": "55.4"},
        )
        record = DailyRecord.objects.get(user=self.user, recorded_date="2026-12-15")

        # 4. POSTログアウトが 405 エラーにならずログイン画面へ遷移すること
        logout_res = self.client.post(reverse("logout"))
        self.assertRedirects(logout_res, reverse("login"))

        # 5. 別ユーザー bob でログイン -> alice の記録は見えず、編集・削除は 403 Forbidden になること
        self.client.login(username="bob", password="password123")
        bob_index = self.client.get(reverse("posts:index"))
        self.assertContains(bob_index, "まだ記録がありません")

        edit_res = self.client.get(reverse("posts:update", args=[record.pk]))
        self.assertEqual(edit_res.status_code, 403)
        del_res = self.client.post(reverse("posts:delete", args=[record.pk]))
        self.assertEqual(del_res.status_code, 403)
        self.assertEqual(DailyRecord.objects.count(), 1)

        # 6. 新規ユーザー登録（SignUp）が動作すること
        self.client.post(reverse("logout"))
        signup_res = self.client.post(
            reverse("posts:signup"),
            {
                "username": "carol",
                "password1": "SafePass9876!",
                "password2": "SafePass9876!",
            },
        )
        self.assertRedirects(signup_res, reverse("posts:index"))
        self.assertTrue(User.objects.filter(username="carol").exists())

    def test_list_create_photo_chart_avatar_update_delete_flow(self):
        self.client.login(username="alice", password="password123")

        res = self.client.get(reverse("posts:index"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "stage_1.png")

        self.client.post(
            reverse("posts:create"),
            {"recorded_date": "2026-12-15", "weight": "55.4"},
        )
        res = self.client.post(
            reverse("posts:create"),
            {
                "recorded_date": "2026-12-17",
                "weight": "54.8",
                "scale_image": self._make_test_image(),
                "breakfast": "オートミール",
                "lunch": "鶏むね肉サラダ",
                "dinner": "鮭の塩焼き",
                "snack": "りんご",
            },
        )
        self.assertRedirects(res, reverse("posts:index"))

        res = self.client.get(reverse("posts:index"))
        self.assertContains(res, "weightChart")
        self.assertContains(res, "scale-photo-thumb")
        self.assertContains(res, "stage_2.png")

        # 同じユーザーの同日重複はエラーメッセージが出ること
        res = self.client.post(
            reverse("posts:create"),
            {"recorded_date": "2026-12-17", "weight": "55.0"},
        )
        self.assertContains(res, "この日付の記録はすでに登録されています")

        record = DailyRecord.objects.get(user=self.user, recorded_date="2026-12-17")
        self.client.post(
            reverse("posts:update", args=[record.pk]),
            {"recorded_date": "2026-12-17", "weight": "54.4"},
        )
        res = self.client.get(reverse("posts:index"))
        self.assertContains(res, "stage_3.png")

        self.client.post(reverse("posts:delete", args=[record.pk]))
        self.assertEqual(DailyRecord.objects.filter(user=self.user).count(), 1)

    def test_automatic_photo_compression_and_old_file_cleanup(self):
        self.client.login(username="alice", password="password123")

        # 大きな2400x1800のPNG画像をアップロード
        big_buf = io.BytesIO()
        Image.new("RGBA", (2400, 1800), color=(255, 173, 184, 255)).save(
            big_buf, format="PNG"
        )
        big_upload = SimpleUploadedFile(
            "heavy_photo.png", big_buf.getvalue(), content_type="image/png"
        )

        self.client.post(
            reverse("posts:create"),
            {
                "recorded_date": "2026-12-18",
                "weight": "54.2",
                "scale_image": big_upload,
            },
        )
        record = DailyRecord.objects.get(user=self.user, recorded_date="2026-12-18")
        saved_path = record.scale_image.path
        self.assertTrue(record.scale_image.name.endswith(".jpg"))

        with Image.open(saved_path) as saved_img:
            self.assertEqual(saved_img.size, (1000, 750))
            self.assertEqual(saved_img.format, "JPEG")

        # 食事のみ編集しても写真が消えたり壊れたりしないこと
        self.client.post(
            reverse("posts:update", args=[record.pk]),
            {
                "recorded_date": "2026-12-18",
                "weight": "54.2",
                "breakfast": "ヨーグルト",
            },
        )
        record.refresh_from_db()
        self.assertTrue(record.scale_image.storage.exists(record.scale_image.name))

        # 記録を削除したらディスク上の画像ファイルも自動削除され容量が残らないこと
        old_name = record.scale_image.name
        storage = record.scale_image.storage
        self.client.post(reverse("posts:delete", args=[record.pk]))
        self.assertFalse(storage.exists(old_name))
