import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertCircle,
  ChevronDown,
  ChevronUp,
  Database,
  Download,
  Filter,
  RotateCcw,
} from "lucide-react";

const COLORS = ["#43D6CA", "#F28B65", "#A78BFA", "#4FA3D1", "#E4C46A", "#94A3B8"];
const KAGGLE_URL = "https://www.kaggle.com/datasets/zkyfauzi/indonesia-ecommerce-sales";
const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, "");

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
  return `${((Number(value) || 0) * 100).toFixed(2)}%`;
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

function filterStaticOrders(rows, filters) {
  return rows.filter((row) => {
    const date = row["Tanggal Pesanan"];
    if (filters.startDate && date < filters.startDate) return false;
    if (filters.endDate && date > filters.endDate) return false;
    if (filters.provinces.length && !filters.provinces.includes(row.Provinsi)) return false;
    if (
      filters.paymentMethods.length &&
      !filters.paymentMethods.includes(row["Metode Pembayaran"])
    ) return false;
    if (filters.categories.length) {
      const categories = String(row["Kategori Produk"] || "")
        .split(",")
        .map((item) => item.trim());
      if (!filters.categories.some((category) => categories.includes(category))) return false;
    }
    return true;
  });
}

function buildStaticDashboard(rows, quality) {
  if (!rows.length) {
    return {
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
      insights: "Tidak terdapat pesanan pada kriteria yang dipilih.",
      preview: [],
      filtered_count: 0,
      quality,
    };
  }

  const totalOrders = new Set(rows.map((row) => row["ID Pesanan"])).size;
  const paymentTotal = rows.reduce(
    (sum, row) => sum + (Number(row["Total Pembayaran (IDR)"]) || 0),
    0,
  );
  const paidOrders = new Set(
    rows.filter((row) => Number(row["Total Pembayaran (IDR)"]) > 0).map((row) => row["ID Pesanan"]),
  ).size;
  const completedOrders = new Set(
    rows.filter((row) => row["Status Pesanan"] === "Selesai").map((row) => row["ID Pesanan"]),
  ).size;
  const cancelledOrders = new Set(
    rows.filter((row) => row["Status Pesanan"] === "Dibatalkan").map((row) => row["ID Pesanan"]),
  ).size;

  const sumBy = (field) => {
    const result = {};
    rows.forEach((row) => {
      const key = row[field];
      if (key) result[key] = (result[key] || 0) + (Number(row["Total Pembayaran (IDR)"]) || 0);
    });
    return Object.entries(result).sort((a, b) => b[1] - a[1]);
  };

  const monthly = {};
  rows.forEach((row) => {
    const bulan = String(row["Tanggal Pesanan"] || "").slice(0, 7);
    if (!bulan) return;
    if (!monthly[bulan]) monthly[bulan] = { pembayaran: 0, pesanan: new Set() };
    monthly[bulan].pembayaran += Number(row["Total Pembayaran (IDR)"]) || 0;
    monthly[bulan].pesanan.add(row["ID Pesanan"]);
  });

  const categoryOrders = {};
  rows.forEach((row) => {
    String(row["Kategori Produk"] || "")
      .split(",")
      .map((item) => item.trim())
      .filter(Boolean)
      .forEach((category) => {
        if (!categoryOrders[category]) categoryOrders[category] = new Set();
        categoryOrders[category].add(row["ID Pesanan"]);
      });
  });

  const statusOrders = {};
  rows.forEach((row) => {
    const status = row["Status Pesanan"];
    if (!statusOrders[status]) statusOrders[status] = new Set();
    statusOrders[status].add(row["ID Pesanan"]);
  });

  const topCategories = Object.entries(categoryOrders)
    .map(([kategori, ids]) => ({ kategori, pesanan: ids.size }))
    .sort((a, b) => b.pesanan - a.pesanan)
    .slice(0, 10);
  const topProvinces = sumBy("Provinsi")
    .slice(0, 10)
    .map(([provinsi, total]) => ({ provinsi, total }));

  let paymentMethods = sumBy("Metode Pembayaran").map(([metode, total]) => ({ metode, total }));
  if (paymentMethods.length > 6) {
    const others = paymentMethods.slice(5).reduce((sum, item) => sum + item.total, 0);
    paymentMethods = [...paymentMethods.slice(0, 5), { metode: "Lainnya", total: others }];
  }

  const preview = [...rows]
    .sort((a, b) => String(b["Tanggal Pesanan"]).localeCompare(String(a["Tanggal Pesanan"])))
    .slice(0, 200);

  const topProvince = topProvinces[0]?.provinsi || "-";
  const topCategory = topCategories[0]?.kategori || "-";
  const topMethod = [...sumBy("Metode Pembayaran")][0]?.[0] || "-";

  return {
    kpis: {
      payment_total: paymentTotal,
      total_orders: totalOrders,
      completed_orders: completedOrders,
      average_payment: paidOrders ? paymentTotal / paidOrders : 0,
      units_ordered: rows.reduce((sum, row) => sum + (Number(row["Jumlah Item"]) || 0), 0),
      returned_units: rows.reduce((sum, row) => sum + (Number(row["Jumlah Retur"]) || 0), 0),
      cancellation_rate: totalOrders ? cancelledOrders / totalOrders : 0,
    },
    monthly_trend: Object.entries(monthly)
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([bulan, value]) => ({
        bulan,
        pembayaran: value.pembayaran,
        pesanan: value.pesanan.size,
      })),
    top_provinces: topProvinces,
    top_categories: topCategories,
    payment_methods: paymentMethods,
    order_statuses: Object.entries(statusOrders)
      .map(([status, ids]) => ({ status, pesanan: ids.size }))
      .sort((a, b) => b.pesanan - a.pesanan),
    insights:
      `Provinsi dengan total pembayaran terbesar adalah **${topProvince}**. ` +
      `Kategori yang paling sering tercantum adalah **${topCategory}**. ` +
      `Metode pembayaran yang paling banyak digunakan adalah **${topMethod}**. ` +
      `Rasio pesanan berstatus dibatalkan adalah **${formatPct(
        totalOrders ? cancelledOrders / totalOrders : 0,
      )}**.`,
    preview,
    filtered_count: rows.length,
    quality,
  };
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
  const containerRef = useRef(null);

  useEffect(() => {
    const onOutside = (e) => {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onOutside);
    return () => document.removeEventListener("mousedown", onOutside);
  }, []);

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
      <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-zinc-400">
        {label}
      </label>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-2 text-left text-sm text-zinc-100 hover:border-zinc-500"
      >
        <span className="truncate">{summary}</span>
        <ChevronDown className="ml-2 h-4 w-4 shrink-0 text-zinc-400" />
      </button>
      {open && (
        <div className="absolute z-30 mt-1.5 w-full min-w-[220px] rounded-xl border border-zinc-700 bg-zinc-900 p-2 shadow-xl">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Cari..."
            className="mb-2 w-full rounded-md border border-zinc-700 bg-zinc-950 px-2.5 py-1.5 text-xs text-zinc-100 placeholder-zinc-500 focus:border-teal-400 focus:outline-none"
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
          <div className="max-h-48 space-y-0.5 overflow-y-auto pr-1">
            {filteredOptions.length === 0 ? (
              <p className="px-2 py-2 text-xs text-zinc-500">Tidak ada hasil</p>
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

function ChartCard({ title, empty, children }) {
  return (
    <div className="rounded-2xl border border-zinc-800 bg-zinc-900/70 p-4">
      <h2 className="mb-3 text-sm font-semibold text-zinc-200">{title}</h2>
      {empty ? (
        <div className="flex h-72 items-center justify-center text-sm text-zinc-500">
          Tidak terdapat data pada kriteria yang dipilih
        </div>
      ) : (
        <div className="h-72 w-full">{children}</div>
      )}
    </div>
  );
}

export default function App() {
  const [meta, setMeta] = useState(null);
  const activeRequestRef = useRef(null);
  const [orders, setOrders] = useState(null);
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
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [detailsOpen, setDetailsOpen] = useState(false);

  const loadDashboard = useCallback((activeFilters) => {
    setLoading(true);
    setError("");
    if (!orders) {
      setLoading(false);
      setError("Data pesanan masih dimuat.");
      return;
    }
    const filtered = filterStaticOrders(orders, activeFilters);
    setData(buildStaticDashboard(filtered, meta?.quality));
    setLoading(false);
  }, [orders, meta]);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const [metaRes, ordersRes] = await Promise.all([
          fetch(apiUrl("/meta.json")),
          fetch(apiUrl("/orders.json")),
        ]);
        if (!metaRes.ok) throw new Error("Metadata statik tidak tersedia.");
        if (!ordersRes.ok) throw new Error("Dataset statik tidak tersedia.");
        const [metaJson, orderRows] = await Promise.all([
          metaRes.json(),
          ordersRes.json(),
        ]);
        if (!active) return;
        const initial = {
          startDate: metaJson.min_date || "",
          endDate: metaJson.max_date || "",
          provinces: [],
          categories: [],
          paymentMethods: [],
        };
        setMeta(metaJson);
        setOrders(orderRows);
        setFilters(initial);
        setData(buildStaticDashboard(filterStaticOrders(orderRows, initial), metaJson.quality));
        setLoading(false);
      } catch (err) {
        if (active) {
          setError(err.message || "Gagal memuat metadata.");
          setLoading(false);
        }
      }
    })();
    return () => {
      active = false;
    };
  }, [loadDashboard]);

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
        { label: "Total Pembayaran", value: formatIdr(data.kpis.payment_total) },
        { label: "Pesanan Tercatat", value: formatNum(data.kpis.total_orders) },
        { label: "Pesanan Selesai", value: formatNum(data.kpis.completed_orders) },
        { label: "Rata-rata Pembayaran", value: formatIdr(data.kpis.average_payment) },
        { label: "Unit Dipesan", value: formatNum(data.kpis.units_ordered) },
        { label: "Unit Retur", value: formatNum(data.kpis.returned_units) },
        { label: "Rasio Pembatalan", value: formatPct(data.kpis.cancellation_rate) },
      ]
    : [];

  const exportHref = useMemo(() => {
    if (!data?.preview?.length) return "";
    const columns = [
      "ID Pesanan",
      "Tanggal Pesanan",
      "Provinsi",
      "Kota/Kabupaten",
      "Kategori Produk",
      "Status Pesanan",
      "Metode Pembayaran",
      "Jumlah Item",
      "Jumlah Retur",
      "Total Pembayaran (IDR)",
    ];
    const escapeCsv = (value) => `"${String(value ?? "").replaceAll('"', '""')}"`;
    const lines = [
      columns.map(escapeCsv).join(","),
      ...data.preview.map((row) => columns.map((column) => escapeCsv(row[column])).join(",")),
    ];
    return `data:text/csv;charset=utf-8,${encodeURIComponent(lines.join("\n"))}`;
  }, [data]);
  const applyFilters = () => {
    if (filters.startDate && filters.endDate && filters.startDate > filters.endDate) {
      setError("Tanggal mulai tidak boleh lebih besar dari tanggal akhir.");
      return;
    }
    loadDashboard(filters);
  };

  return (
    <div className="mx-auto max-w-[1520px] space-y-5 px-4 py-6 sm:px-6">
      <header className="rounded-2xl border border-zinc-800 bg-gradient-to-br from-teal-950/50 via-zinc-900 to-zinc-950 p-6">
        <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-teal-400">
          Studi Kasus Analitik Bisnis Indonesia
        </p>
        <h1 className="mt-1.5 text-2xl font-bold tracking-tight text-zinc-50 sm:text-3xl">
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
          href={apiUrl("/orders.json")}
          className="inline-flex items-center gap-2 rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-xs font-medium text-zinc-200 hover:border-zinc-500 hover:bg-zinc-800"
        >
          <Download className="h-3.5 w-3.5" />
          Unduh dataset JSON
        </a>
      </div>

      <section className="rounded-2xl border border-zinc-800 bg-zinc-900/60">
        <button
          type="button"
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
          <div className="space-y-4 border-t border-zinc-800 p-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
              <div>
                <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-zinc-400">
                  Tanggal Mulai
                </label>
                <input
                  type="date"
                  value={filters.startDate}
                  min={meta?.min_date}
                  max={meta?.max_date}
                  onChange={(e) => setFilters({ ...filters, startDate: e.target.value })}
                  className="w-full rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-2 text-sm text-zinc-100"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-zinc-400">
                  Tanggal Akhir
                </label>
                <input
                  type="date"
                  value={filters.endDate}
                  min={meta?.min_date}
                  max={meta?.max_date}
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
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={applyFilters}
                disabled={loading}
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
        <div className="flex items-center gap-2 rounded-xl border border-red-800 bg-red-950/40 px-4 py-3 text-sm text-red-200">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {loading && !data ? (
        <div className="rounded-2xl border border-zinc-800 bg-zinc-900/60 p-8 text-center text-sm text-zinc-400">
          Memuat data dashboard...
        </div>
      ) : null}

      {data && (
        <>
          <section className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
            {kpiCards.map((card) => (
              <div
                key={card.label}
                className="rounded-xl border border-zinc-800 border-t-2 border-t-teal-400 bg-zinc-900/80 p-4"
              >
                <span className="block text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
                  {card.label}
                </span>
                <strong className="mt-2 block break-words text-lg font-bold text-zinc-50 sm:text-xl">
                  {card.value}
                </strong>
              </div>
            ))}
          </section>


          <ChartCard
            title="Tren Pembayaran dan Jumlah Pesanan Bulanan"
            empty={data.monthly_trend.length === 0}
          >
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={data.monthly_trend}>
                <CartesianGrid stroke="#27272a" strokeDasharray="3 3" />
                <XAxis dataKey="bulan" stroke="#a1a1aa" fontSize={12} />
                <YAxis
                  yAxisId="left"
                  stroke="#a1a1aa"
                  fontSize={12}
                  tickFormatter={(v) => `${Math.round(v / 1_000_000)}jt`}
                />
                <YAxis yAxisId="right" orientation="right" stroke="#a1a1aa" fontSize={12} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#18181b",
                    borderColor: "#3f3f46",
                    borderRadius: "10px",
                    fontSize: "12px",
                  }}
                  formatter={(value, name) =>
                    name === "Total pembayaran" ? [formatIdr(value), name] : [formatNum(value), name]
                  }
                />
                <Legend wrapperStyle={{ fontSize: "12px" }} />
                <Area
                  yAxisId="left"
                  type="monotone"
                  dataKey="pembayaran"
                  name="Total pembayaran"
                  stroke="#43D6CA"
                  fill="rgba(67, 214, 202, 0.20)"
                  strokeWidth={2}
                />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="pesanan"
                  name="Jumlah pesanan"
                  stroke="#F28B65"
                  strokeWidth={2}
                  dot={{ r: 3 }}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </ChartCard>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <ChartCard
              title="10 Provinsi berdasarkan Total Pembayaran"
              empty={data.top_provinces.length === 0}
            >
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.top_provinces} layout="vertical" margin={{ left: 20 }}>
                  <CartesianGrid stroke="#27272a" strokeDasharray="3 3" />
                  <XAxis
                    type="number"
                    stroke="#a1a1aa"
                    fontSize={11}
                    tickFormatter={(v) => `${Math.round(v / 1_000_000)}jt`}
                  />
                  <YAxis type="category" dataKey="provinsi" width={135} stroke="#d4d4d8" fontSize={11} />
                  <Tooltip
                    contentStyle={{ backgroundColor: "#18181b", borderColor: "#3f3f46", fontSize: "12px" }}
                    formatter={(v) => [formatIdr(v), "Total Pembayaran"]}
                  />
                  <Bar dataKey="total" fill="#43D6CA" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </ChartCard>

            <ChartCard
              title="10 Kategori Produk Teratas"
              empty={data.top_categories.length === 0}
            >
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.top_categories} layout="vertical" margin={{ left: 20 }}>
                  <CartesianGrid stroke="#27272a" strokeDasharray="3 3" />
                  <XAxis type="number" stroke="#a1a1aa" fontSize={11} />
                  <YAxis type="category" dataKey="kategori" width={145} stroke="#d4d4d8" fontSize={11} />
                  <Tooltip
                    contentStyle={{ backgroundColor: "#18181b", borderColor: "#3f3f46", fontSize: "12px" }}
                    formatter={(v) => [formatNum(v), "Jumlah Pesanan"]}
                  />
                  <Bar dataKey="pesanan" fill="#A78BFA" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </ChartCard>
          </div>
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <ChartCard
              title="Komposisi Nilai Pembayaran"
              empty={data.payment_methods.length === 0}
            >
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={data.payment_methods}
                    dataKey="total"
                    nameKey="metode"
                    innerRadius={62}
                    outerRadius={95}
                    paddingAngle={2}
                  >
                    {data.payment_methods.map((entry, idx) => (
                      <Cell key={entry.metode} fill={COLORS[idx % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{ backgroundColor: "#18181b", borderColor: "#3f3f46", fontSize: "12px" }}
                    formatter={(v) => formatIdr(v)}
                  />
                  <Legend wrapperStyle={{ fontSize: "11px" }} />
                </PieChart>
              </ResponsiveContainer>
            </ChartCard>

            <ChartCard
              title="Komposisi Status Pesanan"
              empty={data.order_statuses.length === 0}
            >
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={data.order_statuses}
                    dataKey="pesanan"
                    nameKey="status"
                    innerRadius={62}
                    outerRadius={95}
                    paddingAngle={2}
                  >
                    {data.order_statuses.map((entry, idx) => (
                      <Cell key={entry.status} fill={COLORS[idx % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{ backgroundColor: "#18181b", borderColor: "#3f3f46", fontSize: "12px" }}
                    formatter={(v) => [formatNum(v), "Pesanan"]}
                  />
                  <Legend wrapperStyle={{ fontSize: "11px" }} />
                </PieChart>
              </ResponsiveContainer>
            </ChartCard>
          </div>

          <section className="rounded-xl border border-zinc-800 border-l-4 border-l-teal-400 bg-zinc-900/70 p-4">
            <h2 className="mb-1.5 text-sm font-semibold text-zinc-100">Temuan Deskriptif</h2>
            <p className="text-sm leading-relaxed text-zinc-300">
              <BoldMarkdown text={data.insights} />
            </p>
          </section>

          <section className="rounded-2xl border border-zinc-800 bg-zinc-900/60">
            <button
              type="button"
              onClick={() => setDetailsOpen((v) => !v)}
              className="flex w-full items-center justify-between px-4 py-3 text-sm font-medium text-zinc-200"
            >
              <span className="inline-flex items-center gap-2">
                <Database className="h-4 w-4 text-teal-400" />
                Kualitas data dan rincian pesanan ({formatNum(data.filtered_count)} pesanan)
              </span>
              {detailsOpen ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
            </button>
            {detailsOpen && (
              <div className="space-y-4 border-t border-zinc-800 p-4">
                <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-5">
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
                  <div className="flex justify-end">
                    <a
                      href={exportHref}
                      download="hasil_filter_ecommerce.csv"
                      className="inline-flex items-center gap-2 rounded-lg bg-teal-500 px-3.5 py-2 text-xs font-semibold text-zinc-950 hover:bg-teal-400"
                    >
                      <Download className="h-3.5 w-3.5" />
                      Unduh 200 pesanan sebagai CSV
                    </a>
                  </div>
                )}

                <div className="overflow-x-auto rounded-xl border border-zinc-800">
                  <table className="min-w-full divide-y divide-zinc-800 text-left text-xs">
                    <thead className="bg-zinc-950 text-zinc-400">
                      <tr>
                        <th className="px-3 py-2.5">ID Pesanan</th>
                        <th className="px-3 py-2.5">Tanggal</th>
                        <th className="px-3 py-2.5">Provinsi</th>
                        <th className="px-3 py-2.5">Kategori</th>
                        <th className="px-3 py-2.5">Status</th>
                        <th className="px-3 py-2.5">Pembayaran</th>
                        <th className="px-3 py-2.5 text-right">Item</th>
                        <th className="px-3 py-2.5 text-right">Retur</th>
                        <th className="px-3 py-2.5 text-right">Total (IDR)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-zinc-800/80 bg-zinc-900/40 text-zinc-200">
                      {data.preview.length === 0 ? (
                        <tr>
                          <td colSpan={9} className="px-3 py-6 text-center text-zinc-500">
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
        </>
      )}
    </div>
  );
}


