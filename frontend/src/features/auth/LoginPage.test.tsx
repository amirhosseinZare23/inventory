import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import i18n from "@/i18n";
import { server } from "@/test/server";
import { renderWithProviders } from "@/test/render";

import { AuthProvider } from "./AuthProvider";
import { LoginPage } from "./LoginPage";

function renderLogin() {
  return renderWithProviders(
    <AuthProvider>
      <LoginPage />
    </AuthProvider>,
    { route: "/login" },
  );
}

describe("LoginPage", () => {
  it("shows a translated message when the credentials are wrong", async () => {
    server.use(
      http.post("*/api/v1/auth/token/", () =>
        HttpResponse.json(
          { error: { code: "not_authenticated", message: "No active account", details: {} } },
          { status: 401 },
        ),
      ),
    );
    renderLogin();

    await userEvent.type(await screen.findByLabelText("ایمیل"), "a@example.com");
    await userEvent.type(screen.getByLabelText("رمز عبور"), "wrong-password");
    await userEvent.click(screen.getByRole("button", { name: "ورود" }));

    expect(await screen.findByText("ایمیل یا رمز عبور اشتباه است.")).toBeInTheDocument();
  });

  it("shows the client-side validation message in the active language", async () => {
    await i18n.changeLanguage("en");
    renderLogin();

    await userEvent.click(await screen.findByRole("button", { name: "Log in" }));

    expect(await screen.findAllByText("This field is required.")).toHaveLength(2);
  });
});
