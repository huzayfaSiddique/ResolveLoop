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

document.querySelectorAll("[data-guided-form]").forEach((form) => {
    const steps = [...form.querySelectorAll("[data-form-step]")];
    const tabs = [...form.querySelectorAll("[data-step-button]")];
    const next = form.querySelector("[data-step-next]");
    const back = form.querySelector("[data-step-back]");
    const count = form.querySelector("[data-step-count]");
    const submitActions = form.querySelector("[data-guided-submit]");
    if (!steps.length || !tabs.length || !next || !back) return;

    const firstError = steps.findIndex((step) => step.querySelector(".errorlist, .field-error"));
    let current = firstError < 0 ? 0 : firstError;
    const show = (index, focus = false) => {
        current = index;
        steps.forEach((step, stepIndex) => {
            if (stepIndex === index) step.dataset.active = "true";
            else delete step.dataset.active;
        });
        tabs.forEach((tab, stepIndex) => {
            if (stepIndex === index) tab.setAttribute("aria-current", "step");
            else tab.removeAttribute("aria-current");
            tab.disabled = stepIndex > index + 1;
        });
        back.hidden = index === 0;
        next.hidden = index === steps.length - 1;
        if (submitActions) submitActions.hidden = index !== steps.length - 1;
        count.textContent = `Section ${index + 1} of ${steps.length}`;
        if (focus) steps[index].querySelector("input, select, textarea")?.focus();
    };
    const validCurrentStep = () => {
        const fields = [...steps[current].querySelectorAll("input, select, textarea")];
        const invalid = fields.find((field) => !field.checkValidity());
        if (!invalid) return true;
        invalid.reportValidity();
        invalid.focus();
        return false;
    };
    tabs.forEach((tab, index) => tab.addEventListener("click", () => {
        if (index <= current || (index === current + 1 && validCurrentStep())) show(index, true);
    }));
    next.addEventListener("click", () => {
        if (validCurrentStep()) show(Math.min(current + 1, steps.length - 1), true);
    });
    back.addEventListener("click", () => show(Math.max(current - 1, 0), true));
    show(current);
});
