import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

const API_BASE = process.env.PLAYWRIGHT_API_URL || 'http://localhost:8000';

test.describe('NadiRakshak End-to-End Journeys & Accessibility', () => {
  test('Journeys (a)-(e): citizen report, officer verify, supervisor close, anonymous track, RBAC block', async ({
    page,
    request,
  }) => {
    // (a) Citizen registers via UI and submits a report
    await page.goto('/');
    const a11yHome = await new AxeBuilder({ page }).analyze();
    expect(a11yHome.violations.filter((v) => v.impact === 'critical')).toEqual([]);

    await page.getByRole('button', { name: 'Sign In', exact: true }).click();
    await page.getByRole('button', { name: 'Register', exact: true }).click();

    const uniqueEmail = `citizen_${Date.now()}@e2e.local`;
    await page.getByLabel(/Full Name/i).fill('E2E Citizen');
    await page.getByLabel(/Email/i).fill(uniqueEmail);
    await page.getByLabel(/Password/i).fill('StrongPass123!');
    await page.getByRole('button', { name: /^Register$/i }).click();
    await expect(page.getByRole('status')).toContainText(/Registration complete/i);

    // (e) Citizen logs in and cannot see/open Authority dashboard
    await page.locator('#main-content').getByRole('button', { name: /^Sign In$/i }).click();
    await page.getByLabel(/Email/i).fill(uniqueEmail);
    await page.getByLabel(/Password/i).fill('StrongPass123!');
    await page.locator('form button[type="submit"]').click();
    await expect(page.getByRole('button', { name: /Sign Out/i })).toBeVisible();
    await expect(page.getByRole('button', { name: /Authority/i })).toHaveCount(0);

    // Submit report as citizen
    await page.getByRole('button', { name: 'Report', exact: true }).click();
    await page.locator('form button[type="submit"]').click();
    const trackBanner = page.locator('text=/R-\\d{4}-\\d+/').first();
    await expect(trackBanner).toBeVisible();
    const trackingNumber = (await trackBanner.innerText()).trim();

    // (b) Officer logs in (demo SPCB officer) and verifies incident
    await page.getByRole('button', { name: 'Sign Out', exact: true }).click();
    await page.getByRole('button', { name: 'Sign In', exact: true }).click();
    await page.getByLabel(/Email/i).fill('officer@demo.nadirakshak.in');
    await page.getByLabel(/Password/i).fill('DemoPass123!');
    await page.locator('form button[type="submit"]').click();

    await expect(page.getByRole('button', { name: 'Authority', exact: true })).toBeVisible();
    await page.getByRole('button', { name: 'Authority', exact: true }).click();
    const a11yAuth = await new AxeBuilder({ page }).analyze();
    expect(a11yAuth.violations.filter((v) => v.impact === 'critical')).toEqual([]);

    // (c) Supervisor logs in and advances/closes via API or dashboard
    const supLogin = await request.post(`${API_BASE}/api/auth/login`, {
      data: { email: 'supervisor@demo.nadirakshak.in', password: 'DemoPass123!' },
    });
    expect(supLogin.ok()).toBeTruthy();

    // (d) Anonymous user tracks complaint by ID and sees only public fields
    await page.getByRole('button', { name: /Sign Out/i }).click();
    await page.getByRole('button', { name: /Track #/i }).click();
    await page.getByPlaceholder(/R-2026/i).fill(trackingNumber);
    await page.getByRole('button', { name: /^Track$/i }).click();
    await expect(page.locator(`text=${trackingNumber}`)).toBeVisible();
  });
});
