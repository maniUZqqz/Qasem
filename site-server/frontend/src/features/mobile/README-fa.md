# دستگاه‌های موبایل — `frontend/src/features/mobile`

پنلِ برنامهٔ NM-Mobile (اندروید): جفت‌شدن، صفِ پیامک، تماس‌ها.

## فایل‌ها

| فایل | کار |
|---|---|
| `callguide/CallGuidePage.tsx` | «راهنمای تماس» (`/stores/:id/call-guide`): چه کسی پشتِ خط است، دکمه‌های حرفِ مشتری (کلیدهای ۱ تا ۹)، یادداشت و نتیجه. گوش نمی‌دهد. |
| `callguide/useCallDraft.ts` | تماسِ جاری روی همین دستگاه و فرستادنِ دوباره پس از قطعِ اینترنت. |
| `callguide/GuideEditor.tsx` | «جواب‌های من»: ویرایشِ جمله‌ها و آماده کردنِ جواب با هوش مصنوعی. |
| `callguide/GuideReport.tsx` | پرتکرارترین حرف‌های مشتری، نتیجه‌ها و تماس‌های اخیر. |
| `callguide/shared.ts` | نوع‌ها و کمک‌تابع‌های مشترک. |
| `MobilePage.tsx` | پنلِ «دستگاه‌های موبایل» (NM-Mobile اندروید): جفت‌شدن، صفِ پیامک و لغو، تماس‌ها و رضایت. |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `PATCH {}/admin/devices/{}/`
- `POST {}/admin/devices/{}/revoke/`
- `POST {}/sms/queue/`
- `POST {}/sms/{}/cancel/`
- `POST {}/admin/optouts/`
- `DELETE {}/admin/optouts/{}/`
- `POST {}/admin/approvals/`
- `POST {}/admin/approvals/{}/revoke/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
