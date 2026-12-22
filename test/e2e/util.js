export const ADMIN = { username: "admin",
    password: "e2e-admin-password" };

/**
 * Call the REST API as the logged-in admin (token from the page's localStorage).
 * @param {import("@playwright/test").Page} page Page that is logged in
 * @param {string} method HTTP method
 * @param {string} path Path under /api
 * @param {object|undefined} body JSON body, if any
 * @returns {Promise<any>} Parsed JSON response
 */
export async function api(page, method, path, body) {
    return page.evaluate(async ([ m, p, b ]) => {
        const res = await fetch(`/api${p}`, {
            method: m,
            headers: { "Content-Type": "application/json",
                Authorization: `Bearer ${localStorage.token}` },
            body: b === undefined ? undefined : JSON.stringify(b),
        });
        return res.json();
    }, [ method, path, body ]);
}
