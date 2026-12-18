import io
from pathlib import Path
from PIL import Image, ImageOps
from django.conf import settings
from django.core.files.base import ContentFile
from django.db import models


class DailyRecord(models.Model):
    MAX_IMAGE_SIZE = (1000, 1000)
    JPEG_QUALITY = 78

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="daily_records",
        default=1,
    )
    recorded_date = models.DateField()
    weight = models.DecimalField(
        max_digits=4,
        decimal_places=1,
        blank=True,
        null=True,
    )
    scale_image = models.ImageField(
        upload_to="scale_photos/",
        blank=True,
        null=True,
    )
    breakfast = models.TextField(blank=True)
    lunch = models.TextField(blank=True)
    dinner = models.TextField(blank=True)
    snack = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "recorded_date"],
                name="unique_user_recorded_date",
            )
        ]

    def _compress_scale_image(self):
        """アップロードされた写真を長辺1000px以内の軽量JPEGに自動圧縮し、スマホの向きも補正する"""
        img = Image.open(self.scale_image)
        img = ImageOps.exif_transpose(img)

        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            rgba = img.convert("RGBA")
            bg = Image.new("RGB", rgba.size, (255, 255, 255))
            bg.paste(rgba, mask=rgba.split()[3])
            img = bg
        elif img.mode != "RGB":
            img = img.convert("RGB")

        img.thumbnail(self.MAX_IMAGE_SIZE, Image.Resampling.LANCZOS)

        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=self.JPEG_QUALITY, optimize=True)

        stem = Path(self.scale_image.name).stem or "scale"
        self.scale_image = ContentFile(buf.getvalue(), name=f"{stem}.jpg")

    def save(self, *args, **kwargs):
        old_storage = None
        old_name = None
        if self.pk:
            old_record = (
                DailyRecord.objects.filter(pk=self.pk).only("scale_image").first()
            )
            if old_record and old_record.scale_image:
                old_storage = old_record.scale_image.storage
                old_name = old_record.scale_image.name

        if self.scale_image and not self.scale_image._committed:
            self._compress_scale_image()

        super().save(*args, **kwargs)

        current_name = self.scale_image.name if self.scale_image else None
        if old_storage and old_name and old_name != current_name:
            if old_storage.exists(old_name):
                old_storage.delete(old_name)

    def delete(self, *args, **kwargs):
        storage = self.scale_image.storage if self.scale_image else None
        name = self.scale_image.name if self.scale_image else None
        result = super().delete(*args, **kwargs)
        if storage and name and storage.exists(name):
            storage.delete(name)
        return result

    def __str__(self):
        return f"{self.recorded_date}"
