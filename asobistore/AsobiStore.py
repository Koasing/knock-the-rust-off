import re
from pathlib import Path

from playwright.sync_api import sync_playwright, Page

PROFILE_BASE_DIR = Path("./chromium_user_profile")


class AsobiStore:
    def __init__(self, email: str, password: str, *, verbose = False):
        # email address validation
        if len(email) > 64:
            raise ValueError("Email must be less than 64 characters long")
        if re.fullmatch(r"[\w-\.]+@(?:[\w-]+\.)+[\w-]{2,6}", email) is None:
            raise ValueError(f"Invalid email: {email}")

        self.__profile_dir = PROFILE_BASE_DIR / email
        if not self.__profile_dir.exists():
            self.__profile_dir.mkdir(parents=True)

        self.__playwright = sync_playwright().start()

        opts = {}
        if verbose:
            opts.update({"headless": False, "slow_mo": 100})

        self.__context = self.__playwright.chromium.launch_persistent_context("./chromium_user_profile", **opts)

        self.__store = self.__context.new_page()
        self.__store.goto("https://shop.asobistore.jp/")
        self.__store.wait_for_load_state()

        if self.__store.locator("#onetrust-accept-btn-handler").is_visible():
            self.__store.locator("#onetrust-accept-btn-handler").click()

        self.__ticket2 = self.__context.new_page()
        self.__ticket2.goto("https://asobiticket2.asobistore.jp/")
        self.__ticket2.wait_for_load_state()

        if self.__ticket2.locator("#onetrust-accept-btn-handler").is_visible():
            self.__ticket2.locator("#onetrust-accept-btn-handler").click()

    def __handle_login(self, page: Page):
        page.wait_for_load_state()
        page.wait_for_url()