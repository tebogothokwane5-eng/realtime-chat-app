document.addEventListener("DOMContentLoaded", () => {
    "use strict";

    const form = document.getElementById("reels-upload-form");
    const mediaInput = document.getElementById("reels-media-input");
    const captionInput = document.getElementById("reels-caption");
    const uploadButton = document.getElementById("reels-upload-button");
    const status = document.getElementById("reels-upload-status");

    if (!form) {
        return;
    }

    form.addEventListener("submit", async (event) => {
        event.preventDefault();

        const file = mediaInput.files[0];

        if (!file) {
            status.textContent = "Please select an image or video.";
            return;
        }

        const imageTypes = [
            "image/jpeg",
            "image/png",
            "image/webp"
        ];

        const videoTypes = [
            "video/mp4",
            "video/webm"
        ];

        const isImage = imageTypes.includes(file.type);
        const isVideo = videoTypes.includes(file.type);

        if (!isImage && !isVideo) {
            status.textContent = "Unsupported media format.";
            return;
        }

        const maxSize = isVideo
            ? 50 * 1024 * 1024
            : 10 * 1024 * 1024;

        if (file.size > maxSize) {
            status.textContent = isVideo
                ? "Video must be 50 MB or smaller."
                : "Image must be 10 MB or smaller.";
            return;
        }

        const data = new FormData();
        data.append("media", file);
        data.append("caption", captionInput.value);

        uploadButton.disabled = true;
        status.textContent = "Uploading Reel...";

        try {
            const response = await fetch("/api/reels/upload", {
                method: "POST",
                body: data
            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(
                    result.error || "Upload failed."
                );
            }

            status.textContent = "✅ Reel published successfully!";
            form.reset();

            console.log("Published Reel:", result.reel);

            if (typeof window.loadBlackPillReels === "function") {
                window.loadBlackPillReels();
            }

        } catch (error) {
            status.textContent = "❌ " + error.message;
            console.error("Reels upload error:", error);
        } finally {
            uploadButton.disabled = false;
        }
    });
});
