import { defineConfig, devices } from "@playwright/test";
import path from "path";

const port = 30001;
export const url = `http://localhost:${port}`;
// Run from the repo root (npm run test-e2e).
export const authFile = path.resolve("private/playwright-auth.json");

export default defineConfig({
    testDir: "../test/e2e/specs",
    outputDir: "../private/playwright-test-results",
    fullyParallel: false,
    workers: 1,
    forbidOnly: !!process.env.CI,
    retries: process.env.CI ? 2 : 0,
    reporter: [[ "list" ], [ "html", { outputFolder: "../private/playwright-report",
        open: "never" }]],

    use: {
        baseURL: url,
        locale: "en-US",
        trace: "on-first-retry",
    },

    projects: [
        {
            name: "setup",
            testMatch: /setup\.once\.js/,
            use: { ...devices["Desktop Chrome"] },
        },
        {
            name: "specs",
            testIgnore: /setup\.once\.js/,
            use: { ...devices["Desktop Chrome"],
                storageState: authFile },
            dependencies: [ "setup" ],
        },
    ],

    // A fresh SQLite database per run; the backend serves the built UI itself.
    webServer: {
        command: "rm -f data/playwright-test.db && npm run build && "
            + "cross-env DATABASE_URL=sqlite+aiosqlite:///./data/playwright-test.db JWT_SECRET=playwright-only-secret-playwright "
            + `python3 -m server.server --host 127.0.0.1 --port ${port}`,
        url: `${url}/api/entry-page`,
        reuseExistingServer: false,
        timeout: 120000,
        cwd: "../",
    },
});
