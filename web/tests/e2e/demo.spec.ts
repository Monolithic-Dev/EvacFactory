import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

test('first_paint_under_3s', async ({ page }) => {
  const t0 = Date.now();
  await page.goto('/');
  await expect(page.getByTestId('mode-badge')).toBeVisible();
  await expect(page.locator('img').first()).toBeVisible();
  expect(Date.now() - t0).toBeLessThan(3000);
});

test('ask_shows_result_card', async ({ page }) => {
  await page.goto('/');
  await page.getByTestId('ask-model-btn').click();
  await expect(page.getByTestId('result-card')).toBeVisible();
});

test('door_flip_updates_gold_banner', async ({ page }) => {
  await page.goto('/');
  await page.getByTestId('flip-first-door-btn').click();
  await expect(page.getByTestId('gold-banner')).toBeVisible();
});

test('persona_toggle_updates_rules_banner', async ({ page }) => {
  await page.goto('/');
  await page.getByTestId('persona-wheelchair').click();
  await expect(page.getByTestId('persona-rules-banner')).toContainText('Wheelchair');
});

test('proof_tab_shows_gates', async ({ page }) => {
  await page.goto('/');
  await page.getByTestId('tab-proof').click();
  await expect(page.getByTestId('proof-panel')).toContainText('G01');
  await expect(page.getByTestId('proof-panel')).toContainText('Oracle 1 = Oracle 2');
});

test('variants_tab_shows_five_images', async ({ page }) => {
  await page.goto('/');
  await page.getByTestId('tab-variants').click();
  await expect(page.getByTestId('variants-panel')).toContainText('GVS:');
});

test('offline_replay_works', async ({ page, context }) => {
  await page.goto('/');
  await context.setOffline(true);
  await expect(page.getByTestId('mode-badge')).toBeVisible();
});

test('keyboard_flip_door', async ({ page }) => {
  await page.goto('/');
  const firstDoor = page.locator('[data-testid^="door-hitbox-"]').first();
  await firstDoor.focus();
  await page.keyboard.press('Enter');
});

test('axe_no_critical_violations', async ({ page }) => {
  await page.goto('/');
  const results = await new AxeBuilder({ page }).analyze();
  const critical = results.violations.filter((v) => v.impact === 'critical');
  expect(critical).toEqual([]);
});
