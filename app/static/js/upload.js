/**
 * Landing page interactions: drag-and-drop resume upload and the
 * full-screen "analyzing" overlay shown while /analyze processes the form.
 */
(function () {
    var dropzone = document.getElementById("upload-dropzone");
    var fileInput = document.getElementById("resume");
    var content = document.getElementById("upload-dropzone-content");

    if (dropzone && fileInput && content) {
        var defaultHTML = content.innerHTML;

        function showFile(file) {
            if (!file) {
                content.innerHTML = defaultHTML;
                return;
            }
            var sizeKb = Math.max(1, Math.round(file.size / 1024));
            content.innerHTML =
                '<div class="upload-icon text-score-strong">&#10003;</div>' +
                '<p class="mb-1 fw-semibold">' + escapeHtml(file.name) + "</p>" +
                '<p class="text-muted small mb-0">' + sizeKb + " KB &middot; click or drop to replace</p>";
        }

        function escapeHtml(str) {
            var div = document.createElement("div");
            div.textContent = str;
            return div.innerHTML;
        }

        dropzone.addEventListener("click", function (event) {
            if (event.target !== fileInput) {
                fileInput.click();
            }
        });

        dropzone.addEventListener("keydown", function (event) {
            if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                fileInput.click();
            }
        });

        fileInput.addEventListener("change", function () {
            showFile(fileInput.files && fileInput.files[0]);
        });

        ["dragenter", "dragover"].forEach(function (eventName) {
            dropzone.addEventListener(eventName, function (event) {
                event.preventDefault();
                event.stopPropagation();
                dropzone.classList.add("dragover");
            });
        });

        ["dragleave", "dragend"].forEach(function (eventName) {
            dropzone.addEventListener(eventName, function (event) {
                event.preventDefault();
                event.stopPropagation();
                dropzone.classList.remove("dragover");
            });
        });

        dropzone.addEventListener("drop", function (event) {
            event.preventDefault();
            event.stopPropagation();
            dropzone.classList.remove("dragover");

            var files = event.dataTransfer && event.dataTransfer.files;
            if (files && files.length) {
                fileInput.files = files;
                showFile(files[0]);
            }
        });
    }

    var form = document.getElementById("analyze-form");
    var overlay = document.getElementById("loading-overlay");

    if (form && overlay) {
        form.addEventListener("submit", function () {
            // Native required-field validation runs before this fires, so
            // the overlay only appears once the form actually submits.
            overlay.classList.remove("d-none");
        });

        // If the browser restores this page from bfcache (e.g. the user
        // hits "back" from the results page), make sure a stale overlay
        // isn't left showing.
        window.addEventListener("pageshow", function (event) {
            if (event.persisted) {
                overlay.classList.add("d-none");
            }
        });
    }
})();
