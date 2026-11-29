import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import App from "./App";
import { formatAxisIdr, formatMonthId } from "./chart-formatters";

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
    paid_orders: 901,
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
  missing_months: ["2025-07"],
  top_provinces: [],
  top_categories: [],
  payment_methods: [],
  order_statuses: [],
  others_breakdown: [],
  insights: "Tidak terdapat pesanan",
  preview: Array.from({ length: 200 }, (_, index) => ({
    "ID Pesanan": `ORD-${index}`,
    "Tanggal Pesanan": "2025-01-01",
    Provinsi: "DKI Jakarta",
    "Kota/Kabupaten": "Jakarta Selatan",
    "Kategori Produk": "Mangkok",
    "Status Pesanan": "Selesai",
    "Metode Pembayaran": "COD",
    "Jumlah Item": 1,
    "Jumlah Retur": 0,
    "Total Pembayaran (IDR)": 1234,
  })),
  preview_limit: 200,
  filtered_count: 201,
  quality: {
    initial_rows: 18868,
    valid_rows: 18832,
    missing_values: 0,
    duplicate_ids: 0,
    invalid_rows: 36,
    excluded_reasons: {},
    zero_payment_orders: 2623,
    missing_item_rows: 282,
  },
};

const response = (body, ok = true, status = ok ? 200 : 500) => ({
  ok,
  status,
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
    expect(screen.getByText(/Tidak ada pesanan pada: Jul 2025/)).toBeInTheDocument();
    expect(screen.getByText("901")).toBeInTheDocument();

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
    fireEvent.click(screen.getByRole("button", { name: /Rincian pesanan/ }));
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
    expect(screen.getByLabelText("Tanggal Mulai")).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByRole("button", { name: "Terapkan Filter" })).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Coba lagi" })).not.toBeInTheDocument();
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
      .mockResolvedValueOnce(response({}, false, 503))
      .mockResolvedValueOnce(response(metadata))
      .mockResolvedValueOnce(response(dashboard));
    render(<App />);

    expect(await screen.findByRole("alert")).toHaveTextContent("Data belum tersedia di server.");
    fireEvent.click(screen.getByRole("button", { name: "Coba lagi" }));

    expect(await screen.findByText("1.062")).toBeInTheDocument();
    expect(globalThis.fetch).toHaveBeenCalledTimes(3);
  });

  it("retries a failed dashboard request with the same applied filters", async () => {
    let failedFilteredRequest = false;
    globalThis.fetch = vi.fn(async (url) => {
      if (String(url).includes("/api/metadata")) return response(metadata);
      if (String(url).includes("provinces=DKI")) {
        if (!failedFilteredRequest) {
          failedFilteredRequest = true;
          return response({ detail: "server detail" }, false, 503);
        }
        return response(dashboard);
      }
      return response(dashboard);
    });
    render(<App />);
    await screen.findByText("1.062");

    fireEvent.click(screen.getByRole("button", { name: /Filter analisis/ }));
    fireEvent.click(screen.getByRole("button", { name: "Provinsi: Semua" }));
    fireEvent.click(screen.getByRole("checkbox", { name: "DKI Jakarta" }));
    fireEvent.click(screen.getByRole("button", { name: "Terapkan Filter" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Data belum tersedia di server.");
    fireEvent.click(screen.getByRole("button", { name: "Coba lagi" }));

    await waitFor(() => {
      expect(globalThis.fetch.mock.calls.filter(([url]) => String(url).includes("provinces=DKI")))
        .toHaveLength(2);
    });
    expect(screen.getByRole("button", { name: "Provinsi: DKI Jakarta" })).toBeInTheDocument();
  });

  it("maps network failures to an Indonesian message", async () => {
    globalThis.fetch = vi.fn().mockRejectedValueOnce(new TypeError("Failed to fetch"));
    render(<App />);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Tidak dapat terhubung ke server. Periksa koneksi lalu coba lagi.",
    );
    expect(screen.getByRole("button", { name: "Coba lagi" })).toBeInTheDocument();
  });

  it("shows API validation details without offering retry", async () => {
    globalThis.fetch = vi
      .fn()
      .mockResolvedValueOnce(response(metadata))
      .mockResolvedValueOnce(response({ detail: "Parameter filter tidak valid." }, false, 400));
    render(<App />);

    expect(await screen.findByRole("alert")).toHaveTextContent("Parameter filter tidak valid.");
    expect(screen.queryByRole("button", { name: "Coba lagi" })).not.toBeInTheDocument();
  });

  it("shows the 500-series server error in Indonesian", async () => {
    globalThis.fetch = vi
      .fn()
      .mockResolvedValueOnce(response(metadata))
      .mockResolvedValueOnce(response({}, false, 500));
    render(<App />);

    expect(await screen.findByRole("alert")).toHaveTextContent("Terjadi gangguan di server.");
  });

  it("announces refetch activity while keeping existing data visible", async () => {
    let resolveFilteredRequest;
    globalThis.fetch = vi.fn((url) => {
      if (String(url).includes("/api/metadata")) return Promise.resolve(response(metadata));
      if (String(url).includes("start_date=2025-02-01")) {
        return new Promise((resolve) => {
          resolveFilteredRequest = resolve;
        });
      }
      return Promise.resolve(response(dashboard));
    });
    render(<App />);
    await screen.findByText("1.062");
    fireEvent.click(screen.getByRole("button", { name: /Filter analisis/ }));
    fireEvent.change(screen.getByLabelText("Tanggal Mulai"), {
      target: { value: "2025-02-01" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Terapkan Filter" }));

    expect(screen.getByRole("status")).toHaveTextContent("Memuat data dashboard.");
    expect(screen.getByText("1.062")).toBeInTheDocument();
    resolveFilteredRequest(response(dashboard));
    await waitFor(() => expect(screen.getByRole("status")).toBeEmptyDOMElement());
  });

  it("announces charts with a name and exposes their tabular alternatives", async () => {
    render(<App />);

    expect(await screen.findByRole("img", { name: /Tren Pembayaran dan Jumlah Pesanan Bulanan/ }))
      .toBeInTheDocument();
    expect(screen.getByText("Lihat data tabel: Tren Pembayaran dan Jumlah Pesanan Bulanan"))
      .toBeInTheDocument();
  });

  it("explains the preview row limit and the data available for download", async () => {
    render(<App />);
    await screen.findByText("1.062");
    fireEvent.click(screen.getByRole("button", { name: /Rincian pesanan/ }));

    expect(screen.getByText("Menampilkan 200 pesanan terbaru dari 201. Unduh Excel untuk data lengkap."))
      .toBeInTheDocument();
    expect(screen.getByText("2.623")).toBeInTheDocument();
    expect(screen.getByText("282")).toBeInTheDocument();
  });

  it("does not show a preview-limit note when the full filtered result is visible", async () => {
    const shortDashboard = {
      ...dashboard,
      filtered_count: 2,
      preview: dashboard.preview.slice(0, 2),
    };
    globalThis.fetch = vi.fn(async (url) =>
      String(url).includes("/api/metadata") ? response(metadata) : response(shortDashboard),
    );
    render(<App />);
    await screen.findByText("1.062");
    fireEvent.click(screen.getByRole("button", { name: /Rincian pesanan/ }));

    expect(screen.queryByText(/Menampilkan \d+ pesanan terbaru dari/)).not.toBeInTheDocument();
  });

  it("falls back to monthly trend gaps when the API omits missing_months", async () => {
    const responseWithoutMissingMonths = { ...dashboard };
    delete responseWithoutMissingMonths.missing_months;
    globalThis.fetch = vi.fn(async (url) =>
      String(url).includes("/api/metadata")
        ? response(metadata)
        : response(responseWithoutMissingMonths),
    );
    render(<App />);

    expect(await screen.findByText(/Tidak ada pesanan pada: Jul 2025/)).toBeInTheDocument();
  });

  it("hides the gap annotation when no month is missing", async () => {
    const completeDashboard = {
      ...dashboard,
      missing_months: [],
      monthly_trend: [{ bulan: "2025-01", pembayaran: 20, pesanan: 1 }],
    };
    globalThis.fetch = vi.fn(async (url) =>
      String(url).includes("/api/metadata") ? response(metadata) : response(completeDashboard),
    );
    render(<App />);
    await screen.findByText("1.062");

    expect(screen.queryByText(/Tidak ada pesanan pada:/)).not.toBeInTheDocument();
  });
});

describe("chart formatters", () => {
  it.each([
    [0, "0"],
    [145_000, "145 rb"],
    [1_500_000, "1,5 jt"],
    [959_708_012, "959,7 jt"],
    [2_500_000_000, "2,5 M"],
  ])("formats axis value %s without losing scale", (value, expected) => {
    expect(formatAxisIdr(value)).toBe(expected);
  });

  it("formats month labels using Indonesian locale", () => {
    expect(formatMonthId("2025-07")).toBe("Jul 2025");
    expect(formatMonthId("invalid")).toBe("invalid");
  });
});
