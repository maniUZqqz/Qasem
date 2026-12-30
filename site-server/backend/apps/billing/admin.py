"""ثبتِ مدل‌های اپِ `billing` در ادمینِ جنگو (ستون‌ها، فیلتر، جست‌وجو، اقدام‌ها): PlanAdmin،
UsageInline، SubscriptionAdmin، UsageAdmin، PaymentAdmin، BillingEventAdmin.
"""

from datetime import timedelta

from django import forms
from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html

from . import receipts, services
from .models import Plan, Subscription, Usage
from .payment_models import BillingEvent, Payment
from .payment_services import confirm_manual, reject_manual
from .payments import PaymentError


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    """تنظیمِ ادمینِ مدل «Plan».
    پلن‌های فروختنی و سهمیه‌ی هرکدام. با دیتا/1-داده/data.json هم‌خوان نگه داشته می‌شود.
    ستون‌ها: name، slug، price_toman، video_seconds، images، captions، is_public، is_trial … (+1).
    """

    name_en = "Plans"
    description = (
        "پلن‌های فروختنی و سهمیه‌ی هرکدام. با دیتا/1-داده/data.json هم‌خوان نگه داشته "
        "می‌شود."
    )
    list_display = ["name", "slug", "price_toman", "video_seconds", "images",
                    "captions", "is_public", "is_trial", "sort_order"]
    list_editable = ["price_toman", "sort_order", "is_public"]
    prepopulated_fields = {"slug": ["name"]}
    fieldsets = [
        ("معرفی", {"fields": ["name", "slug", "description", "price_toman",
                              "sort_order", "is_public"]}),
        ("سهمیه‌ی ماهانه", {
            "fields": ["video_seconds", "images", "captions"],
            "description": "این اعداد باید با دیتا/1-داده/data.json یکی بمانند.",
        }),
        ("محدودیت‌ها", {"fields": ["max_products", "max_stores",
                                   "allows_publishing", "allows_sales_agent"]}),
        ("دوره آزمایشی", {"fields": ["is_trial", "trial_days"]}),
    ]


class UsageInline(admin.TabularInline):
    """نمایشِ درون‌خطیِ رکوردهای `Usage` داخلِ صفحهٔ والد در ادمین.
    فیلدها: metric، quantity، state، external، detail، created_at.
    """

    model = Usage
    extra = 0
    fields = ["metric", "quantity", "state", "external", "detail", "created_at"]
    readonly_fields = fields
    can_delete = False
    max_num = 0
    ordering = ["-created_at"]


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    """تنظیمِ ادمینِ مدل «Subscription».
    هر فروشگاه الان روی چه پلنی است و دوره‌اش کی تمام می‌شود. یک ردیف به ازای هر فروشگاه.
    ستون‌ها: store، plan، status، usage_bars، days_left، period_end؛ جست‌وجو: store__name؛ فیلتر:
    status، plan؛ اقدام‌ها: roll_period، mark_active.
    """

    name_en = "Subscriptions"
    description = (
        "هر فروشگاه الان روی چه پلنی است و دوره‌اش کی تمام می‌شود. یک ردیف به ازای هر "
        "فروشگاه."
    )
    list_display = ["store", "plan", "status", "complimentary", "wanted_plan", "usage_bars", "days_left", "period_end"]
    list_filter = ["status", "complimentary", "plan"]
    search_fields = ["store__name"]
    autocomplete_fields = ["store"]
    inlines = [UsageInline]
    actions = ["roll_period", "mark_active"]
    fieldsets = [
        (None, {"fields": ["store", "plan", "status", "complimentary", "wanted_plan", "note"]}),
        ("دوره", {"fields": ["period_start", "period_end", "cancel_at_period_end"]}),
        ("سهمیه‌ی اضافی دستی", {
            "fields": ["bonus_video_seconds", "bonus_images", "bonus_captions"],
            "description": "برای جبران یک رندر خراب، بدون تغییر پلن.",
        }),
    ]

    @admin.display(description="مصرف این دوره")
    def usage_bars(self, obj):
        """ستونِ محاسبه‌ایِ ادمین «مصرف این دوره»: `format_html(''.join(parts) or '—')`."""
        parts = []
        for row in services.snapshot(obj.store)["metrics"]:
            color = "#c00" if row["percent"] >= 90 else "#e8a" if row["percent"] >= 70 else "#0a0"
            parts.append(
                f'<div style="font-size:11px">{row["label"]}: '
                f'<b style="color:{color}">{row["used"]}</b>/{row["allowed"]}</div>'
            )
        return format_html("".join(parts) or "—")

    @admin.display(description="روز مانده")
    def days_left(self, obj):
        """ستونِ محاسبه‌ایِ ادمین «روز مانده»: `obj.days_left`."""
        return obj.days_left

    @admin.action(description="شروع دوره‌ی بعد")
    def roll_period(self, request, queryset):
        """اقدامِ دسته‌جمعیِ ادمین «شروع دوره‌ی بعد»: روی رکوردهای انتخاب‌شده اعمال می‌شود (پیام نتیجه
        به کاربر نمایش داده می‌شود).
        """
        for sub in queryset:
            sub.roll_period()
        self.message_user(request, f"{queryset.count()} اشتراک به دوره‌ی بعد رفت.")

    @admin.action(description="فعال کردن")
    def mark_active(self, request, queryset):
        """اقدامِ دسته‌جمعیِ ادمین «فعال کردن»: روی رکوردهای انتخاب‌شده اعمال می‌شود (پیام نتیجه به
        کاربر نمایش داده می‌شود).
        """
        now = timezone.now()
        n = queryset.update(status=Subscription.Status.ACTIVE)
        # دوره‌ای که تاریخش گذشته دورهٔ تازهٔ سی‌روزه می‌گیرد، وگرنه همان لحظه دوباره منقضی می‌شد
        queryset.filter(period_end__lte=now).update(period_start=now, period_end=now + timedelta(days=30))
        self.message_user(request, f"{n} اشتراک فعال شد.")


@admin.register(Usage)
class UsageAdmin(admin.ModelAdmin):
    """تنظیمِ ادمینِ مدل «Usage».
    دفتر مصرف سهمیه: هر کپشن، تصویر و ویدیو یک ردیف. ردیف‌ها بعداً دست‌کاری نمی‌شوند، پس جمعِ
    ردیف‌های یک دوره *همان* مصرف آن دوره است و قابل حسابرسی.
    ستون‌ها: created_at، store، metric، quantity، state، external، detail؛ جست‌وجو: store__name،
    detail؛ فیلتر: metric، state، external.
    """

    name_en = "Usage"
    description = (
        "دفتر مصرف سهمیه: هر کپشن، تصویر و ویدیو یک ردیف. ردیف‌ها بعداً دست‌کاری "
        "نمی‌شوند، پس جمعِ ردیف‌های یک دوره *همان* مصرف آن دوره است و قابل حسابرسی."
    )
    list_display = ["created_at", "store", "metric", "quantity", "state", "external", "detail"]
    list_filter = ["metric", "state", "external"]
    search_fields = ["store__name", "detail"]
    readonly_fields = [f.name for f in Usage._meta.fields]


class ReviewFilter(admin.SimpleListFilter):
    """فیلترِ «رسیدهای منتظرِ بررسی»."""

    title = "رسید واریز"
    parameter_name = "review"

    def lookups(self, request, model_admin):
        """گزینه‌های فیلتر."""
        return [("waiting", "منتظر بررسی")]

    def queryset(self, request, queryset):
        """فقط واریزهایی که رسید دارند و هنوز تصمیمی نگرفته‌ایم."""
        if self.value() == "waiting":
            return queryset.filter(provider="manual", status=Payment.Status.PENDING).exclude(receipt="")
        return queryset


class PaymentReviewForm(forms.ModelForm):
    """فرمِ یک پرداخت با «تصمیم»: تأیید یا ردِ واریزِ دستی."""

    decision = forms.ChoiceField(
        label="تصمیم درباره این واریز", required=False,
        choices=[("", "فعلاً هیچ"), ("approve", "تأیید و فعال‌سازی اشتراک"), ("reject", "رد رسید")],
    )
    reject_reason = forms.CharField(
        label="دلیل رد (مشتری همین متن را می‌بیند)", required=False, max_length=300,
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    class Meta:
        """همهٔ فیلدهای مدل فقط‌خواندنی‌اند؛ فرم فقط تصمیم را می‌گیرد."""

        model = Payment
        fields = []

    def clean(self):
        """رد بدونِ دلیل پذیرفته نیست؛ تصمیم فقط برای واریزِ دستیِ باز معنا دارد."""
        data = super().clean()
        decision = data.get("decision")
        if decision == "reject" and not (data.get("reject_reason") or "").strip():
            raise forms.ValidationError("دلیلِ رد را بنویسید تا مشتری بداند چه کند.")
        if decision and (self.instance.provider != "manual" or self.instance.status != Payment.Status.PENDING):
            raise forms.ValidationError("این پرداخت دیگر منتظرِ تصمیم نیست.")
        return data


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    """تنظیمِ ادمینِ مدل «Payment».
    هر تلاش برای پرداخت یک پلن، موفق یا ناموفق.
    ستون‌ها: invoice_number، created_at، store، plan، amount_toman، provider، status؛ جست‌وجو:
    invoice_number، reference، token، store__name؛ فیلتر: status، provider، created_at؛ اقدام‌ها:
    confirm_transfer.
    """

    name_en = "Payments"
    description = (
        "هر تلاش برای پرداخت یک پلن، موفق یا ناموفق."
    )
    """Invoices, and the one place a bank transfer gets confirmed.

    Payments are never created here — they come from the site. The admin exists
    to answer "did this person pay" and to confirm the transfers a gateway
    cannot see.
    """

    list_display = (
        "invoice_number", "created_at", "store", "plan",
        "amount_toman", "provider", "status", "review",
    )
    list_filter = (ReviewFilter, "status", "provider", "created_at")
    form = PaymentReviewForm
    fieldsets = [
        ("بررسی واریز", {"fields": ["receipt_link", "tracking_number", "receipt_uploaded_at", "decision", "reject_reason"]}),
        ("پرداخت", {"fields": [
            "invoice_number", "store", "plan", "amount_toman", "provider", "status", "reference", "paid_at",
            "refunded_at", "refund_reason", "confirmed_by", "error", "created_at", "updated_at",
        ]}),
        ("فنی", {"classes": ["collapse"], "fields": ["subscription", "token", "gateway_response"]}),
    ]
    search_fields = ("invoice_number", "reference", "token", "store__name")
    date_hierarchy = "created_at"
    readonly_fields = (
        "invoice_number", "store", "plan", "amount_toman", "provider", "token",
        "reference", "paid_at", "refunded_at", "confirmed_by", "subscription",
        "gateway_response", "error", "created_at", "updated_at",
        "status", "refund_reason", "tracking_number", "receipt_uploaded_at", "receipt_link",
    )

    @admin.display(description="رسید")
    def review(self, obj):
        """ستونِ وضعیتِ رسیدِ واریز."""
        return receipts.review_state(obj)[1] if obj.provider == "manual" else "—"

    @admin.display(description="فایل رسید")
    def receipt_link(self, obj):
        """پیوندِ دیدنِ رسید (فقط از همین صفحهٔ مدیریت)."""
        if not obj.pk or not obj.receipt:
            return "هنوز فرستاده نشده"
        url = reverse("admin:billing_payment_receipt", args=[obj.pk])
        return format_html('<a href="{}" target="_blank" rel="noopener">دیدن رسید</a>', url)

    def get_urls(self):
        """نشانیِ خصوصیِ فایلِ رسید برای کارکنان."""
        return [
            path("<int:payment_id>/receipt/", self.admin_site.admin_view(self.receipt_view),
                 name="billing_payment_receipt"),
        ] + super().get_urls()

    def receipt_view(self, request, payment_id):
        """فایلِ رسید، فقط برای کارمندی که اجازهٔ دیدنِ پرداخت‌ها را دارد."""
        if not self.has_view_permission(request):
            raise PermissionDenied
        return receipts.file_response(get_object_or_404(Payment, pk=payment_id))

    def save_model(self, request, obj, form, change):
        """تنها تغییرِ ممکن «تصمیم» است؛ خودِ ردیف دست‌کاری نمی‌شود."""
        decision = form.cleaned_data.get("decision")
        try:
            if decision == "approve":
                confirm_manual(obj, actor=request.user)
                self.message_user(request, "واریز تأیید و اشتراک فعال شد.")
            elif decision == "reject":
                reject_manual(obj, actor=request.user, reason=form.cleaned_data["reject_reason"])
                self.message_user(request, "رسید رد شد و به مشتری خبر داده شد.")
        except PaymentError as exc:
            self.message_user(request, str(exc), level="error")

    def has_add_permission(self, request):
        """اجازهٔ «افزودن» را کنترل می‌کند."""
        return False

    def has_delete_permission(self, request, obj=None):
        """اجازهٔ «حذف» را کنترل می‌کند."""
        # An invoice is a financial record. Correct it with a refund, not a
        # delete.
        return False

    @admin.action(description="تأیید واریز بانکی (فقط پرداخت دستی)")
    def confirm_transfer(self, request, queryset):
        """اقدامِ دسته‌جمعیِ ادمین «تأیید واریز بانکی (فقط پرداخت دستی)»: روی رکوردهای انتخاب‌شده اعمال
        می‌شود (پیام نتیجه به کاربر نمایش داده می‌شود).
        """
        done = failed = 0
        for payment in queryset:
            try:
                confirm_manual(payment, actor=request.user)
                done += 1
            except PaymentError as exc:
                failed += 1
                self.message_user(request, f"{payment.invoice_number}: {exc}", level="error")
        if done:
            self.message_user(request, f"{done} واریز تأیید و اشتراک فعال شد.")

    actions = ["confirm_transfer"]


@admin.register(BillingEvent)
class BillingEventAdmin(admin.ModelAdmin):
    """تنظیمِ ادمینِ مدل «BillingEvent».
    تاریخچه‌ی تغییرات اشتراک، فقط-افزودنی. وقتی مشتری می‌گوید «من هیچ‌وقت ارتقا ندادم»، جوابِ مفید
    یک ردیف است که می‌گوید کِی، توسط چه کسی و چرا.
    ستون‌ها: created_at، store، kind، summary، actor؛ جست‌وجو: summary، store__name؛ فیلتر: kind، created_at.
    """

    name_en = "Billing events"
    description = (
        "تاریخچه‌ی تغییرات اشتراک، فقط-افزودنی. وقتی مشتری می‌گوید «من هیچ‌وقت ارتقا "
        "ندادم»، جوابِ مفید یک ردیف است که می‌گوید کِی، توسط چه کسی و چرا."
    )
    """Append-only history. Read here, never written here."""

    list_display = ("created_at", "store", "kind", "summary", "actor")
    list_filter = ("kind", "created_at")
    search_fields = ("summary", "store__name")
    date_hierarchy = "created_at"
    readonly_fields = tuple(f.name for f in BillingEvent._meta.fields)

    def has_add_permission(self, request):
        """اجازهٔ «افزودن» را کنترل می‌کند."""
        return False

    def has_change_permission(self, request, obj=None):
        """اجازهٔ «ویرایش» را کنترل می‌کند."""
        return False

    def has_delete_permission(self, request, obj=None):
        """اجازهٔ «حذف» را کنترل می‌کند."""
        return False
