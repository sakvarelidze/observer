import { expect, test } from "@playwright/test";

test("a settings toggle saves as soon as it is flipped", async ({ page }) => {
    await page.goto("/settings/general");
    const toggle = page.getByRole("switch", { name: "allow search engine indexing" });
    const before = await toggle.getAttribute("aria-checked");

    await toggle.click();
    await expect(toggle).not.toHaveAttribute("aria-checked", before);
    await page.waitForLoadState("networkidle");

    await page.reload();
    await expect(toggle).not.toHaveAttribute("aria-checked", before);
    await toggle.click(); // put it back
    await expect(toggle).toHaveAttribute("aria-checked", before);
});
