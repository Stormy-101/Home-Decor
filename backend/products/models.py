from django.core.validators import MinValueValidator
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


class HeroCampaignQuerySet(models.QuerySet):
    def eligible(self, at=None):
        at = at or timezone.now()
        return self.filter(is_active=True, starts_at__lte=at, ends_at__gt=at)


class HeroCampaign(models.Model):
    campaign_name = models.CharField(max_length=120)
    heading = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to="campaigns/%Y/%m/")
    mobile_image = models.ImageField(upload_to="campaigns/%Y/%m/", blank=True)
    discount_badge = models.CharField(max_length=40, blank=True)
    cta_text = models.CharField(max_length=60)
    cta_url = models.CharField(max_length=500, default="/catalogue")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    is_active = models.BooleanField(default=False)
    priority = models.PositiveIntegerField(default=0, help_text="Higher priority campaigns display first.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = HeroCampaignQuerySet.as_manager()

    class Meta:
        ordering = ("-priority", "starts_at", "-created_at")
        verbose_name = "Hero campaign"
        verbose_name_plural = "Hero campaigns"

    def clean(self):
        super().clean()
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValidationError({"ends_at": "Campaign end must be later than its start."})

    def __str__(self):
        return self.campaign_name


class Product(models.Model):
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    category = models.ForeignKey("categories.Category", on_delete=models.PROTECT, related_name="products")
    is_featured = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [models.CheckConstraint(condition=models.Q(price__gte=0), name="product_price_nonnegative")]

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name)[:210] or "product"
            slug, suffix = base, 2
            while Product.objects.exclude(pk=self.pk).filter(slug=slug).exists():
                slug, suffix = f"{base}-{suffix}", suffix + 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="products/%Y/%m/")
    alt_text = models.CharField(max_length=200, blank=True)
    position = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("position", "id")

    def __str__(self):
        return f"Image for {self.product}"


class ProductVariant(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    colour = models.CharField(max_length=60)
    sku = models.CharField(max_length=80, unique=True)
    stock_quantity = models.PositiveIntegerField(default=0)
    is_available = models.BooleanField(default=True)

    class Meta:
        ordering = ("colour",)
        constraints = [
            models.UniqueConstraint(fields=("product", "colour"), name="unique_product_variant_colour"),
            models.CheckConstraint(condition=models.Q(stock_quantity__gte=0), name="variant_stock_nonnegative"),
        ]

    def __str__(self):
        return f"{self.product} — {self.colour}"
