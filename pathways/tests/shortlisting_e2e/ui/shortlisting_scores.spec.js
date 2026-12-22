// Shortlisting scores end-to-end: each committee member scores a candidate on the
// application page, a member records the panel decision, and the shortlisting sheet
// shows every member's scores with their average.
//
// Run (bench running, developer-mode site on SS_BASE_URL, default http://127.0.0.1:8001):
//   cd apps/pathways/pathways/tests/shortlisting_e2e/ui && npx playwright test
// The spec seeds its own data (setup_e2e.run) and removes it afterwards (setup_e2e.cleanup).
// SS_SITE (default slcm.local) and SS_BENCH (default the bench folder) say where to run bench.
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

async function signIn(page, who, baseURL) {
	await page.context().addCookies([{ name: "sid", value: DATA.sids[who], url: baseURL }]);
}

/** Uncaught exceptions and server errors; the tests end by expecting none. */
function watch(page) {
	const problems = [];
	page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
	page.on("response", (r) => r.status() >= 500 && problems.push(`HTTP ${r.status()} ${r.url()}`));
	return problems;
}

async function enterScores(page, scores) {
	for (const [i, value] of scores.entries()) await page.locator(`#shortlisting-score-${i}`).fill(String(value));
}

test.describe.serial("Shortlisting scores by member", () => {
	test.beforeAll(() => {
		const line = bench("run").trim().split("\n").reverse().find((l) => l.startsWith("{"));
		DATA = JSON.parse(line);
	});
	test.afterAll(() => bench("cleanup"));

	test("a member saves their own score; the status does not change", async ({ page, baseURL }) => {
		const problems = watch(page);
		await signIn(page, "asha", baseURL);
		await page.goto(`/pathways/applications/${DATA.applications[0]}`);
		await expect(page.getByText("No panel decision yet")).toHaveCount(0); // a new candidate opens straight on the inputs
		await enterScores(page, [3, 2, 4]);
		await page.getByRole("button", { name: "Save my score" }).click();
		await expect(page.getByText("Your score is saved.").first()).toBeVisible();

		await expect(page.getByText("No panel decision yet")).toBeVisible();
		await expect(page.getByText("1 of 2 members scored")).toBeVisible();
		await expect(page.getByTitle("Average of the members' scores")).toHaveText("9 / 12 avg");
		await expect(page.getByText("Not scored yet")).toBeVisible(); // Bala
		// Shortlisters never see where the application stands.
		await expect(page.getByText("Under Review")).toHaveCount(0);
		expect(problems).toEqual([]);
	});

	test("another member scores and records the panel decision on the average", async ({ page, baseURL }) => {
		const problems = watch(page);
		await signIn(page, "bala", baseURL);
		await page.goto(`/pathways/applications/${DATA.applications[0]}`);
		await page.getByRole("button", { name: "Score this candidate" }).click();
		await enterScores(page, [2, 3, 3]);
		await page.getByLabel("Remarks").fill("Relevant library experience");
		await page.getByRole("button", { name: "Shortlist", exact: true }).click();
		await expect(page.getByText("is saved with it and counted in the average")).toBeVisible();
		await page.getByRole("button", { name: "Confirm Shortlist" }).click();
		await expect(page.getByText("Score saved.", { exact: true }).first()).toBeVisible();
		await expect(page.getByText(/Application is now/)).toHaveCount(0);

		await expect(page.getByText("Panel decision", { exact: true })).toBeVisible();
		await expect(page.getByText("2 of 2 members scored")).toBeVisible();
		await expect(page.getByTitle("Average of the members' scores")).toHaveText("8.5 / 12 avg");
		expect(problems).toEqual([]);
	});

	test("the sheet shows each member, the average and the decision", async ({ page, baseURL }) => {
		const problems = watch(page);
		// The sheet is on the recruiter's job page; committee members see only the
		// job description and the applications there (committee_job_view.spec.js).
		await signIn(page, "recruiter", baseURL);
		await page.goto(`/pathways/jobs/${DATA.job}`);
		await page.getByRole("button", { name: "View", exact: true }).click();
		const dialog = page.getByRole("dialog");
		await expect(dialog.getByRole("button", { name: /Scores/ }).first()).toBeVisible();

		const row = dialog.locator("tbody tr", { hasText: "E2E Candidate Asha Rao" }).first();
		await expect(row).toContainText("8.5");
		await expect(row).toContainText("2/2");
		await expect(row).toContainText("Shortlisted");
		// Highest average first; the unscored candidate after it.
		await expect(dialog.locator("tbody tr").first()).toContainText("E2E Candidate Asha Rao");

		await row.click();
		const breakdown = dialog.locator("table table");
		await expect(breakdown).toContainText("E2E Asha");
		await expect(breakdown).toContainText("E2E Bala");
		await expect(breakdown.locator("tr", { hasText: "Average" })).toContainText("8.5");
		await expect(dialog.getByText("Remarks: Relevant library experience")).toBeVisible();

		await dialog.getByText("All candidates", { exact: true }).click();
		await page.getByRole("option", { name: "Undecided" }).click();
		await expect(dialog.getByText("1 of 2 candidates")).toBeVisible();
		await expect(dialog.locator("tbody tr", { hasText: "E2E Candidate Vikram Das" })).toBeVisible();

		await dialog.getByRole("button", { name: /Full sheet/ }).click();
		await expect(dialog.getByRole("button", { name: /Member Scores/ })).toBeVisible();
		expect(problems).toEqual([]);
	});
});
