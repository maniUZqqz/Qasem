/**
 * مسیرهای «کتابخانهٔ حرکت و مدل» زیرِ `/stores/:id/motion-library/*`.
 * نمادهای اصلی: default MotionLibRoutes()، BackToLibrary().
 * وابسته به: ./Shell، ./LibraryPage، ./ModelsPage، ./MotionBuilderPage، ./ExportPage، ./UploadPage، ./SourcesPage.
 * استفاده می‌شود در: App.tsx.
 */

import { Suspense, lazy } from "react";
import { Navigate, Route, Routes, useParams } from "react-router-dom";

import Shell, { tabHref } from "./Shell";

// نمایشگرِ سه‌بعدی (three + r3f) سنگین است؛ صفحه‌هایی که آن را دارند جدا بار می‌شوند
const LibraryPage = lazy(() => import("./LibraryPage"));
const ModelsPage = lazy(() => import("./ModelsPage"));
const MotionBuilderPage = lazy(() => import("./MotionBuilderPage"));
const ExportPage = lazy(() => import("./ExportPage"));
const UploadPage = lazy(() => import("./UploadPage"));
const SourcesPage = lazy(() => import("./SourcesPage"));

const Wait = ({ children }: { children: React.ReactNode }) => <Suspense fallback={<div className="py-10 text-center text-sm">در حالِ بار کردن…</div>}>{children}</Suspense>;

/** نشانیِ ناشناخته زیرِ کتابخانه ⇒ بازگشت به صفحهٔ اصلیِ کتابخانه (مسیرِ مطلق؛ پیوندِ نسبی در مسیرِ ستاره‌دار درجا می‌ماند). */
function BackToLibrary() {
  const { id = "" } = useParams();
  return <Navigate to={tabHref(id, "")} replace />;
}

/** مسیرهای بخش (نسبی به /stores/:id/motion-library). */
export default function MotionLibRoutes() {
  return (
    <Routes>
      <Route element={<Shell />}>
        <Route index element={<Wait><LibraryPage /></Wait>} />
        <Route path="models" element={<Wait><ModelsPage /></Wait>} />
        <Route path="builder" element={<Wait><MotionBuilderPage /></Wait>} />
        <Route path="export" element={<Wait><ExportPage /></Wait>} />
        <Route path="upload" element={<Wait><UploadPage /></Wait>} />
        <Route path="sources" element={<Wait><SourcesPage /></Wait>} />
        <Route path="*" element={<BackToLibrary />} />
      </Route>
    </Routes>
  );
}
