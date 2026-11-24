/*
 * Black Pill — CSRF request protection.
 *
 * Adds a CSRF token to same-origin requests that modify data.
 * Server-side enforcement will be enabled separately.
 */

(function () {
    "use strict";

    const originalFetch = window.fetch.bind(window);

    const protectedMethods = new Set([
        "POST",
        "PUT",
        "PATCH",
        "DELETE"
    ]);

    function getCsrfToken() {
        const element = document.querySelector(
            'meta[name="csrf-token"]'
        );

        return element ? element.content : "";
    }

    window.fetch = function (input, init = {}) {
        const request = input instanceof Request
            ? input
            : null;

        const url = new URL(
            request ? request.url : input,
            window.location.href
        );

        const method = String(
            init.method || (request && request.method) || "GET"
        ).toUpperCase();

        if (
            url.origin !== window.location.origin ||
            !protectedMethods.has(method)
        ) {
            return originalFetch(input, init);
        }

        const token = getCsrfToken();

        if (!token) {
            return originalFetch(input, init);
        }

        const headers = new Headers(
            init.headers || (request ? request.headers : undefined)
        );

        headers.set("X-CSRFToken", token);

        return originalFetch(input, {
            ...init,
            headers
        });
    };

    console.log("Black Pill CSRF request helper loaded.");
})();
