// BLACK PILL CALL HISTORY

document.addEventListener("DOMContentLoaded", () => {
    const callsButton = document.getElementById("calls-tab-button");
    const callsPanel = document.getElementById("calls-panel");
    const historyList = document.getElementById("calls-history-list");

    if (!callsButton || !callsPanel || !historyList) {
        console.error("Black Pill Call History elements not found.");
        return;
    }

    let allCalls = [];
    let activeFilter = "all";

    function formatDuration(seconds) {
        const total = Math.max(0, Number(seconds) || 0);
        const minutes = Math.floor(total / 60);
        const remaining = total % 60;

        if (minutes === 0) {
            return `${remaining}s`;
        }

        return `${minutes}m ${remaining}s`;
    }

    function formatDate(timestamp) {
        if (!timestamp) return "Unknown date";

        const date = new Date(timestamp);

        if (Number.isNaN(date.getTime())) {
            return "Unknown date";
        }

        return date.toLocaleString();
    }

    function getCallIcon(call) {
        if (call.status === "missed") {
            return "📵";
        }

        if (call.call_type === "video") {
            return "📹";
        }

        return "📞";
    }

    function createCallCard(call) {
        const card = document.createElement("div");
        card.className = "blackpill-call-history-card";

        const icon = document.createElement("span");
        icon.className = "call-history-icon";
        icon.textContent = getCallIcon(call);

        const details = document.createElement("div");
        details.className = "call-history-details";

        const username = document.createElement("strong");
        username.textContent = call.other_username || "Unknown user";

        const description = document.createElement("p");

        const direction = call.direction === "outgoing"
            ? "↗ Outgoing"
            : "↙ Incoming";

        const type = call.call_type === "video"
            ? "Video"
            : "Voice";

        description.textContent =
            `${direction} ${type} · ${call.status || "unknown"}`;

        const timestamp = document.createElement("small");
        timestamp.textContent = formatDate(call.started_at);

        const duration = document.createElement("small");
        duration.textContent =
            `Duration: ${formatDuration(call.duration_seconds)}`;

        details.appendChild(username);
        details.appendChild(description);
        details.appendChild(timestamp);
        details.appendChild(duration);

        // BLACK PILL CALL AGAIN BUTTONS

        const actions = document.createElement("div");
        actions.className = "call-history-actions";

        const voiceButton = document.createElement("button");
        voiceButton.type = "button";
        voiceButton.className = "call-history-voice-button";
        voiceButton.textContent = "📞 Voice";
        voiceButton.title = "Start voice call";

        voiceButton.addEventListener("click", () => {
            if (typeof window.blackpillCallAgain === "function") {
                window.blackpillCallAgain(
                    call.other_user_id,
                    "voice"
                );
            } else {
                console.error("Call Again function unavailable.");
            }
        });

        const videoButton = document.createElement("button");
        videoButton.type = "button";
        videoButton.className = "call-history-video-button";
        videoButton.textContent = "📹 Video";
        videoButton.title = "Start video call";

        videoButton.addEventListener("click", () => {
            if (typeof window.blackpillCallAgain === "function") {
                window.blackpillCallAgain(
                    call.other_user_id,
                    "video"
                );
            } else {
                console.error("Call Again function unavailable.");
            }
        });

        actions.appendChild(voiceButton);
        actions.appendChild(videoButton);

        details.appendChild(actions);

        card.appendChild(icon);
        card.appendChild(details);

        return card;
    }

    function renderCalls() {
        historyList.replaceChildren();

        const filteredCalls = allCalls.filter(call => {
            if (activeFilter === "all") {
                return true;
            }

            if (activeFilter === "missed") {
                return call.status === "missed";
            }

            return call.direction === activeFilter;
        });

        if (filteredCalls.length === 0) {
            const empty = document.createElement("p");
            empty.className = "empty-text";
            empty.textContent = "No calls found.";
            historyList.appendChild(empty);
            return;
        }

        filteredCalls.forEach(call => {
            historyList.appendChild(createCallCard(call));
        });
    }

    async function loadCallHistory() {
        historyList.textContent = "Loading call history...";

        try {
            const response = await fetch("/chat/call-history", {
                credentials: "same-origin",
                headers: {
                    "Accept": "application/json"
                }
            });

            if (!response.ok) {
                throw new Error(
                    `Failed to load call history (${response.status})`
                );
            }

            const data = await response.json();

            if (!data.success || !Array.isArray(data.calls)) {
                throw new Error("Invalid call history response.");
            }

            allCalls = data.calls;
            renderCalls();

            console.log(
                "Black Pill Call History loaded:",
                allCalls.length
            );

        } catch (error) {
            console.error("Call History error:", error);
            historyList.textContent =
                "Unable to load call history. Please try again.";
        }
    }

    document.querySelectorAll(
        "#calls-panel [data-call-filter]"
    ).forEach(button => {
        button.addEventListener("click", () => {
            activeFilter = button.dataset.callFilter;

            document.querySelectorAll(
                "#calls-panel [data-call-filter]"
            ).forEach(filterButton => {
                const selected =
                    filterButton.dataset.callFilter === activeFilter;

                filterButton.classList.toggle("active", selected);
                filterButton.setAttribute(
                    "aria-pressed",
                    String(selected)
                );
            });

            renderCalls();
        });
    });

    callsButton.addEventListener("click", loadCallHistory);

    console.log("Black Pill Call History initialized.");
});
