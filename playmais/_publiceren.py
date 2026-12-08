from time import sleep
import logging
import re
from ._helpers import retry_on_playwright_error, filter_op_basis_van_toegangcodes, filter_op_basis_van_toegangsgroep

log = logging.getLogger(__name__)

def _publiceer(page):
    page.get_by_role("button", name="Bewerkingen ").click()
    page.locator("span").filter(has_text="Uitvoeren (naar bv Word,").click()
    sleep(1)
    # cleanup previous selection
    page.get_by_text("Uitvoerdefinitie:").hover()
    page.get_by_role("button", description="Veld leeg maken", exact=True).click()
    sleep(1)
    page.get_by_role("textbox", name="Maak een keuze uit deze lijst.").click()
    # mostly to trigger the visibility of the correct option
    page.get_by_role("textbox", name="Maak een keuze uit deze lijst.").press("ArrowDown")
    sleep(1)
    # this option only becomes a <option>-tag after some action, weirdly. In its initial state its a div
    page.locator("div.option", has_text=re.compile("^Export voor www.archieven.nl$")).click(force=True)
    # This checks the "Publiceren:" checkbox
    page.locator(".paramLine406 > div > label").click()
    page.locator(".paramLine406 > div > label").check()
    sleep(0.1)
    page.get_by_role("button", name="OK").click()
    # TODO: wait for completion and close toast? tho with the current design this won't give too much trouble

@retry_on_playwright_error(retries=4, minutes_to_sleep=10)
def publiceer_toegangscodes(self, toegangscodes: list[str]):
    """Publiceer de toegangen gegeven in `toegangscodes`

    Args:
        toegangscodes (list[str]): lijst van toegangscodes om te publiceren
    """
    self.page.locator("div").filter(has_text=re.compile(r"^Beheren$")).click()
    self.page.get_by_role("link", name=" Toegangen Beheren van").click()
    sleep(1)
    filter_op_basis_van_toegangcodes(self.page, toegangscodes)
    _publiceer(self.page)
    # actual moment of publication involves waiting for a toast
    log.info(f"Toegangen {','.join(toegangscodes)} worden gepubliceerd ✅")

@retry_on_playwright_error(retries=4, minutes_to_sleep=10)
def publiceer_toegangsgroep(self, groepnaam: str):
    """Publiceer de toegangsgroep genaamxd `groepnaam`"""
    self.page.locator("div").filter(has_text=re.compile(r"^Beheren$")).click()
    self.page.get_by_role("link", name=" Toegangen Beheren van").click()
    sleep(1)
    filter_op_basis_van_toegangsgroep(self.page, groepnaam)
    _publiceer(self.page)
    log.info(f"Toegangsgroep {groepnaam} wordt gepubliceerd ✅")
