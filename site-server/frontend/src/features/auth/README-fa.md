# احراز هویت — `frontend/src/features/auth`

ورود، ثبت‌نام، فراموشیِ رمز، Context ِ کاربر (`AuthContext.tsx`) و گزارشِ تبدیلِ ثبت‌نام.

## فایل‌ها

| فایل | کار |
|---|---|
| `AuthContext.tsx` | Context ِ احراز هویت: ورود/خروج، نگهداریِ کاربرِ جاری و توکن، هوکِ `useAuth`. |
| `ForgotPasswordPage.tsx` | صفحهٔ «فراموشیِ رمز»: ارسالِ درخواستِ بازیابی (`/auth/password-reset/`). |
| `LoginPage.tsx` | صفحهٔ ورود. |
| `RegisterPage.tsx` | صفحهٔ ثبت‌نام (با کد/پلنِ ازپیش‌انتخاب‌شده از سایت). |
| `ResetPasswordPage.tsx` | صفحهٔ تعیینِ رمزِ تازه با توکنِ ایمیل (بررسی و تأیید). |
| `track.ts` | گزارشِ تبدیلِ ثبت‌نام (signup) به همان نقطهٔ بازاریابیِ سایتِ عمومی و پذیرشِ نشستِ بازدیدکننده از نشانی. |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET /auth/me/`
- `POST /auth/login/`
- `POST /auth/register/`
- `POST /auth/password-reset/`
- `GET /auth/password-reset/check/`
- `POST /auth/password-reset/confirm/`

## اگر خواستید چیزی را عوض کنید

- نحوهٔ ورود/توکن ⇐ `AuthContext.tsx` و `../../api/client.ts`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
