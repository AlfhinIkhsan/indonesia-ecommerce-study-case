import {
  lazy,
  Suspense,
  useCallback,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
} from "react";
import {
  AlertCircle,
  ChevronDown,
  ChevronUp,
  Database,
  Download,
  Filter,
  RotateCcw,
} from "lucide-react";
import { formatMonthId } from "./chart-formatters";

const KAGGLE_URL = "https://www.kaggle.com/datasets/zkyfauzi/indonesia-ecommerce-sales";
const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, "");
const DashboardCharts = lazy(() => import("./DashboardCharts"));

function apiUrl(path) {
  return `${API_BASE}${path}`;
}

function formatIdr(value) {
  return `Rp ${Math.round(Number(value) || 0).toLocaleString("id-ID")}`;
}

function formatNum(value) {
  return Math.round(Number(value) || 0).toLocaleString("id-ID");
}

function formatPct(value) {
  return `${((Number(value) || 0) * 100).toLocaleString("id-ID", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}%`;
}

function formatApiError(status, detail) {
  if (status === 503) return "Data belum tersedia di server.";
  if (status >= 500) return "Terjadi gangguan di server.";
  if (status === 400 && typeof detail === "string") return detail;
  return "Tidak dapat memuat data dashboard.";
}

function formatRequestError(error) {
  if (error?.name === "TypeError") {
    return "Tidak dapat terhubung ke server. Periksa koneksi lalu coba lagi.";
  }
  return "Terjadi kesalahan saat memuat dashboard.";
}

function buildFilterQuery(filters) {
  const params = new URLSearchParams();
  if (filters.startDate) params.set("start_date", filters.startDate);
  if (filters.endDate) params.set("end_date", filters.endDate);
  filters.provinces.forEach((v) => params.append("provinces", v));
  filters.categories.forEach((v) => params.append("categories", v));
  filters.paymentMethods.forEach((v) => params.append("payment_methods", v));
  return params.toString();
}

function BoldMarkdown({ text }) {
  const parts = String(text || "").split(/(\*\*[^*]+\*\*)/g);
  return (
    <>
      {parts.map((part, idx) =>
        part.startsWith("**") && part.endsWith("**") ? (
          <strong key={idx} className="font-semibold text-zinc-100">
            {part.slice(2, -2)}
          </strong>
        ) : (
          <span key={idx}>{part}</span>
        )
      )}
    </>
  );
}

function MultiSelect({ label, options, selected, onChange }) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const id = useId();
  const containerRef = useRef(null);
  const triggerRef = useRef(null);

  useEffect(() => {
    const onOutside = (e) => {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onOutside);
    return () => document.removeEventListener("mousedown", onOutside);
  }, []);

  useEffect(() => {
    if (!open) return undefined;
    const onKeyDown = (event) => {
      if (event.key === "Escape") {
        setOpen(false);
        triggerRef.current?.focus();
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [open]);

  const filteredOptions = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q ? options.filter((opt) => opt.toLowerCase().includes(q)) : options;
  }, [options, query]);

  const toggle = (item) => {
    if (selected.includes(item)) {
      onChange(selected.filter((x) => x !== item));
    } else {
      onChange([...selected, item]);
    }
  };

  const summary =
    selected.length === 0
      ? "Semua"
      : selected.length === 1
        ? selected[0]
        : `${selected.length} dipilih`;

  return (
    <div ref={containerRef} className="relative">
      <label
        id={`${id}-label`}
        htmlFor={`${id}-trigger`}
        className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-zinc-400"
      >
        {label}:
      </label>
      <button
        id={`${id}-trigger`}
        ref={triggerRef}
        type="button"
        aria-labelledby={`${id}-label ${id}-summary`}
        aria-expanded={open}
        aria-controls={`${id}-options`}
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-2 text-left text-sm text-zinc-100 hover:border-zinc-500"
      >
        <span id={`${id}-summary`} className="truncate">{summary}</span>
        <ChevronDown className="ml-2 h-4 w-4 shrink-0 text-zinc-400" />
      </button>
      {open && (
        <div className="absolute z-30 mt-1.5 w-full min-w-[220px] rounded-xl border border-zinc-700 bg-zinc-900 p-2 shadow-xl">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label={`Cari ${label}`}
            placeholder="Cari..."
            className="mb-2 w-full rounded-md border border-zinc-700 bg-zinc-950 px-2.5 py-1.5 text-xs text-zinc-100 placeholder-zinc-400 focus:border-teal-400 focus:outline-none"
          />
          {selected.length > 0 && (
            <button
              type="button"
              onClick={() => onChange([])}
              className="mb-1.5 w-full rounded-md px-2 py-1 text-left text-xs text-teal-400 hover:bg-zinc-800"
            >
              Kosongkan pilihan ({selected.length})
            </button>
          )}
          <div id={`${id}-options`} className="max-h-48 space-y-0.5 overflow-y-auto pr-1">
            {filteredOptions.length === 0 ? (
              <p className="px-2 py-2 text-xs text-zinc-400">Tidak ada hasil</p>
            ) : (
              filteredOptions.map((opt) => (
                <label
                  key={opt}
                  className="flex cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 text-xs text-zinc-200 hover:bg-zinc-800"
                >
                  <input
                    type="checkbox"
                    checked={selected.includes(opt)}
                    onChange={() => toggle(opt)}
                    className="h-3.5 w-3.5 rounded border-zinc-600 bg-zinc-950 text-teal-400 focus:ring-teal-500"
                  />
                  <span className="truncate">{opt}</span>
                </label>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export default function App() {
  const [meta, setMeta] = useState(null);
  const activeRequestRef = useRef(null);
  const metadataRequestRef = useRef(null);
  const [filters, setFilters] = useState({
    startDate: "",
    endDate: "",
    provinces: [],
    categories: [],
    paymentMethods: [],
  });
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [retryAction, setRetryAction] = useState(null);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [detailsOpen, setDetailsOpen] = useState(false);
  const [appliedQuery, setAppliedQuery] = useState("");
  const invalidDateRange =
    Boolean(filters.startDate && filters.endDate && filters.startDate > filters.endDate);

  const loadDashboard = useCallback(async (activeFilters) => {
    activeRequestRef.current?.abort();
    const controller = new AbortController();
    activeRequestRef.current = controller;
    setRetryAction({ type: "dashboard", filters: activeFilters });
    setLoading(true);
    setError("");
    try {
      const qs = buildFilterQuery(activeFilters);
      const res = await fetch(apiUrl(`/api/dashboard${qs ? `?${qs}` : ""}`), {
        signal: controller.signal,
      });
      if (!res.ok) {
        let body = {};
        try {
          body = await res.json();
        } catch {
          body = {};
        }
        const failure = new Error(formatApiError(res.status, body.detail));
        failure.status = res.status;
        failure.retryable = res.status >= 500;
        throw failure;
      }
      const body = await res.json();
      if (!controller.signal.aborted) {
        setData(body);
        setAppliedQuery(qs);
        setRetryAction(null);
      }
    } catch (err) {
      if (err.name !== "AbortError") {
        if (err.retryable === false) setRetryAction(null);
        setError(err.status ? err.message : formatRequestError(err));
      }
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  }, []);

  const loadInitialData = useCallback(async () => {
    metadataRequestRef.current?.abort();
    const controller = new AbortController();
    metadataRequestRef.current = controller;
    try {
      const res = await fetch(apiUrl("/api/metadata"), { signal: controller.signal });
      if (!res.ok) {
        let body = {};
        try {
          body = await res.json();
        } catch {
          body = {};
        }
        const failure = new Error(formatApiError(res.status, body.detail));
        failure.status = res.status;
        failure.retryable = res.status >= 500;
        throw failure;
      }
      const metaJson = await res.json();
      if (controller.signal.aborted) return;
      const initial = {
        startDate: metaJson.min_date || "",
        endDate: metaJson.max_date || "",
        provinces: [],
        categories: [],
        paymentMethods: [],
      };
      setMeta(metaJson);
      setFilters(initial);
      await loadDashboard(initial);
    } catch (err) {
      if (err.name !== "AbortError") {
        setRetryAction(err.retryable === false ? null : { type: "metadata" });
        setError(err.status ? err.message : formatRequestError(err));
        setLoading(false);
      }
    }
  }, [loadDashboard]);

  useEffect(() => {
    let shouldLoad = true;
    Promise.resolve().then(() => {
      if (shouldLoad) loadInitialData();
    });
    return () => {
      shouldLoad = false;
      metadataRequestRef.current?.abort();
      activeRequestRef.current?.abort();
    };
  }, [loadInitialData]);

  const handleReset = () => {
    if (!meta) return;
    const reset = {
      startDate: meta.min_date || "",
      endDate: meta.max_date || "",
      provinces: [],
      categories: [],
      paymentMethods: [],
    };
    setFilters(reset);
    loadDashboard(reset);
  };

  const kpiCards = data
    ? [
        {
          label: "Total Pembayaran",
          value: formatIdr(data.kpis.payment_total),
          definition: "Jumlah seluruh pembayaran pada pesanan yang sesuai filter.",
        },
        {
          label: "Pesanan Tercatat",
          value: formatNum(data.kpis.total_orders),
          definition: "Jumlah ID pesanan unik yang sesuai filter.",
        },
        {
          label: "Pesanan Selesai",
          value: formatNum(data.kpis.completed_orders),
          definition: "Pesanan dengan status Selesai.",
        },
        {
          label: "Rata-rata Pembayaran",
          value: formatIdr(data.kpis.average_payment),
          definition: `Total pembayaran dibagi ${formatNum(data.kpis.paid_orders)} pesanan dengan pembayaran di atas Rp 0.`,
        },
        {
          label: "Pesanan dengan Pembayaran",
          value: formatNum(data.kpis.paid_orders),
          definition: "Jumlah pesanan dengan total pembayaran lebih dari Rp 0.",
        },
        {
          label: "Unit Dipesan",
          value: formatNum(data.kpis.units_ordered),
          definition: "Jumlah kolom Jumlah Item; nilai kosong tidak dijumlahkan.",
        },
        {
          label: "Unit Retur",
          value: formatNum(data.kpis.returned_units),
          definition: "Jumlah unit retur yang tercatat pada pesanan terpilih.",
        },
        {
          label: "Rasio Pembatalan",
          value: formatPct(data.kpis.cancellation_rate),
          definition: "Pesanan berstatus Dibatalkan dibagi seluruh pesanan terpilih.",
        },
      ]
    : [];

  const exportHref = apiUrl(`/api/export${appliedQuery ? `?${appliedQuery}` : ""}`);
  const applyFilters = () => {
    if (invalidDateRange) return;
    loadDashboard(filters);
  };

  return (
    <>
      <a
        href="#main-content"
        className="sr-only z-50 rounded bg-teal-400 px-4 py-2 font-semibold text-zinc-950 focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
      >
        Lewati ke konten
      </a>
      <div role="status" aria-live="polite" aria-atomic="true" className="sr-only">
        {loading ? "Memuat data dashboard." : ""}
      </div>
      {loading && data && (
        <div className="fixed inset-x-0 top-0 z-50 h-1 bg-teal-950" aria-hidden="true">
          <div className="h-full w-1/3 animate-pulse bg-teal-400" />
        </div>
      )}
      <main
        id="main-content"
        aria-busy={loading}
        className="mx-auto max-w-[1520px] space-y-5 px-4 py-6 sm:px-6"
      >
      <header aria-labelledby="page-title" className="rounded-2xl border border-zinc-800 bg-gradient-to-br from-teal-950/50 via-zinc-900 to-zinc-950 p-6">
        <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-teal-400">
          Studi Kasus Analitik Bisnis Indonesia
        </p>
        <h1 id="page-title" className="mt-1.5 text-2xl font-bold tracking-tight text-zinc-50 sm:text-3xl">
          Analisis Pesanan dan Pembayaran E-Commerce
        </h1>
        <p className="mt-1.5 max-w-3xl text-sm text-zinc-400">
          Evaluasi tren pembayaran, status pesanan, retur, provinsi, dan metode pembayaran
          berdasarkan dataset latihan sintetis berlisensi publik.
        </p>
      </header>

      <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-zinc-400">
        <p>
          Sumber:{" "}
          <a
            href={KAGGLE_URL}
            target="_blank"
            rel="noreferrer"
            className="text-teal-400 underline hover:text-teal-300"
          >
            Kaggle — Indonesia E-Commerce Sales
          </a>{" "}
          · CC0 · Rupiah · data sintetis untuk pembelajaran, bukan transaksi bisnis nyata.
        </p>
        <a
          href={apiUrl("/api/download-source")}
          className="inline-flex items-center gap-2 rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-xs font-medium text-zinc-200 hover:border-zinc-500 hover:bg-zinc-800"
        >
          <Download className="h-3.5 w-3.5" />
          Unduh dataset Excel
        </a>
      </div>

      <section aria-labelledby="filters-heading" className="rounded-2xl border border-zinc-800 bg-zinc-900/60">
        <button
          id="filters-heading"
          type="button"
          aria-expanded={filtersOpen}
          aria-controls="filters-panel"
          onClick={() => setFiltersOpen((v) => !v)}
          className="flex w-full items-center justify-between px-4 py-3 text-sm font-medium text-zinc-200"
        >
          <span className="inline-flex items-center gap-2">
            <Filter className="h-4 w-4 text-teal-400" />
            Filter analisis
          </span>
          {filtersOpen ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
        </button>
        {filtersOpen && (
          <div id="filters-panel" className="space-y-4 border-t border-zinc-800 p-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
              <div>
                <label
                  htmlFor="filter-start-date"
                  className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-zinc-400"
                >
                  Tanggal Mulai
                </label>
                <input
                  id="filter-start-date"
                  type="date"
                  value={filters.startDate}
                  min={meta?.min_date}
                  max={meta?.max_date}
                  aria-invalid={invalidDateRange}
                  aria-describedby={invalidDateRange ? "date-range-error" : undefined}
                  onChange={(e) => setFilters({ ...filters, startDate: e.target.value })}
                  className="w-full rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-2 text-sm text-zinc-100"
                />
              </div>
              <div>
                <label
                  htmlFor="filter-end-date"
                  className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-zinc-400"
                >
                  Tanggal Akhir
                </label>
                <input
                  id="filter-end-date"
                  type="date"
                  value={filters.endDate}
                  min={meta?.min_date}
                  max={meta?.max_date}
                  aria-invalid={invalidDateRange}
                  aria-describedby={invalidDateRange ? "date-range-error" : undefined}
                  onChange={(e) => setFilters({ ...filters, endDate: e.target.value })}
                  className="w-full rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-2 text-sm text-zinc-100"
                />
              </div>
              <MultiSelect
                label="Provinsi"
                options={meta?.provinces || []}
                selected={filters.provinces}
                onChange={(provinces) => setFilters({ ...filters, provinces })}
              />
              <MultiSelect
                label="Kategori Produk"
                options={meta?.categories || []}
                selected={filters.categories}
                onChange={(categories) => setFilters({ ...filters, categories })}
              />
              <MultiSelect
                label="Metode Pembayaran"
                options={meta?.payment_methods || []}
                selected={filters.paymentMethods}
                onChange={(paymentMethods) => setFilters({ ...filters, paymentMethods })}
              />
            </div>
            {invalidDateRange && (
              <p id="date-range-error" role="alert" className="text-sm text-red-200">
                Tanggal mulai tidak boleh lebih besar dari tanggal akhir.
              </p>
            )}
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={applyFilters}
                disabled={loading || invalidDateRange}
                className="rounded-lg bg-teal-500 px-4 py-2 text-sm font-semibold text-zinc-950 hover:bg-teal-400 disabled:opacity-60"
              >
                Terapkan Filter
              </button>
              <button
                type="button"
                onClick={handleReset}
                disabled={loading}
                className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-4 py-2 text-sm text-zinc-200 hover:bg-zinc-800"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Atur Ulang Filter
              </button>
            </div>
          </div>
        )}
      </section>

      {error && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-xl border border-red-800 bg-red-950/40 px-4 py-3 text-sm text-red-200"
        >
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
          {retryAction && (
            <button
              type="button"
              onClick={() => {
                setLoading(true);
                setError("");
                if (retryAction.type === "metadata") {
                  loadInitialData();
                } else {
                  loadDashboard(retryAction.filters);
                }
              }}
              className="ml-auto shrink-0 rounded-md border border-red-700 px-3 py-1.5 font-semibold hover:bg-red-900/60"
            >
              Coba lagi
            </button>
          )}
        </div>
      )}

      {loading && !data ? (
        <div
          aria-hidden="true"
          className="grid animate-pulse grid-cols-1 gap-4 min-[400px]:grid-cols-2 lg:grid-cols-4"
        >
          {Array.from({ length: 8 }, (_, index) => (
            <div key={index} className="h-24 rounded-xl border border-zinc-800 bg-zinc-900" />
          ))}
          <div className="col-span-full h-72 rounded-2xl border border-zinc-800 bg-zinc-900" />
        </div>
      ) : null}

      {data && (
        <div className={`space-y-5 ${loading ? "opacity-60" : ""}`}>
          <section
            aria-labelledby="kpi-heading"
            className="grid grid-cols-1 gap-3 min-[400px]:grid-cols-2 md:grid-cols-3 lg:grid-cols-4"
          >
            <h2 id="kpi-heading" className="sr-only">Indikator utama</h2>
            {kpiCards.map((card) => (
              <div
                key={card.label}
                className="rounded-xl border border-zinc-800 border-t-2 border-t-teal-400 bg-zinc-900/80 p-4"
              >
                <span className="block text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
                  {card.label}
                </span>
                <strong className="mt-2 block whitespace-nowrap text-base font-bold tabular-nums text-zinc-50">
                  {card.value}
                </strong>
                <p className="mt-1 text-xs leading-relaxed text-zinc-400">{card.definition}</p>
              </div>
            ))}
          </section>

          <section aria-labelledby="charts-heading">
            <h2 id="charts-heading" className="sr-only">Visualisasi data</h2>
            {(data.missing_months || data.monthly_trend
              .filter((month) => month.pembayaran === null)
              .map((month) => month.bulan)).length > 0 && (
              <p className="mb-3 rounded-lg border border-amber-900/60 bg-amber-950/30 px-3 py-2 text-sm text-zinc-300">
                Tidak ada pesanan pada:{" "}
                {(data.missing_months || data.monthly_trend
                  .filter((month) => month.pembayaran === null)
                  .map((month) => month.bulan))
                  .map(formatMonthId)
                  .join(", ")}. Bulan-bulan tersebut memang kosong pada dataset sumber.
              </p>
            )}
            <Suspense
              fallback={
                <div className="h-72 animate-pulse rounded-2xl border border-zinc-800 bg-zinc-900" />
              }
            >
              <DashboardCharts data={data} />
            </Suspense>
          </section>

          <section
            aria-labelledby="insights-heading"
            className="rounded-xl border border-zinc-800 border-l-4 border-l-teal-400 bg-zinc-900/70 p-4"
          >
            <h2 id="insights-heading" className="mb-1.5 text-sm font-semibold text-zinc-100">
              Temuan Deskriptif
            </h2>
            <p className="text-sm leading-relaxed text-zinc-300">
              <BoldMarkdown text={data.insights} />
            </p>
          </section>

          <section
            aria-labelledby="details-heading"
            className="rounded-2xl border border-zinc-800 bg-zinc-900/60"
          >
            <button
              id="details-heading"
              type="button"
              aria-expanded={detailsOpen}
              aria-controls="details-panel"
              onClick={() => setDetailsOpen((v) => !v)}
              className="flex w-full items-center justify-between px-4 py-3 text-sm font-medium text-zinc-200"
            >
              <span className="inline-flex items-center gap-2">
                <Database className="h-4 w-4 text-teal-400" />
                Rincian pesanan ({formatNum(data.filtered_count)} sesuai filter) dan kualitas data
              </span>
              {detailsOpen ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
            </button>
            {detailsOpen && (
              <div id="details-panel" className="space-y-4 border-t border-zinc-800 p-4">
                <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4 lg:grid-cols-7">
                  <div className="rounded-lg border border-zinc-800 bg-zinc-950 p-3">
                    <span className="text-zinc-400">Baris sumber</span>
                    <p className="mt-1 text-base font-semibold text-zinc-100">
                      {formatNum(data.quality.initial_rows)}
                    </p>
                  </div>
                  <div className="rounded-lg border border-zinc-800 bg-zinc-950 p-3">
                    <span className="text-zinc-400">Pesanan valid</span>
                    <p className="mt-1 text-base font-semibold text-zinc-100">
                      {formatNum(data.quality.valid_rows)}
                    </p>
                  </div>
                  <div className="rounded-lg border border-zinc-800 bg-zinc-950 p-3">
                    <span className="text-zinc-400">Nilai kosong sumber</span>
                    <p className="mt-1 text-base font-semibold text-zinc-100">
                      {formatNum(data.quality.missing_values)}
                    </p>
                  </div>
                  <div className="rounded-lg border border-zinc-800 bg-zinc-950 p-3">
                    <span className="text-zinc-400">ID duplikat</span>
                    <p className="mt-1 text-base font-semibold text-zinc-100">
                      {formatNum(data.quality.duplicate_ids)}
                    </p>
                  </div>
                  <div className="rounded-lg border border-zinc-800 bg-zinc-950 p-3">
                    <span className="text-zinc-400">Baris dikeluarkan</span>
                    <p className="mt-1 text-base font-semibold text-zinc-100">
                      {formatNum(data.quality.invalid_rows)}
                    </p>
                  </div>
                  <div className="rounded-lg border border-zinc-800 bg-zinc-950 p-3">
                    <span className="text-zinc-400">Pesanan Rp 0</span>
                    <p className="mt-1 text-base font-semibold text-zinc-100">
                      {formatNum(data.quality.zero_payment_orders)}
                    </p>
                    <p className="mt-1 text-zinc-400">Pada filter saat ini</p>
                  </div>
                  <div className="rounded-lg border border-zinc-800 bg-zinc-950 p-3">
                    <span className="text-zinc-400">Jumlah item kosong</span>
                    <p className="mt-1 text-base font-semibold text-zinc-100">
                      {formatNum(data.quality.missing_item_rows)}
                    </p>
                    <p className="mt-1 text-zinc-400">Tidak masuk hitungan unit</p>
                  </div>
                </div>

                {Object.keys(data.quality.excluded_reasons || {}).length > 0 && (
                  <div className="rounded-lg border border-zinc-800 bg-zinc-950/70 p-3 text-xs text-zinc-300">
                    <span className="font-semibold text-zinc-200">Alasan pengeluaran: </span>
                    {Object.entries(data.quality.excluded_reasons)
                      .map(([reason, count]) => `${reason} (${formatNum(count)})`)
                      .join(" · ")}
                  </div>
                )}

                {data.filtered_count > 0 && (
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    {data.filtered_count > data.preview.length && (
                      <p className="text-sm text-zinc-300">
                        Menampilkan {formatNum(data.preview.length)} pesanan terbaru dari{" "}
                        {formatNum(data.filtered_count)}. Unduh Excel untuk data lengkap.
                      </p>
                    )}
                    <a
                      href={exportHref}
                      aria-label="Unduh hasil filter sebagai Excel"
                      className="inline-flex items-center gap-2 rounded-lg bg-teal-500 px-3.5 py-2 text-xs font-semibold text-zinc-950 hover:bg-teal-400"
                    >
                      <Download className="h-3.5 w-3.5" />
                      Unduh hasil filter sebagai Excel (.xlsx)
                    </a>
                  </div>
                )}

                <div className="overflow-x-auto rounded-xl border border-zinc-800">
                  <table className="min-w-full divide-y divide-zinc-800 text-left text-xs">
                    <caption className="sr-only">
                      Rincian paling banyak {formatNum(data.preview_limit || 200)} pesanan terbaru
                    </caption>
                    <thead className="bg-zinc-950 text-zinc-400">
                      <tr>
                        <th scope="col" className="px-3 py-2.5">ID Pesanan</th>
                        <th scope="col" className="px-3 py-2.5">Tanggal</th>
                        <th scope="col" className="px-3 py-2.5">Provinsi</th>
                        <th scope="col" className="px-3 py-2.5">Kategori</th>
                        <th scope="col" className="px-3 py-2.5">Status</th>
                        <th scope="col" className="px-3 py-2.5">Pembayaran</th>
                        <th scope="col" className="px-3 py-2.5 text-right">Item</th>
                        <th scope="col" className="px-3 py-2.5 text-right">Retur</th>
                        <th scope="col" className="px-3 py-2.5 text-right">Total (IDR)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-zinc-800/80 bg-zinc-900/40 text-zinc-200">
                      {data.preview.length === 0 ? (
                        <tr>
                          <td colSpan={9} className="px-3 py-6 text-center text-zinc-400">
                            Tidak ada pesanan sesuai filter.
                          </td>
                        </tr>
                      ) : (
                        data.preview.map((row) => (
                          <tr key={row["ID Pesanan"]} className="hover:bg-zinc-800/40">
                            <td className="whitespace-nowrap px-3 py-2 font-mono text-[11px]">
                              {row["ID Pesanan"]}
                            </td>
                            <td className="whitespace-nowrap px-3 py-2">{row["Tanggal Pesanan"]}</td>
                            <td className="whitespace-nowrap px-3 py-2">{row["Provinsi"]}</td>
                            <td
                              className="max-w-[220px] truncate px-3 py-2"
                              title={row["Kategori Produk"]}
                            >
                              {row["Kategori Produk"]}
                            </td>
                            <td className="whitespace-nowrap px-3 py-2">{row["Status Pesanan"]}</td>
                            <td className="whitespace-nowrap px-3 py-2">
                              {row["Metode Pembayaran"]}
                            </td>
                            <td className="whitespace-nowrap px-3 py-2 text-right">
                              {row["Jumlah Item"] ?? "-"}
                            </td>
                            <td className="whitespace-nowrap px-3 py-2 text-right">
                              {row["Jumlah Retur"]}
                            </td>
                            <td className="whitespace-nowrap px-3 py-2 text-right font-medium">
                              {formatIdr(row["Total Pembayaran (IDR)"])}
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </section>
        </div>
      )}
      </main>
    </>
  );
}


