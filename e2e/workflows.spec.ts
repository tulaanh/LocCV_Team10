import {expect, test, type Page} from '@playwright/test';
import path from 'node:path';

test('registration rejects concealed and explicit duplicate emails', async ({page}) => {
  let attempts = 0;
  await page.route('https://supabase.test/auth/v1/signup**', async route => {
    expect(route.request().postDataJSON().email).toBe('existing@example.invalid');
    attempts++;
    if (attempts === 1) await route.fulfill({json: {id: 'concealed', identities: [], aud: 'authenticated', created_at: new Date().toISOString()}});
    else await route.fulfill({status: 422, json: {code: 'user_already_exists', msg: 'User already registered'}});
  });
  await page.goto('/#/register');
  await page.getByLabel('Họ và tên').fill('Người dùng thử');
  await page.getByLabel('Email', {exact: true}).fill('Existing@Example.invalid');
  await page.getByLabel('Mật khẩu', {exact: true}).fill('TestPassword123!');
  await page.getByLabel('Xác nhận mật khẩu', {exact: true}).fill('TestPassword123!');
  for (let attempt = 0; attempt < 2; attempt++) {
    await page.getByRole('button', {name: 'Đăng ký', exact: true}).click();
    await expect(page.getByRole('alert')).toContainText('Email này đã được đăng ký');
    await expect(page.getByText(/Đăng ký đã được tiếp nhận/)).toHaveCount(0);
  }
});

test('a new signup awaiting confirmation still succeeds', async ({page}) => {
  await page.route('https://supabase.test/auth/v1/signup**', route => route.fulfill({json: {
    id: 'new-user', email: 'new@example.invalid', identities: [{id: 'email-identity', provider: 'email'}],
    aud: 'authenticated', created_at: new Date().toISOString(),
  }}));
  await page.goto('/#/register');
  await page.getByLabel('Họ và tên').fill('Ứng viên mới');
  await page.getByLabel('Email', {exact: true}).fill('new@example.invalid');
  await page.getByLabel('Mật khẩu', {exact: true}).fill('TestPassword123!');
  await page.getByLabel('Xác nhận mật khẩu', {exact: true}).fill('TestPassword123!');
  await page.getByRole('button', {name: 'Đăng ký', exact: true}).click();
  await expect(page.getByRole('status')).toContainText('Hãy kiểm tra email');
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('skill discovery and comparison work on mobile with three-job limit', async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await page.goto('/');
  await page.getByLabel('Kỹ năng của bạn', {exact: true}).fill('ReactJS, TS');
  const react = page.locator('.discovery-card').filter({has: page.getByRole('heading', {name: 'Lập trình viên Frontend React', exact: true})});
  await expect(react).toContainText('Khớp 2/4 kỹ năng');
  await expect(react).toContainText('Cần bổ sung: CSS, Testing');
  await react.getByRole('checkbox').check();
  await expect(page.getByRole('button', {name: 'So sánh ngay'})).toBeDisabled();
  await page.getByRole('checkbox', {name: 'So sánh Chuyên viên nội dung số', exact: true}).check();
  await page.getByRole('checkbox', {name: 'So sánh Thiết kế đồ họa', exact: true}).check();
  await expect(page.getByRole('checkbox', {name: 'So sánh Kế toán tổng hợp', exact: true})).toBeDisabled();
  await page.getByRole('button', {name: 'So sánh ngay'}).click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toContainText('Khớp 2/4 kỹ năng');
  await expect(dialog).toContainText('15 - 25 triệu');
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({path: 'artifacts/mobile-comparison.png'});
  await page.keyboard.press('Escape');
  await expect(dialog).not.toBeVisible();
  await page.getByRole('button', {name: 'Xóa lựa chọn'}).click();
  await expect(page.getByLabel('Danh sách so sánh')).toHaveCount(0);
  await page.getByRole('button', {name: 'Xóa kỹ năng', exact: true}).click();
  await expect(react.getByText('Khớp 2/4 kỹ năng')).toHaveCount(0);
});

test('comparison selection survives search filters on desktop', async ({page}) => {
  await page.setViewportSize({width: 1440, height: 1000});
  await page.goto('/');
  await expect(page.locator('.discovery-card').first()).toBeVisible();
  await page.screenshot({path: 'artifacts/frontend-desktop.png'});
  await page.getByLabel('Kỹ năng của bạn', {exact: true}).fill('React, TypeScript');
  await page.getByRole('checkbox', {name: 'So sánh Lập trình viên Frontend React', exact: true}).check();
  await page.getByRole('checkbox', {name: 'So sánh Thiết kế đồ họa', exact: true}).check();
  await page.screenshot({path: 'artifacts/career-lab-desktop.png', fullPage: true});
  await page.getByRole('textbox', {name: 'Tìm kiếm việc làm'}).fill('React');
  await page.getByRole('button', {name: 'Tìm kiếm', exact: true}).click();
  await expect(page.locator('.discovery-card')).toHaveCount(1);
  await page.getByRole('button', {name: 'So sánh ngay'}).click();
  await expect(page.getByRole('dialog').getByRole('heading', {name: 'Thiết kế đồ họa'})).toBeVisible();
  await page.screenshot({path: 'artifacts/comparison-desktop.png'});
  await page.getByRole('button', {name: 'Bỏ so sánh Thiết kế đồ họa', exact: true}).click();
  await page.getByRole('button', {name: 'Bỏ so sánh Lập trình viên Frontend React', exact: true}).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(page.getByLabel('Danh sách so sánh')).toHaveCount(0);
});

async function login(page: Page, role: 'candidate' | 'recruiter', keepOnboarding = false) {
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
  await expect(page.getByRole('button', {name: /^Thông báo,/})).toBeVisible();
  if (role === 'candidate' && !keepOnboarding) {
    const onboarding = page.getByRole('region', {name: 'Cá nhân hoá gợi ý việc làm'});
    if (await onboarding.isVisible()) await page.getByRole('button', {name: 'Để sau'}).click();
  }
}

test('login explains when the authentication service cannot be reached', async ({page}) => {
  await page.route('https://supabase.test/auth/v1/token**', route => route.abort('failed'));
  await page.goto('/#/login');
  await page.getByLabel('Email', {exact: true}).fill('candidate@example.invalid');
  await page.getByLabel('Mật khẩu', {exact: true}).fill('SyntheticPassword123!');
  await page.getByRole('button', {name: 'Đăng nhập', exact: true}).click();
  await expect(page.getByRole('alert')).toContainText('Không kết nối được dịch vụ đăng nhập');
});

test('new candidate can complete onboarding and receive personalized jobs', async ({page}) => {
  await login(page, 'candidate', true);
  const onboarding = page.getByRole('region', {name: 'Cá nhân hoá gợi ý việc làm'});
  await expect(onboarding).toBeVisible();
  await expect(onboarding.getByRole('heading', {name: 'Bạn đang ở giai đoạn nào của sự nghiệp?'})).toBeVisible();
  await onboarding.getByText('Người đi làm', {exact: true}).click();
  await onboarding.getByRole('button', {name: /Tiếp tục/}).click();
  await expect(onboarding.getByRole('heading', {name: 'Bạn đang tìm kiếm vị trí công việc nào?'})).toBeVisible();
  await onboarding.getByText('Frontend React', {exact: true}).click();
  await onboarding.getByRole('button', {name: /Tiếp tục/}).click();
  await expect(onboarding.getByRole('heading', {name: 'Đâu là địa điểm làm việc mong muốn của bạn?'})).toBeVisible();
  await onboarding.getByText('Hà Nội', {exact: true}).click();
  await onboarding.getByRole('button', {name: /Tiếp tục/}).click();
  await expect(onboarding.getByRole('heading', {name: 'Đâu là loại hình làm việc phù hợp với bạn?'})).toBeVisible();
  await onboarding.getByText('Làm tại nhà', {exact: true}).click();
  await onboarding.getByRole('button', {name: /Tiếp tục/}).click();
  await expect(onboarding.getByRole('heading', {name: 'Bạn đã có kinh nghiệm ở các vị trí này chưa?'})).toBeVisible();
  await expect(onboarding.getByRole('button', {name: /Tiếp tục/})).toBeDisabled();
  await onboarding.getByLabel(/Tên công việc/).fill('Frontend React');
  await onboarding.getByRole('combobox', {name: /Kinh nghiệm/}).selectOption('2 năm');
  await onboarding.getByRole('button', {name: /Thêm kinh nghiệm/}).click();
  await onboarding.getByLabel(/Tên công việc/).last().fill('Thiết kế giao diện');
  await onboarding.getByRole('button', {name: /Tiếp tục/}).click();
  await expect(onboarding.getByRole('heading', {name: 'Kỹ năng và mức lương mong muốn của bạn?'})).toBeVisible();
  await onboarding.getByRole('textbox', {name: /Kỹ năng của bạn/}).fill('React, TypeScript');
  await onboarding.getByLabel('Tổng số năm kinh nghiệm').fill('2');
  await onboarding.getByRole('button', {name: /Hoàn thành/}).click();
  await expect(onboarding).toHaveCount(0);
  await expect(page.getByRole('heading', {name: 'Việc làm dành cho bạn'})).toBeVisible();
  const result = await page.request.get('/api/me/career-profile', {headers: {Authorization: 'Bearer candidate'}});
  expect(await result.json()).toMatchObject({targetRole: 'Frontend React', skills: ['react', 'typescript'], location: 'Hà Nội', workMode: 'remote', experienceYears: 2, experience: 'Frontend React · 2 năm\nThiết kế giao diện'});
  await page.reload();
  await expect(onboarding).toHaveCount(0);
});

test('mobile menu supports keyboard navigation and restores focus on Escape', async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await page.goto('/');
  const menu = page.getByRole('button', {name: 'Menu', exact: true});
  const navigation = page.getByRole('navigation', {name: 'Điều hướng chính'});
  await expect(navigation).toBeHidden();
  await menu.focus();
  await page.keyboard.press('Enter');
  await expect(menu).toHaveAttribute('aria-expanded', 'true');
  await page.keyboard.press('Tab');
  await expect(navigation.getByRole('link', {name: 'Việc làm', exact: true})).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(menu).toBeFocused();
  await expect(navigation).toBeHidden();
  await menu.press('Enter');
  await navigation.getByRole('link', {name: 'Về AI', exact: true}).click();
  await expect(page).toHaveURL(/#\/ai-guide$/);
  await expect(menu).toHaveAttribute('aria-expanded', 'false');
});

for (const viewport of [{width: 1440, height: 1000}, {width: 390, height: 844}]) {
  test(`recruiter loading reserves space at ${viewport.width}px`, async ({page}) => {
    await page.setViewportSize(viewport);
    await login(page, 'recruiter');
    let releaseStatus!: () => void;
    let releaseInsights!: () => void;
    const statusGate = new Promise<void>(resolve => { releaseStatus = resolve; });
    const insightsGate = new Promise<void>(resolve => { releaseInsights = resolve; });
    await page.route('**/api/me/ai-status', async route => { await statusGate; await route.continue(); });
    await page.route('**/api/jobs/*/insights', async route => { await insightsGate; await route.continue(); });
    await page.goto('/#/recruiter');
    const form = page.locator('.file-picker').filter({has: page.getByLabel('Nhập CV từ máy tính')});
    await expect(form).toBeVisible();
    const layout = page.locator('.recruiter-layout');
    const initialLayout = await layout.boundingBox();
    releaseStatus();
    await expect(page.getByLabel('Trạng thái phân tích AI')).not.toHaveAttribute('aria-busy', 'true');
    const loadedLayout = await layout.boundingBox();
    expect(Math.abs(loadedLayout!.y - initialLayout!.y)).toBeLessThanOrEqual(4);
    const initialForm = await form.boundingBox();
    await expect(page.getByLabel('Tổng quan vị trí tuyển dụng')).toHaveAttribute('aria-busy', 'true');
    releaseInsights();
    await expect(page.getByLabel('Tổng quan vị trí tuyển dụng')).not.toHaveAttribute('aria-busy', 'true');
    const loadedForm = await form.boundingBox();
    expect(Math.abs(loadedForm!.y - initialForm!.y)).toBeLessThanOrEqual(6);
  });
}

test('recruiter loading errors remain visible without hiding the CV form', async ({page}) => {
  await login(page, 'recruiter');
  await page.route('**/api/me/ai-status', route => route.fulfill({status: 500, json: {detail: 'Lỗi hạn mức thử nghiệm'}}));
  await page.route('**/api/jobs/*/insights', route => route.fulfill({status: 500, json: {detail: 'Lỗi tổng quan thử nghiệm'}}));
  await page.route('**/api/jobs/*/analyses?**', route => route.fulfill({status: 500, json: {detail: 'Lỗi phân tích thử nghiệm'}}));
  await page.goto('/#/recruiter');
  await expect(page.getByLabel('Trạng thái phân tích AI').getByRole('alert')).toContainText('Lỗi hạn mức thử nghiệm');
  await expect(page.getByLabel('Tổng quan vị trí tuyển dụng').getByRole('alert')).toContainText('Lỗi tổng quan thử nghiệm');
  await expect(page.getByRole('alert').filter({hasText: 'Lỗi phân tích thử nghiệm'})).toBeVisible();
  await expect(page.locator('.file-picker').filter({has: page.getByLabel('Nhập CV từ máy tính')})).toBeVisible();
});

test('an unusable AI response gives the recruiter a manual review with no recommendation', async ({page}) => {
  await login(page, 'recruiter');
  const updatedAt = new Date().toISOString();
  const criteria = [{id: 'REQ-1', text: 'Có kinh nghiệm React'}];
  const analysis = {id: 'manual-fixture', applicationId: 'application-fixture', cvId: 'cv-fixture',
    candidateName: 'Ứng viên cần xem', status: 'failed', revision: 1, stale: false, recommendation: null,
    screeningSummary: null, result: null, criteria, model: 'fixture', promptVersion: 'fixture', updatedAt,
    error: 'Phản hồi AI không hợp lệ.', manualReview: {message: 'Hãy xem CV gốc và đối chiếu theo yêu cầu tuyển dụng.'}};
  await page.route('**/api/jobs/frontend-react/analyses?**', route => route.fulfill({json: {
    items: [analysis], total: 1, page: 1, pageSize: 20, revision: 1,
    counts: {completed: 0, pending: 0, running: 0, failed: 1}, recommendationCounts: {interview: 0, clarify: 0, hold: 0},
  }}));
  await page.route('**/api/jobs/frontend-react/applications?**', route => route.fulfill({json: {
    total: 1, page: 1, pageSize: 20,
    items: [{id: analysis.applicationId, candidateName: analysis.candidateName, status: 'received', source: 'website',
      aiConsent: true, createdAt: updatedAt, cv: {id: analysis.cvId, filename: 'fixture.pdf'}, analysis}],
  }}));
  await page.route('**/api/analyses/manual-fixture/verification', route => route.fulfill({json: {
    cvText: 'React', snapshot: {title: 'Frontend React', requirements: [criteria[0].text]}, review: null,
  }}));
  await page.goto('/#/recruiter');
  await page.locator('.job-selector').getByRole('button', {name: /Lập trình viên Frontend React/}).click();
  const row = page.getByRole('row', {name: /Ứng viên cần xem.*Cần xem thủ công/});
  await expect(row).toBeVisible();
  await expect(row).not.toContainText(analysis.error);
  await page.getByRole('button', {name: 'Xem phiếu sàng lọc'}).click();
  const dialog = page.getByRole('dialog', {name: 'Phiếu sàng lọc CV'});
  await expect(dialog.getByRole('heading', {name: 'Cần xem thủ công'})).toBeVisible();
  await expect(dialog.getByText(criteria[0].text, {exact: true}).filter({visible: true})).toBeVisible();
  await expect(dialog.getByRole('button', {name: 'Tải CV', exact: true})).toBeVisible();
  await expect(dialog.getByText('ĐỀ XUẤT SÀNG LỌC', {exact: true})).toHaveCount(0);
});

test('switching back to a job shows cached data while refreshing', async ({page}) => {
  await login(page, 'recruiter');
  await page.goto('/#/recruiter');
  const selectJob = (name: string) => page.locator('.job-selector').getByRole('button', {name: new RegExp(name)});
  await selectJob('Lập trình viên Frontend React').click();
  await expect(page.getByText('Chưa có phân tích cho phiên bản yêu cầu hiện tại.')).toBeVisible();
  await expect(page.getByText('Chưa có hồ sơ. Bạn có thể nhập CV hoặc chia sẻ tin tuyển dụng.')).toBeVisible();
  await expect(page.getByLabel('Tổng quan vị trí tuyển dụng')).not.toHaveAttribute('aria-busy', 'true');
  await selectJob('Chuyên viên Marketing tổng hợp').click();
  await expect(page.locator('.selector-item.selected')).toContainText('Chuyên viên Marketing tổng hợp');
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  await page.route('**/api/jobs/frontend-react/**', async route => { await gate; await route.continue(); });
  await selectJob('Lập trình viên Frontend React').click();
  await expect(page.getByText('Đang cập nhật kết quả đã tải…')).toBeVisible();
  await expect(page.getByText('Đang cập nhật hồ sơ đã tải…')).toBeVisible();
  await expect(page.getByLabel('Tổng quan vị trí tuyển dụng')).toContainText('Đang cập nhật dữ liệu…');
  await expect(page.getByText('Chưa có phân tích cho phiên bản yêu cầu hiện tại.')).toBeVisible();
  await expect(page.getByText('Chưa có hồ sơ. Bạn có thể nhập CV hoặc chia sẻ tin tuyển dụng.')).toBeVisible();
  release();
  await expect(page.getByText('Đang cập nhật kết quả đã tải…')).toHaveCount(0);
  await expect(page.getByText('Đang cập nhật hồ sơ đã tải…')).toHaveCount(0);
});

test('returning to the recruiter tab shows the selected job while rechecking access', async ({page}) => {
  await login(page, 'recruiter');
  await page.goto('/#/recruiter');
  const reactJob = page.locator('.job-selector').getByRole('button', {name: /Lập trình viên Frontend React/});
  await reactJob.click();
  await expect(page.getByText('Chưa có hồ sơ. Bạn có thể nhập CV hoặc chia sẻ tin tuyển dụng.')).toBeVisible();
  await expect(page.getByLabel('Tổng quan vị trí tuyển dụng')).not.toHaveAttribute('aria-busy', 'true');
  await page.getByRole('link', {name: 'Về AI', exact: true}).click();
  await expect(page.getByRole('heading', {name: 'AI trích bằng chứng. Quyết định thuộc về HR.'})).toBeVisible();

  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  await page.route('**/api/me/recruiter-overview?**', async route => {
    await gate;
    await route.fulfill({status: 403, json: {detail: 'Không còn quyền xem doanh nghiệp'}});
  });
  try {
    const refreshing = page.waitForRequest(request => request.url().includes('/api/me/recruiter-overview?'));
    await page.getByRole('link', {name: 'Quản lý tuyển dụng', exact: true}).click();
    await refreshing;
    await expect(page.locator('.selector-item.selected')).toContainText('Lập trình viên Frontend React');
    await expect(page.getByText('Chưa có hồ sơ. Bạn có thể nhập CV hoặc chia sẻ tin tuyển dụng.')).toBeVisible();
  } finally {
    release();
  }
  await expect(page.getByRole('alert').filter({hasText: 'Không còn quyền xem doanh nghiệp'})).toBeVisible();
  await expect(page.locator('.recruiter-layout')).toHaveCount(0);
});

test('applications appear without waiting for slow analysis results', async ({page}) => {
  await login(page, 'recruiter');
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  await page.route('**/api/jobs/*/analyses?**', async route => { await gate; await route.continue(); });
  await page.goto('/#/recruiter');
  await expect(page.getByText('Đang tải kết quả phân tích…')).toBeVisible();
  await expect(page.getByText('Chưa có hồ sơ. Bạn có thể nhập CV hoặc chia sẻ tin tuyển dụng.')).toBeVisible();
  release();
  await expect(page.getByText('Đang tải kết quả phân tích…')).toHaveCount(0);
});

test('cached job data is hidden if access is revoked during refresh', async ({page}) => {
  await login(page, 'recruiter');
  await page.goto('/#/recruiter');
  const selectJob = (name: string) => page.locator('.job-selector').getByRole('button', {name: new RegExp(name)});
  await selectJob('Lập trình viên Frontend React').click();
  await expect(page.getByText('Chưa có hồ sơ. Bạn có thể nhập CV hoặc chia sẻ tin tuyển dụng.')).toBeVisible();
  await selectJob('Chuyên viên Marketing tổng hợp').click();
  await page.route('**/api/jobs/frontend-react/insights', route => route.fulfill({status: 403, json: {detail: 'Không còn quyền xem tin'}}));
  await selectJob('Lập trình viên Frontend React').click();
  await expect(page.getByRole('alert').filter({hasText: 'Không còn quyền xem tin'})).toBeVisible();
  await expect(page.getByLabel('Nhập CV từ máy tính')).toHaveCount(0);
  await expect(page.getByText('Chưa có hồ sơ. Bạn có thể nhập CV hoặc chia sẻ tin tuyển dụng.')).toHaveCount(0);
});

test('an expired recruiter session is cleared and the same account can sign in again', async ({page}) => {
  await login(page, 'recruiter');
  await page.goto('/#/recruiter');
  await expect(page.getByRole('button', {name: '+ Đăng tin', exact: true})).toBeVisible();
  let expired = true;
  await page.route('**/api/me', async (route) => {
    if (expired) {
      await route.fulfill({status: 401, json: {detail: 'Phiên đăng nhập không hợp lệ hoặc đã hết hạn.'}});
    } else await route.continue();
  });
  await page.reload();
  await expect(page.getByLabel('Email', {exact: true})).toBeVisible();
  await expect(page.getByRole('button', {name: 'Đăng xuất'})).toHaveCount(0);
  await expect(page.getByText('Phiên đăng nhập không hợp lệ hoặc đã hết hạn.')).toHaveCount(0);

  expired = false;
  await page.getByLabel('Email', {exact: true}).fill('recruiter@example.invalid');
  await page.getByLabel('Mật khẩu', {exact: true}).fill('SyntheticPassword123!');
  await page.getByRole('button', {name: 'Đăng nhập', exact: true}).click();
  await expect(page.getByRole('button', {name: 'Đăng xuất'})).toBeVisible();
  await page.getByRole('link', {name: 'Quản lý tuyển dụng', exact: true}).first().click();
  await expect(page.getByRole('button', {name: '+ Đăng tin', exact: true})).toBeVisible();
});

test('recruiter can generate and review a JD from selected skills on mobile', async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await login(page, 'recruiter');
  await page.getByRole('button', {name: 'Menu', exact: true}).click();
  await page.getByRole('link', {name: 'Quản lý tuyển dụng', exact: true}).first().click();
  await page.getByRole('button', {name: '+ Đăng tin', exact: true}).click();
  const chooser = page.getByRole('dialog', {name: 'Chọn cách đăng tin'});
  const traditional = chooser.getByRole('button', {name: 'Đăng tin truyền thống'});
  const withAI = chooser.getByRole('button', {name: 'Đăng tin có AI'});
  await expect(traditional).toBeVisible();
  await expect(withAI).toBeVisible();
  await expect(chooser.getByLabel('Vị trí tuyển dụng')).toHaveCount(0);
  await traditional.click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toHaveAccessibleName('Đăng tin truyền thống');
  await expect(dialog.getByRole('region', {name: 'Gợi ý tiêu chí bằng AI'})).toHaveCount(0);
  await dialog.getByLabel('Vị trí tuyển dụng').fill('Nháp đăng tin truyền thống');
  const mobileMinimum = dialog.getByLabel('Lương tối thiểu (VND/tháng)');
  const mobileMaximum = dialog.getByLabel('Lương tối đa (VND/tháng)');
  const mobileMinBox = (await mobileMinimum.boundingBox())!;
  const mobileMaxBox = (await mobileMaximum.boundingBox())!;
  expect(Math.abs(mobileMaxBox.x - mobileMinBox.x)).toBeLessThan(2);
  expect(mobileMaxBox.y).toBeGreaterThan(mobileMinBox.y);
  await mobileMinimum.focus();
  await page.keyboard.press('Tab');
  await expect(mobileMaximum).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(dialog.getByLabel('Mô tả công việc')).toBeFocused();
  await dialog.getByRole('button', {name: 'Đóng cửa sổ'}).click();
  await page.getByRole('button', {name: '+ Đăng tin', exact: true}).click();
  await withAI.click();
  await expect(dialog).toHaveAccessibleName('Đăng tin có AI');
  const description = dialog.getByLabel('Mô tả công việc');
  const next = dialog.getByRole('button', {name: 'Tiếp tục', exact: true});
  const back = dialog.getByRole('button', {name: 'Quay lại', exact: true});
  const generate = dialog.getByRole('button', {name: 'Tạo JD bằng AI', exact: true});
  const preview = dialog.getByRole('button', {name: 'Xem mẫu yêu cầu từ TopCV', exact: true});
  const examples = dialog.getByRole('region', {name: 'Mẫu yêu cầu từ TopCV'});
  await expect(dialog.locator('input, textarea, select')).toHaveCount(1);
  await expect(description).toHaveValue('');
  await expect(dialog.getByLabel('Vị trí tuyển dụng')).toHaveCount(0);
  await expect(dialog.locator('form').getByRole('button')).toHaveCount(1);
  await expect(next).toBeDisabled();
  await expect(generate).toHaveCount(0);
  await description.fill('   ');
  await expect(next).toBeDisabled();
  const criterion = {
    id: 'component-tests', text: 'Viết kiểm thử thành phần React', category: 'skills',
    importance: 'preferred', full: 'CV mô tả kiểm thử tự động cho các thành phần React.',
    partial: 'CV đề cập kiểm thử nhưng chưa nêu rõ phần việc.',
  };
  const suggestion = {criterion, skillName: 'Vitest', similarity: 0.92, totalJobCount: 5, similarJobCount: 3};
  const react = {...suggestion, skillName: 'React', criterion: {...criterion, id: 'react', text: 'Phát triển ứng dụng bằng React'}};
  const firstDescription = 'Phát triển giao diện React và viết kiểm thử tự động.';
  const finalDescription = 'Phát triển giao diện React và kiểm thử bằng Vitest.';
  const generatedDraft = {
    title: 'Lập trình viên React',
    description: ['Phát triển và bảo trì các thành phần giao diện React.'],
    requirements: ['Ưu tiên viết được kiểm thử thành phần bằng Vitest.'],
  };
  let attempts = 0;
  let draftAttempts = 0;
  await page.route('**/api/me/job-drafts', async (route) => {
    expect(route.request().postDataJSON()).toEqual({
      description: [finalDescription],
      criteria: [{skillName: suggestion.skillName, text: criterion.text, importance: criterion.importance}],
    });
    draftAttempts++;
    if (draftAttempts === 1) {
      await route.fulfill({status: 502, json: {detail: 'Chưa thể tạo JD bằng AI. Bạn có thể thử lại hoặc điền thủ công.'}});
    } else {
      await route.fulfill({json: generatedDraft});
    }
  });
  await page.route('**/api/me/skill-suggestions', async (route) => {
    attempts++;
    expect(route.request().postDataJSON()).toEqual({description: [attempts < 5 ? firstDescription : finalDescription]});
    if (attempts === 1) {
      await route.fulfill({status: 503, json: {detail: 'Tạm thời chưa thể gợi ý kỹ năng. Vui lòng thử lại.'}});
    } else if (attempts === 2) {
      await route.fulfill({json: {semantic: [], popular: [], similarJobs: 0}});
    } else if (attempts === 3) {
      await route.fulfill({json: {semantic: [suggestion], popular: [], similarJobs: 0}});
    } else {
      await route.fulfill({json: {semantic: [suggestion, react], popular: [suggestion], similarJobs: 4}});
    }
  });
  const semantic = dialog.getByRole('region', {name: 'Kỹ năng sát mô tả nhất'});
  const popular = dialog.getByRole('region', {name: 'Kỹ năng phổ biến trong JD tương tự'});
  const skills = dialog.getByLabel('Kỹ năng', {exact: true});
  const rubric = dialog.getByRole('group', {name: /Tiêu chí sàng lọc hồ sơ/});
  await description.fill(firstDescription);
  await next.click();
  await expect(dialog.getByRole('heading', {name: 'Chọn kỹ năng', exact: true})).toBeFocused();
  await expect(description).toHaveCount(0);
  await expect(dialog.getByText('Tạm thời chưa thể gợi ý kỹ năng. Vui lòng thử lại.')).toBeVisible();
  await dialog.getByRole('button', {name: 'Thử lại', exact: true}).click();
  await expect(dialog.getByText('Chưa có dữ liệu kỹ năng để so sánh.', {exact: false})).toBeVisible();
  await expect(popular).toHaveCount(0);
  await expect(generate).toBeEnabled();
  await dialog.getByRole('button', {name: 'Điền thủ công', exact: true}).click();
  await expect(description).toHaveValue(firstDescription);
  await expect(skills).toHaveValue('');
  await expect(rubric.getByLabel('Nội dung tiêu chí 1', {exact: true})).toHaveCount(0);
  await dialog.getByRole('button', {name: 'Đóng cửa sổ'}).click();
  await page.getByRole('button', {name: '+ Đăng tin', exact: true}).click();
  await withAI.click();
  await description.fill(firstDescription);
  await next.click();
  await expect(semantic.getByRole('checkbox', {name: 'Vitest'})).toBeVisible();
  await expect(popular.getByText('Chưa tìm thấy JD đủ liên quan đến chủ đề này.')).toBeVisible();
  await back.click();
  await expect(description).toBeFocused();
  await expect(description).toHaveValue(firstDescription);
  await next.click();
  const left = semantic.getByRole('checkbox', {name: 'Vitest'});
  const right = popular.getByRole('checkbox', {name: 'Vitest'});
  const reactCheckbox = semantic.getByRole('checkbox', {name: 'React', exact: true});
  await page.route('**/api/me/job-requirement-examples', async (route) => {
    expect(route.request().postDataJSON().criteria.map(({skillName}: {skillName: string}) => skillName)).toEqual(['Vitest', 'React']);
    await route.fulfill({json: {items: [
      {skillName: 'Vitest', example: null},
      {skillName: 'React', example: {jobId: 'topcv-react', jobTitle: 'Frontend Engineer', excerpt: 'Nắm vững React để phát triển giao diện.'}},
    ]}});
  });
  await expect(popular.getByText(/^Xếp /)).toHaveCount(0);
  await expect(popular).toContainText('4 JD liên quan');
  await expect(popular).toContainText('3 JD theo chủ đề');
  await expect(left).not.toBeChecked();
  await expect(preview).toBeDisabled();
  await left.check();
  await expect(right).toBeChecked();
  await right.uncheck();
  await expect(left).not.toBeChecked();
  await left.check();
  await reactCheckbox.check();
  await preview.click();
  await expect(examples).toContainText('Nắm vững React để phát triển giao diện.');
  await expect(examples).toContainText('Frontend Engineer · Mã JD topcv-react');
  await expect(examples).toContainText('Chưa tìm thấy câu mẫu TopCV phù hợp');
  await reactCheckbox.uncheck();
  await expect(examples).toHaveCount(0);
  await reactCheckbox.check();
  await preview.click();
  await expect(examples).toBeVisible();
  await back.click();
  await description.fill(finalDescription);
  await expect(examples).toHaveCount(0);
  await expect(semantic).toHaveCount(0);
  await next.click();
  await expect(right).not.toBeChecked();
  await expect(generate).toBeEnabled();
  await right.check();
  await expect(dialog.getByText('Đã chọn 1/15 kỹ năng')).toBeVisible();
  await generate.click();
  await expect(dialog.getByText('Chưa thể tạo JD bằng AI. Bạn có thể thử lại hoặc điền thủ công.')).toBeVisible();
  await expect(right).toBeChecked();
  await generate.click();
  await expect(dialog.getByLabel('Vị trí tuyển dụng')).toHaveValue(generatedDraft.title);
  await expect(description).toHaveValue(generatedDraft.description[0]);
  await expect(dialog.getByLabel('Yêu cầu ứng viên')).toHaveValue(generatedDraft.requirements[0]);
  await expect(skills).toHaveValue('Vitest');
  await expect(rubric.getByLabel('Nội dung tiêu chí 1', {exact: true})).toHaveValue(criterion.text);
  await expect(rubric.getByLabel('Nội dung tiêu chí 2', {exact: true})).toHaveCount(0);
  await expect(rubric.getByLabel('Đáp ứng đầy đủ khi 1')).toHaveCount(0);
  await expect(rubric.getByLabel('Đáp ứng một phần khi 1')).toHaveCount(0);
  await dialog.getByLabel('Vị trí tuyển dụng').fill('Frontend và kiểm thử E2E');
  await dialog.getByLabel('Yêu cầu ứng viên').fill('Kinh nghiệm phát triển ứng dụng web');
  const importance = rubric.getByRole('combobox', {name: 'Mức độ 1'});
  await expect(importance).toContainText('Ưu tiên');
  await importance.click();
  await page.getByRole('option', {name: /Bắt buộc/}).click();
  await rubric.getByLabel('Nội dung tiêu chí 1', {exact: true}).fill('Viết kiểm thử thành phần bằng Vitest');
  const confirm = rubric.getByRole('checkbox', {name: /Tôi xác nhận bộ tiêu chí/});
  await expect(confirm).not.toBeChecked();
  await confirm.check();
  const saved = page.waitForResponse(response =>
    response.url().endsWith('/api/jobs') && response.request().method() === 'POST');
  await dialog.getByRole('button', {name: 'Lưu tin tuyển dụng'}).click();
  const response = await saved;
  expect(response.status()).toBe(201);
  const job = await response.json();
  expect(job.rubricConfirmed).toBe(true);
  expect(job.skills).toEqual(['Vitest']);
  expect(job.rubric).toHaveLength(1);
  expect(job.rubric[0]).toMatchObject({importance: 'required', text: 'Viết kiểm thử thành phần bằng Vitest'});
  await expect(dialog).not.toBeVisible();
  await page.getByRole('button', {name: /Frontend và kiểm thử E2E/}).click();
  await page.locator('.selector-item.selected').getByRole('button', {name: 'Sửa tin'}).click();
  await expect(confirm).toBeChecked();
  await page.route('**/api/me/criteria-suggestions', route => route.fulfill({
    json: {status: 'ok', totalJobs: 5, items: [{...criterion, similarity: 0.92, jobCount: 3}]},
  }));
  await rubric.getByRole('button', {name: 'Gợi ý tiêu chí', exact: true}).click();
  await expect(rubric.getByRole('list', {name: 'Tiêu chí gợi ý'})).toContainText('Xuất hiện ở 3/5 tin cùng ngành');
  await expect(confirm).toBeChecked();
});

test('recruiter drafts a JD without selecting skills and reviews its sources', async ({page}) => {
  await login(page, 'recruiter');
  await page.goto('/#/recruiter');
  await page.getByRole('button', {name: '+ Đăng tin', exact: true}).click();
  await page.getByRole('button', {name: 'Đăng tin có AI'}).click();
  const dialog = page.getByRole('dialog');
  const description = 'Phát triển giao diện React và tích hợp REST API.';
  await page.route('**/api/me/skill-suggestions', async route => {
    expect(route.request().postDataJSON()).toEqual({description: [description]});
    await route.fulfill({json: {semantic: [], popular: [], similarJobs: 0}});
  });
  await page.route('**/api/me/job-drafts', async route => {
    expect(route.request().postDataJSON()).toEqual({description: [description], criteria: []});
    await route.fulfill({json: {
      title: 'Lập trình viên Frontend',
      description: ['Xây dựng thành phần giao diện bằng React.', 'Tích hợp REST API.'],
      requirements: ['Biết phát triển giao diện bằng React.'],
      skills: ['React', 'REST API'],
      sources: [{jobId: 'topcv-frontend', jobTitle: 'Frontend Engineer'}],
    }});
  });
  await dialog.getByLabel('Mô tả công việc').fill(description);
  await dialog.getByRole('button', {name: 'Tiếp tục', exact: true}).click();
  await dialog.getByRole('button', {name: 'Tạo JD bằng AI'}).click();
  await expect(dialog.getByLabel('Vị trí tuyển dụng')).toHaveValue('Lập trình viên Frontend');
  await expect(dialog.getByLabel('Kỹ năng', {exact: true})).toHaveValue('React, REST API');
  await expect(dialog.getByLabel('Yêu cầu ứng viên')).toHaveValue('Biết phát triển giao diện bằng React.');
  await dialog.getByText('1 JD tham khảo từ TopCV', {exact: true}).click();
  await expect(dialog.getByText('Frontend Engineer · Mã JD topcv-frontend')).toBeVisible();
  await expect(dialog.getByLabel('Nội dung tiêu chí 1', {exact: true})).toHaveCount(0);
});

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
  await page.getByRole('button', {name: 'Lưu tin', exact: true}).click();
  await expect(page.getByRole('button', {name: 'Đã lưu tin', exact: true})).toHaveAttribute('aria-pressed', 'true');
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
  await expect(page.locator('.application-progress [aria-current=step]').filter({hasText: 'Chờ sàng lọc'})).toBeVisible();
  await page.screenshot({path: 'artifacts/candidate-history.png', fullPage: true});
  await page.getByRole('link', {name: 'Tin đã lưu', exact: true}).click();
  await expect(page.getByRole('heading', {name: 'Lập trình viên Frontend React'})).toBeVisible();
  await page.getByRole('link', {name: /Lập trình viên Frontend React/}).click();
  await page.getByRole('link', {name: 'Đã ứng tuyển · Xem hồ sơ'}).click();
  await expect(page).toHaveURL(/#\/history\/[a-z0-9-]+$/i);
  await expect(page.getByText('candidate.docx', {exact: true})).toBeVisible();
});

test('recruiter creates a job, imports a mixed batch, reviews scores and exports', async ({page}) => {
  test.setTimeout(120_000);
  await login(page, 'recruiter');
  await page.getByRole('link', {name: 'Quản lý tuyển dụng', exact: true}).first().click();
  await page.getByRole('button', {name: '+ Đăng tin', exact: true}).click();
  await page.getByRole('dialog', {name: 'Chọn cách đăng tin'}).getByRole('button', {name: 'Đăng tin truyền thống'}).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('Vị trí tuyển dụng').fill('React engineer E2E');
  await dialog.getByLabel('Mức lương hiển thị trên tin').fill('Thỏa thuận');
  const minimum = dialog.getByLabel('Lương tối thiểu (VND/tháng)');
  const maximum = dialog.getByLabel('Lương tối đa (VND/tháng)');
  const minBox = (await minimum.boundingBox())!;
  const maxBox = (await maximum.boundingBox())!;
  expect(maxBox.x).toBeGreaterThan(minBox.x);
  expect(Math.abs(maxBox.y - minBox.y)).toBeLessThan(2);
  await expect(minimum).toHaveValue('');
  await expect(maximum).toHaveValue('');
  await minimum.fill('25000000');
  await maximum.fill('18000000');
  expect(await maximum.evaluate((input: HTMLInputElement) => input.validity.rangeUnderflow)).toBe(true);
  await minimum.fill('');
  await maximum.fill('');
  await dialog.getByLabel('Mô tả công việc').fill('Build accessible React interfaces and component tests.');
  await dialog.getByLabel('Yêu cầu ứng viên').fill('React TypeScript and frontend testing.');
  await dialog.getByLabel('Kỹ năng', {exact: true}).fill('React, TypeScript');
  await dialog.getByRole('button', {name: 'Lưu tin tuyển dụng'}).click();
  await expect(dialog).not.toBeVisible();
  await page.getByRole('button', {name: /React engineer E2E/}).click();
  await expect(page.getByText(/Sàng lọc tự động từ JD · [1-9]\d* tiêu chí/)).toBeVisible();
  await page.getByLabel('Nhập CV từ máy tính').setInputFiles([path.resolve('artifacts/fixtures/imported.docx'), path.resolve('artifacts/fixtures/broken.pdf')]);
  await page.getByRole('checkbox', {name: /Tôi có quyền sử dụng các CV/}).check();
  await page.getByRole('button', {name: 'Tải lên và phân tích', exact: true}).click();
  await expect(page.getByText('Đã nhận 1/2 CV.', {exact: true})).toBeVisible();
  await page.getByLabel('Tên ứng viên', {exact: true}).fill('Ứng viên nhập text');
  await page.getByLabel('Nội dung CV', {exact: false}).fill('Ứng viên có kinh nghiệm React, TypeScript và phát triển giao diện web.');
  await page.getByRole('checkbox', {name: /Tôi có quyền sử dụng CV này/}).check();
  await page.getByRole('button', {name: 'Gửi nội dung CV để phân tích'}).click();
  await expect(page.getByText('Đã lưu CV. Hệ thống sẽ tự gửi nội dung cho AI đánh giá.')).toBeVisible();
  const analyzedRow = page.getByRole('row', {name: /Ứng viên nhập text.*(Đề xuất phỏng vấn|Cân nhắc|Chưa phù hợp hiện tại)/});
  await expect(analyzedRow).toBeVisible({timeout: 90_000});
  const applicant = page.locator('.applicant-row').filter({has: page.getByRole('heading', {name: 'Ứng viên nhập text', exact: true})});
  const retry = applicant.getByRole('button', {name: 'Phân tích / thử lại', exact: true});
  let releaseRetry!: () => void;
  const retryGate = new Promise<void>(resolve => { releaseRetry = resolve; });
  await page.route('**/api/jobs/*/analyses', async route => {
    await retryGate;
    await route.fulfill({status: 503, json: {detail: 'Dịch vụ phân tích đang bận.'}});
  }, {times: 1});
  await retry.click();
  await expect(applicant.getByRole('status')).toHaveText('Đang gửi yêu cầu phân tích…');
  releaseRetry();
  await expect(applicant.getByRole('alert')).toHaveText('Dịch vụ phân tích đang bận.');
  await retry.click();
  await expect(applicant.getByRole('status')).toContainText('1 hồ sơ dùng lại kết quả đã có.');
  await analyzedRow.locator('.ai-summary-trigger').click();
  await expect(page.getByRole('dialog')).toContainText('Điểm mạnh nổi bật');
  await page.getByText('Xem CV và yêu cầu dùng để đánh giá', {exact: true}).click();
  await expect(page.locator('.cv-source')).toBeVisible();
  await page.getByRole('radio', {name: 'Không đồng ý với đánh giá', exact: true}).check();
  await page.getByRole('radio', {name: /Cân nhắc · Cần làm rõ/}).check();
  await page.getByLabel('Cơ sở đối chiếu').fill('Cần xác minh thêm bằng chứng kinh nghiệm trong CV gốc.');
  await page.getByRole('button', {name: 'Lưu đối chiếu', exact: true}).click();
  await expect(page.getByRole('dialog').getByRole('status')).toContainText('Đã lưu đối chiếu. Đề xuất của AI được giữ nguyên.');
  await page.screenshot({path: 'artifacts/ai-verification.png'});
  await page.getByRole('button', {name: 'Đóng cửa sổ'}).click();
  await page.getByRole('combobox', {name: 'Trạng thái imported.docx'}).click();
  await page.getByRole('option', {name: 'Hồ sơ tiềm năng', exact: true}).click();
  await expect(page.getByRole('combobox', {name: 'Trạng thái imported.docx'})).toHaveText('Hồ sơ tiềm năng');
  const download = page.waitForEvent('download');
  await page.getByRole('button', {name: 'Xuất CSV'}).click();
  expect((await download).suggestedFilename()).toBe('loccv-results.csv');
  await page.screenshot({path: 'artifacts/recruiter-results.png', fullPage: true});
});

test('mobile search remains usable and login is required for private pages', async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await page.goto('/');
  await page.getByRole('textbox', {name: 'Tìm kiếm việc làm'}).fill('React');
  await page.getByRole('button', {name: 'Tìm kiếm', exact: true}).click();
  await expect(page.getByRole('heading', {name: 'Lập trình viên Frontend React'})).toBeVisible();
  const category = page.getByRole('combobox', {name: 'Ngành nghề', exact: true});
  await category.click();
  await page.getByRole('option', {name: 'Công nghệ thông tin', exact: true}).click();
  await expect(category).toHaveText('Công nghệ thông tin');
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({path: 'artifacts/mobile-search.png', fullPage: true});
  await page.goto('/#/history');
  await expect(page.getByRole('button', {name: 'Đăng nhập', exact: true})).toBeVisible();
});

test('a failed search labels previous results and can be retried', async ({page}) => {
  await page.goto('/');
  await expect(page.locator('.discovery-card').first()).toBeVisible();
  const previousCount = await page.locator('.discovery-card').count();
  let failed = false;
  await page.route('**/api/jobs?**', async route => {
    if (!failed) {
      failed = true;
      await route.fulfill({status: 503, json: {detail: 'Tìm kiếm đang gián đoạn.'}});
    } else await route.continue();
  });
  await page.getByRole('textbox', {name: 'Tìm kiếm việc làm'}).fill('React');
  await page.getByRole('button', {name: 'Tìm kiếm', exact: true}).click();
  await expect(page.getByRole('alert')).toContainText('Tìm kiếm đang gián đoạn.');
  await expect(page.getByText('Đang hiển thị kết quả trước đó.', {exact: true})).toBeVisible();
  await expect(page.locator('.discovery-card')).toHaveCount(previousCount);
  await expect(page.locator('.results-line')).not.toContainText('cho “React”');
  await page.getByRole('button', {name: 'Thử tải lại việc làm'}).click();
  await expect(page.locator('.results-line')).toContainText('cho “React”');
  await expect(page.getByRole('heading', {name: 'Lập trình viên Frontend React', exact: true})).toBeVisible();
});

test('mobile recruiter sees paused AI and its shared quota', async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await page.route('**/api/me/ai-status', route => route.fulfill({json: {
    enabled: false, used: 4, limit: 20, remaining: 16, day: '2026-11-11', timezone: 'UTC',
  }}));
  await login(page, 'recruiter');
  await page.goto('/#/recruiter');
  const status = page.getByLabel('Trạng thái phân tích AI');
  await expect(status).toContainText('Phân tích AI đang tạm dừng');
  await expect(status).toContainText('16/20');
  await expect(page.getByRole('heading', {name: 'Hồ sơ nhận được'})).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({path: 'artifacts/recruiter-mobile.png', fullPage: true});
});

test('candidate can preview skills from an image-only PDF', async ({page}) => {
  await login(page, 'candidate');
  await page.goto('/#/profile/career');
  const panel = page.locator('.career-profile');
  await panel.locator('summary').filter({hasText: 'Lấy kỹ năng từ CV'}).click();
  await panel.getByLabel('Chọn tệp CV để lấy kỹ năng').setInputFiles(path.resolve('artifacts/fixtures/scanned.pdf'));
  await panel.getByRole('button', {name: 'Lấy kỹ năng từ CV'}).click();
  await expect(panel.getByRole('checkbox', {name: 'React', exact: true})).toBeChecked({timeout: 30_000});
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('AI guide explains screening and verification on mobile', async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await page.goto('/#/ai-guide');
  await expect(page.getByRole('heading', {name: 'AI trích bằng chứng. Quyết định thuộc về HR.'})).toBeVisible();
  await expect(page.getByText('Cân nhắc · Cần làm rõ', {exact: true}).first()).toBeVisible();
  await page.getByText('Công cụ đối chiếu kỹ năng trên trang tìm việc có dùng AI không?', {exact: true}).click();
  await expect(page.getByText(/chuẩn hóa tên kỹ năng và đối chiếu từ khóa/)).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({path: 'artifacts/ai-guide-mobile.png', fullPage: true});
});

test('recruiter confirms requirement rubric and sees deterministic matching', async ({page}) => {
  test.setTimeout(120_000);
  let suggestionRequests = 0;
  page.on('request', (request) => {
    if (/\/api\/me\/(criteria|skill)-suggestions$/.test(request.url())) suggestionRequests++;
  });
  await login(page, 'recruiter');
  await page.goto('/#/recruiter');
  await page.getByRole('button', {name: '+ Đăng tin', exact: true}).click();
  const chooser = page.getByRole('dialog', {name: 'Chọn cách đăng tin'});
  await expect(chooser.getByRole('button', {name: 'Đăng tin có AI'})).toBeVisible();
  await chooser.getByRole('button', {name: 'Đăng tin truyền thống'}).click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toHaveAccessibleName('Đăng tin truyền thống');
  await expect(dialog.getByRole('button', {name: 'Gợi ý tiêu chí', exact: true})).toHaveCount(0);
  await expect(dialog.getByRole('group', {name: /Tiêu chí sàng lọc hồ sơ/})).toBeVisible();
  await dialog.getByLabel('Vị trí tuyển dụng').fill('Rubric React E2E');
  const workMode = dialog.getByRole('combobox', {name: 'Hình thức làm việc', exact: true});
  await expect(workMode).toHaveText('Chưa xác định');
  await workMode.focus();
  await page.keyboard.press('ArrowDown');
  await page.keyboard.press('End');
  await page.keyboard.press('Enter');
  await expect(workMode).toHaveText('Từ xa');
  const category = dialog.getByRole('combobox', {name: 'Ngành nghề', exact: true});
  await category.focus();
  await page.keyboard.press('ArrowDown');
  await page.keyboard.press('Home');
  await page.keyboard.press('Enter');
  await expect(category).toHaveText('Kinh doanh');
  await category.click();
  await page.keyboard.press('Escape');
  await expect(dialog).toBeVisible();
  await expect(category).toHaveAttribute('aria-expanded', 'false');
  await dialog.getByLabel('Mô tả công việc').fill('Build React applications and test components.');
  await dialog.getByLabel('Yêu cầu ứng viên').fill('Có kinh nghiệm làm ứng dụng React');
  await dialog.getByRole('button', {name: '+ Thêm tiêu chí sàng lọc'}).click();
  await dialog.getByRole('combobox', {name: 'Nhóm tiêu chí 1', exact: true}).click();
  await expect(page.getByRole('option', {name: 'Kinh nghiệm', exact: true})).toContainText('Thời gian, vai trò');
  await page.screenshot({path: 'artifacts/custom-choice-menu.png'});
  await page.getByRole('option', {name: 'Kỹ năng', exact: true}).click();
  await dialog.getByLabel('Nội dung tiêu chí 1', {exact: true}).fill('Thực hành React');
  await dialog.getByRole('checkbox', {name: /Tôi xác nhận bộ tiêu chí/}).check();
  await dialog.getByRole('button', {name: 'Lưu tin tuyển dụng'}).click();
  await expect(dialog).not.toBeVisible();
  expect(suggestionRequests).toBe(0);
  await page.getByRole('button', {name: /Rubric React E2E/}).click();
  await expect(page.getByText('Bộ tiêu chí HR đã xác nhận · 1 tiêu chí (1 bắt buộc, 0 ưu tiên)')).toBeVisible();
  await page.getByLabel('Tên ứng viên', {exact: true}).fill('CV rubric fixture');
  await page.getByLabel('Nội dung CV', {exact: false}).fill('Built React applications with TypeScript and component tests for three years.');
  await page.getByRole('checkbox', {name: /Tôi có quyền sử dụng CV này/}).check();
  await page.getByRole('button', {name: 'Gửi nội dung CV để phân tích'}).click();
  const ranked = page.getByRole('row', {name: /CV rubric fixture.*(Đề xuất phỏng vấn|Cân nhắc|Chưa phù hợp hiện tại)/});
  await expect(ranked).toBeVisible({timeout: 90_000});
  await ranked.locator('.ai-summary-trigger').click();
  await expect(dialog.getByRole('heading', {name: 'Đối chiếu bằng chứng từng yêu cầu'})).toBeVisible();
  await expect(dialog.locator('.requirement-result')).toContainText('Thực hành React');
  await expect(dialog.locator('.requirement-result')).toContainText(/Đáp ứng|Chưa có bằng chứng|Trái yêu cầu/);
  await dialog.locator('.requirement-result').scrollIntoViewIfNeeded();
  await page.screenshot({path: 'artifacts/rubric-matching.png'});
  await page.getByRole('button', {name: 'Đóng cửa sổ'}).click();
  await page.locator('.selector-item.selected').getByRole('button', {name: 'Sửa tin'}).click();
  await expect(workMode).toHaveText('Từ xa');
  const confirmed = dialog.getByRole('checkbox', {name: /Tôi xác nhận bộ tiêu chí/});
  await expect(confirmed).toBeChecked();
  await dialog.getByLabel('Yêu cầu ứng viên').fill('React và kiểm thử ứng dụng');
  await expect(confirmed).not.toBeChecked();
});

test('mobile human review connects verdict with optional recommendation and persists it', async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await login(page, 'recruiter');
  await page.goto('/#/recruiter');
  await page.getByRole('button', {name: /Rubric React E2E/}).click();
  const applicant = page.getByRole('article').filter({has: page.getByRole('heading', {name: 'CV rubric fixture'})});
  await applicant.getByRole('button', {name: 'Xem phiếu sàng lọc'}).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByRole('radio', {name: 'Cần xác minh thêm', exact: true}).check();
  await dialog.getByLabel('Cơ sở đối chiếu', {exact: true}).fill('Cần xác minh lại thời gian làm React và trách nhiệm trong dự án.');
  const saved = page.waitForResponse(response => response.url().endsWith('/review') && response.request().method() === 'PUT');
  await dialog.getByRole('button', {name: 'Lưu đối chiếu', exact: true}).click();
  expect((await saved).request().postDataJSON().humanRecommendation).toBeNull();
  await expect(dialog.getByRole('status')).toContainText('Đã lưu đối chiếu');
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await dialog.getByRole('radio', {name: 'Cần xác minh thêm', exact: true}).scrollIntoViewIfNeeded();
  await page.screenshot({path: 'artifacts/review-cards-mobile.png'});
  await page.getByRole('button', {name: 'Đóng cửa sổ'}).click();
  await applicant.getByRole('button', {name: 'Xem phiếu sàng lọc'}).click();
  await expect(dialog.getByRole('radio', {name: 'Cần xác minh thêm', exact: true})).toBeChecked();
});

test('recruiter profile manages a complete public company without candidate CV controls', async ({page}) => {
  await login(page, 'recruiter');
  const cvRequests: string[] = [];
  page.on('request', request => { if (/\/api\/cvs(?:\?|$)/.test(request.url())) cvRequests.push(request.url()); });
  await page.goto('/#/profile');
  await expect(page.getByRole('heading', {name: 'Hồ sơ nhà tuyển dụng', exact: true})).toBeVisible();
  await expect(page.getByLabel('Tải thêm CV', {exact: true})).toHaveCount(0);
  await page.getByLabel('Chức danh / bộ phận', {exact: true}).fill('Chuyên viên tuyển dụng CNTT');
  await page.getByRole('button', {name: 'Lưu thông tin', exact: true}).click();
  await expect(page.getByRole('status')).toContainText('Đã cập nhật hồ sơ.');
  await page.getByRole('button', {name: 'Chỉnh sửa doanh nghiệp', exact: true}).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('Tên doanh nghiệp', {exact: true}).fill('LOCCV Studio');
  await dialog.getByLabel('Lĩnh vực hoạt động', {exact: true}).fill('Phát triển phần mềm');
  await dialog.getByRole('combobox', {name: 'Quy mô nhân sự', exact: true}).click();
  await page.getByRole('option', {name: '11–50 nhân sự', exact: true}).click();
  await dialog.getByLabel('Website doanh nghiệp', {exact: true}).fill('https://studio.example');
  await dialog.getByLabel('Email tuyển dụng', {exact: true}).fill('jobs@studio.example');
  await dialog.getByLabel('Địa chỉ văn phòng', {exact: true}).fill('Tòa nhà Studio, Hà Nội');
  await dialog.getByRole('button', {name: 'Lưu doanh nghiệp', exact: true}).click();
  await expect(dialog).not.toBeVisible();
  await expect(page.getByText('LOCCV Studio', {exact: true})).toBeVisible();
  await page.reload();
  await expect(page.getByLabel('Chức danh / bộ phận', {exact: true})).toHaveValue('Chuyên viên tuyển dụng CNTT');
  expect(cvRequests).toHaveLength(0);
  await expect(page.getByRole('navigation', {name: 'Phân trang', exact: true})).toHaveCount(0);
  await page.screenshot({path: 'artifacts/recruiter-account-professional.png', fullPage: true});
  await page.goto('/#/jobs/frontend-react');
  await expect(page.getByText('jobs@studio.example', {exact: true})).toBeVisible();
  await expect(page.getByRole('link', {name: 'Truy cập website ↗', exact: true})).toHaveAttribute('href', 'https://studio.example');
});

test('candidate profile persists professional fields without a CV library', async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await login(page, 'candidate');
  await page.getByRole('link', {name: 'Hồ sơ tài khoản', exact: true}).click();
  await expect(page.getByRole('heading', {name: 'Hồ sơ ứng viên', exact: true})).toBeVisible();
  await page.getByLabel('Vị trí mong muốn / chuyên môn', {exact: true}).fill('Frontend Developer · React');
  await page.getByLabel('Khu vực làm việc mong muốn', {exact: true}).fill('Hà Nội');
  await page.getByRole('button', {name: 'Lưu thông tin', exact: true}).click();
  await expect(page.getByRole('status')).toContainText('Đã cập nhật hồ sơ.');
  await page.reload();
  await expect(page.getByLabel('Vị trí mong muốn / chuyên môn', {exact: true})).toHaveValue('Frontend Developer · React');
  await expect(page.getByRole('heading', {name: 'Hồ sơ nghề nghiệp', exact: true})).toBeVisible();
  await expect(page.getByRole('heading', {name: /Thư viện CV/})).toHaveCount(0);
  await expect(page.getByRole('navigation', {name: 'Phân trang', exact: true})).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({path: 'artifacts/candidate-account-professional.png', fullPage: true});
});

test('public jobs load without waiting for auth configuration and reuse public reads', async ({page}) => {
  let release!: () => void;
  const held = new Promise<void>(resolve => { release = resolve; });
  await page.route('**/api/config', async route => { await held; await route.continue(); });
  let jobReads = 0;
  page.on('request', request => { if (/\/api\/jobs\?/.test(request.url())) { jobReads++; expect(request.headers()['authorization']).toBeUndefined(); } });
  await page.goto('/');
  try {
    await expect(page.locator('.discovery-card').first()).toBeVisible();
    const first = jobReads;
    expect(first).toBe(1);
    await page.goto('/#/ai-guide');
    await page.getByRole('link', {name: 'Việc làm', exact: true}).click();
    await expect(page.locator('.discovery-card').first()).toBeVisible();
    expect(jobReads).toBe(first);
  } finally { release(); }
});

test('application form offers file and text CV entry without a library read', async ({page}) => {
  await login(page, 'candidate');
  const libraryReads: string[] = [];
  page.on('request', request => {
    if (request.method() === 'GET' && new URL(request.url()).pathname === '/api/cvs') libraryReads.push(request.url());
  });
  await page.goto('/#/jobs/marketing-tong-hop');
  await page.getByRole('button', {name: 'Ứng tuyển ngay', exact: true}).click();
  const dialog = page.getByRole('dialog');
  await expect(dialog.getByRole('radio', {name: 'Tải file CV', exact: true})).toBeChecked();
  await expect(dialog.getByRole('radio', {name: 'Nhập nội dung CV', exact: true})).toBeVisible();
  await expect(dialog.getByRole('radio', {name: 'Dùng CV đã lưu', exact: true})).toHaveCount(0);
  expect(libraryReads).toHaveLength(0);
});

test('public job details omit screening criteria', async ({page}) => {
  await page.goto('/#/jobs/frontend-react');
  await page.route('**/api/jobs/rubric-disclosure-fixture?includeRelated=true', async route => {
    const base = await page.request.get('/api/jobs/frontend-react?includeRelated=true');
    await route.fulfill({json: {...await base.json(), id: 'rubric-disclosure-fixture', rubric: [{id: 'r1', text: 'Thực hành React', weight: 100, importance: 'required', category: 'skills', full: 'Có ứng dụng React cụ thể.', partial: 'Chỉ đề cập kiến thức React.'}]}});
  });
  await page.goto('/#/jobs/rubric-disclosure-fixture');
  await expect(page.getByRole('heading', {name: 'Chi tiết việc làm'})).toBeVisible();
  await expect(page.getByText('Cách hồ sơ được đánh giá', {exact: true})).toHaveCount(0);
  await expect(page.getByText('Thực hành React', {exact: false})).toHaveCount(0);
});

test('status choices update immediately, survive polling, rollback on failure and persist on success', async ({page}) => {
  await login(page, 'recruiter');
  await page.goto('/#/recruiter');
  await page.getByRole('button', {name: /Lập trình viên Frontend React/}).click();
  const row = page.locator('.applicant-row').filter({has: page.getByRole('heading', {name: 'Ứng viên thử', exact: true})});
  const control = row.getByRole('combobox', {name: 'Trạng thái Ứng viên thử', exact: true});
  await expect(control).toHaveText('Chờ sàng lọc');
  let releaseFailure!: () => void, releaseSuccess!: () => void;
  const failure = new Promise<void>(resolve => { releaseFailure = resolve; });
  const success = new Promise<void>(resolve => { releaseSuccess = resolve; });
  let attempts = 0;
  await page.route('**/api/applications/*/status', async route => {
    attempts++;
    if (attempts === 1) { await failure; await route.fulfill({status: 503, json: {detail: 'Chưa lưu được vào dịch vụ.'}}); }
    else { await success; await route.continue(); }
  });
  try {
    await control.click();
    const menu = page.getByRole('listbox');
    expect(await menu.evaluate(element => element.scrollWidth <= element.clientWidth)).toBe(true);
    await page.getByRole('option', {name: 'Hồ sơ tiềm năng', exact: true}).click();
    await expect(control).toHaveText('Hồ sơ tiềm năng'); await expect(control).toBeDisabled();
    await expect(row.getByText('Đang lưu thay đổi…', {exact: true})).toBeVisible();
    const poll = page.waitForResponse(response => response.url().includes('/jobs/frontend-react/applications?'));
    await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
    await poll;
    await expect(control).toHaveText('Hồ sơ tiềm năng');
    releaseFailure();
    await expect(page.getByRole('alert')).toContainText('Chưa xác nhận được thay đổi trạng thái');
    await expect(control).toHaveText('Chờ sàng lọc'); await expect(control).toBeEnabled();
    await control.click(); await page.getByRole('option', {name: 'Đang rà soát', exact: true}).click();
    await expect(control).toHaveText('Đang rà soát'); await expect(control).toBeDisabled();
    releaseSuccess();
    await expect(page.getByRole('status')).toContainText('Đã lưu trạng thái hồ sơ.');
    await page.reload();
    await page.getByRole('button', {name: /Lập trình viên Frontend React/}).click();
    await expect(control).toHaveText('Đang rà soát');
    await page.getByRole('button', {name: 'Đăng xuất', exact: true}).click();
    await expect(page).toHaveURL(/\/#\/$/);
    await expect(page.getByRole('link', {name: 'Đăng nhập', exact: true})).toBeVisible();
    await login(page, 'candidate'); await page.goto('/#/history');
    const submitted = page.locator('.application-list article').filter({has: page.getByRole('heading', {name: 'Lập trình viên Frontend React', exact: true})});
    await expect(submitted).toContainText('Đang rà soát');
  } finally { releaseFailure(); releaseSuccess(); }
});

test('unknown and malformed routes show useful pages instead of breaking the app', async ({page}) => {
  await page.goto('/#/not-a-real-page');
  await expect(page.getByRole('heading', {name: 'Không tìm thấy trang', exact: true})).toBeVisible();
  await page.getByRole('link', {name: 'Về trang việc làm', exact: true}).click();
  await expect(page.locator('.discovery-card').first()).toBeVisible();
  await page.goto('/#/jobs/%E0%A4%A');
  await expect(page.getByRole('heading', {name: 'Liên kết không hợp lệ', exact: true})).toBeVisible();
});

test('candidate sees a new recruiter decision and reads it on mobile', async ({page, request}) => {
  const candidate = {Authorization: 'Bearer candidate'};
  const cv = await request.post('/api/cvs/text', {headers: candidate, data: {text: 'Synthetic marketing applicant with experience in content planning.'}});
  const application = await request.post('/api/jobs/cham-soc-khach-hang/applications', {
    headers: candidate, data: {cvId: (await cv.json()).id, agreed: true, aiConsent: false}
  });
  expect(application.ok()).toBeTruthy();
  const {id} = await application.json();
  await page.setViewportSize({width: 390, height: 844});
  await login(page, 'candidate');
  const bell = page.getByRole('button', {name: /^Thông báo,/});
  await bell.click();
  await expect(page.getByRole('dialog').locator('.notice-item, p').first()).toBeVisible();
  await page.keyboard.press('Escape');
  const update = await request.patch(`/api/applications/${id}/status`, {
    headers: {Authorization: 'Bearer recruiter'}, data: {status: 'hired'}
  });
  expect(update.ok()).toBeTruthy();
  await expect(page.locator('.notification-toast')).toContainText('mời phỏng vấn', {timeout: 18000});
  await bell.click();
  await page.getByRole('dialog').getByRole('button', {name: /mời phỏng vấn vị trí Chuyên viên chăm sóc khách hàng/}).click();
  await expect(page).toHaveURL(new RegExp('/history/' + id + '$'));
  await expect(page.locator('.application-progress [aria-current=step]')).toContainText('Mời phỏng vấn');
  await expect(page.locator('.application-progress .reached')).toHaveCount(2);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  await page.reload();
  await bell.click();
  await expect(page.getByRole('dialog').getByRole('button', {name: /mời phỏng vấn vị trí Chuyên viên chăm sóc khách hàng/})).toContainText('Đã đọc');
});


test('recruiter opens a new application from the notification bell', async ({page, request}) => {
  const cvResponse = await request.post('/api/cvs/text', {headers: {Authorization: 'Bearer candidate'}, data: {text: 'Synthetic candidate with accounting and spreadsheet experience for testing.'}});
  const applicationResponse = await request.post('/api/jobs/ke-toan-tong-hop/applications', {
    headers: {Authorization: 'Bearer candidate'},
    data: {cvId: (await cvResponse.json()).id, agreed: true, aiConsent: false}
  });
  expect(applicationResponse.ok()).toBeTruthy();
  const application = await applicationResponse.json();
  await page.setViewportSize({width: 390, height: 844});
  await login(page, 'recruiter');
  await page.getByRole('button', {name: /Thông báo, [1-9]/}).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByRole('button', {name: /Ứng viên thử đã ứng tuyển vị trí Kế toán tổng hợp/}).click();
  await expect(page).toHaveURL(new RegExp('/recruiter/ke-toan-tong-hop/' + application.id + '$'));
  await expect(page.getByRole('heading', {name: 'Kế toán tổng hợp'})).toBeVisible();
  await expect(page.locator('.applicant-row').getByRole('heading', {name: 'Ứng viên thử'})).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  await page.reload();
  await page.getByRole('button', {name: /Thông báo,/}).click();
  await expect(page.getByRole('dialog').getByRole('button', {name: /Ứng viên thử đã ứng tuyển vị trí Kế toán tổng hợp/})).toContainText('Đã đọc');
});

test('candidate completes a career profile and hides or restores a personalized recommendation', async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await login(page, 'candidate');
  const title = 'Frontend React · Kiểm thử gợi ý';
  const created = await page.request.post('/api/jobs', {
    headers: {Authorization: 'Bearer recruiter'},
    data: {
      title, category: 'Công nghệ thông tin', location: 'Hà Nội', salary: 'Thỏa thuận',
      description: ['Phát triển giao diện web với React.'],
      requirements: ['Sử dụng React và TypeScript.'],
      skills: ['React', 'TypeScript'],
    },
  });
  expect(created.status()).toBe(201);
  await page.goto('/#/');
  await page.getByRole('link', {name: 'Dành cho bạn', exact: true}).click();
  await page.getByRole('link', {name: /Bổ sung hồ sơ|Cập nhật hồ sơ/}).click();
  const panel = page.locator('.career-profile');
  await expect(panel.getByRole('heading', {name: 'Hồ sơ nghề nghiệp'})).toBeVisible();
  await panel.getByLabel('Vị trí mong muốn').fill('Frontend Developer');
  await panel.getByRole('combobox', {name: /^Ngành quan tâm/}).selectOption('Công nghệ thông tin');
  await panel.locator('summary').filter({hasText: 'Lấy kỹ năng từ CV'}).click();
  await panel.getByLabel('Chọn tệp CV để lấy kỹ năng').setInputFiles(path.resolve('artifacts/fixtures/career-profile.docx'));
  await panel.getByRole('button', {name: 'Lấy kỹ năng từ CV'}).click();
  await panel.getByRole('checkbox', {name: 'Python', exact: true}).uncheck();
  await panel.getByRole('button', {name: 'Thêm kỹ năng đã chọn'}).click();
  await expect(panel.getByLabel('Kỹ năng nghề nghiệp')).toHaveValue(/React, TypeScript/);
  await expect(panel.getByLabel('Kỹ năng nghề nghiệp')).not.toHaveValue(/Python/);
  await panel.getByRole('button', {name: 'Lưu hồ sơ nghề nghiệp'}).click();
  await expect(panel.getByText('Đã lưu hồ sơ nghề nghiệp.')).toBeVisible();
  await panel.getByRole('link', {name: 'Xem việc dành cho bạn'}).click();
  const feed = page.locator('.recommendation-feed');
  const card = feed.locator('article').filter({has: page.getByRole('heading', {name: title, exact: true})});
  await expect(card.getByText('độ phủ kỹ năng')).toBeVisible();
  await card.getByRole('button', {name: `Ẩn gợi ý ${title}`, exact: true}).click();
  await expect(card).toHaveCount(0);
  await feed.getByRole('button', {name: 'Hoàn tác'}).click();
  await expect(card).toBeVisible();
  await card.getByRole('link').click();
  await expect(page.getByRole('heading', {name: title})).toBeVisible();
  await expect(page.getByRole('link', {name: 'Dành cho bạn', exact: true})).toBeVisible();
});
