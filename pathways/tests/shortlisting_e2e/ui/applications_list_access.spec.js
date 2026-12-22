// Shortlisters never see an application's status: no Status column or filter
// and no Change Status on the Applications page, and no status, timeline or
// interview/offer card on the application. A recruiter keeps all of it.
//
// Run like shortlisting_scores.spec.js:
//   cd apps/pathways/pathways/tests/shortlisting_e2e/ui && npx playwright test applications_list_access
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
const CANDIDATE = "E2E Candidate Asha Rao";

let DATA = {};

function bench(fn) {
	return execFileSync("bench", ["--site", SITE, "execute", `${MODULE}.${fn}`], { cwd: BENCH, encoding: "utf8" });
}

async function openApplications(page, who, baseURL) {
	await page.context().addCookies([{ name: "sid", value: DATA.sids[who], url: baseURL }]);
	await page.goto("/pathways/applications");
	await page.getByPlaceholder("Search applications...").fill(CANDIDATE);
	await expect(page.locator("tbody tr", { hasText: CANDIDATE })).toHaveCount(1);
}

async function statusOptions(page) {
	// Opens the Statuses filter and returns its option labels.
	await page.getByRole("button", { name: "All Statuses" }).click();
	const list = page.getByRole("listbox");
	await expect(list).toBeVisible();
	const labels = (await list.locator("li label span[title]").allTextContents()).map((t) => t.trim());
	await page.keyboard.press("Escape");
	return labels;
}

async function selectRow(page) {
	const row = page.locator("tbody tr", { hasText: CANDIDATE });
	await row.locator('input[type="checkbox"]').check();
	await expect(page.getByRole("button", { name: "Mark Eligibility" })).toBeVisible();
}

test.describe.serial("Applications page by role", () => {
	test.beforeAll(() => {
		const line = bench("run").trim().split("\n").reverse().find((l) => l.startsWith("{"));
		DATA = JSON.parse(line);
	});
	test.afterAll(() => bench("cleanup"));

	test("a shortlister sees no status on the list or the application", async ({ page, baseURL }) => {
		await openApplications(page, "asha", baseURL);
		await expect(page.getByRole("button", { name: "All Statuses" })).toHaveCount(0);
		await expect(page.locator("thead")).not.toContainText("Status");
		await expect(page.getByText("Under Review")).toHaveCount(0); // the seed's status
		await selectRow(page);
		await expect(page.getByRole("button", { name: "Change Status" })).toHaveCount(0);

		await page.locator("tbody tr", { hasText: CANDIDATE }).locator("td").nth(1).click();
		await expect(page).toHaveURL(/\/applications\//);
		await expect(page.getByText("Check eligibility").or(page.getByText("Eligible", { exact: true })).first()).toBeVisible();
		await expect(page.getByText("Under Review")).toHaveCount(0);
		await expect(page.getByText("At a Glance")).toHaveCount(0);
		await expect(page.getByText("Activity", { exact: true })).toHaveCount(0);
	});

	test("a recruiter keeps Change Status and every status", async ({ page, baseURL }) => {
		await openApplications(page, "recruiter", baseURL);
		const options = await statusOptions(page);
		for (const s of ["Submitted", "Interview Scheduled", "Offer Extended", "Joined", "Withdrawn"]) expect(options).toContain(s);
		await selectRow(page);
		await page.getByRole("button", { name: "Change Status" }).click();
		await expect(page.getByRole("dialog").getByText("Change status of 1 application(s)")).toBeVisible();
		await page.keyboard.press("Escape");

		await page.locator("tbody tr", { hasText: CANDIDATE }).locator("td").nth(1).click();
		await expect(page.getByText("At a Glance")).toBeVisible();
		await expect(page.getByText("Under Review").first()).toBeVisible();
	});
});
