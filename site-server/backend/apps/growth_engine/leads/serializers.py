"""سریالایزرهای ماژولِ سرنخ.

Serializers of the leads module.

Output serializers only read what the view has already prefetched (see
``services.queries.with_list_prefetch``) so a page of leads costs a fixed number of queries.
Input serializers check types only; normalisation and business rules live in ``services``.
"""
from __future__ import annotations

from rest_framework import serializers

from apps.growth_engine.core import normalization as nz
from apps.growth_engine.sources import provenance

from .choices import ActivityKind, BusinessType, ContactKind, LeadOrigin, LeadStatus
from .models import BusinessProfile, ContactPoint, Lead, LeadActivity, LeadNote, LeadTag
from .services import scoring


class TagSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF «TagSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی

    مدل: LeadTag.
    """
    class Meta:
        """تعیینِ مدل و فیلدهای سریالایزر"""
        model = LeadTag
        fields = ["id", "name", "color"]


class ContactSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF «ContactSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی

    مدل: ContactPoint.
    """
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    source = serializers.SerializerMethodField()

    class Meta:
        """تعیینِ مدل و فیلدهای سریالایزر"""
        model = ContactPoint
        fields = [
            "id", "kind", "kind_label", "value", "label", "is_primary", "source_ref", "source", "source_url",
            "evidence", "confidence", "created_at",
        ]

    def get_source(self, obj):
        """مقدارِ فیلدِ محاسبه‌شدهٔ «source» در خروجیِ سریالایزر

        ورودی: obj؛ خروجی: provenance.parse_ref(…).
        """
        return provenance.parse_ref(obj.source_ref)


def _primary(contacts, kind: str) -> str:
    """مقدارِ نخستین راهِ تماس از نوعِ kind؛ نبود ⇒ رشتهٔ خالی.

    ورودی: contacts, kind؛ خروجی: str.
    """
    return next((c.value for c in contacts if c.kind == kind), "")


class LeadListSerializer(serializers.ModelSerializer):
    """One row of the lead table."""

    display_name = serializers.CharField(read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    origin_label = serializers.CharField(source="get_origin_display", read_only=True)
    country_name = serializers.SerializerMethodField()
    tags = TagSerializer(many=True, read_only=True)
    phone = serializers.SerializerMethodField()
    email = serializers.SerializerMethodField()
    do_not_contact = serializers.SerializerMethodField()
    reach = serializers.SerializerMethodField()

    class Meta:
        """تعیینِ مدل و فیلدهای سریالایزر"""
        model = Lead
        fields = [
            "id", "display_name", "business_name", "website", "instagram_url", "category", "city", "country",
            "country_name", "status", "status_label", "origin", "origin_label", "is_archived", "tags", "phone",
            "email", "created_at", "updated_at", "do_not_contact", "reach",
        ]

    def get_reach(self, obj):
        """The rule-based reachability score with its reasons (see ``services/scoring``)."""
        return scoring.score(obj, self._all_contacts(obj), suppressed=obj.pk in self.context.get("suppressed_ids", ()))

    def _all_contacts(self, obj):
        """همهٔ راه‌های تماسِ سرنخ را (از پیش‌واکشی‌شده یا پایگاه) برمی‌گرداند.

        ورودی: obj؛ خروجی: cached.
        فراخوانی‌شده از: متدهای همین کلاس: get_reach.
        """
        cached = getattr(obj, "list_contacts", None)
        return cached if cached is not None else list(obj.contacts.all())

    def get_do_not_contact(self, obj):
        """True when the compliance module's list blocks this lead. The view passes the page's ids in the context."""
        return obj.pk in self.context.get("suppressed_ids", ())

    def get_country_name(self, obj):
        """مقدارِ فیلدِ محاسبه‌شدهٔ «country_name» در خروجیِ سریالایزر

        ورودی: obj؛ خروجی: nz.country_name_fa(…).
        """
        return nz.country_name_fa(obj.country) if obj.country else ""

    def _contacts(self, obj):
        """راه‌های تماسِ سرنخ را (از پیش‌واکشی‌شده یا پایگاه) برای فهرست می‌دهد.

        ورودی: obj؛ خروجی: cached.
        فراخوانی‌شده از: متدهای همین کلاس: get_phone, get_email.
        """
        cached = getattr(obj, "list_contacts", None)
        return cached if cached is not None else list(obj.contacts.filter(kind__in=[ContactKind.PHONE, ContactKind.EMAIL]))

    def get_phone(self, obj):
        """مقدارِ فیلدِ محاسبه‌شدهٔ «phone» در خروجیِ سریالایزر

        ورودی: obj؛ خروجی: _primary(…).
        فراخوانی می‌کند: _primary, self._contacts.
        """
        return _primary(self._contacts(obj), ContactKind.PHONE)

    def get_email(self, obj):
        """مقدارِ فیلدِ محاسبه‌شدهٔ «email» در خروجیِ سریالایزر

        ورودی: obj؛ خروجی: _primary(…).
        فراخوانی می‌کند: _primary, self._contacts.
        """
        return _primary(self._contacts(obj), ContactKind.EMAIL)


class ProfileSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF «ProfileSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی

    مدل: BusinessProfile.
    """
    business_type_label = serializers.CharField(source="get_business_type_display", read_only=True)

    class Meta:
        """تعیینِ مدل و فیلدهای سریالایزر"""
        model = BusinessProfile
        fields = ["language", "business_type", "business_type_label", "product_categories", "product_names", "address", "provenance"]


class SourceSerializer(serializers.Serializer):
    """سریالایزرِ DRF «SourceSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی"""
    id = serializers.IntegerField()
    provider = serializers.CharField()
    provider_label = serializers.CharField(source="get_provider_display")
    source_ref = serializers.CharField()
    source = serializers.SerializerMethodField()
    source_url = serializers.CharField()
    discovered_at = serializers.DateTimeField()
    job_id = serializers.IntegerField(allow_null=True)
    created_by = serializers.SerializerMethodField()

    def get_source(self, obj):
        """مقدارِ فیلدِ محاسبه‌شدهٔ «source» در خروجیِ سریالایزر

        ورودی: obj؛ خروجی: provenance.parse_ref(…).
        """
        return provenance.parse_ref(obj.source_ref)

    def get_created_by(self, obj):
        """مقدارِ فیلدِ محاسبه‌شدهٔ «created_by» در خروجیِ سریالایزر

        ورودی: obj؛ خروجی: obj.created_by.username.
        """
        return obj.created_by.username if obj.created_by_id else ""


class LeadDetailSerializer(LeadListSerializer):
    """سریالایزرِ DRF «LeadDetailSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی"""
    profile = serializers.SerializerMethodField()
    contacts = ContactSerializer(many=True, read_only=True)
    sources = serializers.SerializerMethodField()
    created_by_name = serializers.SerializerMethodField()
    notes_count = serializers.SerializerMethodField()

    class Meta(LeadListSerializer.Meta):
        """تعیینِ مدل و فیلدهای سریالایزر"""
        fields = LeadListSerializer.Meta.fields + [
            "description", "provenance", "profile", "contacts", "sources", "created_by_name", "notes_count",
        ]

    def get_profile(self, obj):
        """مقدارِ فیلدِ محاسبه‌شدهٔ «profile» در خروجیِ سریالایزر

        ورودی: obj؛ خروجی: ProfileSerializer(profile).dat… | dict(language, business_type,
        business_type_label, product_categories, product_names, address, provenance).
        """
        try:
            profile = obj.profile
        except BusinessProfile.DoesNotExist:
            return {
                "language": "", "business_type": BusinessType.UNKNOWN.value,
                "business_type_label": BusinessType.UNKNOWN.label, "product_categories": [], "product_names": [],
                "address": "", "provenance": {},
            }
        return ProfileSerializer(profile).data

    def get_sources(self, obj):
        """مقدارِ فیلدِ محاسبه‌شدهٔ «sources» در خروجیِ سریالایزر

        ورودی: obj؛ خروجی: SourceSerializer(list(obj.sour….
        """
        return SourceSerializer(list(obj.sources.all()), many=True).data

    def get_created_by_name(self, obj):
        """مقدارِ فیلدِ محاسبه‌شدهٔ «created_by_name» در خروجیِ سریالایزر

        ورودی: obj؛ خروجی: obj.created_by.username.
        """
        return obj.created_by.username if obj.created_by_id else ""

    def get_notes_count(self, obj):
        """مقدارِ فیلدِ محاسبه‌شدهٔ «notes_count» در خروجیِ سریالایزر

        ورودی: obj؛ خروجی: obj.notes.count(…).
        """
        return obj.notes.count()

    def _contacts(self, obj):
        """راه‌های تماسِ سرنخ را به‌صورتِ فهرست برمی‌گرداند.

        ورودی: obj؛ خروجی: list(…).
        """
        return list(obj.contacts.all())


class NoteSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF «NoteSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی

    مدل: LeadNote.
    """
    author_name = serializers.SerializerMethodField()

    class Meta:
        """تعیینِ مدل و فیلدهای سریالایزر"""
        model = LeadNote
        fields = ["id", "body", "author", "author_name", "created_at", "updated_at"]

    def get_author_name(self, obj):
        """مقدارِ فیلدِ محاسبه‌شدهٔ «author_name» در خروجیِ سریالایزر

        ورودی: obj؛ خروجی: obj.author.username.
        """
        return obj.author.username if obj.author_id else ""


class ActivitySerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF «ActivitySerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی

    مدل: LeadActivity.
    """
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    actor_name = serializers.SerializerMethodField()
    source = serializers.SerializerMethodField()

    class Meta:
        """تعیینِ مدل و فیلدهای سریالایزر"""
        model = LeadActivity
        fields = ["id", "kind", "kind_label", "actor", "actor_name", "summary", "data", "source_ref", "source", "created_at"]

    def get_actor_name(self, obj):
        """مقدارِ فیلدِ محاسبه‌شدهٔ «actor_name» در خروجیِ سریالایزر

        ورودی: obj؛ خروجی: obj.actor.username.
        """
        return obj.actor.username if obj.actor_id else ""

    def get_source(self, obj):
        """مقدارِ فیلدِ محاسبه‌شدهٔ «source» در خروجیِ سریالایزر

        ورودی: obj؛ خروجی: provenance.parse_ref(…).
        """
        return provenance.parse_ref(obj.source_ref) if obj.source_ref else None


# --------------------------------------------------------------------------- input


class ProfileInputSerializer(serializers.Serializer):
    """سریالایزرِ DRF «ProfileInputSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی"""
    language = serializers.CharField(required=False, allow_blank=True, max_length=8)
    business_type = serializers.CharField(required=False, allow_blank=True, max_length=24)
    address = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    product_categories = serializers.ListField(child=serializers.CharField(allow_blank=True), required=False)
    product_names = serializers.ListField(child=serializers.CharField(allow_blank=True), required=False)


class LeadUpdateSerializer(serializers.Serializer):
    """سریالایزرِ DRF «LeadUpdateSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی"""
    business_name = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    website = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    instagram_url = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    category = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    description = serializers.CharField(required=False, allow_blank=True, max_length=20000)
    country = serializers.CharField(required=False, allow_blank=True, max_length=100)
    city = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    status = serializers.ChoiceField(required=False, choices=LeadStatus.choices)
    is_archived = serializers.BooleanField(required=False)
    tags = serializers.ListField(child=serializers.CharField(allow_blank=True, max_length=200), required=False, max_length=100)
    profile = ProfileInputSerializer(required=False)


class ContactInputSerializer(serializers.Serializer):
    """سریالایزرِ DRF «ContactInputSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی"""
    kind = serializers.ChoiceField(choices=ContactKind.choices)
    value = serializers.CharField(max_length=2000)
    label = serializers.CharField(required=False, allow_blank=True, max_length=200)


class ContactUpdateSerializer(serializers.Serializer):
    """سریالایزرِ DRF «ContactUpdateSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی"""
    value = serializers.CharField(required=False, max_length=2000)
    label = serializers.CharField(required=False, allow_blank=True, max_length=200)
    is_primary = serializers.BooleanField(required=False)


class NoteInputSerializer(serializers.Serializer):
    """سریالایزرِ DRF «NoteInputSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی"""
    body = serializers.CharField(max_length=20000, allow_blank=True)


class BulkInputSerializer(serializers.Serializer):
    """سریالایزرِ DRF «BulkInputSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی"""
    ids = serializers.ListField(child=serializers.IntegerField(min_value=1), allow_empty=True, max_length=5000)
    action = serializers.CharField(max_length=30)
    status = serializers.CharField(required=False, allow_blank=True, max_length=24)
    tag = serializers.CharField(required=False, allow_blank=True, max_length=200)
    confirm = serializers.BooleanField(required=False)


def choices_payload() -> dict:
    """Vocabulary for the front end - one source of truth (the Python choices)."""
    return {
        "statuses": [{"value": v, "label": label} for v, label in LeadStatus.choices],
        "origins": [{"value": v, "label": label} for v, label in LeadOrigin.choices],
        "contact_kinds": [{"value": v, "label": label} for v, label in ContactKind.choices],
        "business_types": [{"value": v, "label": label} for v, label in BusinessType.choices],
        "activity_kinds": [{"value": v, "label": label} for v, label in ActivityKind.choices],
        "countries": [{"code": c, "name": names[0]} for c, names in nz.COUNTRIES.items()],
    }
