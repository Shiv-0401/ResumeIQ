/**
 * Inline editing for the Company / Job Title cells on the history page.
 * Click the pencil icon to turn a cell into a text input; Enter or
 * losing focus saves via PATCH /history/update/<id>, Escape cancels.
 * A green checkmark flashes on a successful save; empty/placeholder
 * values stay highlighted (see .needs-attention in style.css) until fixed.
 */
(function () {
    var PLACEHOLDER_VALUES = { company: "Unknown Company", job_title: "Unknown Role" };

    function startEdit(cell) {
        if (cell.classList.contains("is-editing")) return;
        cell.classList.add("is-editing");

        var display = cell.querySelector(".editable-display");
        var currentValue = display.textContent.trim();
        var placeholder = PLACEHOLDER_VALUES[cell.dataset.field];
        var startValue = currentValue === placeholder ? "" : currentValue;

        var input = document.createElement("input");
        input.type = "text";
        input.className = "form-control form-control-sm editable-input";
        input.value = startValue;

        cell.insertBefore(input, display);
        input.focus();
        input.select();

        function cleanup() {
            cell.classList.remove("is-editing");
            if (input.parentNode) input.parentNode.removeChild(input);
        }

        function save() {
            var newValue = input.value.trim();
            if (!newValue || newValue === currentValue) {
                cleanup();
                return;
            }
            input.disabled = true;
            fetch("/history/update/" + cell.dataset.analysisId, {
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ field: cell.dataset.field, value: newValue }),
            })
                .then(function (response) {
                    if (!response.ok) throw new Error("save failed");
                    return response.json();
                })
                .then(function (data) {
                    display.textContent = data[cell.dataset.field];
                    display.classList.remove("needs-attention");
                    cleanup();
                    flashCheckmark(cell);
                })
                .catch(function () {
                    input.disabled = false;
                    cell.classList.add("edit-error");
                    setTimeout(function () {
                        cell.classList.remove("edit-error");
                    }, 1200);
                });
        }

        input.addEventListener("keydown", function (event) {
            if (event.key === "Enter") {
                event.preventDefault();
                save();
            } else if (event.key === "Escape") {
                event.preventDefault();
                cleanup();
            }
        });
        input.addEventListener("blur", save);
    }

    function flashCheckmark(cell) {
        var checkmark = cell.querySelector(".save-checkmark");
        if (!checkmark) return;
        checkmark.classList.add("show");
        setTimeout(function () {
            checkmark.classList.remove("show");
        }, 1600);
    }

    // Attached per-cell (not delegated on document) so stopPropagation
    // runs before the click bubbles up to the <tr>'s row-navigation
    // onclick handler.
    document.querySelectorAll(".editable-cell").forEach(function (cell) {
        cell.addEventListener("click", function (event) {
            event.stopPropagation();
            if (event.target.closest(".edit-icon-btn")) {
                startEdit(cell);
            }
        });
    });
})();
