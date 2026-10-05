import { test, expect } from "@playwright/test";
test("ask flow", async ({ page }) => {
  await page.goto("http://localhost:3000/ask");
  await page.getByRole("button", { name: "Run" }).click();
  await expect(page.getByText("reliability")).toBeVisible();
});
test("approvals page", async ({ page }) => {
  await page.goto("http://localhost:3000/approvals");
  await expect(page.getByText("Approvals")).toBeVisible();
});
