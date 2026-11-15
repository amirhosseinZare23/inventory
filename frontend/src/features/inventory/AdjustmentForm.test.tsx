import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { server } from "@/test/server";
import { renderWithProviders } from "@/test/render";

import { AdjustmentForm } from "./AdjustmentForm";

const page = <T,>(results: T[]) => ({ count: results.length, next: null, previous: null, results });

describe("AdjustmentForm", () => {
  it("sends the same Idempotency-Key again when the user retries after an error", async () => {
    const keys: (string | null)[] = [];
    let attempt = 0;
    server.use(
      http.get("*/api/v1/products/", () =>
        HttpResponse.json(page([{ id: 10, sku: "BRG-001", name: "Bearing" }])),
      ),
      http.get("*/api/v1/warehouses/", () =>
        HttpResponse.json(page([{ id: 1, code: "WH-1", name: "Central" }])),
      ),
      http.post("*/api/v1/inventory/adjustments/", ({ request }) => {
        keys.push(request.headers.get("Idempotency-Key"));
        attempt += 1;
        return attempt === 1
          ? HttpResponse.json(
              { error: { code: "server_error", message: "Try again", details: {} } },
              { status: 500 },
            )
          : HttpResponse.json({ id: 99 }, { status: 201 });
      }),
    );
    const onDone = vi.fn();
    renderWithProviders(<AdjustmentForm onDone={onDone} />);

    await screen.findByRole("option", { name: "BRG-001 — Bearing" });
    const [product, warehouse] = screen.getAllByRole("combobox");
    await userEvent.selectOptions(product, "10");
    await userEvent.selectOptions(warehouse, "1");
    await userEvent.type(screen.getByLabelText("تعداد"), "۵");

    await userEvent.click(screen.getByRole("button", { name: "ذخیره" }));
    await screen.findByText("خطای سرور رخ داد.");
    await userEvent.click(screen.getByRole("button", { name: "ذخیره" }));

    await waitFor(() => expect(onDone).toHaveBeenCalled());
    expect(keys).toHaveLength(2);
    expect(keys[0]).toBeTruthy();
    expect(keys[1]).toBe(keys[0]);
  });
});
