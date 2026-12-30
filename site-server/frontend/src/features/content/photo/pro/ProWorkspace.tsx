/**
 * فضای کارِ ادیتورِ حرفه‌ای عکس (فایلِ مرکزی): حالتِ پروژه، ابزارها، لایه‌ها، تاریخچه، ذخیره و
 * خروجی.
 * نمادهای اصلی: default ProWorkspace().
 * وابسته به: components/Icon.tsx، components/Workspace.tsx، api/client.ts، components/ui.tsx،
 * hooks/useHistory.ts و 52 فایل دیگر.
 * استفاده می‌شود در: features/content/photo/PhotoEditorPage.tsx.
 */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import Icon from "../../../../components/Icon";
import Workspace from "../../../../components/Workspace";
import { errorMessage } from "../../../../api/client";
import { Alert, Badge, Button, Select, Spinner, fa } from "../../../../components/ui";
import { useHistory } from "../../../../hooks/useHistory";
import type { Asset, FontInfo, Operation, Params, Tool } from "../api";
import type { Preset } from "../api";
import { photoApi, proApi } from "../api";
import CurveEditor from "../manual/CurveEditor";
import type { Adjust } from "../manual/engine";
import { ASPECTS, FULL, SECTIONS, aspectRect } from "../manual/model";
import { ParamSlider, SectionBody } from "../manual/Sliders";
import type { PhotoWorkspaceProps } from "../manual/PhotoWorkspace";
import OperationForm from "../OperationForm";
import { detectTilt } from "./autostraighten";
import CropBar from "./CropBar";
import FrameCard, { STORE_FRAME } from "./FrameCard";
import ActionsCard, { type RecState } from "./ActionsCard";
import { channelCanvas } from "./channels";
import PathsCard, { withPath } from "./PathsCard";
import { ACTION_MAX_STEPS, diffStates, parseAction, playAction } from "./actions";
import { cropFormatOpParams, effectiveCropFormat, makeFrameSpec, normalizeCropFormat } from "./frame";
import { photoGeoSizes } from "./geo";
import { neutralizeToTempTint } from "./gl/engine";
import GenFillPanel from "./GenFillPanel";
import Histogram, { HistData } from "./Histogram";
import LayerInspector from "./LayerInspector";
import LayersPanel from "./LayersPanel";
import { LiquifyStore } from "./liquify";
import type { Hist, MaskKind, ProActions } from "./panelTypes";
import { PenPath, flattenPx, penToSelection, penToShape } from "./pen";
import PresetsPanel from "./PresetsPanel";
import Shortcuts from "./Shortcuts";
import { MaskStore, Selection, ToolId, ToolOpts, ZoomCmd, defaultToolOpts, isSampleTool } from "./session";
import Stage, { StageApi, frameInputOf } from "./Stage";
import {
  AdjustLayer, Layer, LayerLabel, MaskSpec, ProState, Quad, buildProOperations, defaultProState, developKeys, makeAdjust, makeImage, makePathShape, makeRetouch,
  makeShape, makeText, nid, proStateFromOperations, serializeProject, withBase,
} from "./types";
import type { GenFillResult } from "../api";
import { isPaintLayer, makeGroup, makePaintLayer } from "./types";
import {
  canonical, cloneSubtree, clipTarget, descendantIds, effectivelyLocked, moveSibling as treeMoveSibling, moveTo, parentIdOf, removeWithDescendants,
  siblingsOf, ungroupLayers, wrapInGroup,
} from "./tree";
import CommandPalette, { pushRecent } from "./menu/CommandPalette";
import EffectDialog, { type FxResult } from "./menu/EffectDialog";
import ChannelsDialog from "./menu/ChannelsDialog";
import MattingDialog from "./menu/MattingDialog";
import ShapeDialog from "./menu/ShapeDialog";
import StyleDialog from "./menu/StyleDialog";
import SelXformDialog from "./menu/SelXformDialog";
import MultiDialog, { type MultiMode } from "./menu/MultiDialog";
import ColorToolsDialog, { type ColorMode } from "./menu/ColorToolsDialog";
import { SHAPES, buildShape } from "./shapesLib";
import { SelXform, transformSelection } from "./selxform";
import { AmountDialog, ColorRangeDialog, SavedSelDialog } from "./menu/SelDialogs";
import * as selOps from "./selectionOps";
import { PaintStore, fillAll, fillMask, filterSample, floodMask, normColor, sampleHex, selectionMask, tipFromImage } from "./paint";
import { Stop, DEFAULT_STOPS, canvasGradient } from "./gradients";
import GradientStopsEditor from "./menu/GradientStopsEditor";
import { settingsApi } from "../designer/brandApi";
import { effectCommands } from "./menu/effects";
import { tools11Commands } from "./menu/tools11Cmds";
import { Tools11, TOOLS11, type Env as Env11 } from "./tools11/controller";
import { AlignDialog, CompsCard, FillDialog } from "./tools11/Dialogs";
import WarpDialog from "./tools11/WarpDialog";
import { maskBounds, type Box, type Rgba } from "./tools11/img";
import { alignBoxes, applyComp, applyXformTo, captureComp, addGuide, xformFromStates, type AlignKind, type LayerComp, type Xform } from "./tools11/layerTools";
import MenuBar from "./menu/MenuBar";
import { actionCommands, buildCommands, pageCommands, type Command, type Host } from "./menu/registry";
import "./pro.css";
import "./fonts.css";

/** حافظهٔ «رونوشت/چسباندنِ لایه» (دورِ ۸): با عوض‌شدنِ عکس هم می‌ماند */
let LAYER_CLIPBOARD: { layers: Layer[]; top: string } | null = null;

/**
 * نوع «Props» = PhotoWorkspaceProps & { storeLogo?: string | null; onOpenSettings?: (tab: "ai" |
 * "brand")….
 */
type Props = PhotoWorkspaceProps & {
  storeLogo?: string | null;
  onOpenSettings?: (tab: "ai" | "brand") => void;
  onOpenBatch?: () => void;
  /** فیلترهای «اندازه/بوم» عکسِ تازه در کتابخانه می‌سازند؛ صفحه کتابخانه را تازه می‌کند و آن را باز می‌کند */
  onNewPhoto?: (a: Asset) => void;
};
type Tab = "edit" | "layers" | "presets" | "smart" | "history" | "export";

type ToolDef = { id: ToolId; key: string; title: string; hint: string; icon: string; dashed?: boolean; sep?: boolean };
const TOOLS: ToolDef[] = [
  { id: "move", key: "V", title: "جابه‌جایی و تبدیل", hint: "لایه را بکشید، با گوشه‌ها اندازه و با دایرهٔ بالا بچرخانید؛ کلیدهای جهت = جابه‌جایی دقیق", icon: "M12 3v18M3 12h18M12 3l-3 3m3-3 3 3M12 21l-3-3m3 3 3-3M3 12l3-3m-3 3 3 3M21 12l-3-3m3 3-3 3" },
  { id: "hand", key: "H", title: "دست / زوم", hint: "بکشید و جابه‌جا کنید؛ چرخِ موس = زوم؛ Space = موقتاً دست", icon: "M8 12V5.5a1.5 1.5 0 0 1 3 0V11m0-5.5a1.5 1.5 0 0 1 3 0V11m0-4a1.5 1.5 0 0 1 3 0v6.5a6 6 0 0 1-6 6h-.5a5 5 0 0 1-4-2L5 13.5a1.5 1.5 0 0 1 2.3-1.8L8 12.5" },
  { id: "crop", key: "C", title: "برش", hint: "قاب را بکشید یا یک نسبت انتخاب کنید", icon: "M7 3v14h14M3 7h14v14", sep: true },
  { id: "straighten", key: "A", title: "صاف کردن و چرخش", hint: "افقِ کج را صاف کنید؛ چرخشِ ۹۰ درجه‌ای و قرینه", icon: "M4 15 20 9M5 20h14M12 4v3" },
  { id: "persp", key: "Y", title: "پرسپکتیو (اصلاحِ اعوجاجِ ساختمان)", hint: "چهار گوشه را روی لبه‌های کج بکشید تا صاف شود", icon: "M6 5h12l3 14H3L6 5Z" },
  { id: "text", key: "T", title: "متن", hint: "روی عکس کلیک کنید و متن بنویسید (فارسی و انگلیسی)", icon: "M5 6V4h14v2M12 4v16m-3 0h6", sep: true },
  { id: "brush", key: "B", title: "قلمِ ماسک", hint: "روی ماسکِ لایهٔ فعال نقاشی کنید (سفید = دیده شود؛ X = پاک‌کن)", icon: "M4 20c3 0 5-1 5-4l9-9a2.1 2.1 0 0 0-3-3l-9 9c-3 0-4 2-4 5 0 1 1 2 2 2Z" },
  { id: "gradient", key: "G", title: "شیبِ موضعی (خطی/شعاعی)", hint: "بکشید تا یک لایهٔ تنظیم با ماسکِ شیب ساخته شود", icon: "M4 4h16v16H4V4Zm0 12L20 8" },
  { id: "paint", key: "N", title: "قلمِ نقاشی", hint: "با رنگِ پیش‌زمینه روی «لایهٔ نقاشی» بکشید (اگر لایه‌ای نباشد خودش ساخته می‌شود)؛ Alt+کلیک = برداشتنِ رنگ؛ [ و ] = اندازه", icon: "M9.5 14.5 4 20l1 1 5.5-5.5M14 4l6 6-8 8-6-6 8-8Z", sep: true },
  { id: "pencil", key: "D", title: "مداد", hint: "خطِ تیز و بی‌نرمی (پیکسلی) با رنگِ پیش‌زمینه روی لایهٔ نقاشی", icon: "M4 20l1-4L16 5l3 3L8 19l-4 1Zm9-13 3 3" },
  { id: "eraser", key: "Z", title: "پاک‌کن", hint: "روی لایهٔ نقاشی: پیکسل‌ها را پاک می‌کند؛ روی لایهٔ عادی: با ماسکِ لایه پنهان می‌کند (برگشت‌پذیر)", icon: "M8 20h12M5 15l8-8 6 6-6 6H8l-3-4Zm6-6 6 6" },
  { id: "bucket", key: "U", title: "سطلِ رنگ", hint: "روی یک ناحیه کلیک کنید تا با رنگِ پیش‌زمینه پر شود (به «شباهت» و «ناحیهٔ پیوسته» نگاه کنید)", icon: "M6 11l6-6 6 6-6 6-6-6Zm12 3c1.5 2 2 3 2 4a2 2 0 0 1-4 0c0-1 .5-2 2-4Z" },
  { id: "history", key: "O", title: "قلمِ تاریخچه", hint: "به‌جای نقاشی با رنگ، ظاهرِ یک «عکسِ لحظه‌ای» (یا اولِ کار) را روی لایهٔ نقاشی برمی‌گرداند؛ منبع را در زبانهٔ «تاریخچه» انتخاب کنید", icon: "M4 12a8 8 0 1 0 3-6.2M4 4v4h4M12 8v4l3 2" },
  { id: "blur", key: "", title: "ابزارِ محو", hint: "روی لایهٔ نقاشی، ناحیهٔ زیرِ قلم را نرم و محو می‌کند (از ترکیبِ همهٔ لایه‌ها نمونه می‌گیرد)؛ شدت = «پیدایی»", icon: "M12 3c3 4 6 6.5 6 10a6 6 0 0 1-12 0c0-3.5 3-6 6-10Z" },
  { id: "sharpen", key: "", title: "ابزارِ تیز", hint: "روی لایهٔ نقاشی، جزئیاتِ زیرِ قلم را تیزتر می‌کند؛ شدت = «پیدایی»", icon: "M12 3 4 20h16L12 3Zm0 6v6" },
  { id: "dodge", key: "", title: "روشن‌کننده (Dodge)", hint: "روی لایهٔ نقاشی، جای کشیده‌شده را روشن‌تر می‌کند؛ شدت = «پیدایی»", icon: "M12 4v3m0 10v3M4 12h3m10 0h3M6.3 6.3l2.1 2.1m7.2 7.2 2.1 2.1m0-11.4-2.1 2.1M8.4 15.6l-2.1 2.1M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6Z" },
  { id: "burn", key: "", title: "تیره‌کننده (Burn)", hint: "روی لایهٔ نقاشی، جای کشیده‌شده را تیره‌تر می‌کند؛ شدت = «پیدایی»", icon: "M12 3c1 3 5 5 5 10a5 5 0 0 1-10 0c0-2 1-3 2-4 0 2 1 3 2 3 0-3-1-6 1-9Z" },
  { id: "sponge", key: "", title: "اسفنج", hint: "روی لایهٔ نقاشی، اشباعِ رنگِ جای کشیده‌شده را کم یا زیاد می‌کند (گزینهٔ «کم/زیاد» در نوارِ بالا)", icon: "M5 9c0-2 2-3 4-3h6c2 0 4 1 4 3v6c0 2-2 3-4 3H9c-2 0-4-1-4-3V9Zm4 1h.01M13 12h.01M10 15h.01" },
  { id: "smudge", key: "", title: "لکه‌کش", hint: "رنگ‌ها را مثلِ انگشت روی لایهٔ نقاشی می‌کشد و قاطی می‌کند؛ شدت = «پیدایی»", icon: "M5 17c3-1 4-4 7-4s4 3 7 3M6 12c2-1 3-3 6-3s3 2 6 2" },
  { id: "picker", key: "", title: "قطره‌چکانِ رنگ", hint: "روی عکس کلیک کنید تا رنگِ همان نقطه رنگِ پیش‌زمینه شود (در قلم و مداد: Alt+کلیک)", icon: "M5 19l1-4 8-8 3 3-8 8-4 1Zm9-12 2-2a2 2 0 0 1 3 3l-2 2" },
  { id: "clone", key: "S", title: "مهرِ کپی (Clone Stamp)", hint: "Alt + کلیک = منبع؛ بعد روی جای دیگر نقاشی کنید", icon: "M9 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm6 12a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM9 9l6 6", sep: true },
  { id: "heal", key: "J", title: "قلمِ ترمیم (Healing)", hint: "مثلِ مهرِ کپی ولی رنگ و روشنیِ اطراف را هم می‌گیرد", icon: "M12 5a7 7 0 1 0 0 14 7 7 0 0 0 0-14Zm0 3.5v7m-3.5-3.5h7" },
  { id: "spot", key: "K", title: "ترمیمِ لکه (کیت)", hint: "روی لکه کلیک کنید (سرورِ پردازش یا ساختِ سریع)؛ کلیک روی دایره = برداشتن", icon: "M12 3l2.5 5 5.5.8-4 3.9 1 5.5-5-2.6-5 2.6 1-5.5-4-3.9 5.5-.8L12 3Z" },
  { id: "marquee", key: "M", title: "انتخابِ مستطیلی", hint: "بکشید؛ Shift = افزودن، Alt = کم کردن", icon: "M4 4h16v16H4V4Z", dashed: true, sep: true },
  { id: "ellipse", key: "E", title: "انتخابِ بیضی", hint: "بکشید؛ Shift = افزودن، Alt = کم کردن", icon: "M12 5c5 0 9 3 9 7s-4 7-9 7-9-3-9-7 4-7 9-7Z", dashed: true },
  { id: "lasso", key: "L", title: "انتخابِ آزاد (کمند)", hint: "دورِ ناحیه بکشید", icon: "M5 13c0-4 3-8 8-8s7 2 7 5-3 5-8 5c-1 0-2 0-3-.3L7 20l1-3.5C6 16 5 14.5 5 13Z" },
  { id: "polylasso", key: "", title: "کمندِ چندضلعی", hint: "نقطه‌به‌نقطه کلیک کنید؛ کلیک روی نقطهٔ اول یا دوبار کلیک = بستن؛ Backspace = برداشتنِ آخرین؛ Shift = افزودن، Alt = کم کردن", icon: "M5 7l7-3 7 6-3 9-10-2-1-10Z", dashed: true },
  { id: "maglasso", key: "", title: "کمندِ مغناطیسی", hint: "یک بار روی لبهٔ شیء بزنید و دورش بروید؛ خط خودش به لبه می‌چسبد؛ کلیک روی نقطهٔ اول = بستن", icon: "M6 4v8a6 6 0 0 0 12 0V4h-4v8a2 2 0 0 1-4 0V4H6Zm0 4h4m4 0h4" },
  { id: "subject", key: "W", title: "انتخابِ سوژه", hint: "روی عکس کلیک کنید تا سوژه خودکار انتخاب شود (کیت یا الگوریتمِ سبک)", icon: "M12 3a4 4 0 1 0 0 8 4 4 0 0 0 0-8Zm-7 18a7 7 0 0 1 14 0" },
  { id: "patch", key: "", title: "وصله", hint: "دورِ عیب خط بکشید، بعد داخلش را بگیرید و روی یک جای سالم بکشید؛ رنگ و نور خودش یکی می‌شود", icon: "M7 7h10v10H7V7Zm2 3h.01M12 10h.01M15 10h.01M9 14h.01M12 14h.01M15 14h.01M3 9h4M17 15h4", sep: true },
  { id: "camove", key: "", title: "جابه‌جاییِ آگاه از محتوا", hint: "دورِ کالا خط بکشید، بعد بگیریدش و به جای تازه ببرید؛ جای خالی خودش پر می‌شود", icon: "M4 8h8v8H4V8Zm10 4h7m-3-3 3 3-3 3" },
  { id: "creplace", key: "", title: "جایگزینیِ رنگ", hint: "روی بخشی که باید رنگش عوض شود بکشید؛ فقط همان رنگ عوض می‌شود و سایه‌روشن می‌ماند (رنگِ تازه را از نوارِ بالا بردارید)", icon: "M4 20l5-1 10-10-4-4L5 15l-1 5Zm10-13 3 3M15 18h5m-2-2v4" },
  { id: "freepen", key: "", title: "قلمِ آزاد", hint: "با دست بکشید؛ خط صاف و تبدیل به مسیر می‌شود (بعد انتخاب، ماسک یا شکل بسازید)", icon: "M4 17c2-6 5 3 8-3s4-9 8-7M4 21h4" },
  { id: "sampler", key: "", title: "نمونه‌گیرِ رنگ و اطلاعات", hint: "کدِ رنگِ زیرِ اشاره‌گر را ببینید؛ با کلیک تا چهار نقطه نگه دارید (کلیکِ دوباره = برداشتن)", icon: "M12 8v8m-4-4h8M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Z" },
  { id: "rotateview", key: "", title: "چرخشِ نما", hint: "بکشید تا صفحهٔ کار بچرخد (Shift = گام‌های ۱۵°)؛ دوبار کلیک = صاف. خودِ عکس عوض نمی‌شود", icon: "M20 12a8 8 0 1 1-3-6.2M20 4v5h-5M9 12h6" },
  { id: "wb", key: "I", title: "قطره‌چکانِ تعادلِ سفیدی", hint: "روی یک بخشِ خاکستریِ عکس کلیک کنید تا رنگ‌زدگی برطرف شود", icon: "M14 4l6 6-9 9H5v-6l9-9Zm-2 2 6 6", sep: true },
  { id: "redeye", key: "R", title: "قرمزیِ چشم", hint: "روی مردمکِ قرمز کلیک کنید؛ لکهٔ قرمز خودکار پیدا و اصلاح می‌شود (هر کلیک یک چشم در لایهٔ «قرمزیِ چشم»)", icon: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12Zm10-3a3 3 0 1 0 0 6 3 3 0 0 0 0-6Z", sep: true },
  { id: "pen", key: "P", title: "قلم (Pen)", hint: "کلیک = نقطه، کلیک و کشیدن = منحنیِ نرم، کلیک روی نقطهٔ اول = بستن؛ Enter = پایان، Esc = لغو، Backspace = حذفِ آخرین، Alt+کلیک روی نقطه = گوشه/نرم", icon: "M4 20l4-1 11-11-3-3L5 16l-1 4Zm10-14 3 3" },
  { id: "liquify", key: "Q", title: "مایع‌سازی (Liquify)", hint: "روی عکس بکشید تا بخش‌ها جابه‌جا شوند؛ باد کردن، جمع کردن و بازسازی هم دارد", icon: "M3 8c3-3 5 3 9 0s6-3 9 0M3 16c3-3 5 3 9 0s6-3 9 0" },
  { id: "genfill", key: "F", title: "پرکردنِ هوشمند", hint: "با قلم جایی را که باید عوض/حذف شود رنگ کنید (Alt = کم کردن)؛ بعد در پنل «اجرا» را بزنید", icon: "M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8L12 3Zm7 11 .9 2.1L22 17l-2.1.9L19 20l-.9-2.1L16 17l2.1-.9L19 14Z" },
];

/** ابزارهایی که همیشه در نوار دیده می‌شوند (پرکاربردِ فروشگاه‌دار)؛ بقیه پشتِ «⋯ بیشتر» اند و کلیدِ میان‌برشان کار می‌کند */
const MAIN_TOOLS = new Set<ToolId>(["move", "hand", "crop", "straighten", "text", "brush", "heal", "subject", "genfill"]);

/** اندازه‌های آمادهٔ خروجی: قاب (قالب/اندازه) + قالبِ فایل و سقفِ حجم. فقط مقدارهای معمولِ رایج اند؛ بعدش در همین تب قابل‌تغییرند. */
const EXPORT_PRESETS: { key: string; title: string; help: string; frame: Params | null; out: Partial<ProState["out"]> }[] = [
  { key: "ig-post", title: "پستِ اینستاگرام", help: "مربعِ ۱۰۸۰×۱۰۸۰، JPEG، حدودِ ۳۰۰ کیلوبایت", frame: { format: "square", fit: "cover", focus: "smart" }, out: { format: "jpeg", quality: 90, max_kb: 300, long_edge: 0 } },
  { key: "ig-portrait", title: "پستِ عمودی ۴:۵", help: "۱۰۸۰×۱۳۵۰ — بیشترین جا در فید", frame: { format: "portrait", fit: "cover", focus: "smart" }, out: { format: "jpeg", quality: 90, max_kb: 350, long_edge: 0 } },
  { key: "ig-story", title: "استوری و ریلز", help: "۱۰۸۰×۱۹۲۰ — کالا بریده نمی‌شود (دورش محو)", frame: { format: "story", fit: "contain", fill: "blur" }, out: { format: "jpeg", quality: 90, max_kb: 400, long_edge: 0 } },
  { key: "banner", title: "بنرِ سایت و تلگرام", help: "۱۲۰۰×۶۳۰", frame: { format: "landscape", fit: "cover", focus: "smart" }, out: { format: "jpeg", quality: 88, max_kb: 250, long_edge: 0 } },
  { key: "market", title: "بازار و فروشگاه", help: "مربعِ ۲۰۰۰ با زمینهٔ سفید و کالا وسط، تا ۵۰۰ کیلوبایت", frame: null, out: { format: "jpeg", quality: 92, max_kb: 500, long_edge: 0 } },
  { key: "chat", title: "واتساپ و پیام‌رسان", help: "ضلعِ بلند ۱۶۰۰، تا ۲۰۰ کیلوبایت", frame: null, out: { format: "jpeg", quality: 85, max_kb: 200, long_edge: 1600 } },
];

const KIT_TOOLS: { key: string; title: string }[] = [
  { key: "kit_background", title: "حذف / تعویضِ پس‌زمینه" },
  { key: "kit_upscale", title: "بزرگ‌نماییِ هوشمند" },
  { key: "kit_denoise", title: "نویزگیری (کیت)" },
  { key: "kit_sharpen", title: "شارپِ حرفه‌ای (کیت)" },
];

/**
 * تابع «defaultsOf»: پیش‌فرض.
 * ورودی: t: Tool.
 * خروجی: Params.
 */
const defaultsOf = (t: Tool): Params => Object.fromEntries(t.params.map((p) => [p.key, p.default]));

/**
 * تابع «chip»: چیپ.
 * ورودی: on: boolean.
 * خروجی: string.
 */
const chip = (on: boolean) => `ws-chip ${on ? "is-on" : ""}`;
const EXTRA_KEYS = ["auto_tone", "color", "look", "kit_preset"];
const EXACT_TOOLS = new Set(["kit_auto", "kit_adjust", "kit_heal", "kit_denoise", "kit_sharpen"]);

/**
 * کامپوننت React «ToolIcon»: آیکونِ ابزار.
 * ورودی‌ها (props): t.
 * خروجی: JSX.
 */
function ToolIcon({ t }: { t: ToolDef }) {
  return (
    <svg viewBox="0 0 24 24" width={20} height={20} fill="none" stroke="currentColor" strokeWidth={1.7} strokeLinecap="round" strokeLinejoin="round" strokeDasharray={t.dashed ? "3 2.4" : undefined}>
      <path d={t.icon} />
    </svg>
  );
}

/**
 * پروژهٔ ذخیره‌شده ⇒ حالتِ ادیتور. `fv` همان‌طور که ذخیره شده می‌ماند (سرور پروژهٔ قدیمی را هنگامِ بازکردن کوچ می‌دهد و fv=2 می‌زند؛
 * اگر کوچ ممکن نبود fv نیست ⇒ legacy=true و ذخیرهٔ خودکار تا اولین ویرایشِ کاربر نگه داشته می‌شود).
 */
function normalizeLoaded(raw: Record<string, unknown>): { data: ProState; legacy: boolean } {
  const base = defaultProState();
  const data = { ...base, ...(raw as Partial<ProState>) } as ProState;
  const fv = Number((raw as { fv?: unknown }).fv);
  const legacy = !(fv >= 2);
  data.fv = legacy ? 1 : fv;
  data.tools = { ...(data.tools ?? {}) };
  // «قابِ مربعِ فروشگاه»ِ قدیمی (kit_square) ⇒ «قابِ شبکه‌ها: مربعِ دلخواه، جا دادن، سفید» (مثلِ کوچِ سرور)
  if (data.tools.kit_square) {
    const cf = data.tools.crop_format ? null : effectiveCropFormat({ kit_square: data.tools.kit_square });
    delete data.tools.kit_square;
    if (cf) data.tools.crop_format = cropFormatOpParams(cf);
  }
  data.layers = (Array.isArray(data.layers) ? data.layers : []).map((l) => {
    if (l.mask && l.mask.type === "paint") return { ...l, mask: { ...l.mask, rev: 0 } } as Layer;
    return l;
  });
  data.crop = { ...FULL, ...(data.crop ?? {}) };
  return { data: withBase(data), legacy };
}

/**
 * تابع «loadImg»: بارگذاریِ img.
 * ورودی: url: string.
 * خروجی: نمونهٔ Promise.
 */
const loadImg = (url: string) =>
  new Promise<HTMLImageElement>((resolve, reject) => {
    const i = new Image();
    i.crossOrigin = "anonymous";
    i.onload = () => resolve(i);
    i.onerror = () => reject(new Error("تصویر بارگذاری نشد."));
    i.src = url;
  });

/**
 * کامپوننت React «ProWorkspace»: فضای کارِ حرفه‌ای.
 * ورودی‌ها (props): props (شیء).
 * هوک‌ها: useMemo×12، useRef×25، useState×64، useCallback×5، useEffect×19؛ هوک‌های دیگر: useHistory.
 * زیرکامپوننت‌ها: CropBar، FrameCard، Badge، OperationForm، Icon، CurveEditor، SectionBody،
 * LayersPanel و 29 مورد دیگر.
 * اثر جانبی: فراخوانی GET (نشانی پویا)؛ زمان‌بندی (setTimeout)؛ کار با canvas؛ دسترسی به DOM؛ ساخت
 * blob URL؛ زمان‌بندی (requestAnimationFrame)؛ خطا پرتاب می‌کند (throw).
 * خروجی: JSX.
 */
export default function ProWorkspace(props: Props) {
  const { asset, kit, tools, nodeOn, storeId } = props;
  const initial = useMemo(() => (props.startFrom ? withBase(proStateFromOperations(props.startFrom)) : defaultProState()), []); // eslint-disable-line react-hooks/exhaustive-deps
  const hist = useHistory<ProState>(initial);
  const state = hist.state;
  const stateRef = useRef(state);
  stateRef.current = state;
  const H: Hist = hist;

  const masks = useMemo(() => new MaskStore(), []);
  const paints = useMemo(() => new PaintStore(), []);
  const selection = useMemo(() => new Selection(), []);
  const [selVer, setSelVer] = useState(0);
  /** قلم (Pen): مسیرِ در حالِ ساخت؛ مایع‌سازی: نقشهٔ جابه‌جاییِ پروژه (فضای عکس) */
  const pen = useMemo(() => new PenPath(), []);
  const [, setPenVer] = useState(0);
  /**
   * تابعِ پایدار (useCallback) «bumpPen»: افزایشِ قلم.
   * خروجی: نتیجهٔ setPenVer().
   * اثر جانبی: تغییر state: setPenVer.
   * وابسته به: [].
   */
  const bumpPen = useCallback(() => setPenVer((v) => v + 1), []);
  const liquify = useMemo(() => {
    const s = new LiquifyStore();
    s.init(asset.width, asset.height);
    return s;
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  /** پرکردنِ هوشمند: پنل باز است؟ و شناسهٔ کارِ در جریان (برای ادامه پس از بازکردنِ دوبارهٔ صفحه) */
  const [gfOpen, setGfOpen] = useState(false);
  const [gfBusy, setGfBusy] = useState(false);
  const gfKey = `nm.photo.genfill.${storeId}.${asset.id}`;
  const [gfResume] = useState<string | null>(() => {
    try {
      return window.localStorage.getItem(gfKey);
    } catch {
      return null;
    }
  });
  const [stage, setStage] = useState<StageApi | null>(null);
  const stageRef = useRef<StageApi | null>(null);
  stageRef.current = stage;

  const [tool, setToolState] = useState<ToolId>("move");
  const [opts, setOptsState] = useState<ToolOpts>(defaultToolOpts());
  const [tab, setTab] = useState<Tab>("layers");
  const [open, setOpen] = useState<Record<string, boolean>>({ basic: true });
  const [activeId, setActiveId] = useState<string | null>("base");
  const [compare, setCompare] = useState<"off" | "before" | "split">("off");
  const [zoomCmd, setZoomCmd] = useState<ZoomCmd>(null);
  const [zoomPct, setZoomPct] = useState(100);
  const [status, setStatus] = useState("");
  const [aspectKey, setAspectKey] = useState("free");
  const [flipAspect, setFlipAspect] = useState(false);
  const [panelOpen, setPanelOpen] = useState(true);
  const [moreTools, setMoreToolsState] = useState<boolean>(() => {
    try {
      return window.localStorage.getItem("nm.photo.moretools") === "1";
    } catch {
      return false;
    }
  });
  /**
   * تابع «setMoreTools»: تنظیمِ ابزارِ more.
   * ورودی: v: boolean.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setMoreToolsState.
   */
  const setMoreTools = (v: boolean) => {
    setMoreToolsState(v);
    try {
      window.localStorage.setItem("nm.photo.moretools", v ? "1" : "0");
    } catch {
      /* حافظهٔ مرورگر بسته است */
    }
  };
  const [help, setHelp] = useState(false);
  // منوی کامل + جستجوی ابزار (نوبت ۴)
  const [menuOn, setMenuOnRaw] = useState<boolean>(() => {
    try {
      return window.localStorage.getItem("nm.photo.menu") === "1";
    } catch {
      return false;
    }
  });
  /**
   * تابع «setMenuOn»: تنظیمِ on منو.
   * ورودی: v: boolean.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setMenuOnRaw.
   */
  const setMenuOn = (v: boolean) => {
    setMenuOnRaw(v);
    try {
      window.localStorage.setItem("nm.photo.menu", v ? "1" : "0");
    } catch {
      /* حافظهٔ مرورگر بسته است */
    }
  };
  const [palOpen, setPalOpen] = useState(false);
  // عکس‌های لحظه‌ای (snapshots) و رنگ‌های اخیر/برند (نوبت ۵)
  type Snap = { id: string; name: string; state: ProState; thumb: string };
  const [snaps, setSnaps] = useState<Snap[]>([]);
  const [snapName, setSnapName] = useState("");
  // ───────────────────────── اکشن‌های ضبط‌شدنی (نوبت ۶)
  const [chanOpen, setChanOpen] = useState(false);
  const [mattOpen, setMattOpen] = useState(false);
  const [shapeOpen, setShapeOpen] = useState(false);
  const [styleOpen, setStyleOpen] = useState(false);
  const [xformOpen, setXformOpen] = useState(false);
  const [multiMode, setMultiMode] = useState<MultiMode | null>(null);
  const [colorMode, setColorMode] = useState<ColorMode | null>(null);
  const xformBase = useRef<HTMLCanvasElement | null>(null);
  const [rec, setRec] = useState<RecState | null>(null);
  const [pendingAct, setPendingAct] = useState<RecState | null>(null);
  const [savedActs, setSavedActs] = useState<Preset[] | null>(null);
  const [actErr, setActErr] = useState("");
  const [actBusy, setActBusy] = useState(false);
  const recCtx = useRef<{ added: Map<string, string>; entries: unknown; last: ProState | null }>({ added: new Map(), entries: null, last: null });
  const startState = useRef<ProState | null>(null);
  const histCanvas = useRef<HTMLCanvasElement | null>(null);
  const histTmpVer = useRef(0);
  const [histReady, setHistReady] = useState("");
  // نمونهٔ ابزارهای محو / تیز / لکه‌کش (دورِ ۸) و قلم‌موی دلخواه
  const sampleCanvas = useRef<HTMLCanvasElement | null>(null);
  const [sampleVer, setSampleVer] = useState("");
  const tipRef = useRef<HTMLCanvasElement | null>(null);
  const [brushes, setBrushes] = useState<Preset[] | null>(null);
  const [brushName, setBrushName] = useState<string | null>(null);
  const [tipVer, setTipVer] = useState(0);
  const [gradOpen, setGradOpen] = useState(false);
  const [gradStops, setGradStops] = useState<Stop[]>(DEFAULT_STOPS);
  const [gradKind, setGradKind] = useState<"linear" | "radial" | "angle">("linear");
  const [gradAngle, setGradAngle] = useState(90);
  const [recent, setRecent] = useState<string[]>(() => {
    try {
      const v = JSON.parse(window.localStorage.getItem("nm.photo.colors") || "[]");
      return Array.isArray(v) ? v.filter((x) => typeof x === "string").slice(0, 10) : [];
    } catch {
      return [];
    }
  });
  const [brandColors, setBrandColors] = useState<string[]>([]);
  const [fxOpen, setFxOpen] = useState<string | null>(null);
  // ── دورِ ۱۱
  const t11 = useRef<Tools11 | null>(null);
  t11.current ??= new Tools11();
  const [t11Ver, setT11Ver] = useState(0);
  const [rulers, setRulersRaw] = useState<boolean>(() => {
    try {
      return window.localStorage.getItem("nm.photo.rulers") === "1";
    } catch {
      return false;
    }
  });
  const setRulers = (v: boolean) => {
    setRulersRaw(v);
    try {
      window.localStorage.setItem("nm.photo.rulers", v ? "1" : "0");
    } catch {
      /* حافظهٔ مرورگر بسته است */
    }
  };
  const [showGuides, setShowGuides] = useState(true);
  const [warp, setWarp] = useState<{ mode: "mesh" | "puppet"; source: Rgba; box: Box; keep: boolean; layer: Layer | null } | null>(null);
  const [fillDlg, setFillDlg] = useState<{ full: Rgba; content: Rgba; layer: Layer } | null>(null);
  const [alignOpen, setAlignOpen] = useState(false);
  const lastXform = useRef<Xform | null>(null);
  const seenEntries = useRef(new WeakSet<object>());
  const compAt = useRef(-1);
  const [amountOp, setAmountOp] = useState<"grow" | "shrink" | "smooth" | "border" | null>(null);
  const [crOpen, setCrOpen] = useState(false);
  const [savedOpen, setSavedOpen] = useState(false);
  const lastSel = useRef<HTMLCanvasElement | null>(null);
  const savedSels = useRef<{ id: string; name: string; canvas: HTMLCanvasElement }[]>([]);
  const [hdata, setHdata] = useState<HistData | null>(null);
  const [buildMsg, setBuildMsg] = useState<string | null>(null);
  const [fonts, setFonts] = useState<FontInfo[]>([{ key: "vazirmatn", title: "وزیرمتن", family: "Vazirmatn", weights: [300, 400, 500, 600, 700, 800], rtl: true }]);
  const [extraAssets, setExtraAssets] = useState<Asset[]>([]);
  const [saveMsg, setSaveMsg] = useState("");
  const [projectReady, setProjectReady] = useState(false);
  const [notice, setNotice] = useState<{ tone: "warn" | "bad" | "info"; text: string } | null>(null);
  const [busyOp, setBusyOp] = useState("");
  const [thumbVersion, setThumbVersion] = useState(0);
  const projRef = useRef<{ id: number; rev: number } | null>(null);
  const saving = useRef(false);
  /** پروژهٔ قدیمیِ کوچ‌نشده: تا کاربر چیزی را عوض نکرده ذخیرهٔ خودکار نکن (ذخیره fv=2 می‌زند) */
  const holdSave = useRef(false);

  const allAssets = useMemo(() => [...props.assets, ...extraAssets.filter((e) => !props.assets.some((a) => a.id === e.id))], [props.assets, extraAssets]);
  const src = asset.has_alpha ? asset.url : asset.preview;
  /**
   * تابعِ پایدار (useCallback) «setOpts»: تنظیمِ گزینه.
   * ورودی: p: Partial<ToolOpts>.
   * خروجی: نتیجهٔ setOptsState().
   * اثر جانبی: تغییر state: setOptsState.
   * وابسته به: [].
   */
  const setOpts = useCallback((p: Partial<ToolOpts>) => setOptsState((o) => ({ ...o, ...p })), []);
  /**
   * تابعِ پایدار (useCallback) «setTool»: تنظیمِ ابزار.
   * ورودی: t: ToolId.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setToolState، setPanelOpen.
   * وابسته به: [].
   */
  const setTool = useCallback((t: ToolId) => {
    setToolState(t);
    setPanelOpen(true);
  }, []);

  // ───────────────────────── پروژه: بازکردن، ذخیرهٔ خودکار
  useEffect(() => {
    let stop = false;
    (async () => {
      try {
        let proj = null as Awaited<ReturnType<typeof proApi.project>> | null;
        if (!props.startFrom) {
          const list = await proApi.projects(storeId, asset.id);
          if (list.length) proj = await proApi.project(storeId, list[0].id);
        }
        if (stop) return;
        if (proj && proj.data && Array.isArray((proj.data as { layers?: unknown }).layers)) {
          const { data, legacy } = normalizeLoaded(proj.data);
          holdSave.current = legacy;
          const ids = data.layers.flatMap((l) => (l.mask && l.mask.type === "paint" ? [l.mask.id] : []));
          await Promise.all(ids.map((id) => (proj!.masks[id] ? masks.loadUrl(id, proj!.masks[id]) : Promise.resolve(false))));
          // لایه‌های نقاشی: PNG ِ هر کدام؛ نبودنش ⇒ بومِ شفافِ تازه. شمارندهٔ ضربه‌ها از صفر شروع می‌شود تا برگشت با نسخه‌های این نشست هم‌خوان بماند.
          const fsz = { w: Math.max(2, Math.round(asset.width > 2048 ? 2048 : asset.width)), h: Math.max(2, Math.round(asset.height > 2048 ? 2048 : asset.height)) };
          if (paints.w <= 1) paints.setSize(fsz.w, fsz.h);
          const pids = data.layers.flatMap((l) => (isPaintLayer(l) ? [l.src.id] : []));
          await Promise.all(pids.map(async (id) => {
            const url = proj!.paints?.[id];
            const ok = url ? await paints.loadUrl(id, url) : false;
            if (!ok) paints.create(id);
          }));
          if (pids.length) data.layers = data.layers.map((l) => (isPaintLayer(l) ? ({ ...l, src: { ...l.src, rev: 0 } } as Layer) : l));
          // نقشهٔ مایع‌سازی (liquify.bin): اگر پروژه نشانش را دارد ولی فایل نیامد/خراب بود، نشان را بردار تا حالت و نقشه یکی بمانند
          liquify.onServer = !!proj.liquify;
          if (data.liquify) {
            let ok = false;
            if (proj.liquify) {
              try {
                ok = liquify.load(await proApi.getLiquify(storeId, proj.id), Number(data.liquify.rev) || proj.liquify.rev || 1);
              } catch {
                ok = false;
              }
            }
            if (!ok) data.liquify = null;
          }
          if (stop) return;
          hist.reset(data);
          projRef.current = { id: proj.id, rev: proj.rev };
          setSaveMsg("پروژهٔ ذخیره‌شده باز شد");
          const mig = (proj as { migration?: { migrated?: boolean; trivial?: boolean; notes?: string[]; error?: string } }).migration;
          if (mig?.error || legacy) {
            setNotice({ tone: "warn", text: "این پروژه با ویرایشگرِ قدیمی ساخته شده و تبدیلِ خودکارش به «قاب‌اول» ممکن نبود؛ جای لایه‌ها ممکن است جابه‌جا دیده شود. تا چیزی را عوض نکنید ذخیره نمی‌شود." });
          } else if (mig?.migrated && !mig.trivial) {
            setNotice({ tone: "info", text: `پروژه به مدلِ «قاب‌اول» (لایه‌ها نسبت به قابِ نهایی) تبدیل شد${mig.notes?.length ? ": " + mig.notes.join("؛ ") : ""}` });
          }
        } else {
          const created = await proApi.createProject(storeId, asset.id, serializeProject(stateRef.current) as unknown as Record<string, unknown>, asset.title);
          projRef.current = { id: created.id, rev: created.rev };
        }
      } catch {
        setNotice({ tone: "warn", text: "ذخیرهٔ خودکارِ پروژه در دسترس نیست؛ کارتان همچنان کار می‌کند ولی ذخیره نمی‌شود." });
      } finally {
        if (!stop) setProjectReady(true);
      }
    })();
    return () => {
      stop = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [asset.id]);

  /**
   * تابعِ پایدار (useCallback) «saveProject»: ذخیرهٔ پروژه.
   * خروجی: Promise ⇐ Promise<boolean>.
   * اثر جانبی: تغییر state: setSaveMsg؛ خطا پرتاب می‌کند (throw).
   * وابسته به: [masks, paints, storeId, liquify].
   */
  const saveProject = useCallback(async (): Promise<boolean> => {
    const pr = projRef.current;
    if (!pr || saving.current) return !!pr;
    saving.current = true;
    setSaveMsg("در حال ذخیره…");
    try {
      const layers = stateRef.current.layers;
      for (const id of [...masks.dirty]) {
        const used = layers.some((l) => l.mask?.type === "paint" && l.mask.id === id);
        if (!used) {
          masks.dirty.delete(id);
          continue;
        }
        const b = await masks.toBlob(id);
        if (b) {
          await proApi.putMask(storeId, pr.id, id, b);
          masks.dirty.delete(id);
        }
      }
      for (const id of [...paints.dirty]) {
        const used = layers.some((l) => isPaintLayer(l) && l.src.id === id);
        if (!used) {
          paints.dirty.delete(id);
          continue;
        }
        const b = await paints.toBlob(id);
        if (b) {
          await proApi.putPaint(storeId, pr.id, id, b);
          paints.dirty.delete(id);
        }
      }
      // نقشهٔ مایع‌سازی: با ماسک‌ها هم‌زمان ذخیره می‌شود (حالت نشان دارد ⇒ بنویس؛ نشان ندارد و روی سرور فایل هست ⇒ بردار)
      if (stateRef.current.liquify) {
        if (liquify.dirty || !liquify.onServer) {
          const v = liquify.ver;
          await proApi.putLiquify(storeId, pr.id, liquify.encode());
          liquify.onServer = true;
          if (liquify.ver === v) liquify.dirty = false;
        }
      } else if (liquify.onServer) {
        await proApi.deleteLiquify(storeId, pr.id);
        liquify.onServer = false;
        liquify.dirty = false;
      }
      const data = serializeProject(stateRef.current) as unknown as Record<string, unknown>;
      try {
        const res = await proApi.saveProject(storeId, pr.id, data, pr.rev);
        pr.rev = res.rev;
      } catch (e) {
        const resp = (e as { response?: { status?: number; data?: { project?: { rev: number } } } }).response;
        if (resp?.status === 409 && resp.data?.project) {
          const res = await proApi.saveProject(storeId, pr.id, data);
          pr.rev = res.rev;
        } else throw e;
      }
      setSaveMsg(`ذخیره شد ${new Date().toLocaleTimeString("fa-IR", { hour: "2-digit", minute: "2-digit" })}`);
      return true;
    } catch {
      setSaveMsg("ذخیره نشد");
      return false;
    } finally {
      saving.current = false;
    }
  }, [masks, paints, storeId, liquify]);

  useEffect(() => {
    if (!projectReady || !projRef.current) return;
    if (holdSave.current && !hist.canUndo) return;
    holdSave.current = false;
    const t = window.setTimeout(() => void saveProject(), 1500);
    return () => window.clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state, projectReady, saveProject]);

  // برگشت/جلو ⇒ ماسک‌های نقاشی‌شده را به نسخهٔ همان گام برگردان
  useEffect(() => {
    let changed = false;
    for (const l of state.layers) {
      if (l.mask?.type === "paint" && masks.has(l.mask.id)) {
        const want = l.mask.rev ?? 0;
        if ((masks.revs.get(l.mask.id) ?? 0) !== want && masks.restore(l.mask.id, want)) {
          masks.dirty.add(l.mask.id);
          changed = true;
        }
      }
    }
    for (const l of state.layers) {
      if (isPaintLayer(l) && paints.has(l.src.id)) {
        const want = l.src.rev ?? 0;
        if ((paints.revs.get(l.src.id) ?? 0) !== want && paints.restore(l.src.id, want)) changed = true;
      }
    }
    if (changed) stage?.redraw();
  }, [state.layers, masks, paints, stage]);

  // اولِ کار (برای قلمِ تاریخچه) و رنگ‌های برند
  useEffect(() => {
    if (projectReady && !startState.current) startState.current = JSON.parse(JSON.stringify(stateRef.current)) as ProState;
  }, [projectReady]);
  useEffect(() => {
    settingsApi.get(storeId).then((s) => setBrandColors(s.brand.colors ?? [])).catch(() => undefined);
  }, [storeId]);

  // برگشت/جلو ⇒ نقشهٔ مایع‌سازی را به نسخهٔ همان گام برگردان (state.liquify.rev؛ نبودنش = نقشهٔ صفر)
  useEffect(() => {
    const want = state.liquify?.rev ?? 0;
    if (liquify.rev !== want && liquify.restore(want)) stage?.redraw();
  }, [state.liquify, liquify, stage]);

  useEffect(() => {
    proApi.fonts(storeId).then(setFonts).catch(() => undefined);
  }, [storeId]);

  // ───────────────────────── پیش‌نمایشِ دقیق از سرورِ پردازش (کیت)
  const [exactImg, setExactImg] = useState<HTMLImageElement | null>(null);
  const [exactStatus, setExactStatus] = useState<"off" | "offline" | "pending" | "ready" | "error">("off");
  const exactJob = useRef<string | null>(null);
  const exactToken = useRef(0);
  const devKey = developKeys(state);
  useEffect(() => {
    exactToken.current++;
    const token = exactToken.current;
    setExactImg(null);
    const ops = buildProOperations(stateRef.current, { quick: false }).filter((o) => EXACT_TOOLS.has(o.tool));
    if (exactJob.current) {
      void proApi.exactCancel(storeId, exactJob.current);
      exactJob.current = null;
    }
    if (!ops.length) {
      setExactStatus("off");
      return;
    }
    setExactStatus(nodeOn ? "pending" : "offline");
    if (!nodeOn) return;
    const timer = window.setTimeout(async () => {
      try {
        const start = await proApi.exact(storeId, asset.id, ops.map((o) => ({ tool: o.tool, params: o.params })), 1280);
        if (token !== exactToken.current) {
          if (start.job) void proApi.exactCancel(storeId, start.job);
          return;
        }
        if (!start.online || start.state === "OFFLINE") return setExactStatus("offline");
        if (start.state === "NOOP" || !start.job) return setExactStatus("off");
        exactJob.current = start.job;
        for (let i = 0; i < 200; i++) {
          const st = await proApi.exactStatus(storeId, start.job);
          if (token !== exactToken.current) return;
          if (st.state === "COMPLETED" && st.url) {
            const img = await loadImg(st.url);
            if (token !== exactToken.current) return;
            exactJob.current = null;
            setExactImg(img);
            setExactStatus("ready");
            return;
          }
          if (st.state === "FAILED" || st.state === "CANCELLED") {
            exactJob.current = null;
            return setExactStatus("error");
          }
          await new Promise((r) => setTimeout(r, 1200));
        }
        setExactStatus("error");
      } catch {
        if (token === exactToken.current) setExactStatus("error");
      }
    }, 1000);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [devKey, nodeOn, asset.id]);

  // ───────────────────────── لغزنده‌ها
  /**
   * تابع «liveAdjust»: تنظیمِ زنده.
   * ورودی: key: string، v: number.
   * خروجی: بدون مقدار.
   */
  const liveAdjust = (key: string, v: number) => {
    const def = kit.params.find((p) => p.key === key)?.default ?? 0;
    hist.live((s) => {
      const a = { ...s.adjust };
      if (Math.abs(v - def) < 1e-9) delete a[key];
      else a[key] = v;
      return { ...s, adjust: a };
    });
  };
  /**
   * تابع «resetKeys»: بازنشانیِ کلید.
   * ورودی: keys: string[]، label: string.
   * خروجی: نتیجهٔ hist.apply().
   */
  const resetKeys = (keys: string[], label: string) =>
    hist.apply(label, (s) => {
      const a = { ...s.adjust };
      keys.forEach((k) => delete a[k]);
      return { ...s, adjust: a };
    });
  /**
   * تابع «setTools»: تنظیمِ ابزار.
   * ورودی: label: string، key: string، params: Params | null.
   * خروجی: نتیجهٔ hist.apply().
   */
  const setTools = (label: string, key: string, params: Params | null) =>
    hist.apply(label, (s) => {
      const t = { ...s.tools };
      if (params) t[key] = params;
      else delete t[key];
      return { ...s, tools: t };
    });
  /**
   * تابع «liveTools»: ابزارِ زنده.
   * ورودی: key: string، params: Params.
   * خروجی: نتیجهٔ hist.live().
   */
  const liveTools = (key: string, params: Params) => hist.live((s) => ({ ...s, tools: { ...s.tools, [key]: params } }));

  // اندازهٔ عکس پس از پرسپکتیو/چرخش/صاف‌کردن (برای نسبتِ برش) و قابِ نهایی (اندازهٔ بوم) — محاسبهٔ خالص، مستقل از نما
  const { Wt, Ht } = useMemo(() => photoGeoSizes(asset.width, asset.height, state), [asset.width, asset.height, state.turn, state.straighten, state.persp]); // eslint-disable-line react-hooks/exhaustive-deps
  const frameSpec = useMemo(
    () => makeFrameSpec(asset.width, asset.height, frameInputOf(state)),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [asset.width, asset.height, state.turn, state.straighten, state.flipH, state.flipV, state.crop, state.persp, state.tools],
  );
  const aspectRatio = useMemo(() => {
    const a = ASPECTS.find((x) => x.key === aspectKey);
    if (!a || a.ratio === null) return null;
    const r = a.ratio === 0 ? Wt / Ht : a.ratio;
    return flipAspect && a.ratio !== 0 && a.ratio !== 1 ? 1 / r : r;
  }, [aspectKey, flipAspect, Wt, Ht]);
  /**
   * تابع «chooseAspect»: انتخابِ نسبت تصویر.
   * ورودی: key: string.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setAspectKey.
   */
  const chooseAspect = (key: string) => {
    setAspectKey(key);
    const a = ASPECTS.find((x) => x.key === key)!;
    if (a.ratio === null) return;
    const r0 = a.ratio === 0 ? Wt / Ht : a.ratio;
    const r = flipAspect && a.ratio !== 0 && a.ratio !== 1 ? 1 / r0 : r0;
    hist.apply(`برش ${a.title}`, (s) => ({ ...s, crop: aspectRect(r, Wt, Ht) }));
  };
  /**
   * تابع «rotate»: چرخش.
   * ورودی: delta: number.
   * خروجی: نتیجهٔ hist.apply().
   */
  const rotate = (delta: number) =>
    hist.apply("چرخش", (s) => ({ ...s, turn: ((((s.turn + delta) % 360) + 360) % 360) as ProState["turn"], crop: { ...FULL } }));

  // ───────────────────────── برش: تأیید (Enter) و انصراف (Esc) — برش غیرمخرب است؛ هر وقت دوباره ابزارِ برش را بزنید قابِ فعلی را می‌بینید
  const [autoMsg, setAutoMsg] = useState("");
  const cropSnap = useRef<{ crop: ProState["crop"]; turn: ProState["turn"]; straighten: number; flipH: boolean; flipV: boolean; frame: Params | null } | null>(null);
  const storeFrameJson = JSON.stringify(STORE_FRAME);
  const storeFrameOn = !!state.tools.crop_format && JSON.stringify(state.tools.crop_format) === storeFrameJson;
  /**
   * تابع «toggleStoreFrame»: تغییر وضعیتِ فریمِ فروشگاه.
   * خروجی: نتیجهٔ hist.apply().
   */
  const toggleStoreFrame = () =>
    hist.apply(storeFrameOn ? "برداشتنِ قابِ فروشگاه" : "قابِ فروشگاه", (s) => {
      const t = { ...s.tools };
      if (storeFrameOn) delete t.crop_format;
      else t.crop_format = STORE_FRAME;
      return { ...s, tools: t };
    });
  /**
   * تابع «applyCrop»: اعمالِ برش.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setAutoMsg، setTool، setStatus.
   */
  const applyCrop = () => {
    cropSnap.current = null;
    setAutoMsg("");
    setTool("move");
    setStatus("برش اعمال شد؛ هر وقت خواستید با ابزارِ برش (C) دوباره عوضش کنید");
  };
  /**
   * تابع «cancelCrop»: لغوی برش.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setAutoMsg، setTool.
   */
  const cancelCrop = () => {
    const snap = cropSnap.current;
    cropSnap.current = null;
    setAutoMsg("");
    if (snap) {
      const cur = stateRef.current;
      const same = JSON.stringify([cur.crop, cur.turn, cur.straighten, cur.flipH, cur.flipV, cur.tools.crop_format ?? null]) === JSON.stringify([snap.crop, snap.turn, snap.straighten, snap.flipH, snap.flipV, snap.frame]);
      if (!same) {
        hist.apply("انصرافِ برش", (s) => {
          const t = { ...s.tools };
          if (snap.frame) t.crop_format = snap.frame;
          else delete t.crop_format;
          return { ...s, crop: snap.crop, turn: snap.turn, straighten: snap.straighten, flipH: snap.flipH, flipV: snap.flipV, tools: t };
        });
      }
    }
    setTool("move");
  };
  /**
   * تابع «autoStraighten»: straighten خودکار.
   * خروجی: نتیجهٔ setAutoMsg() یا بدون مقدار.
   * اثر جانبی: تغییر state: setAutoMsg.
   */
  const autoStraighten = () => {
    const eng = stage?.engine;
    const d = eng?.baseCpu;
    if (!d) return setAutoMsg("عکس هنوز آماده نیست.");
    const t = detectTilt(d as unknown as { data: Uint8ClampedArray; width: number; height: number });
    if (t.confidence < 0.18 || Math.abs(t.angle) < 0.15) {
      setAutoMsg(t.confidence < 0.18 ? "افق یا خطِ مشخصی پیدا نشد؛ با لغزنده دستی صاف کنید." : "عکس از قبل صاف است.");
      if (t.confidence >= 0.18 && stateRef.current.straighten !== 0) hist.apply("تشخیصِ خودکارِ افق", (s) => ({ ...s, straighten: 0 }));
      return;
    }
    // تشخیص روی عکسِ اصل است (نه روی عکسِ چرخیده) ⇒ زاویه «گذاشته» می‌شود، نه «اضافه»؛ دوباره زدنِ دکمه چیزی را دوبرابر نمی‌کند
    const a = Math.round(Math.max(-15, Math.min(15, t.angle)) * 10) / 10;
    if (Math.abs(stateRef.current.straighten - a) < 0.05) return setAutoMsg(`همین حالا ${fa(Math.abs(a))}° اصلاح شده است.`);
    hist.apply("تشخیصِ خودکارِ افق", (s) => ({ ...s, straighten: a }));
    setAutoMsg(`${fa(Math.abs(a))}° ${a > 0 ? "ساعتگرد" : "پادساعتگرد"} کج بود؛ صاف شد.`);
  };

  // قلابِ آزمونِ مرورگر (فقط خواندنی/اعمالِ حالت؛ برای کاربر بی‌اثر است)
  useEffect(() => {
    (window as unknown as { __photoProCtl?: unknown }).__photoProCtl = {
      apply: (p: Partial<ProState>) => hist.apply("آزمون", (s) => ({ ...s, ...p })),
      state: () => stateRef.current,
      tool: (t: ToolId) => setTool(t),
      active: (id: string | null) => setActiveId(id),
      opts: (o: Partial<ToolOpts>) => setOpts(o),
      fromOps: (ops: { tool: string; params: Params }[]) => proStateFromOperations(ops),
      buildOps: (quick: boolean) => buildProOperations(stateRef.current, { quick, projectId: 0, window: stageRef.current?.smartWindow(stateRef.current) ?? null }),
      /** بومِ نهایی: اندازهٔ واقعی (Wf×Hf) و کاری (Wc×Hc)، پنجرهٔ سوژه */
      canvasSize: () => {
        const e = stageRef.current?.engine;
        const f = stageRef.current?.frame();
        return e && f ? { Wf: f.Wf, Hf: f.Hf, Wc: e.Wc, Hc: e.Hc, trivial: f.trivial, smartPending: f.smartPending } : null;
      },
      frame: () => stageRef.current?.frame() ?? null,
      smartWindow: () => stageRef.current?.smartWindow(stateRef.current) ?? null,
      /** انتخابِ فعلی (فضای بومِ نهایی) به‌صورتِ data URL — برای آزمون */
      selectionInfo: () => ({ active: selection.active, w: selection.w, h: selection.h, url: selection.canvas ? selection.canvas.toDataURL("image/png") : null }),
      /** لایه‌های نقاشی (آزمون): شناسه‌ها، نسخه‌ها، پیکسلِ یک نقطه و درصدِ پوشش */
      paintInfo: () => ({ ids: [...paints.map.keys()], revs: Object.fromEntries(paints.revs), dirty: [...paints.dirty], w: paints.w, h: paints.h }),
      paintPixel: (id: string, nx: number, ny: number) => {
        const e = paints.get(id);
        if (!e) return null;
        const x = Math.min(e.canvas.width - 1, Math.max(0, Math.round(nx * (e.canvas.width - 1))));
        const y = Math.min(e.canvas.height - 1, Math.max(0, Math.round(ny * (e.canvas.height - 1))));
        return Array.from(e.canvas.getContext("2d", { willReadFrequently: true })!.getImageData(x, y, 1, 1).data);
      },
      paintCoverage: (id: string) => {
        const e = paints.get(id);
        if (!e) return -1;
        const d = e.canvas.getContext("2d", { willReadFrequently: true })!.getImageData(0, 0, e.canvas.width, e.canvas.height).data;
        let n = 0;
        for (let i = 3; i < d.length; i += 4) if (d[i] > 8) n++;
        return n / (e.canvas.width * e.canvas.height);
      },
      /** قلم و مایع‌سازی (آزمون) */
      penInfo: () => ({ pts: pen.pts, closed: pen.closed, done: pen.done }),
      liqInfo: () => {
        let m = 0;
        for (let i = 0; i < liquify.field.length; i++) m = Math.max(m, Math.abs(liquify.field[i]));
        return { rev: liquify.rev, ver: liquify.ver, active: liquify.active, dirty: liquify.dirty, onServer: liquify.onServer, gw: liquify.gw, gh: liquify.gh, maxAbs: m };
      },
      liqBytes: () => Array.from(liquify.encode()),
      /** آزمون: میدانِ مایع‌سازی را از بایت‌های LQF1 بخوان و ثبت کن */
      liqSet: (bytes: number[], label = "مایع‌سازی") => {
        const tmp = new LiquifyStore();
        tmp.init(asset.width, asset.height);
        if (!tmp.load(new Uint8Array(bytes).buffer, 1) || tmp.gw !== liquify.gw || tmp.gh !== liquify.gh) return false;
        liquify.field.set(tmp.field);
        liquify.touch();
        const rev = liquify.commit();
        hist.apply(label, (s) => ({ ...s, liquify: { rev } }));
        return true;
      },
    };
  });

  // ───────────────────────── لایه‌ها
  /**
   * تابع «patch»: اصلاح.
   * ورودی: id: string، p: Partial<Layer>، label: string.
   * خروجی: نتیجهٔ hist.apply().
   */
  const patch = (id: string, p: Partial<Layer>, label: string) =>
    hist.apply(label, (s) => ({ ...s, layers: s.layers.map((l) => (l.id === id ? ({ ...l, ...p } as Layer) : l)) }));
  /**
   * تابع «addLayer»: افزودنِ لایه.
   * ورودی: l: Layer، label: string، after?: string.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setActiveId.
   */
  const addLayer = (l: Layer, label: string, after?: string) => {
    hist.apply(label, (s) => {
      if (!after) return { ...s, layers: [...s.layers, l] };
      const i = s.layers.findIndex((x) => x.id === after);
      const arr = [...s.layers];
      arr.splice(i + 1, 0, l);
      return { ...s, layers: arr };
    });
    setActiveId(l.id);
  };
  const activeLayer = state.layers.find((l) => l.id === activeId) ?? null;

  /**
   * تابع «imgUrl»: img نشانی.
   * ورودی: id: number.
   * خروجی: مقدارِ a.url یا مقدارِ a.preview یا null.
   */
  const imgUrl = (id: number) => {
    const a = allAssets.find((x) => x.id === id);
    return a ? (a.has_alpha ? a.url : a.preview || a.url) : null;
  };

  const actions: ProActions = {
    addText: () => {
      const l = makeText(0.5, 0.5);
      addLayer(l, "متن");
      setTool("move");
      setTab("layers");
      window.setTimeout(() => actions.focusText(), 80);
    },
    addShape: (shape) => {
      addLayer(makeShape(shape), shape === "rect" ? "مستطیل" : shape === "ellipse" ? "بیضی" : "خط");
      setTool("move");
    },
    addImageFromAsset: (aid) => {
      const a = allAssets.find((x) => x.id === aid);
      if (!a) return;
      const l = makeImage({ kind: "asset", asset: aid }, a.title);
      l.w = 0.45;
      addLayer(l, "تصویر");
      setTool("move");
    },
    addLogo: () => {
      const l = makeImage({ kind: "logo" }, "لوگو");
      l.w = 0.18;
      l.cx = 0.86;
      l.cy = 0.9;
      addLayer(l, "لوگو");
      setTool("move");
    },
    uploadImage: async (file) => {
      setBusyOp("آپلود تصویر…");
      try {
        const res = await photoApi.upload(storeId, [file]);
        const a = res.assets[0];
        if (!a) throw new Error(res.errors[0] ?? "آپلود نشد.");
        setExtraAssets((e) => [...e, a]);
        const l = makeImage({ kind: "asset", asset: a.id }, a.title);
        l.w = 0.45;
        addLayer(l, "تصویر");
        setTool("move");
      } catch (e) {
        setNotice({ tone: "bad", text: e instanceof Error ? e.message : "آپلود نشد." });
      } finally {
        setBusyOp("");
      }
    },
    addAdjust: () => {
      addLayer(makeAdjust("لایهٔ تنظیم"), "لایهٔ تنظیم");
      setTab("layers");
    },
    addRetouch: () => {
      addLayer(makeRetouch(), "لایهٔ روتوش");
      setTool("clone");
    },
    addWatermark: () => {
      const l = makeText(0.5, 0.5, props.asset.product_name ?? "برند شما");
      l.name = "واترمارک";
      l.size = 0.04;
      l.opacity = 0.35;
      l.tile = { angle: 28, gap: 1.6 };
      l.shadow = null;
      addLayer(l, "واترمارک");
    },
    duplicate: (id) => {
      const st0 = stateRef.current;
      const src0 = st0.layers.find((l) => l.id === id);
      if (!src0 || src0.type === "base") return;
      // رونوشتِ عمیق: گروه ⇒ با همهٔ نوادگان (شناسه‌ها نو، parent نگاشته، ماسکِ نقاشی‌شده کپی)
      const { clones, map } = cloneSubtree(st0.layers, id, nid);
      const topId = map.get(id)!;
      for (const copy of clones) {
        if (copy.id === topId) copy.name = `${src0.name} کپی`;
        if ("cx" in copy) {
          copy.cx = Math.min(0.98, copy.cx + 0.03);
          copy.cy = Math.min(0.98, copy.cy + 0.03);
        }
        if (copy.mask && copy.mask.type === "paint") {
          const nm = nid();
          masks.copy(copy.mask.id, nm);
          copy.mask = { ...copy.mask, id: nm, rev: 0 };
        }
        if (isPaintLayer(copy)) {
          const np = nid();
          paints.copy(copy.src.id, np);
          (copy as Layer & { src: unknown }).src = { kind: "paint", id: np, rev: 0 };
        }
      }
      // جای رونوشت: درست بالای خودِ لایه (برای گروه: بالای سرگروه)
      hist.apply("رونوشتِ لایه", (s) => {
        const i = s.layers.findIndex((x) => x.id === id);
        const arr = [...s.layers];
        arr.splice(i + 1, 0, ...clones);
        return { ...s, layers: canonical(arr) };
      });
      setActiveId(topId);
    },
    remove: (id) => {
      const st0 = stateRef.current;
      const l = st0.layers.find((x) => x.id === id);
      if (!l || l.type === "base" || effectivelyLocked(st0.layers, l)) return;
      const idx = st0.layers.findIndex((x) => x.id === id);
      // گروه ⇒ همراهِ همهٔ نوادگانش حذف می‌شود (یک گامِ تاریخچه)؛ ماسک‌های نقاشی‌شدهٔ همه پاک می‌شود
      const { layers: rest, removed } = removeWithDescendants(st0.layers, id);
      for (const r of removed) if (r.mask?.type === "paint") masks.remove(r.mask.id);
      hist.apply(removed.length > 1 ? "حذفِ گروه" : "حذفِ لایه", (s) => ({ ...s, layers: removeWithDescendants(s.layers, id).layers }));
      setActiveId(rest[Math.max(0, Math.min(rest.length - 1, idx - 1 - (removed.length - 1)))]?.id ?? null);
    },
    mergeDown: async (id) => {
      const st = stateRef.current;
      const i = st.layers.findIndex((l) => l.id === id);
      const upper = st.layers[i];
      const sibs = siblingsOf(st.layers, id);
      const lower = sibs[sibs.findIndex((l) => l.id === id) - 1]; // نزدیک‌ترین هم‌خواهرِ پایین‌تر (در همان گروه)
      /**
       * تابع «ok»: موفق.
       * ورودی: l?: Layer.
       * خروجی: boolean.
       */
      const ok = (l?: Layer) => l && (l.type === "image" || l.type === "text" || l.type === "shape");
      const api = stageRef.current;
      if (!api || !ok(upper) || !ok(lower)) return null;
      setBusyOp("تلفیق…");
      try {
        api.engine.render(st, { masks: masks.map, only: new Set([upper.id, lower.id]) });
        const full = api.readFull();
        api.redraw();
        if (!full) return null;
        const { data, w, h } = full;
        let x0 = w;
        let y0 = h;
        let x1 = -1;
        let y1 = -1;
        for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (data[(y * w + x) * 4 + 3] > 2) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
        if (x1 < 0) return null;
        const bw = x1 - x0 + 1;
        const bh = y1 - y0 + 1;
        const cv = document.createElement("canvas");
        cv.width = bw;
        cv.height = bh;
        const sub = new ImageData(bw, bh);
        for (let y = 0; y < bh; y++) sub.data.set(data.subarray(((y + y0) * w + x0) * 4, ((y + y0) * w + x0 + bw) * 4), y * bw * 4);
        cv.getContext("2d")!.putImageData(sub, 0, 0);
        const blob = await new Promise<Blob | null>((r) => cv.toBlob(r, "image/png"));
        if (!blob) return null;
        const res = await photoApi.upload(storeId, [new File([blob], `merged-${nid()}.png`, { type: "image/png" })]);
        const a = res.assets[0];
        if (!a) throw new Error(res.errors[0] ?? "آپلود نشد.");
        setExtraAssets((e) => [...e, a]);
        const nl = makeImage({ kind: "asset", asset: a.id }, `${lower.name} + ${upper.name}`);
        nl.w = bw / w;
        nl.cx = (x0 + bw / 2) / w;
        nl.cy = (y0 + bh / 2) / h;
        if (lower.parent) nl.parent = lower.parent;
        hist.apply("تلفیقِ لایه‌ها", (s) => {
          const arr = s.layers.filter((l) => l.id !== upper.id && l.id !== lower.id);
          const at = Math.max(0, s.layers.findIndex((l) => l.id === lower.id));
          arr.splice(Math.min(at, arr.length), 0, nl);
          return { ...s, layers: arr };
        });
        setActiveId(nl.id);
        return nl.id;
      } catch (e) {
        setNotice({ tone: "bad", text: e instanceof Error ? e.message : "تلفیق نشد." });
        return null;
      } finally {
        setBusyOp("");
      }
    },
    reorder: (id, index) =>
      hist.apply("جابه‌جاییِ لایه", (s) => {
        const arr = [...s.layers];
        const from = arr.findIndex((l) => l.id === id);
        if (from < 0) return s;
        const [l] = arr.splice(from, 1);
        arr.splice(Math.max(0, Math.min(arr.length, index)), 0, l);
        return { ...s, layers: arr };
      }),
    newGroup: () => {
      const st0 = stateRef.current;
      const g = makeGroup(`گروه ${fa(st0.layers.filter((l) => l.type === "group").length + 1)}`);
      const act = st0.layers.find((l) => l.id === activeIdRef.current);
      const gs = new Set(st0.layers.filter((l) => l.type === "group").map((l) => l.id));
      const par = act ? parentIdOf(act, gs) : null;
      if (par) g.parent = par;
      hist.apply("گروهِ جدید", (s) => {
        const i = act ? s.layers.findIndex((x) => x.id === act.id) : -1;
        const arr = [...s.layers];
        arr.splice(i >= 0 ? i + 1 : arr.length, 0, g);
        return { ...s, layers: canonical(arr) };
      });
      setActiveId(g.id);
    },
    group: (id) => {
      const st0 = stateRef.current;
      const g = makeGroup(`گروه ${fa(st0.layers.filter((l) => l.type === "group").length + 1)}`);
      const r = wrapInGroup(st0.layers, id, g);
      if (!r) {
        setNotice({ tone: "info", text: "این لایه را نمی‌شود گروه کرد (لایهٔ عکس، یا بیش از ۴ سطح تودرتو)." });
        return null;
      }
      hist.apply("گروه کردنِ لایه", (s) => {
        const rr = wrapInGroup(s.layers, id, g);
        return rr ? { ...s, layers: rr.layers } : s;
      });
      setActiveId(r.groupId);
      return r.groupId;
    },
    ungroup: (id) => {
      const st0 = stateRef.current;
      const g = st0.layers.find((l) => l.id === id);
      if (!g || g.type !== "group" || effectivelyLocked(st0.layers, g)) return;
      if (g.mask?.type === "paint") masks.remove(g.mask.id);
      const kids = st0.layers.filter((l) => l.parent === id);
      hist.apply("بازکردنِ گروه", (s) => ({ ...s, layers: ungroupLayers(s.layers, id) }));
      setActiveId(kids[kids.length - 1]?.id ?? null);
    },
    moveLayer: (id, parent, index) =>
      hist.apply("جابه‌جاییِ لایه", (s) => {
        const next = moveTo(s.layers, id, parent, index);
        return next === s.layers ? s : { ...s, layers: next };
      }),
    moveSibling: (id, dir) =>
      hist.apply("جابه‌جاییِ لایه", (s) => {
        const next = treeMoveSibling(s.layers, id, dir);
        return next === s.layers ? s : { ...s, layers: next };
      }),
    toggleClip: (id) => {
      const l = stateRef.current.layers.find((x) => x.id === id);
      if (!l || l.type === "base") return;
      if (!l.clip && !clipTarget(stateRef.current.layers, id)) return;
      hist.apply(l.clip ? "برداشتنِ برش به لایهٔ زیرین" : "برش به لایهٔ زیرین", (s) => ({
        ...s, layers: s.layers.map((x) => (x.id === id ? ({ ...x, clip: !x.clip } as Layer) : x)),
      }));
    },
    setCollapsed: (id, v) =>
      hist.live((s) => ({ ...s, layers: s.layers.map((l) => (l.id === id && l.type === "group" ? { ...l, collapsed: v } : l)) })),
    addMask: (id, kind: MaskKind) => {
      let m: MaskSpec;
      if (kind === "reveal" || kind === "hide") {
        const mid = nid();
        masks.create(mid, kind === "reveal");
        m = { type: "paint", id: mid, invert: false, rev: 0 };
        // سفید ⇒ با قلم پاک می‌کنیم (سیاه)؛ سیاه ⇒ با قلم باز می‌کنیم (سفید) — پرچمِ «پاک‌کن» هر بار صریح تنظیم می‌شود
        setOpts({ erase: kind === "reveal" });
      } else if (kind === "linear") m = { type: "linear", p0: [0.5, 0.3], p1: [0.5, 0.7], invert: false };
      else m = { type: "radial", c: [0.5, 0.5], rx: 0.3, ry: 0.2, feather: 0.6, invert: false };
      patch(id, { mask: m } as Partial<Layer>, "افزودنِ ماسک");
      if (m.type !== "paint") setTool("move");
      else {
        // ماسکِ نقاشی‌شده ⇒ همان لحظه قلمِ ماسک (نوارِ گزینه‌ها: اندازه/سختی/شدت/پاک‌کن)؛ کاربر لازم نیست «نقاشی روی ماسک» را بزند
        setActiveId(id);
        setTool("brush");
      }
    },
    removeMask: (id) => {
      const l = stateRef.current.layers.find((x) => x.id === id);
      if (l?.mask?.type === "paint") masks.remove(l.mask.id);
      patch(id, { mask: null } as Partial<Layer>, "حذفِ ماسک");
    },
    maskFromSelection: (id) => {
      if (!selection.active) return setNotice({ tone: "info", text: "اول با ابزارهای انتخاب (M, E, L, W) ناحیه‌ای را انتخاب کنید." });
      const mid = nid();
      selection.toMask(mid, masks);
      patch(id, { mask: { type: "paint", id: mid, invert: false, rev: 0 } } as Partial<Layer>, "ماسک از انتخاب");
    },
    paintMask: (id) => {
      setActiveId(id);
      setTool("brush");
    },
    textPath: (id: string, on: boolean) => {
      const cur = stateRef.current.layers.find((x) => x.id === id);
      if (!cur || cur.type !== "text") return;
      if (!on) {
        hist.apply("برداشتنِ مسیرِ متن", (s) => ({ ...s, layers: s.layers.map((l) => (l.id === id && l.type === "text" ? ({ ...l, tpath: null } as Layer) : l)) }));
        return;
      }
      if (pen.pts.length < 2) {
        setTool("pen");
        return setNotice({ tone: "info", text: "اول با ابزارِ قلم یک مسیر بکشید (دست‌کم ۲ نقطه)؛ بعد «متن روی مسیر» را بزنید." });
      }
      const fr = stage?.frame() ?? frameSpec;
      const Wc = fr.Wf;
      const Hc = fr.Hf;
      const sp = pen.toShapePath();
      const poly = flattenPx(sp, Wc, Hc);
      const xs = poly.map((p) => p[0]);
      const ys = poly.map((p) => p[1]);
      const cxp = (Math.min(...xs) + Math.max(...xs)) / 2;
      const cyp = (Math.min(...ys) + Math.max(...ys)) / 2;
      /**
       * تابع «r5»: r5.
       * ورودی: v: number.
       * خروجی: number.
       */
      const r5 = (v: number) => Math.round(v * 1e5) / 1e5;
      // نقطه‌ها: کسری از پهنای بوم، نسبت به مرکزِ جعبهٔ مسیر (y هم بر پهنا تقسیم می‌شود)؛ دستگیره‌ها هم
      const tp = {
        closed: false,
        pts: sp.pts.map((p) => ({
          x: r5((p.x * Wc - cxp) / Wc), y: r5((p.y * Hc - cyp) / Wc),
          hi: p.hi ? ([r5(p.hi[0]), r5((p.hi[1] * Hc) / Wc)] as [number, number]) : null,
          ho: p.ho ? ([r5(p.ho[0]), r5((p.ho[1] * Hc) / Wc)] as [number, number]) : null,
        })),
      };
      hist.apply("متن روی مسیر", (s) => ({ ...s, layers: s.layers.map((l) => (l.id === id && l.type === "text" ? ({ ...l, tpath: tp, cx: r5(cxp / Wc), cy: r5(cyp / Hc), rot: 0, warp: null } as Layer) : l)) }));
      pen.clear();
      bumpPen();
      setStatus("متن روی مسیر نشست؛ برای جابه‌جایی لایه را بکشید");
    },
    focusText: () => {
      const el = document.querySelector<HTMLTextAreaElement>('[data-testid="text-input"]');
      el?.focus();
      el?.select();
    },
  };

  // لایهٔ تنظیمِ موضعی
  const localBrush = () => {
    const mid = nid();
    masks.create(mid, false);
    const l: AdjustLayer = { ...makeAdjust("تنظیمِ موضعی (قلم)", { exposure: 0.5 }), mask: { type: "paint", id: mid, invert: false, rev: 0 } };
    addLayer(l, "تنظیمِ موضعی");
    setOpts({ erase: false });
    setTool("brush");
    setTab("layers");
    setStatus("با قلم روی جاهایی که می‌خواهید اثر کند نقاشی کنید؛ لغزنده‌ها در زبانهٔ «لایه‌ها»");
  };
  /**
   * تابع «localGradient»: local گرادیان.
   * ورودی: kind: "linear" | "radial".
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setOpts، setTool، setTab.
   */
  const localGradient = (kind: "linear" | "radial") => {
    setOpts({ gradKind: kind });
    setTool("gradient");
    setTab("layers");
  };
  /**
   * تابع «adjustFromSelection»: تنظیم از انتخاب.
   * خروجی: نتیجهٔ setNotice().
   * اثر جانبی: تغییر state: setNotice، setSelVer، setTab.
   */
  const adjustFromSelection = () => {
    if (!selection.active) return setNotice({ tone: "info", text: "اول ناحیه‌ای را انتخاب کنید." });
    const mid = nid();
    selection.toMask(mid, masks);
    const l: AdjustLayer = { ...makeAdjust("تنظیم روی انتخاب", { exposure: 0.4 }), mask: { type: "paint", id: mid, invert: false, rev: 0 } };
    addLayer(l, "تنظیم روی انتخاب");
    selection.clear();
    setSelVer((v) => v + 1);
    setTab("layers");
  };

  // ───────────────────────── انتخاب (selection)
  /**
   * تابع «bumpSel»: افزایشِ انتخاب.
   * خروجی: نتیجهٔ setSelVer().
   * اثر جانبی: تغییر state: setSelVer.
   */
  const bumpSel = () => setSelVer((v) => v + 1);
  /**
   * تابع «selInvert»: invert انتخاب.
   * خروجی: بدون مقدار.
   */
  const selInvert = () => {
    if (!selection.active) {
      selection.paint((c) => c.rect(0, 0, selection.w, selection.h), "new");
    } else selection.invert();
    bumpSel();
    stage?.redraw();
  };
  /**
   * تابع «selAll»: همهٔ انتخاب.
   * خروجی: بدون مقدار.
   */
  const selAll = () => {
    selection.paint((c) => c.rect(0, 0, selection.w, selection.h), "new");
    bumpSel();
    stage?.redraw();
  };
  /**
   * تابع «selClear»: پاک‌سازیِ انتخاب.
   * خروجی: بدون مقدار.
   */
  const selClear = () => {
    lastSel.current = selection.snapshot() ?? lastSel.current;
    selection.clear();
    bumpSel();
    stage?.redraw();
  };
  /**
   * تابع «selFeather»: feather انتخاب.
   * ورودی: px: number.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setOpts.
   */
  const selFeather = (px: number) => {
    setOpts({ feather: px });
  };
  /**
   * تابع «selApplyFeather»: feather اعمالِ انتخاب.
   * خروجی: بدون مقدار.
   */
  const selApplyFeather = () => {
    selection.feather(opts.feather);
    bumpSel();
    stage?.redraw();
  };
  /**
   * تابع «pickSubject»: انتخابِ سوژه.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setBusyOp، setStatus، setNotice؛ زمان‌بندی (setTimeout)؛ خطا پرتاب می‌کند
   * (throw).
   */
  const pickSubject = async () => {
    setBusyOp("انتخابِ سوژه…");
    try {
      let r = await proApi.subject(storeId, asset.id);
      for (let i = 0; i < 60 && r.state !== "READY" && r.state !== "FAILED" && r.job; i++) {
        await new Promise((res) => setTimeout(res, 1500));
        r = await proApi.subjectStatus(storeId, r.job);
      }
      if (r.state !== "READY" || !r.url) throw new Error(r.error || r.message || "سوژه پیدا نشد.");
      const img = await loadImg(r.url);
      // ماسکِ سوژه از سرور در فضای عکس است؛ انتخاب در فضای بومِ نهایی ⇒ از همان قاب رد می‌شود
      selection.fromImage(stage?.warpToCanvas(img) ?? img, "new");
      bumpSel();
      stage?.redraw();
      setStatus(r.method === "kit" ? "سوژه با کیتِ سرورِ پردازش انتخاب شد" : "سوژه با الگوریتمِ سبکِ سرورِ سایت انتخاب شد (روی پس‌زمینهٔ شلوغ ممکن است ناپاک باشد)");
    } catch (e) {
      setNotice({ tone: "bad", text: e instanceof Error ? e.message : "انتخابِ سوژه شکست خورد." });
    } finally {
      setBusyOp("");
    }
  };

  // ───────────────────────── قلم (Pen): مسیر ⇒ انتخاب / ماسک / لایهٔ شکل
  /**
   * تابع «selModeOf»: حالتِ انتخاب.
   * ورودی: e: { shiftKey: boolean; altKey: bool….
   * خروجی: "new" | "add" | "sub".
   */
  const selModeOf = (e: { shiftKey: boolean; altKey: boolean }): "new" | "add" | "sub" => (e.altKey ? "sub" : e.shiftKey ? "add" : "new");
  /**
   * تابع «penToSel»: قلم به انتخاب.
   * ورودی: mode: "new" | "add" | "sub".
   * خروجی: boolean.
   * اثر جانبی: تغییر state: setNotice.
   */
  const penToSel = (mode: "new" | "add" | "sub"): boolean => {
    if (!penToSelection(pen, selection, mode)) {
      setNotice({ tone: "info", text: "برای انتخاب/ماسک، مسیر دست‌کم ۳ نقطه می‌خواهد." });
      return false;
    }
    if (opts.feather >= 0.5) selection.feather(opts.feather);
    pen.clear();
    bumpPen();
    bumpSel();
    stage?.redraw();
    return true;
  };
  /**
   * تابع «penMask»: ماسکِ قلم.
   * خروجی: نتیجهٔ setNotice() یا بدون مقدار.
   * اثر جانبی: تغییر state: setNotice.
   */
  const penMask = () => {
    if (!activeId) return setNotice({ tone: "info", text: "اول یک لایه را انتخاب کنید." });
    if (!penToSel("new")) return;
    actions.maskFromSelection(activeId);
    selection.clear();
    bumpSel();
    stage?.redraw();
  };
  /**
   * تابع «penShape»: شکلِ قلم.
   * خروجی: نتیجهٔ setNotice().
   * اثر جانبی: تغییر state: setNotice، setTool، setTab.
   */
  const penShape = () => {
    const fr = stage?.frame() ?? frameSpec;
    const r = penToShape(pen, fr.Wf, fr.Hf);
    if (!r) return setNotice({ tone: "info", text: "مسیر دست‌کم ۲ نقطه می‌خواهد." });
    const l = makePathShape(r.path, r.box);
    if (!r.path.closed) {
      // مسیرِ باز پُر نمی‌شود؛ فقط خطِ دور
      l.fill = null;
      l.stroke = { color: "#ffffff", w: 0.006 };
    }
    pen.clear();
    bumpPen();
    addLayer(l, "لایهٔ شکلِ مسیر");
    setTool("move");
    setTab("layers");
  };
  /**
   * تابع «penKey»: کلیدِ قلم.
   * ورودی: key: string.
   * خروجی: boolean.
   */
  const penKey = (key: string): boolean => {
    if (!pen.active) return false;
    if (key === "Enter") pen.finish();
    else if (key === "Escape") pen.clear();
    else if (key === "Backspace" || key === "Delete") pen.removeSelected();
    else return false;
    bumpPen();
    return true;
  };

  // ───────────────────────── لایهٔ نقاشی، سطلِ رنگ، قطره‌چکان، عکس‌های لحظه‌ای (نوبت ۵)
  /**
   * تابع «paintSize»: رسمِ اندازه.
   * خروجی: شیء {w, h}.
   */
  const paintSize = () => {
    const sp = stage?.frame() ?? frameSpec;
    return { w: Math.max(2, Math.min(2048, Math.round(paints.w > 1 ? paints.w : sp.Wf))), h: Math.max(2, Math.min(2048, Math.round(paints.h > 1 ? paints.h : sp.Hf))) };
  };
  /**
   * تابع «newPaintLayer»: لایهٔ نقاشیِ جدید.
   * خروجی: { layerId: string; paintId: string }.
   */
  const newPaintLayer = (): { layerId: string; paintId: string } => {
    if (paints.w <= 1) {
      const z = paintSize();
      paints.setSize(z.w, z.h);
    }
    const pid = nid();
    paints.create(pid);
    const l = makePaintLayer(pid, "نقاشی");
    addLayer(l, "لایهٔ نقاشی");
    return { layerId: l.id, paintId: pid };
  };
  /**
   * تابع «ensurePaint»: اطمینان ازِ نقاشی.
   * خروجی: { layerId: string; paintId: string } | null.
   * اثر جانبی: تغییر state: setStatus.
   */
  const ensurePaint = (): { layerId: string; paintId: string } | null => {
    const st = stateRef.current;
    const act = st.layers.find((l) => l.id === activeIdRef.current) ?? null;
    if (isPaintLayer(act) && !effectivelyLocked(st.layers, act)) return { layerId: act.id, paintId: act.src.id };
    const r = newPaintLayer();
    setStatus("یک لایهٔ نقاشیِ تازه ساخته شد؛ همهٔ نقاشی‌ها روی آن می‌نشیند");
    return r;
  };
  /**
   * تابع «commitPaint»: ثبتِ نقاشی.
   * ورودی: layerId: string، paintId: string، label: string.
   * خروجی: بدون مقدار.
   */
  const commitPaint = (layerId: string, paintId: string, label: string) => {
    paints.touch(paintId);
    const rev = (paints.revs.get(paintId) ?? 0) + 1;
    paints.snapshot(paintId, rev);
    hist.apply(label, (s) => ({
      ...s,
      layers: s.layers.map((x) => (x.id === layerId && x.type === "image" && x.src.kind === "paint" ? ({ ...x, src: { ...x.src, rev } } as Layer) : x)),
    }));
    stage?.redraw();
  };
  /**
   * تابع «pushRecent»: افزودنِ اخیر.
   * ورودی: c: string.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setRecent.
   */
  const pushRecent = (c: string) => {
    setRecent((r) => {
      const next = [c, ...r.filter((x) => x !== c)].slice(0, 10);
      try {
        window.localStorage.setItem("nm.photo.colors", JSON.stringify(next));
      } catch {
        /* حافظهٔ مرورگر بسته است */
      }
      return next;
    });
  };
  /**
   * تابع «setColor»: تنظیمِ رنگ.
   * ورودی: c: string.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setOpts.
   */
  const setColor = (c: string) => {
    const n = normColor(c, opts.color);
    setOpts({ color: n });
    pushRecent(n);
  };
  /** تصویرِ ترکیبِ فعلی در اندازهٔ w×h (برای سطلِ رنگ و قطره‌چکان) */
  const compositeAt = async (w: number, h: number): Promise<ImageData> => {
    const { cv } = await gfCanvas();
    const t = document.createElement("canvas");
    t.width = w;
    t.height = h;
    const x = t.getContext("2d", { willReadFrequently: true })!;
    x.drawImage(cv, 0, 0, w, h);
    return x.getImageData(0, 0, w, h);
  };
  /**
   * رویدادگردان «onPickColor»: رویدادِ انتخابِ رنگ.
   * ورودی: nx: number، ny: number.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setColor، setStatus، setNotice؛ کار با canvas.
   */
  const onPickColor = async (nx: number, ny: number) => {
    try {
      const { cv, w, h } = await gfCanvas();
      const d = cv.getContext("2d", { willReadFrequently: true })!.getImageData(0, 0, w, h).data;
      const c = sampleHex(d, w, h, nx, ny, 1);
      setColor(c);
      setStatus(`رنگ برداشته شد: ${c}`);
    } catch (e) {
      setNotice({ tone: "bad", text: e instanceof Error ? e.message : "رنگ برداشته نشد." });
    }
  };
  /**
   * رویدادگردان «onBucket»: رویدادِ bucket.
   * ورودی: nx: number، ny: number.
   * خروجی: Promise ⇐ نتیجهٔ setNotice() یا بدون مقدار.
   * اثر جانبی: تغییر state: setBusyOp، setNotice؛ کار با canvas.
   */
  const onBucket = async (nx: number, ny: number) => {
    const pl = ensurePaint();
    if (!pl) return;
    const ent = paints.get(pl.paintId);
    if (!ent) return;
    const w = ent.canvas.width;
    const h = ent.canvas.height;
    setBusyOp("پر کردن…");
    try {
      const ref = opts.bucketAll ? await compositeAt(w, h) : ent.canvas.getContext("2d", { willReadFrequently: true })!.getImageData(0, 0, w, h);
      const r = floodMask(ref, nx * (w - 1), ny * (h - 1), opts.bucketTol, opts.bucketContig);
      if (!r.count) return setNotice({ tone: "info", text: "چیزی برای پر کردن پیدا نشد؛ «شباهت» را بیشتر کنید." });
      if (selection.active && selection.canvas) {
        const sm = selectionMask(selection.canvas, w, h);
        for (let i = 0; i < r.mask.length; i++) if (!sm[i]) r.mask[i] = 0;
      }
      fillMask(ent.canvas, r.mask, opts.color, opts.flow, 1);
      commitPaint(pl.layerId, pl.paintId, "سطلِ رنگ");
    } catch (e) {
      setNotice({ tone: "bad", text: e instanceof Error ? e.message : "پر نشد." });
    } finally {
      setBusyOp("");
    }
  };
  /**
   * تابع «fillPaintLayer»: لایهٔ نقاشیِ پُرکردن.
   * خروجی: نتیجهٔ setNotice() یا بدون مقدار.
   * اثر جانبی: تغییر state: setNotice.
   */
  const fillPaintLayer = () => {
    const act = stateRef.current.layers.find((l) => l.id === activeIdRef.current) ?? null;
    if (!isPaintLayer(act)) return setNotice({ tone: "info", text: "اول یک لایهٔ نقاشی را انتخاب کنید (منوی لایه ‹ لایهٔ نقاشیِ تازه)." });
    const ent = paints.get(act.src.id);
    if (!ent) return;
    if (selection.active && selection.canvas) fillMask(ent.canvas, selectionMask(selection.canvas, ent.canvas.width, ent.canvas.height), opts.color, opts.flow, 0);
    else fillAll(ent.canvas, opts.color, opts.flow);
    commitPaint(act.id, act.src.id, "پرکردنِ لایه با رنگ");
  };
  /**
   * تابع «clearPaintLayer»: پاک‌سازیِ لایهٔ نقاشی.
   * خروجی: نتیجهٔ setNotice() یا بدون مقدار.
   * اثر جانبی: تغییر state: setNotice؛ کار با canvas.
   */
  const clearPaintLayer = () => {
    const act = stateRef.current.layers.find((l) => l.id === activeIdRef.current) ?? null;
    if (!isPaintLayer(act)) return setNotice({ tone: "info", text: "اول یک لایهٔ نقاشی را انتخاب کنید." });
    const ent = paints.get(act.src.id);
    if (!ent) return;
    const x = ent.canvas.getContext("2d", { willReadFrequently: true })!;
    if (selection.active && selection.canvas) {
      const sm = selectionMask(selection.canvas, ent.canvas.width, ent.canvas.height);
      const d = x.getImageData(0, 0, ent.canvas.width, ent.canvas.height);
      for (let i = 0; i < sm.length; i++) if (sm[i]) d.data[i * 4 + 3] = 0;
      x.putImageData(d, 0, 0);
    } else x.clearRect(0, 0, ent.canvas.width, ent.canvas.height);
    commitPaint(act.id, act.src.id, "پاک‌کردنِ لایهٔ نقاشی");
  };

  /** ترکیبِ یک حالت (ProState) روی قابِ فعلی ⇒ بومِ ۲بعدی؛ برای عکسِ لحظه‌ای و منبعِ قلمِ تاریخچه */
  const renderStateCanvas = async (st: ProState): Promise<HTMLCanvasElement | null> => {
    const api = stageRef.current;
    if (!api) return null;
    // لایه‌های نقاشیِ آن حالت با پیکسل‌های همان نسخه (rev) رندر می‌شوند، نه پیکسل‌های امروز؛ وگرنه «برگشت به ظاهرِ پیشین» نقاشیِ تازه را هم برمی‌گرداند
    const pm = new Map<string, { canvas: HTMLCanvasElement; ver: number }>();
    for (const [id, e] of paints.map) pm.set(id, e);
    for (const l of st.layers) {
      if (l.type !== "image" || l.src.kind !== "paint") continue;
      const at = paints.canvasAt(l.src.id, l.src.rev);
      if (at) pm.set(l.src.id, { canvas: at, ver: -(++histTmpVer.current) });
    }
    api.engine.render(st, { masks: masks.map, paints: pm });
    const full = api.readFull();
    api.redraw();
    if (!full) return null;
    const cv = document.createElement("canvas");
    cv.width = full.w;
    cv.height = full.h;
    cv.getContext("2d")!.putImageData(new ImageData(new Uint8ClampedArray(full.data), full.w, full.h), 0, 0);
    return cv;
  };
  /**
   * تابع «takeSnapshot»: برداشتنِ عکس لحظه‌ای.
   * ورودی: name?: string.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setSnaps، setSnapName، setStatus؛ دسترسی به DOM؛ کار با canvas.
   */
  const takeSnapshot = async (name?: string) => {
    const st = JSON.parse(JSON.stringify(stateRef.current)) as ProState;
    let thumb = "";
    try {
      const cv = await renderStateCanvas(st);
      if (cv) {
        const k = 96 / Math.max(cv.width, cv.height);
        const o = document.createElement("canvas");
        o.width = Math.max(1, Math.round(cv.width * k));
        o.height = Math.max(1, Math.round(cv.height * k));
        o.getContext("2d")!.drawImage(cv, 0, 0, o.width, o.height);
        thumb = o.toDataURL("image/jpeg", 0.7);
      }
    } catch {
      /* بندانگشتی اختیاری است */
    }
    const n = (name ?? snapName).trim() || `عکسِ لحظه‌ای ${fa(snaps.length + 1)}`;
    setSnaps((s) => [...s, { id: nid(), name: n.slice(0, 40), state: st, thumb }].slice(-12));
    setSnapName("");
    setStatus(`«${n}» گرفته شد؛ از زبانهٔ تاریخچه به آن برمی‌گردید`);
  };
  /**
   * تابع «restoreSnapshot»: بازیابیِ عکس لحظه‌ای.
   * ورودی: id: string.
   * خروجی: بدون مقدار.
   */
  const restoreSnapshot = (id: string) => {
    const s = snaps.find((x) => x.id === id);
    if (!s) return;
    hist.apply(`بازگشت به «${s.name}»`, () => JSON.parse(JSON.stringify(s.state)) as ProState);
  };
  // نمونهٔ ابزارهای محو / تیز / لکه‌کش: ترکیبِ فعلیِ همهٔ لایه‌ها (با فیلترِ محو یا تیز)؛ بعد از هر ضربه تازه می‌شود
  useEffect(() => {
    if (!isSampleTool(tool)) return;
    if (!stage || !projectReady) return;
    const key = `${tool}:${opts.spongeUp ? "u" : "d"}:${hist.index}:${hist.entries.length}:${stage.frame()?.key ?? ""}`;
    if (sampleVer === key && sampleCanvas.current) return;
    let live = true;
    void renderStateCanvas(JSON.parse(JSON.stringify(stateRef.current)) as ProState).then((cv) => {
      if (!live || !cv) return;
      sampleCanvas.current = tool === "smudge" ? cv : filterSample(cv, tool as "blur", opts.spongeUp);
      setSampleVer(key);
    });
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tool, opts.spongeUp, hist.index, hist.entries.length, stage, projectReady]);

  // قلم‌موهای ذخیره‌شدهٔ فروشگاه (Preset با kind="brush")
  useEffect(() => {
    let live = true;
    proApi.presets(storeId).then((l) => live && setBrushes(l.filter((p) => p.kind === "brush"))).catch(() => live && setBrushes([]));
    return () => {
      live = false;
    };
  }, [storeId]);
  /**
   * تابع «brushData»: brush داده.
   * خروجی: شیء {kind, size, hardness, flow, spacing, scatter, tip}.
   */
  const brushData = () => ({
    kind: opts.brushKind, size: opts.size, hardness: opts.hardness, flow: opts.flow, spacing: opts.brushSpacing, scatter: opts.brushScatter,
    tip: tipRef.current ? tipRef.current.toDataURL("image/png") : null,
  });
  /**
   * تابع «applyBrush»: اعمالِ brush.
   * ورودی: p: Preset.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setOpts، setTipVer، setTool، setStatus؛ دسترسی به DOM؛ کار با canvas.
   */
  const applyBrush = (p: Preset) => {
    const d = (p.data ?? {}) as { kind?: ToolOpts["brushKind"]; size?: number; hardness?: number; flow?: number; spacing?: number; scatter?: number; tip?: string | null };
    setOpts({ brushKind: d.kind ?? "soft", size: d.size ?? opts.size, hardness: d.hardness ?? opts.hardness, flow: d.flow ?? 1, brushSpacing: d.spacing ?? 0.14, brushScatter: d.scatter ?? 0, brushPreset: String(p.id) });
    if (d.tip) {
      const img = new Image();
      img.onload = () => {
        const c = document.createElement("canvas");
        c.width = img.naturalWidth || 96;
        c.height = img.naturalHeight || 96;
        c.getContext("2d")!.drawImage(img, 0, 0);
        tipRef.current = c;
        setTipVer((v) => v + 1);
      };
      img.src = d.tip;
    } else {
      tipRef.current = null;
      setTipVer((v) => v + 1);
    }
    setTool("paint");
    setStatus(`قلمِ «${p.name}» انتخاب شد`);
  };
  /**
   * تابع «saveBrush»: ذخیرهٔ brush.
   * ورودی: name: string.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setBrushes، setOpts، setBrushName، setStatus و 1 مورد دیگر.
   */
  const saveBrush = async (name: string) => {
    const nm = name.trim();
    if (!nm) return;
    try {
      const p = await proApi.createPreset(storeId, nm, brushData() as unknown as Record<string, unknown>, "brush");
      setBrushes((l) => [...(l ?? []), p]);
      setOpts({ brushPreset: String(p.id) });
      setBrushName(null);
      setStatus(`قلمِ «${nm}» ذخیره شد`);
    } catch (e) {
      setNotice({ tone: "bad", text: e instanceof Error ? e.message : "قلم ذخیره نشد." });
    }
  };
  /**
   * تابع «removeBrush»: حذفِ brush.
   * ورودی: p: Preset.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setBrushes، setOpts، setNotice.
   */
  const removeBrush = async (p: Preset) => {
    try {
      await proApi.removePreset(storeId, p.id);
      setBrushes((l) => (l ?? []).filter((x) => x.id !== p.id));
      if (opts.brushPreset === String(p.id)) setOpts({ brushPreset: "" });
    } catch (e) {
      setNotice({ tone: "bad", text: e instanceof Error ? e.message : "حذف نشد." });
    }
  };
  /**
   * تابع «brushFromImage»: brush تصویرِ from.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setOpts، setTipVer، setTool، setStatus و 1 مورد دیگر؛ دسترسی به DOM؛ ساخت
   * blob URL.
   */
  const brushFromImage = () => {
    const inp = document.createElement("input");
    inp.type = "file";
    inp.accept = "image/*";
    inp.onchange = () => {
      const f = inp.files?.[0];
      if (!f) return;
      const url = URL.createObjectURL(f);
      const img = new Image();
      img.onload = () => {
        tipRef.current = tipFromImage(img);
        URL.revokeObjectURL(url);
        setOpts({ brushPreset: "", brushKind: "soft", brushSpacing: 0.4 });
        setTipVer((v) => v + 1);
        setTool("paint");
        setStatus("نوکِ قلم از روی تصویر ساخته شد؛ با «ذخیرهٔ قلم» نگهش دارید");
      };
      img.onerror = () => {
        URL.revokeObjectURL(url);
        setNotice({ tone: "bad", text: "این تصویر خوانده نشد." });
      };
      img.src = url;
    };
    inp.click();
  };
  /**
   * تابع «clearTip»: پاک‌سازیِ نکته.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setTipVer، setOpts.
   */
  const clearTip = () => {
    tipRef.current = null;
    setTipVer((v) => v + 1);
    setOpts({ brushPreset: "" });
  };
  /** لایهٔ نقاشیِ فعال (یا فقط ناحیهٔ انتخاب) را با شیبِ چندتوقفی پر می‌کند (دورِ ۸) */
  const fillGradient = () => {
    const act = stateRef.current.layers.find((l) => l.id === activeIdRef.current) ?? null;
    if (!isPaintLayer(act) || effectivelyLocked(stateRef.current.layers, act)) return setNotice({ tone: "info", text: "اول یک لایهٔ نقاشی (قفل‌نشده) را انتخاب کنید." });
    const ent = paints.get(act.src.id);
    if (!ent) return;
    const cw = ent.canvas.width;
    const ch = ent.canvas.height;
    const tmp = document.createElement("canvas");
    tmp.width = cw;
    tmp.height = ch;
    const tx = tmp.getContext("2d")!;
    tx.fillStyle = canvasGradient(tx, cw, ch, gradStops, gradKind, gradAngle, false);
    tx.fillRect(0, 0, cw, ch);
    if (selection.active && selection.canvas) {
      const sm = selectionMask(selection.canvas, cw, ch);
      const d = tx.getImageData(0, 0, cw, ch);
      for (let i = 0; i < sm.length; i++) if (!sm[i]) d.data[i * 4 + 3] = 0;
      tx.putImageData(d, 0, 0);
    }
    ent.canvas.getContext("2d", { willReadFrequently: true })!.drawImage(tmp, 0, 0);
    commitPaint(act.id, act.src.id, "پرکردن با شیب");
    setGradOpen(false);
  };

  // منبعِ قلمِ تاریخچه: عکسِ لحظه‌ای انتخاب‌شده (یا اولِ کار) ⇒ بومِ ترکیب
  useEffect(() => {
    if (tool !== "history") return;
    const st = opts.histSrc ? snaps.find((x) => x.id === opts.histSrc)?.state : startState.current;
    if (!st || !stage) return;
    const key = `${opts.histSrc || "start"}:${stage.frame()?.key ?? ""}`;
    if (histReady === key && histCanvas.current) return;
    let live = true;
    void renderStateCanvas(JSON.parse(JSON.stringify(st)) as ProState).then((cv) => {
      if (live && cv) {
        histCanvas.current = cv;
        setHistReady(key);
        setStatus("منبعِ قلمِ تاریخچه آماده است");
      }
    });
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tool, opts.histSrc, snaps, stage, projectReady]);

  // ───────────────────────── پرکردنِ هوشمند: ترکیبِ فعلی + انتخاب ⇒ سرور ⇒ لایهٔ تصویریِ تازه
  /**
   * تابع «gfCanvas»: gf بوم.
   * خروجی: Promise ⇐ Promise<{ cv: HTMLCanvasElement; w: number; h: nu….
   * اثر جانبی: زمان‌بندی (requestAnimationFrame)؛ زمان‌بندی (setTimeout)؛ دسترسی به DOM؛ کار با
   * canvas؛ خطا پرتاب می‌کند (throw).
   */
  const gfCanvas = async (): Promise<{ cv: HTMLCanvasElement; w: number; h: number }> => {
    stage?.redraw();
    // دو فریمِ رسم؛ اگر مرورگر فریم نداد (تبِ پس‌زمینه / بارِ سنگین) بعد از ۵۰۰ میلی‌ثانیه همان‌طور ادامه می‌دهیم تا فیلتر و پرکردنِ هوشمند گیر نکنند
    await Promise.race([new Promise<void>((r) => requestAnimationFrame(() => requestAnimationFrame(() => r()))), new Promise<void>((r) => window.setTimeout(r, 500))]);
    const full = stage?.readFull();
    if (!full) throw new Error("بوم هنوز آماده نیست.");
    const cv = document.createElement("canvas");
    cv.width = full.w;
    cv.height = full.h;
    cv.getContext("2d")!.putImageData(new ImageData(new Uint8ClampedArray(full.data), full.w, full.h), 0, 0);
    return { cv, w: full.w, h: full.h };
  };
  /**
   * تابع «gfSized»: gf sized.
   * ورودی: src: HTMLCanvasElement، bg: string | null.
   * خروجی: مقدارِ out.
   * اثر جانبی: دسترسی به DOM؛ کار با canvas.
   */
  const gfSized = (src: HTMLCanvasElement, bg: string | null) => {
    const k = Math.min(1, 2048 / Math.max(src.width, src.height));
    const out = document.createElement("canvas");
    out.width = Math.max(1, Math.round(src.width * k));
    out.height = Math.max(1, Math.round(src.height * k));
    const x = out.getContext("2d")!;
    if (bg) {
      x.fillStyle = bg;
      x.fillRect(0, 0, out.width, out.height);
    }
    x.imageSmoothingQuality = "high";
    x.drawImage(src, 0, 0, out.width, out.height);
    return out;
  };
  /**
   * تابع «toPng»: png to.
   * ورودی: cv: HTMLCanvasElement.
   * خروجی: نمونهٔ Promise.
   */
  const toPng = (cv: HTMLCanvasElement) => new Promise<Blob>((res, rej) => cv.toBlob((b) => (b ? res(b) : rej(new Error("ساختِ تصویر شکست خورد."))), "image/png"));
  /**
   * تابع «gfGetImage»: gf تصویرِ دریافت.
   * خروجی: Promise ⇐ Promise<Blob>.
   */
  const gfGetImage = async (): Promise<Blob> => {
    const { cv } = await gfCanvas();
    return toPng(gfSized(cv, "#ffffff")); // بومِ شفاف (حاشیهٔ «جا دادن») روی سفید می‌نشیند؛ نشانِ انتخاب در این تصویر نیست
  };
  /**
   * تابع «gfGetMask»: gf ماسکِ دریافت.
   * خروجی: Promise ⇐ Promise<Blob | null>.
   * اثر جانبی: کار با canvas.
   */
  const gfGetMask = async (): Promise<Blob | null> => {
    if (!selection.active || !selection.canvas) return null;
    const cv = gfSized(selection.canvas, "#000000");
    const d = cv.getContext("2d")!.getImageData(0, 0, cv.width, cv.height).data;
    let any = false;
    for (let i = 0; i < d.length; i += 4) if (d[i] > 127) { any = true; break; }
    return any ? toPng(cv) : null;
  };
  /**
   * تابع «gfDone»: gf done.
   * ورودی: res: GenFillResult.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setExtraAssets.
   */
  const gfDone = (res: GenFillResult) => {
    setExtraAssets((e) => (e.some((a) => a.id === res.asset.id) ? e : [...e, res.asset]));
    const l = makeImage({ kind: "asset", asset: res.asset.id }, "پرکردن هوشمند");
    l.cx = res.layer.cx;
    l.cy = res.layer.cy;
    l.w = res.layer.w;
    addLayer(l, "پرکردنِ هوشمند");
    selection.clear();
    bumpSel();
    stage?.redraw();
  };
  /**
   * تابع «gfJob»: gf کار.
   * ورودی: job: string | null.
   * خروجی: بدون مقدار.
   */
  const gfJob = (job: string | null) => {
    try {
      if (job) window.localStorage.setItem(gfKey, job);
      else window.localStorage.removeItem(gfKey);
    } catch {
      /* حافظهٔ مرورگر در دسترس نیست؛ فقط ادامه پس از بازکردنِ دوبارهٔ صفحه کار نمی‌کند */
    }
  };
  /**
   * تابع «openGenFill»: بازکردنِ پُرکردنِ تولید.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setGfOpen، setPanelOpen.
   */
  const openGenFill = () => {
    setGfOpen(true);
    setPanelOpen(true);
  };

  /**
   * رویدادگردان «onWb»: رویدادِ تعادل سفیدی.
   * ورودی: nx: number، ny: number.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setStatus، setTool.
   */
  const onWb = (nx: number, ny: number) => {
    const c = stage?.engine.sampleBase(nx, ny, 3);
    if (!c) return;
    const { temperature, tint } = neutralizeToTempTint(c[0], c[1], c[2]);
    /**
     * تابع «cl»: cl.
     * ورودی: v: number.
     * خروجی: نتیجهٔ Math.max().
     */
    const cl = (v: number) => Math.max(-100, Math.min(100, Math.round(v)));
    hist.apply("تعادلِ سفیدی", (s) => ({ ...s, adjust: { ...s.adjust, temperature: cl(temperature), tint: cl(tint) } }));
    setStatus(`تعادلِ سفیدی: دما ${fa(cl(temperature))}، ته‌رنگ ${fa(cl(tint))}`);
    setTool("move");
  };

  // ───────────────────────── فیلترهای کیت
  /**
   * تابع «applyKitPreset»: اعمالِ پیش‌تنظیمِ کیت.
   * ورودی: key: string.
   * خروجی: بدون مقدار.
   */
  const applyKitPreset = (key: string) => {
    const pr = kit.presets.find((p) => p.key === key);
    if (!pr?.recipe) return;
    hist.apply(`فیلتر: ${pr.title}`, (s) => {
      const next: ProState = { ...s, adjust: { ...(pr.recipe!.adjust ?? {}) }, curve: (pr.recipe!.curve ?? {}) as never };
      const bg = pr.recipe!.background;
      if (bg?.remove && tools.kit_background) next.tools = { ...s.tools, kit_background: { ...defaultsOf(tools.kit_background), bg: bg.color === "transparent" ? "transparent" : "white", shadow: bg.shadow ?? 0 } };
      if (pr.recipe!.output?.square) {
        const pad = Math.max(0, Math.min(40, Math.round((pr.recipe!.output.padding ?? 0.06) * 100)));
        next.tools = { ...(next.tools ?? s.tools), crop_format: { ...STORE_FRAME, padding: pad } };
      }
      return next;
    });
  };
  /**
   * تابعِ پایدار (useCallback) «makeThumb»: ساختنِ بندانگشتی.
   * ورودی: recipe: { adjust: Record<string, number>;…، size: number.
   * خروجی: نتیجهٔ stage?.thumbnail() یا null.
   * وابسته به: [stage].
   */
  const makeThumb = useCallback(
    (recipe: { adjust: Record<string, number>; curve: Record<string, [number, number][]> }, size: number) => stage?.thumbnail(recipe.adjust, recipe.curve, size) ?? null,
    [stage],
  );
  useEffect(() => {
    if (stage) setThumbVersion((v) => v + 1);
  }, [stage, asset.id]);

  /**
   * تابع «quickAuto»: خودکارِ سریع.
   * خروجی: بدون مقدار.
   */
  const quickAuto = () => {
    const eng = stage?.engine;
    if (!eng?.baseCpu) return;
    const d = eng.baseCpu;
    const hist8 = new Uint32Array(256);
    let n = 0;
    for (let i = 0; i < d.data.length; i += 16) {
      hist8[Math.round(0.299 * d.data[i] + 0.587 * d.data[i + 1] + 0.114 * d.data[i + 2])]++;
      n++;
    }
    /**
     * تابع «pct»: درصد.
     * ورودی: p: number.
     * خروجی: مقدارِ i یا number.
     */
    const pct = (p: number) => {
      let acc = 0;
      for (let i = 0; i < 256; i++) {
        acc += hist8[i];
        if (acc >= n * p) return i;
      }
      return 255;
    };
    const lo = pct(0.005);
    const hi = pct(0.995);
    const med = pct(0.5);
    const out: Adjust = {};
    /**
     * تابع «clampN»: محدودسازیِ n.
     * ورودی: v: number، a: number، b: number.
     * خروجی: نتیجهٔ Math.max().
     */
    const clampN = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v));
    const ev = clampN(Math.log2((0.46 * 255) / Math.max(20, med)) * 0.6, -1.5, 1.5);
    if (Math.abs(ev) > 0.08) out.exposure = Math.round(ev * 100) / 100;
    if (hi < 235) out.whites = clampN(Math.round((235 - hi) * 0.5), 0, 60);
    if (lo > 20) out.blacks = -clampN(Math.round((lo - 20) * 0.6), 0, 50);
    if (hi - lo < 170) out.contrast = clampN(Math.round((170 - (hi - lo)) * 0.35), 0, 40);
    hist.apply("خودکار (مرورگر)", (s) => ({ ...s, adjust: { ...s.adjust, ...out } }));
  };

  // ───────────────────────── ساخت
  /**
   * تابع «build»: ساختن.
   * ورودی: quick: boolean.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setBuildMsg، setTab.
   */
  async function build(quick: boolean) {
    setBuildMsg(null);
    try {
      await saveProject();
      // «سوژه (خودکار)»: پنجرهٔ برش را مرورگر حساب می‌کند و همان به خروجی می‌رود (پیش‌نمایش = خروجی)
      const window = stageRef.current?.smartWindow(stateRef.current) ?? null;
      const ops: Operation[] = buildProOperations(stateRef.current, { quick, projectId: projRef.current?.id, window });
      await props.onBuild(ops, "manual");
      setBuildMsg(quick ? "ساختِ سریع (سرورِ سایت) شروع شد." : "ساخت شروع شد.");
      setTab("export");
    } catch (err) {
      setBuildMsg(err instanceof Error ? err.message : "ساخت شروع نشد.");
    }
  }
  const nodeOps = buildProOperations(state, { quick: false }).filter((o) => o.tool.startsWith("kit_"));

  // ───────────────────────── کلیدهای میان‌بر
  const actionsRef = useRef(actions);
  actionsRef.current = actions;
  const hostRef = useRef<Host | null>(null);
  useEffect(() => {
    /**
     * رویدادگردان «onKey»: رویدادِ کلید.
     * ورودی: e: KeyboardEvent.
     * خروجی: نتیجهٔ setHelp() یا نتیجهٔ setCompare() یا نتیجهٔ setZoomCmd() یا بدون مقدار.
     * اثر جانبی: تغییر state: setTool، setHelp، setCompare، setZoomCmd و 1 مورد دیگر.
     */
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if (t instanceof HTMLInputElement && t.type !== "range" && t.type !== "checkbox") return;
      if (t instanceof HTMLTextAreaElement || t instanceof HTMLSelectElement || t.isContentEditable) return;
      const ctrl = e.ctrlKey || e.metaKey;
      const k = e.key.toLowerCase();
      const act = stateRef.current.layers.find((l) => l.id === activeIdRef.current) ?? null;
      if (ctrl) {
        if (k === "z") { e.preventDefault(); if (e.shiftKey) hist.redo(); else hist.undo(); return; }
        if (k === "y") { e.preventDefault(); hist.redo(); return; }
        if (k === "j" && act) { e.preventDefault(); actionsRef.current.duplicate(act.id); return; }
        if (k === "t") { e.preventDefault(); setTool("move"); return; }
        if (k === "d" && e.shiftKey) { e.preventDefault(); hostRef.current?.selReselect(); return; }
        if (k === "d") { e.preventDefault(); selClear(); return; }
        if (k === "a") { e.preventDefault(); selAll(); return; }
        if (k === "e" && e.shiftKey) { e.preventDefault(); hostRef.current?.mergeVisible(); return; }
        if (k === "e" && act) { e.preventDefault(); void actionsRef.current.mergeDown(act.id); return; }
        if (k === "g" && act) {
          e.preventDefault();
          if (e.shiftKey) { if (act.type === "group") actionsRef.current.ungroup(act.id); } else if (act.type !== "base") actionsRef.current.group(act.id);
          return;
        }
        if (k === "i" && e.shiftKey) { e.preventDefault(); selInvert(); return; }
        return;
      }
      // قلم (Pen): Enter = پایانِ مسیر، Esc = لغو، Backspace/Delete = حذفِ آخرین نقطه (پیش از «حذفِ لایه» ِ پایین)
      if ((toolRef.current === "pen" || toolRef.current === "freepen") && penRef.current(e.key)) { e.preventDefault(); return; }
      if (t11.current!.key(e.key)) { e.preventDefault(); return; }
      // برش: Enter = اعمال
      if (toolRef.current === "crop" && e.key === "Enter") { e.preventDefault(); applyCropRef.current(); return; }
      if (e.key === "?" || e.key === "؟") { e.preventDefault(); return setHelp((h) => !h); }
      if (e.key === "\\") return setCompare((c) => (c === "before" ? "off" : "before"));
      if (e.key === "0") return setZoomCmd({ id: Date.now(), kind: "fit" });
      if (e.key === "1") return setZoomCmd({ id: Date.now(), kind: "100" });
      if (e.key === "+" || e.key === "=") return setZoomCmd({ id: Date.now(), kind: "in" });
      if (e.key === "-") return setZoomCmd({ id: Date.now(), kind: "out" });
      if (e.key === "[") return e.shiftKey ? setOpts({ hardness: Math.max(0, optsRef.current.hardness - 0.1) }) : setOpts({ size: Math.max(0.002, optsRef.current.size * 0.85) });
      if (e.key === "]") return e.shiftKey ? setOpts({ hardness: Math.min(1, optsRef.current.hardness + 0.1) }) : setOpts({ size: Math.min(0.25, optsRef.current.size * 1.18) });
      if (k === "x") return setOpts({ erase: !optsRef.current.erase });
      if (e.altKey && e.key === "Backspace") {
        e.preventDefault();
        hostRef.current?.fillPaint();
        return;
      }
      if (e.key === "Delete" || e.key === "Backspace") {
        if (act && act.type !== "base" && !effectivelyLocked(stateRef.current.layers, act)) { e.preventDefault(); actionsRef.current.remove(act.id); }
        return;
      }
      if (e.key.startsWith("Arrow") && act && act.type === "group" && !effectivelyLocked(stateRef.current.layers, act)) {
        // گروه: همهٔ نوادگان با هم جابه‌جا می‌شوند
        e.preventDefault();
        const step = e.shiftKey ? 0.01 : 0.001;
        const dx = e.key === "ArrowLeft" ? -step : e.key === "ArrowRight" ? step : 0;
        const dy = e.key === "ArrowUp" ? -step : e.key === "ArrowDown" ? step : 0;
        const ids = new Set(descendantIds(stateRef.current.layers, act.id));
        hist.apply("جابه‌جاییِ گروه", (s) => ({ ...s, layers: s.layers.map((l) => (ids.has(l.id) && "cx" in l ? ({ ...l, cx: +(l.cx + dx).toFixed(5), cy: +(l.cy + dy).toFixed(5) } as Layer) : l)) }));
        return;
      }
      if (e.key.startsWith("Arrow") && act && "cx" in act && !effectivelyLocked(stateRef.current.layers, act)) {
        e.preventDefault();
        const step = e.shiftKey ? 0.01 : 0.001;
        const dx = e.key === "ArrowLeft" ? -step : e.key === "ArrowRight" ? step : 0;
        const dy = e.key === "ArrowUp" ? -step : e.key === "ArrowDown" ? step : 0;
        hist.apply("جابه‌جایی", (s) => ({ ...s, layers: s.layers.map((l) => (l.id === act.id && "cx" in l ? ({ ...l, cx: +(l.cx + dx).toFixed(5), cy: +(l.cy + dy).toFixed(5) } as Layer) : l)) }));
        return;
      }
      const hit = TOOLS.find((x) => x.key.toLowerCase() === k);
      if (hit) setTool(hit.id);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hist.undo, hist.redo, stage]);
  useEffect(() => {
    /**
     * رویدادگردان «onK»: رویدادِ k.
     * ورودی: e: KeyboardEvent.
     * خروجی: بدون مقدار.
     * اثر جانبی: تغییر state: setPalOpen.
     */
    const onK = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey && e.key.toLowerCase() === "k") {
        e.preventDefault();
        e.stopPropagation();
        setPalOpen(true);
      }
    };
    window.addEventListener("keydown", onK, true);
    return () => window.removeEventListener("keydown", onK, true);
  }, []);
  const activeIdRef = useRef(activeId);
  activeIdRef.current = activeId;
  const toolRef = useRef(tool);
  toolRef.current = tool;
  const penRef = useRef(penKey);
  penRef.current = penKey;
  const applyCropRef = useRef(applyCrop);
  applyCropRef.current = applyCrop;
  const cancelCropRef = useRef(cancelCrop);
  cancelCropRef.current = cancelCrop;
  // دورِ ۱۱: عوض‌شدنِ ابزار کارِ نیمه‌تمام (کمند، پیش‌نمایش) را پاک می‌کند
  useEffect(() => {
    t11.current!.reset();
  }, [tool]);
  // «تبدیلِ دوباره»: هر گامِ تازه‌ای که فقط جا/اندازه/چرخش را عوض کرده به خاطر سپرده می‌شود
  useEffect(() => {
    const e = hist.entries[hist.index];
    if (!e || seenEntries.current.has(e)) return;
    seenEntries.current.add(e);
    if (hist.index === 0 || hist.index !== hist.entries.length - 1) return;
    const t = xformFromStates(hist.entries[hist.index - 1].state, e.state, activeIdRef.current);
    if (t) lastXform.current = t;
  }, [hist.entries, hist.index]);
  // ورود به ابزارِ برش ⇒ عکسِ لحظه‌ای برای «انصراف»
  useEffect(() => {
    if (tool === "crop") {
      const s = stateRef.current;
      cropSnap.current = { crop: s.crop, turn: s.turn, straighten: s.straighten, flipH: s.flipH, flipV: s.flipV, frame: s.tools.crop_format ?? null };
      setAutoMsg("");
    }
  }, [tool]);
  const optsRef = useRef(opts);
  optsRef.current = opts;

  // قلم: Esc مسیرِ در حالِ ساخت را لغو می‌کند و نباید تمام‌صفحه را هم ببندد. قابِ تمام‌صفحه (components/Workspace.tsx، مشترک با ویرایشگرِ
  // ویدئو) به defaultPrevented نگاه نمی‌کند ⇒ اینجا در فازِ capture می‌گیریم و انتشار را قطع می‌کنیم. بی مسیرِ در حالِ ساخت
  // هیچ کاری نمی‌کنیم و Esc مثلِ قبل تمام‌صفحه را می‌بندد.
  useEffect(() => {
    /**
     * رویدادگردان «onEsc»: رویدادِ esc.
     * ورودی: e: KeyboardEvent.
     * خروجی: بدون مقدار.
     */
    const onEsc = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      if (toolRef.current !== "pen" && toolRef.current !== "freepen" && toolRef.current !== "crop" && !t11.current!.drawing) return;
      const t = e.target as HTMLElement | null;
      if (t instanceof HTMLInputElement && t.type !== "range" && t.type !== "checkbox" && t.type !== "number") return;
      if (t instanceof HTMLTextAreaElement || t instanceof HTMLSelectElement || t?.isContentEditable) return;
      if (toolRef.current === "crop") {
        // برش: Esc = انصراف (تمام‌صفحه را هم نباید ببندد)
        e.preventDefault();
        e.stopImmediatePropagation();
        cancelCropRef.current();
        return;
      }
      if (!t11.current!.key("Escape") && !penRef.current("Escape")) return; // مسیری در جریان نیست
      e.preventDefault();
      e.stopImmediatePropagation();
    };
    window.addEventListener("keydown", onEsc, true);
    return () => window.removeEventListener("keydown", onEsc, true);
  }, []);

  const modified =
    Object.keys(state.adjust).length + (state.curve.rgb || state.curve.red || state.curve.green || state.curve.blue ? 1 : 0) + state.spots.length +
    Object.keys(state.tools).length + state.layers.filter((l) => l.type !== "base").length + (state.kitAuto ? 1 : 0);

  const info = TOOLS.find((x) => x.id === tool)!;

  // ───────────────────────── نوارِ گزینه‌های ابزار
  const sizeRange = (label: string, value: number, min: number, max: number, set: (v: number) => void) => (
    <label className="ws-muted" style={{ display: "inline-flex", gap: 6, alignItems: "center" }}>
      {label}
      <input type="range" min={min} max={max} value={value} onChange={(e) => set(Number(e.target.value))} aria-label={label} />
      <b>{fa(value)}</b>
    </label>
  );
  const redeyeLayer = activeLayer?.type === "redeye" && !activeLayer.locked ? activeLayer : null;
  const sizeSlider = (
    <>
      <label className="pro-opt">
        <span>اندازه</span>
        <input type="range" min={0.003} max={0.2} step={0.001} value={opts.size} onChange={(e) => setOpts({ size: Number(e.target.value) })} aria-label="اندازهٔ قلم" data-testid="brush-size" />
        <b dir="ltr">{fa(Math.round(opts.size * 1000) / 10)}%</b>
      </label>
      <label className="pro-opt">
        <span>سختی</span>
        <input type="range" min={0} max={1} step={0.05} value={opts.hardness} onChange={(e) => setOpts({ hardness: Number(e.target.value) })} aria-label="سختیِ قلم" data-testid="brush-hardness" />
        <b dir="ltr">{fa(Math.round(opts.hardness * 100))}</b>
      </label>
      <label className="pro-opt">
        <span>{tool === "brush" ? "شدت" : "پیدایی"}</span>
        <input type="range" min={0.05} max={1} step={0.05} value={opts.flow} onChange={(e) => setOpts({ flow: Number(e.target.value) })} aria-label="شدتِ قلم" data-testid="brush-flow" />
        <b dir="ltr">{fa(Math.round(opts.flow * 100))}</b>
      </label>
    </>
  );
  const optionsBar = (
    <div className="pro-opts" data-testid="tool-options-bar">
      <span className="pro-opt-title">{info.title}</span>
      {tool === "brush" && (
        <>
          {sizeSlider}
          <button type="button" className={`ws-btn ${opts.erase ? "is-on" : ""}`} onClick={() => setOpts({ erase: !opts.erase })} title="X" data-testid="brush-erase">
            {opts.erase ? "پاک‌کن (سیاه)" : "رنگ‌کن (سفید)"}
          </button>
          <button type="button" className="ws-btn" onClick={localBrush} data-testid="local-brush">+ قلمِ تنظیمِ موضعی</button>
        </>
      )}
      {(tool === "clone" || tool === "heal") && (
        <>
          {sizeSlider}
          <span className="ws-muted">Alt + کلیک = منبع</span>
        </>
      )}
      {(tool === "paint" || tool === "pencil" || tool === "bucket" || tool === "picker") && (
        <>
          <label className="pro-opt" title="رنگِ پیش‌زمینه">
            <span>رنگ</span>
            <input type="color" value={opts.color} onChange={(e) => setColor(e.target.value)} aria-label="رنگِ پیش‌زمینه" data-testid="paint-color" />
          </label>
          <span className="pro-swatches" data-testid="swatches" role="group" aria-label="نمونه‌رنگ‌ها">
            {[...brandColors, ...recent, "#000000", "#ffffff", "#e11d48", "#f59e0b", "#facc15", "#16a34a", "#0ea5e9", "#2563eb", "#7c3aed", "#db2777"]
              .filter((c, i, a) => a.indexOf(c) === i)
              .slice(0, 18)
              .map((c) => (
                <button key={c} type="button" className={`pro-sw ${c.toLowerCase() === opts.color.toLowerCase() ? "is-on" : ""}`} style={{ background: c }} title={brandColors.includes(c) ? `رنگِ برند ${c}` : c} aria-label={`رنگ ${c}`} onClick={() => setColor(c)} data-swatch={c} />
              ))}
          </span>
        </>
      )}
      {(tool === "paint" || tool === "pencil" || tool === "eraser" || tool === "history" || isSampleTool(tool)) && (
        <>
          {sizeSlider}
          {tool === "sponge" && (
            <span className="pro-opt" role="group" aria-label="حالتِ اسفنج">
              <button type="button" className={`ws-chip${!opts.spongeUp ? " is-on" : ""}`} onClick={() => setOpts({ spongeUp: false })} data-testid="sponge-down">کم‌کردنِ رنگ</button>
              <button type="button" className={`ws-chip${opts.spongeUp ? " is-on" : ""}`} onClick={() => setOpts({ spongeUp: true })} data-testid="sponge-up">پررنگ‌کردن</button>
            </span>
          )}
          {isSampleTool(tool) && (
            <label className="pro-opt">
              <span>شدت</span>
              <input type="range" min={0.05} max={1} step={0.05} value={opts.flow} onChange={(e) => setOpts({ flow: Number(e.target.value) })} aria-label="شدتِ ابزار" data-testid="tool-strength" />
              <b dir="ltr">{fa(Math.round(opts.flow * 100))}%</b>
            </label>
          )}
          {(tool === "paint" || tool === "eraser") && (
            <>
              <label className="pro-opt">
                <span>فاصله</span>
                <input type="range" min={0.03} max={1.5} step={0.01} value={opts.brushSpacing} onChange={(e) => setOpts({ brushSpacing: Number(e.target.value) })} aria-label="فاصلهٔ نقطه‌های قلم" data-testid="brush-spacing" />
                <b dir="ltr">{fa(Math.round(opts.brushSpacing * 100))}%</b>
              </label>
              <label className="pro-opt">
                <span>پخش</span>
                <input type="range" min={0} max={1.5} step={0.05} value={opts.brushScatter} onChange={(e) => setOpts({ brushScatter: Number(e.target.value) })} aria-label="پخشِ نقطه‌ها" data-testid="brush-scatter" />
                <b dir="ltr">{fa(Math.round(opts.brushScatter * 100))}%</b>
              </label>
              <label className="pro-opt" data-tip={tipVer}>
                <span>قلم‌های من</span>
                <select value={opts.brushPreset} onChange={(e) => { const p = (brushes ?? []).find((x) => String(x.id) === e.target.value); if (p) applyBrush(p); else setOpts({ brushPreset: "" }); }} aria-label="قلم‌های ذخیره‌شده" data-testid="brush-presets">
                  <option value="">{brushes && brushes.length ? "— انتخاب کنید —" : "هنوز قلمی ذخیره نکرده‌اید"}</option>
                  {(brushes ?? []).map((b) => <option key={b.id} value={String(b.id)}>{b.name}</option>)}
                </select>
              </label>
              {brushName === null ? (
                <>
                  <button type="button" className="ws-chip" onClick={() => setBrushName("")} data-testid="brush-save-open">ذخیرهٔ قلم…</button>
                  <button type="button" className="ws-chip" onClick={brushFromImage} data-testid="brush-from-image" title="نوکِ قلم از روی یک تصویر ساخته می‌شود (تاریک‌تر = پُررنگ‌تر)">قلم از روی تصویر…</button>
                  {tipRef.current && <button type="button" className="ws-chip" onClick={clearTip} data-testid="brush-clear-tip">نوکِ تصویری برداشته شود</button>}
                  {opts.brushPreset && (() => { const cur = (brushes ?? []).find((x) => String(x.id) === opts.brushPreset); return cur ? <button type="button" className="ws-chip" onClick={() => void removeBrush(cur)} data-testid="brush-delete">حذفِ «{cur.name}»</button> : null; })()}
                </>
              ) : (
                <span className="pro-opt">
                  <input className="u-input" value={brushName} maxLength={60} placeholder="نامِ قلم" onChange={(e) => setBrushName(e.target.value)} aria-label="نامِ قلم" data-testid="brush-name" onKeyDown={(e) => e.key === "Enter" && void saveBrush(brushName)} />
                  <button type="button" className="ws-chip is-on" disabled={!brushName.trim()} onClick={() => void saveBrush(brushName)} data-testid="brush-save">ذخیره</button>
                  <button type="button" className="ws-chip" onClick={() => setBrushName(null)}>انصراف</button>
                </span>
              )}
            </>
          )}
          {tool === "paint" && (
            <>
              {([["soft", "نرم"], ["hard", "سخت"], ["spray", "اسپری"]] as [ToolOpts["brushKind"], string][]).map(([k, tl]) => (
                <button key={k} type="button" className={chip(opts.brushKind === k)} onClick={() => setOpts({ brushKind: k })} aria-pressed={opts.brushKind === k} data-brush-kind={k}>{tl}</button>
              ))}
            </>
          )}
          {tool === "history" && (
            <label className="pro-opt">
              <span>منبع</span>
              <select value={opts.histSrc} onChange={(e) => setOpts({ histSrc: e.target.value })} aria-label="منبعِ قلمِ تاریخچه" data-testid="hist-src">
                <option value="">اولِ کار</option>
                {snaps.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </label>
          )}
          <span className="ws-muted" data-testid="paint-hint">
            {selection.active ? "فقط داخلِ ناحیهٔ انتخاب‌شده نقاشی می‌شود · " : ""}
            {tool === "eraser" ? "روی لایهٔ نقاشی پاک می‌کند، روی لایهٔ عادی با ماسک پنهان می‌کند" : tool === "history" ? "ظاهرِ منبع را روی لایهٔ نقاشی برمی‌گرداند" : tool === "blur" ? "ناحیهٔ زیرِ قلم را محو می‌کند (روی لایهٔ نقاشی)" : tool === "sharpen" ? "جزئیاتِ زیرِ قلم را تیز می‌کند (روی لایهٔ نقاشی)" : tool === "smudge" ? "رنگ‌ها را مثلِ انگشت می‌کشد" : "روی لایهٔ نقاشی می‌کشد"}
          </span>
        </>
      )}
      {tool === "bucket" && (
        <>
          <label className="pro-opt">
            <span>شباهت</span>
            <input type="range" min={0} max={100} step={1} value={opts.bucketTol} onChange={(e) => setOpts({ bucketTol: Number(e.target.value) })} aria-label="شباهتِ رنگ" data-testid="bucket-tol" />
            <b dir="ltr">{fa(opts.bucketTol)}%</b>
          </label>
          <label className="pro-opt">
            <span>پیدایی</span>
            <input type="range" min={0.05} max={1} step={0.05} value={opts.flow} onChange={(e) => setOpts({ flow: Number(e.target.value) })} aria-label="پیداییِ رنگ" data-testid="bucket-flow" />
            <b dir="ltr">{fa(Math.round(opts.flow * 100))}</b>
          </label>
          <button type="button" className={chip(opts.bucketContig)} onClick={() => setOpts({ bucketContig: !opts.bucketContig })} aria-pressed={opts.bucketContig} data-testid="bucket-contig">ناحیهٔ پیوسته</button>
          <button type="button" className={chip(opts.bucketAll)} onClick={() => setOpts({ bucketAll: !opts.bucketAll })} aria-pressed={opts.bucketAll} data-testid="bucket-all" title="روشن: رنگ‌ها از ترکیبِ همهٔ لایه‌ها سنجیده می‌شود؛ خاموش: فقط از خودِ لایهٔ نقاشی">همهٔ لایه‌ها</button>
        </>
      )}
      {tool === "maglasso" && (
        <>
          {sizeRange("پهنای جستجوی لبه", opts.magWidth, 4, 40, (v) => setOpts({ magWidth: v }))}
          <button type="button" className="ws-btn" onClick={() => t11.current!.finishLasso()} data-testid="lasso-close">بستن و انتخاب</button>
          <button type="button" className="ws-btn" onClick={() => t11.current!.backLasso()}>برداشتنِ آخرین</button>
          <button type="button" className="ws-btn" onClick={() => t11.current!.key("Escape")}>لغو</button>
        </>
      )}
      {tool === "polylasso" && (
        <>
          <button type="button" className="ws-btn" onClick={() => t11.current!.finishLasso()} data-testid="lasso-close">بستن و انتخاب</button>
          <button type="button" className="ws-btn" onClick={() => t11.current!.backLasso()}>برداشتنِ آخرین</button>
          <button type="button" className="ws-btn" onClick={() => t11.current!.key("Escape")}>لغو</button>
        </>
      )}
      {tool === "patch" && (
        <>
          <label className="ws-muted">انتخاب یعنی{" "}
            <select value={opts.patchMode} onChange={(e) => setOpts({ patchMode: e.target.value as "source" | "destination" })} data-testid="patch-mode">
              <option value="source">عیب (بکشید روی جای سالم)</option><option value="destination">تکهٔ سالم (بکشید روی عیب)</option>
            </select>
          </label>
          <span className="ws-muted">{selection.active ? "داخلِ انتخاب را بگیرید و بکشید" : "اول دورِ ناحیه خط بکشید"}</span>
        </>
      )}
      {tool === "camove" && (
        <>
          <label className="ws-muted">کار{" "}
            <select value={opts.camMode} onChange={(e) => setOpts({ camMode: e.target.value as "move" | "extend" })} data-testid="cam-mode">
              <option value="move">جابه‌جا کن</option><option value="extend">یک نسخهٔ دیگر بساز</option>
            </select>
          </label>
          {sizeRange("هم‌رنگی با جای تازه", Math.round(opts.camAdapt * 100), 0, 100, (v) => setOpts({ camAdapt: v / 100 }))}
          <span className="ws-muted">{selection.active ? "داخلِ انتخاب را بگیرید و ببرید" : "اول دورِ کالا خط بکشید"}</span>
        </>
      )}
      {tool === "creplace" && (
        <>
          <label className="ws-muted">رنگِ تازه <input type="color" value={opts.color} onChange={(e) => setColor(e.target.value)} data-testid="cr-color" /></label>
          {sizeRange("اندازه", Math.round(opts.size * 1000), 3, 200, (v) => setOpts({ size: v / 1000 }))}
          {sizeRange("شباهتِ رنگ", opts.crTol, 5, 80, (v) => setOpts({ crTol: v }))}
          <label className="ws-muted">حالت{" "}
            <select value={opts.crMode} onChange={(e) => setOpts({ crMode: e.target.value as "color" | "hue" })}>
              <option value="color">رنگِ کامل</option><option value="hue">فقط فام</option>
            </select>
          </label>
        </>
      )}
      {tool === "rotateview" && (
        <>
          {sizeRange("زاویهٔ نما", opts.viewRot, -180, 180, (v) => setOpts({ viewRot: v }))}
          <button type="button" className="ws-btn" onClick={() => setOpts({ viewRot: 0 })} data-testid="view-reset">صاف</button>
          <span className="ws-muted">فقط نمایش می‌چرخد؛ عکس عوض نمی‌شود</span>
        </>
      )}
      {tool === "sampler" && <button type="button" className="ws-btn" onClick={() => { t11.current!.samples = []; setT11Ver((v) => v + 1); }}>پاک‌کردنِ نقطه‌ها</button>}
      {tool === "picker" && <span className="ws-muted">روی عکس کلیک کنید تا رنگِ آن نقطه رنگِ پیش‌زمینه شود</span>}
      {tool === "gradient" && (
        <>
          <button type="button" className={chip(opts.gradKind === "linear")} onClick={() => setOpts({ gradKind: "linear" })} data-testid="grad-linear">خطی</button>
          <button type="button" className={chip(opts.gradKind === "radial")} onClick={() => setOpts({ gradKind: "radial" })} data-testid="grad-radial">شعاعی</button>
          <span className="ws-muted">بکشید؛ لغزنده‌ها در «لایه‌ها»</span>
        </>
      )}
      {(tool === "marquee" || tool === "ellipse" || tool === "lasso" || tool === "polylasso" || tool === "maglasso" || tool === "subject") && (
        <>
          <label className="pro-opt">
            <span>لبهٔ نرم</span>
            <input type="range" min={0} max={60} step={1} value={opts.feather} onChange={(e) => selFeather(Number(e.target.value))} aria-label="لبهٔ نرم" data-testid="sel-feather" />
            <b dir="ltr">{fa(opts.feather)}px</b>
          </label>
          <button type="button" className="ws-btn" onClick={selApplyFeather} disabled={!selection.active} data-testid="sel-apply-feather">اعمالِ لبهٔ نرم</button>
          <button type="button" className="ws-btn" onClick={selInvert} data-testid="sel-invert">معکوس (Ctrl+Shift+I)</button>
          <button type="button" className="ws-btn" onClick={selClear} disabled={!selection.active} data-testid="sel-clear">برداشتن (Ctrl+D)</button>
          <button type="button" className="ws-btn" onClick={() => activeId && actions.maskFromSelection(activeId)} disabled={!selection.active || !activeId} data-testid="sel-to-mask">ماسک روی لایهٔ فعال</button>
          <button type="button" className="ws-btn" onClick={adjustFromSelection} disabled={!selection.active} data-testid="sel-to-adjust">لایهٔ تنظیم از انتخاب</button>
          <button type="button" className="ws-btn" onClick={openGenFill} disabled={!selection.active} data-testid="sel-genfill" title="جای انتخاب‌شده را با هوش مصنوعی عوض یا حذف کنید">پرکردنِ هوشمند</button>
        </>
      )}
      {tool === "redeye" && (
        <>
          <label className="pro-opt">
            <span>اندازه</span>
            <input type="range" min={0.003} max={0.05} step={0.001} value={opts.eyeR} onChange={(e) => setOpts({ eyeR: Number(e.target.value) })} aria-label="اندازهٔ چشم (اگر خودکار پیدا نشد)" data-testid="eye-size" />
            <b dir="ltr">{fa(Math.round(opts.eyeR * 1000) / 10)}%</b>
          </label>
          <label className="pro-opt">
            <span>شدت</span>
            <input type="range" min={0} max={1} step={0.01} value={redeyeLayer?.amount ?? opts.eyeAmount} aria-label="شدتِ اصلاح" data-testid="eye-amount"
              onChange={(e) => { const v = Number(e.target.value); setOpts({ eyeAmount: v }); if (redeyeLayer) hist.live((s) => ({ ...s, layers: s.layers.map((l) => (l.id === redeyeLayer.id && l.type === "redeye" ? { ...l, amount: v } : l)) })); }}
              onPointerUp={() => hist.end("شدتِ قرمزیِ چشم")} onKeyUp={() => hist.end("شدتِ قرمزیِ چشم")} />
            <b dir="ltr">{fa(Math.round((redeyeLayer?.amount ?? opts.eyeAmount) * 100))}</b>
          </label>
          <label className="pro-opt">
            <span>تیره‌کردن</span>
            <input type="range" min={0} max={1} step={0.01} value={redeyeLayer?.darken ?? opts.eyeDarken} aria-label="تیره‌کردنِ مردمک" data-testid="eye-darken"
              onChange={(e) => { const v = Number(e.target.value); setOpts({ eyeDarken: v }); if (redeyeLayer) hist.live((s) => ({ ...s, layers: s.layers.map((l) => (l.id === redeyeLayer.id && l.type === "redeye" ? { ...l, darken: v } : l)) })); }}
              onPointerUp={() => hist.end("تیره‌کردنِ مردمک")} onKeyUp={() => hist.end("تیره‌کردنِ مردمک")} />
            <b dir="ltr">{fa(Math.round((redeyeLayer?.darken ?? opts.eyeDarken) * 100))}</b>
          </label>
          <span className="ws-muted">روی مردمکِ قرمز کلیک کنید · {redeyeLayer ? `${fa(redeyeLayer.eyes.length)} چشم در لایهٔ فعال` : "هر کلیک چشمی به لایهٔ «قرمزیِ چشم» می‌افزاید"}</span>
        </>
      )}
      {(tool === "pen" || tool === "freepen") && (
        <>
          <label className="pro-opt">
            <span>لبهٔ نرم</span>
            <input type="range" min={0} max={60} step={1} value={opts.feather} onChange={(e) => selFeather(Number(e.target.value))} aria-label="لبهٔ نرمِ انتخاب" data-testid="pen-feather" />
            <b dir="ltr">{fa(opts.feather)}px</b>
          </label>
          <button type="button" className="ws-btn" onClick={(e) => penToSel(selModeOf(e))} disabled={pen.pts.length < 3} data-testid="pen-select" title="مسیر را به انتخاب تبدیل می‌کند؛ Shift = افزودن، Alt = کم کردن">انتخاب</button>
          <button type="button" className="ws-btn" onClick={penMask} disabled={pen.pts.length < 3 || !activeId} data-testid="pen-mask" title="مسیر را ماسکِ لایهٔ فعال می‌کند">ماسک روی لایهٔ فعال</button>
          <button type="button" className="ws-btn" onClick={penShape} disabled={pen.pts.length < 2} data-testid="pen-shape" title="مسیر را به یک لایهٔ شکل (پر/خطِ دور) تبدیل می‌کند">لایهٔ شکل</button>
          <button type="button" className="ws-btn" onClick={() => { if (penToSel("new")) openGenFill(); }} disabled={pen.pts.length < 3} data-testid="pen-genfill" title="جای داخلِ مسیر را با هوش مصنوعی عوض یا حذف کنید">پرکردنِ هوشمند</button>
          <button type="button" className="ws-btn" onClick={() => { pen.close(); bumpPen(); }} disabled={pen.pts.length < 3 || pen.closed} data-testid="pen-close">بستنِ مسیر</button>
          <button type="button" className="ws-btn" onClick={() => penKey("Enter")} disabled={pen.pts.length < 2 || pen.finished} data-testid="pen-finish" title="Enter">پایانِ مسیرِ باز</button>
          <button type="button" className="ws-btn" onClick={() => penKey("Backspace")} disabled={!pen.active} data-testid="pen-undo" title="Backspace">حذفِ آخرین نقطه</button>
          <button type="button" className="ws-btn" onClick={() => penKey("Escape")} disabled={!pen.active} data-testid="pen-cancel" title="Esc">لغو</button>
          <span className="ws-muted" data-testid="pen-info">{pen.active ? `${fa(pen.pts.length)} نقطه${pen.closed ? " · بسته" : pen.done ? " · باز (تمام‌شده)" : ""}` : "کلیک = نقطه · کلیک و کشیدن = منحنی · کلیک روی نقطهٔ اول = بستن · Alt+کلیک روی نقطه = گوشه/نرم"}</span>
        </>
      )}
      {tool === "liquify" && (
        <>
          {([["push", "کشیدن"], ["bloat", "باد کردن"], ["pucker", "جمع کردن"], ["reconstruct", "بازسازی"]] as [ToolOpts["liq"], string][]).map(([k, t]) => (
            <button key={k} type="button" className={chip(opts.liq === k)} onClick={() => setOpts({ liq: k })} data-liq={k} aria-pressed={opts.liq === k}>{t}</button>
          ))}
          <label className="pro-opt">
            <span>اندازه</span>
            <input type="range" min={0.01} max={0.25} step={0.005} value={opts.liqSize} onChange={(e) => setOpts({ liqSize: Number(e.target.value) })} aria-label="اندازهٔ قلمِ مایع‌سازی" data-testid="liq-size" />
            <b dir="ltr">{fa(Math.round(opts.liqSize * 1000) / 10)}%</b>
          </label>
          <label className="pro-opt">
            <span>فشار</span>
            <input type="range" min={0.05} max={1} step={0.05} value={opts.liqStrength} onChange={(e) => setOpts({ liqStrength: Number(e.target.value) })} aria-label="فشارِ قلمِ مایع‌سازی" data-testid="liq-strength" />
            <b dir="ltr">{fa(Math.round(opts.liqStrength * 100))}</b>
          </label>
          {opts.liq !== "push" && (
            <label className="pro-opt">
              <span>آهنگ</span>
              <input type="range" min={0} max={1} step={0.05} value={opts.liqRate} onChange={(e) => setOpts({ liqRate: Number(e.target.value) })} aria-label="آهنگِ اثر (ثابت ماندن)" data-testid="liq-rate" />
              <b dir="ltr">{fa(Math.round(opts.liqRate * 100))}</b>
            </label>
          )}
          <button type="button" className="ws-btn" disabled={!liquify.active && !state.liquify} data-testid="liq-reset"
            onClick={() => { liquify.resetAll(); hist.apply("بازنشانیِ مایع‌سازی", (s) => ({ ...s, liquify: null })); stage?.redraw(); }}>
            بازنشانیِ همه
          </button>
          <span className="ws-muted" data-testid="liq-hint">
            {frameSpec.trivial ? "روی عکس بکشید؛ هر ضربه یک گامِ برگشت است" : "قاب/برش فعال است: ضربه‌ها از قاب به عکس برمی‌گردند و حاشیهٔ قاب بی‌اثر است"}
          </span>
        </>
      )}
      {tool === "genfill" && (
        <>
          <label className="pro-opt">
            <span>اندازه</span>
            <input type="range" min={0.003} max={0.2} step={0.001} value={opts.size} onChange={(e) => setOpts({ size: Number(e.target.value) })} aria-label="اندازهٔ قلم" data-testid="gf-size" />
            <b dir="ltr">{fa(Math.round(opts.size * 1000) / 10)}%</b>
          </label>
          <label className="pro-opt">
            <span>سختی</span>
            <input type="range" min={0} max={1} step={0.05} value={opts.hardness} onChange={(e) => setOpts({ hardness: Number(e.target.value) })} aria-label="سختیِ قلم" data-testid="gf-hardness" />
            <b dir="ltr">{fa(Math.round(opts.hardness * 100))}</b>
          </label>
          <button type="button" className="ws-btn" onClick={selInvert} data-testid="gf-invert">معکوس</button>
          <button type="button" className="ws-btn" onClick={selClear} disabled={!selection.active} data-testid="gf-clear">برداشتنِ ناحیه</button>
          <span className="ws-muted">Alt + کشیدن = کم کردن · «اجرا» در پنلِ سمتِ راست</span>
        </>
      )}
      {tool === "crop" && (
        <CropBar
          state={state} hist={H} Wt={Wt} Ht={Ht} aspectKey={aspectKey} aspectRatio={aspectRatio} chooseAspect={chooseAspect}
          flipAspect={flipAspect} setFlipAspect={setFlipAspect} storeFrameOn={storeFrameOn} toggleStoreFrame={toggleStoreFrame}
          rotate={rotate} onAuto={autoStraighten} autoMsg={autoMsg} onApply={applyCrop} onCancel={cancelCrop}
        />
      )}
      {tool === "straighten" && (
        <>
          <label className="pro-opt">
            <span>افق</span>
            <input type="range" min={-15} max={15} step={0.1} value={state.straighten} aria-label="صاف کردنِ افق" data-testid="straighten"
              onChange={(e) => hist.live((s) => ({ ...s, straighten: Number(e.target.value), crop: { ...FULL } }))}
              onPointerUp={() => hist.end("صاف کردن")} onKeyUp={() => hist.end("صاف کردن")}
              onDoubleClick={() => hist.apply("صاف کردن", (s) => ({ ...s, straighten: 0 }))} />
            <b dir="ltr">{fa(state.straighten)}°</b>
          </label>
          <button type="button" className="ws-chip" onClick={() => rotate(90)}>۹۰° پادساعتگرد</button>
          <button type="button" className="ws-chip" onClick={() => rotate(-90)}>۹۰° ساعتگرد</button>
          <button type="button" className={chip(state.flipH)} onClick={() => hist.apply("قرینهٔ افقی", (s) => ({ ...s, flipH: !s.flipH }))}>قرینهٔ افقی</button>
          <button type="button" className={chip(state.flipV)} onClick={() => hist.apply("قرینهٔ عمودی", (s) => ({ ...s, flipV: !s.flipV }))}>قرینهٔ عمودی</button>
        </>
      )}
      {tool === "persp" && (
        <>
          <label className="pro-opt">
            <span>عمودی</span>
            <input type="range" min={-100} max={100} step={1} value={perspSlider(state.persp, "v")} aria-label="اصلاحِ عمودی"
              onChange={(e) => hist.live((s) => ({ ...s, persp: quadFromSliders(Number(e.target.value), perspSlider(s.persp, "h")) }))} onPointerUp={() => hist.end("پرسپکتیوِ عمودی")} data-testid="persp-v" />
          </label>
          <label className="pro-opt">
            <span>افقی</span>
            <input type="range" min={-100} max={100} step={1} value={perspSlider(state.persp, "h")} aria-label="اصلاحِ افقی"
              onChange={(e) => hist.live((s) => ({ ...s, persp: quadFromSliders(perspSlider(s.persp, "v"), Number(e.target.value)) }))} onPointerUp={() => hist.end("پرسپکتیوِ افقی")} data-testid="persp-h" />
          </label>
          <button type="button" className="ws-link" onClick={() => hist.apply("بازنشانیِ پرسپکتیو", (s) => ({ ...s, persp: null }))}>بازنشانی</button>
        </>
      )}
      {tool === "spot" && (
        <>
          <label className="pro-opt">
            <span>اندازه</span>
            <input type="range" min={0.005} max={0.1} step={0.005} value={opts.spotR} onChange={(e) => setOpts({ spotR: Number(e.target.value) })} aria-label="اندازهٔ لکه" />
          </label>
          <span data-testid="spot-count" className="ws-muted">{fa(state.spots.length)} لکه</span>
          {state.spots.length > 0 && <button type="button" className="ws-link" onClick={() => hist.apply("پاک کردنِ لکه‌ها", (s) => ({ ...s, spots: [] }))}>پاک کردنِ همه</button>}
        </>
      )}
      {(tool === "move" || tool === "hand" || tool === "text" || tool === "wb") && <span className="ws-muted">{info.hint}</span>}
      {(tool === "marquee" || tool === "ellipse" || tool === "lasso" || tool === "polylasso" || tool === "maglasso") && selection.active && <span className="ws-muted" data-testid="sel-active">انتخاب فعال است</span>}
      <span className="ws-spacer" />
      <select className="pro-grid-sel" value={opts.grid} onChange={(e) => setOpts({ grid: e.target.value as ToolOpts["grid"] })} aria-label="شبکهٔ راهنما" data-testid="grid-select">
        <option value="off">بی‌شبکه</option>
        <option value="thirds">ثلث‌ها</option>
        <option value="golden">طلایی</option>
        <option value="diag">قطری</option>
      </select>
    </div>
  );

  // ───────────────────────── زبانه‌ها
  const editTab = (
    <div className="ws-sections" data-testid="edit-sections">
      <FrameCard state={state} hist={H} tool={tools.crop_format} spec={frameSpec} photoSize={[asset.width, asset.height]} />
      <div className="mb-2 flex flex-wrap gap-1">
        <button type="button" className="ws-chip" onClick={quickAuto} data-testid="auto-browser" title="از روی هیستوگرام نوردهی و کنتراست را می‌چیند">خودکار (مرورگر)</button>
        <button type="button" className={chip(state.kitAuto)} onClick={() => hist.apply("بهبودِ خودکارِ کیت", (s) => ({ ...s, kitAuto: !s.kitAuto }))} title="کیت روی سرورِ پردازش خودش نور و رنگ را درست می‌کند (در پیش‌نمایشِ دقیق دیده می‌شود)">
          بهبودِ خودکارِ کیت {state.kitAuto ? "✓" : ""}
        </button>
        <button type="button" className={chip(!!state.tools.auto_tone)} onClick={() => setTools("نور و رنگِ خودکارِ سبک", "auto_tone", state.tools.auto_tone ? null : defaultsOf(tools.auto_tone))} title="نسخهٔ سبکِ سرورِ سایت؛ بی سرورِ پردازش">
          خودکارِ سبک (سرور) {state.tools.auto_tone ? "✓" : ""}
        </button>
        <button type="button" className={chip(tool === "wb")} onClick={() => setTool("wb")} title="I">قطره‌چکانِ تعادلِ سفیدی</button>
      </div>
      {EXTRA_KEYS.some((k) => state.tools[k]) && (
        <div className="ws-card" data-testid="carried-steps">
          <div className="ws-card-title">مرحله‌های آمده از حالتِ خودکار / پیشنهادی</div>
          <p className="ws-hint">هر کدام را خاموش یا اصلاح کنید؛ با «ساخت» اعمال می‌شوند.</p>
          {EXTRA_KEYS.filter((k) => state.tools[k] && tools[k]).map((k) => (
            <div key={k} className="mb-2" data-carried={k}>
              <div className="flex items-center gap-2 text-sm" style={{ color: "var(--text)" }}>
                <b>{tools[k].title}</b>
                <Badge tone={tools[k].where === "node" ? (nodeOn ? "info" : "warn") : "neutral"}>{tools[k].where === "node" ? "سرورِ پردازش" : "سرورِ سایت"}</Badge>
                <span className="ws-spacer" />
                <button type="button" className="ws-link" onClick={() => setTools(`برداشتنِ ${tools[k].title}`, k, null)}>برداشتن</button>
              </div>
              <div onPointerUp={() => hist.end(tools[k].title)} onKeyUp={() => hist.end(tools[k].title)} onBlur={() => hist.end(tools[k].title)}>
                <OperationForm tool={tools[k]} params={state.tools[k]} kit={kit} spotImage={null} onChange={(p) => liveTools(k, p)} />
              </div>
            </div>
          ))}
        </div>
      )}
      {SECTIONS.map((sec) => (
        <div key={sec.key} className="ws-acc" data-section={sec.key}>
          <button type="button" className="ws-acc-head" onClick={() => setOpen((o) => ({ ...o, [sec.key]: !o[sec.key] }))} aria-expanded={!!open[sec.key]}>
            <span>{sec.title}</span>
            {sec.groups.some((g) => kit.params.some((p) => p.group === g && p.key in state.adjust)) && <i className="ws-dot" />}
            {sec.key === "curves" && (state.curve.rgb || state.curve.red || state.curve.green || state.curve.blue) && <i className="ws-dot" />}
            <Icon name={open[sec.key] ? "up" : "down"} size={14} />
          </button>
          {open[sec.key] && (
            <>
              {sec.key === "curves" && (
                <div className="mb-3">
                  <CurveEditor value={state.curve} onChange={(c, commit) => { hist.live((s) => ({ ...s, curve: c })); if (commit) hist.end("منحنی"); }} />
                </div>
              )}
              <SectionBody kit={kit} section={sec} adjust={state.adjust} onLive={liveAdjust} onEnd={(l) => hist.end(l)} onReset={resetKeys} />
            </>
          )}
        </div>
      ))}
    </div>
  );

  const smartTab = (
    <div data-testid="smart-tab">
      <p className="ws-hint">این ابزارها روی سرورِ پردازش (کیتِ PersianAiKit.Photo) اجرا می‌شوند و فقط هنگامِ «ساخت» اعمال می‌شوند. قابِ مربع و اندازهٔ شبکه‌ها در زبانهٔ «تنظیم» ⇐ «قاب» است.</p>
      {KIT_TOOLS.map(({ key, title }) => {
        const t = tools[key];
        if (!t) return null;
        return (
          <div className="ws-card" key={key} data-kit={key}>
            <label className="flex items-center gap-2 text-sm" style={{ color: "var(--text)" }}>
              <input type="checkbox" checked={!!state.tools[key]} onChange={(e) => setTools(e.target.checked ? title : `برداشتنِ ${title}`, key, e.target.checked ? defaultsOf(t) : null)} />
              <b>{title}</b>
              <Badge tone={nodeOn ? "info" : "warn"}>{nodeOn ? "سرورِ پردازش" : "خاموش"}</Badge>
            </label>
            <p className="ws-hint">{t.help}</p>
            {state.tools[key] && (
              <div onPointerUp={() => hist.end(title)} onKeyUp={() => hist.end(title)} onBlur={() => hist.end(title)}>
                <OperationForm tool={t} params={state.tools[key]} kit={kit} spotImage={null} onChange={(p) => liveTools(key, p)} />
              </div>
            )}
          </div>
        );
      })}
      <div className="flex flex-wrap gap-1">
        <button type="button" className="ws-chip" onClick={() => hist.apply("عکسِ فروشگاهی", (s) => {
          const t: Record<string, Params> = { ...s.tools };
          if (tools.kit_background) t.kit_background = { ...defaultsOf(tools.kit_background), bg: "white", shadow: 25 };
          t.crop_format = STORE_FRAME;
          return { ...s, tools: t };
        })} data-testid="smart-store">عکسِ فروشگاهی (سفید + مربع)</button>
        <button type="button" className="ws-chip" onClick={() => hist.apply("کالا بی‌پس‌زمینه", (s) => {
          const t: Record<string, Params> = { ...s.tools };
          if (tools.kit_background) t.kit_background = { ...defaultsOf(tools.kit_background), bg: "transparent", shadow: 0 };
          const cf = effectiveCropFormat(t);
          // قابِ «جا دادن» دورِ کالا را شفاف می‌کند تا PNG بی‌پس‌زمینه بماند
          if (cf && cf.fit === "contain") t.crop_format = cropFormatOpParams({ ...cf, fill: "transparent", window: [] });
          return { ...s, tools: t, out: { ...s.out, format: "png" } };
        })}>کالا بی‌پس‌زمینه (PNG)</button>
      </div>
    </div>
  );

  // ───────────────────────── مسیرِ قلم: ویرایش، ذخیره و بارگذاری؛ کانال‌ها (نوبت ۷)
  /**
   * تابع «savePath»: ذخیرهٔ مسیر.
   * خروجی: نتیجهٔ setNotice().
   * اثر جانبی: مسیر در خودِ پروژه (state.paths) می‌ماند؛ تغییر state: setNotice، setStatus.
   */
  const savePath = () => {
    if (pen.pts.length < 2) return setNotice({ tone: "info", text: "اول با ابزارِ قلم یک مسیر (دست‌کم ۲ نقطه) بکشید." });
    const made = { id: nid(), path: pen.toShapePath(), frameKey: stage?.frame()?.key ?? "" };
    hist.apply("ذخیرهٔ مسیر", (s) => ({ ...s, paths: withPath(s.paths ?? [], made) }));
    setStatus("مسیر در پنلِ «مسیرها» (زبانهٔ لایه‌ها) نگه داشته شد");
  };
  /**
   * تابع «loadPath»: بارگذاریِ مسیر.
   * ورودی: id: string.
   * خروجی: boolean.
   * اثر جانبی: تغییر state: setTool، setStatus.
   */
  const loadPath = (id: string): boolean => {
    const s = (stateRef.current.paths ?? []).find((x) => x.id === id);
    if (!s) return false;
    pen.load(s.path);
    bumpPen();
    setTool("pen");
    const now = stage?.frame()?.key ?? "";
    setStatus(s.frameKey && now && s.frameKey !== now ? "مسیر بارگذاری شد؛ ولی قابِ تصویر از زمانِ ذخیره عوض شده و ممکن است جابه‌جا بیفتد" : `«${s.name}» بارگذاری شد؛ نقطه‌ها را بکشید یا روی مسیر کلیک کنید تا نقطه بیفزایید`);
    return true;
  };
  /**
   * تابع «pathOp»: عملیاتِ مسیر.
   * ورودی: op: "toSelection" | "toMask" | "toSha….
   * خروجی: نتیجهٔ savePath() یا نتیجهٔ penMask() یا نتیجهٔ penShape() یا بدون مقدار.
   * اثر جانبی: تغییر state: setStatus.
   */
  const pathOp = (op: "toSelection" | "toMask" | "toShape" | "close" | "addAnchors" | "deleteAnchor" | "smooth" | "reverse" | "save") => {
    if (op === "save") return savePath();
    if (op === "toSelection") {
      if (penToSel("new")) setStatus("مسیر به انتخاب تبدیل شد");
      return;
    }
    if (op === "toMask") return penMask();
    if (op === "toShape") return penShape();
    if (op === "close") {
      pen.close();
      return bumpPen();
    }
    if (op === "addAnchors") {
      const n = pen.subdivide();
      bumpPen();
      return setStatus(n ? `${fa(n)} نقطه افزوده شد` : "نقطه‌ای افزوده نشد (سقفِ ۲۰۰ نقطه یا مسیر کوتاه است)");
    }
    if (op === "deleteAnchor") return void penKey("Delete");
    if (op === "reverse") {
      pen.reverse();
      return bumpPen();
    }
    if (pen.sel !== null) {
      pen.toggleSmooth(pen.sel);
      bumpPen();
    } else setStatus("اول روی یک نقطه کلیک کنید (یا آخرین نقطه را بسازید)");
  };
  /**
   * تابع «channelSource»: منبعِ کانال.
   * خروجی: Promise ⇐ شیء {data, w, h}.
   * اثر جانبی: کار با canvas.
   */
  const channelSource = async () => {
    const { cv, w, h } = await gfCanvas();
    const d = cv.getContext("2d", { willReadFrequently: true })!.getImageData(0, 0, w, h);
    return { data: d.data, w, h };
  };
  /**
   * تابع «channelLoad»: بارگذاریِ کانال.
   * ورودی: ch: "r" | "g" | "b" | "a" | "l"، invert: boolean، mode: "new" | "add" | "sub"، src: { data:
   * Uint8ClampedArray; w: num….
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setChanOpen، setStatus؛ دسترسی به DOM؛ کار با canvas.
   */
  const channelLoad = (ch: "r" | "g" | "b" | "a" | "l", invert: boolean, mode: "new" | "add" | "sub", src: { data: Uint8ClampedArray; w: number; h: number }) => {
    const c = channelCanvas(src.data, src.w, src.h, ch, invert);
    const t = document.createElement("canvas");
    t.width = selection.w;
    t.height = selection.h;
    t.getContext("2d")!.drawImage(c, 0, 0, t.width, t.height);
    selection.fromImage(t, mode);
    setChanOpen(false);
    bumpSel();
    stage?.redraw();
    setStatus("کانال به‌عنوان انتخاب بارگذاری شد؛ روشن‌ترها بیشتر انتخاب شده‌اند");
  };

  // ───────────────────────── اکشن‌های ضبط‌شدنی: فهرستِ ذخیره‌شده‌ها، ضبطِ گام‌ها از تاریخچه، اجرا (نوبت ۶)
  useEffect(() => {
    let live = true;
    proApi
      .presets(storeId)
      .then((l) => live && setSavedActs(l.filter((p) => p.kind === "action")))
      .catch(() => {
        if (!live) return;
        setSavedActs([]);
        setActErr("فهرستِ اکشن‌ها خوانده نشد؛ بعداً دوباره امتحان کنید.");
      });
    return () => {
      live = false;
    };
  }, [storeId]);
  // هر گامِ تازهٔ تاریخچه (نه برگشت/جلو) هنگامِ ضبط ⇒ تفاوتش با حالتِ پیشین
  useEffect(() => {
    const c = recCtx.current;
    const cur = hist.entries[hist.index]?.state ?? null;
    const before = c.last;
    c.last = cur;
    if (c.entries === hist.entries) return; // فقط شاخص جابه‌جا شد (برگشت/جلو)
    c.entries = hist.entries;
    if (!rec || !before || !cur || hist.entries.length < 2 || hist.index !== hist.entries.length - 1) return;
    const d = diffStates(before, cur, c);
    if (!d.ops.length && !d.skipped) return;
    const label = hist.entries[hist.index].label;
    setRec((r) => (r ? { steps: d.ops.length ? [...r.steps, { label, ops: d.ops }].slice(0, ACTION_MAX_STEPS) : r.steps, skipped: r.skipped + d.skipped } : r));
  }, [hist.entries, hist.index, rec]);
  /**
   * تابع «actionRecord»: ضبطِ اقدام.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setPendingAct، setRec، setTab، setPanelOpen و 1 مورد دیگر.
   */
  const actionRecord = () => {
    recCtx.current.added = new Map();
    recCtx.current.last = hist.entries[hist.index]?.state ?? null;
    setPendingAct(null);
    setRec({ steps: [], skipped: 0 });
    setTab("history");
    setPanelOpen(true);
    setStatus("ضبط شروع شد؛ حالا کارهایتان را انجام دهید و در پایان «پایان و ذخیره» را بزنید");
  };
  /**
   * تابع «actionStop»: توقفِ اقدام.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setRec، setNotice، setPendingAct، setTab و 2 مورد دیگر.
   */
  const actionStop = () => {
    if (!rec) return;
    if (!rec.steps.length) {
      setRec(null);
      setNotice({ tone: "warn", text: rec.skipped ? "هیچ کاری که روی عکسِ دیگر هم بنشیند ضبط نشد (نقاشی و ترمیمِ همین عکس ضبط نمی‌شود)." : "چیزی ضبط نشد؛ بعد از شروع، یک تنظیم یا لایه بسازید." });
      return;
    }
    setPendingAct(rec);
    setRec(null);
    setTab("history");
    setPanelOpen(true);
    setStatus("ضبط تمام شد؛ یک نام بدهید و «ذخیره» را بزنید");
  };
  /**
   * تابع «actionSave»: ذخیرهٔ اقدام.
   * ورودی: name: string.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setActBusy، setActErr، setSavedActs، setPendingAct و 1 مورد دیگر.
   */
  const actionSave = async (name: string) => {
    if (!pendingAct) return;
    setActBusy(true);
    setActErr("");
    try {
      const p = await proApi.createPreset(storeId, name, { steps: pendingAct.steps } as unknown as Record<string, unknown>, "action");
      setSavedActs((l) => [...(l ?? []), p]);
      setPendingAct(null);
      setStatus(`اکشنِ «${name}» ذخیره شد؛ روی هر عکسِ دیگر هم اجرا می‌شود`);
    } catch (e) {
      setActErr(e instanceof Error ? e.message : "اکشن ذخیره نشد.");
    } finally {
      setActBusy(false);
    }
  };
  /**
   * تابع «actionPlayP»: p play اقدام.
   * ورودی: p: Preset.
   * خروجی: نتیجهٔ setNotice().
   * اثر جانبی: تغییر state: setNotice، setStatus.
   */
  const actionPlayP = (p: Preset) => {
    const data = parseAction(p.data);
    if (!data || !data.steps.length) return setNotice({ tone: "warn", text: "این اکشن گامی ندارد." });
    hist.apply(`اکشن: ${p.name}`, (s) => playAction(s, data));
    setStatus(`اکشنِ «${p.name}» اجرا شد (${fa(data.steps.length)} گام)؛ با یک برگشت یک‌جا برمی‌گردد`);
  };
  /**
   * تابع «actionRemove»: حذفِ اقدام.
   * ورودی: p: Preset.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setActBusy، setSavedActs، setActErr.
   */
  const actionRemove = async (p: Preset) => {
    setActBusy(true);
    try {
      await proApi.removePreset(storeId, p.id);
      setSavedActs((l) => (l ?? []).filter((x) => x.id !== p.id));
    } catch (e) {
      setActErr(e instanceof Error ? e.message : "حذف نشد.");
    } finally {
      setActBusy(false);
    }
  };

  const layersTab = (
    <div data-testid="layers-tab">
      <div className="mb-2 flex flex-wrap gap-1">
        <button type="button" className="ws-chip" onClick={localBrush} data-testid="local-brush-2">قلمِ تنظیمِ موضعی</button>
        <button type="button" className="ws-chip" onClick={() => localGradient("linear")} data-testid="local-linear">شیبِ خطی</button>
        <button type="button" className="ws-chip" onClick={() => localGradient("radial")} data-testid="local-radial">شیبِ شعاعی</button>
      </div>
      <LayersPanel
        state={state} hist={H} activeId={activeId} setActiveId={setActiveId} actions={actions} assets={allAssets} storeLogo={props.storeLogo ?? null}
        fonts={fonts} kit={kit} layerBox={(id) => { const l = state.layers.find((x) => x.id === id); return l && stage ? stage.layerSize(l) : null; }}
      />
      <LayerInspector
        state={state} hist={H} layer={activeLayer} actions={actions} fonts={fonts} kit={kit} assets={allAssets} storeLogo={props.storeLogo ?? null}
        layerBox={(id) => { const l = state.layers.find((x) => x.id === id); return l && stage ? stage.layerSize(l) : null; }}
        canvasAspect={frameSpec.Hf / frameSpec.Wf}
      />
      <CompsCard
        comps={state.comps ?? []} onSave={() => compSave()} onApply={(c) => compApply(c)}
        onUpdate={(id) => hist.apply("به‌روزکردنِ ترکیب", (s) => ({ ...s, comps: (s.comps ?? []).map((c) => (c.id === id ? captureComp(s, c.id, c.name) : c)) }))}
        onRename={(id, name) => hist.apply("نامِ ترکیب", (s) => ({ ...s, comps: (s.comps ?? []).map((c) => (c.id === id ? { ...c, name: name.slice(0, 40) } : c)) }))}
        onDelete={(id) => hist.apply("حذفِ ترکیب", (s) => ({ ...s, comps: (s.comps ?? []).filter((c) => c.id !== id) }))}
      />
      <PathsCard
        paths={state.paths ?? []} aspect={frameSpec.Wf / frameSpec.Hf} penPoints={pen.pts.length}
        onSave={savePath} onLoad={(id) => void loadPath(id)}
        onSelect={(id) => { if (loadPath(id)) penToSel("new"); }}
        onDelete={(id) => hist.apply("حذفِ مسیر", (s) => ({ ...s, paths: (s.paths ?? []).filter((x) => x.id !== id) }))}
        onChannels={() => setChanOpen(true)}
      />
    </div>
  );

  const historyTab = (
    <div data-testid="history-tab">
      <div className="mb-2 flex gap-2">
        <Button size="sm" variant="secondary" disabled={!hist.canUndo} onClick={hist.undo}>برگشت (Ctrl+Z)</Button>
        <Button size="sm" variant="secondary" disabled={!hist.canRedo} onClick={hist.redo}>جلو (Ctrl+Shift+Z)</Button>
      </div>
      <div className="ws-card" data-testid="snapshots">
        <div className="ws-card-title">عکس‌های لحظه‌ای</div>
        <p className="ws-hint">حالتِ فعلیِ کار را نگه دارید و هر وقت خواستید به آن برگردید؛ قلمِ تاریخچه هم از آن‌ها رنگ می‌گیرد. با بستنِ صفحه پاک می‌شوند.</p>
        <div className="flex gap-1">
          <input className="u-input" value={snapName} maxLength={40} placeholder="نام (اختیاری)" onChange={(e) => setSnapName(e.target.value)} aria-label="نامِ عکسِ لحظه‌ای" data-testid="snap-name" onKeyDown={(e) => e.key === "Enter" && void takeSnapshot()} />
          <button type="button" className="ws-btn primary" onClick={() => void takeSnapshot()} data-testid="snap-take">عکس بگیر</button>
        </div>
        <ul className="pw-snaps">
          {snaps.map((s) => (
            <li key={s.id} data-snap={s.id}>
              {s.thumb ? <img src={s.thumb} alt="" /> : <span className="pw-snap-ph" />}
              <b>{s.name}</b>
              <span className="pw-snap-btns">
                <button type="button" className="ws-btn" onClick={() => restoreSnapshot(s.id)} data-testid={`snap-restore-${s.id}`}>بازگشت</button>
                <button type="button" className="ws-btn" onClick={() => { setOpts({ histSrc: s.id }); setTool("history"); }} title="این عکس منبعِ قلمِ تاریخچه شود">منبعِ قلم</button>
                <button type="button" className="ws-btn" aria-label="حذف" onClick={() => setSnaps((x) => x.filter((y) => y.id !== s.id))}>🗑</button>
              </span>
            </li>
          ))}
          {!snaps.length && <li className="ws-muted">هنوز عکسی نگرفته‌اید.</li>}
        </ul>
      </div>
      <ActionsCard
        rec={rec} pending={pendingAct} saved={savedActs} err={actErr} busy={actBusy}
        onStart={actionRecord} onStop={actionStop} onDiscard={() => { setRec(null); setPendingAct(null); }}
        onSave={(n) => void actionSave(n)} onPlay={actionPlayP} onRemove={(p) => void actionRemove(p)}
      />
      <ol className="ws-history">
        {hist.entries.map((e, i) => (
          <li key={i}>
            <button type="button" className={`${i === hist.index ? "is-on" : ""} ${i > hist.index ? "is-future" : ""}`} onClick={() => hist.jump(i)}>
              <span>{fa(i)}</span> {e.label}
            </button>
          </li>
        ))}
      </ol>
    </div>
  );

  /**
   * تابع «applyExportPreset»: اعمالِ پیش‌تنظیمِ خروجی.
   * ورودی: pr: (typeof EXPORT_PRESETS)[number].
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setBuildMsg، setStatus.
   */
  const applyExportPreset = (pr: (typeof EXPORT_PRESETS)[number]) => {
    hist.apply(`خروجی: ${pr.title}`, (s) => {
      const t = { ...s.tools };
      if (pr.key === "market") t.crop_format = STORE_FRAME;
      else if (pr.frame) t.crop_format = cropFormatOpParams(normalizeCropFormat(pr.frame));
      return { ...s, tools: t, out: { ...s.out, ...pr.out } };
    });
    setBuildMsg(null);
    setStatus(`«${pr.title}» تنظیم شد: ${pr.help}`);
  };

  const exportTab = (
    <div data-testid="export-tab">
      <div className="ws-card" data-testid="export-presets">
        <div className="ws-card-title">اندازه‌های آماده</div>
        <p className="ws-hint">یک کلیک: قاب و قالبِ فایل و سقفِ حجم برای هر جا تنظیم می‌شود؛ بعدش پایین‌تر هر عددی را می‌توانید عوض کنید.</p>
        <div className="flex flex-wrap gap-1">
          {EXPORT_PRESETS.map((pr) => (
            <button key={pr.key} type="button" className="ws-chip" title={pr.help} onClick={() => applyExportPreset(pr)} data-preset={pr.key}>{pr.title}</button>
          ))}
        </div>
      </div>
      <div className="ws-card">
        <div className="ws-card-title">تنظیماتِ خروجی</div>
        <label className="ws-field">
          <span>قالب</span>
          <Select value={state.out.format} onChange={(e) => hist.apply("قالبِ خروجی", (s) => ({ ...s, out: { ...s.out, format: e.target.value as ProState["out"]["format"] } }))}>
            <option value="jpeg">JPEG</option>
            <option value="png">PNG (شفاف)</option>
            <option value="webp">WebP</option>
          </Select>
        </label>
        <ParamSlider
          p={{ key: "quality", group: "", title: "کیفیت", help: "", min: 40, max: 100, default: 92, step: 1, unit: "" }}
          value={state.out.quality}
          onLive={(v) => hist.live((s) => ({ ...s, out: { ...s.out, quality: v } }))} onEnd={() => hist.end("کیفیت")} onReset={() => hist.apply("کیفیت", (s) => ({ ...s, out: { ...s.out, quality: 92 } }))}
        />
        <label className="ws-field">
          <span>حداکثر حجم (کیلوبایت، ۰ = آزاد)</span>
          <input className="u-input" type="number" min={0} max={20000} step={10} value={state.out.max_kb}
            onChange={(e) => hist.apply("حداکثر حجم", (s) => ({ ...s, out: { ...s.out, max_kb: Math.max(0, Number(e.target.value) || 0) } }))} />
        </label>
        <div className="ws-field">
          <span>ضلعِ بلندتر</span>
          <div className="flex flex-wrap gap-1">
            {[0, 3000, 2400, 1600, 1080].map((n) => (
              <button key={n} type="button" className={chip(state.out.long_edge === n)} onClick={() => hist.apply("اندازهٔ خروجی", (s) => ({ ...s, out: { ...s.out, long_edge: n } }))}>
                {n ? `${fa(n)} px` : "اندازهٔ اصل"}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="ws-card" data-testid="frame-summary">
        <div className="ws-card-title">قاب</div>
        <p className="ws-hint">
          {state.tools.crop_format
            ? <>خروجی در قابِ <b dir="ltr">{fa(frameSpec.Wf)}×{fa(frameSpec.Hf)}</b> پیکسل ساخته می‌شود؛ لایه‌ها نسبت به همین قاب چیده شده‌اند.</>
            : <>قابِ شبکه‌ها انتخاب نشده؛ خروجی هم‌اندازهٔ عکس (پس از برش) است: <b dir="ltr">{fa(frameSpec.Wf)}×{fa(frameSpec.Hf)}</b> پیکسل.</>}
        </p>
        <button type="button" className="ws-chip" onClick={() => setTab("edit")} data-testid="frame-open">تنظیمِ قاب (اندازهٔ شبکه‌ها، مربعِ فروشگاه)</button>
      </div>

      <div className="ws-card" data-testid="build-card">
        <div className="ws-card-title">ساخت (خروجیِ کامل و دقیق)</div>
        {nodeOps.length > 0 && (
          <div className="mb-2">
            <Alert tone={nodeOn ? "info" : "warn"}>
              {nodeOn
                ? `کارهای کیت (${nodeOps.map((o) => tools[o.tool]?.title).join("، ")}) روی ${props.nodeNames.join("، ")} انجام می‌شود؛ بعد لایه‌ها روی سرورِ سایت ترکیب می‌شوند.`
                : `سرورِ پردازش الان خاموش است: ${fa(nodeOps.length)} کار (${nodeOps.map((o) => tools[o.tool]?.title).join("، ")}) در صف می‌ماند. «ساختِ سریع» همین حالا با لغزنده‌های کاملِ کیت (نسخهٔ سرورِ سایت) و لایه‌ها نتیجه می‌دهد.`}
            </Alert>
          </div>
        )}
        <div className="flex flex-wrap gap-2">
          <Button onClick={() => void build(false)} disabled={props.busy} data-testid="build">
            {nodeOps.length && !nodeOn ? "ساخت (در صفِ سرورِ پردازش)" : "ساخت و ذخیره"}
          </Button>
          <Button variant="secondary" onClick={() => void build(true)} disabled={props.busy} data-testid="build-quick" title="لغزنده‌ها + لایه‌ها روی سرورِ سایت، بی‌انتظارِ سرورِ پردازش">
            ساختِ سریع (سرورِ سایت)
          </Button>
        </div>
        {buildMsg && <p className="mt-2 text-sm" style={{ color: "var(--text-2)" }} data-testid="build-msg">{buildMsg}</p>}
        {props.lastEdit && (
          <div className="mt-3 text-sm" data-testid="last-edit">
            <div className="flex flex-wrap items-center gap-2">
              <span>نسخهٔ {fa(props.lastEdit.number)}:</span>
              <Badge tone={props.lastEdit.state === "READY" ? "ok" : props.lastEdit.state === "FAILED" ? "bad" : "info"}>{props.lastEdit.state_label}</Badge>
              {props.lastEdit.size && <span dir="ltr">{fa(props.lastEdit.size[0])}×{fa(props.lastEdit.size[1])}</span>}
            </div>
            {props.lastEdit.active && <p className="text-xs" style={{ color: "var(--warn)" }}>{props.lastEdit.message}</p>}
            {props.lastEdit.state === "FAILED" && <p className="text-xs" style={{ color: "var(--bad)" }}>{props.lastEdit.error}</p>}
            {props.lastEdit.state === "READY" && props.lastEdit.urls.preview && (
              <div className="mt-2">
                <img src={props.lastEdit.urls.preview} alt="نتیجه" className="ws-result" data-testid="last-result" />
                <div className="mt-2 flex flex-wrap gap-2">
                  {props.lastEdit.urls.result && <a href={props.lastEdit.urls.result} download><Button size="sm" variant="secondary">دانلود</Button></a>}
                  <Button size="sm" variant="ghost" onClick={props.onOpenVersions}>قبل/بعد، ذخیره در محصول…</Button>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );

  /**
   * تابع «zoomBtn»: بزرگ‌نماییِ دکمه.
   * ورودی: kind: "fit" | "100" | "in" | "out"، label: string، title: string.
   * خروجی: JSX.
   * اثر جانبی: تغییر state: setZoomCmd.
   */
  const zoomBtn = (kind: "fit" | "100" | "in" | "out", label: string, title: string) => (
    <button type="button" className="ws-btn" title={title} onClick={() => setZoomCmd({ id: Date.now() + Math.random(), kind })} data-zoom={kind}>
      {label}
    </button>
  );

  const exactChip = exactStatus === "ready"
    ? <Badge tone="ok">دقیق (سرورِ پردازش)</Badge>
    : exactStatus === "pending"
      ? <Badge tone="info">فوری · در حال ساختِ دقیق…</Badge>
      : exactStatus === "offline"
        ? <Badge tone="warn" >فوری · سرورِ پردازش خاموش</Badge>
        : exactStatus === "error"
          ? <Badge tone="warn">فوری · پیش‌نمایشِ دقیق ناموفق</Badge>
          : <Badge tone="neutral">فوری</Badge>;

  // ───────────────────────── فهرستِ یگانهٔ دستورها: منوی کامل + جستجوی ابزار (نوبت ۴)
  const hasPageCmds = !!props.onOpenSettings && !!props.onOpenBatch;
  const actionList = useMemo(() => (savedActs ?? []).map((a) => ({ id: a.id, name: a.name })), [savedActs]);
  const menuCmds = useMemo(
    () => buildCommands(TOOLS.map((x) => ({ id: x.id, key: x.key, title: x.title, hint: x.hint })), [...effectCommands(), ...tools11Commands(), ...(hasPageCmds ? pageCommands() : []), ...actionCommands(actionList)]),
    [hasPageCmds, actionList],
  );
  /** تصویرِ مبدأِ فیلتر: ترکیبِ همهٔ لایه‌ها یا فقط لایهٔ فعال (PNG، حداکثر ۳۰۰۰ پیکسل) */
  const fxSource = async (layerOnly: boolean): Promise<Blob> => {
    const api = stageRef.current;
    if (!api) throw new Error("بوم هنوز آماده نیست.");
    let cv: HTMLCanvasElement;
    if (layerOnly && activeLayer && activeLayer.type !== "base") {
      const st = stateRef.current;
      api.engine.render(st, { masks: masks.map, only: new Set([activeLayer.id]) });
      const full = api.readFull();
      api.redraw();
      if (!full) throw new Error("لایه خوانده نشد.");
      cv = document.createElement("canvas");
      cv.width = full.w;
      cv.height = full.h;
      cv.getContext("2d")!.putImageData(new ImageData(new Uint8ClampedArray(full.data), full.w, full.h), 0, 0);
    } else {
      cv = (await gfCanvas()).cv;
    }
    const k = Math.min(1, 3000 / Math.max(cv.width, cv.height));
    if (k < 1) {
      const o = document.createElement("canvas");
      o.width = Math.round(cv.width * k);
      o.height = Math.round(cv.height * k);
      const x = o.getContext("2d")!;
      x.imageSmoothingQuality = "high";
      x.drawImage(cv, 0, 0, o.width, o.height);
      cv = o;
    }
    return toPng(cv);
  };
  /**
   * تابع «fxApplied»: applied جلوه.
   * ورودی: r: FxResult.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setFxOpen، setExtraAssets، setNotice، setTab و 2 مورد دیگر.
   */
  const fxApplied = (r: FxResult) => {
    setFxOpen(null);
    setExtraAssets((e) => (e.some((a) => a.id === r.asset.id) ? e : [...e, r.asset]));
    if (r.kind === "photo") {
      if (props.onNewPhoto) props.onNewPhoto(r.asset);
      else setNotice({ tone: "info", text: `«${r.title}»: عکسِ تازه در کتابخانه ساخته شد (${fa(r.size[0])}×${fa(r.size[1])}).` });
      return;
    }
    const srcLayer = r.hideSource ? activeLayer : null;
    const l = makeImage({ kind: "asset", asset: r.asset.id }, srcLayer ? `${srcLayer.name} · ${r.title}` : r.title);
    l.cx = 0.5;
    l.cy = 0.5;
    l.w = 1;
    l.blend = r.blend;
    l.opacity = r.opacity;
    addLayer(l, `فیلتر: ${r.title}`);
    if (srcLayer) hist.apply("پنهان‌کردنِ لایهٔ اصلی", (s) => ({ ...s, layers: s.layers.map((x) => (x.id === srcLayer.id ? ({ ...x, visible: false } as Layer) : x)) }));
    selection.clear();
    bumpSel();
    stage?.redraw();
    setTab("layers");
    setPanelOpen(true);
    setStatus(`«${r.title}» روی یک لایهٔ تازه اعمال شد؛ لایهٔ زیرین سالم است.`);
  };
  const actId = activeLayer?.id ?? null;
  const host: Host = {
    s: {
      hasActive: !!activeLayer,
      activeType: activeLayer?.type ?? null,
      activeIsBase: activeLayer?.type === "base",
      activeLocked: activeLayer ? effectivelyLocked(state.layers, activeLayer) : false,
      activeHasMask: !!activeLayer?.mask,
      hasSelection: selection.active,
      canUndo: hist.canUndo,
      canRedo: hist.canRedo,
      layerCount: state.layers.length,
      activeIsPaint: isPaintLayer(activeLayer),
      storeFrameOn,
      nodeOn,
      recording: !!rec,
      penPoints: pen.pts.length,
      penClosed: pen.closed,
    },
    pathOp,
    channels: () => setChanOpen(true),
    matting: () => setMattOpen(true),
    brushOp: (op) => {
      if (op === "save") {
        setTool("paint");
        setBrushName("");
      } else if (op === "fromImage") brushFromImage();
      else clearTip();
    },
    fillGradient: () => setGradOpen(true),
    openPsd: () => openPsdFile(),
    actionRecord,
    actionStop,
    actionPlay: (id) => {
      const p = (savedActs ?? []).find((x) => x.id === id);
      if (p) actionPlayP(p);
    },
    tool: (id) => setTool(id as ToolId),
    tab: (x) => {
      setTab(x);
      setPanelOpen(true);
    },
    panelToggle: () => setPanelOpen((v) => !v),
    undo: () => hist.undo(),
    redo: () => hist.redo(),
    zoom: (kind) => setZoomCmd({ id: Date.now(), kind }),
    compare: () => setCompare((c) => (c === "before" ? "off" : "before")),
    helpToggle: () => setHelp((v) => !v),
    build: () => void build(false),
    exportPreset: (key) => {
      const pr = EXPORT_PRESETS.find((x) => x.key === key);
      if (pr) applyExportPreset(pr);
      setTab("export");
      setPanelOpen(true);
    },
    storeFrame: () => toggleStoreFrame(),
    kit: (key) => {
      const tl = tools[key];
      if (!tl) return setNotice({ tone: "info", text: "این ابزار در این نسخهٔ سرورِ پردازش نیست." });
      const title = KIT_TOOLS.find((x) => x.key === key)?.title ?? key;
      setTools(state.tools[key] ? `برداشتنِ ${title}` : title, key, state.tools[key] ? null : defaultsOf(tl));
      setTab("smart");
      setPanelOpen(true);
    },
    rotate: (d) => rotate(d),
    flip: (axis) => hist.apply(axis === "h" ? "قرینهٔ افقی" : "قرینهٔ عمودی", (s) => (axis === "h" ? { ...s, flipH: !s.flipH } : { ...s, flipV: !s.flipV })),
    autoStraighten: () => autoStraighten(),
    quickAuto: () => quickAuto(),
    addText: () => actions.addText(),
    addShape: (k) => actions.addShape(k),
    pickImage: () => {
      const inp = document.createElement("input");
      inp.type = "file";
      inp.accept = "image/*";
      inp.onchange = () => {
        const f = inp.files?.[0];
        if (f) void actions.uploadImage(f);
      };
      inp.click();
    },
    addLogo: () => actions.addLogo(),
    addAdjust: () => actions.addAdjust(),
    addRetouch: () => actions.addRetouch(),
    addWatermark: () => actions.addWatermark(),
    duplicate: () => actId && actions.duplicate(actId),
    remove: () => actId && actions.remove(actId),
    mergeDown: () => {
      if (actId) void actions.mergeDown(actId);
    },
    mergeVisible: () => void mergeVisible(),
    group: () => {
      if (actId) actions.group(actId);
    },
    ungroup: () => actId && actions.ungroup(actId),
    newGroup: () => actions.newGroup(),
    toggleClip: () => actId && actions.toggleClip(actId),
    move: (where) => {
      if (!actId) return;
      if (where === "up") return actions.moveSibling(actId, 1);
      if (where === "down") return actions.moveSibling(actId, -1);
      const sibs = siblingsOf(state.layers, actId);
      actions.moveLayer(actId, (activeLayer && "parent" in activeLayer ? activeLayer.parent ?? null : null), where === "top" ? sibs.length - 1 : 0);
    },
    addMask: (kind) => actId && actions.addMask(actId, kind),
    removeMask: () => actId && actions.removeMask(actId),
    maskFromSelection: () => actId && actions.maskFromSelection(actId),
    paintMask: () => actId && actions.paintMask(actId),
    exportAs: (fmt, mode) => void exportAs(fmt, mode),
    newPaint: () => {
      newPaintLayer();
      setTool("paint");
      setTab("layers");
    },
    textFlag: (k) => {
      if (!actId) return;
      const lab = { underline: "زیرخط", strike: "خط‌خوردگی", caps: "حروفِ بزرگ", vertical: "متنِ عمودی", justify: "ترازِ دوطرفه" }[k];
      hist.apply(lab, (s) => ({ ...s, layers: s.layers.map((l) => (l.id === actId && l.type === "text" ? ({ ...l, [k]: !l[k], ...(k === "caps" || k === "vertical" || k === "justify" ? { lines: undefined } : {}) } as Layer) : l)) }));
    },
    textPath: (on) => {
      if (actId) actions.textPath(actId, on);
    },
    textWarp: (style) => {
      if (!actId) return;
      hist.apply("خمیدگیِ متن", (s) => ({ ...s, layers: s.layers.map((l) => (l.id === actId && l.type === "text" ? ({ ...l, warp: style ? { style, amount: l.warp?.amount || 0.5 } : null } as Layer) : l)) }));
    },
    fillPaint: () => fillPaintLayer(),
    clearPaint: () => clearPaintLayer(),
    snapshotNew: () => void takeSnapshot(),
    selOp: (op) => setAmountOp(op),
    selReselect: () => {
      if (!lastSel.current) return setNotice({ tone: "info", text: "انتخابی برای بازگرداندن نیست (اول یک انتخاب بکشید و برش دارید)." });
      selection.setCanvas(lastSel.current);
      bumpSel();
      stage?.redraw();
    },
    selSave: () => {
      const c = selection.snapshot();
      if (!c) return setNotice({ tone: "info", text: "اول ناحیه‌ای را انتخاب کنید." });
      const n = savedSels.current.length + 1;
      savedSels.current = [...savedSels.current, { id: nid(), name: `انتخابِ ${fa(n)}`, canvas: c }].slice(-8);
      setStatus(`انتخاب ذخیره شد («انتخابِ ${fa(n)}»)؛ از منوی انتخاب ‹ بارگذاری برمی‌گردد.`);
    },
    selLoad: () => setSavedOpen(true),
    colorRange: () => setCrOpen(true),
    selAll: () => selAll(),
    selClear: () => selClear(),
    selInvert: () => selInvert(),
    selFeather: () => selApplyFeather(),
    pickSubject: () => void pickSubject(),
    adjustFromSelection: () => adjustFromSelection(),
    settings: (t) => props.onOpenSettings?.(t),
    batch: () => props.onOpenBatch?.(),
    effect: (id) => setFxOpen(id),
    extra: {
      shapeLibrary: () => setShapeOpen(true),
      flatten: () => void flattenImage(),
      layerCopy: () => copyLayer(),
      layerPaste: () => pasteLayer(),
      layerLabel: (c) => setLabelOf((c as LayerLabel | null) ?? null),
      layerLink: () => linkWithBelow(),
      layerUnlink: () => unlinkLayer(),
      rasterize: () => void rasterizeLayer(),
      typeMask: () => void textToSelection(),
      textInShape: () => textInShape(),
      selTransform: () => openXform(),
      styles: () => setStyleOpen(true),
      multi: (m) => setMultiMode(m as MultiMode),
      colorTool: (m) => setColorMode(m as ColorMode),
      selectAuto: (k) => void selectAuto(k as "sky" | "focus"),
      warpMesh: () => openWarp("mesh"),
      warpPuppet: () => openWarp("puppet"),
      fillOpacity: () => openFill(),
      alignLayers: () => setAlignOpen(true),
      xformAgain: () => xformAgain(false),
      xformDup: () => xformAgain(true),
      compSave: () => compSave(),
      compNext: () => compNext(),
      rulers: () => setRulers(!rulers),
      guidesCenter: () => guidesAdd([0.5]),
      guidesThirds: () => guidesAdd([1 / 3, 2 / 3]),
      guidesShow: () => setShowGuides((v) => !v),
      guidesClear: () => hist.apply("پاک‌کردنِ راهنماها", (s) => ({ ...s, guides: { x: [], y: [] } })),
      rotRight: () => setOpts({ viewRot: ((optsRef.current.viewRot + 15 + 180) % 360) - 180 }),
      rotLeft: () => setOpts({ viewRot: ((optsRef.current.viewRot - 15 + 540) % 360) - 180 }),
      rotReset: () => setOpts({ viewRot: 0 }),
    },
  };
  hostRef.current = host;

  // ───────────────────────── دورِ ۱۱
  const readComposite = (): Rgba | null => {
    const api = stageRef.current;
    const full = api?.readFull();
    return full ? { data: new Uint8ClampedArray(full.data), w: full.w, h: full.h } : null;
  };
  /** تصویرِ هم‌اندازهٔ بوم ⇒ لایهٔ نقاشیِ تازه؛ `replaces` = لایه‌ای که جایش را می‌گیرد (پنهان می‌شود). یک گامِ تاریخچه */
  const addResultLayer = (img: Rgba, label: string, replaces: Layer | null = null) => {
    if (paints.w <= 1) {
      const z = paintSize();
      paints.setSize(z.w, z.h);
    }
    const pid = nid();
    const cv = paints.create(pid);
    const tmp = document.createElement("canvas");
    tmp.width = img.w;
    tmp.height = img.h;
    tmp.getContext("2d")!.putImageData(new ImageData(new Uint8ClampedArray(img.data), img.w, img.h), 0, 0);
    cv.getContext("2d", { willReadFrequently: true })!.drawImage(tmp, 0, 0, cv.width, cv.height);
    paints.touch(pid);
    paints.snapshot(pid, 1);
    const l = makePaintLayer(pid, replaces ? `${replaces.name} · ${label}`.slice(0, 60) : label);
    (l as unknown as { src: { rev: number } }).src.rev = 1;
    if (replaces) {
      l.opacity = replaces.opacity;
      l.blend = replaces.blend;
      (l as Layer & { parent?: string | null }).parent = (replaces as { parent?: string | null }).parent ?? null;
      (l as Layer & { clip?: boolean }).clip = !!(replaces as { clip?: boolean }).clip;
      // ماسکِ لایهٔ اصلی روی نتیجه هم می‌ماند (ماسکِ نقاشی‌شده رونوشت می‌شود)
      if (replaces.mask?.type === "paint") {
        const nm = nid();
        masks.copy(replaces.mask.id, nm);
        l.mask = { ...replaces.mask, id: nm, rev: 0 };
      } else if (replaces.mask) l.mask = JSON.parse(JSON.stringify(replaces.mask));
    }
    hist.apply(label, (s) => {
      if (!replaces) return { ...s, layers: [...s.layers, l] };
      const i = s.layers.findIndex((x) => x.id === replaces.id);
      const arr = s.layers.map((x) => (x.id === replaces.id ? ({ ...x, visible: false } as Layer) : x));
      arr.splice(i + 1, 0, l);
      return { ...s, layers: canonical(arr) };
    });
    setActiveId(l.id);
    stage?.redraw();
  };
  const replaceLayer = (layer: Layer | null, img: Rgba, label: string) => addResultLayer(img, label, layer);
  const env11: Env11 = {
    tool, opts, setOpts, selection, onSelection: () => { bumpSel(); stage?.redraw(); }, pen, onPen: bumpPen, paints, ensurePaint,
    commitPaint, commitOverlay: (img, label) => addResultLayer(img, label), read: readComposite, state,
    live: hist.live, end: hist.end, status: setStatus, setBusy: setBusyOp, error: (text) => setNotice({ tone: "bad", text }),
    rulers, guidesShown: showGuides, bump: () => setT11Ver((v) => v + 1),
  };
  t11.current!.env = env11;
  const objectLayer = () => {
    const l = stateRef.current.layers.find((x) => x.id === activeIdRef.current);
    return l && (l.type === "image" || l.type === "text" || l.type === "shape") ? l : null;
  };
  const openWarp = (mode: "mesh" | "puppet") => {
    const l = objectLayer();
    if (l) {
      const r = renderLayerAlone(l);
      if (!r) return setNotice({ tone: "bad", text: "لایه خوانده نشد." });
      const alpha = { w: r.w, h: r.h, data: new Uint8Array(r.w * r.h) };
      for (let i = 0; i < alpha.data.length; i++) alpha.data[i] = r.data[i * 4 + 3];
      const b = maskBounds(alpha, 8);
      if (!b) return setNotice({ tone: "info", text: "این لایه چیزی برای خم‌کردن ندارد." });
      setWarp({ mode, source: r, box: b, keep: false, layer: l });
      return;
    }
    const img = readComposite();
    if (!img) return setNotice({ tone: "bad", text: "بوم هنوز آماده نیست." });
    const m = t11.current!.selectionMask();
    setWarp({ mode, source: img, box: (m && maskBounds(m, 128)) || { x0: 0, y0: 0, x1: img.w, y1: img.h }, keep: true, layer: null });
  };
  const openFill = () => {
    const l = objectLayer();
    if (!l) return setNotice({ tone: "info", text: "اول یک لایهٔ تصویر، متن یا شکل را انتخاب کنید." });
    const bare = { ...l, fx: null, ...(l.type === "shape" ? { stroke: null } : l.type === "text" ? { stroke: null, shadow: null, box: null } : {}) } as Layer;
    const full = renderLayerAlone(l);
    // رندرِ «بی‌سبک» باید همان لایه را با همان شناسه ببیند
    const content = renderLayerAlone(bare);
    if (!full || !content) return setNotice({ tone: "bad", text: "لایه خوانده نشد." });
    setFillDlg({ full, content, layer: l });
  };
  const alignItems = () => state.layers.filter((l) => (l.type === "image" || l.type === "text" || l.type === "shape") && !isPaintLayer(l) && !(l.type === "text" && l.tile) && l.visible && !effectivelyLocked(state.layers, l)).map((l) => ({ id: l.id, name: l.name }));
  const doAlign = (ids: string[], kind: AlignKind, ref: "layers" | "canvas") => {
    const spec = stage?.frame() ?? frameSpec;
    const asp = spec.Wf / spec.Hf;
    const boxes = stateRef.current.layers.filter((l) => ids.includes(l.id)).flatMap((l) => {
      const sz = stage?.layerSize(l);
      if (!sz || !("cx" in l)) return [];
      const a = ((("rot" in l ? l.rot : 0) || 0) * Math.PI) / 180;
      const hx = (Math.abs(sz.w * Math.cos(a)) + Math.abs(sz.h * Math.sin(a))) / 2;
      const hy = ((Math.abs(sz.w * Math.sin(a)) + Math.abs(sz.h * Math.cos(a))) / 2) * asp;
      return [{ id: l.id, x0: l.cx - hx, x1: l.cx + hx, y0: l.cy - hy, y1: l.cy + hy }];
    });
    const d = alignBoxes(boxes, kind, ref);
    hist.apply("تراز و پخشِ لایه‌ها", (s) => ({ ...s, layers: s.layers.map((l) => (d[l.id] && "cx" in l ? ({ ...l, cx: +(l.cx + d[l.id][0]).toFixed(5), cy: +(l.cy + d[l.id][1]).toFixed(5) } as Layer) : l)) }));
  };
  const xformAgain = (copy: boolean) => {
    const t = lastXform.current;
    const l = objectLayer();
    if (!t) return setNotice({ tone: "info", text: "هنوز تبدیلی انجام نشده؛ اول یک لایه را جابه‌جا، بزرگ/کوچک یا بچرخانید." });
    if (!l || effectivelyLocked(stateRef.current.layers, l)) return setNotice({ tone: "info", text: "اول یک لایهٔ بازِ تصویر، متن یا شکل را انتخاب کنید." });
    if (!copy) return hist.apply("تبدیلِ دوباره", (s) => ({ ...s, layers: s.layers.map((x) => (x.id === l.id ? applyXformTo(x, t) : x)) }));
    const dup = JSON.parse(JSON.stringify(l)) as Layer;
    dup.id = nid();
    dup.name = `${l.name} کپی`.slice(0, 60);
    if (dup.mask?.type === "paint") {
      const nm = nid();
      masks.copy(dup.mask.id, nm);
      dup.mask = { ...dup.mask, id: nm, rev: 0 };
    }
    if (isPaintLayer(dup)) {
      const np = nid();
      paints.copy(dup.src.id, np);
      (dup as Layer & { src: unknown }).src = { kind: "paint", id: np, rev: 0 };
    }
    const moved = applyXformTo(dup, t);
    hist.apply("رونوشت و تبدیلِ دوباره", (s) => {
      const arr = [...s.layers];
      arr.splice(s.layers.findIndex((x) => x.id === l.id) + 1, 0, moved);
      return { ...s, layers: canonical(arr) };
    });
    setActiveId(moved.id);
  };
  const compSave = () => {
    const n = (stateRef.current.comps ?? []).length;
    if (n >= 20) return setNotice({ tone: "info", text: "بیشتر از ۲۰ ترکیب نمی‌شود." });
    hist.apply("ذخیرهٔ ترکیبِ لایه", (s) => ({ ...s, comps: [...(s.comps ?? []), captureComp(s, nid(), `ترکیبِ ${fa(n + 1)}`)] }));
    setTab("layers");
    setPanelOpen(true);
  };
  const compApply = (c: LayerComp) => {
    compAt.current = (stateRef.current.comps ?? []).findIndex((x) => x.id === c.id);
    hist.apply(`ترکیب: ${c.name}`, (s) => applyComp(s, c));
  };
  const compNext = () => {
    const list = stateRef.current.comps ?? [];
    if (!list.length) return setNotice({ tone: "info", text: "هنوز ترکیبی ذخیره نشده (لایه ‹ ذخیرهٔ ترکیبِ لایه)." });
    compApply(list[(compAt.current + 1) % list.length]);
  };
  const guidesAdd = (at: number[]) => {
    setShowGuides(true);
    hist.apply("خطِ راهنما", (s) => ({ ...s, guides: at.reduce((g, v) => addGuide(addGuide(g, "x", v), "y", v), s.guides ?? { x: [], y: [] }) }));
  };
  /** همهٔ لایه‌های تصویر/متن/شکلِ دیده‌شدهٔ سطحِ بالا ⇒ یک لایهٔ تصویری (مثلِ ادغامِ دیده‌شده‌ها) */
  const mergeVisible = async () => {
    const st = stateRef.current;
    const ids = st.layers.filter((l) => l.type !== "base" && l.visible && !l.parent && (l.type === "image" || l.type === "text" || l.type === "shape")).map((l) => l.id);
    const api = stageRef.current;
    if (!api || ids.length < 2) return setNotice({ tone: "info", text: "برای ادغام دست‌کم دو لایهٔ دیده‌شدهٔ تصویر، متن یا شکل لازم است." });
    setBusyOp("ادغامِ لایه‌ها…");
    try {
      api.engine.render(st, { masks: masks.map, only: new Set(ids) });
      const full = api.readFull();
      api.redraw();
      if (!full) return;
      const { data, w, h } = full;
      let x0 = w, y0 = h, x1 = -1, y1 = -1;
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (data[(y * w + x) * 4 + 3] > 2) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
      if (x1 < 0) return setNotice({ tone: "info", text: "لایه‌ها چیزی نمی‌کشند؛ ادغام انجام نشد." });
      const bw = x1 - x0 + 1, bh = y1 - y0 + 1;
      const cv = document.createElement("canvas");
      cv.width = bw;
      cv.height = bh;
      const sub = new ImageData(bw, bh);
      for (let y = 0; y < bh; y++) sub.data.set(data.subarray(((y + y0) * w + x0) * 4, ((y + y0) * w + x0 + bw) * 4), y * bw * 4);
      cv.getContext("2d")!.putImageData(sub, 0, 0);
      const blob = await new Promise<Blob | null>((r) => cv.toBlob(r, "image/png"));
      if (!blob) return;
      const res = await photoApi.upload(storeId, [new File([blob], `merged-${nid()}.png`, { type: "image/png" })]);
      const a = res.assets[0];
      if (!a) throw new Error(res.errors[0] ?? "آپلود نشد.");
      setExtraAssets((e) => [...e, a]);
      const nl = makeImage({ kind: "asset", asset: a.id }, "لایه‌های ادغام‌شده");
      nl.w = bw / w;
      nl.cx = (x0 + bw / 2) / w;
      nl.cy = (y0 + bh / 2) / h;
      const gone = new Set(ids);
      for (const l of st.layers) if (gone.has(l.id) && l.mask?.type === "paint") masks.remove(l.mask.id);
      hist.apply("ادغامِ لایه‌های دیده‌شده", (s) => {
        const first = Math.max(0, s.layers.findIndex((l) => gone.has(l.id)));
        const arr = s.layers.filter((l) => !gone.has(l.id));
        arr.splice(Math.min(first, arr.length), 0, nl);
        return { ...s, layers: arr };
      });
      setActiveId(nl.id);
    } catch (e) {
      setNotice({ tone: "bad", text: e instanceof Error ? e.message : "ادغام نشد." });
    } finally {
      setBusyOp("");
    }
  };
  // ───────────────────────── دورِ ۸: شکل‌های آماده، تخت‌کردن، رونوشت/چسباندن، برچسب/پیوند، تبدیل به تصویر، ماسکِ متن، متن داخلِ شکل، تبدیلِ انتخاب
  /**
   * تابع «addLibShape»: افزودنِ شکلِ lib.
   * ورودی: id: string، o: { sides: number; inner: number }.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setShapeOpen، setTool، setTab.
   */
  const addLibShape = (id: string, o: { sides: number; inner: number }) => {
    const b = buildShape(id, o);
    const def = SHAPES.find((s) => s.id === id);
    if (!b || !def) return;
    const w = 0.3;
    const l = makePathShape(b.path, { cx: 0.5, cy: 0.5, w, h: Math.min(1.2, w * b.aspect) });
    l.name = def.title;
    l.fill = { type: "solid", color: "#e11d48", opacity: 1 };
    addLayer(l, `شکلِ «${def.title}»`);
    setShapeOpen(false);
    setTool("move");
    setTab("layers");
  };
  /** همهٔ لایه‌ها ⇒ یک تصویرِ تازه در کتابخانه (تخت‌کردن)؛ عکسِ فعلی و لایه‌هایش دست‌نخورده می‌مانند */
  const flattenImage = async () => {
    setBusyOp("تخت‌کردنِ لایه‌ها…");
    try {
      const cv = await renderStateCanvas(JSON.parse(JSON.stringify(stateRef.current)) as ProState);
      if (!cv) throw new Error("ترکیبِ تصویر هنوز آماده نیست؛ چند لحظه بعد دوباره امتحان کنید.");
      const blob = await new Promise<Blob | null>((r) => cv.toBlob(r, "image/png"));
      if (!blob) throw new Error("ساختنِ فایل ممکن نشد.");
      const res = await photoApi.upload(storeId, [new File([blob], `flat-${nid()}.png`, { type: "image/png" })]);
      const a = res.assets[0];
      if (!a) throw new Error(res.errors[0] ?? "آپلود نشد.");
      setNotice({ tone: "info", text: `«${a.title}» (همهٔ لایه‌ها در یک تصویر) ساخته شد و باز می‌شود؛ عکسِ قبلی با لایه‌هایش سر جایش است.` });
      props.onNewPhoto?.(a);
    } catch (e) {
      setNotice({ tone: "bad", text: errorMessage(e) });
    } finally {
      setBusyOp("");
    }
  };
  /**
   * تابع «copyLayer»: رونوشتِ لایه.
   * خروجی: نتیجهٔ setNotice().
   * اثر جانبی: تغییر state: setNotice، setStatus.
   */
  const copyLayer = () => {
    const st = stateRef.current;
    const l = st.layers.find((x) => x.id === activeIdRef.current);
    if (!l || l.type === "base") return setNotice({ tone: "info", text: "اول یک لایه (غیر از «عکس») را انتخاب کنید." });
    const { clones, map } = cloneSubtree(st.layers, l.id, nid);
    LAYER_CLIPBOARD = { layers: clones, top: map.get(l.id)! };
    setStatus(`«${l.name}» رونوشت شد؛ از منوی لایه ‹ چسباندنِ لایه (در همین عکس یا عکسِ دیگر)`);
  };
  /**
   * تابع «pasteLayer»: paste لایه.
   * خروجی: نتیجهٔ setNotice().
   * اثر جانبی: تغییر state: setNotice، setActiveId، setTab.
   */
  const pasteLayer = () => {
    const clip = LAYER_CLIPBOARD;
    if (!clip || !clip.layers.length) return setNotice({ tone: "info", text: "چیزی رونوشت نشده است؛ اول یک لایه را رونوشت کنید." });
    const { clones, map } = cloneSubtree(clip.layers, clip.top, nid);
    const topId = map.get(clip.top)!;
    const keep: Layer[] = [];
    let dropped = 0;
    for (const c of clones) {
      if (c.id === topId) delete (c as { parent?: string | null }).parent;
      if ("cx" in c) {
        c.cx = Math.min(0.98, c.cx + 0.03);
        c.cy = Math.min(0.98, c.cy + 0.03);
      }
      if (isPaintLayer(c)) {
        if (!paints.map.has(c.src.id)) {
          dropped++;
          continue;
        }
        const np = nid();
        paints.copy(c.src.id, np);
        (c as Layer & { src: unknown }).src = { kind: "paint", id: np, rev: 0 };
      }
      if (c.mask && c.mask.type === "paint") {
        if (masks.map.has(c.mask.id)) {
          const nm = nid();
          masks.copy(c.mask.id, nm);
          c.mask = { ...c.mask, id: nm, rev: 0 };
        } else c.mask = null;
      }
      keep.push(c);
    }
    if (!keep.some((c) => c.id === topId)) return setNotice({ tone: "info", text: "لایهٔ نقاشی فقط در همان عکس چسبانده می‌شود؛ برای عکسِ دیگر از «تخت‌کردن» یا «ادغام» استفاده کنید." });
    const at = activeIdRef.current;
    hist.apply("چسباندنِ لایه", (s) => {
      const i = at ? s.layers.findIndex((x) => x.id === at) : s.layers.length - 1;
      const arr = [...s.layers];
      arr.splice(i + 1, 0, ...keep);
      return { ...s, layers: canonical(arr) };
    });
    setActiveId(topId);
    setTab("layers");
    if (dropped) setNotice({ tone: "info", text: "لایه‌ی نقاشی‌ایِ زیرمجموعه فقط در همان عکس چسبانده می‌شود و کنار گذاشته شد." });
  };
  /**
   * تابع «setLabelOf»: تنظیمِ برچسب.
   * ورودی: c: LayerLabel | null.
   * خروجی: نتیجهٔ setNotice().
   * اثر جانبی: تغییر state: setNotice.
   */
  const setLabelOf = (c: LayerLabel | null) => {
    const id = activeIdRef.current;
    const l = stateRef.current.layers.find((x) => x.id === id);
    if (!id || !l) return setNotice({ tone: "info", text: "اول یک لایه را انتخاب کنید." });
    hist.apply(c ? "برچسبِ رنگیِ لایه" : "برداشتنِ برچسب", (s) => ({ ...s, layers: s.layers.map((x) => (x.id === id ? ({ ...x, label: c ?? undefined } as Layer) : x)) }));
  };
  /**
   * تابع «linkWithBelow»: پیوند با below.
   * خروجی: نتیجهٔ setNotice().
   * اثر جانبی: تغییر state: setNotice، setStatus.
   */
  const linkWithBelow = () => {
    const id = activeIdRef.current;
    const st = stateRef.current;
    if (!id) return setNotice({ tone: "info", text: "اول یک لایه را انتخاب کنید." });
    const sibs = siblingsOf(st.layers, id);
    const below = sibs[sibs.findIndex((l) => l.id === id) - 1];
    if (!below || below.type === "base") return setNotice({ tone: "info", text: "لایهٔ زیرینِ قابلِ پیوند پیدا نشد (لایهٔ «عکس» پیوند نمی‌شود)." });
    const lk = (below as { link?: string }).link || (st.layers.find((l) => l.id === id) as { link?: string } | undefined)?.link || `k${nid()}`;
    hist.apply("پیوندِ لایه‌ها", (s) => ({ ...s, layers: s.layers.map((l) => (l.id === id || l.id === below.id ? ({ ...l, link: lk } as Layer) : l)) }));
    setStatus("دو لایه پیوند شدند؛ کشیدنِ یکی هر دو را با هم می‌برد");
  };
  /**
   * تابع «unlinkLayer»: unlink لایه.
   * خروجی: نتیجهٔ setNotice().
   * اثر جانبی: تغییر state: setNotice.
   */
  const unlinkLayer = () => {
    const id = activeIdRef.current;
    const l = stateRef.current.layers.find((x) => x.id === id) as (Layer & { link?: string }) | undefined;
    if (!id || !l?.link) return setNotice({ tone: "info", text: "این لایه پیوند ندارد." });
    const lk = l.link;
    hist.apply("قطعِ پیوند", (s) => {
      const layers = s.layers.map((x) => (x.id === id ? ({ ...x, link: undefined } as Layer) : x));
      const left = layers.filter((x) => (x as { link?: string }).link === lk);
      return { ...s, layers: left.length === 1 ? layers.map((x) => ((x as { link?: string }).link === lk ? ({ ...x, link: undefined } as Layer) : x)) : layers };
    });
  };
  /** یک لایهٔ متن/شکل را بدونِ پیدایی/ترکیب/ماسک رندر می‌کند ⇒ پیکسل‌های RGBA کلِ بوم (یا null) */
  const renderLayerAlone = (l: Layer): { data: Uint8ClampedArray; w: number; h: number } | null => {
    const api = stageRef.current;
    if (!api) return null;
    const st = stateRef.current;
    const bare = { ...l, opacity: 1, blend: "normal", mask: null, clip: false, visible: true } as Layer;
    const st2: ProState = { ...st, layers: st.layers.map((x) => (x.id === l.id ? bare : x)) };
    api.engine.render(st2, { masks: masks.map, only: new Set([l.id]) });
    const full = api.readFull();
    api.redraw();
    return full ? { data: full.data as Uint8ClampedArray, w: full.w, h: full.h } : null;
  };
  /** لایهٔ متن/شکل ⇒ لایهٔ تصویریِ پیکسلی (همان جا، با همان پیدایی/ترکیب/ماسک) */
  const rasterizeLayer = async () => {
    const st = stateRef.current;
    const l = st.layers.find((x) => x.id === activeIdRef.current);
    if (!l || (l.type !== "text" && l.type !== "shape")) return setNotice({ tone: "info", text: "فقط لایهٔ متن یا شکل را می‌شود به تصویر تبدیل کرد." });
    if (effectivelyLocked(st.layers, l)) return setNotice({ tone: "info", text: "لایه قفل است." });
    setBusyOp("تبدیل به تصویر…");
    try {
      const full = renderLayerAlone(l);
      if (!full) throw new Error("رندرِ لایه آماده نیست.");
      const { data, w, h } = full;
      let x0 = w, y0 = h, x1 = -1, y1 = -1;
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (data[(y * w + x) * 4 + 3] > 2) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
      if (x1 < 0) throw new Error("لایه چیزی نمی‌کشد (خالی است).");
      const bw = x1 - x0 + 1;
      const bh = y1 - y0 + 1;
      const cv = document.createElement("canvas");
      cv.width = bw;
      cv.height = bh;
      const sub = new ImageData(bw, bh);
      for (let y = 0; y < bh; y++) sub.data.set(data.subarray(((y + y0) * w + x0) * 4, ((y + y0) * w + x0 + bw) * 4), y * bw * 4);
      cv.getContext("2d")!.putImageData(sub, 0, 0);
      const blob = await new Promise<Blob | null>((r) => cv.toBlob(r, "image/png"));
      if (!blob) throw new Error("ساختنِ فایل ممکن نشد.");
      const res = await photoApi.upload(storeId, [new File([blob], `raster-${nid()}.png`, { type: "image/png" })]);
      const a = res.assets[0];
      if (!a) throw new Error(res.errors[0] ?? "آپلود نشد.");
      setExtraAssets((e) => [...e, a]);
      const nl = makeImage({ kind: "asset", asset: a.id }, `${l.name} (تصویر)`);
      nl.w = bw / w;
      nl.cx = (x0 + bw / 2) / w;
      nl.cy = (y0 + bh / 2) / h;
      nl.opacity = l.opacity;
      nl.blend = l.blend;
      nl.mask = l.mask;
      nl.visible = l.visible;
      if (l.parent) nl.parent = l.parent;
      if (l.clip) nl.clip = true;
      if (l.label) nl.label = l.label;
      hist.apply("تبدیل به تصویر", (s) => ({ ...s, layers: s.layers.map((x) => (x.id === l.id ? nl : x)) }));
      setActiveId(nl.id);
    } catch (e) {
      setNotice({ tone: "bad", text: errorMessage(e) });
    } finally {
      setBusyOp("");
    }
  };
  /** «ماسکِ متن»: شکلِ حرف‌های لایهٔ متنِ فعال ⇒ انتخاب */
  const textToSelection = async () => {
    const l = stateRef.current.layers.find((x) => x.id === activeIdRef.current);
    if (!l || (l.type !== "text" && l.type !== "shape")) return setNotice({ tone: "info", text: "اول یک لایهٔ متن (یا شکل) را انتخاب کنید." });
    const full = renderLayerAlone(l);
    if (!full) return setNotice({ tone: "bad", text: "رندرِ لایه آماده نیست." });
    const { data, w, h } = full;
    const g = new ImageData(w, h);
    let any = false;
    for (let i = 0; i < w * h; i++) {
      const a = data[i * 4 + 3];
      if (a > 8) any = true;
      g.data[i * 4] = g.data[i * 4 + 1] = g.data[i * 4 + 2] = a;
      g.data[i * 4 + 3] = 255;
    }
    if (!any) return setNotice({ tone: "info", text: "لایه چیزی نمی‌کشد." });
    const cv = document.createElement("canvas");
    cv.width = w;
    cv.height = h;
    cv.getContext("2d")!.putImageData(g, 0, 0);
    selection.fromImage(cv, "new");
    bumpSel();
    stage?.redraw();
    setStatus(`شکلِ «${l.name}» انتخاب شد؛ حالا لایهٔ تنظیم یا ماسک بسازید`);
  };
  /** «متن داخلِ شکل»: متنِ فعال را وسطِ نزدیک‌ترین شکلِ زیرش می‌گذارد و پهنای خط‌ها را به اندازهٔ داخلِ شکل می‌گیرد */
  const textInShape = () => {
    const st = stateRef.current;
    const i = st.layers.findIndex((x) => x.id === activeIdRef.current);
    const t = st.layers[i];
    if (!t || t.type !== "text") return setNotice({ tone: "info", text: "اول لایهٔ متن را انتخاب کنید (شکل باید زیرِ آن باشد)." });
    const sh = [...st.layers.slice(0, i)].reverse().find((x) => x.type === "shape" && x.visible);
    if (!sh || sh.type !== "shape") return setNotice({ tone: "info", text: "زیرِ این متن شکلی نیست؛ اول یک شکل بسازید و متن را بالاتر از آن بگذارید." });
    const f = sh.shape === "ellipse" ? 0.68 : sh.shape === "path" ? 0.74 : 0.86;
    const id = t.id;
    hist.apply("متن داخلِ شکل", (s) => ({
      ...s,
      layers: s.layers.map((x) => (x.id === id && x.type === "text" ? ({ ...x, cx: sh.cx, cy: sh.cy, rot: sh.rot, width: +(Math.max(0.05, sh.w * f)).toFixed(4), align: "center", lines: undefined } as Layer) : x)),
    }));
    setStatus("متن داخلِ شکل جا گرفت؛ اندازهٔ قلم را از زبانهٔ لایه‌ها تنظیم کنید");
  };
  /** «انتخابِ آسمان» و «ناحیهٔ تمرکز»: ماسکِ سبک از سرورِ سایت ⇒ انتخاب */
  const selectAuto = async (kind: "sky" | "focus") => {
    setBusyOp(kind === "sky" ? "انتخابِ آسمان…" : "یافتنِ ناحیهٔ تمرکز…");
    try {
      const blob = await proApi.selectAuto(storeId, asset.id, kind);
      const url = URL.createObjectURL(blob);
      try {
        const img = await loadImg(url);
        selection.fromImage(stage?.warpToCanvas(img) ?? img, "new");
      } finally {
        URL.revokeObjectURL(url);
      }
      bumpSel();
      stage?.redraw();
      setStatus(kind === "sky" ? "آسمان انتخاب شد (روشِ سبک؛ لبه‌ها را با «نرمیِ لبه» یا «هموارسازی» اصلاح کنید)" : "ناحیهٔ تیز (تمرکز) انتخاب شد");
    } catch (e) {
      setNotice({ tone: "bad", text: errorMessage(e) });
    } finally {
      setBusyOp("");
    }
  };
  /**
   * تابع «openXform»: بازکردنِ تبدیل.
   * خروجی: نتیجهٔ setNotice().
   * اثر جانبی: تغییر state: setNotice، setXformOpen.
   */
  const openXform = () => {
    const snap = selection.snapshot();
    if (!snap) return setNotice({ tone: "info", text: "اول ناحیه‌ای را انتخاب کنید." });
    xformBase.current = snap;
    setXformOpen(true);
  };
  /**
   * تابع «previewXform»: پیش‌نمایشِ تبدیل.
   * ورودی: t: SelXform.
   * خروجی: بدون مقدار.
   */
  const previewXform = (t: SelXform) => {
    const base = xformBase.current;
    if (!base) return;
    const c = transformSelection(base, t);
    if (c) {
      selection.setCanvas(c);
      bumpSel();
      stage?.redraw();
    }
  };
  /**
   * تابع «cancelXform»: لغوی تبدیل.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setXformOpen.
   */
  const cancelXform = () => {
    const base = xformBase.current;
    if (base) selection.setCanvas(base);
    xformBase.current = null;
    setXformOpen(false);
    bumpSel();
    stage?.redraw();
  };
  /**
   * تابع «applyXform»: اعمالِ تبدیل.
   * ورودی: t: SelXform.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setXformOpen، setStatus.
   */
  const applyXform = (t: SelXform) => {
    previewXform(t);
    xformBase.current = null;
    setXformOpen(false);
    setStatus("ناحیهٔ انتخاب تبدیل شد");
  };
  /** «بازکردنِ فایلِ لایه‌دار (PSD)» (دورِ ۸): فایل ⇒ سرور ⇒ عکسِ تازه با لایه‌ها ⇒ باز می‌شود */
  const openPsdFile = () => {
    const inp = document.createElement("input");
    inp.type = "file";
    inp.accept = ".psd,image/vnd.adobe.photoshop";
    inp.onchange = async () => {
      const f = inp.files?.[0];
      if (!f) return;
      setBusyOp("در حالِ خواندنِ فایلِ PSD…");
      try {
        const r = await proApi.importPsd(storeId, f);
        setNotice({ tone: "info", text: `«${r.asset.title}» ساخته شد${r.layers ? ` با ${fa(r.layers)} لایه` : ""}${r.notes.length ? " — " + r.notes.join("؛ ") : ""}` });
        if (props.onNewPhoto) props.onNewPhoto(r.asset);
      } catch (e) {
        setNotice({ tone: "bad", text: errorMessage(e) });
      } finally {
        setBusyOp("");
      }
    };
    inp.click();
  };
  /** پروژه را ذخیره می‌کند و فایلِ قالبِ خواسته را از سرور می‌گیرد و دانلود می‌کند (نوبت ۶) */
  const exportAs = async (fmt: string, mode = "rgb") => {
    setBusyOp("ساختِ فایل روی سرور…");
    try {
      // پروژه هنگامِ بازشدنِ عکس ساخته می‌شود؛ اگر کاربر همان لحظه خروجی خواست تا ۲۰ ثانیه منتظرش می‌مانیم
      let pr = projRef.current;
      for (let i = 0; i < 40 && !pr; i++) {
        await new Promise((r) => window.setTimeout(r, 500));
        pr = projRef.current;
      }
      if (!pr) throw new Error("پروژه هنوز آماده نیست؛ چند ثانیه بعد دوباره امتحان کنید.");
      if (!(await saveProject())) throw new Error("ذخیرهٔ پروژه ممکن نشد؛ دوباره امتحان کنید.");
      const r = await proApi.exportProject(storeId, pr.id, fmt, 92, mode);
      const url = URL.createObjectURL(r.blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = r.name;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 4000);
      setNotice({ tone: "info", text: `«${r.name}» ساخته شد${r.notes ? " — " + r.notes : ""}` });
    } catch (e) {
      setNotice({ tone: "bad", text: e instanceof Error ? e.message : "فایل ساخته نشد." });
    } finally {
      setBusyOp("");
    }
  };
  /**
   * تابع «runCmd»: اجرایِ cmd.
   * ورودی: c: Command.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setNotice.
   */
  const runCmd = (c: Command) => {
    pushRecent(c.id);
    try {
      c.run(host);
    } catch (e) {
      setNotice({ tone: "bad", text: e instanceof Error ? e.message : "اجرا نشد." });
    }
  };

  return (
    <Workspace
      testId="photo-workspace"
      autoFull={props.autoFull}
      title="فضای کارِ حرفه‌ایِ عکس"
      actions={
        <>
          <Badge tone={nodeOn ? "ok" : "warn"}>{nodeOn ? "سرورِ پردازش آنلاین" : "سرورِ پردازش خاموش"}</Badge>
          <span className="ws-muted" data-testid="modified">{fa(modified)} تغییر</span>
        </>
      }
    >
      <div className="pw-grid pro-grid" dir="ltr" data-pro="1">
        <div className="pw-top" dir="rtl">
          <div className="mn-wrap">
            <button type="button" className={`mn-menu-toggle ${menuOn ? "is-on" : ""}`} aria-pressed={menuOn} onClick={() => setMenuOn(!menuOn)} title="نمایش یا پنهان‌کردنِ منوی کامل (پرونده، ویرایش، تصویر، لایه، انتخاب، فیلتر…)" data-testid="menu-toggle">☰ منوی کامل</button>
            {menuOn && <MenuBar cmds={menuCmds} host={host} run={runCmd} />}
            <button type="button" className="mn-search" onClick={() => setPalOpen(true)} title="هر قابلیتی را با نامِ فارسی یا انگلیسی پیدا کنید (Ctrl+K)" data-testid="palette-btn">
              <span>جستجوی ابزار…</span>
              <kbd className="mn-k" dir="ltr">Ctrl K</kbd>
            </button>
          </div>
          <Select value={asset.id} onChange={(e) => props.onPick(Number(e.target.value))} aria-label="عکس" className="!w-44">
            {props.assets.map((a) => <option key={a.id} value={a.id}>{a.title}</option>)}
          </Select>
          <button type="button" className="ws-btn" disabled={!hist.canUndo} onClick={hist.undo} title="برگشت (Ctrl+Z)" data-testid="undo">↶ برگشت</button>
          <button type="button" className="ws-btn" disabled={!hist.canRedo} onClick={hist.redo} title="جلو (Ctrl+Shift+Z)" data-testid="redo">↷ جلو</button>
          <span className="ws-sep" />
          <button type="button" className={`ws-btn ${compare === "before" ? "is-on" : ""}`} onClick={() => setCompare((c) => (c === "before" ? "off" : "before"))} title="نمایشِ «قبل» ( \ )" data-testid="compare-before">قبل</button>
          <button type="button" className={`ws-btn ${compare === "split" ? "is-on" : ""}`} onClick={() => setCompare((c) => (c === "split" ? "off" : "split"))} data-testid="compare-split">قبل | بعد</button>
          <span className="ws-sep" />
          {zoomBtn("out", "−", "کوچک‌نمایی")}
          <span className="ws-muted" dir="ltr" data-testid="zoom-pct">{fa(zoomPct)}%</span>
          {zoomBtn("in", "+", "بزرگ‌نمایی")}
          {zoomBtn("fit", "جا شدن", "جا شدن در قاب (0)")}
          {zoomBtn("100", "۱۰۰٪", "اندازهٔ واقعی (1)")}
          <span className="ws-sep" />
          <span data-testid="exact-chip" data-exact={exactStatus}>{exactChip}</span>
          <span className="ws-muted" data-testid="save-msg">{saveMsg}</span>
          {busyOp && <span className="ws-muted"><Spinner size={13} /> {busyOp}</span>}
          <span className="ws-spacer" />
          <button type="button" className="ws-btn" onClick={() => setHelp(true)} title="راهنمای کلیدهای میان‌بر (؟)" aria-label="راهنمای کلیدهای میان‌بر" data-testid="help-btn">؟</button>
          <button type="button" className="ws-btn primary" onClick={() => void build(false)} disabled={props.busy} data-testid="build-top">ساخت</button>
          <button type="button" className="ws-btn pw-panel-toggle" onClick={() => setPanelOpen((v) => !v)}>پنل</button>
          {optionsBar}
        </div>

        <div className="pw-tools" dir="rtl" role="toolbar" aria-label="ابزارها" data-testid="toolbar">
          {TOOLS.filter((t) => moreTools || MAIN_TOOLS.has(t.id) || t.id === tool).map((t) => (
            <span key={t.id} style={{ display: "contents" }}>
              {moreTools && t.sep && <i className="pro-tool-sep" />}
              <button type="button" className={`ws-tool ${tool === t.id ? "is-on" : ""}`} onClick={() => setTool(t.id)} title={`${t.title} (${t.key}) — ${t.hint}`} aria-label={t.title} aria-pressed={tool === t.id} data-tool={t.id}>
                <ToolIcon t={t} />
              </button>
            </span>
          ))}
          <button type="button" className={`ws-tool pro-more ${moreTools ? "is-on" : ""}`} onClick={() => setMoreTools(!moreTools)} aria-expanded={moreTools} data-testid="tools-more"
            title={moreTools ? "فقط ابزارهای اصلی" : "ابزارهای بیشتر: انتخاب‌ها، قلم، مایع‌سازی، پرسپکتیو، قرمزیِ چشم، شیب…"} aria-label={moreTools ? "ابزارهای کمتر" : "ابزارهای بیشتر"}>
            <span aria-hidden="true">{moreTools ? "−" : "⋯"}</span>
          </button>
        </div>

        <div className="pw-canvas">
          <Stage
            src={src} origW={asset.width} origH={asset.height} hasAlpha={!!asset.has_alpha} state={state} hist={H} tool={tool} opts={opts} setOpts={setOpts}
            activeId={activeId} setActiveId={setActiveId} masks={masks} selection={selection} assets={allAssets} storeLogo={props.storeLogo ?? null}
            paints={paints} ensurePaint={ensurePaint} onBucket={(x, y) => void onBucket(x, y)} onPickColor={(x, y) => void onPickColor(x, y)} historySource={() => (isSampleTool(tool) ? sampleCanvas.current : histCanvas.current)} brushTip={() => tipRef.current}
            compare={compare} exact={exactImg} zoomCmd={zoomCmd} aspect={aspectRatio}
            onZoom={setZoomPct} onStatus={setStatus} onReady={(api) => { setStage(api); (window as unknown as { __photoPro?: StageApi }).__photoPro = api; }} onHistogram={setHdata}
            onSelectionChange={bumpSel} pen={pen} onPenChange={bumpPen} liquify={liquify} onMaskEdited={() => undefined} onWb={onWb} onSubject={() => void pickSubject()}
            onNeedTextFocus={() => window.setTimeout(() => actions.focusText(), 80)} onToolChange={setTool}
            onError={(m) => setNotice({ tone: "bad", text: m })} onImageSizes={() => stage?.redraw()}
            t11={t11.current!} t11Ver={t11Ver} rulers={rulers} showGuides={showGuides}
          />
          {tool === "sampler" && (
            <details className="t11-info" dir="rtl" data-testid="info-panel" open>
              <summary style={{ cursor: "pointer" }}>اطلاعاتِ رنگ</summary>
              {[...(t11.current!.hover ? [{ n: "زیرِ اشاره‌گر", s: t11.current!.hover, x: null, y: null }] : []), ...t11.current!.samples.map((s, i) => ({ n: `نقطهٔ ${fa(i + 1)}`, s: s.s, x: s.x, y: s.y }))].map((r) => (
                <div key={r.n} className="t11-info-row">
                  <i style={{ background: r.s.hex }} />
                  <span>{r.n}{r.x !== null && <small> ({fa(Math.round(r.x * frameSpec.Wf))}، {fa(Math.round(r.y! * frameSpec.Hf))})</small>}</span>
                  <code dir="ltr">{r.s.hex}</code>
                  <small>سرخ {fa(r.s.r)} · سبز {fa(r.s.g)} · آبی {fa(r.s.b)} · فام {fa(r.s.h)}° · اشباع {fa(r.s.s)}٪ · روشنی {fa(r.s.l)}٪</small>
                </div>
              ))}
              {!t11.current!.hover && !t11.current!.samples.length && <span className="ws-muted">اشاره‌گر را روی عکس ببرید یا بزنید.</span>}
            </details>
          )}
          {opts.viewRot !== 0 && (
            <button type="button" className="t11-rot" dir="rtl" onClick={() => setOpts({ viewRot: 0 })} data-testid="view-rot-badge">نما چرخیده ({fa(opts.viewRot)}°) — صاف‌کردن</button>
          )}
          {notice && (
            <div className={`pw-overlay-msg ${notice.tone === "bad" ? "bad" : ""}`} data-testid="notice" onClick={() => setNotice(null)}>{notice.text}</div>
          )}
          {tool === "crop" && (
            <div className="crop-fab" dir="rtl" data-testid="crop-fab">
              <button type="button" className="ws-btn primary" onClick={applyCrop} data-testid="crop-fab-apply">✓ اعمال</button>
              <button type="button" className="ws-btn" onClick={cancelCrop} data-testid="crop-fab-cancel">✕ انصراف</button>
            </div>
          )}
        </div>
        {fxOpen && (
          <EffectDialog
            key={fxOpen}
            storeId={storeId}
            effectId={fxOpen}
            getSource={fxSource}
            getMask={gfGetMask}
            canLayerOnly={!!activeLayer && activeLayer.type !== "base" && ["image", "text", "shape"].includes(activeLayer.type)}
            onApplied={fxApplied}
            onClose={() => setFxOpen(null)}
          />
        )}
        {amountOp && (
          <AmountDialog
            title={{ grow: "گسترشِ انتخاب", shrink: "انقباضِ انتخاب", smooth: "هموارسازیِ انتخاب", border: "حاشیهٔ انتخاب" }[amountOp]}
            hint={{ grow: "لبهٔ انتخاب این‌قدر به بیرون می‌رود.", shrink: "لبهٔ انتخاب این‌قدر به داخل می‌آید.", smooth: "گوشه‌ها و دندانه‌ها تا این شعاع گرد می‌شوند.", border: "نواری به این پهنا در دو طرفِ لبه انتخاب می‌شود." }[amountOp]}
            min={1}
            max={amountOp === "smooth" ? 60 : 150}
            def={amountOp === "smooth" ? 10 : 12}
            onClose={() => setAmountOp(null)}
            onApply={(v) => {
              ({ grow: selOps.grow, shrink: selOps.shrink, smooth: selOps.smooth, border: selOps.border }[amountOp])(selection, v);
              setAmountOp(null);
              bumpSel();
              stage?.redraw();
            }}
          />
        )}
        {gradOpen && (
          <div className="fx-overlay" onMouseDown={(e) => e.target === e.currentTarget && setGradOpen(false)} data-testid="grad-dialog">
            <div className="fx-dialog" style={{ width: "min(560px, 100%)", maxHeight: "none" }} role="dialog" aria-modal="true" aria-label="پرکردن با شیب" dir="rtl">
              <div className="fx-head"><b>پرکردنِ لایهٔ نقاشی (یا انتخاب) با شیب</b><button type="button" className="fx-x" onClick={() => setGradOpen(false)} aria-label="بستن">✕</button></div>
              <div className="fx-form" style={{ padding: 14 }}>
                <GradientStopsEditor stops={gradStops} onChange={setGradStops} testId="grad-stops" />
                <label className="fx-row" style={{ marginTop: 10 }}>
                  <span>نوع</span>
                  <select value={gradKind} onChange={(e) => setGradKind(e.target.value as "linear" | "radial" | "angle")} data-testid="grad-kind">
                    <option value="linear">خطی</option><option value="radial">شعاعی</option><option value="angle">زاویه‌ای</option>
                  </select>
                </label>
                <label className="fx-row">
                  <span>زاویه</span>
                  <span className="fx-range"><input type="range" min={0} max={360} value={gradAngle} onChange={(e) => setGradAngle(Number(e.target.value))} data-testid="grad-angle" /><b dir="ltr">{fa(gradAngle)}°</b></span>
                </label>
              </div>
              <div className="fx-foot">
                <button type="button" className="ws-btn primary" onClick={fillGradient} data-testid="grad-apply">پر کن</button>
                <button type="button" className="ws-btn" onClick={() => setGradOpen(false)}>انصراف</button>
              </div>
            </div>
          </div>
        )}
        {multiMode && (
          <MultiDialog
            storeId={storeId} mode={multiMode} assets={allAssets} currentId={asset.id} onClose={() => setMultiMode(null)}
            onOpenAsset={(a) => props.onNewPhoto?.(a)} onNotice={(text, tone = "info") => setNotice({ tone, text })}
          />
        )}
        {colorMode && (
          <ColorToolsDialog
            storeId={storeId} mode={colorMode} asset={{ id: asset.id, title: asset.title }} assets={allAssets} onClose={() => setColorMode(null)}
            onOpenAsset={(a) => props.onNewPhoto?.(a)} onNotice={(text, tone = "info") => setNotice({ tone, text })}
          />
        )}
        {warp && <WarpDialog mode={warp.mode} source={warp.source} box={warp.box} keep={warp.keep} onClose={() => setWarp(null)}
          onApply={(img) => { replaceLayer(warp.layer, img, warp.mode === "mesh" ? "تابِ مش" : "تابِ عروسکی"); setWarp(null); }} />}
        {fillDlg && <FillDialog full={fillDlg.full} content={fillDlg.content} onClose={() => setFillDlg(null)} onApply={(img) => { replaceLayer(fillDlg.layer, img, "شفافیتِ پرکننده"); setFillDlg(null); }} />}
        {alignOpen && <AlignDialog items={alignItems()} onAlign={doAlign} onUndo={hist.undo} canUndo={hist.canUndo} onClose={() => setAlignOpen(false)} />}
        {shapeOpen && <ShapeDialog onPick={addLibShape} onClose={() => setShapeOpen(false)} />}
        {styleOpen && (
          <StyleDialog
            storeId={storeId} layer={activeLayer} onClose={() => setStyleOpen(false)}
            onApply={(patch, label) => { const id = activeIdRef.current; if (id) hist.apply(label, (s) => ({ ...s, layers: s.layers.map((x) => (x.id === id ? ({ ...x, ...patch } as Layer) : x)) })); }}
            onNotice={(text, tone = "info") => setNotice({ tone, text })}
          />
        )}
        {xformOpen && <SelXformDialog w={selection.w} h={selection.h} onPreview={previewXform} onApply={applyXform} onCancel={cancelXform} />}
        {mattOpen && <MattingDialog storeId={storeId} asset={{ id: asset.id, title: asset.title }} defaultModel="rvm" onClose={() => setMattOpen(false)} onOpenAsset={props.onNewPhoto} />}
        {chanOpen && <ChannelsDialog getSource={channelSource} onLoad={channelLoad} onClose={() => setChanOpen(false)} />}
        {crOpen && (
          <ColorRangeDialog
            getSource={async () => (await gfCanvas()).cv}
            onClose={() => setCrOpen(false)}
            onApply={(mask, mode) => {
              selection.fromImage(mask, mode);
              setCrOpen(false);
              bumpSel();
              stage?.redraw();
            }}
          />
        )}
        {savedOpen && (
          <SavedSelDialog
            items={savedSels.current.map((s) => ({ id: s.id, name: s.name, thumb: s.canvas.toDataURL("image/png") }))}
            onClose={() => setSavedOpen(false)}
            onLoad={(id) => {
              const s = savedSels.current.find((x) => x.id === id);
              if (s) {
                const c = document.createElement("canvas");
                c.width = s.canvas.width;
                c.height = s.canvas.height;
                c.getContext("2d")!.drawImage(s.canvas, 0, 0);
                selection.setCanvas(c);
                bumpSel();
                stage?.redraw();
              }
              setSavedOpen(false);
            }}
            onDelete={(id) => {
              savedSels.current = savedSels.current.filter((x) => x.id !== id);
              setSavedOpen(false);
              window.setTimeout(() => setSavedOpen(true), 0);
            }}
          />
        )}
        {palOpen && <CommandPalette cmds={menuCmds} host={host} run={runCmd} onClose={() => setPalOpen(false)} />}
        {help && <Shortcuts tools={TOOLS.filter((t) => t.key).map((t) => ({ key: t.key, title: t.title }))} onClose={() => setHelp(false)} />}

        <div className={`pw-panel ${panelOpen ? "" : "is-closed"}`} dir="rtl" data-testid="right-panel">
          <Histogram data={hdata} />
          {rec && (
            <div className="pw-rec pw-rec-chip" data-testid="rec-chip" role="status">
              <b className="pw-rec-dot">● در حالِ ضبطِ اکشن</b> {fa(rec.steps.length)} گام
              <button type="button" className="ws-btn primary" onClick={actionStop} data-testid="rec-chip-stop">پایان و ذخیره</button>
            </div>
          )}
          <div className="ws-tabs pro-tabs" role="tablist">
            {([["edit", "تنظیم"], ["layers", "لایه‌ها"], ["presets", "فیلتر"], ["smart", "هوشمند"], ["history", "تاریخچه"], ["export", "خروجی"]] as [Tab, string][]).map(([k, t]) => (
              <button key={k} type="button" role="tab" aria-selected={tab === k} className={tab === k ? "is-on" : ""} onClick={() => setTab(k)} data-tab={k}>{t}</button>
            ))}
          </div>
          <div className="pw-panel-scroll">
            {/* همیشه سوار می‌ماند (پرسیدنِ کار با عوض‌کردنِ ابزار قطع نشود)؛ فقط وقتی لازم است دیده می‌شود */}
            <div className="ws-card" data-testid="genfill-card" style={gfOpen || tool === "genfill" || gfBusy ? undefined : { display: "none" }}>
              {gfOpen && tool !== "genfill" && !gfBusy && (
                <button type="button" className="ws-link" onClick={() => setGfOpen(false)} data-testid="genfill-close">بستنِ پنل</button>
              )}
              <GenFillPanel
                storeId={storeId} assetId={asset.id} getImage={gfGetImage} getMask={gfGetMask} onResult={gfDone}
                onJobChange={gfJob} resumeJob={gfResume} onBusyChange={setGfBusy}
              />
            </div>
            {tab === "edit" && editTab}
            {tab === "layers" && layersTab}
            {tab === "presets" && (
              <PresetsPanel
                storeId={storeId} state={state} hist={H} kit={kit} assets={allAssets} currentAssetId={asset.id} makeThumb={makeThumb}
                thumbVersion={thumbVersion} nodeOn={nodeOn} applyKitPreset={applyKitPreset}
                onBatch={(r) => setNotice({ tone: "info", text: `${fa(r.count)} نسخه ساخته شد؛ در بخش «نسخه‌ها»ی همین صفحه دیده می‌شوند.` })}
              />
            )}
            {tab === "smart" && smartTab}
            {tab === "history" && historyTab}
            {tab === "export" && exportTab}
          </div>
        </div>

        <div className="pw-status" dir="rtl">
          <span data-testid="status-size" dir="ltr">{fa(asset.width)}×{fa(asset.height)} → {fa(frameSpec.Wf)}×{fa(frameSpec.Hf)}</span>
          <span data-testid="status-text">{status}</span>
          <span className="ws-spacer" />
          <span>V جابه‌جایی · C برش · T متن · B قلم · G شیب · S مهر · M/E/L/W انتخاب · I تعادلِ سفیدی · R قرمزیِ چشم · P قلم · Q مایع‌سازی · F پرکردنِ هوشمند · Ctrl+Z · Ctrl+J · Ctrl+G گروه · [ ] اندازهٔ قلم</span>
        </div>
      </div>
    </Workspace>
  );
}

// ───────────────────────── پرسپکتیو با دو لغزنده (مثلِ Transform ِ لایت‌روم)
/**
 * تابع «perspSlider»: persp لغزنده.
 * ورودی: q: Quad | null، axis: "v" | "h".
 * خروجی: number.
 */
function perspSlider(q: Quad | null, axis: "v" | "h"): number {
  if (!q) return 0;
  if (axis === "v") return Math.round(((q.tl[0] > 0 ? q.tl[0] : -q.bl[0]) / 0.25) * 100);
  return Math.round(((q.tl[1] > 0 ? q.tl[1] : -q.tr[1]) / 0.25) * 100);
}

/**
 * تابع «quadFromSliders»: چهارضلعی از لغزنده.
 * ورودی: v: number، h: number.
 * خروجی: Quad | null.
 */
function quadFromSliders(v: number, h: number): Quad | null {
  if (!v && !h) return null;
  const a = (v / 100) * 0.25;
  const b = (h / 100) * 0.25;
  const pa = Math.max(a, 0);
  const na = Math.max(-a, 0);
  const pb = Math.max(b, 0);
  const nb = Math.max(-b, 0);
  return { tl: [pa, pb], tr: [1 - pa, nb], br: [1 - na, 1 - nb], bl: [na, 1 - pb] };
}
