"""Submodule voor het handelingen rondom OTV's, zoals OTV's maken, digidoc'en, en verwijderen"""

from time import sleep
import logging
import re
from playwright.sync_api import Error as PlaywrightError
from ._helpers import retry_on_playwright_error

log = logging.getLogger(__name__)

def _ftp_overzetten(page, otv_id):
    """Enter OTV, and trigger 'FTP: Overzetten' if present"""
    log.info(f"{otv_id}: Searching for 'FTP: Overzetten'")
    sleep(1)
    reload_btn = page.get_by_role("button", name="FTP: Pagina herladen")
    if reload_btn.count() > 0:
        reload_btn.click()
        sleep(1)

    if page.get_by_role("button", name="FTP: Overzetten").count() > 0:
        page.get_by_role("button", name="FTP: Overzetten").click()
        sleep(3)

def navigate_to_otv(self, otv_code):
    """Navigaar naar OTV met ID `otv_code`"""
    log.info(f"Navigating to {otv_code}")

    # navigate to right page if not already
    if not self.page.locator("span.t-Breadcrumb-label", has_text="Ingest").count():
        self.page.get_by_role("treeitem", name="Importeren").click()
        self.page.get_by_role("treeitem", name="Ingest").click()

    # for this to work reliably, we need to remove focus
    self.page.locator(".t-Region-title").first.dblclick()
    self.page.locator("#t_Button_navControl").press("Tab")
    # reset the searchbox filters
    sleep(1)
    self.page.get_by_role("button", name="Acties ").click()
    sleep(2)
    self.page.locator("span").filter(has_text="Reset").click()
    self.page.get_by_role("button", name="Toepassen").click()
    sleep(2)
    # remove default filter
    self.page.locator(".a-IRR-controls-cell.a-IRR-controls-cell--remove").first.click()
    self.page.locator(".u-Processing-spinner").first.wait_for(state="attached")
    for spinner in self.page.locator(".u-Processing-spinner").all():
        spinner.wait_for(state="detached")

    # search for OTV
    searchbox = self.page.get_by_role("textbox", name="Zoek rapport")
    searchbox.click()
    searchbox.fill(otv_code)
    searchbox.press("Enter")

    otv = self.page.get_by_role("cell", name="Code").filter(
        has_text=re.compile(rf"\b{otv_code}\b")
    )
    otv.wait_for()
    otv.click()
    
    sleep(4)

def maak_otv(self, omschrijving: str, archiefvormer: str) -> str:
    """Maak een nieuwe OTV aan.

    Returns:
        str: ID van de OTV die net is aangemaakt

    Raises:
        ValueError: Archiefvormer `archievormer` staat niet in de lijst van opties 
    """
    self.page.get_by_role("treeitem", name="Importeren").click()
    self.page.get_by_role("treeitem", name="Ingest").click()
    self.page.get_by_role("button", name="Nieuwe ontvangst").click()

    self.page.locator(".selectize-input").click()
    sleep(2)
    # NOTE: this is a weird thing towards the bottom of the page, not the actual dropdown
    possible_archiefvormers = [
        archiefvormer.text_content()
        for archiefvormer in self.page.locator(
            ".selectize-dropdown-content > .option"
        ).all()
    ]
    if archiefvormer not in possible_archiefvormers:
        raise ValueError(
            f"Archiefvormer '{archiefvormer}' niet gevonden tussen mogelijke archiefvormers. "
            f"Kies uit: {', '.join(possible_archiefvormers)}"
        )
    self.page.get_by_text(archiefvormer).click()

    # enter OTV omschrijving
    self.page.get_by_role("textbox", name="Omschrijving (Waarde").click()
    self.page.get_by_role("textbox", name="Omschrijving (Waarde").fill(omschrijving)
    self.page.get_by_role("button", name="Ontvangst aanmaken").click()
    ftp_button = self.page.get_by_role("button", name="FTP: Maak upload-map")
    try:
        ftp_button.wait_for(timeout=12_000)
    except PlaywrightError: # pretty sure this can fail randomly; retry if so
        self.page.reload()
        ftp_button.wait_for(timeout=12_000)

    ftp_button.click()
    otv_id = self.page.locator("#P71_ONTVANGSTCODE_DISPLAY").inner_text()
    self.page.get_by_text("FTP-server", exact=True).wait_for(state="attached")
    log.info(f"'{otv_id}' aangemaakt ✅")
    return otv_id

def maak_digidoc_registraties(self, otv_code: str):
    self.page.get_by_role("link", name=" Importeren Importeren van").click()
    self.page.get_by_role("link", name=" Ingest Neem nieuw ontvangen").click()
    self.navigate_to_otv(otv_code)
    _ftp_overzetten(self.page, otv_code)

    reload_btn = page.get_by_role("button", name="FTP: Pagina herladen")
    reload_btn.click()
    digidoc_btn = page.get_by_role("button", name="FTP: Maak Digidoc-registraties")
    while not digidoc_btn.count():
        reload_btn.click()
        log.info(f"Nog geen digidoc-knop gevonden in {otv_id}")
    
    digidoc_btn.click()
    log.info(f"Digidoc registraties aan het maken voor {otv_id}...")
    # TODO: this triggers a notification, which we then need to monitor 
