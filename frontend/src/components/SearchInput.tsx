import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { toEnglishDigits } from "@/lib/format";

import { inputClass } from "./form";

/** A search box that reports its value 300 ms after the user stops typing. */
export function SearchInput({ onSearch, placeholder }: { onSearch: (value: string) => void; placeholder?: string }) {
  const { t } = useTranslation();
  const [value, setValue] = useState("");

  useEffect(() => {
    const timer = setTimeout(() => onSearch(toEnglishDigits(value.trim())), 300);
    return () => clearTimeout(timer);
  }, [value, onSearch]);

  return (
    <input
      type="search"
      className={`${inputClass} max-w-xs`}
      placeholder={placeholder ?? t("actions.search")}
      value={value}
      onChange={(event) => setValue(event.target.value)}
    />
  );
}
