import { expect, test } from "@playwright/test";
import { authFile } from "../../../config/playwright.config.js";
import { ADMIN } from "../util.js";

test("first visit creates the admin account and signs in", async ({ page }) => {
    await page.goto("/");
    await expect(page).toHaveURL(/\/setup$/);

    await page.getByLabel("Username").fill(ADMIN.username);
    await page.getByLabel("Password", { exact: true }).fill(ADMIN.password);
    await page.getByLabel("Repeat Password").fill(ADMIN.password);
    await page.getByRole("button", { name: "Create" }).click();

    await expect(page).toHaveURL(/\/dashboard/);
    await page.context().storageState({ path: authFile });
});
