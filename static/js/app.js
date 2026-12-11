"use strict";

document.documentElement.classList.add("js");

const menuButton = document.querySelector(".nav-toggle");
const mainNavigation = document.querySelector("#primary-navigation");

if (menuButton && mainNavigation) {
    const closeMenu = ({ returnFocus = false } = {}) => {
        mainNavigation.dataset.open = "false";
        menuButton.setAttribute("aria-expanded", "false");
        menuButton.setAttribute("aria-label", "Open navigation");
        if (returnFocus) menuButton.focus();
    };

    menuButton.addEventListener("click", () => {
        const isOpen = menuButton.getAttribute("aria-expanded") === "true";
        mainNavigation.dataset.open = String(!isOpen);
        menuButton.setAttribute("aria-expanded", String(!isOpen));
        menuButton.setAttribute("aria-label", isOpen ? "Open navigation" : "Close navigation");
    });

    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && menuButton.getAttribute("aria-expanded") === "true") {
            closeMenu({ returnFocus: true });
        }
    });

    mainNavigation.addEventListener("click", (event) => {
        if (event.target.closest("a")) closeMenu();
    });

    window.addEventListener("resize", () => {
        if (window.matchMedia("(min-width: 761px)").matches) closeMenu();
    });
}

document.querySelectorAll("form").forEach((form) => {
    const fileInputs = [...form.querySelectorAll('input[type="file"]')];
    const feedback = form.querySelector("[data-upload-feedback]");
    if (!fileInputs.length || !feedback) return;

    const updateSelectedFiles = () => {
        const names = fileInputs.flatMap((input) => [...input.files].map((file) => file.name));
        feedback.textContent = names.length
            ? `Selected: ${names.join(", ")}. Files upload only when you submit this form.`
            : "Selected files stay in this form until you submit.";
    };

    fileInputs.forEach((input) => input.addEventListener("change", updateSelectedFiles));
});

document.querySelectorAll("[data-progressive-formset]").forEach((formset) => {
    const rows = [...formset.querySelectorAll("[data-form-index]")];
    const addButton = formset.parentElement.querySelector("[data-add-formset-item]");
    const status = formset.parentElement.querySelector("[data-formset-status]");
    if (!rows.length || !addButton) return;

    const hasInput = (row) => [...row.querySelectorAll("input:not([type=hidden]), select, textarea")]
        .some((input) => input.type === "checkbox" ? input.checked : Boolean(input.value.trim()));
    const hasErrors = (row) => Boolean(row.querySelector(".errorlist"));

    rows.forEach((row, index) => {
        if (index > 0 && !hasInput(row) && !hasErrors(row)) row.hidden = true;
    });

    const updateAddButton = () => {
        const nextRow = rows.find((row) => row.hidden);
        addButton.disabled = !nextRow;
        addButton.textContent = nextRow ? "Add another department task" : "All 10 department tasks are visible";
    };

    addButton.addEventListener("click", () => {
        const nextRow = rows.find((row) => row.hidden);
        if (!nextRow) return;
        nextRow.hidden = false;
        const firstField = nextRow.querySelector("select, input:not([type=hidden]), textarea");
        firstField?.focus();
        if (status) status.textContent = `Department task ${Number(nextRow.dataset.formIndex) + 1} added.`;
        updateAddButton();
    });

    updateAddButton();
});
