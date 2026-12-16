"""Run against the four-process demo started with --local-model."""
from playwright.sync_api import sync_playwright,expect
import json,sys
from pathlib import Path
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
    page=b.new_page(viewport={'width':1440,'height':1000})
    errors=[]
    page.on('pageerror',lambda e:errors.append(e))
    page.goto('http://127.0.0.1:'+sys.argv[1]+'/')
    page.wait_for_selector('text=4 connected')
    page.click('#advisor')
    assert page.input_value('#provider')=='local'
    page.click('#ask')
    page.wait_for_selector('#exportReview',timeout=85000)
    assert 'Model selected heap' in page.inner_text('#analysisReport'),page.inner_text('#analysisReport')
    if '--capture' in sys.argv: page.screenshot(path='docs/advisor.png',full_page=True)
    with page.expect_download() as d:page.click('#exportReview')
    result=json.loads(d.value.path().read_text())
    assert result['engine']=='local' and len(result['checks'])==4
    for k in ('anthropic','openai','claude','compatible','ollama'):
        page.select_option('#provider',k)
        page.fill('#model','sample-model')
        if k=='compatible':page.fill('#url','https://example.org/v1')
        if k not in ('ollama','claude'):page.fill('#secret','test-sensitive')
        if k!='ollama':
            page.click('#ask')
            assert 'Confirm' in page.inner_text('#analysisError')
    page.select_option('#provider','rules')
    assert 'test-sensitive' not in page.evaluate('JSON.stringify(localStorage)')
    page.click('#ask')
    page.wait_for_selector('#exportReview')
    page.click('#designer')
    page.select_option('#history','16')
    with page.expect_download() as d:page.click('#saveFile')
    profile=d.value.path().read_bytes()
    page.click('#reset')
    page.set_input_files('#profileFile',dict(name='profile.json',mimeType='application/json',buffer=profile))
    expect(page.locator("#history")).to_have_value("16")
    page.set_input_files('#profileFile',dict(name='bad.json',mimeType='application/json',buffer=b'{}'))
    page.wait_for_selector('text=Invalid profile keys')
    assert page.input_value('#history')=='16'
    for width in (360,768,960,1280):
        page.set_viewport_size({'width':width,'height':820})
        for k in ('advisor','monitor','designer'):
            page.click('#'+k)
            assert page.evaluate('document.body.scrollWidth <= innerWidth'),(width,k)
    assert not errors,errors
    print('Offline Qwen, read-only report, consent, key handling, profile import and responsive views passed')
