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
    payment_total: 1_234_567,
    total_orders: 1062,
    completed_orders: 900,
    average_payment: 1234,
    units_ordered: 2000,
    returned_units: 10,
    cancellation_rate: 0.1365,
  },
  monthly_trend: [
    { bulan: "2025-06", pembayaran: 100, pesanan: 1 },
    { bulan: "2025-07", pembayaran: null, pesanan: null },
    { bulan: "2025-08", pembayaran: 200, pesanan: 2 },
  ],
  top_provinces: [],
  top_categories: [],
  payment_methods: [],
  order_statuses: [],
  insights: "Tidak terdapat pesanan",
  preview: [],
  filtered_count: 1,
  quality: {},
};

const response = (body, ok = true) => ({
  ok,
  json: async () => body,
});

beforeEach(() => {
  vi.restoreAllMocks();
  globalThis.fetch = vi.fn(async (url) => {
    if (String(url).includes("/api/metadata")) return response(metadata);
    if (String(url).includes("/api/dashboard")) return response(dashboard);
    return response({ detail: "Not found" }, false);
  });
});

describe("App", () => {
  it("requests metadata and dashboard once and formats values for Indonesia", async () => {
    render(<App />);

    expect(await screen.findByText("1.062")).toBeInTheDocument();
    expect(screen.getByText("13,65%")).toBeInTheDocument();
    expect(screen.getByText("Juli 2025: tidak ada data.")).toBeInTheDocument();

    expect(
      globalThis.fetch.mock.calls.filter(([url]) => String(url).includes("/api/metadata")),
    ).toHaveLength(1);
    expect(
      globalThis.fetch.mock.calls.filter(([url]) => String(url).includes("/api/dashboard")),
    ).toHaveLength(1);
  });

  it("exports the last applied filters, not edits that have not been applied", async () => {
    render(<App />);
    await screen.findByText("1.062");

    fireEvent.click(screen.getByRole("button", { name: /Filter analisis/ }));
    fireEvent.change(screen.getByLabelText("Tanggal Mulai"), {
      target: { value: "2025-02-01" },
    });
    fireEvent.change(screen.getByLabelText("Tanggal Akhir"), {
      target: { value: "2025-11-30" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Terapkan Filter" }));
    await waitFor(() => {
      expect(globalThis.fetch.mock.calls.some(([url]) => String(url).includes("start_date=2025-02-01")))
        .toBe(true);
    });

    fireEvent.change(screen.getByLabelText("Tanggal Mulai"), {
      target: { value: "2025-03-01" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Kualitas data dan rincian pesanan/ }));
    const exportLink = screen.getByRole("link", { name: /Unduh hasil filter sebagai Excel/ });

    expect(exportLink.getAttribute("href")).toContain("start_date=2025-02-01");
    expect(exportLink.getAttribute("href")).toContain("end_date=2025-11-30");
    expect(exportLink.getAttribute("href")).not.toContain("start_date=2025-03-01");
  });

  it("blocks reversed date ranges and exposes the error as an alert", async () => {
    render(<App />);
    await screen.findByText("1.062");

    fireEvent.click(screen.getByRole("button", { name: /Filter analisis/ }));
    fireEvent.change(screen.getByLabelText("Tanggal Mulai"), {
      target: { value: "2025-12-31" },
    });
    fireEvent.change(screen.getByLabelText("Tanggal Akhir"), {
      target: { value: "2025-01-01" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Terapkan Filter" }));

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Tanggal mulai tidak boleh lebih besar dari tanggal akhir.",
    );
  });

  it("closes a multiselect with Escape and returns focus to its trigger", async () => {
    render(<App />);
    await screen.findByText("1.062");

    fireEvent.click(screen.getByRole("button", { name: /Filter analisis/ }));
    const provinceTrigger = screen.getByRole("button", { name: "Provinsi: Semua" });
    fireEvent.click(provinceTrigger);
    expect(provinceTrigger).toHaveAttribute("aria-expanded", "true");

    fireEvent.keyDown(document, { key: "Escape" });

    expect(provinceTrigger).toHaveAttribute("aria-expanded", "false");
    expect(provinceTrigger).toHaveFocus();
  });

  it("offers a retry when metadata cannot load", async () => {
    globalThis.fetch = vi
      .fn()
      .mockResolvedValueOnce(response({}, false))
      .mockResolvedValueOnce(response(metadata))
      .mockResolvedValueOnce(response(dashboard));
    render(<App />);

    expect(await screen.findByRole("alert")).toHaveTextContent("Metadata API tidak tersedia.");
    fireEvent.click(screen.getByRole("button", { name: "Coba lagi" }));

    expect(await screen.findByText("1.062")).toBeInTheDocument();
    expect(globalThis.fetch).toHaveBeenCalledTimes(3);
  });
});
