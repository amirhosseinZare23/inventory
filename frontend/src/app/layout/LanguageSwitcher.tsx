import { useTranslation } from "react-i18next";

import { LANGUAGES, type Language } from "@/i18n";

type Props = {
  /** Called after the language changed, for example to save it in the profile. */
  onChange?: (language: Language) => void;
};

export function LanguageSwitcher({ onChange }: Props) {
  const { t, i18n } = useTranslation();

  return (
    <label className="flex items-center gap-2 text-sm">
      <span className="sr-only">{t("language")}</span>
      <select
        className="rounded border border-gray-300 bg-white px-2 py-1"
        value={i18n.language}
        onChange={(event) => {
          const language = event.target.value as Language;
          void i18n.changeLanguage(language);
          onChange?.(language);
        }}
      >
        {LANGUAGES.map((language) => (
          <option key={language} value={language}>
            {t(`languages.${language}`)}
          </option>
        ))}
      </select>
    </label>
  );
}
