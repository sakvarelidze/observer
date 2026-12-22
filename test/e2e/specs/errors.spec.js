import { expect, test } from "@playwright/test";

test("unknown pages offer a way back to the dashboard", async ({ page }) => {
    await page.goto("/no-such-page");
    await expect(page.getByText("404")).toBeVisible();
    await page.getByRole("link", { name: /back to dashboard/i }).click();
    await expect(page).toHaveURL(/\/dashboard$/);
});

test("missing monitor and maintenance window show not-found pages", async ({ page }) => {
    await page.goto("/dashboard/999999");
    await expect(page.getByText("Monitor not found")).toBeVisible();

    await page.goto("/maintenance/999999/edit");
    await expect(page.getByText("Maintenance window not found")).toBeVisible();
});
