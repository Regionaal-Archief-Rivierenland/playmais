"""Submodule voor het handelingen rondom OTV's, zoals OTV's maken, digidoc'en, en verwijderen"""

from time import sleep
import logging
from playwright.sync_api import Error as PlaywrightError

log = logging.getLogger(__name__)

# TODO: return OTV ID
def maak_otv(self, naam: str, archiefvormer: str):
    """Maak een nieuwe OTV aan.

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

    # enter OTV name
    self.page.get_by_role("textbox", name="Omschrijving (Waarde").click()
    self.page.get_by_role("textbox", name="Omschrijving (Waarde").fill(naam)
    self.page.get_by_role("button", name="Ontvangst aanmaken").click()
    ftp_button = self.page.get_by_role("button", name="FTP: Maak upload-map")
    try:
        ftp_button.wait_for(timeout=12_000)
    except PlaywrightError: # pretty sure this can fail randomly; retry if so
        self.page.reload()
        ftp_button.wait_for(timeout=12_000)

    ftp_button.click()
    self.page.get_by_text("FTP-server", exact=True).wait_for()
    log.info(f"OTV '{naam}' aangemaakt ✅")
