import re
from dataclasses import dataclass, field
from datetime import date
from lxml import html

from playwright.sync_api import sync_playwright


@dataclass
class OrderItem:
    image: str
    name: str
    code: str
    count: int
    price: int


@dataclass
class Order:
    order_id: str
    order_date: date
    total_price: int
    status: str
    tracking_id: str
    payment_method: str
    detail_page: str

    order_items: list[OrderItem] = field(default_factory=list)
    shipping: int = 0
    discount: int = 0


class AsobistoreOrderHistory:
    def __init__(self, email: str, password: str, *, verbose = False):
        self.__playwright = sync_playwright().start()

        opts = {"headless": True, "slow_mo": None}
        if verbose:
            opts.update({"headless": False, "slow_mo": 100})

        #self.__context = self.__playwright.chromium.launch_persistent_context("./chromium_user_profile", **opts)
        self.__browser = self.__playwright.chromium.launch(**opts)
        self.__context = self.__browser.new_context()
        self.__page = self.__context.new_page()

        page = self.__page
        # store main page
        page.goto("https://shop.asobistore.jp/")

        # cookie popup
        page.locator("#onetrust-reject-all-handler").wait_for()
        page.locator("#onetrust-reject-all-handler").click()

        # login button
        page.get_by_text("ログイン・新規登録").click()

        # login/register page
        page.wait_for_load_state()
        page.get_by_text("バンダイナムコIDでログイン").click()

        # BNID login page
        # cookie popup
        page.locator("#onetrust-reject-all-handler").wait_for()
        page.locator("#onetrust-reject-all-handler").click()

        # input IDPW
        page.locator("#mail").fill(email)
        page.locator("#pass").fill(password)
        # click random position to fire focusout event
        page.mouse.click(10, 10)
        page.locator("#btn-idpw-login").click()

        # the page should be return to store main page
        page.wait_for_url("https://shop.asobistore.jp/**")

        # go to order history
        page.goto("https://shop.asobistore.jp/mypage/orderhistory/index/0")
        page.wait_for_load_state()

    def close(self):
        self.__context.close()
        self.__browser.close()
        self.__playwright.stop()

    def __len__(self):
        m = re.search(r"全 (\d+) ページ", self.__page.locator("#content").inner_html())
        return int(m.group(1))

    @property
    def current(self) -> int:
        m = re.search(r"(\d+)$", self.__page.url)
        return int(m.group(1))

    def go_to(self, page: int):
        # why python does not add clamp() method to int/float?
        page = min(max(0, page), len(self) - 1)
        self.__page.goto(f"https://shop.asobistore.jp/mypage/orderhistory/index/{page}")
        self.__page.wait_for_load_state()

    def prev(self):
        self.go_to(self.current - 1)

    def next(self):
        self.go_to(self.current + 1)

    def get_orders(self, page = None) -> list[Order]:
        if isinstance(page, int):
            self.go_to(page)

        order_history_table = self.__page.locator("#content table").evaluate("el => el.outerHTML")
        table = html.fragment_fromstring(order_history_table)

        orders = []

        for row in table.iter('tr'):
            # if this row is a header, skip.
            if row[0].tag == "th":
                continue

            order_id = row[0].text
            order_date = date.strptime(row[1].text, "%Y/%m/%d")
            price = int(row[2].text.replace(",", "").replace("円", ""))
            status = row[3].text
            tracking_id = row[4].text or "000000000000"
            payment_method = row[5].text
            detail_page = row[6][0].get("data-url")

            order = Order(order_id, order_date, price, status, tracking_id, payment_method, detail_page)
            orders.append(order)

        return orders

    def get_order_detail(self, order: Order) -> Order:
        page = self.__context.new_page()

        detail_page = "https://shop.asobistore.jp" + order.detail_page
        page.goto(detail_page)
        page.wait_for_load_state()

        order_items_table = page.locator("#content table.cart_table.img_top20").evaluate("el => el.outerHTML")
        table = html.fragment_fromstring(order_items_table)

        order_items = []

        for row in table.iter('tr'):
            # if this row is a header, skip.
            if row[0].tag == "th":
                continue

            image = row[0][0].get("src")
            name = row[1].text
            code = row[2].text
            count = int(row[3].text)
            price = int(row[4].text.replace(",", "").replace("円", ""))

            order_item = OrderItem(image, name, code, count, price)
            order_items.append(order_item)

        order.order_items = order_items

        price_table = page.locator("#content table.price_table02").evaluate("el => el.outerHTML")
        table = html.fragment_fromstring(price_table)
        rows = list(table.iter('tr'))

        order.discount = int(rows[1][1].text.replace(",", "").replace("円", ""))
        order.shipping = int(rows[2][1].text.replace(",", "").replace("円", ""))

        page.close()

        return order
