"""آزمونِ «مدلِ مخصوصِ هر سبک»: فقط مدلِ نصب‌شده، گرافِ درست، و بی مدل همان FLUX."""

from unittest import mock

from django.test import SimpleTestCase

from services.comfyui import style_models as S

ANIME = {"comfy_models": {"checkpoints": ["FLUX.1 [dev] FP8.safetensors", "anime\\animagine-xl-4.0-opt.safetensors"], "unet": [], "clip": []}}


class StyleModels(SimpleTestCase):
    def test_only_an_installed_model_is_used(self):
        self.assertIsNone(S.pick({"model": "sdxl_anime"}, ANIME))                 # در مقایسه بدتر از FLUX بود، پس خودکار نیست
        with mock.patch.object(S, "AUTOMATIC", frozenset({"sdxl_anime"})):
            self.assertEqual(S.pick({"model": "sdxl_anime"}, ANIME).key, "sdxl_anime")
        self.assertIsNone(S.pick({"model": "sdxl_anime"}, {"comfy_models": {"checkpoints": ["FLUX.1 [dev] FP8.safetensors"]}}))
        self.assertIsNone(S.pick({"model": "sdxl_anime"}, {}))
        for hints in ({"model": "flux_dev", "alt_model": "sdxl_anime"}, {}, None):
            self.assertIsNone(S.pick(hints, ANIME))

    def test_the_graph_takes_the_same_inputs_as_flux(self):
        g = S.MODELS["sdxl_anime"].patch(positive="a boy on a roof.", negative="text", width=832, height=1216, seed=7, steps=20, guidance=3.5, filename_prefix="x")
        self.assertEqual((g["5"]["inputs"]["width"], g["2"]["inputs"]["seed"], g["2"]["inputs"]["steps"]), (832, 7, 28))
        self.assertTrue(g["4"]["inputs"]["text"].startswith("a boy on a roof, masterpiece"))
        self.assertIn("bad hands", g["3"]["inputs"]["text"])
        self.assertTrue(g["3"]["inputs"]["text"].endswith("text"))
        z = S.MODELS["zimage"].patch(positive="a cup", negative="text", width=1024, height=1024, seed=1, filename_prefix="x")
        self.assertEqual((z["2"]["inputs"]["steps"], z["4"]["inputs"]["text"]), (8, "a cup"))

    def test_every_look_model_is_known(self):
        from apps.looks import library, schema

        for row in library.list_entries():
            self.assertIn(library.style(row["key"])["gen"]["model"], schema.BASE_MODELS)
        self.assertGreaterEqual(sum(library.style(r["key"])["gen"]["model"] == "sdxl_anime" for r in library.list_entries()), 5)
