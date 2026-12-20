/**
 * صفحهٔ مشخصات، عکس‌ها و ویژگی‌های محصول (آنچه کاربر خودش وارد می‌کند).
 * نمادهای اصلی: default ProductDetailsPage().
 * وابسته به: api/client.ts، components/Icon.tsx، components/NumberField.tsx،
 * components/numberInput.ts، components/productErrors.ts و 4 فایل دیگر.
 * استفاده می‌شود در: App.tsx.
 */

import { ChangeEvent, FormEvent, useState } from "react";

import { api, errorMessage } from "../../api/client";
import Icon from "../../components/Icon";
import NumberField from "../../components/NumberField";
import { plainNumber } from "../../components/numberInput";
import { productErrorMessage } from "../../components/productErrors";
import { isInquiry } from "./pricing";
import {
  Button,
  Card,
  ErrorBox,
  Field,
  Input,
  SectionTitle,
  TextArea,
  fa,
} from "../../components/ui";
import { useProduct } from "./ProductLayout";
import { useSearchParams } from "react-router-dom";
import { Feature } from "../panel/FlagsContext";
import ProductCameraButton from "../shoot/ProductCameraButton";
import ProductModel3DCard from "../content/product3d/ProductModel3DCard";

/** مشخصات، عکس‌ها و ویژگی‌های محصول — همان چیزهایی که کاربر خودش وارد
 *  می‌کند. هرچه AI می‌سازد، در تب‌های دیگر است. */
export default function ProductDetailsPage() {
  const { product, reload } = useProduct();
  const [params] = useSearchParams();
  const [draft, setDraft] = useState(product);
  // قیمت و موجودی به‌صورت متن نگه داشته می‌شوند: کادرِ خالی «خالی» است، نه «۰»،
  // و ارقام فارسی همان لحظه لاتین می‌شوند (NumberField).
  // محصولِ «استعلام قیمت» (قیمتِ صفرِ منتشرنشده) کادرِ قیمتش خالی است و «۰» و «= ۰ تومان» نشان داده نمی‌شود؛ تا قیمتی ننویسید همان استعلام می‌ماند.
  const inquiry = isInquiry(product);
  const [priceText, setPriceText] = useState(inquiry ? "" : plainNumber(product.price));
  // موجودیِ محصولِ استعلامی هم «نامعلوم» است، نه «۰»؛ کادرش خالی است و تا چیزی ننویسید همان‌طور می‌ماند
  const [stockText, setStockText] = useState(inquiry && !product.stock_quantity ? "" : String(product.stock_quantity ?? 0));
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [attrKey, setAttrKey] = useState("");
  const [attrValue, setAttrValue] = useState("");

  const id = product.id;

  /**
   * تابع «save»: ذخیره.
   * ورودی: e: FormEvent.
   * خروجی: Promise.
   * اثر جانبی: فراخوانی PATCH /products/{…}/؛ تغییر state: setBusy، setError.
   */
  const save = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.patch(`/products/${id}/`, {
        name: draft.name,
        // قیمتِ خالیِ محصولِ استعلامی ارسال نمی‌شود (نه «۰» نوشته می‌شود نه خطای «خالی نفرستید»)
        ...(inquiry && priceText === "" ? {} : { price: priceText }),
        // موجودیِ خالیِ محصولِ استعلامی ارسال نمی‌شود (صفرِ واقعی نوشته نمی‌شود)
        ...(inquiry && stockText === "" ? {} : { stock_quantity: stockText === "" ? 0 : Number(stockText) }),
        description: draft.description,
        brand: draft.brand,
      });
      await reload();
    } catch (err) {
      setError(productErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  /**
   * تابع «uploadImage»: آپلودِ تصویر.
   * ورودی: e: ChangeEvent<HTMLInputElement>.
   * خروجی: Promise.
   * اثر جانبی: فراخوانی POST /products/{…}/images/؛ تغییر state: setBusy، setError.
   */
  const uploadImage = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const form = new FormData();
      form.append("image", file);
      await api.post(`/products/${id}/images/`, form, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      await reload();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
      e.target.value = "";
    }
  };

  /**
   * تابع «deleteImage»: حذفِ تصویر.
   * ورودی: imageId: number.
   * خروجی: Promise.
   * اثر جانبی: فراخوانی DELETE /products/{…}/images/{…}/؛ تغییر state: setBusy، setError.
   */
  const deleteImage = async (imageId: number) => {
    setBusy(true);
    try {
      await api.delete(`/products/${id}/images/${imageId}/`);
      await reload();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  /**
   * تابع «addAttribute»: افزودنِ attribute.
   * ورودی: e: FormEvent.
   * خروجی: Promise.
   * اثر جانبی: فراخوانی POST /products/{…}/attributes/؛ تغییر state: setBusy، setAttrKey،
   * setAttrValue، setError.
   */
  const addAttribute = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await api.post(`/products/${id}/attributes/`, { key: attrKey, value: attrValue });
      setAttrKey("");
      setAttrValue("");
      await reload();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <ErrorBox message={error} />

      <Card>
        <SectionTitle>مشخصات محصول</SectionTitle>
        <form onSubmit={save} className="grid gap-4 sm:grid-cols-3">
          <Field label="نام">
            <Input
              value={draft.name}
              onChange={(e) => setDraft({ ...draft, name: e.target.value })}
            />
          </Field>
          <Field
            label="قیمت (تومان)"
            hint={
              inquiry
                ? "قیمتِ این محصول در سایتِ شما منتشر نشده بود و «استعلام قیمت» است. قیمت را بنویسید تا از حالتِ استعلام دربیاید؛ خالی بماند همان «استعلام قیمت» می‌ماند."
                : undefined
            }
          >
            <NumberField
              value={priceText}
              onChange={setPriceText}
              placeholder={inquiry ? "استعلام قیمت" : undefined}
              unit="تومان"
              decimals={/\.\d/.test(priceText)}
              testId="product-price"
            />
          </Field>
          <Field
            label="موجودی انبار"
            hint={
              product.is_digital
                ? "این یک سرویسِ دیجیتال است و انبار ندارد؛ عددِ ۹۹۹۹ یعنی «نامحدود» و به‌عنوان تعداد حساب نمی‌شود."
                : product.reserved_quantity > 0
                  ? `${fa(product.reserved_quantity)} تا برای سفارش‌های پرداخت‌نشده رزرو شده، پس ${fa(
                      product.available_quantity,
                    )} تا قابل فروش است.`
                  : "همین عدد قابل فروش است؛ با تأیید هر سفارش خودکار کم می‌شود."
            }
          >
            <NumberField
              value={stockText}
              onChange={setStockText}
              unit="عدد"
              testId="product-stock"
            />
          </Field>
          <Field label="برند">
            <Input
              value={draft.brand}
              onChange={(e) => setDraft({ ...draft, brand: e.target.value })}
            />
          </Field>
          <div className="sm:col-span-3">
            <Field label="توضیحات">
              <TextArea
                rows={3}
                value={draft.description}
                onChange={(e) => setDraft({ ...draft, description: e.target.value })}
              />
            </Field>
          </div>
          <div>
            <Button type="submit" disabled={busy}>
              <Icon name="check" size={15} />
              ذخیره تغییرات
            </Button>
          </div>
        </form>
      </Card>

      <Card>
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <SectionTitle>تصاویر محصول</SectionTitle>
          <div className="flex flex-wrap gap-2">
            {/* عکس‌برداریِ هدایت‌شده: زاویه‌به‌زاویه با راهنما، بررسیِ کیفیت و ثبت به ترتیب */}
            <Feature k="product.camera">
              <ProductCameraButton product={product} onSaved={reload} autoOpen={params.get("camera") === "1"} />
            </Feature>
            <label className="u-btn u-btn-primary u-btn-sm cursor-pointer">
              <Icon name="upload" size={15} />
              آپلود تصویر
              <input type="file" accept="image/*" className="hidden" onChange={uploadImage} />
            </label>
          </div>
        </div>
        {product.images.length === 0 ? (
          <p className="text-sm" style={{ color: "var(--text-3)" }}>
            تصویری آپلود نشده — برای تحلیل بصری AI حداقل یک عکس اضافه کنید.
          </p>
        ) : (
          <div className="flex flex-wrap gap-3">
            {product.images.map((img) => (
              <div key={img.id} className="group relative">
                <img
                  src={img.image}
                  alt={img.alt_text || product.name}
                  className="h-28 w-28 rounded-xl object-cover"
                  style={{ border: "1px solid var(--line)" }}
                />
                <button
                  onClick={() => void deleteImage(img.id)}
                  className="u-btn u-btn-danger absolute top-1.5 left-1.5 opacity-0 transition group-hover:opacity-100 focus-visible:opacity-100"
                  style={{ padding: 5, borderRadius: 8 }}
                  title="حذف تصویر"
                  aria-label="حذف تصویر"
                >
                  <Icon name="x" size={13} />
                </button>
              </div>
            ))}
          </div>
        )}
      </Card>

      <Card>
        <SectionTitle>ویژگی‌ها</SectionTitle>
        {product.attributes.length > 0 && (
          <ul className="mb-4 space-y-1 text-sm" style={{ color: "var(--text-2)" }}>
            {product.attributes.map((attr) => (
              <li key={attr.id}>
                <span className="font-semibold" style={{ color: "var(--text)" }}>
                  {attr.key}:
                </span>{" "}
                {attr.value}
              </li>
            ))}
          </ul>
        )}
        <form onSubmit={addAttribute} className="flex flex-wrap items-end gap-3">
          <div className="w-40">
            <Field label="عنوان">
              <Input value={attrKey} onChange={(e) => setAttrKey(e.target.value)} required />
            </Field>
          </div>
          <div className="w-56">
            <Field label="مقدار">
              <Input value={attrValue} onChange={(e) => setAttrValue(e.target.value)} required />
            </Field>
          </div>
          <Button type="submit" variant="secondary" disabled={busy}>
            <Icon name="plus" size={15} />
            افزودن
          </Button>
        </form>
      </Card>
      {/* مدلِ سه‌بعدیِ ساخته‌شده از عکسِ محصول (فقط اگر آماده است؛ نمایشگر تنبل بار می‌شود) */}
      <ProductModel3DCard storeId={String(product.store)} productId={product.id} />
    </div>
  );
}
