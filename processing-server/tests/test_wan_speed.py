# -*- coding: utf-8 -*-
"""آزمونِ تعویضِ شتاب‌دهندهٔ Wan 2.2 (wan_speed.py): فقط گرافِ شناخته‌شده و فقط وقتی هر دو فایل هست."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wan_speed as W  # noqa: E402


def graph(unet="wan2.2_i2v_%s_noise_14B_fp8_scaled.safetensors", lora=W.OLD):
    """همان گرافِ ویدیوی سایت، کوتاه‌شده."""
    s = {"class_type": "KSamplerAdvanced"}
    return {"2": {"class_type": "UNETLoader", "inputs": {"unet_name": unet % "high"}}, "3": {"class_type": "UNETLoader", "inputs": {"unet_name": unet % "low"}},
            "4": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["2", 0], "shift": 8.0}}, "5": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["3", 0], "shift": 8.0}},
            "8": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["4", 0], "lora_name": lora, "strength_model": 3.0}},
            "9": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["5", 0], "lora_name": lora, "strength_model": 1.5}},
            "13": {**s, "inputs": {"model": ["8", 0], "latent_image": ["12", 2], "add_noise": "enable", "noise_seed": 5, "steps": 8, "cfg": 1, "start_at_step": 0, "end_at_step": 4,
                                   "return_with_leftover_noise": "enable"}},
            "14": {**s, "inputs": {"model": ["9", 0], "latent_image": ["13", 0], "add_noise": "disable", "noise_seed": 0, "steps": 8, "cfg": 1, "start_at_step": 4, "end_at_step": 10000,
                                   "return_with_leftover_noise": "disable"}}}


BOTH = ["wan\\" + W.HIGH, W.LOW, W.OLD]


class Upgrade(unittest.TestCase):
    """تعویض."""

    def test_both_files_present(self):
        """آزمون: نام، شدت، shift و گام‌ها؛ گرافِ ورودی دست نمی‌خورد."""
        src = graph()
        keep = copy.deepcopy(src)
        g, note = W.upgrade(src, BOTH, "fast")
        self.assertEqual(src, keep)
        self.assertEqual((g["8"]["inputs"]["lora_name"], g["8"]["inputs"]["strength_model"]), ("wan\\" + W.HIGH, 1.0))
        self.assertEqual((g["9"]["inputs"]["lora_name"], g["4"]["inputs"]["shift"], g["5"]["inputs"]["shift"]), (W.LOW, 5.0, 5.0))
        self.assertEqual([(g[k]["inputs"]["steps"], g[k]["inputs"]["start_at_step"], g[k]["inputs"]["end_at_step"]) for k in ("13", "14")], [(4, 0, 2), (4, 2, 10000)])
        self.assertEqual(g["13"]["inputs"]["noise_seed"], 5)
        self.assertIn("fast", note)

    def test_best_mode_starts_without_the_lora(self):
        """آزمون: دو گامِ اول از خودِ مدل با cfg؛ نویز فقط یک بار اضافه می‌شود."""
        g, _note = W.upgrade(graph(), BOTH, "best")
        free, hi = g["wan_free"]["inputs"], g["13"]["inputs"]
        self.assertEqual((free["model"], free["cfg"], free["end_at_step"], free["add_noise"]), (["4", 0], 3.5, 2, "enable"))
        self.assertEqual((hi["latent_image"], hi["start_at_step"], hi["end_at_step"], hi["add_noise"]), (["wan_free", 0], 2, 4, "disable"))

    def test_left_alone(self):
        """آزمون: فایل نیست، حالتِ old، مدلِ دیگر، یا شتاب‌دهندهٔ دیگر ⇒ همان گراف."""
        other = graph(unet="AniSora_%s_noise.gguf")
        for g, loras, mode in ((graph(), [W.OLD, W.HIGH], ""), (graph(), BOTH, "old"), (other, BOTH, ""), (graph(lora="x.safetensors"), BOTH, ""), ({"1": {"class_type": "X", "inputs": {}}}, BOTH, ""),
                               (graph(), None, "")):
            out, note = W.upgrade(g, loras, mode)
            self.assertIs(out, g)
            self.assertEqual(note, "")

    def test_names_from_comfy(self):
        """آزمون: هر دو شکلِ پاسخِ ComfyUI و پاسخِ خراب."""
        old = {"LoraLoaderModelOnly": {"input": {"required": {"lora_name": [["a", "b"]]}}}}
        new = {"LoraLoaderModelOnly": {"input": {"required": {"lora_name": ["COMBO", {"options": ["a"]}]}}}}
        self.assertEqual((W.installed(old), W.installed(new), W.installed({}), W.installed(None)), (["a", "b"], ["a"], [], []))


if __name__ == "__main__":
    unittest.main()
