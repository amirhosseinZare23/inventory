import { useState } from "react";
import { useTranslation } from "react-i18next";

import { formatDate, toEnglishDigits } from "@/lib/format";
import { parseJalali } from "@/lib/jalali";

import { inputClass } from "./form";

type Props = {
  /** ISO date (YYYY-MM-DD) or "". The API always receives this format. */
  value: string;
  onChange: (iso: string) => void;
  label: string;
};

/**
 * In English: the browser's date picker (Gregorian).
 * In Persian: a text box for a Jalali date such as ۱۴۰۵/۰۸/۲۳, converted to an ISO date.
 */
export function DateInput({ value, onChange, label }: Props) {
  const { t, i18n } = useTranslation();
  const [text, setText] = useState("");
  const [invalid, setInvalid] = useState(false);

  if (i18n.language !== "fa") {
    return (
      <label className="flex items-center gap-2 text-sm">
        {label}
        <input type="date" className={`${inputClass} w-auto`} value={value} onChange={(e) => onChange(e.target.value)} />
      </label>
    );
  }

  const commit = () => {
    if (!text.trim()) {
      setInvalid(false);
      onChange("");
      return;
    }
    const iso = parseJalali(text, toEnglishDigits);
    setInvalid(iso === null);
    if (iso) onChange(iso);
  };

  return (
    <label className="flex items-center gap-2 text-sm">
      {label}
      <input
        dir="ltr"
        className={`${inputClass} w-32 ${invalid ? "border-red-500" : ""}`}
        placeholder={value ? formatDate(value, "fa") : "۱۴۰۵/۰۱/۰۱"}
        value={text}
        onChange={(e) => setText(e.target.value)}
        onBlur={commit}
        onKeyDown={(e) => e.key === "Enter" && commit()}
        title={t("dates.jalaliHint")}
      />
    </label>
  );
}
