# چندزاویه — `frontend/src/features/content/multiangle`

از یک فیلمِ تک‌دوربین چند زاویه با حرکتِ دوربین (apps/multiangle).

## فایل‌ها

| فایل | کار |
|---|---|
| `MultiAnglePage.tsx` | «چندزاویه»: از یک فیلمِ تک‌دوربین چند زاویه با حرکتِ طبیعیِ دوربین. |
| `api.ts` | کلاینتِ API ِ چندزاویه (بک‌اند apps/multiangle). |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET {}/`
- `GET {}/status/`
- `POST {}/prepare/`
- `POST {}/selftest/`
- `POST {}/runs/`
- `GET {}/runs/{}/`
- `DELETE {}/runs/{}/`
- `POST {}/runs/{}/cancel/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
