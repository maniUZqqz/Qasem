/**
 * نقطهٔ ورودِ پنل: React را روی عنصرِ #root سوار می‌کند و `App` را رندر می‌کند.
 * وابسته به: App.tsx، ./index.css.
 * نقطهٔ ورودِ Vite (index.html ⇐ main.tsx).
 */

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import "@fontsource/vazirmatn/400.css";
import "@fontsource/vazirmatn/500.css";
import "@fontsource/vazirmatn/700.css";
import "@fontsource/vazirmatn/800.css";

import App from "./App";
import "./index.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
