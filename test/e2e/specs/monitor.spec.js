import { expect, test } from "@playwright/test";

test("add an HTTP monitor and open it from the dashboard", async ({ page }) => {
    await page.goto("/add");
    await page.getByRole("button", { name: /http \/ https/ }).click();
    await page.getByLabel("name").fill("Local API");
    // The test server itself, so the first check succeeds without network access.
    await page.getByLabel("url").fill("http://127.0.0.1:30001/api/entry-page");
    await page.getByRole("button", { name: "add monitor" }).click();

    await expect(page).toHaveURL(/\/dashboard\/\d+$/);
    await expect(page.getByRole("heading", { name: "Local API" })).toBeVisible();

    await page.goto("/dashboard");
    await page.getByRole("link", { name: /Local API/ }).click();
    await expect(page).toHaveURL(/\/dashboard\/\d+$/);
});
