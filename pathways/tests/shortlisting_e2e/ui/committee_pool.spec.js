// Committee & Interviewer Pool and the committee email's JD link, in the browser.
// - Master Setup lists the pool.
// - Editing a committee: current members keep their names (Bala is not in the
//   pool), the picker offers only pool members (Dave, not Carol), and a pool
//   member comes in with their pool role.
// - The email's "here" link opens the JD for a committee member and sends a
//   logged-out visitor to the login page.
//
// Run like shortlisting_scores.spec.js:
//   cd apps/pathways/pathways/tests/shortlisting_e2e/ui && npx playwright test committee_pool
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
const MODULE = "pathways.tests.shortlisting_e2e.setup_pool_e2e";

let DATA = {};

function bench(fn) {
	return execFileSync("bench", ["--site", SITE, "execute", `${MODULE}.${fn}`], { cwd: BENCH, encoding: "utf8" });
}

async function signIn(page, who, baseURL) {
	await page.context().addCookies([{ name: "sid", value: DATA.sids[who], url: baseURL }]);
}

function watch(page) {
	const problems = [];
	page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
	page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
	return problems;
}

const jdUrl = () => `/api/method/pathways.api.job_opening.open_job_description?job_opening=${encodeURIComponent(DATA.job)}`;

test.describe.serial("Committee pool and JD link", () => {
	test.beforeAll(() => {
		const line = bench("run").trim().split("\n").reverse().find((l) => l.startsWith("{"));
		DATA = JSON.parse(line);
	});
	test.afterAll(() => bench("cleanup"));

	test("Master Setup lists the pool", async ({ page, baseURL }) => {
		const problems = watch(page);
		await signIn(page, "recruiter", baseURL);
		await page.goto("/pathways/master-setup");
		await expect(page.getByText("Committee & Interviewer Pool").first()).toBeVisible();
		expect(problems).toEqual([]);
	});

	test("the committee picker offers only pool members; current members stay", async ({ page, baseURL }) => {
		const problems = watch(page);
		await signIn(page, "recruiter", baseURL);
		await page.goto(`/pathways/jobs/${DATA.job}`);
		await page.getByRole("button", { name: "Edit committee" }).click();
		const dialog = page.getByRole("dialog");

		// Bala is not in the pool but stays, shown by name.
		await expect(dialog.getByText("E2E Bala", { exact: true })).toBeVisible();
		await expect(dialog.getByText("E2E Asha", { exact: true })).toBeVisible();

		await dialog.getByLabel("Number of members").fill("3"); // room for one more
		const picker = dialog.getByPlaceholder("Search the committee pool by name or email");
		await picker.click();
		await picker.fill("E2E");
		await expect(dialog.getByRole("option", { name: /E2E Dave/ })).toBeVisible();
		await expect(dialog.getByRole("option", { name: /E2E Carol/ })).toHaveCount(0);

		await dialog.getByRole("option", { name: /E2E Dave/ }).click();
		await expect(dialog.getByLabel("Role of E2E Dave")).toHaveValue("Subject expert");
		await dialog.getByRole("button", { name: "Save changes" }).click();
		await expect(page.getByText(/Committee updated/).first()).toBeVisible();
		expect(problems).toEqual([]);
	});

	test("the email's JD link opens the JD for a committee member", async ({ page, baseURL }) => {
		await signIn(page, "asha", baseURL);
		const response = await page.goto(jdUrl());
		expect(response.status()).toBe(200);
		await expect(page.locator("body")).toContainText(DATA.jd_text);
	});

	test("a logged-out visitor is sent to log in first", async ({ page }) => {
		await page.goto(jdUrl());
		await expect(page).toHaveURL(/\/login/);
		expect(decodeURIComponent(page.url())).toContain("open_job_description");
	});
});
