# کارت‌های هوش مصنوعی — `frontend/src/features/ai`

کارتِ اولویتِ سرویس‌دهنده‌ها، چیپِ «جواب از …» و پنل‌های هوشِ محصول/بازار.

## فایل‌ها

| فایل | کار |
|---|---|
| `AiPriorityCard.tsx` | کارتِ اولویتِ سرویس‌دهنده‌های هوش مصنوعی (کدام اول: نودِ محلی، Metis …) با ذخیره (`/ai/priority/`). |
| `AnswerChip.tsx` | چیپِ «جواب از: لوکال/متیس» که نشان می‌دهد کدام مسیرِ هوش مصنوعی نتیجه را ساخته (answer_info بک‌اند) و آیا به پشتیبان افتاده است. |
| `IntelligencePanel.tsx` | پنلِ «هوشِ محصول» (تحلیلِ هوشمندِ یک محصول) از `/products/{id}/intelligence/`. |
| `MarketPanel.tsx` | پنلِ تحلیلِ بازار برای محصول (`/products/{id}/market-analysis/`). |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET /ai/priority/`
- `POST /ai/priority/`
- `POST /ai/priority/test/`
- `POST /ai/priority/reset/`
- `POST /ai/models/pull/`
- `POST /ai/models/pull/cancel/`
- `GET /products/{}/intelligence/`
- `POST /products/{}/analyze/`
- `GET /products/{}/market-analysis/`
- `POST /products/{}/market-analysis/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
