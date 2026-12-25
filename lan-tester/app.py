from flask import Flask, render_template, jsonify, make_response, request
import subprocess
import os
import threading
import time
import re
import socket
import ipaddress
import sqlite3
import csv
import datetime
import io
from concurrent.futures import ThreadPoolExecutor

app = Flask(__name__)


# HISTORY LOGGING PHASE 2
DB_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "lan_tester.db"
)


def init_history_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS tests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            result TEXT,
            ip TEXT,
            gateway TEXT,
            speed TEXT,
            duplex TEXT,
            ping_gateway TEXT,
            ping_internet TEXT
        )
    """)
    conn.commit()
    conn.close()


init_history_db()


def history_text(data, key, default="N/A"):
    value = data.get(key, default)
    if value is None or value == "":
        return default
    return str(value)




# =========================================================
# COMMAND
# =========================================================

def run_cmd(cmd):
    try:
        return subprocess.check_output(
            cmd,
            shell=True,
            universal_newlines=True,
            stderr=subprocess.STDOUT
        ).strip()
    except:
        return ""


# =========================================================
# READ FILE
# =========================================================

def read_file(path, default="N/A"):
    try:
        with open(path, "r") as f:
            value = f.read().strip()

        if value:
            return value

    except:
        pass

    return default


# =========================================================
# INTERFACE
# =========================================================

def get_lan_interface():

    interfaces = run_cmd(
        "ls /sys/class/net"
    ).split()

    for iface in interfaces:

        if iface == "lo":
            continue

        if iface.startswith("wlan"):
            continue

        if iface.startswith("docker"):
            continue

        if iface.startswith("veth"):
            continue

        return iface

    return "eth0"


# =========================================================
# LLDP
# =========================================================

def get_lldp_details(iface):

    info = {
        "switch_name": "N/A",
        "switch_port": "N/A",
        "vlan_id": "N/A",
        "chassis_id": "N/A",
        "port_description": "N/A",
        "system_description": "N/A",
        "management_ip": "N/A",
        "capability": "N/A"
    }

    out = run_cmd(
        "lldpcli show neighbors details"
    )

    if not out:
        return info

    # -----------------------------------------------------
    # หา block ของ eth0 จริง
    # -----------------------------------------------------

    blocks = re.split(
        r"(?=Interface:\s*)",
        out
    )

    selected = ""

    for block in blocks:

        if re.search(
            r"Interface:\s*" + re.escape(iface) + r"\b",
            block,
            re.IGNORECASE
        ):
            selected = block
            break

    if not selected:
        return info

    # -----------------------------------------------------
    # SysName
    # -----------------------------------------------------

    m = re.search(
        r"^\s*SysName:\s*(.+?)\s*$",
        selected,
        re.MULTILINE | re.IGNORECASE
    )

    if m:
        info["switch_name"] = m.group(1).strip()

    # -----------------------------------------------------
    # Chassis ID
    # -----------------------------------------------------

    m = re.search(
        r"^\s*ChassisID:\s*(.+?)\s*$",
        selected,
        re.MULTILINE | re.IGNORECASE
    )

    if m:
        info["chassis_id"] = m.group(1).strip()

    # -----------------------------------------------------
    # PortID
    # -----------------------------------------------------

    m = re.search(
        r"^\s*PortID:\s*(.+?)\s*$",
        selected,
        re.MULTILINE | re.IGNORECASE
    )

    if m:

        value = m.group(1).strip()

        if value.lower().startswith("ifname "):
            value = value[7:].strip()

        info["switch_port"] = value

    # -----------------------------------------------------
    # Port Description
    # -----------------------------------------------------

    m = re.search(
        r"^\s*PortDescr:\s*(.+?)\s*$",
        selected,
        re.MULTILINE | re.IGNORECASE
    )

    if m:

        value = m.group(1).strip()

        if value:
            info["port_description"] = value

    # -----------------------------------------------------
    # VLAN
    #
    # ตัวอย่างจริง:
    #
    # VLAN: 20, pvid: yes
    #
    # เอาเฉพาะ 20
    # -----------------------------------------------------

    m = re.search(
        r"^\s*VLAN:\s*(\d+)",
        selected,
        re.MULTILINE | re.IGNORECASE
    )

    if m:
        info["vlan_id"] = m.group(1).strip()

    # -----------------------------------------------------
    # System Description
    # -----------------------------------------------------

    m = re.search(
        r"^\s*SysDescr:\s*(.+?)\s*$",
        selected,
        re.MULTILINE | re.IGNORECASE
    )

    if m:
        info["system_description"] = m.group(1).strip()

    # -----------------------------------------------------
    # Management Address
    # -----------------------------------------------------

    m = re.search(
        r"^\s*MgmtIP:\s*([0-9]+\.[0-9]+\.[0-9]+\.[0-9]+)",
        selected,
        re.MULTILINE | re.IGNORECASE
    )

    if m:
        info["management_ip"] = m.group(1).strip()

    # -----------------------------------------------------
    # Capability
    # -----------------------------------------------------

    capabilities = re.findall(
        r"^\s*Capability:\s*(.+?)\s*$",
        selected,
        re.MULTILINE | re.IGNORECASE
    )

    if capabilities:

        values = []

        for item in capabilities:

            item = item.strip()

            if item not in values:
                values.append(item)

        info["capability"] = " | ".join(values)

    return info


# =========================================================
# LINK
# =========================================================

def get_link_info(iface):

    carrier = read_file(
        "/sys/class/net/" + iface + "/carrier",
        "0"
    )

    state = read_file(
        "/sys/class/net/" + iface + "/operstate",
        "down"
    )

    speed = read_file(
        "/sys/class/net/" + iface + "/speed",
        "N/A"
    )

    duplex = read_file(
        "/sys/class/net/" + iface + "/duplex",
        "N/A"
    )

    if speed.isdigit():

        if int(speed) > 0:
            speed = speed + " Mbps"

        else:
            speed = "N/A"

    if duplex != "N/A":
        duplex = duplex.capitalize()

    return {
        "carrier": carrier,
        "state": state,
        "speed": speed,
        "duplex": duplex
    }


# =========================================================
# BASIC INTERFACE
# =========================================================

def get_basic_info(iface):

    return {

        "mac": read_file(
            "/sys/class/net/" + iface + "/address"
        ),

        "mtu": read_file(
            "/sys/class/net/" + iface + "/mtu"
        )
    }


# =========================================================
# IP INFORMATION
# =========================================================

def get_ip_info(iface):

    info = {

        "ipv4": "N/A",
        "prefix": "N/A",
        "subnet": "N/A",
        "ipv6": "N/A"
    }

    out = run_cmd(
        "ip addr show " + iface
    )

    if not out:
        return info

    # IPv4
    m = re.search(
        r"\binet\s+([0-9]+\.[0-9]+\.[0-9]+\.[0-9]+)/([0-9]+)",
        out
    )

    if m:

        ip = m.group(1)
        prefix = int(m.group(2))

        info["ipv4"] = ip
        info["prefix"] = "/" + str(prefix)

        # subnet mask
        if prefix == 0:

            mask = 0

        else:

            mask = (
                (0xffffffff << (32 - prefix))
                & 0xffffffff
            )

        info["subnet"] = (
            str((mask >> 24) & 255)
            + "."
            + str((mask >> 16) & 255)
            + "."
            + str((mask >> 8) & 255)
            + "."
            + str(mask & 255)
        )

    # IPv6
    m = re.search(
        r"\binet6\s+([0-9a-fA-F:]+)/([0-9]+)",
        out
    )

    if m:

        info["ipv6"] = (
            m.group(1)
            + "/"
            + m.group(2)
        )

    return info


# =========================================================
# GATEWAY
# =========================================================

def get_gateway(iface):

    out = run_cmd(
        "ip route show default"
    )

    for line in out.splitlines():

        parts = line.split()

        if "default" not in parts:
            continue

        try:

            dev_pos = parts.index("dev")

            device = parts[dev_pos + 1]

            if device != iface:
                continue

            if "via" in parts:

                via_pos = parts.index("via")

                return parts[via_pos + 1]

        except:
            pass

    return "N/A"


# =========================================================
# DEFAULT ROUTE
# =========================================================

def get_default_route(iface):

    out = run_cmd(
        "ip route show default"
    )

    for line in out.splitlines():

        parts = line.split()

        if "default" in parts and "dev" in parts:

            try:

                dev_pos = parts.index("dev")

                device = parts[dev_pos + 1]

                if device == iface:
                    return line.strip()

            except:
                pass

    return "N/A"


# =========================================================
# GATEWAY MAC
# =========================================================

def get_gateway_mac(gateway):

    if gateway == "N/A":
        return "N/A"

    out = run_cmd(
        "ip neigh show " + gateway
    )

    m = re.search(
        r"\blladdr\s+([0-9a-fA-F:]{17})",
        out
    )

    if m:
        return m.group(1)

    return "N/A"


# =========================================================
# DNS
# =========================================================

def get_dns(iface):

    out = run_cmd(
        "grep '^nameserver' /etc/resolv.conf"
    )

    if not out:
        return "N/A"

    dns = []

    for line in out.splitlines():

        parts = line.split()

        if len(parts) >= 2:

            value = parts[1]

            route = run_cmd(
                "ip route get " + value
            )

            if (" dev " + iface) in route:

                if value not in dns:
                    dns.append(value)

    if dns:
        return ", ".join(dns)

    return "N/A"


# =========================================================
# HOSTNAME
# =========================================================

def get_hostname():

    value = run_cmd(
        "hostname"
    )

    return value or "N/A"


# =========================================================
# TRAFFIC
# =========================================================

def get_traffic(iface):

    base = (
        "/sys/class/net/"
        + iface
        + "/statistics/"
    )

    values = {

        "rx_bytes": read_file(
            base + "rx_bytes",
            "0"
        ),

        "tx_bytes": read_file(
            base + "tx_bytes",
            "0"
        ),

        "rx_packets": read_file(
            base + "rx_packets",
            "0"
        ),

        "tx_packets": read_file(
            base + "tx_packets",
            "0"
        ),

        "rx_errors": read_file(
            base + "rx_errors",
            "0"
        ),

        "tx_errors": read_file(
            base + "tx_errors",
            "0"
        ),

        "rx_dropped": read_file(
            base + "rx_dropped",
            "0"
        ),

        "tx_dropped": read_file(
            base + "tx_dropped",
            "0"
        )
    }

    return {

        "rx_bytes": format_bytes(
            values["rx_bytes"]
        ),

        "tx_bytes": format_bytes(
            values["tx_bytes"]
        ),

        "rx_packets": values["rx_packets"],
        "tx_packets": values["tx_packets"],

        "rx_errors": values["rx_errors"],
        "tx_errors": values["tx_errors"],

        "rx_dropped": values["rx_dropped"],
        "tx_dropped": values["tx_dropped"]
    }


# =========================================================
# FORMAT BYTES
# =========================================================

def format_bytes(value):

    try:
        size = float(value)

    except:
        return "N/A"

    units = [
        "B",
        "KB",
        "MB",
        "GB",
        "TB"
    ]

    index = 0

    while (
        size >= 1024
        and index < len(units) - 1
    ):

        size = size / 1024.0
        index += 1

    if index == 0:
        return str(int(size)) + " " + units[index]

    return str(round(size, 2)) + " " + units[index]


# =========================================================
# PING
# =========================================================

def ping_host(host, iface="eth0"):

    if not host or host == "N/A":
        return "FAIL"

    out = run_cmd(
        "ping -I " + iface + " -c 1 -W 1 " + host
    )

    if "bytes from" not in out:
        return "FAIL"

    m = re.search(
        r"time[=<]([0-9.]+)\\s*ms",
        out
    )

    if m:
        return (
            "PASS ("
            + m.group(1)
            + "ms)"
        )

    return "PASS"


# =========================================================
# NETWORK TEST API
# =========================================================

@app.route("/api/test", methods=["GET", "POST"])
def do_test():

    iface = get_lan_interface()

    link = get_link_info(iface)

    basic = get_basic_info(iface)

    # -----------------------------------------------------
    # LINK STATE
    # -----------------------------------------------------

    connected = (
        link["carrier"] == "1"
        and link["state"].lower() == "up"
    )

    # -----------------------------------------------------
    # NO CABLE
    # -----------------------------------------------------

    if not connected:

        data = {

            "connected": False,

            "interface": iface,
            "hostname": get_hostname(),

            "switch": "N/A",
            "port": "N/A",
            "vlan": "N/A",

            "chassis_id": "N/A",
            "port_description": "N/A",
            "switch_capability": "N/A",
            "switch_management_ip": "N/A",

            "ipv4": "N/A",
            "ip": "N/A",
            "prefix": "N/A",
            "subnet": "N/A",
            "ipv6": "N/A",

            "mac": basic["mac"],
            "mtu": basic["mtu"],

            "link_state": link["state"].upper(),
            "speed": "DISCONNECTED",
            "duplex": "N/A",

            "gateway": "N/A",
            "gateway_mac": "N/A",
            "dns": get_dns(),
            "route": "N/A",

            "gw_ping": "FAIL",
            "inet_ping": "FAIL",

            "rx_bytes": "0 B",
            "tx_bytes": "0 B",

            "rx_packets": "0",
            "tx_packets": "0",

            "rx_errors": "0",
            "tx_errors": "0",

            "rx_dropped": "0",
            "tx_dropped": "0",

            "status_title": "NO CABLE",
            "status_sub": "PLEASE PLUG IN LAN CABLE",
            "status_class": "fail",
            "badge_text": "NO LINK"
        }

        response = make_response(
            jsonify(data)
        )

        response.headers[
            "Cache-Control"
        ] = "no-cache, no-store, must-revalidate"

        return response

    # -----------------------------------------------------
    # LLDP
    # -----------------------------------------------------

    lldp = get_lldp_details(iface)

    # -----------------------------------------------------
    # IP
    # -----------------------------------------------------

    ip = get_ip_info(iface)

    # -----------------------------------------------------
    # ROUTING
    # -----------------------------------------------------

    gateway = get_gateway(iface)

    route = get_default_route(iface)

    gateway_mac = get_gateway_mac(
        gateway
    )

    # -----------------------------------------------------
    # DNS
    # -----------------------------------------------------

    dns = get_dns(iface)

    # -----------------------------------------------------
    # TRAFFIC
    # -----------------------------------------------------

    traffic = get_traffic(iface)

    # -----------------------------------------------------
    # CONNECTIVITY
    # -----------------------------------------------------

    gateway_ping = ping_host(
        gateway, iface
    )

    internet_ping = ping_host(
        "8.8.8.8", iface
    )

    # -----------------------------------------------------
    # STATUS
    # -----------------------------------------------------

    has_ip = (
        ip["ipv4"] != "N/A"
    )

    gateway_ok = (
        gateway_ping.startswith("PASS")
    )

    internet_ok = (
        internet_ping.startswith("PASS")
    )

    if (
        has_ip
        and gateway_ok
        and internet_ok
    ):

        status_title = "PASS"
        status_sub = "NETWORK ONLINE"
        status_class = "pass"
        badge_text = "ONLINE"

    elif (
        has_ip
        and gateway_ok
    ):

        status_title = "LIMITED"
        status_sub = "LOCAL NETWORK OK"
        status_class = "testing"
        badge_text = "NO INTERNET"

    elif has_ip:

        status_title = "LIMITED"
        status_sub = "IP ASSIGNED / GATEWAY FAIL"
        status_class = "testing"
        badge_text = "LIMITED"

    else:

        status_title = "FAIL"
        status_sub = "NO IP ADDRESS"
        status_class = "fail"
        badge_text = "NO IP"

    # -----------------------------------------------------
    # FULL RESULT
    # -----------------------------------------------------

    data = {

        "connected": True,

        # SYSTEM
        "interface": iface,
        "hostname": get_hostname(),

        # LLDP / SWITCH
        "switch": lldp["switch_name"],
        "port": lldp["switch_port"],
        "vlan": lldp["vlan_id"],

        "chassis_id": lldp["chassis_id"],
        "port_description": lldp["port_description"],
        "switch_capability": lldp["capability"],
        "switch_management_ip": lldp["management_ip"],

        # IP
        "ipv4": ip["ipv4"],
        "ip": ip["ipv4"],
        "prefix": ip["prefix"],
        "subnet": ip["subnet"],
        "ipv6": ip["ipv6"],

        # INTERFACE
        "mac": basic["mac"],
        "mtu": basic["mtu"],

        # LINK
        "link_state": link["state"].upper(),
        "speed": link["speed"],
        "duplex": link["duplex"],

        # ROUTING
        "gateway": gateway,
        "gateway_mac": gateway_mac,
        "dns": dns,
        "route": route,

        # CONNECTIVITY
        "gw_ping": gateway_ping,
        "inet_ping": internet_ping,

        # TRAFFIC
        "rx_bytes": traffic["rx_bytes"],
        "tx_bytes": traffic["tx_bytes"],

        "rx_packets": traffic["rx_packets"],
        "tx_packets": traffic["tx_packets"],

        "rx_errors": traffic["rx_errors"],
        "tx_errors": traffic["tx_errors"],

        "rx_dropped": traffic["rx_dropped"],
        "tx_dropped": traffic["tx_dropped"],

        # STATUS
        "status_title": status_title,
        "status_sub": status_sub,
        "status_class": status_class,
        "badge_text": badge_text
    }

    response = make_response(
        jsonify(data)
    )

    response.headers[
        "Cache-Control"
    ] = "no-cache, no-store, must-revalidate"

    return response



# =========================================================
# TEST HISTORY API
# =========================================================

@app.route("/api/history/save", methods=["POST"])
def save_test_history():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Invalid test data"
        }), 400

    timestamp = datetime.datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    values = (
        timestamp,
        history_text(data, "status_title", "UNKNOWN"),
        history_text(data, "ip", history_text(data, "ipv4")),
        history_text(data, "gateway"),
        history_text(data, "speed"),
        history_text(data, "duplex"),
        history_text(data, "gw_ping"),
        history_text(data, "inet_ping")
    )

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO tests (
            timestamp, result, ip, gateway,
            speed, duplex, ping_gateway, ping_internet
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, values)

    record_id = cursor.lastrowid
    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "id": record_id,
        "timestamp": timestamp
    })


@app.route("/api/history", methods=["GET"])
def get_test_history():

    limit = request.args.get("limit", "100")

    try:
        limit = int(limit)
    except:
        limit = 100

    limit = max(1, min(limit, 500))

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    rows = conn.execute("""
        SELECT id, timestamp, result, ip, gateway,
               speed, duplex, ping_gateway, ping_internet
        FROM tests
        ORDER BY id DESC
        LIMIT ?
    """, (limit,)).fetchall()

    records = [dict(row) for row in rows]
    conn.close()

    return jsonify({
        "success": True,
        "count": len(records),
        "records": records
    })


@app.route("/api/history/export.csv", methods=["GET"])
def export_test_history():

    conn = sqlite3.connect(DB_PATH)

    rows = conn.execute("""
        SELECT id, timestamp, result, ip, gateway,
               speed, duplex, ping_gateway, ping_internet
        FROM tests
        ORDER BY id DESC
    """).fetchall()

    conn.close()

    output = io.StringIO()
    output.write(u"\ufeff")

    writer = csv.writer(output)
    writer.writerow([
        "ID", "Timestamp", "Result", "IPv4", "Gateway",
        "Speed", "Duplex", "Gateway Ping", "Internet Ping"
    ])

    for row in rows:
        writer.writerow(row)

    response = make_response(output.getvalue())
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    response.headers[
        "Content-Disposition"
    ] = "attachment; filename=lan_tester_history.csv"

    return response


# =========================================================
# HOME
# =========================================================

@app.route("/")
def index():

    page = request.args.get("page", "")

    if page == "details":
        return render_template(
            "details.html"
        )

    if page == "history":
        return render_template(
            "history.html"
        )

    return render_template(
        "dashboard.html"
    )


# =========================================================
# MOBILE FIELD TESTER
# =========================================================


# =========================================================
# MOBILE IP SCANNER - ETH0 ONLY
# =========================================================


@app.route("/api/scan")
def api_scan():
    iface = "eth0"
    info = get_ip_info(iface)

    if info["ipv4"] == "N/A" or info["prefix"] == "N/A":
        return jsonify({
            "success": False,
            "message": "ETH0 has no IPv4 address",
            "devices": []
        })

    try:
        network = ipaddress.ip_network(
            info["ipv4"] + info["prefix"], strict=False
        )
    except:
        return jsonify({
            "success": False,
            "message": "Invalid LAN network",
            "devices": []
        })

    if network.num_addresses > 256:
        return jsonify({
            "success": False,
            "message": "Network is larger than /24. Scan limited for Raspberry Pi 2.",
            "devices": []
        })

    local_ip = info["ipv4"]
    hosts = [
        str(address) for address in network.hosts()
        if str(address) != local_ip
    ]

    def check_host(host):
        try:
            proc = subprocess.Popen(
                ["ping", "-I", iface, "-c", "1", "-W", "1", host],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT
            )
            proc.communicate()
            return proc.returncode == 0
        except:
            return False

    with ThreadPoolExecutor(max_workers=16) as pool:
        results = list(pool.map(check_host, hosts))

    found = {}

    for host, alive in zip(hosts, results):
        if alive:
            found[host] = {
                "ip": host,
                "mac": "N/A",
                "hostname": "Unknown",
                "vendor": "Unknown",
                "status": "PING"
            }

    arp = run_cmd("ip neigh show dev eth0")

    for line in arp.splitlines():
        parts = line.split()

        if len(parts) < 2:
            continue

        host = parts[0]

        try:
            address = ipaddress.ip_address(host)
        except:
            continue

        if address not in network or host == local_ip:
            continue

        if "FAILED" in parts or "INCOMPLETE" in parts:
            continue

        if host not in found:
            found[host] = {
                "ip": host,
                "mac": "N/A",
                "hostname": "Unknown",
                "vendor": "Unknown",
                "status": "ARP"
            }

        if "lladdr" in parts:
            index = parts.index("lladdr")
            if index + 1 < len(parts):
                found[host]["mac"] = parts[index + 1]

    # Load local IEEE OUI database
    oui_paths = [
        "/usr/share/ieee-data/oui.txt",
        "/usr/share/misc/oui.txt",
        "/var/lib/ieee-data/oui.txt",
        "/usr/share/hwdata/oui.txt"
    ]

    oui_db = {}

    for path in oui_paths:
        if os.path.isfile(path):
            try:
                with open(path, "r") as f:
                    for line in f:
                        match = re.match(
                            r"^\s*([0-9A-Fa-f]{2}-[0-9A-Fa-f]{2}-[0-9A-Fa-f]{2})\s+\(hex\)\s+(.+?)\s*$",
                            line
                        )

                        if match:
                            prefix = match.group(1).replace("-", "").upper()
                            vendor = match.group(2).strip()
                            oui_db[prefix] = vendor

                if oui_db:
                    break
            except:
                pass

    def lookup_hostname(host):
        old_timeout = socket.getdefaulttimeout()
        try:
            socket.setdefaulttimeout(0.8)
            name = socket.gethostbyaddr(host)[0]
            if name and name != host:
                return name.rstrip(".")
        except:
            pass
        finally:
            socket.setdefaulttimeout(old_timeout)
        return "Unknown"

    def lookup_device(device):
        mac = device["mac"]
        if mac != "N/A":
            prefix = re.sub(r"[^0-9A-Fa-f]", "", mac)[:6].upper()
            if prefix in oui_db:
                device["vendor"] = oui_db[prefix]

        return device

    devices = list(found.values())

    with ThreadPoolExecutor(max_workers=8) as pool:
        devices = list(pool.map(lookup_device, devices))
        hostnames = list(pool.map(
            lookup_hostname, [d["ip"] for d in devices]
        ))

    for device, hostname in zip(devices, hostnames):
        device["hostname"] = hostname


    # =====================================================
    # MDNS DEVICE DISCOVERY - ETH0 ONLY
    # =====================================================

    for device in found.values():
        device["device_type"] = "Unknown"
        device["model"] = "Unknown"
        device["manufacturer"] = "Unknown"
        device["model_hint"] = "N/A"
        device["services"] = []
        device["evidence"] = []

    try:
        mdns_output = subprocess.check_output(
            ["avahi-browse", "-a", "-r", "-t", "-p"],
            stderr=subprocess.STDOUT,
            universal_newlines=True,
            timeout=8
        )
    except:
        mdns_output = ""

    def decode_avahi(value):
        return re.sub(
            r"\\([0-7]{3})",
            lambda match: chr(int(match.group(1), 8)),
            value
        )

    mdns_devices = {}

    for line in mdns_output.splitlines():

        if not line.startswith("="):
            continue

        parts = line.split(";", 8)

        if len(parts) < 8:
            continue

        if parts[1] != "eth0" or parts[2] != "IPv4":
            continue

        advertised_name = decode_avahi(parts[3])
        service_type = decode_avahi(parts[4])
        hostname_mdns = decode_avahi(parts[6]).rstrip(".")
        host = decode_avahi(parts[7])

        try:
            address = ipaddress.ip_address(host)
        except:
            continue

        if address not in network or host == local_ip:
            continue

        txt_text = parts[8] if len(parts) > 8 else ""
        txt_items = re.findall(r'"([^"]*)"', txt_text)

        txt = {}

        for item in txt_items:
            item = decode_avahi(item)
            if "=" in item:
                key, value = item.split("=", 1)
                txt[key.lower()] = value.strip()

        if host not in mdns_devices:
            mdns_devices[host] = {
                "name": advertised_name,
                "hostname": hostname_mdns,
                "services": [],
                "txt": {}
            }

        item = mdns_devices[host]

        if service_type not in item["services"]:
            item["services"].append(service_type)

        for key, value in txt.items():
            if value and key not in item["txt"]:
                item["txt"][key] = value

    for host, mdns in mdns_devices.items():

        if host not in found:
            found[host] = {
                "ip": host,
                "mac": "N/A",
                "hostname": "Unknown",
                "vendor": "Unknown",
                "status": "MDNS",
                "device_type": "Unknown",
                "model": "Unknown",
                "manufacturer": "Unknown",
                "model_hint": "N/A",
                "services": [],
                "evidence": []
            }

        device = found[host]
        txt = mdns["txt"]
        services = mdns["services"]

        device["services"] = services

        if device["hostname"] == "Unknown":
            name = mdns["hostname"]

            if name.endswith(".local"):
                name = name[:-6]

            if name and name != host:
                device["hostname"] = name
            elif mdns["name"]:
                device["hostname"] = mdns["name"]

        service_text = " ".join(services).lower()

        has_printer = (
            "printer" in service_text or
            "_ipp" in service_text or
            txt.get("type", "").lower() == "printer"
        )

        has_scanner = (
            "scanner" in service_text or
            "_uscan" in service_text
        )

        if has_printer and has_scanner:
            device["device_type"] = "Printer / Scanner"
        elif has_printer:
            device["device_type"] = "Printer"
        elif has_scanner:
            device["device_type"] = "Scanner"

        manufacturer = (
            txt.get("usb_mfg") or
            txt.get("mfg") or
            ""
        )

        if manufacturer:
            device["manufacturer"] = manufacturer
            device["vendor"] = manufacturer
            device["evidence"].append(
                "mDNS manufacturer: " + manufacturer
            )

        model = (
            txt.get("usb_mdl") or
            txt.get("mdl") or
            ""
        )

        if not model and txt.get("product"):
            model = txt["product"].strip().strip("()")

        if not model and txt.get("ty"):
            model = txt["ty"]

        if model:
            device["model"] = model
            device["evidence"].append(
                "mDNS model: " + model
            )

        # Generic device-info model is only a hint,
        # not a confirmed hardware model.
        if txt.get("model"):
            device["model_hint"] = txt["model"]
            device["evidence"].append(
                "mDNS model hint: " + txt["model"]
            )

        for service in services:
            evidence = "mDNS service: " + service

            if evidence not in device["evidence"]:
                device["evidence"].append(evidence)

    devices.sort(key=lambda item: tuple(
        int(part) for part in item["ip"].split(".")
    ))

    return jsonify({
        "success": True,
        "interface": iface,
        "local_ip": local_ip,
        "network": str(network),
        "total_scanned": len(hosts),
        "found": len(devices),
        "devices": devices
    })

@app.route("/mobile/scanner")
def mobile_scanner():
    return render_template("mobile/scanner.html")


@app.route("/mobile")
def mobile_dashboard():
    return render_template("mobile/index.html")


# =========================================================
# EXIT
# =========================================================

@app.route("/app-exit")
def app_exit():

    return """
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <title>Exit</title>
    </head>
    <body>
        Exiting...
    </body>
    </html>
    """


# =========================================================
# MAIN
# =========================================================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000
    )
