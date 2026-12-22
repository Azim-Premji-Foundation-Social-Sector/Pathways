// A shortlisting committee member's job page shows the job description and a
// link to the job's applications only: no application form set-up, no
// shortlisting stats, committee editing, sheet or regret emails. A recruiter
// keeps the full page.
//
// Run like shortlisting_scores.spec.js:
//   cd apps/pathways/pathways/tests/shortlisting_e2e/ui && npx playwright test committee_job_view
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
const MODULE = "pathways.tests.shortlisting_e2e.setup_e2e";

let DATA = {};

function bench(fn) {
	return execFileSync("bench", ["--site", SITE, "execute", `${MODULE}.${fn}`], { cwd: BENCH, encoding: "utf8" });
}

async function openJob(page, who, baseURL) {
	await page.context().addCookies([{ name: "sid", value: DATA.sids[who], url: baseURL }]);
	await page.goto(`/pathways/jobs/${encodeURIComponent(DATA.job)}`);
}

function watch(page) {
	const problems = [];
	page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
	page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
	return problems;
}

test.describe.serial("Committee member's job page", () => {
	test.beforeAll(() => {
		const line = bench("run").trim().split("\n").reverse().find((l) => l.startsWith("{"));
		DATA = JSON.parse(line);
	});
	test.afterAll(() => bench("cleanup"));

	test("a shortlister sees the job description and the applications link only", async ({ page, baseURL }) => {
		const problems = watch(page);
		await openJob(page, "asha", baseURL);
		await expect(page.getByTestId("committee-job-view")).toBeVisible();
		await expect(page.getByText("Job Description").first()).toBeVisible();
		for (const hidden of ["Application Form", "Edit committee", "Shortlisting sheet", "Regret emails", "Send regret emails", "Pre-Recruitment Green Sheet"]) {
			await expect(page.getByText(hidden, { exact: true })).toHaveCount(0);
		}
		await page.getByRole("button", { name: "Open applications" }).click();
		await expect(page).toHaveURL(/\/pathways\/applications\?job=/);
		expect(problems).toEqual([]);
	});

	test("a recruiter keeps the full job page", async ({ page, baseURL }) => {
		await openJob(page, "recruiter", baseURL);
		await expect(page.getByTestId("committee-job-view")).toHaveCount(0);
		await expect(page.getByText("Application Form").first()).toBeVisible();
		await expect(page.getByText("Shortlisting", { exact: true }).first()).toBeVisible();
	});
});
