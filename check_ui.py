"""Run from the project root after the Interface build. Requires Chrome and Playwright."""
from pathlib import Path
from check05 import create
import subprocess
import sys
import time
from urllib.request import urlopen
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parent
front = root / "Interface"
url = "http://127.0.0.1:5173"
api = "http://127.0.0.1:8000"


def start(command, cwd, check):
    process = subprocess.Popen(command, cwd=cwd, creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        for _ in range(40):
            if process.poll() is not None:
                raise RuntimeError("Service non démarré")
            try:
                with urlopen(check, timeout=1):
                    return process
            except OSError:
                time.sleep(.25)
        raise TimeoutError()
    except BaseException:
        process.terminate()
        raise


def check(p):
    p.set_default_timeout(10000)
    p.goto(url + "/connexion")
    account=create(1)
    p.locator('#email').fill(account['email'])
    p.locator('#password').fill(account['password'])
    p.get_by_text("Se connecter").click()
    p.locator('nav a[href="/utilisateurs"]').click()
    p.locator("main tbody tr").first.wait_for()
    import secrets
    mailbox=secrets.token_hex(8)+'@example.test'
    p.locator('main [name=name]').fill('Standard')
    p.locator('main [name=email]').fill(mailbox)
    p.locator('main [name=password]').fill(account['password'])
    p.get_by_text('Enregistrer',exact=True).click()
    p.get_by_text('Compte enregistré.').wait_for()
    p.locator('main input[type=search]').fill(mailbox)
    p.get_by_text(mailbox,exact=True).wait_for()
    p.locator('nav a[href="/profil"]').click()
    p.get_by_text('Modifier le profil').click()
    p.locator('[name=sector]').fill('Recette')
    p.get_by_text('Enregistrer',exact=True).click()
    p.get_by_text('Profil enregistré.').wait_for()
    p.locator('nav a[href="/historique"]').click()
    p.get_by_text('Suivant',exact=True).click()
    p.locator('main tbody tr').first.wait_for()
    p.locator('[name=q]').fill('absent-05')
    p.get_by_text('Filtrer',exact=True).click()
    p.get_by_text('Aucune analyse correspondante.').wait_for()
    p.get_by_text('Effacer',exact=True).click()
    p.locator('main tbody tr').first.wait_for()
    def widths():
        for w in [768,1024,1280,1440,1920]:
            p.set_viewport_size(dict(width=w,height=900))
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth && document.querySelector('main').scrollWidth<=document.querySelector('main').clientWidth+1"),w
    widths()
    p.locator('nav a[href="/importation"]').click()
    p.locator(".db-link").get_by_text("Base locale", exact=False).wait_for()

    def click(name):
        p.get_by_text(name, exact=True).first.click()

    def upload(n):
        p.locator('input[type=file]').set_input_files(next((root / "jeux_test").glob(f"jeu_{n}_*.xlsx")))
        click("Importer et analyser")
    with p.expect_download() as template:
        click("Télécharger le modèle Excel")
    assert template.value.path().stat().st_size
    upload(5)
    p.get_by_text("Colonnes obligatoires absentes", exact=False).wait_for()
    upload(1)
    p.locator("text=/Confirmer la nouvelle version|Consulter les résultats/").first.wait_for()
    if p.get_by_text("Confirmer la nouvelle version").is_visible():
        click("Confirmer la nouvelle version")
    click("Consulter les résultats")
    p.locator(".db-storage").get_by_text("Stockage local", exact=False).wait_for()
    widths()
    for kind in ("les signaux", "le rapport qualité"):
        with p.expect_download() as download:
            click(f"Exporter {kind} (CSV)")
        assert download.value.path().stat().st_size
    p.locator('nav a[href="/opportunites"]').click()
    p.locator(".commerce-signal-table a").first.click()
    invoice = p.locator(".commerce-invoices li").first.inner_text()
    p.locator("select[name=status]").select_option(label="Traitée")
    p.locator("select[name=opinion]").select_option(label="Peu pertinent")
    click("Enregistrer")
    p.get_by_text("Suivi enregistré.").wait_for()
    p.reload()
    assert p.locator(".commerce-invoices li").first.inner_text() == invoice
    assert p.locator("select[name=status]").input_value() == "Traitée"
    assert p.locator("select[name=opinion]").input_value() == "Peu pertinent"
    assert p.pdf().startswith(b"%PDF")
    click("Exporter en PDF")
    p.reload()
    p.locator('nav a[href="/historique"]').click()
    p.locator(".db-compact .db-badge").first.wait_for()
    p.locator("main table button").first.click()
    p.locator(".commerce-signal-table a").first.wait_for()
    p.locator('nav a[href="/importation"]').click()
    p.locator('nav a[href="/parametres"]').click()
    click("Actualiser l’état")
    widths()
    click("Consulter les détails")
    p.locator("main tbody tr").first.wait_for()
    p.locator('nav a[href="/importation"]').click()
    p.route(api + "/commerce/analyses", lambda route: route.fulfill(status=503, json={"detail":"PostgreSQL indisponible."}))
    upload(1)
    p.get_by_text("Stockage local : échec", exact=False).wait_for()
    p.unroute(api + "/commerce/analyses")
    before = p.request.get(api + "/sync/status").json()["reports"].keys()
    p.route(api + "/**", lambda route: route.abort())
    upload(1)
    p.get_by_text("Service Commerce inaccessible", exact=False).wait_for()
    for i in range(1, 6):
        p.locator("main select").select_option(index=i)
        click("Charger le rapport de démonstration")
        p.locator(".commerce-origin").wait_for()
        assert "Mode démonstration" in p.locator(".commerce-origin").inner_text()
        assert p.locator(".db-storage").count() == 0
    assert before == p.request.get(api + "/sync/status").json()["reports"].keys()
    p.unroute(api + "/**")
    p.get_by_label('Déconnexion').click()
    p.locator('#email').fill(mailbox)
    p.locator('#password').fill(account['password'])
    p.get_by_text('Se connecter').click()
    p.locator('nav a[href="/profil"]').wait_for()
    for path in ('/historique','/utilisateurs','/importation','/parametres'):
        assert not p.locator('nav a[href="'+path+'"]').count()
    p.get_by_label('Déconnexion').click()
    p.locator('form aside button').click()
    p.locator('nav a[href="/importation"]').click()
    assert not p.locator('input[type=file]').count()
    assert not p.locator('nav a[href="/historique"]').count()
    print("UI OK")


if __name__ == "__main__":
    backend = start([sys.executable, "-m", "uvicorn", "api:app"], root, api + "/health")
    try:
        vite = start(["node", "node_modules/vite/bin/vite.js", "preview", "--host",
                      "127.0.0.1", "--port", "5173", "--strictPort"], front, url)
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel="chrome", headless=True)
                check(browser.new_page())
                browser.close()
        finally:
            vite.terminate()
    finally:
        backend.terminate()
