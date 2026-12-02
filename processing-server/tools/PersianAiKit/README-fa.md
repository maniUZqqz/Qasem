# کیتِ هوشِ مصنوعیِ فارسی (`processing/tools/PersianAiKit/`)

> سه ابزارِ مستقلِ C# (.NET 8) که روی نودِ پردازش اجرا می‌شوند: ویرایشگرِ عکس، ویرایشگرِ ویدیو و سرویسِ صدا. هر کدام یک `README.md` و `.sln` و فایل‌های `Run-Server.bat` / `Run-SelfTest.bat` خودش را دارد؛ نودِ پردازش (`processing/agent.py` و `setup_kit.py`) آن‌ها را راه می‌اندازد و صدا می‌زند. این فایل فقط نقشهٔ پوشه‌هاست؛ راهنمای هر ابزار در README خودش است.

## ساختارِ هر ابزار

| پوشه | کار |
|---|---|
| `<ابزار>/src/PersianAiKit.<ابزار>/` | کتابخانهٔ اصلی: منطقِ ویرایش/پردازش (بدونِ وب). |
| `<ابزار>/src/PersianAiKit.<ابزار>.Server/` | سرورِ وب + API (`Program.cs`) و رابطِ مرورگر در `wwwroot/` (`app.js`، `app.css`). |
| `<ابزار>/src/PersianAiKit.<ابزار>.SelfTest/` | خودآزمونِ خطِ فرمان (`Program.cs`). |
| `<ابزار>/samples/`، `research/`، `tools/` | نمونه‌ها، یادداشت‌های پژوهش و اسکریپت‌های کمکی (مثلاً دانلودِ مدل‌ها). |

## ابزارها

| ابزار | کار | فایل‌های مهمِ کتابخانه |
|---|---|---|
| `Photo/` | ویرایشگرِ عکس (نور و رنگ، منحنی، وضوح، ماسک/حذفِ پس‌زمینه) آفلاین با OpenCV؛ به‌اضافهٔ «ویرایش با هوش مصنوعی». | `PhotoService.cs` (کتابخانهٔ عکس)، `Recipe.cs` (دستورِ ویرایش)، `Engine/` (الگوریتم‌ها)، `Ai/` (ویرایشِ هوشمند). |
| `Video/` | ویرایشگرِ ویدیو با ffmpeg: فیلترها، رنگ (LUT)، صدا (loudnorm) و ویرایشِ هوشمند. | `VideoService.cs` (کتابخانه و کارها)، `VideoRecipe.cs` (دستورِ ویرایش)، `Engine/FilterGraph.cs` (گرافِ فیلتر)، `Ai/` (ویرایشِ هوشمند). |
| `Voice/` | سرویسِ صدا: تشخیصِ گفتار (Vosk)، گفتار از متن (Piper)، متنِ فارسی و پلی به سرویسِ صدای پایتونی. | `Asr/VoskAsr.cs`، `Tts/PiperTts.cs`، `Text/PersianText.cs`، `Server/VoiceGateway.cs`، `Server/SelfSignedCert.cs`. |

> برای تغییر: منطقِ ویرایش ⇐ کتابخانهٔ همان ابزار؛ API/رابطِ وب ⇐ `Server/Program.cs` و `wwwroot/`؛ خودآزمون ⇐ `SelfTest/Program.cs`.
