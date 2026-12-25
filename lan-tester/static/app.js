(function () {

    function $(id) {
        return document.getElementById(id);
    }

    function setText(id, value) {
        var el = $(id);

        if (!el) {
            return;
        }

        if (value === undefined ||
            value === null ||
            value === "") {
            value = "N/A";
        }

        el.textContent = String(value);
    }

    /* CLOCK */

    function updateClock() {
        var now = new Date();

        var h = String(now.getHours()).padStart(2, "0");
        var m = String(now.getMinutes()).padStart(2, "0");
        var s = String(now.getSeconds()).padStart(2, "0");

        setText("clock", h + ":" + m + ":" + s);
    }

    updateClock();
    setInterval(updateClock, 1000);


    /* VALUE */

    function safe(value) {
        if (value === undefined ||
            value === null ||
            value === "") {
            return "N/A";
        }

        return value;
    }


    /* RESULT COLOR */

    function colorResult(id, value) {

        var el = $(id);

        if (!el) {
            return;
        }

        el.classList.remove(
            "pass-text",
            "fail-text",
            "na-text"
        );

        var text = String(safe(value)).toUpperCase();

        if (
            text.indexOf("PASS") >= 0 ||
            text.indexOf("OK") >= 0 ||
            text.indexOf("UP") >= 0 ||
            text.indexOf("FULL") >= 0
        ) {
            el.classList.add("pass-text");
        }
        else if (
            text.indexOf("FAIL") >= 0 ||
            text.indexOf("DOWN") >= 0 ||
            text.indexOf("ERROR") >= 0
        ) {
            el.classList.add("fail-text");
        }
        else {
            el.classList.add("na-text");
        }
    }


    /* UPDATE RESULT */

    function updateResult(data) {

        var physical = data.physical || {};
        var network = data.network || {};
        var connectivity = data.connectivity || {};
        var sw = data.switch || {};

        var gateway = connectivity.gateway || {};
        var internet = connectivity.internet || {};
        var dns = connectivity.dns || {};
        var tcp = connectivity.tcp || {};

        /* DEVICE */

        setText(
            "switch",
            sw.name || data.switch_name || data.switch
        );

        setText(
            "port",
            sw.port || data.port
        );

        setText(
            "vlan",
            sw.vlan || data.vlan
        );

        setText(
            "ip",
            network.ip
        );

        setText(
            "mac",
            physical.mac
        );


        /* CONNECTIVITY */

        setText(
            "link",
            physical.link && physical.speed
                ? physical.link + " / " + physical.speed
                : physical.link || physical.speed
        );

        setText(
            "gatewayPing",
            gateway.status
                ? gateway.status + " " + safe(gateway.avg)
                : "N/A"
        );

        setText(
            "internetPing",
            internet.status
                ? internet.status + " " + safe(internet.avg)
                : "N/A"
        );

        setText(
            "response",
            data.response_time ||
            gateway.avg ||
            "N/A"
        );


        /* NETWORK */

        setText(
            "gateway",
            network.gateway
        );

        setText(
            "dns",
            network.dns
        );

        setText(
            "prefix",
            network.prefix
        );

        setText(
            "duplex",
            physical.duplex
        );

        setText(
            "autoneg",
            physical.autoneg
        );


        /* EXTRA */

        setText(
            "dnsTest",
            dns.status
                ? dns.status + " " + safe(dns.time)
                : "N/A"
        );

        setText(
            "tcpTest",
            tcp.status
                ? tcp.status + " " + safe(tcp.time)
                : "N/A"
        );

        setText(
            "devices",
            data.discovery
                ? data.discovery.length
                : 0
        );

        setText(
            "mtu",
            physical.mtu
        );

        setText(
            "result",
            data.result
        );


        /* STATUS */

        var result =
            String(data.result || "FAIL").toUpperCase();

        var statusBox = $("statusBox");

        statusBox.classList.remove(
            "pass",
            "fail",
            "testing"
        );

        if (result === "PASS") {

            statusBox.classList.add("pass");

            setText(
                "statusText",
                "ONLINE"
            );

            setText(
                "statusSub",
                "NETWORK OK"
            );

            setText(
                "badge",
                "PASS"
            );

        } else {

            statusBox.classList.add("fail");

            setText(
                "statusText",
                "OFFLINE"
            );

            setText(
                "statusSub",
                "NETWORK ERROR"
            );

            setText(
                "badge",
                "FAIL"
            );
        }

        colorResult("result", data.result);

        setText(
            "message",
            "TEST COMPLETE"
        );
    }


    /* START TEST */

    $("startButton").addEventListener(
        "click",
        function (event) {

            event.preventDefault();
            event.stopPropagation();

            var button = $("startButton");

            button.disabled = true;

            $("detailsButton").disabled = true;

            var statusBox = $("statusBox");

            statusBox.classList.remove(
                "pass",
                "fail"
            );

            statusBox.classList.add(
                "testing"
            );

            setText(
                "statusText",
                "TESTING..."
            );

            setText(
                "statusSub",
                "PLEASE WAIT"
            );

            setText(
                "badge",
                "RUN"
            );

            setText(
                "message",
                "RUNNING NETWORK TEST..."
            );


            fetch(
                "/api/test",
                {
                    method: "GET",
                    cache: "no-store"
                }
            )
            .then(function (response) {

                if (!response.ok) {
                    throw new Error(
                        "HTTP " + response.status
                    );
                }

                return response.json();
            })
            .then(function (data) {

                updateResult(data);

            })
            .catch(function (error) {

                console.log(error);

                statusBox.classList.remove(
                    "testing",
                    "pass"
                );

                statusBox.classList.add(
                    "fail"
                );

                setText(
                    "statusText",
                    "ERROR"
                );

                setText(
                    "statusSub",
                    "CANNOT CONNECT"
                );

                setText(
                    "badge",
                    "ERROR"
                );

                setText(
                    "message",
                    "API ERROR"
                );

            })
            .finally(function () {

                button.disabled = false;
                $("detailsButton").disabled = false;

            });
        }
    );


    /* DETAILS */

    $("detailsButton").addEventListener(
        "click",
        function (event) {

            event.preventDefault();
            event.stopPropagation();

            $("summaryPage").style.display = "none";
            $("detailsPage").style.display = "block";
        }
    );


    /* BACK */

    $("backButton").addEventListener(
        "click",
        function (event) {

            event.preventDefault();
            event.stopPropagation();

            $("detailsPage").style.display = "none";
            $("summaryPage").style.display = "block";
        }
    );

})();
