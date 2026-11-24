import { act, render, renderHook, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import i18n from "@/i18n";

import type { TourStep } from "./steps";
import { Tour } from "./Tour";
import { useTour } from "./useTour";

const steps: TourStep[] = [
  { id: "welcome" },
  { id: "inventory", target: "nav:/inventory" },
  { id: "lowStock", target: "missing-on-this-page" },
  { id: "audit", target: "nav:/audit", roles: ["OWNER", "ADMIN"] },
  { id: "finish", target: "tour-button" },
];

function Page() {
  return (
    <>
      <aside>
        <a data-tour="nav:/inventory">Inventory</a>
        <a data-tour="nav:/audit">Audit</a>
      </aside>
      <button data-tour="tour-button">Tour</button>
    </>
  );
}

function renderTour(role: "OWNER" | "VIEWER" = "OWNER", onClose = vi.fn()) {
  render(
    <>
      <Page />
      <Tour role={role} onClose={onClose} steps={steps} />
    </>,
  );
  return onClose;
}

const title = () => screen.getByRole("heading", { level: 2 });
// The tour appears one animation frame after the page is drawn.
const appear = () => screen.findByRole("dialog");

describe("Tour", () => {
  it("starts with the welcome step and moves forward and back", async () => {
    await i18n.changeLanguage("en");
    renderTour();
    await appear();

    expect(title()).toHaveTextContent("Welcome to Inventory Management");
    expect(screen.getByText("Step 1 of 4")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Back" })).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(title()).toHaveTextContent("Inventory");

    await userEvent.click(screen.getByRole("button", { name: "Back" }));
    expect(title()).toHaveTextContent("Welcome to Inventory Management");
  });

  it("leaves out steps without a target on the page and steps the role may not see", async () => {
    await i18n.changeLanguage("en");
    renderTour("VIEWER");
    await appear();

    expect(screen.getByText("Step 1 of 3")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Next" }));
    await userEvent.click(screen.getByRole("button", { name: "Next" }));
    // lowStock (no target) and audit (owners and admins only) were skipped.
    expect(title()).toHaveTextContent("That's it");
  });

  it("closes with Finish, Skip tour and Escape", async () => {
    await i18n.changeLanguage("en");
    const onClose = renderTour("VIEWER");
    await appear();

    await userEvent.click(screen.getByRole("button", { name: "Skip tour" }));
    await userEvent.keyboard("{Escape}");
    for (let i = 0; i < 2; i++) await userEvent.click(screen.getByRole("button", { name: "Next" }));
    await userEvent.click(screen.getByRole("button", { name: "Finish" }));

    expect(onClose).toHaveBeenCalledTimes(3);
  });

  it("speaks Persian with Persian digits when the language is fa", async () => {
    renderTour();
    await appear();

    expect(title()).toHaveTextContent("به مدیریت موجودی خوش آمدید");
    expect(screen.getByText("مرحلهٔ ۱ از ۴")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "بعدی" })).toBeInTheDocument();
  });
});

describe("useTour", () => {
  it("starts once by itself and not again after it was closed", () => {
    const first = renderHook(({ ready }) => useTour({ ready }), { initialProps: { ready: false } });
    expect(first.result.current.open).toBe(false);

    first.rerender({ ready: true });
    expect(first.result.current.open).toBe(true);

    act(() => first.result.current.close());
    expect(first.result.current.open).toBe(false);
    expect(localStorage.getItem("tour.completed")).toBe("1");

    const second = renderHook(() => useTour({ ready: true }));
    expect(second.result.current.open).toBe(false);

    act(() => second.result.current.start());
    expect(second.result.current.open).toBe(true);
  });
});
