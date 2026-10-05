// Captures REAL NEXUS DataOS UI states for the launch video. No mocks, no fixtures.
const { chromium } = require("@playwright/test");
const fs = require("fs");
const path = require("path");

const WEB = "http://localhost:3000";
const API = "http://localhost:8000";
const OUT = path.join(__dirname, "..", "..", "brag-output", "assets", "shots");

async function main() {
  fs.mkdirSync(OUT, { recursive: true });
  // Ensure a pending approval exists for the approvals shot (real governance flow).
  const exp = await fetch(`${API}/ask`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question: "Export all customer PII to CSV." }),
  }).then((r) => r.json());
  console.log("approval run:", exp.run_id, exp.status);
  const ans = await fetch(`${API}/ask`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question: "Why did revenue change in September?" }),
  }).then((r) => r.json());
  console.log("answer run:", ans.run_id, ans.status);

  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  await page.addInitScript(() => {
    localStorage.setItem("nexus_theme", "dark");
    document.documentElement.dataset.theme = "dark";
  });
  const shot = async (name, url, wait) => {
    await page.goto(url, { waitUntil: "networkidle" });
    if (wait) await wait();
    await page.waitForTimeout(600);
    await page.screenshot({ path: path.join(OUT, name), fullPage: false });
    console.log("shot:", name);
  };
  await shot("shot-home.png", `${WEB}/`, null);
  await shot(
    "shot-ask.png", `${WEB}/ask`,
    async () => {
      await page.fill("textarea", "Why did revenue change in September?");
      await page.getByRole("button", { name: "Run" }).click();
      await page.getByText("reliability").first().waitFor({ timeout: 30000 });
    }
  );
  await shot("shot-trace.png", `${WEB}/runs/${ans.run_id}`, async () => {
    await page.getByText("Agent trace").waitFor({ timeout: 15000 });
  });
  await shot("shot-dashboard.png", `${WEB}/dashboard`, async () => {
    await page.getByText("Runs by status").waitFor({ timeout: 15000 });
  });
  await shot("shot-approvals.png", `${WEB}/approvals`, async () => {
    await page.getByText("artifact hash").first().waitFor({ timeout: 15000 });
  });
  await shot("shot-catalog.png", `${WEB}/catalog`, async () => {
    await page.getByText("order_items").first().waitFor({ timeout: 15000 });
  });
  await shot("shot-pipelines.png", `${WEB}/pipelines`, null);
  await shot("shot-about.png", `${WEB}/about`, null);
  await browser.close();
  console.log("done ->", OUT);
}

main().catch((e) => { console.error("FATAL", e); process.exit(1); });
