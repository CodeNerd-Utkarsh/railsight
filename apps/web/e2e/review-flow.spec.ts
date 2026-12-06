import { execFileSync } from "node:child_process";
import path from "node:path";

import { expect, test } from "@playwright/test";

const TOOLS = path.resolve(import.meta.dirname, "../../../tools");

/** Sends one simulated LHB rake through the real ingestion API; only the forced critical. */
function simulate(trainNo: string, seed: number) {
  execFileSync(
    "uv",
    ["run", "railsight-sim", "--rake", "lhb", "--train-no", trainNo, "--seed", String(seed), "--defect-scale", "0.0001"],
    { cwd: TOOLS, stdio: "inherit", env: { ...process.env, UV_SYSTEM_CERTS: "1" } },
  );
}

test("simulated train → critical on the rake → reviewer clears it → severities update", async ({
  page,
}) => {
  const seed = Date.now() % 100_000;
  const trainNo = String(90_000 + (seed % 10_000));
  simulate(trainNo, seed);

  // The new pass is listed; open it.
  await page.goto("/train-passes");
  await page.getByRole("link", { name: trainNo, exact: true }).first().click();
  await expect(page.getByRole("heading", { name: new RegExp(`Train ${trainNo}`) })).toBeVisible();

  // The worker inspects it; the critical is visible at train level (NFR-05).
  await expect(page.getByTestId("train-severity")).toHaveText("Critical");
  await expect(page.getByRole("alert")).toContainText("1 critical vehicle");

  // Open the critical vehicle (the panel defaults to the worst one).
  await page.getByRole("link", { name: /Open images & findings/ }).click();
  await expect(page.getByTestId("vehicle-severity")).toHaveText("Critical");
  await expect(page.locator(".rs-overlay").first()).toBeVisible(); // AI box on the image

  // Review as the SSE: false positive with remarks.
  await page.getByLabel("Acting as user").selectOption({ label: "Ravi Kumar (SSE/C&W)" });
  await page.getByRole("region", { name: "Findings" }).getByRole("button", { name: /Critical/ }).click();
  await page.getByLabel("Remarks").fill("E2E: verified on the train, no defect");
  await page.getByRole("button", { name: "False positive" }).click();

  await expect(page.getByTestId("vehicle-severity")).not.toHaveText("Critical");
  await expect(page.getByRole("list", { name: "Review history" })).toContainText(
    "False positive by Ravi Kumar (4 → 1)",
  );

  // Back on the train, the critical is gone.
  await page.getByRole("navigation", { name: "Breadcrumb" }).getByRole("link", { name: `Train ${trainNo}` }).click();
  await expect(page.getByTestId("train-severity")).not.toHaveText("Critical");
  await expect(page.getByRole("alert")).toHaveCount(0);
});
