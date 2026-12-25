import functools
import logging
import re
from time import sleep
from playwright.sync_api import Error as PlaywrightError

log = logging.getLogger(__name__)

def retry_on_playwright_error(retries=8, minutes_to_sleep=3, sleep_exponent=1.2):
    """Automatically restart when encountering Playwright-errors"""
    def decorator(f):
        @functools.wraps(f) # this retains docstrings
        def wrapper(self, *args, **kwargs):
            for attempt in range(1, retries+1):
                try:
                    return f(self, *args, **kwargs)
                except PlaywrightError as e:
                    increment_delay = attempt**sleep_exponent
                    retry_after_mins = minutes_to_sleep * increment_delay
                    log.warning(f"Playwright-error tijdens \033[94m{f.__name__}\033[0m:\n\t{str(e).rstrip()}")

                    if attempt == retries:
                        log.error(f"Teveel Playwright-errors tijdens {f.__name__}; operatie geannuleerd")
                        exit(-1)

                    minuut_or_minuten = 'minuten' if round(retry_after_mins) > 1 else 'minuut'
                    log.info(
                        f"{f.__name__} wordt over {round(retry_after_mins)} {minuut_or_minuten} opnieuw aangeroepen"
                    )
                    sleep(60 * retry_after_mins)
                    # login again, to be safe
                    if f.__name__ != "login": # when decorating login(), let `try: f(...)` handle retries
                        self.browser = self._playwright.chromium.launch(headless=self.headless)
                        self.context = self.browser.new_context(viewport={"width": 1920, "height": 1080})
                        self.login() 
        return wrapper
    return decorator

def set_high_row_count(page):
    page.locator(".t-Region-title").first.dblclick()
    page.locator("#t_Button_navControl").press("Tab") # "reset" focus

    try:
        page.get_by_role("button", name="Acties ").click()
    except:
        try:
            page.locator("#R3050761658931175626_actions_button").click()
        except:
            page.locator("#toegangen_ig_ig_toolbar_actions_button").click()

    page.get_by_role("menuitem", name="Rapport indeling").hover()
    page.get_by_role("menuitem", name="Rijen per pagina").hover()
    page.locator("span").filter(has_text=re.compile(r"^1000$")).click()
    sleep(1)

def filter_op_basis_van_toegangcodes(page, toegangscodes: list[str]) -> None:
    """Filtert de tabel in Beheren > Toegangen op basis van de codes in `toegangscodes`"""
    page.locator("#t_Button_navControl").press("Tab") # "reset" focus
    page.get_by_role("button", name="Acties ").click()
    sleep(3)
    page.locator("span").filter(has_text="Filter").click()
    sleep(4)
    page.get_by_label("Operator").select_option("REGEXP")
    sleep(6)
    page.get_by_role("textbox", name="Waarde").click()

    toegangscodes_regex = "|".join(toegangscodes)
    page.get_by_role("textbox", name="Waarde").fill(f"^({toegangscodes_regex})$")
    page.get_by_role("button", name="Opslaan").click()
    sleep(5)

    if page.locator("#toegangen_ig_ig_grid_vc").get_by_text("Er zijn geen gegevens").is_visible():
        raise ValueError(f"Toegang(en) {','.join(toegangscodes)} lijken niet te bestaan")

    # select all
    page.get_by_role("columnheader", name="Row header ").click(force=True)
    sleep(5)
    
def filter_op_basis_van_toegangsgroep(page, groepnaam: str) -> None:
    """Filtert de tabel in Beheren > Toegangen op basis van de toegangsgroep-naam in `groepnaam`"""
    try:
        # click op de dropdown
        page.get_by_label("Toegangsgroep").select_option(label=groepnaam)
    except:
        raise ValueError(f"De toegangsgroep '{groepnaam}' lijkt niet te bestaan; "
        "zie `playmais.list_toegangsgroepen()` voor alle toegangsgroepen")

     # select all
    page.get_by_role("columnheader", name="Row header ").click(force=True)
    sleep(5)

