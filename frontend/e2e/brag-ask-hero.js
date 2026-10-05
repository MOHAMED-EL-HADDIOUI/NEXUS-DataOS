// Re-shoots the Ask hero with the clean scalar question (verifiable answer).
const { chromium } = require("@playwright/test");
const path = require("path");
const WEB = "http://localhost:3000";
const OUT = path.join(__dirname, "..", "..", "brag-output", "assets", "shots");
async function main() {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  await page.addInitScript(() => {
    localStorage.setItem("nexus_theme", "dark");
    document.documentElement.dataset.theme = "dark";
  });
  await page.goto(`${WEB}/ask`, { waitUntil: "networkidle" });
  await page.fill("textarea", "What was revenue in September 2025?");
  await page.getByRole("button", { name: "Run" }).click();
  await page.getByText("reliability").first().waitFor({ timeout: 30000 });
  await page.waitForTimeout(800);
  await page.screenshot({ path: path.join(OUT, "shot-ask.png"), fullPage: false });
  console.log("re-shot ask hero");
  await browser.close();
}
main().catch((e) => { console.error("FATAL", e); process.exit(1); });
