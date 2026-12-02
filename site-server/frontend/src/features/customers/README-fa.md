# مشتریان و فروش — `frontend/src/features/customers`

گفتگو با مشتری، سفارش‌ها، رسیدها، تیکت‌ها، ارتباط‌گیری و تماس.

## فایل‌ها

| فایل | کار |
|---|---|
| `CallPanel.tsx` | پنلِ تماسِ مشتری با رضایت و ضبط (`…/consent/`, `…/recordings/`). |
| `ChatPage.tsx` | صفحهٔ گفتگوی فروش با مشتریان (فهرستِ گفتگوها و پیام‌ها، `/conversations/{id}/messages/`). |
| `OrdersPage.tsx` | فهرستِ سفارش‌ها و تغییرِ وضعیتِ هر سفارش (`/orders/{id}/{action}/`). |
| `OutreachPage.tsx` | ارتباط‌گیریِ فروش با مشتریانِ بالقوه (prospects) و پیام‌های پیشنهادی. |
| `ReceiptsPage.tsx` | رسیدهای پرداخت: بررسی و تأیید/ردِ رسیدِ سفارش. |
| `SalesLayout.tsx` | قابِ بخشِ فروش با زبانه‌ها و Context ِ `useSales` (آمارِ ۳۰ روزه). |
| `SalesOverviewPage.tsx` | نمای کلیِ فروش (شاخص‌ها و نمودار). |
| `TicketsPage.tsx` | تیکت‌های پشتیبانی مشتریان و بستنِ تیکت (`/tickets/{id}/resolve/`). |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET {}/consent/`
- `GET {}/recordings/`
- `GET {}/prep/`
- `POST {}/consent/`
- `DELETE {}/consent/`
- `POST {}/recordings/`
- `GET /stores/{}/`
- `GET /conversations/{}/messages/`
- `POST /conversations/{}/handoff/`
- `POST /orders/{}/receipt/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
