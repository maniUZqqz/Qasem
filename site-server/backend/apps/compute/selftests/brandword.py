# -*- coding: utf-8 -*-
"""نامِ برند در فهرستِ آزمون‌های خودکار (sweep4): از «بستهٔ برند» خوانده می‌شود، نه از متنِ ثابتِ کد.

بازبینِ دورِ ششم دید که برچسب و توضیحِ چند آزمونِ کارکنان («کارهای منتظرِ چغر خودشان رها می‌شوند»…) نامِ یک فروشگاه را ثابت در کد دارد، در حالی که بقیهٔ
بخشِ عمومیِ NM نامِ برند را از `apps.stores.brand_packs.PACKS[کلید]["title"]` می‌گیرد. این ماژولِ کوچک همان را برای آزمون‌ها فراهم می‌کند: هر آزمون
`brand_title(PACK)` را در برچسب/توضیح/پیامش می‌گذارد؛ بستهٔ برند عوض یا حذف شود، متن خودش عوض می‌شود (بستهٔ ناشناخته ⇒ «برند»).

نمادها: brand_title(pack_key, default="برند")
"""
from __future__ import annotations


def brand_title(pack_key: str, default: str = "برند") -> str:
    """نامِ نمایشیِ برندِ بستهٔ `pack_key` از دفترچهٔ `brand_packs.PACKS`؛ نبودِ بسته (یا خطای import) ⇒ `default`.

    ورودی: pack_key (مثلاً «chagher»)، default؛ خروجی: str. فقط می‌خواند؛ هیچ اثرِ جانبی ندارد.
    """
    try:
        from apps.stores import brand_packs

        return str((brand_packs.PACKS.get(pack_key) or {}).get("title") or default)
    except Exception:  # noqa: BLE001 — نبودِ اپِ فروشگاه‌ها هرگز فهرستِ آزمون را نمی‌شکند
        return default
