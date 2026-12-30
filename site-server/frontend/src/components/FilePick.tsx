/**
 * خانهٔ انتخابِ فایل با نوشتهٔ فارسی.
 *
 * خانهٔ خامِ مرورگر (`<input type="file">`) نوشته‌اش به زبانِ خودِ مرورگر است («No file chosen») و وسطِ
 * صفحهٔ فارسی انگلیسی دیده می‌شود. این‌جا همان ورودی پنهان است و یک دکمهٔ فارسی آن را باز می‌کند؛ نامِ فایلِ
 * انتخاب‌شده هم کنارش می‌آید. همهٔ propهای ورودیِ فایل (accept، multiple، disabled، data-testid…) همان‌طور
 * به خودِ ورودی می‌رسند، پس جای خانهٔ خام می‌نشیند و کدِ صفحه عوض نمی‌شود.
 */
import { forwardRef, useImperativeHandle, useRef, useState } from "react";

type Props = Omit<React.InputHTMLAttributes<HTMLInputElement>, "type"> & { label?: string };

/** نوشتهٔ کنارِ دکمه: هیچ فایل، نامِ یک فایل، یا شمارِ چند فایل. */
function chosen(files: FileList | null): string {
  if (!files || files.length === 0) return "";
  return files.length === 1 ? files[0].name : `${files.length.toLocaleString("fa-IR")} فایل انتخاب شد`;
}

/**
 * کامپوننت React «FilePick»: دکمهٔ «انتخابِ فایل» و نامِ فایل.
 * ورودی‌ها (props): label = نوشتهٔ دکمه؛ بقیه همان propهای `<input type="file">`.
 * خروجی: JSX. `ref` به خودِ ورودی می‌رسد (برای خواندنِ `files` یا پاک کردنِ `value`).
 */
const FilePick = forwardRef<HTMLInputElement, Props>(function FilePick({ label, className, onChange, multiple, disabled, ...rest }, ref) {
  const input = useRef<HTMLInputElement>(null);
  const [name, setName] = useState("");
  // صفحه‌ها بعد از آپلود `ref.current.value = ""` می‌گذارند تا همان فایل دوباره انتخاب شود؛ نامِ نوشته‌شده هم باید پاک شود.
  useImperativeHandle(ref, () => ({
    get files() { return input.current?.files ?? null; },
    get value() { return input.current?.value ?? ""; },
    set value(v: string) { if (input.current) input.current.value = v; if (!v) setName(""); },
    click: () => input.current?.click(),
  }) as HTMLInputElement, []);
  return (
    <span className={`u-filepick ${className ?? ""}`}>
      <button type="button" className="u-filepick-btn" disabled={disabled} onClick={() => input.current?.click()}>
        {label ?? (multiple ? "انتخابِ فایل‌ها" : "انتخابِ فایل")}
      </button>
      <bdi className="u-filepick-name" aria-live="polite">{name || "هنوز فایلی انتخاب نشده"}</bdi>
      <input
        {...rest}
        ref={input}
        type="file"
        multiple={multiple}
        disabled={disabled}
        className="sr-only"
        tabIndex={-1}
        onChange={(e) => {
          const picked = chosen(e.target.files);
          onChange?.(e);
          setName(e.target.value ? picked : "");
        }}
      />
    </span>
  );
});

export default FilePick;
