/**
 * مسیرهای «ویدیوی سه‌بعدی» زیرِ `/tools/3d/*`.
 * نمادهای اصلی: default Up3dRoutes().
 * وابسته به: ./up3d.css، components/lazyPage.tsx، features/tools/up3d/api.ts،
 * features/tools/up3d/AssetsPage.tsx، features/tools/up3d/DashboardPage.tsx و 10 فایل دیگر.
 * استفاده می‌شود در: App.tsx.
 */

import { Suspense, lazy } from "react";
import { Navigate, Route, Routes } from "react-router-dom";

import "./up3d.css";
import { lazyPage } from "../../../components/lazyPage";
import { P } from "./api";
import AssetsPage from "./AssetsPage";
import DashboardPage from "./DashboardPage";
import DocsPage from "./DocsPage";
import JobPage from "./JobPage";
import JobsPage from "./JobsPage";
import NewProjectPage from "./NewProjectPage";
import ProjectPage from "./ProjectPage";
import Shell from "./Shell";
import TokenPage from "./TokenPage";
import WorkersPage from "./WorkersPage";

// ویرایشگرِ آزاد (three + react-three-fiber) جدا بار می‌شود تا بقیهٔ پنل سنگین نشود
const SceneEditorPage = lazy(() => import("./scene/SceneEditorPage"));
// ۱۴۰۵/۰۸/۲۳: نمایشگرِ نتیجه هم three.js می‌خواهد (~۷۰۰ کیلوبایت)؛ جدا بار می‌شود تا ورودِ اولِ پنل (از جمله ویرایشگرِ ویدیو) سبک شود
const ViewerPage = lazyPage(() => import("./ViewerPage"), "در حالِ بار کردنِ نمایشگرِ سه‌بعدی…");

/**
 * «ویدیوی سه‌بعدی» (UpMarket 3D) داخلِ همین پنل.
 *
 * در App.tsx زیرِ Layout سوار می‌شود:  <Route path="/tools/3d/*" element={<Up3dRoutes />} />
 * مسیرها نسبی‌اند؛ لینک‌های داخلی از `P` (api.ts) ساخته می‌شوند که روی همان /tools/3d می‌نشیند.
 */
export default function Up3dRoutes() {
  return (
    <Routes>
      <Route element={<Shell />}>
        <Route index element={<DashboardPage />} />
        <Route path="new" element={<NewProjectPage />} />
        <Route path="p/:id" element={<ProjectPage />} />
        <Route
          path="p/:id/editor"
          element={
            <Suspense fallback={<div className="py-10 text-center text-sm">در حالِ بار کردنِ ویرایشگرِ سه‌بعدی…</div>}>
              <SceneEditorPage />
            </Suspense>
          }
        />
        <Route path="jobs" element={<JobsPage />} />
        <Route path="jobs/:id" element={<JobPage />} />
        <Route path="jobs/:id/viewer" element={<ViewerPage />} />
        <Route path="assets" element={<AssetsPage />} />
        <Route path="workers" element={<WorkersPage />} />
        <Route path="docs" element={<DocsPage />} />
        <Route path="token" element={<TokenPage />} />
        <Route path="*" element={<Navigate to={P.dashboard()} replace />} />
      </Route>
    </Routes>
  );
}
