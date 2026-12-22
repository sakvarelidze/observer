import { expect, test } from "@playwright/test";
import { api } from "../util.js";

test("status page follows the dashboard theme and is honest when empty", async ({ page }) => {
    await page.goto("/dashboard");
    await api(page, "POST", "/status-page", { title: "E2E status",
        slug: "e2e-status" });

    for (const theme of [ "dark", "light" ]) {
        await page.evaluate((t) => {
            localStorage.theme = t;
        }, theme);
        await page.goto("/status/e2e-status");
        await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
    }
    await expect(page.getByText("No monitors yet")).toBeVisible();
});
