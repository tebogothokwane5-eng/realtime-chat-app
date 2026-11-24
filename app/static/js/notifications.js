"use strict";

// ========================================
// BLACK PILL — BROWSER NOTIFICATIONS
// ========================================

window.BlackPillNotifications = (() => {

    function isSupported() {
        return "Notification" in window &&
            window.isSecureContext;
    }

    function getPermission() {
        if (!isSupported()) {
            return "unsupported";
        }

        return Notification.permission;
    }

    async function requestPermission() {
        if (!isSupported()) {
            return "unsupported";
        }

        if (Notification.permission !== "default") {
            return Notification.permission;
        }

        try {
            return await Notification.requestPermission();
        } catch (error) {
            console.error(
                "Notification permission request failed:",
                error
            );

            return "default";
        }
    }

    function show(title, options = {}) {
        if (!isSupported()) {
            return null;
        }

        if (Notification.permission !== "granted") {
            return null;
        }

        // Avoid interrupting users already viewing Black Pill.
        if (document.visibilityState === "visible") {
            return null;
        }

        try {
            const notification = new Notification(title, {
                body: options.body || "",
                tag: options.tag || undefined
            });

            notification.onclick = () => {
                window.focus();
                notification.close();

                if (typeof options.onClick === "function") {
                    options.onClick();
                }
            };

            return notification;

        } catch (error) {
            console.error(
                "Could not display browser notification:",
                error
            );

            return null;
        }
    }

    return {
        isSupported,
        getPermission,
        requestPermission,
        show
    };

})();

console.log("Black Pill notification manager loaded.");

// ========================================
// NOTIFICATION PERMISSION BUTTON
// ========================================

document.addEventListener("DOMContentLoaded", () => {
    const button = document.getElementById(
        "enable-notifications-button"
    );

    if (!button) {
        return;
    }

    function updateButton() {
        const permission =
            window.BlackPillNotifications.getPermission();

        if (permission === "granted") {
            button.textContent = "✅ Notifications Enabled";
            button.disabled = true;

        } else if (permission === "denied") {
            button.textContent = "🔕 Notifications Blocked";
            button.disabled = true;
            button.title =
                "Allow notifications in your browser's site settings.";

        } else if (permission === "unsupported") {
            button.textContent = "🔕 Notifications Unavailable";
            button.disabled = true;

        } else {
            button.textContent = "🔔 Enable Notifications";
            button.disabled = false;
        }
    }

    button.addEventListener("click", async () => {
        button.disabled = true;
        button.textContent = "Requesting Permission...";

        await window.BlackPillNotifications.requestPermission();

        updateButton();
    });

    updateButton();
});
