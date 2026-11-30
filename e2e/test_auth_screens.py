from playwright.sync_api import Page, expect

from e2e.conftest import assert_themed, log_in

AUTH_SURFACES = ["body", ".auth", "#email", "#password", "#theme"]


def test_login_screen(page: Page, color_scheme: str) -> None:
    page.goto("/")
    expect(page).to_have_url("/#/login")
    expect(page.get_by_role("heading", name="Log in")).to_be_visible()
    assert_themed(page, color_scheme, AUTH_SURFACES, "login")


def test_login_rejects_a_wrong_password(page: Page, color_scheme: str) -> None:
    page.goto("/")
    page.get_by_label("Email").fill("priya@example.com")
    page.get_by_label("Password").fill("not the password")
    page.get_by_role("button", name="Log in").click()
    expect(page.get_by_role("alert")).to_have_text("wrong email or password")
    expect(page.locator("[data-screen=login]")).to_be_visible()
    assert_themed(page, color_scheme, [*AUTH_SURFACES, ".error"], "login-error")


def test_login_logout_and_session(page: Page) -> None:
    log_in(page)
    expect(page).to_have_url("/#/")
    expect(page.locator("#user-name")).to_have_text("Priya Natarajan")
    page.reload()
    expect(page.locator("[data-screen=board]")).to_be_visible()
    page.get_by_role("button", name="Log out").click()
    expect(page.locator("[data-screen=login]")).to_be_visible()
    page.goto("/#/")
    expect(page).to_have_url("/#/login")


def test_sign_up_screen(page: Page, color_scheme: str) -> None:
    page.goto("/")
    page.get_by_role("link", name="Create an account").click()
    expect(page).to_have_url("/#/register")
    expect(page.get_by_role("heading", name="Create your account")).to_be_visible()
    assert_themed(page, color_scheme, [*AUTH_SURFACES, "#name"], "sign-up")
    page.get_by_role("link", name="Log in").click()
    expect(page.locator("[data-screen=login]")).to_be_visible()


def test_sign_up_creates_an_account(page: Page) -> None:
    page.goto("/#/register")
    page.get_by_label("Name").fill("Noor Haddad")
    page.get_by_label("Email").fill("noor@example.com")
    page.get_by_label("Password").fill("a long password")
    page.get_by_role("button", name="Create account").click()
    expect(page.locator("#user-name")).to_have_text("Noor Haddad")
    expect(page.locator("#task-assignee")).to_contain_text("Noor Haddad")


def test_sign_up_rejects_a_taken_email(page: Page) -> None:
    page.goto("/#/register")
    page.get_by_label("Name").fill("Priya again")
    page.get_by_label("Email").fill("priya@example.com")
    page.get_by_label("Password").fill("a long password")
    page.get_by_role("button", name="Create account").click()
    expect(page.get_by_role("alert")).to_contain_text("already a member")
