/**
 * Dark/light mode toggle. The initial theme is already applied by an
 * inline script in <head> (before first paint); this just wires up the
 * button and persists the choice to localStorage.
 */
(function () {
    var STORAGE_KEY = "riq-theme";
    var toggleBtn = document.getElementById("theme-toggle");
    var iconEl = document.getElementById("theme-toggle-icon");

    function currentTheme() {
        return document.documentElement.getAttribute("data-bs-theme") === "light" ? "light" : "dark";
    }

    function syncIcon() {
        if (!iconEl) return;
        // Show the icon for the mode you'd switch *to*.
        iconEl.innerHTML = currentTheme() === "dark" ? "&#9728;" : "&#9789;";
    }

    function setTheme(theme) {
        document.documentElement.setAttribute("data-bs-theme", theme);
        localStorage.setItem(STORAGE_KEY, theme);
        syncIcon();
    }

    if (toggleBtn) {
        toggleBtn.addEventListener("click", function () {
            setTheme(currentTheme() === "dark" ? "light" : "dark");
        });
    }

    syncIcon();
})();
