import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import App from "./App";

const metadata = {
  source_name: "test.xlsx",
  min_date: "2025-01-01",
  max_date: "2025-12-31",
  provinces: ["DKI Jakarta"],
  categories: ["Mangkok"],
  payment_methods: ["COD"],
};

const dashboard = {
  kpis: {
    payment_total: 0,
    total_orders: 0,
    completed_orders: 0,
    average_payment: 0,
    units_ordered: 0,
    returned_units: 0,
    cancellation_rate: 0,
  },
  monthly_trend: [],
  top_provinces: [],
  top_categories: [],
  payment_methods: [],
  order_statuses: [],
  insights: "Tidak terdapat pesanan",
  preview: [],
  filtered_count: 0,
  quality: {},
};

beforeEach(() => {
  vi.restoreAllMocks();
  globalThis.fetch = vi.fn(async (url) => {
    if (String(url).endsWith("/meta.json")) {
      return { ok: true, json: async () => metadata };
    }
    if (String(url).endsWith("/orders.json")) {
      return { ok: true, json: async () => [] };
    }
    return { ok: false, json: async () => ({ detail: "Not found" }) };
  });
});

describe("App", () => {
  it("loads metadata and renders an empty dashboard safely", async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText("Tidak terdapat pesanan pada kriteria yang dipilih.")).toBeInTheDocument();
    });
  });

  it("blocks reversed date ranges", async () => {
    render(<App />);
    await waitFor(() => expect(screen.getAllByText("Filter analisis").length).toBeGreaterThan(0));

    fireEvent.click(screen.getAllByText("Filter analisis")[0]);
    const dateInputs = document.querySelectorAll('input[type="date"]');
    fireEvent.change(dateInputs[0], { target: { value: "2025-12-31" } });
    fireEvent.change(dateInputs[1], { target: { value: "2025-01-01" } });
    fireEvent.click(screen.getByText("Terapkan Filter"));

    expect(
      screen.getByText("Tanggal mulai tidak boleh lebih besar dari tanggal akhir."),
    ).toBeInTheDocument();
  });
});
