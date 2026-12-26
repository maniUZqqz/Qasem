"""آزمون‌های «services» — موضوع: عمومی (29 آزمون در 5 کلاس).
کلاس‌ها: OllamaProviderTests، WebResearchTests، WorkflowTests، FFmpegTests، TTSLanguageTests.
اجرا: `python manage.py test services.tests`

Tests for the service layer (Ollama provider, workflow patching, FFmpeg utils).
"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from django.conf import settings
from django.test import SimpleTestCase, override_settings

from services.ai.ollama import (
    OllamaMalformedOutput,
    OllamaProvider,
    close_truncated_json,
    extract_json_block,
    repair_json,
    strip_reasoning,
)
from services.ai.router import TASK_CODE, TASK_REASONING, TASK_RESEARCH, TASK_VISION, model_for
from services.comfyui.workflows import WorkflowError, load_workflow, patch_workflow
from services.video.ffmpeg import (
    concat_audio,
    concat_videos,
    extract_last_frame,
    fit_audio,
    make_silence,
    probe_duration,
)

FFMPEG_AVAILABLE = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


#: The HTTP path is what these tests exercise. A server whose .env routes
#: Ollama through the compute queue (OLLAMA_BASE_URL=agent://any) would
#: otherwise send every call there.
LOCAL_OLLAMA = override_settings(
    UPMARKET_AI={**settings.UPMARKET_AI, "OLLAMA_BASE_URL": "http://127.0.0.1:11434"},
)


@LOCAL_OLLAMA
class OllamaProviderTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Ollama Provider Tests» (پایه: SimpleTestCase)."""

    def test_strip_reasoning_removes_think_blocks(self):
        """آزمون: strip reasoning removes think blocks."""
        text = "<think>internal chain of thought</think>{\"a\": 1}"
        self.assertEqual(strip_reasoning(text), '{"a": 1}')

    def test_extract_json_block_repairs_wrapped_json(self):
        """آزمون: extract json block repairs wrapped json."""
        raw = 'Here is your answer: {"summary": "خوب", "n": 2} hope it helps'
        self.assertEqual(extract_json_block(raw), {"summary": "خوب", "n": 2})
        self.assertIsNone(extract_json_block("no json here"))

    @patch("services.ai.ollama.requests.post")
    def test_generate_json_parses_response(self, mock_post):
        """آزمون: generate json parses response."""
        mock_post.return_value = MagicMock(
            status_code=200,
            json=lambda: {"response": '<think>hmm</think>{"summary": "تست"}'},
            raise_for_status=lambda: None,
        )
        provider = OllamaProvider(retries=0)
        parsed, raw = provider.generate_json("qwq:32b", "test prompt")
        self.assertEqual(parsed, {"summary": "تست"})
        payload = mock_post.call_args.kwargs["json"]
        self.assertEqual(payload["format"], "json")
        self.assertEqual(payload["model"], "qwq:32b")

    @patch("services.ai.ollama.requests.post")
    def test_generate_json_raises_on_garbage(self, mock_post):
        """آزمون: generate json raises on garbage. خطای مورد انتظار: OllamaMalformedOutput."""
        mock_post.return_value = MagicMock(
            status_code=200,
            json=lambda: {"response": "absolutely not json"},
            raise_for_status=lambda: None,
        )
        provider = OllamaProvider(retries=0)
        with self.assertRaises(OllamaMalformedOutput):
            provider.generate_json("qwq:32b", "test prompt")
        # one original call + one self-repair feedback call
        self.assertEqual(mock_post.call_count, 2)

    def test_repair_json_fixes_code_fences_and_trailing_commas(self):
        """آزمون: repair json fixes code fences and trailing commas."""
        raw = '```json\n{"a": 1, "b": [1, 2,],}\n```'
        self.assertEqual(repair_json(raw), {"a": 1, "b": [1, 2]})

    def test_repair_json_fixes_missing_comma_between_lines(self):
        """آزمون: repair json fixes missing comma between lines."""
        raw = '{"a": "یک"\n"b": "دو"}'
        self.assertEqual(repair_json(raw), {"a": "یک", "b": "دو"})

    def test_repair_json_recovers_truncated_output(self):
        """آزمون: repair json recovers truncated output."""
        # the exact failure mode from beter.md #5: generation cut off mid-object
        raw = '{"captions": [{"platform": "INSTAGRAM", "short": "سلام", "medium": "متن بلندتر'
        parsed = repair_json(raw)
        self.assertIsInstance(parsed, dict)
        self.assertEqual(parsed["captions"][0]["platform"], "INSTAGRAM")
        self.assertEqual(parsed["captions"][0]["short"], "سلام")

    def test_close_truncated_json_balances_brackets(self):
        """آزمون: close truncated json balances brackets."""
        self.assertEqual(
            close_truncated_json('{"a": {"b": [1, 2'), '{"a": {"b": [1, 2]}}'
        )

    @patch("services.ai.ollama.requests.post")
    def test_generate_json_repairs_locally_without_second_call(self, mock_post):
        """آزمون: generate json repairs locally without second call."""
        mock_post.return_value = MagicMock(
            status_code=200,
            json=lambda: {"response": '{"summary": "تست",}'},
            raise_for_status=lambda: None,
        )
        provider = OllamaProvider(retries=0)
        parsed, _ = provider.generate_json("qwq:32b", "test prompt")
        self.assertEqual(parsed, {"summary": "تست"})
        self.assertEqual(mock_post.call_count, 1)

    @patch("services.ai.ollama.requests.post")
    def test_generate_json_asks_model_to_fix_unrepairable_output(self, mock_post):
        """آزمون: generate json asks model to fix unrepairable output."""
        responses = [
            {"response": 'کاملاً خراب و بدون آبجکت'},
            {"response": '{"summary": "درست شد"}'},
        ]
        mock_post.side_effect = [
            MagicMock(status_code=200, json=(lambda r=r: r), raise_for_status=lambda: None)
            for r in responses
        ]
        provider = OllamaProvider(retries=0)
        parsed, _ = provider.generate_json("qwq:32b", "test prompt")
        self.assertEqual(parsed, {"summary": "درست شد"})
        self.assertEqual(mock_post.call_count, 2)
        fix_prompt = mock_post.call_args.kwargs["json"]["prompt"]
        self.assertIn("INVALID JSON", fix_prompt)

    def test_market_v3_validator_defaults_and_normalizes_competitors(self):
        """آزمون: market v3 validator defaults and normalizes competitors."""
        from services.ai.prompts.market_analysis import validate_market

        parsed = {
            "observations": [],
            "competitor_positioning": [],
            "common_messaging": [],
            "content_patterns": [],
            "pricing_observations": [],
            "common_customer_concerns": [],
            "content_gaps": [],
            "differentiation_opportunities": [],
            "strategy_summary": "استراتژی",
            "confidence": "low",
            "competitors": [
                {"name": "برند X", "strengths": "قیمت پایین", "price": 120000},
                "garbage-entry",
            ],
        }
        ok, problems = validate_market(parsed)
        self.assertTrue(ok, problems)
        self.assertEqual(parsed["comparison"], [])  # missing → defaulted, not fatal
        self.assertEqual(len(parsed["competitors"]), 1)  # non-dict entries dropped
        competitor = parsed["competitors"][0]
        self.assertEqual(competitor["strengths"], ["قیمت پایین"])  # str → list
        self.assertEqual(competitor["price"], "120000")  # scalar → str
        self.assertEqual(competitor["where_sells"], "")  # missing field filled
        self.assertEqual(parsed["confidence"], "LOW")

    def test_poster_text_overlay_draws_persian_text(self):
        """آزمون: poster text overlay draws persian text. خطای مورد انتظار: OverlayError."""
        from PIL import Image

        from services.imaging.text_overlay import OverlayError, add_poster_text

        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "poster.png"
            Image.new("RGB", (416, 608), (10, 10, 40)).save(src)
            out = Path(tmp) / "poster_text.png"
            result = add_poster_text(
                src, out, headline="کفش رویایی", subline="سبک و راحت", badge="۲۵۰,۰۰۰ تومان"
            )
            self.assertTrue(Path(result).is_file())
            with Image.open(result) as final:
                self.assertEqual(final.size, (416, 608))
                # the dark source must now contain bright headline pixels
                self.assertGreater(final.convert("L").getextrema()[1], 200)
            with self.assertRaises(OverlayError):
                add_poster_text(src, out, headline="", subline="", badge="")

    def test_router_maps_tasks_to_configured_models(self):
        """آزمون: router maps tasks to configured models. خطای مورد انتظار: ValueError."""
        # "REASONING" is the everyday-text task (gemma3:12b, services.ai.priority.DEFAULT_MODELS); qwq:32b is what "RESEARCH" uses
        self.assertEqual(model_for(TASK_REASONING), "gemma3:12b")
        self.assertEqual(model_for(TASK_RESEARCH), "qwq:32b")
        self.assertEqual(model_for(TASK_VISION), "qwen3-vl:30b")
        self.assertEqual(model_for(TASK_CODE), "qwen3-coder:30b")
        with self.assertRaises(ValueError):
            model_for("NOPE")


class WebResearchTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Web Research Tests» (پایه: SimpleTestCase)."""

    @patch("services.research.web.requests.get")
    def test_digikala_parsing_converts_rial_to_toman(self, mock_get):
        """آزمون: digikala parsing converts rial to toman."""
        from services.research.web import search_digikala

        mock_get.return_value = MagicMock(
            status_code=200,
            raise_for_status=lambda: None,
            json=lambda: {
                "data": {
                    "products": [
                        {
                            "title_fa": "کفش اسپرت مردانه",
                            "url": {"uri": "/product/dkp-1/"},
                            "default_variant": {
                                "price": {"selling_price": 11900000, "rrp_price": 12000000}
                            },
                        }
                    ]
                }
            },
        )
        items = search_digikala("کفش")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["price_toman"], 1190000)  # rial → toman
        self.assertEqual(items[0]["rrp_toman"], 1200000)
        self.assertTrue(items[0]["url"].startswith("https://www.digikala.com/"))

    @patch("services.research.web.requests.get")
    def test_research_product_records_source_failures(self, mock_get):
        """آزمون: research product records source failures."""
        import requests as requests_lib

        from services.research.web import research_product

        mock_get.side_effect = requests_lib.ConnectionError("blocked")
        result = research_product("کفش")
        self.assertEqual(result["items"], [])
        self.assertTrue(all(not source["ok"] for source in result["sources"]))
        # digikala + torob + basalam failures + web-search "not configured" note
        self.assertEqual(
            [s["source"] for s in result["sources"]], ["digikala", "torob", "basalam", "web"],
        )
        web_source = result["sources"][-1]
        self.assertTrue(web_source.get("skipped"))

    @patch("services.research.web.requests.get")
    def test_searxng_web_search_parsing(self, mock_get):
        """آزمون: searxng web search parsing."""
        from django.test import override_settings

        from services.research.web import research_product

        def fake_get(url, **kwargs):
            """ابزارِ کمکیِ درونیِ آزمون: fake get."""
            if "searxng" in url or ":8888" in url:
                return MagicMock(
                    raise_for_status=lambda: None,
                    json=lambda: {
                        "results": [
                            {
                                "title": "فروشگاه رقیب کفش",
                                "url": "https://competitor-shop.ir/shoes",
                                "content": "خرید کفش اسپرت با ارسال رایگان",
                            }
                        ]
                    },
                )
            import requests as requests_lib

            raise requests_lib.ConnectionError("marketplace down")

        mock_get.side_effect = fake_get
        with override_settings(
            UPMARKET_RESEARCH={
                "WEB_SEARCH_PROVIDER": "searxng",
                "SEARXNG_BASE_URL": "http://localhost:8888",
                "BRAVE_API_KEY": "",
            }
        ):
            result = research_product("کفش", web_query="خرید کفش")
        web_items = [i for i in result["items"] if i["source"] == "web:searxng"]
        self.assertEqual(len(web_items), 1)
        self.assertEqual(web_items[0]["url"], "https://competitor-shop.ir/shoes")
        self.assertIn("ارسال رایگان", web_items[0]["snippet"])
        web_source = [s for s in result["sources"] if s["source"] == "web:searxng"][0]
        self.assertTrue(web_source["ok"])
        self.assertEqual(web_source["query"], "خرید کفش")

    @patch("services.research.web.requests.get")
    def test_brave_web_search_requires_key(self, mock_get):
        """آزمون: brave web search requires key. خطای مورد انتظار: WebSearchNotConfigured."""
        from django.test import override_settings

        from services.research.web import WebSearchNotConfigured, search_web

        with override_settings(
            UPMARKET_RESEARCH={
                "WEB_SEARCH_PROVIDER": "brave",
                "SEARXNG_BASE_URL": "",
                "BRAVE_API_KEY": "",
            }
        ):
            with self.assertRaises(WebSearchNotConfigured):
                search_web("کفش")
        mock_get.assert_not_called()


class WorkflowTests(SimpleTestCase):
    """مجموعهٔ آزمون‌های «Workflow Tests» (پایه: SimpleTestCase)."""

    def test_load_and_patch_wan22_workflow(self):
        """آزمون: load and patch wan22 workflow."""
        graph, manifest = load_workflow("wan22_i2v", "v1")
        patched = patch_workflow(
            graph,
            manifest,
            image="anchor.png",
            positive="cinematic product shot",
            negative="blurry",
            seed=42,
            filename_prefix="upmarket/test",
        )
        self.assertEqual(patched["1"]["inputs"]["image"], "anchor.png")
        self.assertEqual(patched["10"]["inputs"]["text"], "cinematic product shot")
        self.assertEqual(patched["11"]["inputs"]["text"], "blurry")
        self.assertEqual(patched["13"]["inputs"]["noise_seed"], 42)
        self.assertEqual(patched["14"]["inputs"]["noise_seed"], 42)
        self.assertEqual(patched["17"]["inputs"]["filename_prefix"], "upmarket/test")
        # original graph must stay untouched
        self.assertEqual(graph["1"]["inputs"]["image"], "example.png")

    def test_unknown_input_rejected(self):
        """آزمون: unknown input rejected. خطای مورد انتظار: WorkflowError."""
        graph, manifest = load_workflow("wan22_i2v", "v1")
        with self.assertRaises(WorkflowError):
            patch_workflow(graph, manifest, nonexistent="x")

    def test_missing_workflow_raises(self):
        """آزمون: missing workflow raises. خطای مورد انتظار: WorkflowError."""
        with self.assertRaises(WorkflowError):
            load_workflow("does_not_exist", "v1")

    def test_flux_txt2img_template_loads_and_patches(self):
        """آزمون: flux txt2img template loads and patches."""
        graph, manifest = load_workflow("flux_txt2img", "v1")
        patched = patch_workflow(
            graph, manifest, positive="a red shoe poster", negative="blurry",
            seed=7, width=832, height=1216, filename_prefix="upmarket/test",
        )
        self.assertEqual(patched["4"]["inputs"]["text"], "a red shoe poster")
        self.assertEqual(patched["5"]["inputs"]["width"], 832)
        self.assertEqual(patched["2"]["inputs"]["seed"], 7)
        # FLUX-dev is guidance-distilled: cfg must stay 1.0 and the positive
        # conditioning must flow through the FluxGuidance node
        self.assertEqual(patched["2"]["inputs"]["cfg"], 1.0)
        self.assertEqual(patched["2"]["inputs"]["positive"], ["8", 0])
        self.assertEqual(patched["8"]["class_type"], "FluxGuidance")
        self.assertEqual(patched["8"]["inputs"]["conditioning"], ["4", 0])
        self.assertEqual(patched["6"]["inputs"]["vae"], ["1", 2])

    def test_flux_txt2img_guidance_is_patchable(self):
        """آزمون: flux txt2img guidance is patchable."""
        graph, manifest = load_workflow("flux_txt2img", "v1")
        patched = patch_workflow(graph, manifest, guidance=4.0)
        self.assertEqual(patched["8"]["inputs"]["guidance"], 4.0)

    def test_flux_img_edit_template_loads_and_patches(self):
        """آزمون: flux img edit template loads and patches."""
        graph, manifest = load_workflow("flux_img_edit", "v1")
        patched = patch_workflow(
            graph, manifest, image="prod.png", positive="clean studio background",
            denoise=0.45, guidance=3.5, seed=7, filename_prefix="upmarket/test",
        )
        self.assertEqual(patched["16"]["inputs"]["image"], "prod.png")
        self.assertEqual(patched["2"]["inputs"]["denoise"], 0.45)
        self.assertEqual(patched["19"]["inputs"]["guidance"], 3.5)
        self.assertEqual(patched["2"]["inputs"]["positive"], ["19", 0])
        self.assertEqual(patched["18"]["inputs"]["pixels"], ["17", 0])


@unittest.skipUnless(FFMPEG_AVAILABLE, "ffmpeg/ffprobe not installed")
class FFmpegTests(SimpleTestCase):
    """Real ffmpeg integration — generates tiny synthetic clips."""

    @classmethod
    def setUpClass(cls):
        """آماده‌سازیِ یک‌باره برای کلِ کلاسِ آزمون."""
        super().setUpClass()
        cls.tmp = Path(tempfile.mkdtemp(prefix="upmarket-ffmpeg-test-"))
        cls.clip1 = cls.tmp / "clip1.mp4"
        cls.clip2 = cls.tmp / "clip2.mp4"
        for clip, color in [(cls.clip1, "red"), (cls.clip2, "blue")]:
            subprocess.run(
                ["ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c={color}:s=64x64:d=1:r=8",
                 "-pix_fmt", "yuv420p", str(clip)],
                capture_output=True, check=True,
            )

    @classmethod
    def tearDownClass(cls):
        """پاک‌سازیِ یک‌باره پس از کلِ کلاسِ آزمون."""
        shutil.rmtree(cls.tmp, ignore_errors=True)
        super().tearDownClass()

    def test_probe_duration(self):
        """آزمون: probe duration."""
        duration = probe_duration(self.clip1)
        self.assertAlmostEqual(duration, 1.0, delta=0.3)

    def test_extract_last_frame(self):
        """آزمون: extract last frame."""
        frame = extract_last_frame(self.clip1, self.tmp / "last.png")
        self.assertTrue(frame.exists())
        self.assertGreater(frame.stat().st_size, 0)

    def test_concat_videos(self):
        """آزمون: concat videos."""
        out = concat_videos([self.clip1, self.clip2], self.tmp / "combined.mp4")
        self.assertTrue(out.exists())
        self.assertAlmostEqual(probe_duration(out), 2.0, delta=0.5)

    def test_audio_helpers(self):
        """آزمون: audio helpers."""
        # 2s sine tone → fit into a 1s window (tempo capped + trim)
        tone = self.tmp / "tone.m4a"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
             "-c:a", "aac", str(tone)],
            capture_output=True, check=True,
        )
        fitted = fit_audio(tone, self.tmp / "fitted.m4a", 1.0)
        self.assertAlmostEqual(probe_duration(fitted), 1.0, delta=0.15)

        silence = make_silence(1.0, self.tmp / "silence.m4a")
        self.assertAlmostEqual(probe_duration(silence), 1.0, delta=0.15)

        combined = concat_audio([fitted, silence], self.tmp / "voice.m4a")
        self.assertAlmostEqual(probe_duration(combined), 2.0, delta=0.3)


class TTSLanguageTests(SimpleTestCase):
    """Voice selection per narration language (fa default, en optional)."""

    def test_edge_voice_for_language(self):
        """آزمون: edge voice for language."""
        from services.audio.tts import ChainTTSProvider, EdgeTTSProvider, get_tts_provider

        def first(provider):
            """ابزارِ کمکیِ درونیِ آزمون: first."""
            # With a second engine installed (Piper) the answer is a chain
            # with Edge first and the other as the fallback.
            return provider.providers[0] if isinstance(provider, ChainTTSProvider) else provider

        fa = first(get_tts_provider(language="fa"))
        en = first(get_tts_provider(language="en"))
        self.assertIsInstance(fa, EdgeTTSProvider)
        self.assertTrue(fa.voice.startswith("fa-IR-"))
        self.assertTrue(en.voice.startswith("en-US-"))

    def test_unsupported_language_rejected(self):
        """آزمون: unsupported language rejected. خطای مورد انتظار: TTSError."""
        from services.audio.tts import TTSError, get_tts_provider

        with self.assertRaises(TTSError):
            get_tts_provider(language="de")


class PosterBadgeTests(SimpleTestCase):
    """پوسترِ هوش مصنوعی: برچسبِ قیمت هم‌رنگِ برند و خوانا، تیترِ دوخطیِ متوازن."""

    def test_badge_takes_the_brand_colour_with_readable_text(self):
        """رنگِ برند روی برچسب می‌آید؛ روی رنگِ روشن متن تیره است؛ رنگِ نامعتبر پیش‌فرض می‌گیرد."""
        from services.imaging.text_overlay import badge_colors

        self.assertEqual(badge_colors("#55b947"), ((85, 185, 71, 240), (24, 24, 32, 255)))
        self.assertEqual(badge_colors("#126F85")[1], (255, 255, 255, 255))
        for bad in ("", None, "red", "#12"):
            self.assertEqual(badge_colors(bad)[0][:3], (124, 58, 237))

    def test_two_line_headline_is_balanced(self):
        """واژهٔ آخر تنها در خطِ دوم نمی‌ماند؛ تیترِ کوتاه یک خط است."""
        from services.imaging.text_overlay import balanced_lines

        self.assertEqual(balanced_lines("آبپاش گیربکسی ۲ اینچ", 26), ["آبپاش گیربکسی ۲ اینچ"])
        two = balanced_lines("برنامهٔ ورزشی و غذاییِ شخصی", 26)
        self.assertEqual(len(two), 2)
        self.assertGreater(len(two[1].split()), 1)
