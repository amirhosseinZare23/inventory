import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useTranslation } from "react-i18next";
import { describe, expect, it } from "vitest";

import { LanguageSwitcher } from "./LanguageSwitcher";

function Title() {
  const { t } = useTranslation();
  return <h1>{t("appName")}</h1>;
}

describe("LanguageSwitcher", () => {
  it("switches text and direction without a reload and remembers the choice", async () => {
    render(
      <>
        <LanguageSwitcher />
        <Title />
      </>,
    );
    expect(document.documentElement.dir).toBe("rtl");
    expect(screen.getByRole("heading")).toHaveTextContent("مدیریت موجودی");

    await userEvent.selectOptions(screen.getByRole("combobox"), "en");

    expect(document.documentElement.dir).toBe("ltr");
    expect(document.documentElement.lang).toBe("en");
    expect(screen.getByRole("heading")).toHaveTextContent("Inventory Management");
    expect(localStorage.getItem("language")).toBe("en");
  });
});
