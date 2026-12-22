// Candidate login page and the "update approval steps" action, in the browser.
// - Candidate pages send a signed-out visitor to /pathways/portal/login (not
//   the site's /login, which on a shared site is SLCM's 3-tab page and refuses
//   candidates); a candidate signs in there and comes back. Old emailed
//   /login?redirect-to=/pathways/portal/... links land there too.
// - A Green Sheet submitted before a Vice Chancellor step was added to its
//   chain: a Pathways Admin brings the steps still to come up to date.
//
// Run like shortlisting_scores.spec.js:
//   cd apps/pathways/pathways/tests/shortlisting_e2e/ui && npx playwright test portal_login_chain
let pw;
try {
	pw = require("@playwright/test");
} catch {
	pw = require("playwright/test");
}
const { test, expect } = pw;
const { execFileSync } = require("child_process");
const path = require("path");

const SITE = process.env.SS_SITE || "slcm.local";
const BENCH = process.env.SS_BENCH || path.resolve(__dirname, "../../../../../..");
const MODULE = "pathways.tests.shortlisting_e2e.setup_portal_login_e2e";

let DATA = {};

function bench(fn) {
	return execFileSync("bench", ["--site", SITE, "execute", `${MODULE}.${fn}`], { cwd: BENCH, encoding: "utf8" });
}

function watch(page) {
	const problems = [];
	page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
	page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
	return problems;
}

test.describe.serial("Candidate login page and approval steps update", () => {
	test.beforeAll(() => {
		const line = bench("run").trim().split("\n").reverse().find((l) => l.startsWith("{"));
		DATA = JSON.parse(line);
	});
	test.afterAll(() => bench("cleanup"));

	test("candidate pages open the portal's own login, not the site login", async ({ page }) => {
		const problems = watch(page);
		await page.goto("/pathways/portal/applications");
		await expect(page).toHaveURL(/\/pathways\/portal\/login\?next=(%2F|\/)portal(%2F|\/)applications/);
		await expect(page.getByRole("heading", { name: "Candidate login" })).toBeVisible();
		await expect(page.getByText("Faculty & Student")).toHaveCount(0);
		await expect(page.getByText("Parent & Guardian")).toHaveCount(0);

		await page.goto("/pathways/portal/jobs");
		const login = page.getByRole("link", { name: "Log in", exact: true }).first();
		await expect(login).toHaveAttribute("href", /^\/pathways\/portal\/login\?next=/);
		expect(problems).toEqual([]);
	});

	test("an old emailed /login link for the portal opens the candidate login", async ({ page }) => {
		await page.goto("/login?redirect-to=%2Fpathways%2Fportal%2Fapplications");
		await expect(page).toHaveURL(/\/pathways\/portal\/login\?next=(%2F|\/)portal(%2F|\/)applications/);
		await expect(page.getByRole("heading", { name: "Candidate login" })).toBeVisible();
		// Plain /login is still the site's own page.
		await page.goto("/login");
		await expect(page).toHaveURL(/\/login/);
		await expect(page.getByRole("heading", { name: "Candidate login" })).toHaveCount(0);
	});

	test("a wrong password is refused with a plain message", async ({ page }) => {
		await page.goto("/pathways/portal/login");
		await page.getByLabel("Email, mobile number or Candidate ID").fill(DATA.candidate);
		await page.getByLabel("Password", { exact: true }).fill("not-the-password");
		await page.getByRole("button", { name: "Log in" }).click();
		await expect(page.getByRole("alert")).toContainText("Incorrect login or password");
		await expect(page).toHaveURL(/\/pathways\/portal\/login/);
	});

	test("a candidate signs in and lands on the page they asked for", async ({ page }) => {
		const problems = watch(page);
		await page.goto("/pathways/portal/change-password");
		await expect(page).toHaveURL(/\/pathways\/portal\/login\?next=(%2F|\/)portal(%2F|\/)change-password/);
		await page.getByLabel("Email, mobile number or Candidate ID").fill(DATA.candidate);
		await page.getByLabel("Password", { exact: true }).fill(DATA.password);
		await page.getByRole("button", { name: "Log in" }).click();
		await expect(page).toHaveURL(/\/pathways\/portal\/change-password/);
		await expect(page.getByRole("heading", { name: "Change password" })).toBeVisible();
		const cookies = await page.context().cookies();
		expect(cookies.find((c) => c.name === "user_id")?.value).toBe(encodeURIComponent(DATA.candidate));
		expect(problems).toEqual([]);
	});

	test("forgot password (the emailed reset link) asks for the login and answers the same way", async ({ page }) => {
		await page.goto("/pathways/portal/login?forgot=1");
		const dialog = page.getByRole("dialog");
		await expect(dialog.getByText("Reset your password")).toBeVisible();
		await dialog.getByLabel("Email, mobile number or Candidate ID").fill("nobody-here@example.com");
		await dialog.getByRole("button", { name: "Email me a reset link" }).click();
		await expect(dialog.getByText("If a candidate account matches")).toBeVisible();
	});

	test("an administrator adds the new Vice Chancellor step to a sheet under approval", async ({ page, baseURL }) => {
		const problems = watch(page);
		await page.context().addCookies([{ name: "sid", value: DATA.sids.admin, url: baseURL }]);
		await page.goto(`/pathways/jobs/${encodeURIComponent(DATA.job)}`);
		const notice = page.getByTestId("chain-template-update");
		await expect(notice).toContainText("Registrar → Vice Chancellor");
		await notice.getByRole("button", { name: "Update Steps from Approval Chain" }).click();
		await expect(page.getByText("Approval steps updated.").first()).toBeVisible();
		await expect(notice).toHaveCount(0);
		await expect(page.getByText("Vice Chancellor").first()).toBeVisible();
		expect(problems).toEqual([]);
	});
});
