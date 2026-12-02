/**
 * نوع‌های ویرایشگرِ دیداری (رنگ‌های پوسته، سبک، منو).
 * نمادهای اصلی: type ThemeColors، type ThemeSnap، type ThemeT، type StyleT، type MenuRow، type
 * AssetT، type ModelT، type PageRow، ….
 * وابسته به: features/tools/studio/builder/doc.ts.
 * استفاده می‌شود در: features/tools/studio/C21stBrowser.tsx،
 * features/tools/studio/builder/Builder.tsx، features/tools/studio/builder/StartPage.tsx،
 * features/tools/studio/builder/designKit.tsx و 5 فایل دیگر.
 */

import type { Catalog, Doc } from "./doc";

/**
 * نوع داده «ThemeColors».
 * فیلدها (8): primary، on_primary، text، text2، muted، line، bg، surface.
 */
export type ThemeColors = {
  primary: string;
  on_primary: string;
  text: string;
  text2: string;
  muted: string;
  line: string;
  bg: string;
  surface: string;
};

/**
 * نوع داده «ThemeSnap».
 * فیلدها (6): colors، font_body، font_head، button، radius، width.
 */
export type ThemeSnap = { colors: ThemeColors; font_body: string; font_head: string; button: string; radius: number; width: number };
/** style_prev = پوسته پیش از اولین سبک (فقط تا وقتی سبکی نشسته)؛ «برگرداندنِ پوسته» همین را برمی‌گرداند. */
export type ThemeT = ThemeSnap & { style?: string; style_keep?: boolean; style_prev?: ThemeSnap };

/**
 * نوع داده «StyleT».
 * فیلدها (15): key، label، en، mood، desc، tags، theme، tokens، sections، uiux، source?، group? و 3
 * مورد دیگر.
 */
export type StyleT = {
  key: string;
  label: string;
  en: string;
  mood: string;
  desc: string;
  tags: string[];
  theme: { colors: ThemeColors; font_body: string; font_head: string; button: string; radius: number; width: number };
  tokens: Record<string, string>;
  sections: Record<string, string>;
  uiux: { style_id?: string; font_pairing?: string; palette?: string };
  /** hand = دست‌ساز؛ generated = خودکار از دادهٔ ui-ux-pro-max */
  source?: "hand" | "generated";
  group?: string;
  status?: string;
  rtl?: string;
  dark?: boolean;
};

/**
 * نوع داده «MenuRow».
 * فیلدها (5): id، page?، url?، label، children?.
 */
export type MenuRow = { id: string; page?: number; url?: string; label: string; children?: MenuRow[] };

/**
 * نوع داده «AssetT».
 * فیلدها (10): id، ref، kind، name، alt، width، height، size، url، thumb.
 */
export type AssetT = { id: number; ref: string; kind: string; name: string; alt: string; width: number; height: number; size: number; url: string; thumb: string };

/**
 * نوع داده «ModelT».
 * فیلدها (7): ref، pk، label، fields، default_fields، has_detail، is_product.
 */
export type ModelT = {
  ref: string;
  pk: number;
  label: string;
  fields: { name: string; type: string; label: string }[];
  default_fields: string[];
  has_detail: boolean;
  is_product: boolean;
};

/**
 * نوع داده «PageRow».
 * فیلدها (7): id، title، slug، in_menu، has_design، dirty، url.
 */
export type PageRow = { id: number; title: string; slug: string; in_menu: boolean; has_design: boolean; dirty: boolean; url: string };

/**
 * نوع داده «VersionT».
 * فیلدها (5): id، label، kind، created_at، user.
 */
export type VersionT = { id: number; label: string; kind: string; created_at: string; user: string };

/**
 * نوع داده «SectionT».
 * فیلدها (4): id، title، type، created_at.
 */
export type SectionT = { id: number; title: string; type: string; created_at: string };

/**
 * نوع داده «StarterT».
 * فیلدها (5): key، title، desc، icon، slug.
 */
export type StarterT = { key: string; title: string; desc: string; icon: string; slug: string };

/**
 * نوع داده «PreviewT».
 * فیلدها (4): running، url، admin_user، admin_password.
 */
export type PreviewT = { running: boolean; url: string; admin_user: string; admin_password: string };

/**
 * نوع داده «ThemeOptions».
 * فیلدها (4): fonts، styles?، presets، buttons.
 */
export type ThemeOptions = {
  fonts: { value: string; label: string; family: string }[];
  styles?: StyleT[];
  presets: { key: string; label: string; colors: Partial<ThemeColors> }[];
  buttons: { value: string; label: string }[];
};
export type StatusT = { dirty: boolean; published_at: string | null; rev: number };

/**
 * نوع داده «Bootstrap».
 * فیلدها (17): project، target، page، doc، status، notice، catalog، starters، theme، menu،
 * theme_options، pages و 5 مورد دیگر.
 */
export type Bootstrap = {
  project: { slug: string; name: string; site_title: string; has_cart: boolean };
  target: "page" | "header" | "footer";
  page: { id: number; title: string; slug: string; in_menu: boolean; kind: string } | null;
  doc: Doc;
  status: StatusT;
  notice: string;
  catalog: Catalog;
  starters: StarterT[];
  theme: ThemeT;
  menu: MenuRow[];
  theme_options: ThemeOptions;
  pages: PageRow[];
  models: ModelT[];
  media: AssetT[];
  sections: SectionT[];
  versions: VersionT[];
  preview: PreviewT;
};

/**
 * نوع داده «PublishResp».
 * فیلدها (9): ok، message، technical، preview_url، warnings، status، versions، pages، preview.
 */
export type PublishResp = {
  ok: boolean;
  message: string;
  technical: string;
  preview_url: string;
  warnings: { id: string; type: string; text: string }[];
  status: StatusT;
  versions: VersionT[];
  pages: PageRow[];
  preview: PreviewT;
};
