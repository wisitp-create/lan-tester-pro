import os
import shutil

path = "templates/dashboard.html"
backup_dir = "backup_dashboard_phase4"

with open(path, "r") as f:
    html = f.read()

if 'onclick="saveCurrentTest()"' in html:
    raise Exception("SAVE TEST already exists. Stop to avoid duplicate buttons.")

if '<div class="footer">' not in html:
    raise Exception("Footer not found.")

if 'function applyResult(data){' not in html:
    raise Exception("applyResult not found.")

if '/* ================= CLOCK ================= */' not in html:
    raise Exception("JavaScript insertion point not found.")

# Backup original
if not os.path.exists(backup_dir):
    os.makedirs(backup_dir)

shutil.copy2(path, os.path.join(backup_dir, "dashboard.html"))

# Add button styles
css_marker = "/* ================= MESSAGE ================= */"
css_add = """
.save-test{
    background:linear-gradient(180deg,#13b981,#087d59);
}
.history-btn{
    background:linear-gradient(180deg,#1684ed,#0865ca);
}
"""
html = html.replace(css_marker, css_add + "\n" + css_marker, 1)

# Add buttons without removing existing buttons
footer_marker = '    <div class="footer">'
buttons = """    <div class="footer">

        <button class="btn save-test" onclick="saveCurrentTest()">
            SAVE
        </button>

        <button class="btn history-btn" onclick="openHistory()">
            HISTORY
        </button>
"""
html = html.replace(footer_marker, buttons, 1)

# Keep latest API result for manual saving
html = html.replace(
    "var xhrBusy = false;",
    "var xhrBusy = false;\nvar latestTestData = null;\nvar saveBusy = false;",
    1
)

html = html.replace(
    """function applyResult(data){

    if(!data){
        return;
    }
""",
    """function applyResult(data){

    if(!data){
        return;
    }

    latestTestData = data;
""",
    1
)

# Add navigation and save functions
marker = "/* ================= CLOCK ================= */"

functions = r'''
/* ================= HISTORY ACTIONS ================= */

function openHistory(){
    window.location.href = "/?page=history&v=" + new Date().getTime();
}

function saveCurrentTest(){

    if(saveBusy){
        return;
    }

    if(!latestTestData){
        alert("Please wait for the network test result.");
        return;
    }

    var d = latestTestData;

    var payload = {
        status_title: d.status_title || (d.connected === false ? "FAIL" : "PASS"),
        ip: d.ip || d.ipv4 || "N/A",
        gateway: d.gateway || "N/A",
        speed: d.speed || d.link_state || "N/A",
        duplex: d.duplex || "N/A",
        gw_ping: d.gw_ping || "N/A",
        inet_ping: d.inet_ping || "N/A"
    };

    saveBusy = true;

    var xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/history/save", true);
    xhr.setRequestHeader("Content-Type", "application/json");

    xhr.onreadystatechange = function(){

        if(xhr.readyState !== 4){
            return;
        }

        saveBusy = false;

        if(xhr.status === 200){
            try{
                var result = JSON.parse(xhr.responseText);
                if(result.success){
                    alert("TEST SAVED - ID: " + result.id);
                }else{
                    alert("Unable to save test.");
                }
            }catch(e){
                alert("Invalid server response.");
            }
        }else{
            alert("SAVE FAILED - HTTP " + xhr.status);
        }
    };

    xhr.onerror = function(){
        saveBusy = false;
        alert("Network error while saving.");
    };

    xhr.send(JSON.stringify(payload));
}

'''

html = html.replace(marker, functions + marker, 1)

with open(path, "w") as f:
    f.write(html)

print("Dashboard SAVE TEST and HISTORY installed.")
print("Backup:", backup_dir + "/dashboard.html")
