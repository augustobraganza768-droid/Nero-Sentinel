"""Optional end-to-end checks after starting the demo. Requires Playwright + Chromium.
Set NERO_TEST_BROWSER to a local Chromium executable when not using the Playwright default.
"""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright
url=os.getenv("NERO_TEST_URL","http://127.0.0.1:8000").rstrip("/")
out=os.getenv("NERO_TEST_SCREENSHOTS")
with sync_playwright() as p:
    options={"headless":True,"args":["--no-sandbox","--disable-dev-shm-usage"]}
    if os.getenv("NERO_TEST_BROWSER"):options["executable_path"]=os.environ["NERO_TEST_BROWSER"]
    browser=p.chromium.launch(**options)
    error=[]
    for width,height in [(1440,960),(1024,900),(768,1024),(430,932),(375,812),(320,750)]:
        context=browser.new_context(viewport={"width":width,"height":height},device_scale_factor=1)
        page=context.new_page()
        page.on("pageerror",lambda exc:error.append(str(exc)))
        page.goto(url,wait_until="networkidle")
        page.get_by_text("Demo · datos simulados",exact=True).wait_for()
        def check_width():
            dims=page.evaluate("({width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth})")
            assert dims["scroll"]<=dims["width"]+1,(width,page.url,dims)
        def nav(name):
            if width<=800: page.get_by_role("button",name="☰ Menú").click()
            page.get_by_role("navigation").get_by_role("button",name=name,exact=False).click()
            check_width()
        check_width()
        assert page.get_by_role("heading",name="Vista general",exact=True).is_visible()
        page.get_by_role("button",name="Disponibilidad",exact=True).click()
        check_width()
        page.get_by_role("combobox",name="Período").select_option("168")
        page.get_by_text("Promedio por intervalo · 7 días",exact=True).wait_for()
        check_width()
        if out:
            Path(out).mkdir(parents=True,exist_ok=True)
            page.screenshot(path=str(Path(out)/f"dashboard-{width}.png"),full_page=True)
        nav("Monitores")
        page.get_by_role("textbox",name="Buscar servicio").fill("Commerce")
        assert page.get_by_role("heading",name="NERO Commerce",exact=True).is_visible()
        page.get_by_role("button",name="Quitar de mi lista").click()
        assert page.get_by_role("button",name="Agregar a mi lista").is_visible()
        page.get_by_role("button",name="Agregar a mi lista").click()
        page.get_by_role("button",name="Ver historial").click()
        page.get_by_role("region",name="Historial de NERO Commerce").wait_for()
        check_width()
        nav("Incidentes")
        page.get_by_role("button",name="Resueltos",exact=True).click()
        check_width()
        nav("Alertas")
        mark=page.get_by_role("button",name="Marcar todas como leídas")
        if mark.is_enabled(): mark.click()
        assert page.get_by_text("0 sin leer",exact=False).is_visible()
        check_width()
        nav("Intelligence")
        page.get_by_role("button",name="Datos ausentes").click()
        check_width()
        assert page.get_by_text("No utiliza IA generativa",exact=False).is_visible()
        page.get_by_role("link",name="Saltar al contenido").focus()
        page.keyboard.press("Enter")
        assert page.get_by_role("heading",name="Intelligence",exact=True).is_visible()
        if out and width==375: page.screenshot(path=str(Path(out)/"intelligence-375.png"),full_page=True)
        print(f"PASS: {width}px, all 5 modules, period, chart, watchlist, history, alerts, intelligence")
        context.close()
    browser.close()
    assert not error,error
