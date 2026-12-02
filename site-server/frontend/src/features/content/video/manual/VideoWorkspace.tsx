/**
 * فضای کارِ اصلیِ ویرایشگرِ دستیِ ویدیو: حالتِ پروژه، تایم‌لاین، مانیتور، بازرس، ذخیره و رندر (فایلِ
 * مرکزی).
 * نمادهای اصلی: default VideoWorkspace().
 * وابسته به: api/client.ts، components/Workspace.tsx، components/ui.tsx، hooks/perfCount.ts،
 * hooks/useEvent.ts و 45 فایل دیگر.
 * استفاده می‌شود در: features/content/VideoEditorPage.tsx.
 */

import { useCallback, useEffect, useMemo, useRef, useState, type ComponentProps, type RefObject } from "react";

import { api, errorMessage } from "../../../../api/client";
import Workspace from "../../../../components/Workspace";
import { Badge, Spinner, fa } from "../../../../components/ui";
import { countRender } from "../../../../hooks/perfCount";
import { useEvent, useStableFns } from "../../../../hooks/useEvent";
import { useHistory } from "../../../../hooks/useHistory";
import { useJobRunner } from "../../../../hooks/useJobRunner";
import type { Job } from "../../../../types";
import type { ToolInfo } from "../../ToolPicker";
import type { Bin as BinData, Catalogue, Check, LutRow, MatteRow, MatteStatus, MediaItem, ProjectRow, RenderWhere, SyncResult, TrackResult } from "../api";
import { videoApi } from "../api";
import { AudioEngine } from "./AudioEngine";
import Bin from "./Bin";
import type { LookDef } from "./color";
import ExactPreview from "./ExactPreview";
import Inspector, { InspectorTab } from "./Inspector";
import { KfChannel } from "./keyframes";
import { frameToSource } from "./geom";
import { Lut, parseCube } from "./lut";
import { BezierOverlay, RegionOverlay } from "./PickOverlay";
import type { FrameRect, ProProps, SyncRow } from "./ProPanel";
import {
  AngleSource, autoRipple, beatFit, beatSnap, beatSplit, beatTimes, createMulticam, jlCut as jlCutOp, nestClips, removeCutAt, seqIdOf, setAngleAt,
  setMulticamAudio, unnestClip, viewOf, writeView,
} from "./ops";
import { PlayheadContext, createPlayhead, usePlayhead } from "./playhead";
import { SHAPES, defaultShape } from "./shapes";
import { attachTo, bakeFollowers, detach, trackerFromResult } from "./tracking";
import { fetchBeats, srcToTimeline, useDuckSpans } from "./mediaAnalysis";
import Monitor, { MonitorHandle } from "./Monitor";
import {
  AnyClip, AttrClip, AttrGroup, FORMATS, MediaClip, Project, ShapeKind, TextClip, addMarker, addMedia, addText, addTextClips, addTrack, clearMarkers, clipEnd, clipLength, copyAttrs,
  Track, deleteClips, duplicateClips, emptyProject, extractAudio, findClip, freeSpot, freezeFrameAt, fromApi, isMedia, linkClips, liftRange, moveClips, pasteAttrs, projectLength,
  newMediaClip, nudgeEdge, overlaps, removeMarker, removeTrack, rippleTrim, splitMany, srcTimeAt, toApi, uid, unlinkClips, updateClip, updateTrack, withLinked,
} from "./model";
import { cuesOf, makeRoom, parseSrt, spanOf, splitAtSourceCuts, toSrt } from "./r4ops";
import { foldersOf, rippleDeleteSync, syncTracks } from "./r5ops";
import { addAdjustment, adjustmentSpan } from "./r5fx";
import { finalExport } from "./exportDefaults";
import { offlineClips } from "./r6ops";
import { applyReplace, pollJob, replaceSpec } from "./r5replace";
import { autoColor, eyedropper, frameStats, patchToParams, samplePixel } from "./colorTools";
import { grabFrame } from "./frameGrab";
import PointOverlay from "../registry/r5-pick";
import { detectScenes } from "./reframeApi";
import Scopes from "./Scopes";
import QuickStart from "./QuickStart";
import ShortcutSheet from "./ShortcutSheet";
import TimelineView, { Tool } from "./TimelineView";
import TrimBar from "./TrimBar";
import { ALL_FEATURES, ALL_PANELS, comboOf, isKeyCapture, latinKey, pushRecent, typingTarget, useKeymap } from "../registry";
import type { FeatureDef, WorkspaceApi } from "../registry";
import { UploadProgress, useVideoUpload } from "../useVideoUpload";
import CommandPalette from "../registry/CommandPalette";
import MenuBar from "../registry/MenuBar";
import PanelHost from "../registry/PanelHost";
import { directorApi } from "../director/api";
import type { FlagName } from "../registry/types";
import "./workspace.css";

/**
 * ورودی‌های (props) کامپوننت «TOOLS».
 * فیلدها (7): storeId، tools، startRef?، onStartConsumed?، startProject?، onProjectOpened?،
 * onGoDirector?.
 */
type Props = {
  storeId: string;
  tools: ToolInfo[];
  /** ویدیویی که با «ویرایشِ دستی» از فهرست آمده: پروژهٔ تازه با همین قطعه شروع می‌شود */
  startRef?: string | null;
  onStartConsumed?: () => void;
  /** پروژه‌ای (مثلاً ساختهٔ «کارگردان») که باید همین‌جا باز شود */
  startProject?: number | null;
  onProjectOpened?: () => void;
  /** رفتن به «کارگردان» (حالتِ نیمه‌خودکار) از صفحهٔ شروع */
  onGoDirector?: () => void;
};

const TOOLS: { key: Tool; label: string; title: string }[] = [
  { key: "select", label: "V", title: "انتخاب (V). هنگامِ کشیدنِ لبهٔ قطعه: Ctrl = ریپل (بعدی‌ها جابه‌جا شوند)، Shift = رول (برشِ بین دو قطعه)، Alt = فقط همین قطعه (صدا/تصویرِ پیوندی نمی‌آید). همه‌چیز روی فریم می‌نشیند" },
  { key: "razor", label: "✂ C", title: "تیغه: روی قطعه کلیک کنید تا همان‌جا بریده شود (C)" },
  { key: "trackfwd", label: "A", title: "انتخابِ همهٔ قطعه‌ها از این نقطه به جلو (A)" },
  { key: "ripple", label: "B", title: "ریپل: لبه را ببرید، بقیه جلو/عقب می‌آیند (B). با ابزارِ «انتخاب» هم می‌شود: Ctrl نگه دارید و لبه را بکشید" },
  { key: "roll", label: "N", title: "رول: برشِ بینِ دو قطعه را جابه‌جا کنید (N). با ابزارِ «انتخاب» هم می‌شود: Shift نگه دارید و لبهٔ چسبیده را بکشید" },
  { key: "slip", label: "Y", title: "اسلیپ: همان طول، بازهٔ منبع عوض می‌شود (Y)" },
  { key: "slide", label: "U", title: "اسلاید: قطعه می‌لغزد و همسایه‌ها جبران می‌کنند (U)" },
  { key: "rate", label: "R", title: "تغییرِ سرعت با کشیدنِ لبه (R)" },
];

/** ماسکِ آزادِ روی تصویر: زمانِ سرِ پخش را خودش از انبار می‌گیرد (فضای کار با هر تیک دوباره ساخته نمی‌شود) */
function BezierLive(p: Omit<ComponentProps<typeof BezierOverlay>, "time">) {
  const time = usePlayhead();
  return <BezierOverlay {...p} time={time} />;
}

/** پنجره‌های شناور (تاریخچه، نشانگرها، …) مقدارِ سرِ پخش را هنگامِ رندر نشان می‌دهند (api.time)؛ فقط وقتی پنلی باز است به زمان گوش می‌دهد */
function LivePanelHost(p: ComponentProps<typeof PanelHost>) {
  usePlayhead();
  return <PanelHost {...p} />;
}

/**
 * اسکوپ‌ها: خودشان از فریم‌های مانیتور خبر می‌گیرند (≤ ~۱۵ بار در ثانیه، آخرین فریم هم می‌آید).
 * قبلاً هر خبر یک setState در فضای کار بود و کلِ فضای کار را ۱۵ بار در ثانیه دوباره می‌ساخت.
 */
function ScopesLive({ monitor }: { monitor: RefObject<MonitorHandle> }) {
  const [ver, setVer] = useState(0);
  useEffect(() => {
    let last = 0;
    let timer = 0;
    /**
     * تابع «fire»: fire.
     * خروجی: بدون مقدار.
     * اثر جانبی: تغییر state: setVer.
     */
    const fire = () => {
      timer = 0;
      last = performance.now();
      setVer((v) => v + 1);
    };
    const off = monitor.current?.subscribeFrame?.(() => {
      const wait = 100 - (performance.now() - last);
      if (wait <= 0) fire();
      else if (!timer) timer = window.setTimeout(fire, wait);
    });
    fire();
    return () => {
      off?.();
      window.clearTimeout(timer);
    };
  }, [monitor]);
  /**
   * تابعِ پایدار (useCallback) «getFrame»: دریافتِ فریم.
   * خروجی: نتیجهٔ monitor.current?.getFrame() یا null.
   * وابسته به: [monitor].
   */
  const getFrame = useCallback(() => monitor.current?.getFrame(360) ?? null, [monitor]);   // اسکوپ‌ها در کادرِ کوچک کشیده می‌شوند؛ فریمِ ۳۶۰ پیکسلی کافی است
  return <Scopes getFrame={getFrame} version={ver} />;
}

/**
 * کامپوننت React «VideoWorkspace»: فضای کارِ ویدیو.
 * ورودی‌ها (props): storeId، tools، startRef، onStartConsumed، startProject، onProjectOpened،
 * onGoDirector.
 * هوک‌ها: useState×51، useMemo×22، useRef×17، useEffect×16، useCallback×13؛ هوک‌های دیگر:
 * useHistory، useDuckSpans، useJobRunner، useVideoUpload، useEvent و 2 مورد دیگر.
 * زیرکامپوننت‌ها: PointOverlay، RegionOverlay، BezierLive، UploadProgress، Badge، ExactPreview،
 * ScopesLive، PlayheadContext.Provider و 12 مورد دیگر.
 * اثر جانبی: فراخوانی POST /stores/{…}/editor/projects/{…}/versions/، GET /jobs/{…}/؛
 * localStorage.خواندن[nm.video.menubar]، localStorage.نوشتن[nm.video.menubar]؛ ثبت شنونده
 * (addEventListener)؛ حذف شنونده؛ زمان‌بندی (setTimeout)؛ دسترسی به DOM؛ خطا پرتاب می‌کند (throw).
 * خروجی: JSX.
 */
export default function VideoWorkspace({ storeId, tools, startRef, onStartConsumed, startProject, onProjectOpened, onGoDirector }: Props) {
  countRender("Workspace");
  const hist = useHistory<Project>(emptyProject());
  const root = hist.state;
  // ۱۴۰۵/۰۸/۲۲: «committed» فقط هنگامِ ثبتِ گام عوض می‌شود، نه در هر پیکسلِ کشیدن؛ کارهای سنگینِ کلِ پروژه از همین مشتق می‌شوند.
  const committed = hist.entries[hist.index].state;
  /** توالی‌هایی که باز کرده‌ایم (از ریشه به عمق)؛ خالی = خودِ پروژه. هر ویرایش روی «نما»ی توالیِ بازِ فعلی می‌نشیند */
  const [path, setPath] = useState<string[]>([]);
  const project = useMemo(() => viewOf(root, path), [root, path]);
  const [luts, setLuts] = useState<LutRow[]>([]);
  const [lutData, setLutData] = useState<Record<string, Lut>>({});
  const [lutBusy, setLutBusy] = useState(false);
  const [mattes, setMattes] = useState<MatteRow[]>([]);
  const [matteStatus, setMatteStatus] = useState<MatteStatus | null>(null);
  const [matteMsg, setMatteMsg] = useState<string | null>(null);
  const [matteErr, setMatteErr] = useState<string | null>(null);
  const [where, setWhere] = useState<RenderWhere | null>(null);
  const [pickRegion, setPickRegion] = useState(false);
  const [region, setRegion] = useState<FrameRect | null>(null);
  const [editingMask, setEditingMask] = useState(false);
  const [cropMode, setCropMode] = useState(false);
  const [trackMsg, setTrackMsg] = useState<string | null>(null);
  const [trackErr, setTrackErr] = useState<string | null>(null);
  const [syncRows, setSyncRows] = useState<SyncRow[] | null>(null);
  const [syncErr, setSyncErr] = useState<string | null>(null);
  const [syncBusy, setSyncBusy] = useState(false);
  const [bin, setBin] = useState<BinData | null>(null);
  const [binLoading, setBinLoading] = useState(true);
  const [projects, setProjects] = useState<ProjectRow[]>([]);
  const [projectId, setProjectId] = useState<number | null>(null);
  const [title, setTitle] = useState("پروژهٔ تازه");
  const [check, setCheck] = useState<Check | null>(null);
  const [saving, setSaving] = useState<"idle" | "saving" | "saved" | "error">("idle");
  // ۱۴۰۵/۰۸/۲۳: «سرِ پخش» stateِ ریاکت نیست؛ یک انبارِ بیرونی است (playhead.ts). قبلاً هر تیکِ پخش (~۱۴ بار در ثانیه) و هر حرکتِ ماوس هنگامِ
  // جست‌وجو کلِ فضای کار را دوباره می‌ساخت. حالا فقط مانیتور، خطِ سرِ پخش و پنل‌هایی که مقدارِ «در سرِ پخش» نشان می‌دهند مشترکِ زمان‌اند؛
  // کارهایی مثل تقسیم و نشانگر زمان را با ph.get() در لحظهٔ رویداد می‌خوانند.
  const ph = useMemo(() => createPlayhead(0), []);
  const setTime = ph.set;
  const [playing, setPlaying] = useState(false);
  const [rate, setRate] = useState(1);
  const [selection, setSelection] = useState<string[]>([]);
  const [px, setPx] = useState(60);
  const [snapOn, setSnapOn] = useState(true);
  const [volLine, setVolLine] = useState(true);
  const [tool, setTool] = useState<Tool>("select");
  const [tab, setTab] = useState<InspectorTab>("clip");
  const [notice, setNotice] = useState<string | null>(null);
  const [proxyBusy, setProxyBusy] = useState<string | null>(null);
  const [ready, setReady] = useState(false);
  const [cat, setCat] = useState<Catalogue | null>(null);
  const [compare, setCompare] = useState<string | null>(null);
  const [clipboard, setClipboard] = useState<AttrClip | null>(null);
  const [clipsBoard, setClipsBoard] = useState<{ clip: AnyClip; kind: string }[]>([]);
  const [exact, setExact] = useState<{ t0: number; t1: number } | null>(null);
  const [scopesOpen, setScopesOpen] = useState(false);
  const [beatsBusy, setBeatsBusy] = useState(false);
  const [renderStarting, setRenderStarting] = useState(false);
  const [help, setHelp] = useState(false);
  const [loopOn, setLoopOn] = useState(false);
  const [picker, setPicker] = useState<null | "wb">(null);
  const loopRef = useRef(false);
  loopRef.current = loopOn;
  const [menubar, setMenubar] = useState<boolean>(() => {
    try { return localStorage.getItem("nm.video.menubar") === "1"; } catch { return false; }
  });
  const [searchOpen, setSearchOpen] = useState(false);
  const [editorSettings, setEditorSettings] = useState<{ ai_default: boolean; draft_days: number } | null>(null);
  useEffect(() => {
    /**
     * تابع «load»: بارگذاری.
     * خروجی: بدون مقدار.
     * اثر جانبی: تغییر state: setEditorSettings.
     */
    const load = () => void directorApi.settings(storeId).then((v) => setEditorSettings({ ai_default: v.ai_default, draft_days: v.draft_days })).catch(() => undefined);
    load();
    window.addEventListener("nm-editor-settings-changed", load);
    return () => window.removeEventListener("nm-editor-settings-changed", load);
  }, [storeId]);
  const [panel, setPanel] = useState<{ id: string; props?: Record<string, unknown> } | null>(null);
  useEffect(() => {
    try { localStorage.setItem("nm.video.menubar", menubar ? "1" : "0"); } catch { /* حافظهٔ مرورگر بسته است */ }
  }, [menubar]);
  const lastSnap = useRef<number>(Date.now());
  const lastSaved = useRef<string>("");
  const idRef = useRef<number | null>(null);
  idRef.current = projectId;
  const totalRef = useRef(0);
  totalRef.current = projectLength(project);
  const monitor = useRef<MonitorHandle>(null);
  const engine = useMemo(() => new AudioEngine(), []);
  useEffect(() => {
    Object.assign(window, { __nmVideoEngine: engine });
    return () => engine.dispose();
  }, [engine]);

  const looks: LookDef[] = useMemo(() => (cat?.color.looks ?? []).map((l) => ({ key: l.key, title: l.title, params: l.params as LookDef["params"] })), [cat]);
  const duckSpans = useDuckSpans(storeId, project);

  // ───────────── بستهٔ رسانه
  /**
   * تابعِ پایدار (useCallback) «loadBin»: بارگذاریِ سطل رسانه.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setBin، setNotice، setBinLoading.
   * وابسته به: [storeId].
   */
  const loadBin = useCallback(async () => {
    try {
      setBin(await videoApi.bin(storeId));
    } catch (err) {
      setNotice(errorMessage(err));
    } finally {
      setBinLoading(false);
    }
  }, [storeId]);
  const uploadRunner = useJobRunner(loadBin);
  const upl = useVideoUpload(storeId);
  const proxyRunner = useJobRunner(async () => {
    setProxyBusy(null);
    await loadBin();
  });

  const media = useMemo(() => {
    const m: Record<string, MediaItem> = {};
    for (const list of bin ? [bin.videos, bin.audio, bin.images, bin.stickers ?? []] : []) for (const it of list) m[it.ref] = it;
    return m;
  }, [bin]);

  // رسانهٔ گم‌شده (Offline): فقط وقتی فهرستِ رسانه‌ها بارگیری شده معنا دارد
  const offline = useMemo(() => (bin ? offlineClips(committed, new Set(Object.keys(media))) : []), [bin, committed, media]);
  const offlineIds = useMemo(() => new Set(offline.map((o) => o.id)), [offline]);

  // ───────────── آغاز: بسته + کاتالوگ + پروژه‌ها
  useEffect(() => {
    let stop = false;
    (async () => {
      void videoApi.catalogue(storeId).then((c) => !stop && setCat(c)).catch((err) => !stop && setNotice(errorMessage(err)));
      await loadBin();
      try {
        const rows = await videoApi.projects(storeId);
        if (stop) return;
        setProjects(rows);
        if (!startRef && rows.length) {
          const { project: row, check: ck } = await videoApi.project(storeId, rows[0].id);
          if (stop) return;
          const p = fromApi(row.data);
          hist.reset(p);
          lastSaved.current = JSON.stringify(toApi(p)) + "|" + (row.title || "");
          setProjectId(row.id);
          setTitle(row.title || "پروژه");
          setCheck(ck);
        }
      } catch (err) {
        setNotice(errorMessage(err));
      }
      setReady(true);
    })();
    return () => {
      stop = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [storeId]);

  // «ویرایشِ دستی» از کارتِ یک ویدیو
  const startRetried = useRef(false);
  useEffect(() => {
    if (!ready || !startRef || !bin) return;
    const item = media[startRef];
    if (!item) {
      // ?start=video:<id> (از «استودیوی موشن»): ویدیو تازه ساخته شده و سطلِ رسانه ممکن است قدیمی باشد ⇒ یک بار دوباره بخوان؛ باز هم نبود ⇒ بگو و رها کن
      if (!startRetried.current) {
        startRetried.current = true;
        void loadBin();
      } else {
        setNotice("این ویدیو هنوز در سطلِ رسانه پیدا نشد؛ چند لحظه بعد دوباره از «استودیوی موشن» باز کنید.");
        onStartConsumed?.();
      }
      return;
    }
    startRetried.current = false;
    const base = emptyProject();
    const vt = base.tracks.find((t) => t.kind === "video")!;
    let p = addMedia(base, vt.id, item, 0);
    const ar = item.width && item.height ? item.width / item.height : 9 / 16;
    p = { ...p, format: ar > 1.2 ? { ...p.format, width: 1920, height: 1080, preset: "wide" } : ar > 0.9 ? { ...p.format, width: 1080, height: 1080, preset: "square" } : p.format };
    hist.reset(p);
    lastSaved.current = "";
    setProjectId(null);
    setTitle(`ویرایشِ ${item.title}`.slice(0, 60));
    setTime(0);
    setSelection([vt.id && p.tracks.find((t) => t.id === vt.id)?.clips[0]?.id].filter(Boolean) as string[]);
    onStartConsumed?.();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, startRef, bin]);

  // ───────────── ذخیرهٔ خودکار
  const dataKey = useMemo(() => JSON.stringify(toApi(committed)), [committed]);   // ذخیرهٔ خودکار فقط گام‌های ثبت‌شده را می‌بیند، نه پیش‌نمایشِ زنده
  const hasClips = root.tracks.some((t) => t.clips.length > 0);
  const saveRef = useRef<{ key: string; title: string }>({ key: "", title: "" });
  saveRef.current = { key: dataKey, title };
  /**
   * تابعِ پایدار (useCallback) «saveNow»: ذخیرهٔ now.
   * خروجی: Promise ⇐ Promise<number | null>.
   * اثر جانبی: فراخوانی POST /stores/{…}/editor/projects/{…}/versions/؛ تغییر state: setSaving،
   * setProjectId، setProjects، setCheck و 1 مورد دیگر.
   * وابسته به: [storeId].
   */
  const saveNow = useCallback(async (): Promise<number | null> => {
    const { key, title: tt } = saveRef.current;
    const data = JSON.parse(key);
    setSaving("saving");
    try {
      if (!idRef.current) {
        const res = await videoApi.createProject(storeId, tt, data);
        idRef.current = res.project.id;
        setProjectId(res.project.id);
        setProjects((cur) => [res.project, ...cur]);
        setCheck(res.check);
      } else {
        const res = await videoApi.saveProject(storeId, idRef.current, { title: tt, data });
        setCheck(res.check);
      }
      lastSaved.current = key + "|" + tt;
      setSaving("saved");
      // هر ~۱۰ دقیقه که پروژه در حالِ ویرایش است یک نسخهٔ خودکار (بازگشتِ ایمن)
      if (idRef.current && Date.now() - lastSnap.current > 600_000 && data?.tracks?.some((t: { clips?: unknown[] }) => (t.clips?.length ?? 0) > 0)) {
        lastSnap.current = Date.now();
        void api.post(`/stores/${storeId}/editor/projects/${idRef.current}/versions/`, { label: "خودکار", data }).catch(() => undefined);
      }
      return idRef.current;
    } catch (err) {
      setSaving("error");
      setNotice(errorMessage(err));
      return null;
    }
  }, [storeId]);
  useEffect(() => {
    if (!ready || (!hasClips && !idRef.current)) return;
    if (lastSaved.current === dataKey + "|" + title) return;
    const t = window.setTimeout(() => void saveNow(), 1100);
    return () => window.clearTimeout(t);
  }, [dataKey, title, ready, hasClips, saveNow]);

  /**
   * تابع «openProject»: بازکردنِ پروژه.
   * ورودی: id: number | null.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setPlaying، setSelection، setTime، setExact و 5 مورد دیگر.
   */
  async function openProject(id: number | null) {
    setPlaying(false);
    setSelection([]);
    setTime(0);
    setExact(null);
    setPath([]);
    if (!id) {
      hist.reset(emptyProject());
      setProjectId(null);
      idRef.current = null;
      setTitle("پروژهٔ تازه");
      setCheck(null);
      lastSaved.current = "";
      return;
    }
    try {
      const { project: row, check: ck } = await videoApi.project(storeId, id);
      const p = fromApi(row.data);
      hist.reset(p);
      lastSaved.current = JSON.stringify(toApi(p)) + "|" + (row.title || "");
      setProjectId(row.id);
      idRef.current = row.id;
      setTitle(row.title || "پروژه");
      setCheck(ck);
    } catch (err) {
      setNotice(errorMessage(err));
    }
  }

  // یک پروژه از بیرون (کارگردان) خواسته شده: بعد از آماده‌شدنِ فضای کار باز می‌شود
  useEffect(() => {
    if (!ready || !startProject) return;
    void openProject(startProject).then(() => videoApi.projects(storeId).then(setProjects).catch(() => undefined));
    onProjectOpened?.();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, startProject]);

  /**
   * تابع «deleteProject»: حذفِ پروژه.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setProjects.
   */
  async function deleteProject() {
    if (!projectId || !window.confirm("این پروژه حذف شود؟ (فایل‌های رندرشده هم می‌روند)")) return;
    await videoApi.deleteProject(storeId, projectId);
    setProjects((cur) => cur.filter((p) => p.id !== projectId));
    await openProject(null);
  }

  // ───────────── زمان و پخش (پخش را خودِ مانیتور می‌گرداند)
  /**
   * تابعِ پایدار (useCallback) «seek»: جست‌وجو در زمانِ.
   * ورودی: t: number.
   * خروجی: نتیجهٔ setTime().
   * اثر جانبی: تغییر state: setTime.
   * وابسته به: [].
   */
  const seek = useCallback((t: number) => setTime(Math.max(0, Math.min(Math.max(totalRef.current, 0.0001) + 20, t))), []);
  /**
   * تابع «togglePlay»: تغییر وضعیتِ play.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setRate، setTime، setPlaying.
   */
  const togglePlay = () => {
    void engine.resume();
    if (!playing && rate < 0 && ph.get() <= 0) setRate(1);
    if (!playing && ph.get() >= totalRef.current - 0.01 && rate > 0) setTime(0);
    setPlaying((p) => !p);
  };
  /**
   * تابع «step»: گام.
   * ورودی: frames: number.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setPlaying.
   */
  const step = (frames: number) => {
    setPlaying(false);
    seek(ph.get() + frames * (1 / (project.format.fps || 30)));
  };

  // ───────────── ویرایش
  const primaryId = selection[selection.length - 1] ?? null;
  const selected = useMemo(() => findClip(project, primaryId), [project, primaryId]);
  /**
   * تابعِ پایدار (useCallback) «aspectOf»: نسبت تصویر.
   * ورودی: ref: string.
   * خروجی: number.
   * وابسته به: [media].
   */
  const aspectOf = useCallback((ref: string) => {
    const it = media[ref];
    return it && it.width && it.height ? it.width / it.height : 0;
  }, [media]);
  /** هر ویرایش: ریپلِ خودکارِ بعدی‌ها هنگامِ کندکردن، پختنِ دوبارهٔ چیزهای وصل‌به‌ردیاب، و برگرداندنِ نما به ریشه */
  const through = (r: Project, fn: (v: Project) => Project, base?: Project): Project => {
    const v = viewOf(r, path);
    return writeView(r, path, bakeFollowers(autoRipple(base ?? v, fn(v)), aspectOf));
  };
  // ۱۴۰۵/۰۸/۲۳: هویتِ ثابت (useEvent) تا فرزندانِ memo با هر رندر دوباره ساخته نشوند؛ هنوز همیشه آخرین path/media را می‌بینند
  const live = useEvent((fn: (p: Project) => Project) => hist.live((r) => through(r, fn)));
  const apply = useEvent((label: string, fn: (p: Project) => Project) => hist.apply(label, (r) => through(r, fn)));
  /** تغییر در سطحِ ریشه (ردیاب‌ها، تنظیمِ ریپل) */
  const applyRoot = useEvent((label: string, fn: (p: Project) => Project) => hist.apply(label, fn));
  const edit = useMemo(() => ({ live, end: hist.end, apply }), [live, hist.end, apply]);
  const rippleOn = root.auto_ripple !== false;
  const linkedSel = !!selected && selected.clip.type === "media" && !!selected.clip.link && project.tracks.flatMap((t) => t.clips).filter((c) => isMedia(c) && c.link === (selected.clip as MediaClip).link).length > 1;

  /**
   * تابع «trackFor»: ردیابیِ for.
   * ورودی: kind: "video" | "audio" | "text".
   * خروجی: نتیجهٔ project.tracks.find().
   */
  function trackFor(kind: "video" | "audio" | "text") {
    return project.tracks.find((t) => t.kind === kind && !t.locked);
  }

  /**
   * تابع «addFromBin»: افزودنِ سطل رسانهٔ from.
   * ورودی: item: MediaItem، trackId?: string، at?: number.
   * خروجی: بدون مقدار.
   */
  function addFromBin(item: MediaItem, trackId?: string, at?: number) {
    if (item.ref.startsWith("sticker:") && !trackId) {
      addSticker(item);
      return;
    }
    const kind = item.kind === "audio" ? "audio" : "video";
    const tr = project.tracks.find((t) => t.id === trackId && t.kind === kind && !t.locked) ?? (item.kind === "audio" ? (project.tracks.find((t) => t.kind === "audio" && !t.locked && t.role === "music") ?? trackFor("audio")) : trackFor("video"));
    if (!tr) return;
    const first = !hasClips;
    apply(`افزودن «${item.title}»`, (pr) => {
      let next = addMedia(pr, tr.id, item, at ?? ph.get());
      if (first && item.kind === "video" && item.width && item.height) {
        const ar = item.width / item.height;
        next = { ...next, format: ar > 1.2 ? { ...next.format, width: 1920, height: 1080, preset: "wide" } : ar > 0.9 ? { ...next.format, width: 1080, height: 1080, preset: "square" } : next.format };
      }
      return next;
    });
  }

  /** متنِ تازه در سرِ پخش؛ همان انتخاب می‌شود تا ویژگی‌هایش در تبِ «متن» باز شود */
  function newText() {
    const tt = project.tracks.find((tr) => tr.kind === "text" && !tr.locked);
    if (!tt) return;
    const id = uid();
    apply("متن", (pr) => addText(pr, tt.id, "متنِ تازه", ph.get(), 2.5, { id }));
    setSelection([id]);
    setTab("text");
  }

  /**
   * تابع «splitHere»: تقسیمِ here.
   * ورودی: at = ph.get().
   * خروجی: بدون مقدار.
   */
  function splitHere(at = ph.get()) {
    const t = at;
    apply("تقسیم", (pr) => {
      if (selection.length) return splitMany(pr, withLinked(pr, selection), t);
      return splitMany(pr, pr.tracks.filter((tr) => !tr.locked).flatMap((tr) => tr.clips.map((c) => c.id)), t);
    });
  }

  /**
   * تابع «removeSelected»: حذفِ selected.
   * ورودی: ripple: boolean.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setSelection.
   */
  function removeSelected(ripple: boolean) {
    if (!selection.length) return;
    const ids = selection;
    apply(ripple ? "حذفِ بی‌فاصله" : "حذف", (pr) => (ripple && syncTracks(pr) ? rippleDeleteSync(pr, ids) : deleteClips(pr, ids, ripple)));
    setSelection([]);
  }

  /**
   * تابع «nudge»: nudge.
   * ورودی: frames: number.
   * خروجی: بدون مقدار.
   */
  function nudge(frames: number) {
    if (!selection.length) return;
    const d = frames / (project.format.fps || 30);
    apply("جابه‌جاییِ فریمی", (pr) => moveClips(pr, withLinked(pr, selection), d));
  }

  /**
   * تابع «trimToPlayhead»: کوتاه‌سازیِ نشانگر پخشِ to.
   * ورودی: side: "l" | "r".
   * خروجی: بدون مقدار.
   */
  function trimToPlayhead(side: "l" | "r") {
    const ids = selection.length ? selection : project.tracks.flatMap((t) => t.clips.filter((c) => ph.get() > c.at && ph.get() < clipEnd(c)).map((c) => c.id));
    if (!ids.length) return;
    apply(side === "l" ? "کوتاه تا سرِ پخش (ریپل)" : "کوتاه تا سرِ پخش (ریپل)", (pr) => {
      let next = pr;
      for (const id of withLinked(pr, ids)) next = rippleTrim(next, id, side, ph.get());
      return next;
    });
  }

  /**
   * تابع «copyClips»: رونوشتِ کلیپ.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setClipsBoard، setNotice.
   */
  function copyClips() {
    if (!selection.length) return;
    setClipsBoard(selection.map((id) => findClip(project, id)).filter((f): f is NonNullable<typeof f> => !!f).map((f) => ({ clip: f.clip, kind: f.track.kind })));
    setNotice(`${selection.length} قطعه کپی شد (Ctrl+V = چسباندن در سرِ پخش).`);
  }
  /**
   * تابع «pasteClips»: paste کلیپ.
   * ورودی: prep?: (p: Project) => Project، label = "چسباندن".
   * خروجی: بدون مقدار.
   */
  function pasteClips(prep?: (p: Project) => Project, label = "چسباندن") {
    if (!clipsBoard.length) return;
    const t0 = Math.min(...clipsBoard.map((x) => x.clip.at));
    apply(label, (pr0) => {
      const pr = prep ? prep(pr0) : pr0;
      let next = pr;
      const made: string[] = [];
      for (const { clip, kind } of clipsBoard) {
        const tr = next.tracks.find((t) => t.kind === kind && !t.locked && (!findClip(pr, clip.id) || findClip(pr, clip.id)?.track.id === t.id)) ?? next.tracks.find((t) => t.kind === kind && !t.locked);
        if (!tr) continue;
        const copy = { ...clip, id: `${clip.id}p${Math.random().toString(36).slice(2, 7)}`, at: ph.get() + (clip.at - t0), link: undefined } as AnyClip;
        const spot = freeSpot(tr, copy.at, clipLength(copy));
        if (spot === null) continue;
        copy.at = spot;
        made.push(copy.id);
        next = { ...next, tracks: next.tracks.map((t) => (t.id === tr.id ? { ...t, clips: [...t.clips, copy].sort((a, b) => a.at - b.at) } : t)) };
      }
      return next;
    });
  }

  /**
   * تابع «importSubtitles»: درون‌ریزیِ subtitles.
   * ورودی: ref: string.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setNotice.
   */
  async function importSubtitles(ref: string) {
    try {
      const lines = await videoApi.subtitles(storeId, ref);
      const src = project.tracks.flatMap((t) => t.clips).find((c): c is MediaClip => c.type === "media" && c.ref === ref && selection.includes(c.id));
      if (!src) return;
      const picked = lines.filter((l) => l.end > src.start && l.start < src.end);
      if (picked.length === 0) {
        setNotice("زیرنویسی برای بخشِ استفاده‌شدهٔ این قطعه نیست.");
        return;
      }
      apply("زیرنویس", (pr) => {
        const clips: Partial<TextClip>[] = picked.map((l) => {
          const a = Math.max(l.start, src.start);
          const b = Math.min(l.end, src.end);
          return { text: l.text, at: src.at + (a - src.start) / src.speed, duration: Math.max(0.3, (b - a) / src.speed), label: l.text.slice(0, 20) };
        });
        const tt = pr.tracks.find((t) => t.kind === "text" && !t.locked);
        return addTextClips(pr, tt?.id ?? null, clips);
      });
      setNotice(`${picked.length} خط زیرنویس به ترکِ متن آمد.`);
    } catch (err) {
      setNotice(errorMessage(err));
    }
  }

  /**
   * تابع «insertCaptions»: درجِ زیرنویس.
   * ورودی: clips: Partial<TextClip>[].
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setNotice.
   */
  function insertCaptions(clips: Partial<TextClip>[]) {
    if (!clips.length) return;
    apply("زیرنویسِ خودکار", (pr) => {
      const cap = pr.tracks.find((t) => t.kind === "text" && t.caption);
      return addTextClips(pr, cap?.id ?? null, clips, { caption: true });
    });
    setNotice(`${clips.length} خط زیرنویس روی ترکِ «زیرنویس» آمد؛ هر خط را می‌شود ویرایش و سبکش را عوض کرد.`);
  }

  /**
   * تابع «addBeatMarkers»: افزودنِ نشانگرِ ضرب.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setBeatsBusy، setNotice.
   */
  async function addBeatMarkers() {
    const c = selected && selected.clip.type === "media" ? selected.clip : null;
    if (!c) return;
    setBeatsBusy(true);
    try {
      const r = await fetchBeats(storeId, c.ref);
      const times = r.beats.filter((b) => b >= c.start && b <= c.end).map((b) => srcToTimeline(c, b));
      apply("نشانگرِ ضرب‌ها", (pr) => {
        let next = clearMarkers(pr, "beat");
        for (const t of times) next = addMarker(next, t, "", "beat");
        return next;
      });
      setNotice(`${times.length} ضرب علامت خورد${r.bpm ? ` (حدود ${Math.round(r.bpm)} ضرب در دقیقه)` : ""}. برش‌ها به این نشانگرها می‌چسبند.`);
    } catch (err) {
      setNotice(errorMessage(err));
    } finally {
      setBeatsBusy(false);
    }
  }

  /**
   * تابع «jlCut»: jl برش.
   * ورودی: kind: "J" | "L".
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setNotice.
   */
  function jlCut(kind: "J" | "L") {
    if (!selected || selected.clip.type !== "media") return;
    const r = jlCutOp(project, selected.clip.id, kind);
    if (!r.ok) {
      setNotice(r.message ?? "برش ممکن نشد.");
      return;
    }
    apply(kind === "J" ? "برش J" : "برش L", () => r.project);
    if (r.movedToTrack) setNotice("صدای درازشده با قطعهٔ همسایه‌اش روی یک ترک هم‌زمان می‌شد؛ به یک ترکِ صدای دیگر رفت.");
  }

  /**
   * تابع «uploadVideo»: آپلودِ ویدیو.
   * ورودی: file: File.
   * خروجی: Promise.
   */
  async function uploadVideo(file: File) {
    const res = await upl.start(file);
    if (!res) return;
    uploadRunner.begin();
    const jobId = (res as { job_id?: number | null }).job_id;
    if (jobId) uploadRunner.track(jobId);
    else {
      uploadRunner.fail("ویدیو آپلود شد ولی بررسی‌اش شروع نشد؛ صفحه را تازه کنید.");
      await loadBin();
    }
  }

  /**
   * تابع «buildProxy»: ساختنِ پراکسی.
   * ورودی: item: MediaItem.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setProxyBusy، setNotice.
   */
  async function buildProxy(item: MediaItem) {
    setProxyBusy(item.ref);
    try {
      const r = await videoApi.proxy(storeId, item.ref);
      if (r.job_id) {
        proxyRunner.begin();
        proxyRunner.track(r.job_id);
      } else {
        setProxyBusy(null);
        await loadBin();
      }
    } catch (err) {
      setProxyBusy(null);
      setNotice(errorMessage(err));
    }
  }

  /**
   * تابع «doRender»: do رندر.
   * ورودی: q: "draft" | "final"، override?: Record<string, unknown>.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setRenderStarting، setNotice.
   */
  async function doRender(q: "draft" | "final", override?: Record<string, unknown>) {
    setRenderStarting(true);
    try {
      const id = await saveNow();
      if (!id) {
        setNotice("ذخیرهٔ پروژه نشد؛ رندر شروع نشد.");
        return;
      }
      // «نهایی» همیشه با تنظیماتِ کامل و درست می‌رود (حتی اگر تبِ خروجی دست نخورده باشد)؛ پیش‌نویسِ سریع مثلِ قبل
      const data = JSON.parse(saveRef.current.key) as { export?: Parameters<typeof finalExport>[0] };
      const exp = q === "final" ? finalExport(data.export, override) : override;
      await videoApi.render(storeId, id, q, { data, ...(exp ? { export: exp } : {}) });
    } catch (err) {
      setNotice(errorMessage(err));
    } finally {
      setRenderStarting(false);
    }
  }

  /** یک رندرِ نهایی با تنظیماتِ خروجیِ داده‌شده (برای صفِ چندخروجی)؛ خطا را به صورتِ نتیجه برمی‌گرداند نه استثنا */
  async function renderOne(override: Record<string, unknown>): Promise<{ ok: true } | { ok: false; full?: boolean; message: string }> {
    try {
      const id = await saveNow();
      if (!id) return { ok: false, message: "ذخیرهٔ پروژه نشد؛ رندر شروع نشد." };
      const data = JSON.parse(saveRef.current.key) as { export?: Parameters<typeof finalExport>[0] };
      await videoApi.render(storeId, id, "final", { data, export: finalExport(data.export, override) });
      return { ok: true };
    } catch (err) {
      const code = (err as { response?: { data?: { error?: { code?: string } } } }).response?.data?.error?.code;
      return { ok: false, full: code === "queue_full", message: errorMessage(err) };
    }
  }

  // «جمع‌کردنِ فایل‌های پروژه»: یک zip از پروژه و همهٔ فایل‌های اصلی؛ ساختنش یک job است و آماده که شد دانلود شروع می‌شود
  async function collectProject() {
    try {
      setNotice("در حال فرستادنِ درخواستِ جمع‌کردنِ فایل‌ها…");
      const id = await saveNow();
      if (!id) { setNotice("ذخیرهٔ پروژه نشد؛ کار شروع نشد."); return; }
      const { job_id } = await videoApi.collect(storeId, id);
      for (let i = 0; i < 900; i++) {
        await new Promise((r) => setTimeout(r, 2000));
        const { data: job } = await api.get<{ state: string; error?: string; current_step_label?: string; result?: { url: string; files: number; bytes: number; skipped: string[]; name: string } }>(`/jobs/${job_id}/`);
        if (job.state === "FAILED" || job.state === "CANCELLED") { setNotice(job.error || "جمع‌کردنِ فایل‌ها انجام نشد."); return; }
        if (job.state === "COMPLETED" && job.result) {
          const r = job.result;
          const a = document.createElement("a");
          a.href = r.url;
          a.download = r.name;
          document.body.appendChild(a);
          a.click();
          a.remove();
          setNotice(`بسته آماده شد: ${fa(r.files)} فایل، ${fa((r.bytes / 1048576).toFixed(1))} مگابایت؛ دانلود شروع شد.${r.skipped.length ? ` ${fa(r.skipped.length)} مورد کنار گذاشته شد (فهرستش داخلِ manifest.json است).` : ""}`);
          return;
        }
        setNotice(job.current_step_label || "در حال جمع‌کردنِ فایل‌ها…");
      }
      setNotice("جمع‌کردنِ فایل‌ها بیش از حد طول کشید؛ بعداً دوباره امتحان کنید.");
    } catch (err) {
      setNotice(errorMessage(err));
    }
  }

  // «رندر و جایگزینی»: قطعه‌های انتخاب‌شده روی سرور پخته می‌شوند و فایلِ حاصل جایشان می‌نشیند
  const latestView = useRef(project);
  latestView.current = project;
  const replacing = useRef(false);
  /**
   * تابع «renderReplaceSelected»: رندرِ selected جایگزینی.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setNotice؛ زمان‌بندی (setTimeout).
   */
  async function renderReplaceSelected() {
    if (replacing.current) { setNotice("یک «رندر و جایگزینی» در حال انجام است؛ کمی صبر کنید."); return; }
    const spec = replaceSpec(project, selection);
    if (!spec.ok) { setNotice(spec.error); return; }
    replacing.current = true;
    try {
      setNotice("در حال فرستادنِ قطعه‌ها برای پختن روی سرور…");
      const id = await saveNow();
      if (!id) { setNotice("ذخیرهٔ پروژه نشد؛ کار شروع نشد."); return; }
      const { job_id } = await videoApi.render(storeId, id, "final", { data: { ...spec.data, sequences: root.sequences }, export: { replace: true } });
      for (let i = 0; i < 600; i++) {
        await new Promise((r) => setTimeout(r, 3000));
        const got = await videoApi.renders(storeId, id) as { jobs: { id: number; state: string; error: string; label: string; percent: number; active: boolean }[]; replaced?: Record<string, { ref: string; seconds: number; has_audio: boolean }> };
        const st = pollJob(got.jobs, got.replaced ?? {}, job_id);
        if (st.phase === "wait") { setNotice(`در حال پختن روی سرور… ${st.percent ? `${fa(st.percent)}٪` : ""} ${st.label}`.trim()); continue; }
        if (st.phase === "failed") { setNotice(st.message); return; }
        await loadBin();
        const next = applyReplace(latestView.current, spec, st.rendered);
        if (!next) { setNotice("در این فاصله قطعه‌ها عوض شدند؛ جایگزین نشد. فایلِ پخته‌شده در رسانه‌ها هست و می‌توانید دستی بگذارید."); return; }
        apply("رندر و جایگزینی", () => next);
        setNotice("قطعه‌ها پخته و جایگزین شدند (برگشت: Ctrl+Z؛ فایلِ پخته‌شده در رسانه‌ها می‌ماند).");
        return;
      }
      setNotice("پختن بیش از حد طول کشید؛ بعداً از تبِ «خروجی» نتیجه را ببینید.");
    } catch (err) {
      setNotice(errorMessage(err));
    } finally {
      replacing.current = false;
    }
  }

  // ───────────── ابزارهای ویژه: LUT، مات، ردیاب، توالیِ تودرتو، مولتی‌کم، شکل و استیکر
  /**
   * تابعِ پایدار (useCallback) «loadLuts»: بارگذاریِ LUT.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setLuts.
   * وابسته به: [storeId].
   */
  const loadLuts = useCallback(async () => {
    try {
      setLuts(await videoApi.luts(storeId));
    } catch {
      /* بعداً دوباره */
    }
  }, [storeId]);
  /**
   * تابعِ پایدار (useCallback) «loadMattes»: بارگذاریِ mattes.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setMattes.
   * وابسته به: [storeId].
   */
  const loadMattes = useCallback(async () => {
    try {
      setMattes(await videoApi.mattes(storeId));
    } catch {
      /* بعداً دوباره */
    }
  }, [storeId]);
  useEffect(() => {
    void loadLuts();
    void loadMattes();
    void videoApi.matteStatus(storeId).then(setMatteStatus).catch(() => null);
    void videoApi.renderWhere(storeId).then(setWhere).catch(() => null);
  }, [storeId, loadLuts, loadMattes]);
  useEffect(() => {
    if (tab === "out") void videoApi.renderWhere(storeId).then(setWhere).catch(() => null);
    if (tab !== "pro") setPickRegion(false);
  }, [tab, storeId]);
  useEffect(() => {
    // ۱۴۰۵/۰۸/۲۳: فقط وقتی واقعاً در حالِ ویرایشِ ماسک بودیم؛ قبلاً با هر تغییرِ پروژه (هر پیکسلِ کشیدن) یک setStateِ بی‌اثر یک رندرِ اضافهٔ فضای کار می‌ساخت
    if (editingMask && (!selected || selected.clip.type !== "media" || selected.clip.mask?.shape !== "bezier")) setEditingMask(false);
  }, [selected, editingMask]);

  // LUT هایی که پروژه (و توالی‌هایش) به کار برده؛ متنشان یک بار خوانده می‌شود
  const usedLuts = useMemo(() => {
    const keys = new Set<string>();
    /**
     * تابع «visit»: visit.
     * ورودی: tracks: Project["tracks"].
     * خروجی: نتیجهٔ tracks.forEach().
     */
    const visit = (tracks: Project["tracks"]) => tracks.forEach((t) => t.clips.forEach((c) => { if (isMedia(c) && c.lut) keys.add(c.lut.key); }));
    visit(committed.tracks);
    Object.values(committed.sequences ?? {}).forEach((q) => visit(q.tracks));
    return [...keys];
  }, [committed]);
  const lutLoading = useRef(new Set<string>());
  useEffect(() => {
    for (const key of usedLuts) {
      if (lutData[key] || lutLoading.current.has(key)) continue;
      lutLoading.current.add(key);
      videoApi.lutText(storeId, key).then((txt) => setLutData((cur) => ({ ...cur, [key]: parseCube(txt) }))).catch(() => lutLoading.current.delete(key));
    }
  }, [usedLuts, lutData, storeId]);
  const matteMeta = useMemo(() => Object.fromEntries(mattes.map((m) => [m.key, { url: m.url, s0: m.s0 }])), [mattes]);

  /**
   * تابع «importLut»: درون‌ریزیِ LUT.
   * ورودی: file: File.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setLutBusy، setNotice.
   */
  async function importLut(file: File) {
    setLutBusy(true);
    try {
      const row = await videoApi.uploadLut(storeId, file);
      await loadLuts();
      setNotice(`LUT «${row.title}» (${row.size}³) وارد شد؛ قطعه‌ای را انتخاب و روی آن بزنید.`);
    } catch (err) {
      setNotice(errorMessage(err));
    } finally {
      setLutBusy(false);
    }
  }
  /**
   * تابع «deleteLut»: حذفِ LUT.
   * ورودی: key: string.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setNotice.
   */
  async function deleteLut(key: string) {
    try {
      await videoApi.deleteLut(storeId, key);
      /**
       * تابع «strip»: نوار.
       * ورودی: tracks: Project["tracks"].
       * خروجی: نتیجهٔ tracks.map().
       */
      const strip = (tracks: Project["tracks"]) => tracks.map((t) => ({ ...t, clips: t.clips.map((c) => (isMedia(c) && c.lut?.key === key ? ({ ...c, lut: undefined } as MediaClip) : c)) }));
      applyRoot("حذفِ LUT", (r) => ({ ...r, tracks: strip(r.tracks), sequences: Object.fromEntries(Object.entries(r.sequences ?? {}).map(([k, q]) => [k, { ...q, tracks: strip(q.tracks) }])) }));
      await loadLuts();
    } catch (err) {
      setNotice(errorMessage(err));
    }
  }

  /**
   * تابع «jobResult»: نتیجهٔ کار.
   * ورودی: id: number | null.
   * خروجی: Promise ⇐ Promise<T | null>.
   * اثر جانبی: فراخوانی GET /jobs/{…}/.
   */
  const jobResult = async <T,>(id: number | null): Promise<T | null> => {
    if (id === null) return null;
    const { data } = await api.get<Job>(`/jobs/${id}/`);
    return (data.result as T | undefined) ?? null;
  };

  // ردیابی
  const trackJob = useRef<{ id: number | null; ref: string; size: [number, number]; region: { x: number; y: number; w: number; h: number } }>({ id: null, ref: "", size: [0, 0], region: { x: 0, y: 0, w: 0, h: 0 } });
  const trackRunner = useJobRunner(async () => {
    try {
      const r = await jobResult<TrackResult>(trackJob.current.id);
      if (!r || !r.samples?.length) throw new Error("مسیری برنگشت.");
      const n = (root.trackers?.length ?? 0) + 1;
      const t = trackerFromResult(`ردیاب ${n}`, trackJob.current.ref, trackJob.current.size, trackJob.current.region, r);
      applyRoot("ردیابِ تازه", (rt) => ({ ...rt, trackers: [...(rt.trackers ?? []), t] }));
      setNotice(`ردیاب ${n} ساخته شد (${r.samples.length} نمونه، ${r.engine.startsWith("node") ? "روی سرورِ پردازش" : "روی سرورِ سایت"})${r.lost_at !== null ? " — ردیابی در ثانیهٔ " + r.lost_at.toFixed(1) + " از دست رفت و همان‌جا تمام شد" : ""}. حالا چیزی را به آن وصل کنید.`);
    } catch (err) {
      setTrackErr(errorMessage(err));
    } finally {
      setTrackMsg(null);
    }
  });
  useEffect(() => {
    if (trackRunner.error) {
      setTrackErr(trackRunner.error);
      setTrackMsg(null);
    }
  }, [trackRunner.error]);

  /**
   * تابع «startTrack»: شروعِ ترک.
   * ورودی: opts: { fps: number; seconds: number }.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setTrackErr، setTrackMsg، setPickRegion.
   */
  async function startTrack(opts: { fps: number; seconds: number }) {
    const c = selected && isMedia(selected.clip) ? selected.clip : null;
    if (!c || c.kind !== "video" || !region) return;
    if (c.reverse || c.freeze) {
      setTrackErr("روی قطعهٔ وارونه یا فریمِ ثابت ردیابی ممکن نیست.");
      return;
    }
    const item = media[c.ref];
    const fa = project.format.width / project.format.height;
    const sa = item?.width && item?.height ? item.width / item.height : fa;
    const [ax, ay] = frameToSource(c, ph.get(), region.x, region.y, fa, sa);
    const [bx, by] = frameToSource(c, ph.get(), region.x + region.w, region.y + region.h, fa, sa);
    const reg = { x: Math.max(0, Math.min(ax, bx)), y: Math.max(0, Math.min(ay, by)), w: Math.max(0.02, Math.abs(bx - ax)), h: Math.max(0.02, Math.abs(by - ay)) };
    const s0 = Math.max(c.start, Math.min(c.end - 0.3, srcTimeAt(c, Math.max(c.at, Math.min(clipEnd(c), ph.get())))));
    const s1 = Math.min(c.end, s0 + opts.seconds);
    setTrackErr(null);
    setTrackMsg("در حالِ ردیابی…");
    setPickRegion(false);
    try {
      trackRunner.begin();
      const r = await videoApi.track(storeId, { ref: c.ref, s0, s1, region: reg, fps: opts.fps });
      trackJob.current = { id: r.job_id, ref: c.ref, size: [item?.width ?? 0, item?.height ?? 0], region: reg };
      trackRunner.track(r.job_id);
    } catch (err) {
      trackRunner.fail(errorMessage(err));
      setTrackErr(errorMessage(err));
      setTrackMsg(null);
    }
  }
  /**
   * تابع «attachSelected»: پیوستِ selected.
   * ورودی: trackerId: string، mask: boolean.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setNotice.
   */
  function attachSelected(trackerId: string, mask: boolean) {
    if (!selected) return;
    const r = attachTo(project, { clipId: selected.clip.id, mask }, trackerId, ph.get(), aspectOf);
    if (r.message) setNotice(r.message);
    else apply(mask ? "اتصالِ ماسک به ردیاب" : "اتصال به ردیاب", () => r.project);
  }

  // مات (حذفِ پس‌زمینه)
  const matteJob = useRef<number | null>(null);
  const matteRunner = useJobRunner(async () => {
    try {
      const r = await jobResult<MatteRow>(matteJob.current);
      await loadMattes();
      if (r?.key && selected && isMedia(selected.clip)) {
        const id = selected.clip.id;
        apply("ماتِ حذفِ پس‌زمینه", (pr) => updateClip(pr, id, { matte: { key: r.key } }));
      }
      setNotice("ماتِ حذفِ پس‌زمینه ساخته و روی قطعه اعمال شد؛ برای دیدنِ تمیزیِ لبه‌ها «پیش‌نمایشِ دقیق» را بزنید.");
    } catch (err) {
      setMatteErr(errorMessage(err));
    } finally {
      setMatteMsg(null);
    }
  });
  useEffect(() => {
    if (matteRunner.error) {
      setMatteErr(matteRunner.error);
      setMatteMsg(null);
    }
  }, [matteRunner.error]);
  /**
   * تابع «makeMatte»: ساختنِ مات.
   * ورودی: fps: number.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setMatteErr، setMatteMsg.
   */
  async function makeMatte(fps: number) {
    const c = selected && isMedia(selected.clip) ? selected.clip : null;
    if (!c || c.kind !== "video") return;
    setMatteErr(null);
    setMatteMsg("در حالِ ساختنِ مات روی سرورِ پردازش…");
    try {
      matteRunner.begin();
      const r = await videoApi.startMatte(storeId, { ref: c.ref, s0: c.start, s1: Math.min(c.end, c.start + (matteStatus?.max_seconds ?? 20)), fps });
      matteJob.current = r.job_id;
      matteRunner.track(r.job_id);
    } catch (err) {
      matteRunner.fail(errorMessage(err));
      setMatteErr(errorMessage(err));
      setMatteMsg(null);
    }
  }

  // مولتی‌کم
  const syncJob = useRef<{ id: number | null; labels: Record<string, string> }>({ id: null, labels: {} });
  const syncRunner = useJobRunner(async () => {
    try {
      const r = await jobResult<SyncResult>(syncJob.current.id);
      if (!r) throw new Error("جوابی نیامد.");
      setSyncRows(r.offsets.map((o) => ({ ref: o.ref, label: syncJob.current.labels[o.ref] ?? o.ref, offset: o.offset, confidence: o.confidence, ok: o.ok })));
    } catch (err) {
      setSyncErr(errorMessage(err));
    } finally {
      setSyncBusy(false);
    }
  });
  useEffect(() => {
    if (syncRunner.error) {
      setSyncErr(syncRunner.error);
      setSyncBusy(false);
    }
  }, [syncRunner.error]);
  /**
   * تابع «selectedVideos»: videos selected.
   * خروجی: MediaClip[].
   */
  const selectedVideos = (): MediaClip[] => {
    const seen = new Set<string>();
    const out: MediaClip[] = [];
    for (const id of selection) {
      const f = findClip(project, id);
      if (f && isMedia(f.clip) && f.clip.kind === "video" && !seqIdOf(f.clip) && !seen.has(f.clip.ref)) {
        seen.add(f.clip.ref);
        out.push(f.clip);
      }
    }
    return out;
  };
  /**
   * تابع «syncAngles»: همگام‌سازیِ angles.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setSyncErr، setSyncRows، setSyncBusy.
   */
  async function syncAngles() {
    const vids = selectedVideos();
    if (vids.length < 2) return;
    setSyncErr(null);
    setSyncRows(null);
    setSyncBusy(true);
    try {
      syncRunner.begin();
      const r = await videoApi.syncAngles(storeId, vids.map((v) => v.ref));
      syncJob.current = { id: r.job_id, labels: Object.fromEntries(vids.map((v) => [v.ref, media[v.ref]?.title ?? v.label])) };
      syncRunner.track(r.job_id);
    } catch (err) {
      syncRunner.fail(errorMessage(err));
      setSyncErr(errorMessage(err));
      setSyncBusy(false);
    }
  }
  /**
   * تابع «makeMulticam»: ساختنِ چنددوربینه.
   * ورودی: useSync: boolean.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setNotice، setSelection، setSyncRows.
   */
  function makeMulticam(useSync: boolean) {
    const vids = selectedVideos();
    if (vids.length < 2) return;
    const angles: AngleSource[] = vids.map((v) => ({ ref: v.ref, label: (media[v.ref]?.title ?? v.label).slice(0, 30), duration: media[v.ref]?.duration || v.src || v.end, has_audio: !!(media[v.ref]?.has_audio ?? v.has_audio) }));
    const offsets = vids.map((v) => (useSync ? syncRows?.find((r) => r.ref === v.ref)?.offset ?? 0 : 0));
    const at = Math.min(...vids.map((v) => v.at));
    const gone = new Set(withLinked(project, selection));
    const base: Project = { ...project, tracks: project.tracks.map((t) => ({ ...t, clips: t.clips.filter((c) => !gone.has(c.id)) })) };
    const r = createMulticam(base, angles, offsets, at, Math.max(0, angles.findIndex((a) => a.has_audio)));
    if (!r) {
      setNotice("مولتی‌کم ساخته نشد.");
      return;
    }
    apply("ساختِ مولتی‌کم", () => r.project);
    setSelection([r.clipId]);
    setSyncRows(null);
    setNotice("مولتی‌کم ساخته شد؛ در تبِ «ابزارها» زاویه را انتخاب کنید یا با کلیدهای ۱ تا ۹ در حینِ پخش برش بزنید.");
  }
  const multicamSel = (() => {
    if (!selected || !isMedia(selected.clip)) return null;
    const sid = seqIdOf(selected.clip);
    const seq = sid ? root.sequences?.[sid] : undefined;
    return sid && seq?.multicam ? { sid, clip: selected.clip, info: seq.multicam } : null;
  })();
  /**
   * تابع «cutToAngle»: برش به زاویه.
   * ورودی: angle: number.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setAngleAt، setNotice.
   */
  function cutToAngle(angle: number) {
    if (!multicamSel) return;
    const tn = srcTimeAt(multicamSel.clip, Math.max(multicamSel.clip.at, Math.min(clipEnd(multicamSel.clip), ph.get())));
    const r = setAngleAt(project, multicamSel.sid, tn, angle);
    if (r.message) setNotice(r.message);
    else apply(`برش به زاویهٔ ${angle + 1}`, () => r.project);
  }

  // توالیِ تودرتو
  function nestSelection() {
    const r = nestClips(project, selection, "توالیِ تودرتو");
    if (!r) return;
    apply("ساختِ توالیِ تودرتو", () => r.project);
    setSelection([r.clipId]);
    setNotice("توالیِ تودرتو ساخته شد؛ «باز کردن برای ویرایش» داخلش می‌برد.");
  }
  /**
   * تابع «openSeq»: بازکردنِ دنباله.
   * ورودی: id: string.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setPlaying، setPath، setSelection، setTime و 1 مورد دیگر.
   */
  function openSeq(id: string) {
    setPlaying(false);
    setPath((p) => [...p, id]);
    setSelection([]);
    setTime(0);
    setExact(null);
  }
  /**
   * تابع «closeSeq»: بستنِ دنباله.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setPlaying، setPath، setSelection، setTime.
   */
  function closeSeq() {
    setPlaying(false);
    setPath((p) => p.slice(0, -1));
    setSelection([]);
    setTime(0);
  }

  // قطعِ خودکار روی ضرب‌ها
  function beatCut(mode: "split" | "fit" | "snap", every: number) {
    const beats = beatTimes(project);
    if (!beats.length) {
      setNotice("اول ضرب‌ها را پیدا کنید.");
      return;
    }
    if (mode === "snap") {
      const r = beatSnap(project, beats);
      if (!r.snapped) setNotice("برشی نزدیکِ ضرب (تا ۰٫۲۵ ثانیه) پیدا نشد.");
      else {
        apply("چسباندنِ برش‌ها به ضرب", () => r.project);
        setNotice(`${r.snapped} برش به ضرب چسبید.`);
      }
      return;
    }
    if (!selection.length) {
      setNotice("اول قطعه(ها) را انتخاب کنید.");
      return;
    }
    if (mode === "split") {
      const r = beatSplit(project, selection, beats, every);
      if (!r.cuts) setNotice("ضربی داخلِ قطعهٔ انتخاب‌شده نیفتاد.");
      else {
        apply("برش روی ضرب‌ها", () => r.project);
        setNotice(`${r.cuts} برش روی ضرب‌ها خورد.`);
      }
    } else {
      const r = beatFit(project, selection, beats, every);
      if (!r.made) setNotice("جایی برای چیدنِ قطعه‌ها نبود (ضرب کم است یا قطعه‌ای از نوعِ صدا انتخاب شده).");
      else {
        apply("مونتاژِ روی ضرب", () => r.project);
        setNotice(`${r.made} قطعه روی بازه‌های بینِ ضرب‌ها نشست.`);
      }
    }
  }

  // شکل و استیکر: روی بالاترین ترکِ تصویر
  function placeOnTop(pr: Project, clip: MediaClip): Project {
    let q = pr;
    let tr = [...q.tracks].reverse().find((t) => t.kind === "video" && !t.locked);
    if (!tr || overlaps(tr, clip.at, clipLength(clip))) {
      q = addTrack(q, "video");
      tr = q.tracks.filter((t) => t.kind === "video").slice(-1)[0];
    }
    const tid = tr.id;
    return { ...q, tracks: q.tracks.map((t) => (t.id === tid ? { ...t, clips: [...t.clips, clip].sort((a, b) => a.at - b.at) } : t)) };
  }
  /**
   * تابع «overlayBox»: کادرِ پوشش.
   * خروجی: شیء {width, height, x, y}.
   */
  function overlayBox() {
    const bw = 0.4;
    return { width: bw, height: Math.min(0.9, (bw * project.format.width) / project.format.height), x: 0.3, y: 0.3 };
  }
  /**
   * تابع «addShape»: افزودنِ شکل.
   * ورودی: kind: ShapeKind.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setSelection، setTab.
   */
  function addShape(kind: ShapeKind) {
    const box = overlayBox();
    const id = uid();
    const clip: MediaClip = {
      id, type: "media", ref: "shape", label: SHAPES.find((x) => x.key === kind)?.title ?? kind, kind: "image", at: ph.get(), start: 0, end: 3, src: 0, opacity: 1, ...box, y: Math.max(0, 0.5 - box.height / 2), volume: 1, speed: 1,
      fit: "stretch", fade_in: 0, fade_out: 0, audio_on: false, has_audio: false, effects: [], transition: null, shape: defaultShape(kind),
    };
    apply("شکل", (pr) => placeOnTop(pr, clip));
    setSelection([id]);
    setTab("clip");
  }
  /**
   * تابع «addSticker»: افزودنِ sticker.
   * ورودی: item: MediaItem.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setSelection، setTab.
   */
  function addSticker(item: MediaItem) {
    const box = overlayBox();
    const id = uid();
    const clip: MediaClip = { ...newMediaClip(item, ph.get()), id, end: 4, ...box, y: Math.max(0, 0.5 - box.height / 2), fit: "contain" };
    apply(`استیکر «${item.title}»`, (pr) => placeOnTop(pr, clip));
    setSelection([id]);
    setTab("clip");
  }

  const onWbPick = useEvent((fx: number, fy: number) => finishWbPick(fx, fy));
  const maskClip = editingMask && selected && isMedia(selected.clip) && selected.clip.mask?.shape === "bezier" ? selected.clip : null;
  // ۱۴۰۵/۰۸/۲۳: JSXِ لایهٔ تعاملی با useMemo ثابت می‌ماند تا مانیتور (memo) با هر رندرِ بی‌ربط دوباره ساخته نشود
  const pickOverlay = useMemo(() => (picker === "wb" ? (
    <PointOverlay hint="روی بخشی از تصویر که باید سفید یا خاکستری باشد کلیک کنید (Esc = انصراف)" onCancel={() => setPicker(null)} onPick={onWbPick} />
  ) : pickRegion ? (
    <RegionOverlay rect={region} onRect={setRegion} />
  ) : maskClip ? (
    <BezierLive
      project={project} clip={maskClip}
      onLive={(points) => live((pr) => updateClip(pr, maskClip.id, { mask: { ...maskClip.mask!, points } }))}
      onEnd={(l) => hist.end(l)}
    />
  ) : undefined), [picker, pickRegion, region, maskClip, project, live, hist.end, onWbPick]);

  // ───────────── کلیدهای میان‌بر
  // ۱۴۰۵/۰۸/۲۳: قبلاً این effect وابستگی نداشت و با هر رندر گوشی را برمی‌داشت و دوباره می‌گذاشت. حالا یک بار مشترک می‌شود و هر بار آخرین closure را صدا می‌زند.
  const onKeyRef = useRef<(e: KeyboardEvent) => void>(() => undefined);
  onKeyRef.current = (() => {
    /**
     * رویدادگردان «onKey»: رویدادِ کلید.
     * ورودی: e: KeyboardEvent.
     * خروجی: بدون مقدار.
     * اثر جانبی: تغییر state: setHelp، setClipboard، setNotice، setSelection و 5 مورد دیگر.
     */
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if (t instanceof HTMLTextAreaElement || t instanceof HTMLSelectElement) return;
      if (t instanceof HTMLInputElement && !["range", "checkbox"].includes(t.type)) return;
      const ctrl = e.ctrlKey || e.metaKey;
      const rawKey = e.key;
      // روی صفحه‌کلیدِ فارسی هم «س» همان S است (کلیدِ فیزیکی)
      const k = latinKey(e);
      const lower = k.toLowerCase();
      if (rawKey === "?" || rawKey === "؟") { e.preventDefault(); setHelp((v) => !v); return; }
      if (ctrl && lower === "z") { e.preventDefault(); e.shiftKey ? hist.redo() : hist.undo(); return; }
      if (ctrl && lower === "y") { e.preventDefault(); hist.redo(); return; }
      if (ctrl && lower === "d" && selection.length) { e.preventDefault(); apply("تکرار", (pr) => duplicateClips(pr, selection)); return; }
      if (ctrl && e.shiftKey && lower === "c" && selected?.clip.type === "media") { e.preventDefault(); setClipboard(copyAttrs(selected.clip, ["transform", "color", "effects", "audio", "chroma", "blend"])); setNotice("ویژگی‌های قطعه کپی شد."); return; }
      if (ctrl && e.shiftKey && lower === "v") { e.preventDefault(); if (clipboard) apply("چسباندنِ ویژگی‌ها", (pr) => pasteAttrs(pr, selection, clipboard)); return; }
      if (ctrl && lower === "c") { e.preventDefault(); copyClips(); return; }
      if (ctrl && lower === "v") { e.preventDefault(); pasteClips(); return; }
      if (ctrl && lower === "a") { e.preventDefault(); setSelection(project.tracks.flatMap((tr) => tr.clips.map((c) => c.id))); return; }
      if (ctrl) return;
      if (k === " " || lower === "k") { e.preventDefault(); if (k === " " || playing) togglePlay(); else setPlaying(false); return; }
      if (lower === "l") { void engine.resume(); setRate((r) => (playing && r >= 1 && r < 4 ? r * 2 : 1)); setPlaying(true); return; }
      if (lower === "j") { void engine.resume(); setRate((r) => (playing && r <= -1 && r > -4 ? r * 2 : -1)); setPlaying(true); return; }
      if (e.altKey && (k === "ArrowLeft" || k === "ArrowRight")) { e.preventDefault(); nudge((k === "ArrowLeft" ? -1 : 1) * (e.shiftKey ? 5 : 1)); return; }
      // «,» و «.» = جابه‌جاییِ فریم‌به‌فریمِ قطعهٔ انتخابی (Shift = ۱۰ فریم)؛ با Alt فقط لبهٔ شروعِ قطعه
      if ((e.code === "Comma" || e.code === "Period" || k === "," || k === "." || k === "<" || k === ">") && selection.length) {
        e.preventDefault();
        const back = e.code === "Comma" || k === "," || k === "<";
        const n = (back ? -1 : 1) * (e.shiftKey ? 10 : 1);
        apply(e.altKey ? "کوتاه‌کردنِ فریمیِ شروع" : "جابه‌جاییِ فریمی", (pr) => nudgeEdge(pr, selection, e.altKey ? "l" : "pos", n, project.format.fps || 30));
        return;
      }
      if (k === "ArrowLeft") { e.preventDefault(); e.shiftKey ? seek(ph.get() - 1) : step(-1); return; }
      if (k === "ArrowRight") { e.preventDefault(); e.shiftKey ? seek(ph.get() + 1) : step(1); return; }
      if (k === "ArrowUp" || k === "ArrowDown") {
        e.preventDefault();
        const pts = Array.from(new Set([0, ...project.tracks.flatMap((tr) => tr.clips.flatMap((c) => [c.at, clipEnd(c)])), ...(project.markers ?? []).map((m) => m.t)])).sort((a, b) => a - b);
        const next = k === "ArrowUp" ? [...pts].reverse().find((x) => x < ph.get() - 0.02) : pts.find((x) => x > ph.get() + 0.02);
        if (next !== undefined) seek(next);
        return;
      }
      if (k === "Home") { seek(0); return; }
      if (k === "End") { seek(totalRef.current); return; }
      if (k === "Escape") { setSelection([]); setExact(null); return; }
      if (lower === "s") { splitHere(); return; }
      if (k === "Delete" || k === "Backspace") { e.preventDefault(); removeSelected(e.shiftKey); return; }
      if (lower === "q") { trimToPlayhead("l"); return; }
      if (lower === "w") { trimToPlayhead("r"); return; }
      if (lower === "i") { apply("ورودی", (pr) => ({ ...pr, inout: { in: ph.get(), out: Math.max(pr.inout?.out ?? ph.get() + 5, ph.get() + 0.1) } })); return; }
      if (lower === "o") { apply("خروجی", (pr) => ({ ...pr, inout: { in: Math.min(pr.inout?.in ?? 0, ph.get() - 0.1 > 0 ? ph.get() - 0.1 : 0), out: ph.get() } })); return; }
      if (lower === "x" && e.altKey) { apply("پاک‌کردنِ ورودی/خروجی", (pr) => ({ ...pr, inout: null })); return; }
      if (lower === "m") { apply("نشانگر", (pr) => addMarker(pr, ph.get(), "")); return; }
      if (lower === "t") { newText(); return; }
      if (/^[1-9]$/.test(k) && multicamSel) { e.preventDefault(); cutToAngle(Number(k) - 1); return; }
      const toolKey: Record<string, Tool> = { v: "select", c: "razor", a: "trackfwd", b: "ripple", n: "roll", y: "slip", u: "slide", r: "rate" };
      if (toolKey[lower]) { setTool(toolKey[lower]); return; }
      if (k === "+" || k === "=") { setPx((v) => Math.min(400, v * 1.25)); return; }
      if (k === "-") { setPx((v) => Math.max(8, v / 1.25)); return; }
      if (k === "\\") { setPx(Math.max(8, Math.min(200, 700 / Math.max(5, totalRef.current)))); }
    };
    return onKey;
  })();
  useEffect(() => {
    countRender("keydownSubscribe");
    /**
     * رویدادگردان «onKey»: رویدادِ کلید.
     * ورودی: e: KeyboardEvent.
     * خروجی: نتیجهٔ onKeyRef.current().
     */
    const onKey = (e: KeyboardEvent) => onKeyRef.current(e);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const hasSubtitleSource = !!selected && selected.clip.type === "media" && selected.clip.kind === "video" && /^(video|edited|script):/.test(selected.clip.ref);
  const proxyNeeded = selected && selected.clip.type === "media" && media[selected.clip.ref]?.proxy === "needed";

  /**
   * تابع «tlButton»: tl دکمه.
   * ورودی: label: string، title: string، onClick: () => void، extra?: { disabled?: boolean; on?:
   * boolea….
   * خروجی: JSX.
   */
  const tlButton = (label: string, title: string, onClick: () => void, extra: { disabled?: boolean; on?: boolean; test?: string; cls?: string } = {}) => (
    <button type="button" className={`ws-btn ${extra.cls ?? ""} ${extra.on ? "is-on" : ""}`} title={title} onClick={onClick} disabled={extra.disabled} data-testid={extra.test}>{label}</button>
  );

  /**
   * تابع «exactRange»: بازهٔ دقیق.
   * خروجی: شیء {t0, t1}.
   */
  const exactRange = () => {
    const io = project.inout;
    const a = io ? io.in : Math.max(0, ph.get() - 1);
    const b = io ? Math.min(io.out, a + 20) : Math.min(Math.max(totalRef.current, a + 1), a + 7);
    return { t0: a, t1: b };
  };

  const onGizmo = useEvent((id: string, patch: Partial<MediaClip> | Partial<TextClip>, final: boolean) => {
    if (final) apply("جابه‌جایی روی تصویر", (pr) => updateClip(pr, id, patch));
    else live((pr) => updateClip(pr, id, patch));
  });
  /** «برشِ قاب» (CropOverlay): پنجرهٔ برشِ منبع؛ هنگامِ کشیدن زنده، با رها شدن یک گامِ برگشت. extra = ویژگی‌های هم‌زمان (مثلاً fit) */
  const onReframe = useEvent((id: string, reframe: MediaClip["reframe"], final: boolean, extra?: Partial<MediaClip>) => {
    const patch: Partial<MediaClip> = { reframe, ...(extra ?? {}) };
    if (final) apply("برشِ قاب", (pr) => updateClip(pr, id, patch));
    else live((pr) => updateClip(pr, id, patch));
  });

  // ───────────── رنگِ خودکار و قطره‌چکانِ تعادلِ سفید
  /**
   * تابع «addAdjustmentLayer»: افزودنِ لایهٔ تنظیم.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setSelection، setTab، setNotice.
   */
  function addAdjustmentLayer() {
    const span = adjustmentSpan(project, ph.get());
    const made = addAdjustment(project, ph.get(), span);
    apply("لایهٔ تنظیم", () => made.project);
    setSelection([made.id]);
    setTab("color");
    setNotice("لایهٔ تنظیم ساخته شد؛ هر رنگ یا افکتی که این‌جا بدهید روی همهٔ ترک‌های زیرِ آن اثر می‌کند.");
  }
  /**
   * تابع «autoColorSelected»: selected رنگِ خودکار.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setNotice.
   */
  async function autoColorSelected() {
    const c = selected && selected.clip.type === "media" && selected.clip.kind !== "audio" && selected.clip.ref !== "shape" ? selected.clip : null;
    const item = c ? media[c.ref] : null;
    if (!c || !item) { setNotice("اول یک ویدیو یا عکس را روی تایم‌لاین انتخاب کنید."); return; }
    setNotice("در حالِ خواندنِ یک فریم برای رنگِ خودکار…");
    try {
      const img = await grabFrame(item, srcTimeAt(c, c.at + clipLength(c) / 2));
      const patch = autoColor(frameStats(img));
      apply("رنگِ خودکار", (pr) => updateClip(pr, c.id, { color: patchToParams(c.color, patch) }));
      setNotice(`رنگِ خودکار اعمال شد (نوردهی ${patch.exposure}، کنتراست ${patch.contrast}، دما ${patch.temperature}، تینت ${patch.tint}، اشباع ${patch.saturation}). ریزتنظیم: تبِ «رنگ»؛ برگشت: Ctrl+Z.`);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : errorMessage(err));
    }
  }
  /**
   * تابع «startWbPick»: شروعِ انتخابِ تعادل سفیدی.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setNotice، setPlaying، setPicker.
   */
  function startWbPick() {
    if (!(selected && selected.clip.type === "media" && selected.clip.kind !== "audio")) { setNotice("اول یک ویدیو یا عکس را روی تایم‌لاین انتخاب کنید."); return; }
    setPlaying(false);
    setPicker("wb");
  }
  /**
   * تابع «finishWbPick»: finish انتخابِ تعادل سفیدی.
   * ورودی: fx: number، fy: number.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setPicker، setNotice.
   */
  function finishWbPick(fx: number, fy: number) {
    setPicker(null);
    const c = selected && selected.clip.type === "media" ? selected.clip : null;
    const frame = monitor.current?.getFrame();
    if (!c || !frame) { setNotice("فریمِ مانیتور خوانده نشد؛ یک بار پخش/توقف کنید و دوباره امتحان کنید."); return; }
    const fix = eyedropper(samplePixel(frame, fx, fy), { temperature: c.color?.temperature, tint: c.color?.tint });
    apply("قطره‌چکانِ تعادلِ سفید", (pr) => updateClip(pr, c.id, { color: patchToParams(c.color, { temperature: fix.temperature, tint: fix.tint }) }));
    setNotice(`تعادلِ سفید تنظیم شد (دما ${fix.temperature}، تینت ${fix.tint}). اگر هنوز رنگی بود روی نقطهٔ دیگری بزنید.`);
  }

  // ───────────── تشخیصِ برش‌ها (Scene edit detection)
  /**
   * تابع «detectScenesOnSelection»: تشخیصِ scenes روی انتخاب.
   * ورودی: sensitivity: "low" | "normal" | "high".
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setNotice.
   */
  async function detectScenesOnSelection(sensitivity: "low" | "normal" | "high") {
    const c = selected && selected.clip.type === "media" && selected.clip.kind === "video" ? selected.clip : null;
    if (!c) { setNotice("اول یک ویدیو را روی تایم‌لاین انتخاب کنید."); return; }
    if (c.reverse || c.freeze || (c.ramp && c.ramp.length)) { setNotice("روی قطعهٔ وارونه، فریمِ ثابت یا دارای منحنیِ سرعت، برشِ خودکار نمی‌خورد."); return; }
    setNotice("در حالِ پیدا کردنِ برش‌ها…");
    try {
      const r = await detectScenes(storeId, c.ref, c.start, c.end, sensitivity);
      if (!r.cuts.length) { setNotice("برشی پیدا نشد؛ این قطعه یک نما است. اگر مطمئنید برش دارد «پرحساس» را امتحان کنید."); return; }
      const res = splitAtSourceCuts(project, c.id, r.cuts);
      if (!res.made) { setNotice("برش‌ها پیدا شد ولی جایی برای بریدن نبود."); return; }
      apply("تقسیم در برش‌های تشخیص‌داده‌شده", () => res.project);
      setNotice(`${res.made} برش پیدا و قطعه به ${res.made + 1} تکه تقسیم شد؛ هر تکه را می‌شود جدا ویرایش کرد (با «برگشت» همه برمی‌گردد).`);
    } catch (err) {
      setNotice(errorMessage(err));
    }
  }

  // ───────────── زیرنویس SRT و نسخهٔ دومِ پروژه
  /**
   * تابع «exportSrtFile»: خروجی‌گرفتن ازِ فایلِ SRT.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setNotice؛ دسترسی به DOM؛ ساخت blob URL؛ زمان‌بندی (setTimeout).
   */
  function exportSrtFile() {
    const cues = cuesOf(project);
    if (!cues.length) { setNotice("زیرنویسی روی تایم‌لاین نیست."); return; }
    const blob = new Blob(["\uFEFF", toSrt(cues)], { type: "text/plain;charset=utf-8" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `${(title || "captions").replace(/[\\/:*?"<>|]+/g, "_").slice(0, 40)}.srt`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(link.href), 3000);
    setNotice(`${cues.length} خط زیرنویس در فایلِ SRT ذخیره شد.`);
  }
  /**
   * تابع «importSrtFile»: درون‌ریزیِ فایلِ SRT.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setNotice؛ دسترسی به DOM.
   */
  function importSrtFile() {
    const input = document.createElement("input");
    input.type = "file";
    input.accept = ".srt,.txt,text/plain,application/x-subrip";
    input.onchange = () => {
      const f = input.files?.[0];
      if (!f) return;
      void f.text().then((text) => {
        const cues = parseSrt(text);
        if (!cues.length) { setNotice("در این فایل زیرنویسِ قابلِ خواندن پیدا نشد."); return; }
        insertCaptions(cues.map((c) => ({ text: c.text, at: c.start, duration: Math.max(0.3, c.end - c.start), label: c.text.slice(0, 20) })));
      });
    };
    input.click();
  }
  /**
   * تابع «duplicateCurrentProject»: تکثیرِ پروژهٔ current.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setProjects، setNotice.
   */
  async function duplicateCurrentProject() {
    const id = await saveNow();
    if (!id) return;
    try {
      const res = await videoApi.createProject(storeId, `${title} (نسخه)`.slice(0, 200), JSON.parse(saveRef.current.key));
      setProjects((cur) => [res.project, ...cur]);
      await openProject(res.project.id);
      setNotice("نسخهٔ دوم ساخته شد و باز است؛ پروژهٔ اصلی همان‌طور مانده.");
    } catch (err) {
      setNotice(errorMessage(err));
    }
  }

  // ───────────── «ثبتِ ویژگی‌ها»: منوی کامل، جستجوی ابزار و میان‌برهای قابل‌تغییر
  const km = useKeymap(ALL_FEATURES);
  const kmRef = useRef(km);
  kmRef.current = km;
  const apiRef = useRef<WorkspaceApi>(null as unknown as WorkspaceApi);
  /**
   * تابعِ پایدار (useCallback) «getApi»: دریافتِ API.
   * خروجی: مقدارِ apiRef.current.
   * وابسته به: [].
   */
  const getApi = useCallback(() => apiRef.current, []);
  const flags: Record<FlagName, boolean> = { snap: snapOn, scopes: scopesOpen, volLine, autoRipple: rippleOn, crop: cropMode, menubar, loop: loopOn };
  /**
   * تابع «toggleFlag»: تغییر وضعیتِ پرچم.
   * ورودی: f: FlagName.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setSnapOn، setScopesOpen، setVolLine، setCropMode و 2 مورد دیگر.
   */
  function toggleFlag(f: FlagName) {
    if (f === "snap") setSnapOn((v) => !v);
    else if (f === "scopes") setScopesOpen((v) => !v);
    else if (f === "volLine") setVolLine((v) => !v);
    else if (f === "autoRipple") applyRoot("جابه‌جایی خودکارِ بعدی‌ها", (r) => ({ ...r, auto_ripple: r.auto_ripple === false ? undefined : false }));
    else if (f === "crop") setCropMode((v) => !v);
    else if (f === "loop") setLoopOn((v) => !v);
    else setMenubar((v) => !v);
  }
  /** یک دکمه یا کادرِ موجود در صفحه را (با data-testid یا انتخابگرِ CSS) می‌زند؛ تا ~۲ ثانیه منتظرِ آمدنش می‌ماند */
  function clickElement(target: string, inTab?: InspectorTab) {
    if (inTab) setTab(inTab);
    const css = target.startsWith("[") ? target : `[data-testid="${target}"]`;
    let tries = 0;
    /**
     * تابع «attempt»: تلاش.
     * خروجی: بدون مقدار.
     * اثر جانبی: تغییر state: setNotice؛ دسترسی به DOM؛ زمان‌بندی (setTimeout).
     */
    const attempt = () => {
      const el = document.querySelector<HTMLElement>(css);
      if (el) {
        el.scrollIntoView({ block: "nearest" });
        if (el instanceof HTMLSelectElement) {
          el.focus();
          try { (el as HTMLSelectElement & { showPicker?: () => void }).showPicker?.(); } catch { /* مرورگر اجازه نداد */ }
        } else if (el instanceof HTMLInputElement && ["text", "number", "search"].includes(el.type)) {
          el.focus();
          el.select();
        } else el.click();
        return;
      }
      if (++tries < 16) window.setTimeout(attempt, 125);
      else setNotice("این بخش الان در دسترس نیست؛ شاید اول باید چیزی را انتخاب کنید.");
    };
    window.setTimeout(attempt, inTab ? 70 : 0);
  }
  /**
   * تابع «revealSection»: reveal بخش.
   * ورودی: t: InspectorTab، section?: string.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setTab؛ زمان‌بندی (setTimeout)؛ ارسال رویداد DOM.
   */
  function revealSection(t: InspectorTab, section?: string) {
    setTab(t);
    if (!section) return;
    for (const ms of [90, 280, 700]) window.setTimeout(() => window.dispatchEvent(new CustomEvent("nm-open-section", { detail: { testId: section } })), ms);
  }
  /**
   * تابع «shuttle»: shuttle.
   * ورودی: r: number.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setRate، setPlaying.
   */
  function shuttle(r: number) {
    void engine.resume();
    setRate((cur) => (playing && Math.sign(cur) === Math.sign(r) && Math.abs(cur) < 4 ? cur * 2 : r));
    setPlaying(true);
  }
  /**
   * تابع «gotoEdit»: goto ویرایش.
   * ورودی: dir: -1 | 1.
   * خروجی: بدون مقدار.
   */
  function gotoEdit(dir: -1 | 1) {
    const pts = Array.from(new Set([0, ...project.tracks.flatMap((tr) => tr.clips.flatMap((c) => [c.at, clipEnd(c)])), ...(project.markers ?? []).map((m) => m.t)])).sort((a, b) => a - b);
    const next = dir < 0 ? [...pts].reverse().find((x) => x < ph.get() - 0.02) : pts.find((x) => x > ph.get() + 0.02);
    if (next !== undefined) seek(next);
  }
  /**
   * تابع «copyAttributes»: رونوشتِ attributes.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setClipboard، setNotice.
   */
  function copyAttributes() {
    if (selected?.clip.type !== "media") return;
    setClipboard(copyAttrs(selected.clip, ["transform", "color", "effects", "audio", "chroma", "blend"]));
    setNotice("ویژگی‌های قطعه کپی شد.");
  }
  /**
   * تابع «workspaceLayout»: چیدمانِ فضای کار.
   * ورودی: name: "edit" | "color" | "audio" | "gra….
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setTab، setScopesOpen، setVolLine، setNotice.
   */
  function workspaceLayout(name: "edit" | "color" | "audio" | "graphics" | "export") {
    const titles = { edit: "تدوین", color: "رنگ", audio: "صدا", graphics: "گرافیک و زیرنویس", export: "خروجی" };
    setTab(({ edit: "clip", color: "color", audio: "audio", graphics: "text", export: "out" } as const)[name]);
    setScopesOpen(name === "color");
    if (name === "audio") setVolLine(true);
    setNotice(`چینشِ «${titles[name]}» آماده شد.`);
  }
  const wsApi: WorkspaceApi = {
    storeId, project, root, path, selection, selected, get time() { return ph.get(); }, playing, fps: project.format.fps || 30, projectId, media, bin, tool, flags,
    canUndo: hist.canUndo, canRedo: hist.canRedo, history: { entries: hist.entries, index: hist.index }, hasClips, editorSettings,
    apply, applyRoot, live, end: hist.end, select: setSelection, undo: hist.undo, redo: hist.redo, jumpHistory: hist.jump,
    seek, togglePlay, step, setRate: shuttle, setTool, toggle: toggleFlag,
    zoom: (f) => setPx((v) => (f === "fit" ? Math.max(8, Math.min(200, 700 / Math.max(5, totalRef.current))) : Math.max(8, Math.min(400, v * f)))),
    setTab, reveal: revealSection, click: clickElement, notice: setNotice,
    openPanel: (id, props) => setPanel({ id, props }), closePanel: () => setPanel(null), activePanel: panel?.id ?? null, openSearch: () => setSearchOpen(true),
    op: {
      split: () => splitHere(),
      remove: removeSelected,
      nudge,
      trimToPlayhead,
      copy: copyClips,
      paste: pasteClips,
      jl: jlCut,
      newText,
      render: (q) => void doRender(q),
      openProject: (id) => void openProject(id),
      exactPreview: () => { setPlaying(false); setExact(exactRange()); },
      deleteProject: () => void deleteProject(),
      beats: () => void addBeatMarkers(),
      nest: nestSelection,
      closeSequence: closeSeq,
      uploadVideo: () => document.querySelector<HTMLElement>('[data-testid="bin-upload"]')?.click(),
      copyAttrs: copyAttributes,
      pasteAttrs: () => (clipboard ? apply("چسباندنِ ویژگی‌ها", (pr) => pasteAttrs(pr, selection, clipboard)) : setNotice("اول ویژگی‌های یک قطعه را کپی کنید.")),
      proxy: () => { if (selected?.clip.type === "media" && media[selected.clip.ref]) void buildProxy(media[selected.clip.ref]); },
      gotoEdit,
      workspace: workspaceLayout,
      pasteInsert: () => {
        if (!clipsBoard.length) { setNotice("اول چیزی را کپی کنید (Ctrl+C)."); return; }
        const span = spanOf(clipsBoard);
        const t0 = ph.get();
        pasteClips((pr) => makeRoom(pr, t0, span), "چسباندنِ درج");
      },
      exportSrt: exportSrtFile,
      importSrt: importSrtFile,
      duplicateProject: () => void duplicateCurrentProject(),
      detectScenes: (sens) => void detectScenesOnSelection(sens),
      autoColor: () => void autoColorSelected(),
      pickWhiteBalance: startWbPick,
      addAdjustment: addAdjustmentLayer,
      renderOne,
      renderReplace: () => void renderReplaceSelected(),
      renderOnSite: () => void doRender("final", { where: "server" }),
      collect: () => void collectProject(),
      renderAs: (what) => {
        const io = project.inout && project.inout.out > project.inout.in + 0.05 ? { range: "inout" } : {};
        const t = Math.round(ph.get() * 100) / 100;
        const o: Record<string, unknown> = what === "range" ? { range: "inout" } : what === "gif" ? { format: "gif", ...io } : what === "audio" ? { format: "audio", ...io } : { format: "frame", frame_t: t };
        setTab("out");
        void doRender("final", o);
      },
      toggleAiDefault: () => {
        const next = !(editorSettings?.ai_default ?? true);
        void directorApi.saveSettings(storeId, { ai_default: next }).then((v) => {
          setEditorSettings({ ai_default: v.ai_default, draft_days: v.draft_days });
          setNotice(next ? "کمکِ هوش مصنوعی از این به بعد روشن شروع می‌شود (هر «بساز» چند درخواستِ کوچک به مدل می‌فرستد و از اعتبار کم می‌شود)." : "کمکِ هوش مصنوعی از این به بعد خاموش شروع می‌شود؛ فقط قالب‌های آماده کار می‌کنند و هزینه‌ای ندارد.");
        }).catch((err) => setNotice(errorMessage(err)));
      },
    },
    goDirector: onGoDirector ?? null,
  };
  apiRef.current = wsApi;
  /**
   * تابعِ پایدار (useCallback) «runFeature»: اجرایِ ویژگی.
   * ورودی: f: FeatureDef.
   * خروجی: بدون مقدار.
   * وابسته به: [].
   */
  const runFeature = useCallback((f: FeatureDef) => {
    const a = apiRef.current;
    const why = f.when ? f.when(a) : null;
    if (why) {
      a.notice(why);
      return;
    }
    pushRecent(f.id);
    try {
      const r = f.run(a);
      if (r && typeof (r as Promise<void>).catch === "function") (r as Promise<void>).catch((err) => a.notice(errorMessage(err)));
    } catch (err) {
      a.notice(errorMessage(err));
    }
  }, []);
  // میان‌برهای تازه و تغییرداده‌شده (کلیدِ فیزیکی ⇒ روی صفحه‌کلیدِ فارسی هم کار می‌کند). فاز capture تا پیش از کدِ قدیمی بیاید.
  useEffect(() => {
    /**
     * رویدادگردان «onKey»: رویدادِ کلید.
     * ورودی: e: KeyboardEvent.
     * خروجی: بدون مقدار.
     */
    const onKey = (e: KeyboardEvent) => {
      if (isKeyCapture()) return;
      const combo = comboOf(e);
      if (!combo) return;
      const t = e.target as HTMLElement | null;
      if (t?.closest?.(".rg-panel, .rg-pal, .sq-modal")) return;
      const m = kmRef.current;
      const f = m.byCombo.get(combo);
      if (typingTarget(e.target) && !f?.inInputs) return;
      if (!f) {
        if (m.suppressed.has(combo)) {
          e.preventDefault();
          e.stopImmediatePropagation();
        }
        return;
      }
      e.preventDefault();
      e.stopImmediatePropagation();
      runFeature(f);
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [runFeature]);

  // ───────────── ۱۴۰۵/۰۸/۲۳: propهای فرزندانِ memo (سطل، مانیتور، بازرس، نوارِ برش، تایم‌لاین) با هویتِ ثابت.
  // قبلاً هر رندرِ فضای کار (هر تیکِ پخش، هر حرکتِ ماوس) برای همه‌شان callback/JSXِ تازه می‌ساخت و memo هیچ‌وقت کار نمی‌کرد.
  // useEvent/useStableFns = هویتِ ثابت ولی همیشه آخرین closure؛ useMemo فقط برای دادهٔ واقعی.
  const onGoSound = useCallback(() => setTab("audio"), []);
  const onBinAdd = useEvent((it: MediaItem) => addFromBin(it));
  const onBinUpload = useEvent((f: File) => void uploadVideo(f));
  const onBinProxy = useEvent((it: MediaItem) => void buildProxy(it));
  const rootBins = (root as Project & { bins?: unknown }).bins;
  const binFolders = useMemo(() => foldersOf(root), [rootBins]);   // eslint-disable-line react-hooks/exhaustive-deps
  const uploadSlot = useMemo(() => <UploadProgress up={upl as never} compact />, [upl.state, upl.active, upl.error, upl.retryable, upl.start, upl.retry, upl.cancel, upl.dismiss]);   // eslint-disable-line react-hooks/exhaustive-deps

  const onMonitorEnded = useEvent(() => { if (loopRef.current) { setTime(project.inout?.in ?? 0); setPlaying(true); } else { setPlaying(false); setTime(totalRef.current); } });
  const onMonitorPlay = useEvent(() => togglePlay());
  const onMonitorStep = useEvent((frames: number) => step(frames));
  const onMonitorRate = useEvent((r: number) => { void engine.resume(); setRate(r); setPlaying(true); });
  const startExact = useEvent(() => { setPlaying(false); setExact(exactRange()); });
  /**
   * تابعِ پایدار (useCallback) «closeExact»: بستنِ دقیق.
   * خروجی: نتیجهٔ setExact().
   * اثر جانبی: تغییر state: setExact.
   * وابسته به: [].
   */
  const closeExact = useCallback(() => setExact(null), []);
  /**
   * تابعِ پایدار (useCallback) «toggleScopes»: تغییر وضعیتِ scopes.
   * خروجی: نتیجهٔ setScopesOpen().
   * اثر جانبی: تغییر state: setScopesOpen.
   * وابسته به: [].
   */
  const toggleScopes = useCallback(() => setScopesOpen((v) => !v), []);
  const proxyHint = useMemo(() => (proxyNeeded ? <span className="vw-proxy-note">این قطعه سنگین است؛ در «رسانه‌ها» پیش‌نمایشِ سبک بسازید</span> : null), [proxyNeeded]);
  const exactBadge = useMemo(() => <Badge tone={exact ? "ok" : "neutral"}>{exact ? "پیش‌نمایشِ دقیق (سرور)" : "پیش‌نمایشِ فوری (تقریبی)"}</Badge>, [exact]);
  const extraTransport = useMemo(() => (
    <>
      <button type="button" className="ws-btn" onClick={startExact} data-testid="exact-preview" title="همان رندرِ نهایی برای چند ثانیه با کیفیتِ پایین؛ برای چیزهایی که مرورگر دقیق نشان نمی‌دهد (کلیدِ رنگی، گذارها، ثابت‌کردن، منحنیِ سرعت…)">
        پیش‌نمایشِ دقیقِ این بازه
      </button>
      <button type="button" className={`ws-btn ${scopesOpen ? "is-on" : ""}`} onClick={toggleScopes} data-testid="toggle-scopes" title="موج، برداری و هیستوگرام روی فریمِ زیرِ سرِ پخش">اسکوپ‌ها</button>
    </>
  ), [scopesOpen, startExact, toggleScopes]);
  const exactOverlay = useMemo(() => (exact ? (
    <div className="vw-exact" data-testid="exact-overlay">
      <ExactPreview storeId={storeId} projectId={projectId} getData={() => toApi(root)} t0={exact.t0} t1={exact.t1} ensureSaved={saveNow} onClose={closeExact} />
    </div>
  ) : undefined), [exact, storeId, projectId, root, saveNow, closeExact]);
  const scopesFooter = useMemo(() => (scopesOpen ? <div className="vw-scopes" data-testid="scopes"><ScopesLive monitor={monitor} /></div> : undefined), [scopesOpen]);

  /**
   * تابعِ پایدار (useCallback) «thumbSource»: منبعِ بندانگشتی.
   * خروجی: نتیجهٔ monitor.current?.getCanvas() یا null.
   * وابسته به: [].
   */
  const thumbSource = useCallback(() => monitor.current?.getCanvas() ?? null, []);
  /**
   * تابعِ پایدار (useCallback) «closePanel»: بستنِ پنل.
   * خروجی: نتیجهٔ setPanel().
   * اثر جانبی: تغییر state: setPanel.
   * وابسته به: [].
   */
  const closePanel = useCallback(() => setPanel(null), []);
  const insp = useStableFns({
    onOpenProject: (id: number | null) => void openProject(id),
    onDeleteProject: () => void deleteProject(),
    onCompare: (on: boolean) => setCompare(on ? primaryId : null),
    onCopyAttrs: (groups: AttrGroup[]) => { if (selected?.clip.type === "media") { setClipboard(copyAttrs(selected.clip, groups)); setNotice("ویژگی‌ها کپی شد؛ قطعه‌های دیگر را انتخاب و «چسباندن» بزنید."); } },
    onPasteAttrs: () => { if (clipboard) apply("چسباندنِ ویژگی‌ها", (pr) => pasteAttrs(pr, selection, clipboard)); },
    onExtractAudio: () => { if (selected) apply("جدا کردنِ صدا", (pr) => extractAudio(pr, selected.clip.id)); },
    onUnlink: () => apply("قطعِ پیوند", (pr) => unlinkClips(pr, selection)),
    onFreeze: () => { if (selected) apply("فریمِ ثابت", (pr) => freezeFrameAt(pr, selected.clip.id, ph.get())); },
    onJLCut: (kind: "J" | "L") => jlCut(kind),
    onRender: (q: "draft" | "final", override?: Record<string, unknown>) => doRender(q, override),
    onSubtitles: (r: string) => void importSubtitles(r),
    onInsertCaptions: (clips: Partial<TextClip>[]) => insertCaptions(clips),
    onBeats: () => void addBeatMarkers(),
    onBinChanged: () => void loadBin(),
    // تبِ «ابزارها»
    onAddShape: (kind: ShapeKind) => addShape(kind),
    onAddMedia: (it: MediaItem) => addFromBin(it),
    onNest: () => nestSelection(),
    onOpenSeq: (id: string) => openSeq(id),
    onCloseSeq: () => closeSeq(),
    onUnnest: () => { if (selected) { const r = unnestClip(project, selected.clip.id); if (r.message) setNotice(r.message); else { apply("بازکردنِ توالی", () => r.project); setSelection([]); } } },
    onSync: () => void syncAngles(),
    onCreateMulticam: (useSync: boolean) => makeMulticam(useSync),
    onAngle: (angle: number) => cutToAngle(angle),
    onRemoveCut: (i: number) => { if (multicamSel) apply("حذفِ برشِ مولتی‌کم", (pr) => removeCutAt(pr, multicamSel.sid, i)); },
    onMulticamAudio: (a: number) => { if (multicamSel) apply("صدای مولتی‌کم", (pr) => setMulticamAudio(pr, multicamSel.sid, a)); },
    onBeatCut: (mode: "split" | "fit" | "snap", every: number) => beatCut(mode, every),
    onPickRegion: (on: boolean) => { setPickRegion(on); if (on) setRegion(null); },
    onTrack: (o: { fps: number; seconds: number }) => void startTrack(o),
    onAttach: (trackerId: string, mask: boolean) => attachSelected(trackerId, mask),
    onDetach: (mask: boolean) => { if (selected) apply("جدا کردن از ردیاب", (pr) => detach(pr, selected.clip.id, mask)); },
    onDeleteTracker: (id: string) => applyRoot("حذفِ ردیاب", (r) => ({ ...r, trackers: (r.trackers ?? []).filter((t) => t.id !== id) })),
    onImportLut: (f: File) => void importLut(f),
    onDeleteLut: (k: string) => void deleteLut(k),
    onMakeMatte: (fps: number) => void makeMatte(fps),
    onDeleteMatte: (k: string) => { void videoApi.deleteMatte(storeId, k).then(loadMattes).catch((err) => setNotice(errorMessage(err))); },
  });
  const nested = path.length > 0;
  const sound = useMemo(() => ({ root, applyRoot, nested, bin, onBinChanged: insp.onBinChanged, onNotice: setNotice }), [root, applyRoot, nested, bin, insp]);
  const pro = useMemo<ProProps>(() => ({
    project, root, path, selection, selected, media, bin, edit,
    onAddShape: insp.onAddShape, onAddMedia: insp.onAddMedia,
    onNest: insp.onNest, onOpenSeq: insp.onOpenSeq, onCloseSeq: insp.onCloseSeq, onUnnest: insp.onUnnest,
    syncBusy, syncRows, syncError: syncErr, onSync: insp.onSync, onCreateMulticam: insp.onCreateMulticam,
    onAngle: insp.onAngle, onRemoveCut: insp.onRemoveCut, onMulticamAudio: insp.onMulticamAudio,
    onBeats: insp.onBeats, beatsBusy, onBeatCut: insp.onBeatCut,
    pickRegion, region, onPickRegion: insp.onPickRegion,
    trackBusy: trackMsg, trackError: trackErr, onTrack: insp.onTrack,
    onAttach: insp.onAttach, onDetach: insp.onDetach, onDeleteTracker: insp.onDeleteTracker,
    luts, lutBusy, onImportLut: insp.onImportLut, onDeleteLut: insp.onDeleteLut,
    matteStatus, mattes, matteBusy: matteMsg, matteError: matteErr, onMakeMatte: insp.onMakeMatte, onDeleteMatte: insp.onDeleteMatte,
  }), [project, root, path, selection, selected, media, bin, edit, syncBusy, syncRows, syncErr, beatsBusy, pickRegion, region, trackMsg, trackErr, luts, lutBusy, matteStatus, mattes, matteMsg, matteErr, insp]);

  // تایم‌لاین و نوارِ برش
  const onTrimSplit = useEvent(() => splitHere());
  const onTrimRemove = useEvent(() => removeSelected(true));
  const tlOnProject = useEvent((p: Project, liveDrag: boolean, base?: Project) => (liveDrag ? hist.live((r) => through(r, () => p, base)) : hist.apply("ویرایش", (r) => through(r, () => p, base))));
  const tlOnSelect = useEvent((ids: string[]) => { setSelection(ids); if (ids.length === 1) { const f = findClip(project, ids[0]); if (f?.clip.type === "text") setTab("text"); else if (tab === "text") setTab("clip"); } });
  const tlOnDropRef = useEvent((trackId: string, ref: string, at: number) => { const it = media[ref]; if (it) addFromBin(it, trackId, at); });
  const tlOnTrack = useEvent((id: string, patch: Partial<Track>) => apply("ترک", (pr) => updateTrack(pr, id, patch)));
  const tlOnRemoveTrack = useEvent((id: string) => apply("حذفِ ترک", (pr) => removeTrack(pr, id)));
  const tlOnRazor = useEvent((id: string, t: number) => apply("برش با تیغه", (pr) => splitMany(pr, withLinked(pr, [id]), t)));
  const tlOnTrackForward = useEvent((t: number) => setSelection(project.tracks.flatMap((tr) => (tr.locked ? [] : tr.clips.filter((c) => clipEnd(c) > t).map((c) => c.id)))));
  const tlOnMarkerClick = useEvent((id: string, alt: boolean) => { const m = (project.markers ?? []).find((x) => x.id === id); if (alt) apply("حذفِ نشانگر", (pr) => removeMarker(pr, id)); else if (m) seek(m.t); });
  const tlOnInOut = useEvent((a: number, b: number) => apply("بازهٔ ورودی/خروجی", (pr) => ({ ...pr, inout: { in: a, out: b } })));
  const tlOnKeyPick = useEvent((id: string, _ch: KfChannel, t: number) => { setSelection([id]); const f = findClip(project, id); if (f) seek(f.clip.at + t); setTab("clip"); });

  return (
    <PlayheadContext.Provider value={ph}>
    <Workspace
      testId="video-workspace"
      title="فضای کارِ دستیِ ویدیو"
      actions={
        <>
          {uploadRunner.running && <span className="ws-muted"><Spinner size={12} /> {uploadRunner.job?.current_step_label || "در حالِ بررسی…"}</span>}
          {proxyRunner.running && <span className="ws-muted"><Spinner size={12} /> پیش‌نمایشِ سبک…</span>}
          <Badge tone={saving === "error" ? "bad" : "neutral"}>{saving === "saving" ? "ذخیره…" : saving === "saved" ? "ذخیره شد" : "پروژه"}</Badge>
          <button type="button" className="ws-btn" onClick={() => setSearchOpen(true)} title="هر ابزار را با نامِ فارسی یا انگلیسی پیدا کنید (Ctrl+K)" data-testid="open-search">جستجوی ابزار</button>
          <button type="button" className={`ws-btn ${menubar ? "is-on" : ""}`} onClick={() => toggleFlag("menubar")} aria-pressed={menubar} title="منوی کاملِ همهٔ ابزارها: پرونده، ویرایش، کلیپ، سکانس، نشانگر، گرافیک، رنگ، صدا…" data-testid="toggle-menubar">منوی کامل</button>
          <button type="button" className="ws-btn" onClick={() => setHelp(true)} title="راهنمای همهٔ میان‌برها (؟)" data-testid="open-shortcuts">؟ میان‌برها</button>
        </>
      }
    >
      {notice && (
        <div className="px-3 py-1 text-xs" style={{ color: "var(--warn)", background: "var(--warn-soft)" }} dir="rtl" data-testid="ws-notice">
          {notice} <button type="button" className="ws-link" onClick={() => setNotice(null)}>×</button>
        </div>
      )}
      {menubar && <MenuBar features={ALL_FEATURES} km={km} getApi={getApi} run={runFeature} onSearch={() => setSearchOpen(true)} />}
      <div className="vw-grid" dir="ltr">
        <Bin bin={bin} loading={binLoading} onAdd={onBinAdd} onUpload={onBinUpload} onProxy={onBinProxy} proxyBusy={proxyBusy} storeId={storeId} uploadSlot={uploadSlot} meta={root.media_meta} folders={binFolders} onFolderOp={applyRoot} onGoSound={onGoSound} />
        <Monitor
          ref={monitor}
          project={project} media={media} playing={playing} rate={rate} selection={selection} looks={looks} compare={compare} engine={engine} duckSpans={duckSpans}
          luts={lutData} matteMeta={matteMeta} pickOverlay={pickOverlay}
          onTime={setTime} onEnded={onMonitorEnded}
          onSeek={seek} onPlay={onMonitorPlay} onStep={onMonitorStep}
          onRate={onMonitorRate}
          onGizmo={onGizmo}
          onReframe={onReframe} cropMode={cropMode} onCropMode={setCropMode} storeId={storeId} safeZones={cat?.safe_zones}
          selectedProxyHint={proxyHint}
          badge={exactBadge}
          extraTransport={extraTransport}
          overlay={exactOverlay}
          footer={scopesFooter}
        />
        <Inspector
          storeId={storeId} project={project} selection={selection} selected={selected} tools={tools} media={media} edit={edit} cat={cat} looks={looks}
          tab={tab} onTab={setTab}
          title={title} onTitle={setTitle} check={check} saving={saving} projects={projects} projectId={projectId}
          onOpenProject={insp.onOpenProject} onDeleteProject={insp.onDeleteProject}
          engine={engine} thumbSource={thumbSource} onCompare={insp.onCompare}
          hasClipboard={!!clipboard}
          onCopyAttrs={insp.onCopyAttrs}
          onPasteAttrs={insp.onPasteAttrs}
          onExtractAudio={insp.onExtractAudio}
          onUnlink={insp.onUnlink}
          onFreeze={insp.onFreeze}
          onJLCut={insp.onJLCut} linked={linkedSel}
          onRender={insp.onRender} renderBusy={renderStarting}
          onSubtitles={insp.onSubtitles} hasSubtitleSource={hasSubtitleSource}
          onInsertCaptions={insp.onInsertCaptions} onNotice={setNotice} onBeats={insp.onBeats} beatsBusy={beatsBusy}
          onEditMask={setEditingMask} editingMask={editingMask} exportWhere={where}
          sound={sound}
          onCropMode={setCropMode} cropOn={cropMode}
          pro={pro}
        />
        <div className="vw-timeline" dir="rtl">
          {ready && !hasClips && (
            <QuickStart
              formatKey={project.format.preset}
              onFormat={(key) => { const f = FORMATS.find((x) => x.key === key); if (f) apply("قابِ پروژه", (pr) => ({ ...pr, format: { ...pr.format, width: f.width, height: f.height, preset: f.key } })); }}
              onDirector={onGoDirector}
              onAdd={() => setNotice("ویدیو یا عکس را از «رسانه‌ها» (ستونِ سمتِ چپ) بکشید روی تایم‌لاین، یا روی آن دوبار کلیک کنید. فیلمِ تازه را هم با «+ آپلودِ ویدیوی تازه» همان‌جا بیاورید.")}
            />
          )}
          <div className="tl-toolbar" data-testid="tl-toolbar">
            {tlButton("↶", "برگشت (Ctrl+Z)", hist.undo, { disabled: !hist.canUndo, test: "tl-undo" })}
            {tlButton("↷", "جلو (Ctrl+Y)", hist.redo, { disabled: !hist.canRedo, test: "tl-redo" })}
            <span className="ws-sep" />
            {TOOLS.map((tt) => tlButton(tt.label, tt.title, () => setTool(tt.key), { on: tool === tt.key, cls: "tool", test: `tool-${tt.key}` }))}
            <span className="ws-sep" />
            {tlButton("⇥ بعدی‌ها جلو بروند", "جابه‌جایی خودکارِ بعدی‌ها: وقتی قطعه‌ای را کند می‌کنید (یا سرعت/منحنی/فریمِ ثابت) و دراز می‌شود، قطعه‌های بعدیِ همان ترک و صدای پیوندی‌شان خودکار جلو می‌روند (مثلِ ریپل). کوتاه‌کردن چیزی را عقب نمی‌کشد.", () => applyRoot("جابه‌جایی خودکارِ بعدی‌ها", (r) => ({ ...r, auto_ripple: r.auto_ripple === false ? undefined : false })), { on: rippleOn, test: "tl-auto-ripple" })}
            {tlButton("✂ تقسیم (S)", "تقسیم در سرِ پخش (S)؛ روی همهٔ ترک‌ها: Ctrl+Shift+K", () => splitHere(), { disabled: !hasClips, test: "tl-split" })}
            {tlButton("حذف", "حذف (Delete)", () => removeSelected(false), { disabled: !selection.length, test: "tl-delete" })}
            {tlButton("حذفِ بی‌فاصله", "حذف و بستنِ جا (Shift+Delete)", () => removeSelected(true), { disabled: !selection.length, test: "tl-ripple" })}
            {tlButton("تکرار", "کپی پشتِ قطعه (Ctrl+D؛ Alt+کشیدن هم نسخه می‌سازد)", () => selection.length && apply("تکرار", (pr) => duplicateClips(pr, selection)), { disabled: !selection.length })}
            {tlButton("کوتاه تا سرِ پخش", "ریپلِ لبهٔ چپ تا سرِ پخش (Q) — لبهٔ راست (W)", () => trimToPlayhead("l"), { disabled: !hasClips })}
            {tlButton("❄ فریمِ ثابت", "فریمِ سرِ پخش را نگه دار", () => selected && apply("فریمِ ثابت", (pr) => freezeFrameAt(pr, selected.clip.id, ph.get())), { disabled: !selected || selected.clip.type !== "media" || selected.clip.kind !== "video" })}
            <span className="ws-sep" />
            {tlButton("🧲", "چسبیدن به لبه‌ها، نشانگرها و سرِ پخش", () => setSnapOn((v) => !v), { on: snapOn, test: "tl-snap" })}
            {tlButton("خط بلندی", "خطِ زردِ بلندیِ صدا روی قطعه‌ها: بالا/پایین بکشید تا بلندی عوض شود؛ دو بار زدن روی خط = کلیدفریم، دو بار زدن روی نقطه = حذف. برای قطعهٔ انتخاب‌شده همیشه دیده می‌شود؛ برای بقیه روی ترکِ صدا همیشه و روی تصویر فقط اگر بلندی‌اش تغییر کرده", () => setVolLine((v) => !v), { on: volLine, test: "tl-vol-toggle" })}
            {tlButton("−", "کوچک‌نمایی (-)", () => setPx((v) => Math.max(8, v / 1.25)), { test: "tl-zoom-out" })}
            {tlButton("+", "بزرگ‌نمایی (+)", () => setPx((v) => Math.min(400, v * 1.25)), { test: "tl-zoom-in" })}
            {tlButton("جا شدن", "کلِ پروژه در قاب (\\)", () => setPx(Math.max(8, Math.min(200, 700 / Math.max(5, totalRef.current)))))}
            <span className="ws-sep" />
            {tlButton("◆ نشانگر (M)", "نشانگر در سرِ پخش", () => apply("نشانگر", (pr) => addMarker(pr, ph.get(), "")), { test: "tl-marker" })}
            {tlButton("[ I", "ورودیِ بازه (I)", () => apply("ورودی", (pr) => ({ ...pr, inout: { in: ph.get(), out: Math.max(pr.inout?.out ?? ph.get() + 5, ph.get() + 0.1) } })), { test: "tl-in" })}
            {tlButton("O ]", "خروجیِ بازه (O)", () => apply("خروجی", (pr) => ({ ...pr, inout: { in: Math.min(pr.inout?.in ?? 0, Math.max(0, ph.get() - 0.1)), out: ph.get() } })), { test: "tl-out" })}
            {project.inout && tlButton("برداشتنِ بازه", "بازهٔ ورودی–خروجی از همهٔ ترک‌ها برداشته و جا بسته شود", () => apply("برداشتنِ بازه", (pr) => liftRange(pr, pr.inout!.in, pr.inout!.out, true)), { test: "tl-lift" })}
            <span className="ws-sep" />
            {tlButton("+ تصویر", "ترکِ تصویر", () => apply("ترکِ تصویر", (pr) => addTrack(pr, "video")), { test: "tl-add-video" })}
            {tlButton("+ صدا", "ترکِ صدا", () => apply("ترکِ صدا", (pr) => addTrack(pr, "audio")), { test: "tl-add-audio" })}
            {tlButton("+ ترکِ متن", "ترکِ متن", () => apply("ترکِ متن", (pr) => addTrack(pr, "text")), { test: "tl-add-text-track" })}
            {tlButton("T+ متن", "متنِ تازه در سرِ پخش (T)", () => newText(), { test: "tl-add-text" })}
            {tlButton("جدا کردنِ صدا از تصویر", "صدای قطعهٔ ویدیوی انتخاب‌شده روی ترکِ صدا می‌رود و به تصویر «پیوند» می‌ماند؛ بعد می‌توانید صدا را زودتر یا دیرتر از تصویر شروع کنید (J-cut / L-cut)", () => selected && apply("جدا کردنِ صدا", (pr) => extractAudio(pr, selected.clip.id)), { disabled: !selected || selected.clip.type !== "media" || selected.clip.kind !== "video" || !selected.clip.has_audio || !selected.clip.audio_on, test: "tl-extract-audio" })}
            {tlButton("قطعِ پیوند", "پیوندِ صدا و تصویرِ انتخاب‌شده برداشته شود تا هر کدام مستقل جابه‌جا شوند", () => apply("قطعِ پیوند", (pr) => unlinkClips(pr, selection)), { disabled: !linkedSel, test: "tl-unlink" })}
            {selection.length > 1 && tlButton("پیوند", "قطعه‌های انتخاب‌شده با هم پیوند شوند و با هم جابه‌جا شوند", () => apply("پیوند", (pr) => linkClips(pr, selection)), { test: "tl-link" })}
          </div>
          <TrimBar
            project={project} selection={selection} fps={project.format.fps}
            onApply={apply} onSeek={seek} onSplit={onTrimSplit} onRemove={onTrimRemove}
          />
          {offline.length > 0 && (
            <div className="vw-offline" role="alert" data-testid="offline-banner">
              <b>{fa(offline.length)} قطعه رسانه‌اش گم شده</b> (قرمزِ هاشورخورده)؛ خروجی از آن‌ها رد می‌شود تا جایگزین کنید.
              <button type="button" className="ws-btn" onClick={() => setPanel({ id: "offline" })} data-testid="offline-open">دیدن و جایگزین‌کردن</button>
            </div>
          )}
          <TimelineView
            offlineIds={offlineIds}
            project={project} selection={selection} px={px} snapOn={snapOn} tool={tool} storeId={storeId} media={media} fps={project.format.fps} volLine={volLine}
            onProject={tlOnProject}
            onCommit={hist.end}
            onSelect={tlOnSelect}
            onSeek={seek}
            onDropRef={tlOnDropRef}
            onTrack={tlOnTrack}
            onRemoveTrack={tlOnRemoveTrack}
            onRazor={tlOnRazor}
            onTrackForward={tlOnTrackForward}
            onMarkerClick={tlOnMarkerClick}
            onInOut={tlOnInOut}
            onKeyPick={tlOnKeyPick}
          />
        </div>
      </div>
      {help && <ShortcutSheet onClose={() => setHelp(false)} />}
      {searchOpen && <CommandPalette features={ALL_FEATURES} km={km} getApi={getApi} run={runFeature} onClose={() => setSearchOpen(false)} />}
      {panel ? <LivePanelHost panels={ALL_PANELS} active={panel} api={wsApi} onClose={closePanel} /> : null}
    </Workspace>
    </PlayheadContext.Provider>
  );
}

// برای تایپ‌اسکریپت: AnyClip/clipEnd در جاهای دیگر استفاده می‌شوند
export type { AnyClip };
export { clipEnd };
