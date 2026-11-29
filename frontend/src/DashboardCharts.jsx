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
import { useId } from "react";

import { formatAxisIdr, formatMonthId } from "./chart-formatters";

const COLORS = ["#43D6CA", "#F28B65", "#A78BFA", "#4FA3D1", "#E4C46A", "#94A3B8"];

function formatIdr(value) {
  return `Rp ${Math.round(Number(value) || 0).toLocaleString("id-ID")}`;
}

function formatNum(value) {
  return Math.round(Number(value) || 0).toLocaleString("id-ID");
}

function formatPct(value) {
  return `${(Number(value) * 100).toLocaleString("id-ID", {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  })}%`;
}

function DataTable({ title, rows, columns }) {
  return (
    <details className="mt-3 rounded-lg border border-zinc-700 bg-zinc-950/60 p-3 text-xs">
      <summary className="cursor-pointer font-medium text-zinc-200">
        Lihat data tabel: {title}
      </summary>
      <div className="mt-3 max-h-64 overflow-auto">
        <table className="min-w-full text-left">
          <caption className="sr-only">Data tabel untuk {title}</caption>
          <thead>
            <tr className="text-zinc-300">
              {columns.map((column) => (
                <th key={column.key} scope="col" className="px-2 py-1.5">
                  {column.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, index) => (
              <tr key={`${title}-${index}`} className="border-t border-zinc-800">
                {columns.map((column) => (
                  <td key={column.key} className="px-2 py-1.5 text-zinc-200">
                    {column.format ? column.format(row[column.key]) : row[column.key]}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

function ChartCard({ title, description, empty, rows, columns, children }) {
  const id = useId();
  return (
    <section
      aria-labelledby={`${id}-title`}
      className="rounded-2xl border border-zinc-800 bg-zinc-900/70 p-4"
    >
      <h2 id={`${id}-title`} className="mb-1 text-sm font-semibold text-zinc-200">
        {title}
      </h2>
      <p id={`${id}-description`} className="mb-3 text-xs text-zinc-400">
        {description}
      </p>
      {empty ? (
        <div className="flex h-72 items-center justify-center text-sm text-zinc-400">
          Tidak terdapat data pada kriteria yang dipilih
        </div>
      ) : (
        <div
          role="img"
          aria-labelledby={`${id}-title ${id}-description`}
          className="h-72 w-full"
        >
          <div aria-hidden="true" className="h-full w-full">
            {children}
          </div>
        </div>
      )}
      {!empty && <DataTable title={title} rows={rows} columns={columns} />}
    </section>
  );
}

function withPercentages(items, valueKey) {
  const total = items.reduce((sum, item) => sum + Number(item[valueKey] || 0), 0);
  return items.map((item) => ({
    ...item,
    percentage: total ? Number(item[valueKey] || 0) / total : 0,
  }));
}

export default function DashboardCharts({ data }) {
  const payments = withPercentages(data.payment_methods, "total");
  const statuses = withPercentages(data.order_statuses, "pesanan");
  const otherMethods = (data.others_breakdown || [])
    .map((item) => `${item.metode} (${formatIdr(item.total)})`)
    .join(", ");

  return (
    <>
      <ChartCard
        title="Tren Pembayaran dan Jumlah Pesanan Bulanan"
        description="Total pembayaran dalam rupiah dan jumlah pesanan unik setiap bulan."
        empty={data.monthly_trend.length === 0}
        rows={data.monthly_trend}
        columns={[
          { key: "bulan", label: "Bulan", format: formatMonthId },
          { key: "pembayaran", label: "Pembayaran", format: (value) => value == null ? "Tidak ada data" : formatIdr(value) },
          { key: "pesanan", label: "Pesanan", format: (value) => value == null ? "Tidak ada data" : formatNum(value) },
        ]}
      >
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart
            data={data.monthly_trend}
            accessibilityLayer={false}
            margin={{ top: 8, right: 24, bottom: 8, left: 16 }}
          >
            <CartesianGrid stroke="#27272a" strokeDasharray="3 3" />
            <XAxis dataKey="bulan" tickFormatter={formatMonthId} stroke="#a1a1aa" fontSize={12} />
            <YAxis
              yAxisId="left"
              stroke="#43D6CA"
              fontSize={12}
              tickFormatter={formatAxisIdr}
              label={{ value: "Pembayaran (IDR)", angle: -90, position: "insideLeft", fill: "#43D6CA" }}
            />
            <YAxis
              yAxisId="right"
              orientation="right"
              stroke="#F28B65"
              fontSize={12}
              allowDecimals={false}
              tickFormatter={formatNum}
              label={{ value: "Jumlah pesanan", angle: 90, position: "insideRight", fill: "#F28B65" }}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: "#18181b",
                borderColor: "#3f3f46",
                borderRadius: "10px",
                fontSize: "12px",
              }}
              labelFormatter={formatMonthId}
              formatter={(value, name) =>
                name === "Total pembayaran"
                  ? [formatIdr(value), name]
                  : [formatNum(value), name]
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
          description="Sepuluh provinsi dengan jumlah pembayaran tertinggi."
          empty={data.top_provinces.length === 0}
          rows={data.top_provinces}
          columns={[
            { key: "provinsi", label: "Provinsi" },
            { key: "total", label: "Pembayaran", format: formatIdr },
          ]}
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={data.top_provinces}
              accessibilityLayer={false}
              layout="vertical"
              margin={{ left: 20 }}
            >
              <CartesianGrid stroke="#27272a" strokeDasharray="3 3" />
              <XAxis
                type="number"
                stroke="#a1a1aa"
                fontSize={11}
                tickFormatter={formatAxisIdr}
              />
              <YAxis type="category" dataKey="provinsi" width={135} stroke="#d4d4d8" fontSize={11} />
              <Tooltip
                contentStyle={{ backgroundColor: "#18181b", borderColor: "#3f3f46", fontSize: "12px" }}
                formatter={(value) => [formatIdr(value), "Total Pembayaran"]}
              />
              <Bar dataKey="total" fill="#43D6CA" radius={[0, 6, 6, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title="10 Kategori Produk Teratas"
          description="Kategori produk yang paling sering tercantum pada pesanan."
          empty={data.top_categories.length === 0}
          rows={data.top_categories}
          columns={[
            { key: "kategori", label: "Kategori" },
            { key: "pesanan", label: "Pesanan", format: formatNum },
          ]}
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={data.top_categories}
              accessibilityLayer={false}
              layout="vertical"
              margin={{ left: 20 }}
            >
              <CartesianGrid stroke="#27272a" strokeDasharray="3 3" />
              <XAxis type="number" stroke="#a1a1aa" fontSize={11} allowDecimals={false} />
              <YAxis type="category" dataKey="kategori" width={145} stroke="#d4d4d8" fontSize={11} />
              <Tooltip
                contentStyle={{ backgroundColor: "#18181b", borderColor: "#3f3f46", fontSize: "12px" }}
                formatter={(value) => [formatNum(value), "Jumlah Pesanan"]}
              />
              <Bar dataKey="pesanan" fill="#A78BFA" radius={[0, 6, 6, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <ChartCard
          title="Komposisi Nilai Pembayaran per Metode"
          description="Bagian total pembayaran dari setiap metode transaksi."
          empty={payments.length === 0}
          rows={payments}
          columns={[
            { key: "metode", label: "Metode" },
            { key: "total", label: "Pembayaran", format: formatIdr },
            { key: "percentage", label: "Persentase", format: formatPct },
          ]}
        >
          <ResponsiveContainer width="100%" height="100%">
            <PieChart accessibilityLayer={false}>
              <Pie
                data={payments}
                dataKey="total"
                nameKey="metode"
                rootTabIndex={-1}
                innerRadius={62}
                outerRadius={95}
                paddingAngle={2}
              >
                {payments.map((entry, idx) => (
                  <Cell key={entry.metode} fill={COLORS[idx % COLORS.length]} />
                ))}
              </Pie>
              <Tooltip
                contentStyle={{ backgroundColor: "#18181b", borderColor: "#3f3f46", fontSize: "12px" }}
                formatter={(value, name, item) => {
                  const breakdown = item.payload.metode === "Lainnya" && otherMethods
                    ? `; terdiri dari ${otherMethods}`
                    : "";
                  return [
                    `${formatIdr(value)} (${formatPct(item.payload.percentage)}${breakdown})`,
                    name,
                  ];
                }}
              />
              <Legend
                wrapperStyle={{ fontSize: "11px" }}
                formatter={(name, entry) =>
                  `${name} (${formatPct(entry.payload?.percentage || 0)})`
                }
              />
            </PieChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title="Komposisi Status Pesanan"
          description="Jumlah pesanan unik berdasarkan status terakhir yang tercatat."
          empty={statuses.length === 0}
          rows={statuses}
          columns={[
            { key: "status", label: "Status" },
            { key: "pesanan", label: "Pesanan", format: formatNum },
            { key: "percentage", label: "Persentase", format: formatPct },
          ]}
        >
          <ResponsiveContainer width="100%" height="100%">
            <PieChart accessibilityLayer={false}>
              <Pie
                data={statuses}
                dataKey="pesanan"
                nameKey="status"
                rootTabIndex={-1}
                innerRadius={62}
                outerRadius={95}
                paddingAngle={2}
              >
                {statuses.map((entry, idx) => (
                  <Cell key={entry.status} fill={COLORS[idx % COLORS.length]} />
                ))}
              </Pie>
              <Tooltip
                contentStyle={{ backgroundColor: "#18181b", borderColor: "#3f3f46", fontSize: "12px" }}
                formatter={(value, name, item) =>
                  [`${formatNum(value)} pesanan (${formatPct(item.payload.percentage)})`, name]
                }
              />
              <Legend
                wrapperStyle={{ fontSize: "11px" }}
                formatter={(name, entry) =>
                  `${name} (${formatPct(entry.payload?.percentage || 0)})`
                }
              />
            </PieChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>
    </>
  );
}
