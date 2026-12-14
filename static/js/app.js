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

const initializeBoard = (root = document) => {
    const boardRoot = root.querySelector?.("[data-board]");
    if (!boardRoot || boardRoot.dataset.initialized === "true") return;
    boardRoot.dataset.initialized = "true";
    const board = boardRoot.querySelector(".resolution-board");
    const viewButtons = [...boardRoot.querySelectorAll("button[data-board-view]")];
    const sortSelect = boardRoot.querySelector("[data-board-sort]");
    const searchInput = boardRoot.querySelector("[data-board-search]");
    if (!board) return;
    const boardTools = boardRoot.querySelector("[data-board-tools]");
    if (boardTools) boardTools.hidden = false;

    const currentUrl = () => new URL(window.location.href);
    const updateUrl = (key, value) => {
        const url = currentUrl();
        url.searchParams.set(key, value);
        window.history.replaceState(window.history.state, "", url);
    };
    const syncFormState = () => boardRoot.querySelectorAll("form[method='get'] input[name='board_view'], form[method='get'] input[name='board_sort'], form[method='get'] input[name='board_term']").forEach((input) => {
        if (input.name === "board_view") input.value = board.dataset.boardView || "lanes";
        else if (input.name === "board_sort") input.value = sortSelect?.value || "priority";
        else input.value = searchInput?.value || "";
    });
    const applyView = (view, syncUrl = false) => {
        const selected = view === "list" ? "list" : "lanes";
        board.dataset.boardView = selected;
        viewButtons.forEach((button) => button.setAttribute("aria-pressed", String(button.dataset.boardView === selected)));
        if (syncUrl) updateUrl("board_view", selected);
        syncFormState();
    };
    const compare = (a, b, mode) => {
        const score = (card) => Number(card.dataset.priorityScore || 0);
        const urgent = (card) => card.dataset.priorityUrgent === "true" ? 1 : 0;
        const created = (card) => Number(card.dataset.createdAt || 0);
        if (mode === "oldest") return created(a) - created(b);
        if (mode === "newest") return created(b) - created(a);
        return urgent(b) - urgent(a) || score(b) - score(a) || created(a) - created(b);
    };
    const applySort = (mode, syncUrl = false) => {
        const selected = ["oldest", "newest"].includes(mode) ? mode : "priority";
        board.querySelectorAll(".lane-cards").forEach((lane) => {
            [...lane.querySelectorAll(":scope > .board-card")].sort((a, b) => compare(a, b, selected)).forEach((card) => lane.append(card));
        });
        if (sortSelect) sortSelect.value = selected;
        if (syncUrl) updateUrl("board_sort", selected);
        syncFormState();
    };
    const applySearch = (term, syncUrl = false) => {
        const query = (term || "").trim().toLocaleLowerCase();
        board.querySelectorAll(".board-lane").forEach((lane) => {
            const cards = [...lane.querySelectorAll(":scope > .lane-cards > .board-card")];
            let visible = 0;
            cards.forEach((card) => {
                const matches = !query || card.textContent.toLocaleLowerCase().includes(query);
                card.hidden = !matches;
                if (matches) visible += 1;
            });
            const count = lane.querySelector(".lane-count");
            if (count) count.textContent = String(visible);
            let empty = lane.querySelector(".lane-search-empty");
            if (!empty && cards.length) {
                empty = document.createElement("p");
                empty.className = "lane-empty lane-search-empty";
                empty.textContent = "No records on this page match your filter.";
                lane.querySelector(".lane-cards")?.append(empty);
            }
            if (empty) empty.hidden = visible > 0 || !cards.length;
        });
        if (searchInput && searchInput.value !== term) searchInput.value = term || "";
        if (syncUrl) updateUrl("board_term", term || "");
        syncFormState();
    };
    const url = currentUrl();
    applyView(url.searchParams.get("board_view") || "lanes");
    applySort(url.searchParams.get("board_sort") || "priority");
    const searchLabel = boardRoot.querySelector("[data-board-search-label]");
    if (searchLabel) searchLabel.hidden = false;
    applySearch(url.searchParams.get("board_term") || "");
    viewButtons.forEach((button) => button.addEventListener("click", () => applyView(button.dataset.boardView, true)));
    sortSelect?.addEventListener("change", () => applySort(sortSelect.value, true));
    searchInput?.addEventListener("input", () => applySearch(searchInput.value, true));
    syncFormState();
};

initializeBoard();

const initializeUploadFeedback = (root = document) => root.querySelectorAll("form").forEach((form) => {
    if (form.dataset.uploadFeedbackInitialized === "true") return;
    const fileInputs = [...form.querySelectorAll('input[type="file"]')];
    const feedback = form.querySelector("[data-upload-feedback]");
    if (!fileInputs.length || !feedback) return;
    form.dataset.uploadFeedbackInitialized = "true";

    const updateSelectedFiles = () => {
        const names = fileInputs.flatMap((input) => [...input.files].map((file) => file.name));
        feedback.textContent = names.length
            ? `Selected: ${names.join(", ")}. Files upload only when you submit this form.`
            : "Selected files stay in this form until you submit.";
    };

    fileInputs.forEach((input) => input.addEventListener("change", updateSelectedFiles));
});

initializeUploadFeedback();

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

const inspector = document.querySelector("[data-issue-inspector]");
if (inspector && typeof inspector.showModal === "function") {
    const frame = inspector.querySelector("[data-inspector-frame]");
    const status = inspector.querySelector("[data-inspector-status]");
    const title = inspector.querySelector("#inspector-title");
    const closeButton = inspector.querySelector("[data-inspector-close]");

    const framePath = (link) => new URL(link.href, window.location.href).pathname;
    const openInspector = (link, { updateHistory = true } = {}) => {
        if (!link || !frame) return;
        if (updateHistory) {
            const url = new URL(window.location.href);
            url.searchParams.set("inspect", framePath(link));
            window.history.pushState({ inspector: true, inspectPath: framePath(link) }, "", url);
        }
        title.textContent = link.closest(".board-card")?.querySelector("h4")?.textContent.trim() || "Issue details";
        status.hidden = false;
        status.textContent = "Loading authorized issue details…";
        frame.hidden = true;
        if (!inspector.open) inspector.showModal();
        const frameUrl = new URL(link.href, window.location.href);
        frameUrl.searchParams.set("inspector", "1");
        frame.src = frameUrl.href;
    };
    const syncInspectorFromUrl = () => {
        const url = new URL(window.location.href);
        const path = url.searchParams.get("inspect");
        if (!path) {
            if (inspector.open) inspector.close();
            return;
        }
        const match = [...document.querySelectorAll("a[data-inspect]")].find((link) => framePath(link) === path);
        if (match) openInspector(match, { updateHistory: false });
    };
    document.addEventListener("click", (event) => {
        const link = event.target.closest("a[data-inspect]");
        if (!link || !inspector.showModal || !frame) return;
        event.preventDefault();
        openInspector(link);
    });

    frame?.addEventListener("load", () => {
        if (!frame.src || frame.src === "about:blank") return;
        status.hidden = true;
        frame.hidden = false;
    });

    closeButton?.addEventListener("click", () => inspector.close());
    inspector.addEventListener("close", () => {
        if (frame) {
            frame.removeAttribute("src");
            frame.hidden = true;
        }
        status.hidden = false;
        if (new URL(window.location.href).searchParams.has("inspect") && window.history.state?.inspector) window.history.back();
    });
    window.addEventListener("popstate", syncInspectorFromUrl);
    syncInspectorFromUrl();
}

const selectExplorerNode = (container, id) => {
    const detailNodes = [...container.querySelectorAll("[data-explorer-detail]")];
    if (!detailNodes.some((node) => node.dataset.explorerDetail === id)) return;
    detailNodes.forEach((node) => {
        const selected = node.dataset.explorerDetail === id;
        node.hidden = !selected;
        node.classList.toggle("is-selected", selected);
    });
    container.querySelectorAll("[data-explorer-node], [data-explorer-select]").forEach((node) => {
        const selected = node.dataset.orderId === id || node.dataset.explorerSelect === id;
        node.setAttribute(node.matches("[data-explorer-node]") ? "aria-pressed" : "aria-pressed", String(selected));
        node.classList.toggle("is-selected", selected);
    });
};

document.querySelectorAll("[data-resolution-explorer]").forEach((container) => {
    const first = container.querySelector("[data-explorer-detail]");
    if (first) selectExplorerNode(container, first.dataset.explorerDetail);
});

document.addEventListener("click", (event) => {
    const selection = event.target.closest("[data-explorer-node], [data-explorer-select]");
    if (!selection) return;
    const container = selection.closest("[data-resolution-explorer]");
    const id = selection.dataset.orderId || selection.dataset.explorerSelect;
    if (container && id) selectExplorerNode(container, id);
});

document.addEventListener("keydown", (event) => {
    const node = event.target.closest?.("[data-explorer-node]");
    if (node && (event.key === "Enter" || event.key === " ")) {
        event.preventDefault();
        const container = node.closest("[data-resolution-explorer]");
        if (container) selectExplorerNode(container, node.dataset.orderId);
    }
});

let boardRefreshController;
const refreshBoardFromServer = async () => {
    const currentBoard = document.querySelector("[data-board]");
    if (!currentBoard) return;
    const previousState = new Map([...currentBoard.querySelectorAll(".board-card[data-issue-id]")].map((card) => [
        `${card.dataset.kind}:${card.dataset.recordId || card.querySelector(".board-open")?.href || card.dataset.issueId}`,
        `${card.dataset.status}:${card.dataset.priorityScore}:${card.dataset.priorityUrgent}`,
    ]));
    boardRefreshController?.abort();
    boardRefreshController = new AbortController();
    try {
        const response = await fetch(window.location.href, {
            credentials: "same-origin",
            headers: { Accept: "text/html" },
            signal: boardRefreshController.signal,
        });
        if (!response.ok || !response.headers.get("content-type")?.includes("text/html")) return;
        const parser = new DOMParser();
        const refreshedDocument = parser.parseFromString(await response.text(), "text/html");
        const refreshedBoard = refreshedDocument.querySelector("[data-board]");
        if (!refreshedBoard) return;
        refreshedBoard.querySelectorAll(".board-card[data-issue-id]").forEach((card) => {
            const key = `${card.dataset.kind}:${card.querySelector(".board-open")?.href || card.dataset.issueId}`;
            const state = `${card.dataset.status}:${card.dataset.priorityScore}:${card.dataset.priorityUrgent}`;
            if (previousState.has(key) && previousState.get(key) !== state) card.classList.add("state-confirmed");
        });
        currentBoard.replaceWith(refreshedBoard);
        initializeBoard(document);
    } catch (error) {
        if (error.name !== "AbortError") document.querySelector("[data-board-refresh-status]")?.replaceChildren(document.createTextNode("The server confirmed the action, but this board could not refresh. Reload to see the latest state."));
    }
};

window.addEventListener("message", (event) => {
    if (event.origin !== window.location.origin || event.data?.type !== "resolveloop:issue-updated") return;
    refreshBoardFromServer();
});

const asyncStatus = (form) => {
    let status = form.querySelector("[data-async-status]");
    if (!status) {
        status = document.createElement("span");
        status.className = "async-form-status";
        status.dataset.asyncStatus = "";
        status.setAttribute("role", "status");
        status.setAttribute("aria-live", "polite");
        form.append(status);
    }
    return status;
};

const parseHtmlResponse = async (response) => {
    if (!response.headers.get("content-type")?.includes("text/html")) return null;
    return new DOMParser().parseFromString(await response.text(), "text/html");
};

const replaceCurrentMain = (responseDocument) => {
    const currentMain = document.querySelector("#main-content");
    const returnedMain = responseDocument?.querySelector("#main-content");
    if (!currentMain || !returnedMain) return false;
    currentMain.innerHTML = returnedMain.innerHTML;
    initializeUploadFeedback(currentMain);
    currentMain.querySelectorAll(".issue-detail, .work-order-focus").forEach((panel) => panel.classList.add("state-confirmed"));
    return true;
};

const refreshIssueCard = async (form, responseDocument) => {
    const card = form.closest("[data-issue-card]");
    if (!card) return false;
    const issueId = card.dataset.issueId;
    const listResponse = await fetch(window.location.href, { credentials: "same-origin", headers: { Accept: "text/html" } });
    if (!listResponse.ok) throw new Error("The vote was saved, but the current list could not be refreshed.");
    const listDocument = await parseHtmlResponse(listResponse);
    const freshCard = listDocument?.querySelector(`[data-issue-card][data-issue-id="${CSS.escape(issueId)}"]`);
    if (freshCard) card.replaceWith(freshCard);
    else {
        card.remove();
        const list = document.querySelector(".issue-list");
        if (list && !list.querySelector("[data-issue-card]")) {
            const empty = document.createElement("div");
            empty.className = "card issue-list-empty";
            empty.textContent = "No issues remain in this list. Refresh or change your filters to see other reports.";
            list.append(empty);
        }
    }
    return true;
};

document.addEventListener("submit", async (event) => {
    const form = event.target.closest("form[data-async-vote], form[data-async-workflow]");
    if (!form || form.dataset.pending === "true") return;
    event.preventDefault();
    const status = asyncStatus(form);
    const submitter = event.submitter;
    const buttons = [...form.querySelectorAll("button[type='submit'], input[type='submit']")];
    const previousDisabled = buttons.map((button) => button.disabled);
    form.dataset.pending = "true";
    buttons.forEach((button) => { button.disabled = true; });
    status.textContent = "Sending to the server…";
    try {
        const data = new FormData(form);
        if (submitter?.name && submitter.value && !data.has(submitter.name)) data.append(submitter.name, submitter.value);
        // A submit control named "action" shadows the form.action DOM property.
        // Read the markup attributes so workflow and vote buttons keep their URL.
        const response = await fetch(form.getAttribute("action") || window.location.href, {
            method: (form.getAttribute("method") || "post").toUpperCase(),
            body: data,
            credentials: "same-origin",
            headers: { Accept: "text/html" },
        });
        const finalUrl = new URL(response.url, window.location.href);
        if (finalUrl.origin !== window.location.origin) throw new Error("The server returned an unexpected destination; no page state was changed.");
        if (finalUrl.pathname.includes("/accounts/login")) {
            window.location.assign(finalUrl.href);
            return;
        }
        if (window.parent !== window) finalUrl.searchParams.set("inspector", "1");
        if (!response.ok) throw new Error(response.status === 403 ? "This action is not authorized for your account." : response.status === 404 ? "This record is no longer available." : `The server rejected this action (${response.status}).`);
        const responseDocument = await parseHtmlResponse(response);
        if (!responseDocument) throw new Error("The server response could not be read. Your form is still available; reload before trying again.");
        const wasConfirmed = response.redirected;
        const issueId = form.closest("[data-issue-card], [data-issue-detail]")?.dataset.issueId;
        if (form.matches("[data-async-vote]") && await refreshIssueCard(form, responseDocument)) {
            window.parent.postMessage({ type: "resolveloop:issue-updated", issueId }, window.location.origin);
            return;
        }
        if (!replaceCurrentMain(responseDocument)) throw new Error("The server response did not contain the expected page. Your saved data was not changed in this view.");
        if (wasConfirmed) {
            window.history.replaceState(window.history.state, "", finalUrl.href);
            window.parent.postMessage({ type: "resolveloop:issue-updated", issueId }, window.location.origin);
            initializeBoard(document);
            document.querySelectorAll("[data-resolution-explorer]").forEach((container) => {
                const first = container.querySelector("[data-explorer-detail]");
                if (first) selectExplorerNode(container, first.dataset.explorerDetail);
            });
            const confirmation = document.querySelector("#main-content .messages");
            (confirmation || document.querySelector("#main-content h1"))?.focus?.();
        } else {
            document.querySelector("#main-content .form-error-summary, #main-content .errorlist, #main-content h1")?.focus?.();
            if ([...data.values()].some((value) => value instanceof File && value.name)) {
                const notice = document.createElement("p");
                notice.className = "error-note";
                notice.setAttribute("role", "status");
                notice.textContent = "The server returned validation errors. Browsers do not allow a selected file to be restored; select the attachment again before resubmitting.";
                document.querySelector("#main-content .workflow-form")?.prepend(notice);
            }
        }
    } catch (error) {
        status.textContent = error.message || "Connection failed. Your form values are still available; check the connection and try again.";
    } finally {
        delete form.dataset.pending;
        buttons.forEach((button, index) => { if (button.isConnected) button.disabled = previousDisabled[index]; });
    }
});

const palette = document.querySelector("[data-command-palette]");
if (palette && typeof palette.showModal === "function") {
    const openButton = document.querySelector("[data-palette-open]");
    const closeButton = palette.querySelector("[data-palette-close]");
    const queryInput = palette.querySelector("[data-palette-query]");
    const resultsList = palette.querySelector("[data-palette-results]");
    const statusLine = palette.querySelector("[data-palette-status]");
    let entries = [];

    if (openButton) {
        openButton.hidden = false;
        openButton.querySelector("kbd").textContent = navigator.platform.includes("Mac") ? "⌘ K" : "Ctrl K";
    }

    const collectEntries = () => {
        const seen = new Set();
        return [...document.querySelectorAll(".main-nav a[href], .sidebar-link[href], a[data-palette-item][href]")]
            .map((link) => {
                const destination = new URL(link.href, window.location.href);
                const label = link.dataset.paletteLabel || link.textContent.trim().replace(/\s+/g, " ");
                if (destination.origin !== window.location.origin || !label || seen.has(destination.href)) return null;
                seen.add(destination.href);
                return {
                    href: destination.href,
                    label,
                    group: link.closest(".main-nav, .sidebar") ? "Navigation" : "This page",
                };
            })
            .filter(Boolean);
    };

    const renderEntries = () => {
        const term = queryInput.value.trim().toLocaleLowerCase();
        const matches = entries.filter((entry) => `${entry.label} ${entry.group}`.toLocaleLowerCase().includes(term)).slice(0, 12);
        resultsList.replaceChildren();
        matches.forEach((entry) => {
            const item = document.createElement("li");
            const link = document.createElement("a");
            const label = document.createElement("span");
            const group = document.createElement("small");
            link.href = entry.href;
            label.textContent = entry.label;
            group.textContent = entry.group;
            link.append(label, group);
            item.append(link);
            resultsList.append(item);
        });
        statusLine.textContent = matches.length ? `${matches.length} result${matches.length === 1 ? "" : "s"}. Use arrow keys to choose.` : "No matching pages or visible issues.";
    };

    const openPalette = () => {
        entries = collectEntries();
        queryInput.value = "";
        renderEntries();
        palette.showModal();
        queryInput.focus();
    };

    openButton?.addEventListener("click", openPalette);
    closeButton?.addEventListener("click", () => palette.close());
    queryInput.addEventListener("input", renderEntries);
    queryInput.addEventListener("keydown", (event) => {
        if (event.key === "ArrowDown") {
            event.preventDefault();
            resultsList.querySelector("a")?.focus();
        } else if (event.key === "Enter") {
            const firstResult = resultsList.querySelector("a");
            if (firstResult) {
                event.preventDefault();
                firstResult.click();
            }
        }
    });
    palette.addEventListener("keydown", (event) => {
        if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
        const links = [...resultsList.querySelectorAll("a")];
        const index = links.indexOf(document.activeElement);
        if (!links.length) return;
        event.preventDefault();
        const next = event.key === "ArrowDown"
            ? Math.min(index + 1, links.length - 1)
            : Math.max(index < 0 ? links.length - 1 : index - 1, 0);
        links[next].focus();
    });
    palette.addEventListener("close", () => {
        queryInput.value = "";
        resultsList.replaceChildren();
        statusLine.textContent = "";
        entries = [];
    });
    palette.addEventListener("click", (event) => {
        if (event.target === palette) palette.close();
    });
    document.addEventListener("keydown", (event) => {
        const target = event.target;
        const typing = target instanceof HTMLElement
            && (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName));
        if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k" && !typing) {
            event.preventDefault();
            openPalette();
        }
    });
}
