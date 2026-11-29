export function formatAxisIdr(value) {
  const amount = Number(value);
  if (!Number.isFinite(amount) || amount === 0) return "0";
  const absolute = Math.abs(amount);
  const formatter = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 1 });

  if (absolute >= 1_000_000_000) return `${formatter.format(amount / 1_000_000_000)} M`;
  if (absolute >= 1_000_000) return `${formatter.format(amount / 1_000_000)} jt`;
  if (absolute >= 1_000) return `${formatter.format(amount / 1_000)} rb`;
  return formatter.format(amount);
}

export function formatMonthId(month) {
  const date = new Date(`${month}-01T00:00:00Z`);
  if (Number.isNaN(date.getTime())) return month;
  return new Intl.DateTimeFormat("id-ID", {
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(date);
}
