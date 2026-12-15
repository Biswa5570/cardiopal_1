import { expect, test } from "@playwright/test";

test("complete CardioPal patient-to-event-to-report-to-review-to-audit journey", async ({ page, request }) => {
  const consoleErrors: string[] = [];
  page.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push(msg.text());
  });

  // 1-2. Open CardioPal & Navigate to Dashboard
  await page.goto("/dashboard");
  await expect(page.getByText("Clinical Workflow Overview")).toBeVisible();
  await expect(page.getByTestId("simulation-mode-indicator")).toBeVisible();

  // 3. Select a synthetic patient
  await page.goto("/patients");
  await expect(page.getByText("Arthur Pendelton (Synthetic)")).toBeVisible();
  await page.getByRole("link", { name: /Open/i }).first().click();
  await expect(page.getByText("Baseline Telemetry Profile")).toBeVisible();

  // 4-6. Open Live Event Monitor & Generate Synthetic Event
  await page.goto("/events");
  await expect(page.getByText("Live Telemetry Event Monitor")).toBeVisible();
  await page.getByRole("button", { name: /Generate Synthetic Event/i }).click();
  await expect(page.getByText(/SYNTHETIC WAVEFORM DATA/i)).toBeVisible();

  // 7-8. Start AI Workflow & Watch Agent Execution
  await page.getByRole("button", { name: /Start AI Workflow/i }).click();
  await page.waitForURL(/\/agents\?event=EVT-/);
  const currentUrl = new URL(page.url());
  const createdEventId = currentUrl.searchParams.get("event");
  expect(createdEventId).toMatch(/^EVT-/);

  await expect(page.getByText("Multi-Agent LangGraph Workspace")).toBeVisible();
  await expect(page.getByText("LangGraph Orchestrator")).toBeVisible();

  // 9-10. Open Generated Report & Review Validation Findings + verify PDF endpoint
  await page.getByRole("link", { name: /View SBAR Report/i }).click();
  await page.waitForURL(/\/reports\/EVT-/);
  await expect(page.getByText("10. Validation Results")).toBeVisible();
  await expect(page.getByText(/SIMULATION-ONLY/i).first()).toBeVisible();

  const pdfRes = await request.get(`http://127.0.0.1:8000/api/events/${createdEventId}/report/pdf`);
  expect(pdfRes.status()).toBe(200);
  expect(pdfRes.headers()["content-type"]).toContain("application/pdf");

  // 11-12. Open Human Review Hub & Approve with Confirmation
  await page.getByRole("link", { name: /Open in Human Review Hub/i }).click();
  await page.waitForURL(/\/review\?event=EVT-/);
  await page.getByLabel(/I explicitly confirm this review decision/i).check();
  await page.getByRole("button", { name: /Approve Workflow/i }).click();
  await expect(page.getByText(/Decision 'approve' recorded/i)).toBeVisible();

  // 13. Verify Simulated Task Created
  await page.getByRole("button", { name: /View Created Simulated Tasks/i }).click();
  await page.waitForURL(/\/tasks/);
  await expect(page.getByText(`Cardiology Review Request (${createdEventId})`)).toBeVisible();

  // 14. Verify Audit Record Generated
  await page.goto("/audit");
  await expect(page.getByText(/Human Review Approve/i).first()).toBeVisible();

  // Verify remaining pages (Timeline & Settings) & mobile responsiveness
  await page.goto("/timeline");
  await expect(page.getByText("Chronological Patient Timeline")).toBeVisible();

  await page.goto("/settings");
  await expect(page.getByText("System Settings & Integration Status")).toBeVisible();

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/dashboard");
  await expect(page.getByRole("button", { name: /Open navigation/i })).toBeVisible();

  expect(consoleErrors.filter((e) => !e.includes("WebSocket"))).toEqual([]);
});
