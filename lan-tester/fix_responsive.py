import os
import shutil

files = [
    'templates/dashboard.html',
    'templates/details.html',
    'templates/history.html'
]

os.makedirs('backup_responsive_final', exist_ok=True)

for path in files:
    if not os.path.exists(path):
        print('ไม่พบไฟล์:', path)
        continue

    backup = os.path.join('backup_responsive_final',
                          os.path.basename(path))
    shutil.copy2(path, backup)

    with open(path, 'r') as f:
        html = f.read()

    if 'name="viewport" content="width=480,height=320,user-scalable=no"' in html:
        html = html.replace(
            'name="viewport" content="width=480,height=320,user-scalable=no"',
            'name="viewport" content="width=device-width, initial-scale=1.0"'
        )

    if path.endswith('dashboard.html') or path.endswith('details.html'):
        if 'pi-device' not in html:
            html = html.replace(
                '<style>',
                '<script>'
                'if(/armv[67]l|raspberry/i.test(navigator.userAgent)){'
                'document.documentElement.className += " pi-device";'
                '}'
                '</script>\n<style>',
                1
            )

        if path.endswith('dashboard.html'):
            css = """
/* RESPONSIVE WEB */
html, body {
    width:100%;
    min-height:100vh;
    height:auto;
    overflow:auto;
}
.page {
    width:100%;
    max-width:1200px;
    min-height:100vh;
    height:auto;
    margin:0 auto;
}
.footer { width:100%; }

/* PI: KEEP ORIGINAL 480x320 */
html.pi-device, html.pi-device body {
    width:480px;
    height:320px;
    min-height:320px;
    overflow:hidden;
}
.pi-device .page {
    width:480px;
    height:320px;
    min-height:320px;
    margin:0;
}
.pi-device .save-test,
.pi-device .history-btn {
    display:none !important;
}
@media(max-width:600px) {
    body { overflow:auto; }
    .page { padding:4px; }
    .header { max-width:100%; }
    .hero { width:100%; }
}
"""
        else:
            css = """
/* RESPONSIVE WEB */
html, body {
    width:100%;
    min-height:100vh;
    height:auto;
    overflow:auto;
}
.page {
    width:100%;
    max-width:1200px;
    min-height:100vh;
    height:auto;
    margin:0 auto;
}

/* PI: KEEP ORIGINAL 480x320 */
html.pi-device, html.pi-device body {
    width:480px;
    height:320px;
    min-height:320px;
    overflow:hidden;
}
.pi-device .page {
    width:480px;
    height:320px;
    min-height:320px;
    margin:0;
}
@media(max-width:600px) {
    body { padding:8px; }
    .page { width:100%; }
}
"""
        marker = '</style>'
        if marker not in html:
            print('ไม่พบ style:', path)
            continue
        html = html.replace(marker, css + '\n' + marker, 1)

    elif path.endswith('history.html'):
        css = """
/* RESPONSIVE HISTORY */
html, body {
    width:100%;
    min-height:100%;
    overflow-x:hidden;
}
.page {
    width:100%;
    max-width:1200px;
    margin:0 auto;
}
.panel {
    max-width:100%;
}
"""
        html = html.replace('</style>', css + '\n</style>', 1)

    with open(path, 'w') as f:
        f.write(html)

    print('ปรับแล้ว:', path)

print('เสร็จสิ้น')
