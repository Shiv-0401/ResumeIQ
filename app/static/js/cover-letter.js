/**
 * Copy-to-clipboard button for the generated cover letter.
 */
(function () {
    var btn = document.getElementById("copy-letter-btn");
    var textarea = document.getElementById("cover-letter-text");
    if (!btn || !textarea) return;

    function onCopied() {
        var original = btn.textContent;
        btn.textContent = "Copied!";
        setTimeout(function () {
            btn.textContent = original;
        }, 1800);
    }

    function fallbackCopy() {
        textarea.select();
        textarea.setSelectionRange(0, textarea.value.length);
        try {
            if (document.execCommand("copy")) {
                onCopied();
            }
        } catch (err) {
            // Clipboard access denied — selection is still made for a manual copy.
        }
    }

    btn.addEventListener("click", function () {
        if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(textarea.value).then(onCopied, fallbackCopy);
        } else {
            fallbackCopy();
        }
    });
})();
