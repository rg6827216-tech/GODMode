const systemsEl = document.getElementById("systems");
const statusEl = document.getElementById("status");
const countdownEl = document.getElementById("countdown");
const confirmDialog = document.getElementById("confirm");
const confirmBody = document.getElementById("confirm-body");

let state = null;
let selected = 0;
let countdownTimer = null;
let remaining = 0;

async function loadState() {
    const response = await fetch("/api/state");
    state = await response.json();
    document.getElementById("title").textContent = state.title;
    document.title = state.title;
    const mode = document.getElementById("mode");
    if (state.dry_run) {
        mode.hidden = false;
        mode.textContent = "Preview mode: this computer will not reboot";
    }
    const current = document.getElementById("current");
    if (state.current_name) {
        current.textContent = `Currently set to boot ${state.current_name} (partition ${state.current_partition}).`;
    } else if (state.current_partition) {
        current.textContent = `Currently set to boot partition ${state.current_partition}.`;
    } else {
        current.textContent = "No boot partition is saved yet.";
    }
    renderSystems();
    startCountdown();
}

function renderSystems() {
    systemsEl.innerHTML = "";
    state.systems.forEach((system, index) => {
        const button = document.createElement("button");
        button.className = "system" + (index === selected ? " active" : "");
        button.type = "button";
        button.dataset.index = String(index);
        button.innerHTML = `
            <h2>${escapeHtml(system.name)}</h2>
            <p>${escapeHtml(system.description || "Operating system")}</p>
            <div class="meta">Partition ${system.boot_partition}</div>
        `;
        button.addEventListener("click", () => {
            selected = index;
            renderSystems();
            askToBoot(system);
        });
        systemsEl.appendChild(button);
    });
}

function askToBoot(system) {
    stopCountdown();
    confirmBody.textContent = `${system.name} will be saved as the next boot partition (${system.boot_partition}).`;
    confirmDialog.showModal();
}

confirmDialog.addEventListener("close", async () => {
    if (confirmDialog.returnValue !== "boot") return;
    const system = state.systems[selected];
    statusEl.textContent = `Saving ${system.name}...`;
    const response = await fetch("/api/boot", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: system.id, confirm: true }),
    });
    const payload = await response.json();
    if (!response.ok) {
        statusEl.textContent = payload.error || "Could not save the boot choice";
        return;
    }
    if (payload.dry_run) {
        statusEl.textContent = `Saved ${payload.name} as partition ${payload.partition}. Reboot skipped in preview mode.`;
        await loadState();
        return;
    }
    statusEl.textContent = `Rebooting into ${payload.name}...`;
});

function startCountdown() {
    stopCountdown();
    if (!state.default_id || state.countdown_seconds <= 0) {
        countdownEl.hidden = true;
        return;
    }
    remaining = state.countdown_seconds;
    countdownEl.hidden = false;
    tickCountdown();
    countdownTimer = setInterval(tickCountdown, 1000);
}

function tickCountdown() {
    const system = state.systems.find((entry) => entry.id === state.default_id);
    if (!system) return;
    countdownEl.textContent = `Booting ${system.name} in ${remaining} seconds. Press any key to stay.`;
    if (remaining <= 0) {
        stopCountdown();
        selected = state.systems.findIndex((entry) => entry.id === system.id);
        bootNow(system);
        return;
    }
    remaining -= 1;
}

function stopCountdown() {
    if (countdownTimer) clearInterval(countdownTimer);
    countdownTimer = null;
    countdownEl.hidden = true;
}

async function bootNow(system) {
    const response = await fetch("/api/boot", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: system.id, confirm: true }),
    });
    const payload = await response.json();
    statusEl.textContent = response.ok
        ? `Saved ${payload.name} as partition ${payload.partition}.`
        : (payload.error || "Could not save the boot choice");
}

document.addEventListener("keydown", (event) => {
    if (!state || confirmDialog.open) return;
    stopCountdown();
    if (event.key === "ArrowDown" || event.key === "ArrowRight") {
        selected = (selected + 1) % state.systems.length;
        renderSystems();
    } else if (event.key === "ArrowUp" || event.key === "ArrowLeft") {
        selected = (selected - 1 + state.systems.length) % state.systems.length;
        renderSystems();
    } else if (event.key === "Enter") {
        askToBoot(state.systems[selected]);
    } else if (/^[1-9]$/.test(event.key)) {
        const index = Number(event.key) - 1;
        if (state.systems[index]) {
            selected = index;
            renderSystems();
            askToBoot(state.systems[index]);
        }
    }
});

function escapeHtml(value) {
    return value
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;");
}

loadState().catch((error) => {
    statusEl.textContent = error.message;
});
