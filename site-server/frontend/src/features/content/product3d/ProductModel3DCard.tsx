/**
 * کارتِ «مدل سه‌بعدی» در صفحهٔ محصول: آخرین مدلِ آمادهٔ همین محصول را (اگر هست) با نمایشگرِ سه‌بعدیِ تنبل نشان می‌دهد و به صفحهٔ «مدل سه‌بعدی از عکس» پیوند دارد.
 * هیچ کاری را روی سرورِ پردازش شروع نمی‌کند و تا کاربر به آن‌جا نرسد کتابخانهٔ نمایشگر هم بار نمی‌شود (ModelViewer خودش تنبل است).
 * نمادهای اصلی: default ProductModel3DCard().
 * وابسته به: api/client.ts، components/ui.tsx، features/content/product3d/api.ts، features/content/product3d/ModelViewer.tsx.
 * استفاده می‌شود در: features/products/ProductDetailsPage.tsx.
 */

import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { Badge, Card, SectionTitle } from "../../../components/ui";
import { Model, ModelDetail, product3dApi, verdictTone } from "./api";
import ModelViewer from "./ModelViewer";

/**
 * کامپوننت React «ProductModel3DCard»: نمایشِ مدلِ سه‌بعدیِ محصول در صفحهٔ محصول.
 * ورودی‌ها (props): storeId، productId.
 * اگر محصول مدلِ آماده‌ای ندارد چیزی نمی‌کشد (null)؛ پیوندِ ساختن در سرِ صفحهٔ محصول («مدل سه‌بعدی») هست.
 */
export default function ProductModel3DCard({ storeId, productId }: { storeId: string; productId: number }) {
  const [model, setModel] = useState<ModelDetail | null>(null);

  useEffect(() => {
    let alive = true;
    product3dApi
      .overview(storeId, productId)
      .then(async (o) => {
        const ready: Model | undefined = o.models.find((m) => m.state === "READY");
        if (!ready) return;
        const d = await product3dApi.get(storeId, ready.id);
        if (alive) setModel(d);
      })
      .catch(() => undefined);
    return () => {
      alive = false;
    };
  }, [storeId, productId]);

  if (!model || !model.glb_url) return null;
  return (
    <Card>
      <SectionTitle
        action={
          <Link to={`/stores/${storeId}/product3d?product=${productId}`} className="text-sm underline">
            همهٔ مدل‌های این محصول
          </Link>
        }
      >
        مدلِ سه‌بعدی
      </SectionTitle>
      <div className="mb-2 flex flex-wrap items-center gap-2">
        {model.verdict_fa && <Badge tone={verdictTone(model.verdict)}>{model.verdict_fa}</Badge>}
        <Badge>{model.engine_label}</Badge>
        {model.is_public && <Badge tone="ok">نمایشِ عمومی روشن</Badge>}
      </div>
      <ModelViewer src={model.glb_url} iosSrc={model.usdz_url} poster={model.poster} alt={model.title} height={320} />
    </Card>
  );
}
