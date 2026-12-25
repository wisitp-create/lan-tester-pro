import os
import io
import shutil
import re
import sys

BASE = os.path.expanduser("~/lan-tester")
APP = os.path.join(BASE, "app.py")
DASH = os.path.join(BASE, "templates", "dashboard.html")
HISTORY = os.path.join(BASE, "templates", "history.html")
BACKUP = os.path.join(BASE, "backup_history_ui_phase3")

def read(path):
    with io.open(path, "r", encoding="utf-8") as f:
        return f.read()

def write(path, data):
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(data)

app = read(APP)
dash = read(DASH)

if "HISTORY UI PHASE 3" in app or "HISTORY UI PHASE 3" in dash:
    print("STOP: Phase 3 marker already exists. No files changed.")
    sys.exit(1)

if 'page == "history"' in app:
    print("STOP: History page route already exists. No files changed.")
    sys.exit(1)

if 'id="history-actions"' in dash:
    print("STOP: History buttons already exist. No files changed.")
    sys.exit(1)

# Verify exact insertion points before changing anything.
if 'var xhrBusy = false;' not in dash:
    raise Exception("Dashboard JavaScript insertion point not found")

if 'function applyResult(data){' not in dash:
    raise Exception("applyResult function not found")

if '    <div class="footer">' not in dash:
    raise Exception("Dashboard footer not found")

if '    if page == "details":' not in app:
    raise Exception("Home route insertion point not found")

if '    output.write(' not in app:
    raise Exception("CSV BOM line not found")

if not os.path.isdir(os.path.join(BASE, "templates")):
    raise Exception("templates directory not found")

# Backup originals.
if not os.path.isdir(BACKUP):
    os.makedirs(BACKUP)

shutil.copy2(APP, os.path.join(BACKUP, "app.py"))
shutil.copy2(DASH, os.path.join(BACKUP, "dashboard.html"))

# ---------------- APP ROUTE ----------------

old = '''    if page == "details":
        return render_template(
            "details.html"
        )
'''
new = '''    if page == "details":
        return render_template(
            "details.html"
        )

    if page == "history":
        return render_template(
            "history.html"
        )
'''
if old not in app:
    raise Exception("Could not safely patch home route")

app = app.replace(old, new, 1)

# Correct CSV BOM source: one actual Unicode BOM at runtime.
app, count = re.subn(
    r'    output\.write\(u".*?"\)',
    r'    output.write(u"\ufeff")',
    app,
    count=1
)
if count != 1:
    raise Exception("Could not patch CSV BOM")

# ---------------- DASHBOARD HTML ----------------

actions = '''
    <!-- HISTORY UI PHASE 3 -->
    <div id="history-actions" class="history-actions">
        <button class="btn save-test" onclick="saveCurrentTest()">
            SAVE TEST
        </button>
        <button class="btn history-btn" onclick="openHistory()">
            HISTORY
        </button>
    </div>
'''

dash = dash.replace(
    '    <div class="footer">',
    actions + '\n    <div class="footer">',
    1
)

# Keep existing DETAILS and EXIT buttons and their order unchanged.
css = '''
/* HISTORY UI PHASE 3 */
.history-actions {
    display: flex;
    gap: 8px;
    width: 100%;
    margin: 8px 0;
}
.history-actions .btn {
    min-width: 0;
    flex: 1;
    min-height: 40px;
    height: auto;
    margin: 0;
    border-radius: 8px;
    color: #fff;
    font-size: 12px;
    font-weight: 900;
}
.save-test {
    background: linear-gradient(180deg, #13b981, #087d59);
}
.history-btn {
    background: linear-gradient(180deg, #287edb, #1553a5);
}
.history-actions button:active {
    opacity: .72;
}
'''

pos = dash.rfind("</style>")
if pos < 0:
    raise Exception("Dashboard style closing tag not found")
dash = dash[:pos] + css + "\n" + dash[pos:]

dash = dash.replace(
    'var xhrBusy = false;',
    'var xhrBusy = false;\nvar latestTestData = null;',
    1
)

old_apply = '''function applyResult(data){

    if(!data){
        return;
    }
'''
new_apply = '''function applyResult(data){

    if(!data){
        return;
    }

    latestTestData = data;
'''
if old_apply not in dash:
    raise Exception("Could not safely patch applyResult")
dash = dash.replace(old_apply, new_apply, 1)

functions = r'''
/* ================= HISTORY UI PHASE 3 ================= */

function openHistory(){
    window.location.href =
        "/?page=history&v=" + new Date().getTime();
}

function saveCurrentTest(){

    if(!latestTestData){
        alert("No test result available yet.");
        return;
    }

    var data = latestTestData;

    var payload = {
        status_title: data.status_title ||
            (data.connected === false ? "FAIL" : "PASS"),
        ip: data.ip || data.ipv4 || "N/A",
        gateway: data.gateway || "N/A",
        speed: data.speed || "N/A",
        duplex: data.duplex || "N/A",
        gw_ping: data.gw_ping || "N/A",
        inet_ping: data.inet_ping || "N/A"
    };

    var xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/history/save", true);
    xhr.setRequestHeader(
        "Content-Type",
        "application/json;charset=UTF-8"
    );

    xhr.onreadystatechange = function(){
        if(xhr.readyState !== 4){
            return;
        }

        if(xhr.status >= 200 && xhr.status < 300){
            try{
                var result = JSON.parse(xhr.responseText);
                if(result.success){
                    alert("Test saved successfully. ID: " + result.id);
                    return;
                }
            }catch(e){}
        }

        alert("Could not save test history.");
    };

    xhr.onerror = function(){
        alert("Network error while saving.");
    };

    xhr.send(JSON.stringify(payload));
}

'''

marker = '/* ================= CLOCK ================= */'
if marker not in dash:
    raise Exception("Dashboard clock insertion point not found")
dash = dash.replace(marker, functions + marker, 1)

# ---------------- HISTORY TEMPLATE ----------------

history_html = u'''<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>LAN TESTER - HISTORY</title>
<style>
* { box-sizing: border-box; }
body {
    margin: 0;
    padding: 16px;
    background: #020913;
    color: #eef6ff;
    font-family: Arial, sans-serif;
}
.page {
    width: 100%;
    max-width: 1200px;
    margin: auto;
}
.header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 12px;
    padding: 12px 4px;
    border-bottom: 1px solid #1673a9;
}
h2 {
    margin: 0;
    color: #eaf6ff;
    font-size: 22px;
}
.actions {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
}
button, .export {
    display: inline-block;
    border: 0;
    border-radius: 8px;
    padding: 12px 16px;
    color: white;
    font-size: 13px;
    font-weight: bold;
    text-decoration: none;
    cursor: pointer;
}
.back { background: #53677d; }
.export { background: #087d59; }
.panel {
    margin-top: 16px;
    padding: 14px;
    background: #0a1b2b;
    border: 1px solid #17466b;
    border-radius: 12px;
    overflow-x: auto;
}
.summary {
    margin-bottom: 12px;
    color: #8ecbff;
    font-size: 13px;
}
table {
    width: 100%;
    border-collapse: collapse;
    min-width: 760px;
    font-size: 13px;
}
th, td {
    padding: 11px 9px;
    text-align: left;
    border-bottom: 1px solid #1a344b;
    white-space: nowrap;
}
th {
    color: #78bdff;
    background: #10283e;
}
td { color: #e3edf7; }
.pass { color: #36d99a; font-weight: bold; }
.fail { color: #ff6675; font-weight: bold; }
.empty {
    padding: 28px;
    text-align: center;
    color: #9bb0c5;
}
#message {
    color: #ffb7b7;
    padding: 12px 0;
}
@media(max-width:600px) {
    body { padding: 9px; }
    .header { align-items: flex-start; }
    h2 { font-size: 19px; }
    button, .export { padding: 11px 12px; }
    .panel { padding: 8px; }
}
</style>
</head>
<body>
<div class="page">
    <div class="header">
        <h2>LAN TESTER / HISTORY</h2>
        <div class="actions">
            <a class="export" href="/api/history/export.csv">EXPORT CSV</a>
            <button class="back" onclick="goBack()">BACK</button>
        </div>
    </div>

    <div class="panel">
        <div class="summary" id="summary">Loading history...</div>
        <div id="message"></div>
        <div id="table-area"></div>
    </div>
</div>

<script>
function esc(value){
    return String(value === null || value === undefined ? "" : value)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

function goBack(){
    window.location.href = "/";
}

function loadHistory(){
    var xhr = new XMLHttpRequest();
    xhr.open("GET", "/api/history?limit=500&_t=" + new Date().getTime(), true);

    xhr.onreadystatechange = function(){
        if(xhr.readyState !== 4){
            return;
        }

        if(xhr.status !== 200){
            document.getElementById("message").innerHTML =
                "Unable to load history. HTTP " + xhr.status;
            return;
        }

        var data;
        try{
            data = JSON.parse(xhr.responseText);
        }catch(e){
            document.getElementById("message").innerHTML =
                "Invalid server response.";
            return;
        }

        var records = data.records || [];
        document.getElementById("summary").innerHTML =
            "TOTAL RECORDS: " + esc(data.count || 0);

        if(records.length === 0){
            document.getElementById("table-area").innerHTML =
                '<div class="empty">No saved tests yet.</div>';
            return;
        }

        var html = '<table><thead><tr>' +
            '<th>ID</th><th>DATE / TIME</th><th>RESULT</th>' +
            '<th>IPv4</th><th>GATEWAY</th><th>SPEED</th>' +
            '<th>DUPLEX</th><th>GW PING</th><th>INTERNET PING</th>' +
            '</tr></thead><tbody>';

        for(var i = 0; i < records.length; i++){
            var r = records[i];
            var result = String(r.result || "");
            var cls = result.indexOf("PASS") === 0 ? "pass" : "fail";

            html += "<tr>" +
                "<td>" + esc(r.id) + "</td>" +
                "<td>" + esc(r.timestamp) + "</td>" +
                '<td class="' + cls + '">' + esc(result) + "</td>" +
                "<td>" + esc(r.ip) + "</td>" +
                "<td>" + esc(r.gateway) + "</td>" +
                "<td>" + esc(r.speed) + "</td>" +
                "<td>" + esc(r.duplex) + "</td>" +
                "<td>" + esc(r.ping_gateway) + "</td>" +
                "<td>" + esc(r.ping_internet) + "</td>" +
                "</tr>";
        }

        html += "</tbody></table>";
        document.getElementById("table-area").innerHTML = html;
    };

    xhr.onerror = function(){
        document.getElementById("message").innerHTML =
            "Network error while loading history.";
    };

    xhr.send(null);
}

loadHistory();
</script>
</body>
</html>
'''

# Write only after all validations and transformations succeeded.
write(APP, app)
write(DASH, dash)
write(HISTORY, history_html)

print("Phase 3 files installed.")
print("Backups:", BACKUP)
