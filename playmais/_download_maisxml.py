import logging
import re
import zipfile
import itertools
from more_itertools import constrained_batches
from pathlib import Path
from time import sleep
from ._helpers import retry_on_playwright_error, filter_op_basis_van_toegangcodes, filter_op_basis_van_toegangsgroep
from playwright.sync_api import Page

log = logging.getLogger(__name__)


# TODO: add an optional (?) topsoort filter. Relevant for e.g. avoiding duplicates when doing a complete backup

# FIXME: in obscure cases, a user (including RAR_ARA) may lack the required
# persmission to _see_ a toegang (at least on the Beheren page). These cases can
# be caught if you check the downloaded results

# we need the `self` because retry_on_playwright_error depends on it
@retry_on_playwright_error(retries=5, minutes_to_sleep=1, sleep_exponent=1.1)
def _download_all(self, folder):
    """Download alle toegang door ze allemaal tegelijk te selecteren"""
    folder = Path(folder)
    if folder.exists() and not folder.is_dir():
        raise ValueError(f"{folder} exists but is not a directory")

    # close all toast with status "finished", as they can obfuscate the export button
    for toast in self.page.locator(".toast", has_text=re.compile("Gereed")).all():
        toast.get_by_role("button", name="×").click()
        log.info(f"Toast van een oude download sessie gesloten")

    toegangscodes_to_be_downloaded = self._all_toegangscodes_paginate() # NOTE: sets a high row count
    # Is one of the toegangscodes to be downloaded present in the body of the toast?
    # If so, we can resume a previous export
    codes_regex = f"({'|'.join(toegangscodes_to_be_downloaded)})"
    toast = self.page.locator(".toast-message")
    normale_toegang_regex = re.compile(rf'Exporteren van ( ?\w+)+ "{codes_regex} ')
    scantoegang_regex = re.compile(rf'scantoegang.*\b{codes_regex}"')
    export_toast = toast.filter(has_text=normale_toegang_regex).or_(
        toast.filter(has_text=scantoegang_regex)
    )

    if export_toast.count():
        log.info(f"Download hervat")
    else: # start new download
        self.page.get_by_role("button", name="Bewerkingen ").click(force=True)
        sleep(3)
        self.page.get_by_role("menuitem", name="Exporteren (uitwisselen naar").click(force=True)
        sleep(4)
        self.page.get_by_role("button", name="OK").click(force=True)

    # wait for toast to show up
    export_toast.wait_for(timeout=20_000) # wait 20s max
    if not export_toast.is_visible():
        raise RuntimeError("Kan juiste export toast niet vinden")

    while export_toast.count() and "Gereed" not in export_toast.inner_text():
        voortang = re.search(r"(Voortgang:.*)|(Exporteren van.*)", export_toast.inner_text())
        print(f"\033[K{voortang.group() if voortang else ''}", end="\r", flush=True)
        self.page.reload()
        sleep(20)

    # reset line
    print("\033[K", end="", flush=True)

    # click available download links
    links = self.page.get_by_role("link", name=re.compile(r"^\[.*Download exportbestand "))
    links.wait_for(timeout=20_000)
    for link in links.all():
        with self.page.expect_download() as download_info:
            link.click()

        download = download_info.value
        download_dst = folder / download.suggested_filename
        download.save_as(download_dst)

        # a download may come in the form of a zip or a .txt file
        if download_dst.suffix == ".zip":
            with zipfile.ZipFile(download_dst, 'r') as zip_ref:
                zip_ref.extractall(folder)
            # delete original zip
            download_dst.unlink()

    # good habit to close things
    sleep(5)
    try:
        # this is a best effort currently because there can be any number of close
        # buttons, not all of which have something to do with this download
        # session
        self.page.get_by_role("button", name="×").click()
    except:
        pass

def download_maisxml_van_toegangscodes(self, toegangscodes: list[str], folder: str | Path):
    """Download MAIS XML van de gegeven toegangscodes.

    Args:
        toegangscodes (list[str]): lijst van toegangscodes om te downloaden
        folder (str | Path): Folder om de MAIS XML in te downloaden
    """
    if len(toegangscodes) == 0:
        log.warn("Geen toegangscodes opgegeven om te downloaden")
        return

    self.page.locator("div").filter(has_text=re.compile(r"^Beheren$")).click()
    self.page.get_by_role("link", name=" Toegangen Beheren van").click()
    sleep(1)

    if (n_of_codes := len(toegangscodes)) > 8:
        log.info(f"{n_of_codes} toegangen aan het downloaden...")
    else: 
        log.info(f"Toegang(en) {', '.join(toegangscodes)} aan het downloaden...")
    batches_downloaded = 0
    # MAIS can't handle long regexes, so we need to batch our downloads
    # ensure that when concatenated, the batches of strings don't exceed a length (accounting for a 1-char sep)
    batches = list(constrained_batches(toegangscodes, 500, get_len=lambda s: len(s) + 1))
    for batch in batches:
        filter_op_basis_van_toegangcodes(self.page, batch)
        self._download_all(folder)
        # cleanup filter we just applied
        self.page.get_by_role("button", name="Remove Filter").click()
        sleep(1)

        batches_downloaded += len(batch)
        if len(batches) > 1:
            log.info(f"{batches_downloaded}/{len(toegangscodes)} toegangen gedownload")

    log.info(f"Toegang(en) {", ".join(toegangscodes)} zijn gedownload ✅")

def download_maisxml_van_toegangsgroep(self, groepnaam: str, folder: str | Path):
    """Download alle MAIS XML uit een bepaalde toegangsgroep.

    Args:
        toegangscodes (str): Naam van de toegangsgroep om te downloaden
        folder (str | Path): Folder om de MAIS XML in te downloaden
    """
    self.page.locator("div").filter(has_text=re.compile(r"^Beheren$")).click()
    self.page.get_by_role("link", name=" Toegangen Beheren van").click()
    sleep(1)

    filter_op_basis_van_toegangsgroep(self.page, groepnaam)
    page.get_by_role("button", name="Remove Filter").click()

    log.info(f"Toegangsgroep '{toegangsgroep}' aan het downloaden...")
    self._download_all(folder)
    log.info(f"Toegangsgroep '{groepnaam}' is gedownload ✅")
    # cleanup filter we just applied
    self.page.get_by_label("Toegangsgroep").select_option("")
    sleep(1)
