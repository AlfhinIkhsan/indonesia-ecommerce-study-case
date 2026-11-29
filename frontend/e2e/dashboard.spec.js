import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

async function expectAccessible(page) {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "best-practice"])
    .analyze();
  expect(results.violations).toEqual([]);
}

test("loads, filters, exposes the complete export, and fits a 360px viewport", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Analisis Pesanan dan Pembayaran E-Commerce" }),
  ).toBeVisible();
  await expect(page.getByText("18.832", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Filter analisis" }).click();
  await page.getByRole("button", { name: "Provinsi: Semua" }).click();
  await page.getByRole("checkbox", { name: "Jawa Barat" }).check();
  await page.keyboard.press("Escape");
  const dashboardResponse = page.waitForResponse((response) =>
    response.url().includes("/api/dashboard?") &&
    new URL(response.url()).searchParams.get("provinces") === "Jawa Barat",
  );
  await page.getByRole("button", { name: "Terapkan Filter" }).click();
  await dashboardResponse;
  await page.getByRole("button", { name: /Rincian pesanan/ }).click();
  await expect(
    page.getByRole("link", { name: "Unduh hasil filter sebagai Excel" }),
  ).toHaveAttribute("href", /\/api\/export\?.*provinces=Jawa\+Barat/);

  expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth))
    .toBe(true);
  await page.screenshot({ path: "test-results/dashboard-mobile.png", fullPage: true });
});

test("retries a failed filtered request without resetting the selected province", async ({ page }) => {
  let firstFilteredRequest = true;
  await page.route("**/api/dashboard**", async (route) => {
    const url = new URL(route.request().url());
    if (url.searchParams.has("provinces") && firstFilteredRequest) {
      firstFilteredRequest = false;
      await route.abort("failed");
      return;
    }
    await route.continue();
  });

  await page.goto("/");
  await expect(page.getByText("18.832", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Filter analisis" }).click();
  await page.getByRole("button", { name: "Provinsi: Semua" }).click();
  await page.getByRole("checkbox", { name: "Jawa Barat" }).check();
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "Terapkan Filter" }).click();
  await expect(page.getByRole("alert")).toHaveText(
    /Tidak dapat terhubung ke server\. Periksa koneksi lalu coba lagi\./,
  );
  await page.getByRole("button", { name: "Coba lagi" }).click();

  await expect(page.getByRole("alert")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Provinsi: Jawa Barat" })).toBeVisible();
});

test("passes axe checks for default, filter, details, empty, and error states", async ({ page }) => {
  let failNextDashboard = false;
  await page.route("**/api/dashboard**", async (route) => {
    if (failNextDashboard) {
      failNextDashboard = false;
      await route.abort("failed");
      return;
    }
    await route.continue();
  });

  await page.goto("/");
  await expect(page.getByText("18.832", { exact: true })).toBeVisible();
  await expectAccessible(page);

  await page.getByRole("button", { name: "Filter analisis" }).click();
  await expectAccessible(page);
  await page.getByRole("button", { name: "Filter analisis" }).click();

  await page.getByRole("button", { name: /Rincian pesanan/ }).click();
  await expectAccessible(page);
  await page.getByRole("button", { name: /Rincian pesanan/ }).click();

  await page.getByRole("button", { name: "Filter analisis" }).click();
  await page.getByLabel("Tanggal Mulai").fill("2010-01-01");
  await page.getByLabel("Tanggal Akhir").fill("2010-01-01");
  await page.getByRole("button", { name: "Terapkan Filter" }).click();
  await expect(page.getByText("Tidak terdapat pesanan pada kriteria yang dipilih").first())
    .toBeVisible();
  await expectAccessible(page);

  failNextDashboard = true;
  await page.reload();
  await expect(page.getByRole("alert")).toHaveText(
    /Tidak dapat terhubung ke server\. Periksa koneksi lalu coba lagi\./,
  );
  await expectAccessible(page);
});
