# ادیتورِ ویدیو — `frontend/src/features/content/video`

ویرایشِ ویدیو در سه حالت: خودکار (`autoedit/`)، با دستور و «کارگردان» (`director/`) و دستی (`manual/` — پریمیرمانند). `registry/` منو، جست‌وجو و میان‌برهای ادیتورِ دستی را از یک «ثبتِ ویژگی‌ها» می‌سازد.

## فایل‌ها

| فایل | کار |
|---|---|
| `ToolForm.tsx` | فرمِ پارامترهای یک ابزارِ ویدیو از روی فهرستِ ابزارهای سرور (`ToolForm`، `OpList`). |
| `VideoModes.tsx` | حالت‌های ویرایشِ ویدیو: خودکار (`VideoAutoBlock`)، با دستور (`VideoPromptBlock`) و نتیجه (`EditResult`). |
| `api.ts` | کلاینتِ API ِ ادیتورِ ویدیو (بک‌اند apps/content). |
| `types.ts` | نوع‌های ویرایشِ ویدیو (`Video`، `Mode`، `EditOutcome`). |
| `upload.ts` | آپلودِ تکه‌تکه و ادامه‌پذیر برای اینترنتِ کند (`HttpFail`، وضعیت‌های آپلود). |
| `useVideoUpload.tsx` | هوکِ آپلودِ ویدیو و نوارِ پیشرفت (`useVideoUpload`، `UploadProgress`). |

## زیرپوشه‌ها

- `autoedit/` — تدوینِ خودکار (جزئیات: `autoedit/README-fa.md`)
- `director/` — کارگردانِ ویدیو (جزئیات: `director/README-fa.md`)
- `manual/` — ادیتورِ دستیِ ویدیو (جزئیات: `manual/README-fa.md`)
- `registry/` — ثبتِ ویژگی‌های ادیتورِ ویدیو (جزئیات: `registry/README-fa.md`)

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `POST /stores/{}/videos/{}/plan/`
- `POST /stores/{}/videos/{}/reject/`
- `GET /stores/{}/videos/`
- `GET {}/bin/`
- `POST {}/proxy/`
- `POST {}/subtitles/`
- `GET {}/projects/`
- `POST {}/projects/`
- `GET {}/projects/{}/`
- `PUT {}/projects/{}/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
