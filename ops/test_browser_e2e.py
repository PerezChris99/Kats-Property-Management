"""Read-only real-browser smoke/role tests for the running local application.

The optional owner credentials must be provided by environment variables.
Never use production credentials or run against a public production URL.
"""
import os
import re
import pytest
from playwright.sync_api import sync_playwright, expect

BASE = os.environ.get("KATS_BASE_URL", "http://localhost:5173").rstrip("/")
if not (BASE.startswith("http://localhost:") or BASE.startswith("http://127.0.0.1:")):
    raise RuntimeError("Browser E2E is restricted to localhost; use an isolated local stack.")


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        yield browser
        browser.close()


@pytest.fixture()
def page(browser):
    context = browser.new_context(viewport={"width": 1365, "height": 768})
    page = context.new_page()
    yield page
    context.close()


def test_public_landing_and_login_link(page):
    page.goto(BASE + "/", wait_until="domcontentloaded")
    expect(page.get_by_role("heading", level=1)).to_contain_text("KATS Property Management")
    page.get_by_role("navigation", name="Main navigation").get_by_role("link", name="Sign in").click()
    expect(page).to_have_url(re.compile(r"/login$"))
    expect(page.get_by_role("heading", name="Sign in to your account")).to_be_visible()


@pytest.mark.parametrize("viewport", [
    {"width": 360, "height": 780},
    {"width": 390, "height": 844},
    {"width": 768, "height": 1024},
    {"width": 1024, "height": 768},
    {"width": 1440, "height": 900},
])
@pytest.mark.parametrize("route", [
    "/", "/features", "/about", "/request-access", "/login", "/privacy",
])
def test_public_pages_have_no_horizontal_overflow(browser, viewport, route):
    context = browser.new_context(viewport=viewport, reduced_motion="reduce")
    page = context.new_page()
    try:
        page.goto(BASE + route, wait_until="domcontentloaded")
        expect(page.locator("main")).to_be_visible()
        result = page.evaluate("""() => {
            const width = document.documentElement.clientWidth;
            const selectors = [
              '.pm-hero-panel', '.pm-feature-card', '.pm-chart-panel',
              '.pm-contact-form', '.pm-contact-form input:not([type="checkbox"]):not(.pm-honeypot)',
              '.pm-contact-form select', '.pm-contact-form textarea',
              '.pm-login-layout', '.pm-login-card', '.pm-legal-body',
              '.pm-step-grid article', '.pm-trust-grid article',
              '.pm-footer-body'
            ];
            const escaped = selectors.flatMap(selector =>
              [...document.querySelectorAll(selector)].filter(el => {
                const box = el.getBoundingClientRect();
                const style = window.getComputedStyle(el);
                return style.display !== 'none' && box.width > 0 &&
                  (box.right > width + 2 || box.left < -2 || box.width > width + 2);
              }).map(el => ({
                selector, left: Math.round(el.getBoundingClientRect().left),
                right: Math.round(el.getBoundingClientRect().right), width
              }))
            );
            return {scrollWidth: document.documentElement.scrollWidth, width, escaped};
        }""")
        assert result["scrollWidth"] <= result["width"] + 2, (
            f"Page has horizontal scroll at {route} {viewport}: {result}"
        )
        assert not result["escaped"], f"Form/card overflows {route} {viewport}: {result['escaped']}"
    finally:
        context.close()


@pytest.mark.parametrize("route", [
    "/dashboard", "/properties", "/invoices", "/audit",
    "/documents", "/disputes", "/preventive-maintenance",
])
def test_anonymous_users_redirect_from_private_portals(page, route):
    page.goto(BASE + route, wait_until="domcontentloaded")
    expect(page).to_have_url(re.compile(r"/login$"))
    expect(page.get_by_role("heading", name="Sign in to your account")).to_be_visible()


def test_public_api_and_sensitive_headers(page):
    ready = page.request.get(BASE + "/readyz")
    assert ready.status == 200, ready.text()
    private = page.request.get(BASE + "/api/v1/properties")
    assert private.status == 401, private.text()
    assert "no-store" in private.headers.get("cache-control", "")
    assert private.headers.get("x-content-type-options") == "nosniff"
    assert private.headers.get("x-frame-options") == "DENY"
    assert private.headers.get("content-security-policy")


def test_failed_login_does_not_open_workspace(page):
    page.goto(BASE + "/login")
    page.get_by_label("Email address", exact=True).fill("unknown@example.invalid")
    page.get_by_label("Password", exact=True).fill("incorrect-password")
    page.get_by_role("button", name="Sign in securely").click()
    expect(page.get_by_role("alert")).to_be_visible()
    expect(page).to_have_url(re.compile(r"/login$"))



STAFF_ROUTES = [
    "dashboard", "properties", "buildings", "floors", "rooms",
    "room-placement", "portfolio-editor", "tenants", "leases", "proration",
    "invoices", "payments", "utilities", "maintenance",
    "maintenance-aging", "assets", "arrears", "finance-health", "journal-control",
    "preventive-maintenance", "disputes", "expenses", "expense-approvals",
    "reports", "trends", "statements", "receipts", "mobile-money",
    "efris", "inspections", "renewals", "deposits", "work-orders",
    "documents", "notifications", "privacy-requests", "security",
]
ADMIN_ROUTES = [
    "settings", "users", "invitations", "permissions", "legal", "audit", "inquiries",
]
TENANT_ROUTES = [
    "dashboard", "invoices", "payments", "utilities", "statements",
    "receipts", "deposits", "maintenance", "disputes", "inspections",
    "documents", "mobile-money", "notifications", "privacy-requests", "security",
]
CARETAKER_ROUTES = [
    "dashboard", "rooms", "payments", "utilities", "maintenance",
    "assets", "preventive-maintenance", "work-orders", "inspections", "documents",
    "notifications", "privacy-requests", "security", "receipts",
]

@pytest.mark.parametrize("role", [
    "OWNER", "SUPER_ADMIN", "MANAGER", "ACCOUNTANT", "CARETAKER", "TENANT",
])
def test_read_only_authenticated_role_portals(page, role):
    email = os.environ.get(f"KATS_E2E_{role}_EMAIL")
    password = os.environ.get(f"KATS_E2E_{role}_PASSWORD")
    if not email or not password:
        pytest.skip(f"Provide disposable local {role} E2E credentials to test this role")
    page.goto(BASE + "/login")
    page.get_by_label("Email address", exact=True).fill(email)
    page.get_by_label("Password", exact=True).fill(password)
    code = os.environ.get(f"KATS_E2E_{role}_TOTP")
    if code:
        page.get_by_label("Authenticator code (if enabled)").fill(code)
    page.get_by_role("button", name="Sign in securely").click()
    expect(page).to_have_url(re.compile(r"/dashboard$"), timeout=15000)
    expect(page.locator("main.portal-content")).to_be_visible()
    auth = page.request.get(BASE + "/api/v1/auth/me")
    assert auth.status == 200, auth.text()
    assert auth.json()["user"]["role"] == role
    if role in ("OWNER", "SUPER_ADMIN"):
        routes = STAFF_ROUTES + ADMIN_ROUTES + ["assignments"]
    elif role == "MANAGER":
        routes = STAFF_ROUTES + ["assignments"]
    elif role == "ACCOUNTANT":
        routes = STAFF_ROUTES
    elif role == "CARETAKER":
        routes = CARETAKER_ROUTES
    else:
        routes = TENANT_ROUTES
    if role in ("CARETAKER", "TENANT"):
        # Frontend hiding a page is not equivalent to denying backend access.
        forbidden = page.request.get(BASE + "/api/v1/audit")
        assert forbidden.status == 403, forbidden.text()
    runtime_errors = []
    page.on("pageerror", lambda error: runtime_errors.append(str(error)))
    for route in routes:
        page.goto(BASE + "/" + route, wait_until="domcontentloaded")
        expect(page.locator("main.portal-content")).to_be_visible()
        # Allow lazy chunks and their initial data requests to settle.
        page.wait_for_timeout(100)
        assert not runtime_errors, f"{role} /{route} browser exception: {runtime_errors}"


def test_access_request_is_submitted_to_backend_without_auto_account(page):
    page.goto(BASE + "/request-access")
    page.get_by_label("Full name").fill("Test Property Manager")
    page.get_by_label("Email address").fill("request-test@example.invalid")
    page.get_by_role("combobox", name="Your role").select_option(label="Manager")
    page.get_by_label("Why do you need access?").fill("I manage our rental portfolio in Kampala.")
    page.get_by_label(re.compile(r"I agree to the handling")).check()
    page.get_by_role("button", name="Submit request").click()
    expect(page.get_by_role("status")).to_contain_text("Request submitted for administrator review")
    expect(page).to_have_url(re.compile(r"/request-access$"))


def test_generated_brand_banner_stays_composed_on_scroll_and_closing_cta_is_unboxed(browser):
    """The generated banner keeps its embedded typography and avoids parallax cropping."""
    context = browser.new_context(
        viewport={"width": 1365, "height": 850}, reduced_motion="no-preference"
    )
    page = context.new_page()
    try:
        page.goto(BASE + "/", wait_until="domcontentloaded")
        hero = page.locator(".pm-hero")
        expect(hero).to_have_class(re.compile(r"pm-hero-brand-banner"))
        expect(hero.locator(".pm-hero-images")).to_be_visible()
        expect(page.get_by_role("heading", level=1)).to_contain_text("KATS Property Management")
        assert hero.locator(".pm-hero-copy").count() == 0
        assert hero.locator(".pm-hero-brand-accessible").count() == 1
        page.evaluate("window.scrollTo(0, 320)")
        assert hero.locator(".pm-hero-images").evaluate(
            "el => getComputedStyle(el).transform"
        ) == "none"
        endcap = page.get_by_role("region", name="Get started with KATS")
        expect(endcap).to_be_visible()
        assert endcap.locator(".pm-glass, .pm-hero-panel, .pm-access-line").count() == 0
        expect(endcap.get_by_role("link", name="Request access")).to_have_attribute(
            "href", "/request-access"
        )
        assert endcap.evaluate(
            "el => getComputedStyle(el).backgroundColor"
        ) == "rgb(237, 245, 250)"
    finally:
        context.close()


def test_hero_respects_reduced_motion(browser):
    context = browser.new_context(
        viewport={"width": 1280, "height": 800}, reduced_motion="reduce"
    )
    page = context.new_page()
    try:
        page.goto(BASE + "/", wait_until="domcontentloaded")
        page.evaluate("window.scrollTo(0, 260)")
        assert page.locator(".pm-hero-images").evaluate(
            "el => getComputedStyle(el).transform"
        ) == "none"
    finally:
        context.close()


@pytest.mark.parametrize("legacy,section", [
    ("/features", "capabilities"),
    ("/how-it-works", "workflow"),
    ("/about", "about"),
])
def test_legacy_marketing_urls_redirect_to_home_sections(page, legacy, section):
    page.goto(BASE + legacy, wait_until="domcontentloaded")
    expect(page).to_have_url(re.compile(r"/#" + re.escape(section) + r"$"))
    expect(page.locator("#" + section)).to_be_visible()
    expect(page.get_by_role("heading", level=1)).to_contain_text("KATS Property Management")


def test_public_navigation_is_management_first(page):
    page.goto(BASE + "/", wait_until="domcontentloaded")
    nav = page.get_by_role("navigation", name="Main navigation")
    expect(nav.get_by_role("link", name="Home")).to_have_count(1)
    expect(nav.get_by_role("link", name="Request access")).to_have_count(1)
    expect(nav.get_by_role("link", name="Sign in")).to_have_count(1)
    for old in ("Features", "About"):
        expect(nav.get_by_role("link", name=old, exact=True)).to_have_count(0)
    expect(nav.get_by_role("link", name="How it works", exact=True)).to_have_count(1)
    for group in ("Operations", "Who it's for", "Explore"):
        expect(nav.get_by_role("button", name=group, exact=True)).to_have_count(1)
    expect(page.locator("#capabilities")).to_be_visible()
    expect(page.locator("#workflow")).to_be_visible()
    expect(page.locator("#about")).to_be_visible()
    expect(page.locator(".pm-faq")).to_have_count(0)
    expect(page.locator(".pm-problem")).to_have_count(0)
    expect(page.locator(".pm-endcap")).to_have_count(1)


def test_house_return_to_top_and_developer_attribution(page):
    page.goto(BASE + "/", wait_until="domcontentloaded")
    footer = page.locator("footer.pm-footer")
    credit = footer.get_by_role("link", name="Developed by Kweezi Perez Christopher")
    expect(credit).to_have_attribute("href", "https://kweeziperez.com")
    expect(credit).to_have_attribute("target", "_blank")
    assert footer.locator(".pm-credits").count() == 0
    assert "Photo credits & license" not in footer.inner_text()
    page.evaluate("window.scrollTo({top: 1200, behavior: 'instant'})")
    home = page.get_by_role("button", name="Return to top")
    expect(home).to_be_visible(timeout=6000)
    home.click()
    page.wait_for_function("window.scrollY < 30", timeout=8000)


def test_uganda_legal_context_and_media_attribution_are_available(page):
    page.goto(BASE + "/refund", wait_until="domcontentloaded")
    expect(page.get_by_role("heading", name="Relevant statutory guidance")).to_be_visible()
    expect(page.get_by_text("Security deposits", exact=True)).to_be_visible()
    expect(page.get_by_role("link", name=re.compile("Landlord and Tenant Act, 2022"))).to_have_attribute("target", "_blank")
    page.get_by_role("navigation", name="Other legal pages").get_by_role(
        "link", name="Image licenses").click()
    expect(page).to_have_url(re.compile(r"/image-attributions$"))
    expect(page.get_by_role("heading", name="Image sources & licenses")).to_be_visible()
    assert page.get_by_role("link", name="Creative Commons Attribution-ShareAlike 4.0").count() == 4
    expect(page.get_by_text("Original artwork, no third-party photo license")).to_be_visible()


def test_first_hero_image_is_preloaded_and_typography_is_editorial(page):
    page.goto(BASE + "/", wait_until="domcontentloaded")
    assert page.locator('link[rel="preload"][as="image"][fetchpriority="high"]').count() == 1
    expect(page.locator(".pm-hero-images .pm-slide")).to_have_count(5)
    font = page.locator(".pm-hero h1").evaluate("el => getComputedStyle(el).fontFamily")
    assert "Newsreader" in font


@pytest.mark.parametrize("account,role", [("landlord", "OWNER"), ("tenant-07", "TENANT")])
def test_seeded_demo_logins_open_real_role_scoped_workspace(browser, account, role):
    """Opt-in real browser E2E for a running, explicitly seeded local preview.

    An ordinary unseeded CI preview skips this test rather than mutating a
    developer or CI database behind their back.
    """
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    page = context.new_page()
    try:
        page.goto(BASE + "/login", wait_until="domcontentloaded")
        preview = page.request.get(BASE + "/api/v1/auth/demo-accounts")
        if preview.status != 200 or not preview.json().get("enabled"):
            pytest.skip("Local preview demo must first be seeded by KATS: Demo start")
        assert len(preview.json()["accounts"]) == 31
        expect(page.locator(".pm-demo-owner")).to_be_visible()
        if account == "landlord":
            page.locator(".pm-demo-owner").click()
        else:
            page.locator(".pm-demo-search").fill("Mariam Nankya")
            page.locator(".pm-demo-tenant-list button").first.click()
        expect(page).to_have_url(re.compile(r"/dashboard$"))
        user = page.request.get(BASE + "/api/v1/auth/me")
        assert user.status == 200
        assert user.json()["user"]["role"] == role
        if role == "OWNER":
            summary = page.request.get(BASE + "/api/v1/dashboard")
            assert summary.status == 200
            assert summary.json()["occupied_rooms"] >= 30
        else:
            lease = page.request.get(BASE + "/api/v1/tenant/lease")
            assert lease.status == 200
            assert lease.json()["lease"]["status"] == "ACTIVE"
            assert page.request.get(BASE + "/api/v1/properties").status == 403
    finally:
        context.close()


@pytest.mark.parametrize("width,height", [
    (320, 720), (360, 780), (390, 844), (430, 932),
    (540, 800), (700, 960), (701, 980), (768, 1024),
    (834, 1112), (1024, 768), (1100, 800), (1101, 850),
    (1280, 800), (1440, 900), (1920, 1080), (2560, 1440),
    (568, 320),  # small landscape phone
])
def test_footer_is_balanced_and_accessible_across_screen_sizes(browser, width, height):
    context = browser.new_context(viewport={"width": width, "height": height},
                                  reduced_motion="reduce", device_scale_factor=1)
    page = context.new_page()
    try:
        page.goto(BASE + "/", wait_until="domcontentloaded")
        footer = page.locator("footer.pm-footer")
        expect(footer).to_be_visible()
        expect(footer.locator(".pm-footer-group")).to_have_count(3)
        nav = footer.get_by_role("navigation", name="Footer navigation")
        for heading in ("Overview", "Access", "Legal & trust"):
            expect(nav.get_by_role("heading", name=heading)).to_be_visible()
        expect(nav.get_by_role("link", name="Image licenses")).to_be_visible()
        credit = footer.get_by_role("link", name="Developed by Kweezi Perez Christopher")
        expect(credit).to_have_attribute("href", "https://kweeziperez.com")
        expect(credit).to_have_attribute("target", "_blank")
        metrics = page.evaluate("""() => {
            const measure = q => {
                const r=document.querySelector(q).getBoundingClientRect();
                return {x:r.x,y:r.y,left:r.left,right:r.right,width:r.width,
                        height:r.height,bottom:r.bottom};
            };
            const headings=[...document.querySelectorAll('.pm-footer-group h3')]
                .map(el => el.getBoundingClientRect().top);
            const width=document.documentElement.clientWidth;
            const required=['.pm-footer-body','.pm-footer-brand',
                '.pm-footer-links','.pm-footer-group','.pm-footer-base',
                '.pm-developer-link'];
            const outside=required.flatMap(selector =>
                [...document.querySelectorAll(selector)].filter(el => {
                    const rect=el.getBoundingClientRect();
                    return rect.left < -2 || rect.right > width+2;
                }).map(el => ({selector, text:el.textContent.slice(0,30)})));
            const links=[...document.querySelectorAll('.pm-footer-links a')];
            const clippedLinks=links.filter(el => {
                const rect=el.getBoundingClientRect();
                const parent=el.closest('.pm-footer-group').getBoundingClientRect();
                return rect.right > parent.right+2 || rect.left < parent.left-2;
            }).map(el => el.textContent.trim());
            return {
                width, scrollWidth:document.documentElement.scrollWidth,
                body:measure('.pm-footer-body'), brand:measure('.pm-footer-brand'),
                nav:measure('.pm-footer-links'), legal:measure('.pm-footer-legal'),
                base:measure('.pm-footer-base'), copyright:measure('.pm-footer-base > span'),
                credit:measure('.pm-developer-link'),
                headings, outside, clippedLinks
            };
        }""")
        assert metrics["scrollWidth"] <= metrics["width"]+2, metrics
        assert not metrics["outside"], metrics
        assert not metrics["clippedLinks"], metrics
        assert metrics["nav"]["left"] >= metrics["body"]["left"] - 2, metrics
        assert metrics["nav"]["right"] <= metrics["body"]["right"] + 2, metrics
        # Keep the Overview and Access heading baseline precisely aligned,
        # rather than letting different text lengths shift columns.
        assert abs(metrics["headings"][0] - metrics["headings"][1]) <= 3, metrics
        if width > 700:
            assert abs(metrics["headings"][1] - metrics["headings"][2]) <= 3, metrics
        else:
            assert metrics["legal"]["y"] > metrics["headings"][0], metrics
            assert abs(metrics["credit"]["left"]-metrics["copyright"]["left"]) <= 3, metrics
        if width > 1100:
            assert abs(metrics["brand"]["y"]-metrics["nav"]["y"]) <= 2, metrics
        assert metrics["credit"]["bottom"] <= metrics["base"]["bottom"]+2, metrics
    finally:
        context.close()


@pytest.mark.parametrize("route", ["/", "/request-access", "/login", "/privacy", "/image-attributions"])
@pytest.mark.parametrize("viewport", [
    {"width": 320, "height": 700},
    {"width": 430, "height": 932},
    {"width": 834, "height": 1112},
    {"width": 1920, "height": 1080},
])
def test_responsive_public_routes_keep_content_and_footer_inside_viewport(browser, route, viewport):
    context = browser.new_context(viewport=viewport, reduced_motion="reduce")
    page = context.new_page()
    try:
        page.goto(BASE + route, wait_until="domcontentloaded")
        expect(page.locator("main")).to_be_visible()
        expect(page.locator(".pm-footer-links")).to_be_visible()
        result = page.evaluate("""() => {
            const width=document.documentElement.clientWidth;
            const selectors=['.pm-header-inner','.pm-container','.pm-hero-copy',
                '.pm-feature-card','.pm-request-layout','.pm-contact-form',
                '.pm-page-hero-inner','.pm-legal-layout','.pm-legal-body',
                '.pm-login-layout','.pm-login-card','.pm-public-demo-pane',
                '.pm-footer-body','.pm-footer-base'];
            const escaped=selectors.flatMap(selector =>
                [...document.querySelectorAll(selector)].filter(el => {
                    const r=el.getBoundingClientRect();
                    const style=getComputedStyle(el);
                    return style.display !== 'none' && r.width > 0 &&
                        (r.left < -2 || r.right > width+2);
                }).map(el => selector));
            return {width,scrollWidth:document.documentElement.scrollWidth,escaped};
        }""")
        assert result["scrollWidth"] <= result["width"]+2, (route,viewport,result)
        assert not result["escaped"], (route,viewport,result)
    finally:
        context.close()


@pytest.mark.parametrize("width,height", [
    (320, 720), (390, 844), (768, 1024), (1024, 768), (1440, 900),
])
@pytest.mark.parametrize("role", ["OWNER", "TENANT"])
def test_real_role_workspaces_fit_narrow_and_wide_screens(browser, width, height, role):
    """Exercise actual logged-in UI with disposable demo rows, when available."""
    context = browser.new_context(viewport={"width": width, "height": height},
                                  reduced_motion="reduce", device_scale_factor=1)
    page = context.new_page()
    try:
        page.goto(BASE + "/login", wait_until="domcontentloaded")
        result = page.request.get(BASE + "/api/v1/auth/demo-accounts")
        if result.status != 200 or not result.json().get("enabled"):
            pytest.skip("Only exercises real authenticated screens with isolated demo seeding")
        # React fetches the account list after mount. Mobile widths keep
        # optional demo shortcuts in a disclosure so sign-in fits on screen.
        if width <= 760:
            page.locator(".pm-demo-disclosure > summary").click()
        expect(page.locator(".pm-demo-owner")).to_be_visible(timeout=15000)
        if role == "OWNER":
            page.locator(".pm-demo-owner").click()
        else:
            page.locator(".pm-demo-search").fill("Sarah Namusoke")
            page.locator(".pm-demo-tenant-list button").first.click()
        expect(page).to_have_url(re.compile(r"/dashboard$"), timeout=15000)
        for route in ("/dashboard", "/invoices", "/maintenance"):
            page.goto(BASE + route, wait_until="domcontentloaded")
            expect(page.locator("main.portal-content")).to_be_visible()
            result = page.evaluate("""() => {
                const width=document.documentElement.clientWidth;
                const selectors=['.portal','.portal-main','.portal-content',
                    '.portal-content .page','.page-head','.record-toolbar',
                    '.pagination-controls','.module-card','.stat',
                    '.data-table-wrap','.mobile-nav'];
                const escaped=selectors.flatMap(selector =>
                    [...document.querySelectorAll(selector)].filter(el => {
                        const rect=el.getBoundingClientRect();
                        const style=getComputedStyle(el);
                        return style.display !== 'none' && rect.width > 0 &&
                            (rect.left < -2 || rect.right > width+2);
                    }).map(el => selector));
                return {width,scrollWidth:document.documentElement.scrollWidth,escaped};
            }""")
            assert result["scrollWidth"] <= result["width"]+2, (role,route,width,result)
            assert not result["escaped"], (role,route,width,result)
            if width <= 800:
                expect(page.locator(".mobile-nav")).to_be_visible()
    finally:
        context.close()


@pytest.mark.parametrize("width,height", [
    (390, 844), (430, 932), (768, 1024),
    (1024, 768), (1365, 768), (1440, 900)
])
@pytest.mark.parametrize("route,form_selector", [
    ("/request-access", ".pm-request-page .pm-contact-form form"),
    ("/login", ".pm-login-card form"),
])
def test_primary_conversion_forms_fit_typical_viewport_without_content_clipping(
    browser, width, height, route, form_selector
):
    """Compact primary forms should fit; tiny/zoomed/keyboard layouts retain scrolling."""
    context = browser.new_context(viewport={"width":width,"height":height},
                                  reduced_motion="reduce")
    page = context.new_page()
    try:
        page.goto(BASE+route, wait_until="domcontentloaded")
        expect(page.locator(form_selector)).to_be_visible()
        measurements = page.evaluate("""selector => {
            const form=document.querySelector(selector).getBoundingClientRect();
            const header=document.querySelector('.pm-header').getBoundingClientRect();
            const footer=document.querySelector('.pm-footer').getBoundingClientRect();
            const main=document.querySelector('main').getBoundingClientRect();
            const width=document.documentElement.clientWidth;
            return {formTop:form.top,formBottom:form.bottom,
                    headerBottom:header.bottom,footerTop:footer.top,
                    mainBottom:main.bottom,viewportHeight:innerHeight,
                    width,scrollWidth:document.documentElement.scrollWidth};
        }""",form_selector)
        assert measurements["scrollWidth"] <= measurements["width"]+2, (route,width,measurements)
        assert measurements["formTop"] >= measurements["headerBottom"]-4, (route,width,measurements)
        assert measurements["formBottom"] <= height+3, (route,width,measurements)
        # The request page has no separate hero, and the user only needs
        # to scroll to visit the footer, not to finish entering required fields.
        if route == "/request-access":
            assert measurements["footerTop"] >= height-3, measurements
            assert page.locator(".pm-request-page .pm-page-hero").count() == 0
    finally:
        context.close()


@pytest.mark.parametrize("width,height", [
    (320,720),(390,844),(768,1024),(1024,768),(1440,900),(1920,1080)
])
def test_footer_background_is_subtle_and_legal_links_are_two_columns(browser,width,height):
    context = browser.new_context(viewport={"width":width,"height":height},
                                  reduced_motion="reduce")
    page=context.new_page()
    try:
        page.goto(BASE+"/",wait_until="domcontentloaded")
        footer=page.locator("footer.pm-footer")
        footer.scroll_into_view_if_needed()
        expect(footer).to_have_class(re.compile(r"has-photo"))
        expect(footer.get_by_role("navigation", name="Footer navigation")).to_be_visible()
        result=page.evaluate("""() => {
            const footer=document.querySelector('footer.pm-footer');
            const legal=footer.querySelector('.pm-footer-legal');
            const styles=getComputedStyle(legal);
            const photo=getComputedStyle(footer,'::before');
            const links=[...legal.querySelectorAll('a')].map(n=>n.getBoundingClientRect());
            return {columns:styles.gridTemplateColumns.split(' ').filter(Boolean).length,
                background:photo.backgroundImage, opacity:photo.opacity,
                width:document.documentElement.clientWidth,
                escaped:links.some(r=>r.left < -2 || r.right > innerWidth+2)};
        }""")
        assert result["columns"] == 2, (width,result)
        assert "wikimedia.org" in result["background"], result
        assert not result["escaped"], (width,result)
        expect(footer.get_by_role("link",name="Image licenses")).to_be_visible()
    finally:
        context.close()


def test_small_landscape_keeps_complete_form_reachable_without_hidden_inputs(browser):
    context=browser.new_context(viewport={"width":568,"height":320},
                                reduced_motion="reduce")
    page=context.new_page()
    try:
        for route, selector in (
            ("/request-access",".pm-request-page form"),
            ("/login",".pm-login-card form")
        ):
            page.goto(BASE+route,wait_until="domcontentloaded")
            form=page.locator(selector)
            expect(form).to_be_visible()
            bottom=form.locator('button[type="submit"]') if route=="/request-access" else form.get_by_role("button",name="Sign in securely")
            bottom.scroll_into_view_if_needed()
            expect(bottom).to_be_in_viewport()
            assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth + 2")
    finally:
        context.close()


@pytest.mark.parametrize("role,expected", [
    ("OWNER",5),("TENANT",4),
])
@pytest.mark.parametrize("width,height",[(390,844),(640,900),(768,1024),(1024,768),(1280,800)])
def test_live_account_analytics_render_without_blanks(browser,role,expected,width,height):
    context=browser.new_context(viewport={"width":width,"height":height},
                                reduced_motion="reduce")
    page=context.new_page()
    try:
        page.goto(BASE+"/login",wait_until="domcontentloaded")
        response=page.request.get(BASE+"/api/v1/auth/demo-accounts")
        if response.status!=200 or not response.json().get("enabled"):
            pytest.skip("Requires fully seeded loopback demo")
        if width<=760:
            page.locator(".pm-demo-disclosure > summary").click()
        expect(page.locator(".pm-demo-owner")).to_be_visible(timeout=15000)
        if role=="OWNER":
            page.locator(".pm-demo-owner").click()
        else:
            page.locator(".pm-demo-search").fill("Sarah Namusoke")
            page.locator(".pm-demo-tenant-list button").first.click()
        expect(page).to_have_url(re.compile(r"/dashboard$"),timeout=15000)
        cards=page.locator(".kats-chart-card")
        # Two decision-critical charts render by default. Details use
        # progressive disclosure and do not perform hidden API requests.
        expect(cards).to_have_count(2, timeout=15000)
        disclosure = page.locator("details.kats-analytics-disclosure > summary")
        expect(disclosure).to_have_count(1)
        disclosure.click()
        expect(cards).to_have_count(expected, timeout=15000)
        expect(page.locator(".kats-chart-skeleton")).to_have_count(0,timeout=20000)
        assert page.locator(".kats-fatal-page").count()==0
        assert page.locator(".kats-chart-feedback[role='alert']").count()==0
        # A new verified-settlement chart may correctly render an empty state
        # when the disposable demo has no trusted settlement timestamps.
        charts_or_empty = page.locator(
            ".kats-recharts-frame .recharts-wrapper > svg.recharts-surface, .kats-chart-zero"
        )
        assert charts_or_empty.count() >= expected
        metrics=page.evaluate("""() => ({
          client:document.documentElement.clientWidth,
          scroll:document.documentElement.scrollWidth,
          chartWidths:[...document.querySelectorAll('.kats-chart-card')]
             .map(el=>({left:el.getBoundingClientRect().left,right:el.getBoundingClientRect().right}))
        })""")
        assert metrics["scroll"]<=metrics["client"]+2,metrics
        assert all(0<=r["left"] and r["right"]<=width+2 for r in metrics["chartWidths"]),metrics
    finally:
        context.close()


@pytest.mark.parametrize("role", ["OWNER", "TENANT"])
def test_live_chart_geometry_and_mode_switches(browser, role):
    """Real Chromium SVG geometry and interactive chart-mode regression."""
    context = browser.new_context(viewport={"width": 1280, "height": 850},
                                  reduced_motion="reduce")
    page = context.new_page()
    try:
        page.goto(BASE + "/login", wait_until="domcontentloaded")
        probe = page.request.get(BASE + "/api/v1/auth/demo-accounts")
        if probe.status != 200 or not probe.json().get("enabled"):
            pytest.skip("Requires the isolated seeded local demo")
        expect(page.locator(".pm-demo-owner")).to_be_visible(timeout=15000)
        if role == "OWNER":
            page.locator(".pm-demo-owner").click()
        else:
            page.locator(".pm-demo-search").fill("Sarah Namusoke")
            page.locator(".pm-demo-tenant-list button").first.click()
        expect(page).to_have_url(re.compile(r"/dashboard$"), timeout=15000)
        # Lazy dashboard mounts asynchronously. An absent skeleton before mount
        # is NOT proof that the chart has finished rendering.
        expect(page.locator(".kats-chart-card")).to_have_count(2, timeout=20000)
        page.locator("details.kats-analytics-disclosure > summary").click()
        expect(page.locator(".kats-chart-card")).to_have_count(
            5 if role == "OWNER" else 4, timeout=20000)
        expect(page.locator(".kats-chart-skeleton")).to_have_count(0, timeout=20000)
        assert page.locator(".kats-chart-feedback[role='alert']").count() == 0
        # The charts sit below the fold; scroll them into view so that
        # browser geometry, not Playwright SVG "visibility" heuristics, is measured.
        page.evaluate("""() => document.querySelector(
          '.kats-recharts-frame')?.scrollIntoView({block:'center'})""")
        actual = page.evaluate("""() => [...document.querySelectorAll(
          '.kats-recharts-frame .recharts-wrapper > svg.recharts-surface')].map(svg => {
          const r = svg.getBoundingClientRect();
          const frame = svg.closest('.kats-recharts-frame');
          const f = frame.getBoundingClientRect();
          const css = getComputedStyle(svg);
          return {width:r.width, height:r.height, frameWidth:f.width,
            frameHeight:f.height, display:css.display, visibility:css.visibility};
        })""")
        assert len(actual) >= 3, (role, actual)
        assert all(x["width"] >= 170 and x["height"] >= 200 and
                   x["frameWidth"] >= 170 and x["frameHeight"] >= 200 and
                   x["display"] != "none" and x["visibility"] != "hidden"
                   for x in actual), (role, actual)

        if role == "OWNER":
            panel = page.locator(".kats-chart-card").filter(
                has_text="Invoicing and verified collections")
            expect(panel.locator(".recharts-line-curve")).to_have_count(2)
            panel.locator(".kats-chart-controls select").first.select_option("compare")
            expect(panel.locator(".recharts-bar-rectangles").first).to_be_visible()
            performance = page.locator(".kats-chart-card").filter(
                has_text="Property performance by metric")
            expect(performance.locator(".recharts-bar-rectangles").first).to_be_visible()
        else:
            status = page.locator(".kats-chart-card").filter(has_text="Invoice payment status")
            status.locator(".kats-chart-controls select").first.select_option("pie")
            assert status.locator(".recharts-pie-sector").count() >= 1
            balance = page.locator(".kats-chart-card").filter(
                has_text="Current outstanding debt by selected billing period")
            assert balance.locator(".recharts-line-curve").count() >= 1
    finally:
        context.close()


def test_unrecognized_route_shows_visible_404_instead_of_blank_or_redirect(page):
    page.goto(BASE+"/this-route-does-not-exist",wait_until="domcontentloaded")
    expect(page.get_by_role("heading",name="This page doesn’t exist.")).to_be_visible()
    expect(page.get_by_role("link",name="Homepage")).to_be_visible()


@pytest.mark.parametrize("role,routes", [
    ("OWNER",["dashboard","properties","buildings","floors","rooms",
        "room-placement","portfolio-editor","tenants","leases","proration",
        "invoices","payments","utilities","maintenance","maintenance-aging",
        "assets","arrears","finance-health","journal-control","preventive-maintenance",
        "disputes","expenses","expense-approvals","reports","trends",
        "statements","receipts","mobile-money","efris","inspections",
        "renewals","deposits","work-orders","documents","notifications",
        "privacy-requests","security","settings","users","invitations",
        "permissions","legal","audit","inquiries","assignments"]),
    ("TENANT",["dashboard","invoices","payments","utilities","statements",
        "receipts","deposits","maintenance","disputes","inspections",
        "documents","mobile-money","notifications","privacy-requests","security"]),
])
def test_each_account_route_shows_visible_content(browser,role,routes):
    context=browser.new_context(viewport={"width":1280,"height":850},
                                reduced_motion="reduce")
    page=context.new_page()
    exceptions=[]
    page.on("pageerror",lambda error: exceptions.append(str(error)))
    try:
        page.goto(BASE+"/login",wait_until="domcontentloaded")
        response=page.request.get(BASE+"/api/v1/auth/demo-accounts")
        if response.status!=200 or not response.json().get("enabled"):
            pytest.skip("Requires fully seeded loopback demo")
        expect(page.locator(".pm-demo-owner")).to_be_visible(timeout=15000)
        if role=="OWNER":
            page.locator(".pm-demo-owner").click()
        else:
            page.locator(".pm-demo-search").fill("Sarah Namusoke")
            page.locator(".pm-demo-tenant-list button").first.click()
        expect(page).to_have_url(re.compile(r"/dashboard$"),timeout=15000)
        for route in routes:
            page.goto(BASE+"/"+route,wait_until="domcontentloaded")
            main=page.locator("main.portal-content")
            expect(main).to_be_visible(timeout=15000)
            try:
                expect(main.locator(".page")).to_be_visible(timeout=6000)
            except AssertionError as exc:
                details=page.locator(".kats-fatal-page").all_inner_texts()
                raise AssertionError(
                    f"Blank account route {role}:{route}; errors={exceptions[-4:]}; fallback={details}"
                ) from exc
            assert len(main.inner_text().strip())>=5,(role,route)
            assert page.locator(".kats-fatal-page").count()==0,(role,route)
    finally:
        context.close()


@pytest.mark.parametrize("device", [
    {"name": "Android-small", "width": 360, "height": 780, "dpr": 3},
    {"name": "Android-large", "width": 412, "height": 915, "dpr": 2.6},
    {"name": "iPhone-viewport", "width": 390, "height": 844, "dpr": 3},
    {"name": "tablet", "width": 768, "height": 1024, "dpr": 2},
])
@pytest.mark.parametrize("role,expected", [("OWNER", 5), ("TENANT", 4)])
def test_recharts_touch_device_emulation(browser, device, role, expected):
    """Automated Chromium touch emulation is NOT physical Android/iOS UAT."""
    context = browser.new_context(
        viewport={"width": device["width"], "height": device["height"]},
        device_scale_factor=device["dpr"], is_mobile=True, has_touch=True,
        reduced_motion="reduce",
    )
    page = context.new_page()
    failures = []
    page.on("pageerror", lambda error: failures.append(str(error)))
    try:
        page.goto(BASE + "/login", wait_until="domcontentloaded")
        response = page.request.get(BASE + "/api/v1/auth/demo-accounts")
        if response.status != 200 or not response.json().get("enabled"):
            pytest.skip("Requires disposable local seeded accounts")
        # The local-demo panel starts closed only below 761px. Never toggle
        # based on an async child button that has not finished rendering.
        if device["width"] <= 760:
            page.locator(".pm-demo-disclosure > summary").click()
        expect(page.locator(".pm-demo-owner")).to_be_visible(timeout=15000)
        if role == "OWNER":
            page.locator(".pm-demo-owner").click()
        else:
            page.locator(".pm-demo-search").fill("Sarah Namusoke")
            page.locator(".pm-demo-tenant-list button").first.click()
        expect(page).to_have_url(re.compile(r"/dashboard$"), timeout=15000)
        # Auth/me intentionally returns 401 before login. Observe console
        # errors only after a successful authenticated transition.
        page.on("console", lambda message: failures.append(message.text)
                if message.type == "error" else None)
        charts = page.locator(".kats-chart-card")
        expect(charts).to_have_count(2, timeout=15000)
        page.locator("details.kats-analytics-disclosure > summary").click()
        expect(charts).to_have_count(expected, timeout=15000)
        expect(page.locator(".kats-chart-skeleton")).to_have_count(0, timeout=20000)
        expect(page.locator(".kats-chart-feedback[role='alert']")).to_have_count(0)
        rendered = page.locator(".recharts-responsive-container, .kats-chart-zero")
        assert rendered.count() >= expected, (
            f"Missing Recharts surfaces/declared empty states: {device['name']} {role}"
        )
        dimensions = page.evaluate("""() => ({
            viewport:document.documentElement.clientWidth,
            page:document.documentElement.scrollWidth,
            charts:[...document.querySelectorAll('.kats-chart-card')]
              .map(el=>({left:el.getBoundingClientRect().left,
                        right:el.getBoundingClientRect().right,
                        height:el.getBoundingClientRect().height}))
        })""")
        assert dimensions["page"] <= dimensions["viewport"] + 2, dimensions
        assert all(0 <= item["left"] and item["right"] <= dimensions["viewport"] + 2
                   and item["height"] > 60 for item in dimensions["charts"]), dimensions
        assert not failures, f"Touch emulation console/page errors on {device['name']}: {failures}"
    finally:
        context.close()


def test_local_demo_logins_reappear_after_transient_flask_connection_failure(page):
    """A temporary Vite->Flask outage cannot hide already seeded logins forever."""
    attempts = {"count": 0}

    def demo_request(route):
        attempts["count"] += 1
        if attempts["count"] == 1:
            route.abort("failed")
        else:
            route.continue_()

    page.route("**/api/v1/auth/demo-accounts", demo_request)
    page.goto(BASE + "/login", wait_until="domcontentloaded")
    expect(page.locator(".pm-demo-status-pane")).to_be_visible(timeout=7000)
    expect(page.locator(".pm-demo-owner")).to_be_visible(timeout=18000)
    assert attempts["count"] >= 2
    expect(page.locator(".pm-demo-status-pane")).to_have_count(0)


@pytest.mark.parametrize("role", ["OWNER", "TENANT"])
def test_presentation_reporting_filter_exports_and_authorized_drilldown(browser, role):
    """True browser acceptance: unified periods, role scoped records and downloads."""
    context = browser.new_context(viewport={"width": 1200, "height": 900},
                                  reduced_motion="reduce")
    page = context.new_page()
    try:
        page.goto(BASE + "/login", wait_until="domcontentloaded")
        probe = page.request.get(BASE + "/api/v1/auth/demo-accounts")
        if probe.status != 200 or not probe.json().get("enabled"):
            pytest.skip("Requires isolated fictional local demo")
        expect(page.locator(".pm-demo-owner")).to_be_visible(timeout=15000)
        if role == "OWNER":
            page.locator(".pm-demo-owner").click()
        else:
            page.locator(".pm-demo-search").fill("Sarah Namusoke")
            page.locator(".pm-demo-tenant-list button").first.click()
        expect(page).to_have_url(re.compile(r"/dashboard$"), timeout=15000)
        summary = page.locator(".kats-period-panel")
        expect(summary).to_have_count(1, timeout=20000)
        expect(summary.locator(".kats-period-metrics .stat")).to_have_count(3, timeout=15000)
        expect(summary.locator(".kats-chart-skeleton")).to_have_count(0, timeout=20000)
        summary.locator(".kats-period-controls select").first.select_option("3")
        expect(summary.locator(".kats-period-metrics .stat")).to_have_count(3, timeout=20000)
        expect(summary.get_by_text("Report generated:", exact=False)).to_be_visible()
        report = summary.get_by_role("link", name="Export Excel + charts")
        assert "months=3" in report.get_attribute("href")
        assert "end_month=" in report.get_attribute("href")
        response = page.request.get(BASE + report.get_attribute("href"))
        assert response.status == 200
        assert response.body().startswith(b"PK")
        if role == "OWNER":
            card = page.locator(".kats-chart-card").filter(has_text="Portfolio occupancy")
        else:
            card = page.locator(".kats-chart-card").filter(has_text="Invoice payment status")
        expect(card).to_be_visible()
        card.get_by_role("button", name="View underlying records").click()
        expect(card.locator(".kats-drill-results")).to_be_visible(timeout=15000)
        assert card.locator(".kats-drill-results [role='alert']").count() == 0
    finally:
        context.close()

@pytest.mark.parametrize("role", ["OWNER", "TENANT"])
def test_workspace_command_palette_and_collapsible_navigation(browser, role):
    """Actual Chromium: one shortcut, accessible dialog, role-filtered routes and no tour."""
    context = browser.new_context(viewport={"width": 1280, "height": 860},
                                  reduced_motion="reduce")
    page = context.new_page()
    try:
        page.goto(BASE + "/login", wait_until="domcontentloaded")
        probe = page.request.get(BASE + "/api/v1/auth/demo-accounts")
        if probe.status != 200 or not probe.json().get("enabled"):
            pytest.skip("Requires the isolated fictional demo")
        expect(page.locator(".pm-demo-owner")).to_be_visible(timeout=15000)
        if role == "OWNER":
            page.locator(".pm-demo-owner").click()
        else:
            page.locator(".pm-demo-search").fill("Sarah Namusoke")
            page.locator(".pm-demo-tenant-list button").first.click()
        expect(page).to_have_url(re.compile(r"/dashboard$"), timeout=15000)
        assert page.locator(".kats-presentation-tour").count() == 0
        # Protected dashboard and its lazy children may mount a tick after URL navigation.
        expect(page.locator(".kats-dash-hero")).to_have_count(1, timeout=15000)
        expect(page.locator(".kats-chart-card")).to_have_count(2, timeout=20000)
        expect(page.get_by_role("button", name="Search pages, records and quick actions")).to_be_visible()
        page.keyboard.press("Control+k")
        dialog = page.get_by_role("dialog", name="Quick actions and authorized workspace search")
        expect(dialog).to_be_visible()
        expect(dialog.get_by_role("searchbox", name="Search authorized pages and records")).to_be_focused()
        dialog.get_by_role("searchbox").fill("invoice")
        expect(dialog.get_by_role("button", name="Invoices")).to_be_visible(timeout=15000)
        page.keyboard.press("Escape")
        expect(dialog).to_have_count(0)
        # Expanded route groups reveal *icon-labeled* permitted children.
        if role == "OWNER":
            page.get_by_role("button", name="Finance", exact=True).click()
            finance = page.locator(".kats-nav-group").filter(has_text="Finance")
            expect(finance.get_by_role("link", name="Invoices")).to_be_visible()
            assert finance.locator(".kats-nav-child svg").count() >= 2
        else:
            page.get_by_role("button", name="Rent & payments", exact=True).click()
            rent = page.locator(".kats-nav-group").filter(has_text="Rent & payments")
            expect(rent.get_by_role("link", name="Invoices")).to_be_visible()
            assert rent.locator(".kats-nav-child svg").count() >= 2
        page.keyboard.press("Control+k")
        expect(dialog).to_be_visible()
        dialog.get_by_role("button", name="Invoices", exact=True).click()
        expect(page).to_have_url(re.compile(r"/invoices$"), timeout=15000)
    finally:
        context.close()


def test_owner_dashboard_frosted_surfaces_and_send_motion(browser):
    context = browser.new_context(viewport={"width": 1280, "height": 860},
                                  reduced_motion="no-preference")
    page = context.new_page()
    try:
        page.goto(BASE + "/login", wait_until="domcontentloaded")
        probe = page.request.get(BASE + "/api/v1/auth/demo-accounts")
        if probe.status != 200 or not probe.json().get("enabled"):
            pytest.skip("Requires isolated fictional demo")
        expect(page.locator(".pm-demo-owner")).to_be_visible(timeout=15000)
        page.locator(".pm-demo-owner").click()
        expect(page).to_have_url(re.compile(r"/dashboard$"), timeout=15000)
        cta = page.get_by_role("link", name="View reports")
        expect(cta).to_be_visible()
        assert page.locator(".kats-victory-win").count() == 1
        cta.hover()
        effect = cta.evaluate("""el => ({
          label: getComputedStyle(el.querySelector('.kats-victory-win')).opacity,
          animation: getComputedStyle(el.querySelector('.kats-victory-send svg')).animationName
        })""")
        assert effect["animation"] == "kats-send-flight"
        assert float(effect["label"]) >= 0, effect
        card = page.locator(".kats-dash-steps .kats-action-card").first
        css = card.evaluate("""el => ({
          blur: getComputedStyle(el).backdropFilter,
          background: getComputedStyle(el).backgroundColor
        })""")
        assert "blur(" in css["blur"], css
        # The spotlight switched from dark navy to light frosted blue.
        # Never inherit white income figures or pale labels from old hero CSS.
        spotlight = page.locator(".kats-spotlight-feature")
        expect(spotlight).to_be_visible()
        colors = spotlight.evaluate("""el => ({
          amount: getComputedStyle(el.querySelector(':scope > strong')).color,
          label: getComputedStyle(el.querySelector('.kats-overview-label')).color,
          notes: getComputedStyle(el.querySelector('.kats-meter-notes')).color
        })""")
        assert colors["amount"] == "rgb(11, 27, 61)", colors
        assert colors["label"] == "rgb(21, 91, 128)", colors
        assert colors["notes"] == "rgb(54, 85, 110)", colors
        expect(page.locator("details.kats-summary-disclosure")).to_have_count(1)
        expect(page.locator("details.kats-analytics-disclosure")).to_have_count(1)
        response = page.request.get(BASE + "/manifest.webmanifest")
        assert response.status == 200
        assert response.json()["start_url"] == "/dashboard"
        assert response.json()["display"] == "standalone"
    finally:
        context.close()

@pytest.mark.parametrize("width,height", [(1440,900),(1024,768),(390,844)])
def test_public_floating_mega_navigation_and_halftone(browser, width, height):
    """Full-width desktop context, accessible compact drawer and physical CSS blur."""
    context = browser.new_context(viewport={"width":width,"height":height},
                                  reduced_motion="reduce")
    page = context.new_page()
    try:
        page.goto(BASE + "/", wait_until="domcontentloaded")
        header = page.locator(".pm-floating-shell")
        expect(header).to_be_visible(timeout=15000)
        css = header.evaluate("""el => {
          const value=getComputedStyle(el);
          const photo=getComputedStyle(document.querySelector('.pm-hero-images'),'::after');
          return {blur:value.backdropFilter, radius:value.borderRadius,
            padding:value.paddingTop, halftone:photo.backgroundImage};
        }""")
        assert "blur(" in css["blur"], css
        assert css["padding"] == "8px", css
        assert "radial-gradient" in css["halftone"], css
        expect(page.get_by_role("heading", name="KATS Property Management")).to_be_visible()
        expect(page.get_by_role("heading", name=re.compile("Less chasing"))).to_have_count(1)
        if width > 1100:
            page.get_by_role("button", name="Operations", exact=True).click()
            menu = page.locator(".pm-mega-panel")
            expect(menu).to_be_visible()
            columns=menu.locator(".pm-mega-columns > *")
            expect(columns).to_have_count(4)
            assert menu.locator(".pm-mega-link-icon svg").count() >= 6
            shellBox=header.bounding_box()
            menuBox=menu.bounding_box()
            assert abs(shellBox["width"]-menuBox["width"]) < 3, (shellBox,menuBox)
            menu.get_by_role("link", name=re.compile("Rent & verified payments")).hover()
            expect(menu.locator(".pm-mega-support strong")).to_have_text(
                "Rent & verified payments")
            photo = menu.locator(".pm-mega-support-photo img")
            expect(photo).to_have_attribute("src", re.compile(r"https://(?:thumb|upload)\.wikimedia\.org/"))
            expect(photo).to_have_attribute("alt", re.compile("illustrative photography"))
            assert menu.locator(".pm-mega-support-art, .pm-mega-support-orbit").count() == 0
            border = header.evaluate("""el => getComputedStyle(el).borderTopColor""")
            assert border == "rgba(226, 240, 249, 0.17)", border
            page.keyboard.press("Escape")
            expect(menu).to_have_count(0)
        else:
            page.get_by_role("button", name="Open navigation").click()
            expect(page.get_by_role("navigation", name="Main navigation")).to_be_visible()
            page.get_by_role("button", name="Operations", exact=True).click()
            menu=page.locator(".pm-mega-panel")
            expect(menu).to_be_visible()
            expect(menu.get_by_role("link", name=re.compile("Rent & verified payments"))).to_be_visible()
            assert page.evaluate("""() => document.documentElement.scrollWidth <=
              document.documentElement.clientWidth + 2""")
            page.keyboard.press("Escape")
            expect(menu).to_have_count(0)
    finally:
        context.close()


def test_manual_update_check_exposes_status_without_reloading_in_development(page):
    """Loopback dev builds have no deploy marker; never pretend an update exists."""
    page.goto(BASE + "/",wait_until="domcontentloaded")
    page.get_by_role("button", name="Explore", exact=True).click()
    menu=page.locator(".pm-mega-panel")
    menu.get_by_role("button", name="Check for app updates").click()
    notice=page.locator(".kats-update-notice[role='status']")
    expect(notice).to_be_visible(timeout=5000)
    expect(notice).to_contain_text("Update checks are available in deployed builds.")
    assert page.get_by_role("button", name="Get new update").count()==0


def test_seeded_owner_records_and_downloads_advance(page):
    """Exercise the normal payment workspace only on an opted-in synthetic preview."""
    if os.environ.get("KATS_PREVIEW_MODE") != "1":
        pytest.skip("Requires isolated fictional SQLite demo")
    from uuid import uuid4
    page.goto(BASE + "/login")
    page.locator(".pm-demo-owner").click()
    expect(page).to_have_url(re.compile(r"/dashboard$"), timeout=15000)
    page.goto(BASE + "/payments")
    panel = page.locator("details").filter(has_text="Advance rent and unapplied balances")
    panel.locator("summary").click()
    lease = panel.locator("select[name=lease_id]")
    lease.locator("option").nth(1).wait_for(state="attached")
    lease.select_option(index=1)
    reference = "browser-advance-" + uuid4().hex
    panel.get_by_label("Amount in UGX").fill("1500000")
    panel.get_by_label("Cash voucher or bank reference").fill(reference)
    panel.get_by_role("button", name="Record advance").click()
    receipt = panel.locator("article").filter(has_text=reference)
    expect(receipt).to_contain_text("PENDING")
    expect(receipt.get_by_role("button", name="Approve receipt")).to_have_count(0)
    link = receipt.get_by_role("link", name="Download advance receipt")
    response = page.request.get(BASE + link.get_attribute("href"))
    assert response.ok and response.body().startswith(b"%PDF")


def test_built_pwa_installability_offline_relaunch_and_reconnect(browser):
    """Exercise the built worker. Vite's development server intentionally has none."""
    from contextlib import closing
    from pathlib import Path
    import socket
    import subprocess
    import time
    from urllib.request import urlopen

    frontend = Path(__file__).resolve().parents[1] / "frontend"
    if not (frontend / "dist/sw.js").exists():
        pytest.skip("Build the production frontend before testing its worker")
    with closing(socket.socket()) as port_socket:
        port_socket.bind(("127.0.0.1", 0))
        port = port_socket.getsockname()[1]
    origin = f"http://127.0.0.1:{port}"
    preview = subprocess.Popen(
        ["node", "node_modules/vite/bin/vite.js", "preview", "--host", "127.0.0.1",
         "--port", str(port), "--strictPort"], cwd=frontend)
    context = browser.new_context()
    try:
        for _ in range(60):
            try:
                with urlopen(origin + "/sw.js", timeout=1) as response:
                    assert b"__SHELL_HASH__" not in response.read()
                break
            except OSError:
                time.sleep(0.25)
        else:
            pytest.fail("Built PWA preview failed to start")
        page = context.new_page()
        page.goto(origin + "/login", wait_until="domcontentloaded")
        page.wait_for_function("!!navigator.serviceWorker.controller", timeout=30000)
        session = context.new_cdp_session(page)
        assert session.send("Page.getAppManifest")["errors"] == []
        assert session.send("Page.getInstallabilityErrors")["installabilityErrors"] == []
        await_paths = """async () => {
          const keys = await caches.keys();
          const cache = await caches.open(keys.find(k => k.startsWith('kats-static-')));
          return (await cache.keys()).map(r => new URL(r.url).pathname).sort();
        }"""
        page.evaluate("fetch('/api/v1/auth/me', {cache:'no-store'}).then(r => r.text())")
        assert page.evaluate(await_paths) == ["/offline-reconnect.js", "/offline.html"]
        context.set_offline(True)
        page.close()
        page = context.new_page()
        route = origin + "/login?source=pwa-test"
        page.goto(route, wait_until="domcontentloaded")
        expect(page.get_by_role("heading", name="You're offline.")).to_be_visible()
        assert page.url == route
        assert page.evaluate("""async () => {
          try { await fetch('/api/v1/auth/me', {cache:'no-store'}); return false; }
          catch { return true; }
        }""")
        context.set_offline(False)
        page.wait_for_selector("#root")
        assert page.url == route
        assert page.evaluate(await_paths) == ["/offline-reconnect.js", "/offline.html"]
    finally:
        context.close()
        preview.terminate()
        preview.wait(timeout=10)


@pytest.mark.parametrize("role", ["OWNER", "TENANT"])
def test_shared_install_control_opens_role_dashboard(page, role):
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(BASE + "/login")
    page.locator(".pm-demo-disclosure > summary").click()
    expect(page.locator(".pm-demo-owner")).to_be_visible(timeout=15000)
    # Simulate browser eligibility while the user is still on the login page.
    page.evaluate("""() => {
      const event = new Event('beforeinstallprompt', {cancelable: true});
      event.prompt = async () => { window.installPromptCalls = (window.installPromptCalls || 0) + 1; };
      event.userChoice = Promise.resolve({outcome: 'dismissed'});
      window.dispatchEvent(event);
    }""")
    if role == "OWNER":
        page.locator(".pm-demo-owner").click()
    else:
        page.locator(".pm-demo-search").fill("Sarah Namusoke")
        page.locator(".pm-demo-tenant-list button").first.click()
    expect(page).to_have_url(re.compile(r"/dashboard$"), timeout=15000)
    button = page.get_by_role("button", name="Install app", exact=True)
    expect(button).to_be_visible()
    button.click()
    assert page.evaluate("window.installPromptCalls") == 1
    page.goto(BASE + "/dashboard")
    dashboard = ".kats-tenant-dashboard" if role == "TENANT" else "#kats-owner-next"
    expect(page.locator(dashboard)).to_be_visible(timeout=15000)
    if role == "TENANT":
        assert page.request.get(BASE + "/api/v1/audit").status == 403


def test_incoming_owner_notification_sound_and_inbox(browser):
    """Local synthetic live-browser alert: no email, real data or push provider."""
    from uuid import uuid4
    context = browser.new_context(viewport={"width": 1280, "height": 820})
    page = context.new_page()
    try:
        page.goto(BASE + "/login", wait_until="domcontentloaded")
        demo = page.request.get(BASE + "/api/v1/auth/demo-accounts")
        if demo.status != 200 or not demo.json().get("enabled"):
            pytest.skip("Requires the explicitly seeded local synthetic demo")
        with page.expect_response(lambda r:
                "/api/v1/notifications/summary" in r.url and r.status == 200):
            page.locator(".pm-demo-owner").click()
        expect(page).to_have_url(re.compile(r"/dashboard$"))
        page.wait_for_timeout(250)  # Allow initial unread snapshot to become the silent baseline.
        expect(page.locator(".kats-notification-center")
               .get_by_role("link", name=re.compile("Notifications"))).to_be_visible()
        expect(page.get_by_role("button", name="Enable notification sound")).to_be_visible()
        page.get_by_role("button", name="Enable notification sound").click()
        expect(page.get_by_role("button", name="Mute notification sound")).to_be_visible()
        # Public request produces exactly one server-side operational event.
        created = page.request.post(BASE + "/api/v1/public/access-requests", data={
            "full_name": "Fictional Alert Acceptance",
            "email": "notification-" + uuid4().hex[:10] + "@example.invalid",
            "subject": "ACCESS",
            "message": "I need fictional review access to the demonstration property.",
            "consent": True,
        })
        assert created.status == 201, created.text()
        page.evaluate("window.dispatchEvent(new Event('kats:notifications-updated'))")
        expect(page.get_by_text("A new notification has arrived.")).to_be_visible(timeout=15000)
        expect(page.get_by_role("link", name=re.compile("Notifications: [0-9]+ unread"))).to_be_visible()
        page.get_by_role("link", name=re.compile("Notifications: [0-9]+ unread")).click()
        expect(page).to_have_url(re.compile(r"/notifications$"))
        expect(page.get_by_role("heading", name="Notifications")).to_be_visible()
        expect(page.get_by_text("New website inquiry").first).to_be_visible()
        page.get_by_role("button", name="Mute notification sound").click()
        expect(page.get_by_role("button", name="Enable notification sound")).to_be_visible()
    finally:
        context.close()
