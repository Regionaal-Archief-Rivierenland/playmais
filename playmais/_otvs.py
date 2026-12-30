"""Submodule voor het handelingen rondom OTV's, zoals OTV's maken, digidoc'en, en verwijderen"""

from time import sleep
import logging
import re
from playwright.sync_api import Error as PlaywrightError
from ._helpers import retry_on_playwright_error

log = logging.getLogger(__name__)

def _ftp_overzetten(page, otv_id):
    """Enter OTV, and trigger 'FTP: Overzetten' if present"""
   
    reload_btn = page.get_by_role("button", name="FTP: Pagina herladen")
    if reload_btn.count() > 0:
        reload_btn.click()
        sleep(1)

    if page.get_by_role("button", name="FTP: Overzetten").count() > 0:
        log.info(f"{otv_id}: op 'FTP: Overzetten' gedrukt")
        page.get_by_role("button", name="FTP: Overzetten").click()
        sleep(3)

def navigate_to_otv(self, otv_code):
    """Navigaar naar OTV met ID `otv_code`"""
    log.info(f"Pagina van {otv_code} wordt geopend...")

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
    self.wait_for_spinners()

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
    sleep(1)
    ftp_button.click(force=True)
    otv_id = self.page.locator("#P71_ONTVANGSTCODE_DISPLAY").inner_text()
    self.page.get_by_text("FTP-server", exact=True).wait_for(state="attached")
    log.info(f"{otv_id} aangemaakt ✅")
    return otv_id

@retry_on_playwright_error(retries=3, minutes_to_sleep=1)
def maak_digidoc_registraties(self, otv_code: str):
    self.navigate_to_otv(otv_code)

    if self.page.locator("h2", has_text="Verwerkingsmodel").count():
        log.info("Digidoc registraties zijn al aangemaakt")
        return True

    # run FTP-overzetten, if needed
    _ftp_overzetten(self.page, otv_code)

    digidoc_toast = self.page.locator(".toast", has_text=re.compile("Vul digitale ontvangst obv"))
    overzetten_msg = self.page.locator(".t-MessageRegion", has_text="Overzetten van bestanden van de FTP-server naar de DDO loopt")
    afronden_btn = self.page.get_by_role("button", name="Afronden")
    digidoc_btn = self.page.get_by_role("button", name="FTP: Maak Digidoc-registraties")
    # this wait is so that toasts etc. get a change to appear
    sleep(6)

    if overzetten_msg.count():
        log.info("Wachten op digidoc-knop")
        reload_btn = self.page.get_by_role("button", name="FTP: Pagina herladen")
        while not digidoc_btn.count():
            try:
                reload_btn.click()
            except:
                self.page.reload()
            sleep(20)

    # keep this if, for all we know we resumed at this point
    if digidoc_btn.count():
        log.info("Digidoc-knop gevonden")
        digidoc_btn.click()
        self.page.reload()
        digidoc_toast.wait_for()
        
    # TODO: find better detection
    if digidoc_toast.count():
        log.info(f"Digidoc registraties aan het maken voor {otv_code}...")
        # iirc this .count() seems redundant but avoids an error
        while digidoc_toast.count() and not re.search(r"Fout|Afgehandeld", digidoc_toast.inner_text()):
            # TODO: maybe print bestand aantal?
            # NOTE: toasts take a while to appear. So we must _after_ a reload
            self.page.reload()
            sleep(20)

        # TODO: not sure if we need to reassign
        digidoc_toast = self.page.locator(".toast", has_text=re.compile("Vul digitale ontvangst obv"))
        toast_msg = digidoc_toast.inner_text()
        if "Afgehandeld" in toast_msg: 
            log.info(f"Digidoc registraties maken voor {otv_code} is geslaagd ✅")
        elif "Fout" in toast_msg:
            log.error(f"Digidoc registraties maken voor {otv_code} is gefaald")
            return False

        self.page.reload()
        try:
            digidoc_toast.get_by_role("button", name="×").click()
        except:
            pass

        self.page.reload()
        afronden_btn.wait_for()

    if afronden_btn.count():
        log.info("Digidoc registratie afronden")
        afronden_btn.click()
        self.page.get_by_role("button", name="Ja").click()
        return True
    else:
        log.error("Onverwachte toestand")
        return False
