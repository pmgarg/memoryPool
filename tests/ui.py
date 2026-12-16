"""Against a running demo. Requires Playwright, Chromium and both compilers."""
from playwright.sync_api import sync_playwright
import json,sys,zipfile,subprocess
from pathlib import Path
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
    page=b.new_page(viewport={'width':1440,'height':1050})
    errors=[]
    page.on('pageerror',lambda e:errors.append(e))
    page.goto('http://127.0.0.1:'+sys.argv[1]+'/')
    page.wait_for_selector('text=4 connected')
    page.locator('#rows tr').nth(1).click()
    page.click('#tabs >> text=Threads')
    page.wait_for_selector('text=frame-queue')
    page.click('#tabs >> text=Memory')
    page.wait_for_selector('text=glibc heap estimate')
    page.click('#tabs >> text=Allocation trace')
    with page.expect_download() as d:
        page.click('#records')
    pages=json.loads(d.value.path().read_text())['pages']
    assert len(pages)==6 and all(len(i['records']) for i in pages)
    page.click('#pause')
    page.click('#rows button >> nth=0')
    page.click('#remove')
    page.click('#add')
    page.fill('#name','Capture')
    page.fill('#remote','9411')
    page.click('#targetForm button.purple')
    page.wait_for_selector('text=4 connected')
    page.click('#designer')
    page.click('#newclass')
    page.fill('input[aria-label="Block count 7"]','11')
    page.click('#release')
    page.click('#save')
    page.reload()
    page.click('#designer')
    assert page.input_value('input[aria-label="Block count 7"]')=='11'
    for arch in ['x86_64','aarch64']:
        page.click('#generate')
        page.select_option('#arch',arch)
        with page.expect_download() as d:
            page.click('#build')
        with zipfile.ZipFile(d.value.path()) as z:
            assert ('build/'+arch+'/libstrata.a') in z.namelist()
            assert ('build/'+arch+'/libstrata_probe.so' in z.namelist())==(arch=='aarch64')
            assert b'131072,11' in z.read('include/strata_config.h')
            if arch=='aarch64':
                assert z.read('build/aarch64/libstrata_probe.so')[18:20]==b'\xb7\0'
        page.click('#fpool')
        page.click('#flive')
        page.click('#fmemory')
    for width in (375,768,1280):
        page.set_viewport_size({'width':width,'height':850})
        for k in ['monitor','designer']:
            page.click('#'+k)
            assert page.evaluate('document.body.scrollWidth <= innerWidth'),(width,k)
    assert not errors,errors
    print('Live pages, trace download, add/remove, profile persistence, x86 release and ARM probe downloads, viewport checks OK')
