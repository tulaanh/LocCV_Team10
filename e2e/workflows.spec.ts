import {expect, test, type Page} from '@playwright/test';
import path from 'node:path';

async function login(page: Page, role: 'candidate' | 'recruiter') {
  await page.route('https://supabase.test/auth/v1/**', async route => {
    const request = route.request();
    if (request.url().includes('/token')) {
      const id = role === 'candidate' ? 'candidate-1' : 'recruiter-1';
      await route.fulfill({json: {access_token: role, refresh_token: `refresh-${role}`, token_type: 'bearer', expires_in: 3600,
        user: {id, aud: 'authenticated', role: 'authenticated', email: `${role}@example.invalid`, app_metadata: {}, user_metadata: {role}, created_at: new Date().toISOString()}}});
    } else await route.fulfill({json: {}});
  });
  await page.goto('/#/login');
  await page.getByLabel('Email', {exact: true}).fill(`${role}@example.invalid`);
  await page.getByLabel('Mật khẩu', {exact: true}).fill('SyntheticPassword123!');
  await page.getByRole('button', {name: 'Đăng nhập', exact: true}).click();
  await expect(page.getByRole('button', {name: 'Đăng xuất'})).toBeVisible();
}

test('candidate enters text CV and retries after an application error on mobile', async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await login(page, 'candidate');
  await page.goto('/#/jobs/frontend-react');
  await page.getByRole('button', {name: 'Ứng tuyển ngay'}).click();
  await page.getByRole('radio', {name: 'Nhập nội dung CV'}).check();
  const text = page.getByRole('textbox', {name: /Nội dung CV/});
  await text.fill('Quá ngắn');
  await page.getByRole('checkbox', {name: /Tôi đồng ý/}).check();
  await page.getByRole('button', {name: 'Nộp hồ sơ ứng tuyển'}).click();
  await expect(page.getByText('Nội dung CV phải có từ 30 đến 30.000 ký tự.')).toBeVisible();
  await text.fill('Ứng viên có kinh nghiệm React, TypeScript và kiểm thử giao diện web.');
  await page.getByRole('checkbox', {name: /Tôi cho phép/}).check();
  let uploads = 0;
  page.on('request', request => { if (request.url().endsWith('/api/cvs/text')) uploads++; });
  let attempts = 0;
  await page.route('**/api/jobs/frontend-react/applications', async route => {
    attempts++;
    if (attempts === 1) await route.fulfill({status: 503, json: {detail: 'Vui lòng thử lại.'}});
    else await route.fulfill({status: 201, json: {id: 'test-application'}});
  });
  await page.getByRole('button', {name: 'Nộp hồ sơ ứng tuyển'}).click();
  await expect(page.getByText('Vui lòng thử lại.')).toBeVisible();
  await expect(text).toBeDisabled();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.getByRole('button', {name: 'Nộp hồ sơ ứng tuyển'}).click();
  await expect(page.getByRole('heading', {name: 'Đã gửi hồ sơ ứng tuyển'})).toBeVisible();
  expect(uploads).toBe(1);
});

test('candidate uploads, applies, sees history and saves a job', async ({page}) => {
  await login(page, 'candidate');
  await page.goto('/#/jobs/frontend-react');
  await expect(page.getByRole('heading', {name: 'Lập trình viên Frontend React', exact: true})).toBeVisible();
  await page.getByRole('button', {name: '♡ Lưu tin'}).click();
  await expect(page.getByRole('button', {name: '♥ Đã lưu tin'})).toBeVisible();
  await page.getByRole('button', {name: 'Ứng tuyển ngay'}).click();
  await page.getByLabel('Chọn CV', {exact: true}).setInputFiles(path.resolve('artifacts/fixtures/candidate.docx'));
  await page.getByRole('textbox', {name: /Thư giới thiệu/}).fill('Tôi có kinh nghiệm React và TypeScript phù hợp.');
  await page.getByRole('checkbox', {name: /Tôi cho phép/}).check();
  await page.getByRole('checkbox', {name: /Tôi đồng ý/}).check();
  await page.getByRole('button', {name: 'Nộp hồ sơ ứng tuyển'}).click();
  await expect(page.getByRole('heading', {name: 'Đã gửi hồ sơ ứng tuyển'})).toBeVisible();
  await page.getByRole('link', {name: 'Theo dõi hồ sơ'}).click();
  await expect(page.getByRole('heading', {name: 'Hồ sơ đã nộp', exact: true})).toBeVisible();
  await expect(page.getByText('candidate.docx', {exact: true})).toBeVisible();
  await expect(page.getByText('Mới nhận', {exact: true})).toBeVisible();
  await page.screenshot({path: 'artifacts/candidate-history.png', fullPage: true});
  await page.getByRole('link', {name: 'Tin đã lưu', exact: true}).click();
  await expect(page.getByRole('heading', {name: 'Lập trình viên Frontend React'})).toBeVisible();
});

test('recruiter creates a job, imports a mixed batch, reviews scores and exports', async ({page}) => {
  await login(page, 'recruiter');
  await page.getByRole('link', {name: 'Quản lý tuyển dụng', exact: true}).first().click();
  await page.getByRole('button', {name: '+ Đăng tin', exact: true}).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('Vị trí tuyển dụng').fill('React engineer E2E');
  await dialog.getByLabel('Mô tả công việc').fill('Build accessible React interfaces and component tests.');
  await dialog.getByLabel('Yêu cầu ứng viên').fill('React TypeScript and frontend testing.');
  await dialog.getByLabel('Kỹ năng (ngăn cách').fill('React, TypeScript');
  await dialog.getByRole('button', {name: 'Lưu tin tuyển dụng'}).click();
  await expect(dialog).not.toBeVisible();
  await page.getByRole('button', {name: /React engineer E2E/}).click();
  await page.getByLabel('Nhập CV từ máy tính').setInputFiles([path.resolve('artifacts/fixtures/imported.docx'), path.resolve('artifacts/fixtures/broken.pdf')]);
  await page.getByRole('checkbox', {name: /Tôi có quyền sử dụng các CV/}).check();
  await page.getByRole('button', {name: 'Tải lên và phân tích', exact: true}).click();
  await expect(page.getByText('Đã nhận 1/2 CV.', {exact: true})).toBeVisible();
  await page.getByLabel('Tên ứng viên', {exact: true}).fill('Ứng viên nhập text');
  await page.getByLabel('Nội dung CV', {exact: false}).fill('Ứng viên có kinh nghiệm React, TypeScript và phát triển giao diện web.');
  await page.getByRole('checkbox', {name: /Tôi có quyền sử dụng CV này/}).check();
  await page.getByRole('button', {name: 'Gửi nội dung CV để phân tích'}).click();
  await expect(page.getByText('Đã lưu CV. Hệ thống sẽ tự gửi nội dung cho AI đánh giá.')).toBeVisible();
  await expect(page.getByRole('row', {name: /Ứng viên nhập text.*85/})).toBeVisible({timeout: 20_000});
  await expect(page.locator('tbody tr').first()).toContainText('85', {timeout: 20_000});
  await page.getByRole('button', {name: 'Xem giải thích'}).first().click();
  await expect(page.getByRole('dialog')).toContainText('Bằng chứng trong CV');
  await page.getByRole('button', {name: 'Đóng cửa sổ'}).click();
  await page.getByRole('combobox', {name: 'Trạng thái imported.docx'}).selectOption('shortlisted');
  await expect(page.getByRole('combobox', {name: 'Trạng thái imported.docx'})).toHaveValue('shortlisted');
  const download = page.waitForEvent('download');
  await page.getByRole('button', {name: 'Xuất CSV'}).click();
  expect((await download).suggestedFilename()).toBe('loccv-results.csv');
  await page.screenshot({path: 'artifacts/recruiter-results.png', fullPage: true});
});

test('mobile search remains usable and login is required for private pages', async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await page.goto('/');
  await page.getByRole('textbox', {name: 'Tìm kiếm việc làm'}).fill('React');
  await page.getByRole('button', {name: 'Tìm kiếm ↗'}).click();
  await expect(page.getByRole('heading', {name: 'Lập trình viên Frontend React'})).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({path: 'artifacts/mobile-search.png', fullPage: true});
  await page.goto('/#/history');
  await expect(page.getByRole('button', {name: 'Đăng nhập', exact: true})).toBeVisible();
});
