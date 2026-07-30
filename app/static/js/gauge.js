/**
 * Animated SVG speedometer for the overall match score. Draws a fixed
 * red/yellow/green background track and animates a needle + the numeric
 * readout from 0 up to the actual score on page load.
 */
(function () {
    var svg = document.getElementById("score-gauge");
    if (!svg) return;

    var score = Math.max(0, Math.min(100, parseFloat(svg.dataset.score) || 0));
    var numberEl = document.getElementById("score-number");

    var cx = 100;
    var cy = 100;
    var r = 80;
    var ns = "http://www.w3.org/2000/svg";

    // theta: 180deg = left (score 0) -> 270deg = top (score 50) -> 360deg = right (score 100).
    // Screen/SVG convention: x = cx + r*cos(theta), y = cy + r*sin(theta) (y grows downward).
    function pointForPercent(pct) {
        var theta = ((180 + (pct / 100) * 180) * Math.PI) / 180;
        return { x: cx + r * Math.cos(theta), y: cy + r * Math.sin(theta) };
    }

    function describeArc(fromPct, toPct) {
        var start = pointForPercent(fromPct);
        var end = pointForPercent(toPct);
        var largeArcFlag = toPct - fromPct > 50 ? 1 : 0;
        return "M " + start.x + " " + start.y + " A " + r + " " + r + " 0 " + largeArcFlag + " 1 " + end.x + " " + end.y;
    }

    var bands = [
        { from: 0, to: 40, color: "#ff6b6b" },
        { from: 40, to: 70, color: "#ffc857" },
        { from: 70, to: 100, color: "#3ddc84" },
    ];

    bands.forEach(function (band) {
        var path = document.createElementNS(ns, "path");
        path.setAttribute("d", describeArc(band.from, band.to));
        path.setAttribute("stroke", band.color);
        path.setAttribute("stroke-width", "16");
        path.setAttribute("fill", "none");
        path.setAttribute("stroke-linecap", "round");
        path.setAttribute("opacity", "0.35");
        svg.appendChild(path);
    });

    var needle = document.createElementNS(ns, "line");
    needle.setAttribute("id", "gauge-needle");
    needle.setAttribute("x1", cx);
    needle.setAttribute("y1", cy);
    needle.setAttribute("x2", cx);
    needle.setAttribute("y2", cy - r + 14);
    needle.setAttribute("stroke", "currentColor");
    needle.setAttribute("stroke-width", "4");
    needle.setAttribute("stroke-linecap", "round");
    needle.setAttribute("transform", "rotate(-90 " + cx + " " + cy + ")");
    svg.appendChild(needle);

    var hub = document.createElementNS(ns, "circle");
    hub.setAttribute("cx", cx);
    hub.setAttribute("cy", cy);
    hub.setAttribute("r", 6);
    hub.setAttribute("fill", "currentColor");
    svg.appendChild(hub);

    function scoreClass(value) {
        if (value >= 75) return "text-score-strong";
        if (value >= 50) return "text-score-partial";
        return "text-score-weak";
    }

    // Needle rotation: default points "up" (theta=270deg), so the extra
    // clockwise rotation needed to reach theta(score) is theta(score) - 270,
    // which simplifies to score * 1.8 - 90.
    var finalRotation = score * 1.8 - 90;

    requestAnimationFrame(function () {
        setTimeout(function () {
            needle.setAttribute("transform", "rotate(" + finalRotation + " " + cx + " " + cy + ")");
        }, 80);
    });

    if (numberEl) {
        var duration = 1400;
        var startTime = null;

        function tick(timestamp) {
            if (startTime === null) startTime = timestamp;
            var t = Math.min(1, (timestamp - startTime) / duration);
            var eased = 1 - Math.pow(1 - t, 3);
            var current = Math.round(score * eased * 10) / 10;
            var display = Number.isInteger(current) ? current.toFixed(0) : current.toFixed(1);
            numberEl.textContent = display + "%";
            numberEl.className = "score-ring " + scoreClass(current);
            if (t < 1) {
                requestAnimationFrame(tick);
            } else {
                numberEl.className = "score-ring " + scoreClass(score);
            }
        }
        requestAnimationFrame(tick);
    }
})();
