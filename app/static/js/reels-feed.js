document.addEventListener("DOMContentLoaded", () => {
    "use strict";

    const container = document.getElementById(
        "reels-feed-container"
    );

    const status = document.getElementById(
        "reels-feed-status"
    );

    if (!container || !status) {
        return;
    }

    // BLACKPILL_SINGLE_REEL_PLAYBACK_V1
    // BLACKPILL_SYSTEM_VOLUME_V1
    let soundUnlocked = false;

    // BLACKPILL_SOUND_UNLOCK_FIX_V1
    function unlockReelSound() {
        soundUnlocked = true;

        if (activeReelVideo) {
            activeReelVideo.removeAttribute("muted");
            activeReelVideo.defaultMuted = false;
            activeReelVideo.muted = false;
            activeReelVideo.volume = 1;

            if (activeReelVideo.paused) {
                activeReelVideo.play().catch((error) => {
                    console.debug(
                        "Reel sound playback unavailable:",
                        error
                    );
                });
            }
        }
    }

    document.addEventListener("pointerdown", unlockReelSound, {
        once: true
    });

    document.addEventListener("keydown", unlockReelSound, {
        once: true
    });

    let activeReelVideo = null;

    // BLACKPILL_TAP_PAUSE_V1
    function playOnlyThisReel(video) {
        if (video.dataset.manuallyPaused === "true") {
            return Promise.resolve();
        }

        if (document.hidden) {
            return Promise.resolve();
        }

        if (activeReelVideo && activeReelVideo !== video) {
            activeReelVideo.pause();
        }

        activeReelVideo = video;

        video.muted = !soundUnlocked;
        video.volume = 1;

        const playback = video.play();

        if (playback && playback.catch) {
            playback.catch((error) => {
                console.debug("Reel playback unavailable:", error);
            });
        }

        return playback;
    }

    async function loadReels() {
        try {
            const response = await fetch("/api/reels/feed");

            if (!response.ok) {
                throw new Error("Could not load Reels.");
            }

            const data = await response.json();

            container.replaceChildren();

            if (!data.reels.length) {
                status.textContent =
                    "No Reels published yet.";
                return;
            }

            status.textContent = "";

            for (const reel of data.reels) {
                const article = document.createElement("article");
                article.className = "reel-post";
                article.id = `reel-${reel.id}`;
                article.dataset.reelId = reel.id;

                const header = document.createElement("div");
                header.className = "reel-post-header";
                header.textContent = "@" + reel.creator.username;

                article.appendChild(header);

                if (reel.media_type === "image") {
                    const image = document.createElement("img");

                    image.src = reel.media_url;
                    image.alt = reel.caption || "Published Reel image";
                    image.loading = "lazy";

                    article.appendChild(image);

                } else if (reel.media_type === "video") {
                    const video = document.createElement("video");

                    video.src = reel.media_url;
                    video.controls = false;
                    video.setAttribute(
                        "controlsList",
                        "nodownload noplaybackrate"
                    );
                    video.preload = "metadata";

                    // BLACKPILL_REEL_AUTOPLAY_V1
                    video.muted = true;
                    video.defaultMuted = true;
                    video.volume = 1;
                    video.autoplay = false;
                    video.loop = true;
                    video.playsInline = true;

                    video.setAttribute("muted", "");
                    video.setAttribute("playsinline", "");

                    const playbackObserver = new IntersectionObserver(
                        (entries) => {
                            const entry = entries[0];

                            if (
                                entry.isIntersecting &&
                                entry.intersectionRatio >= 0.5 &&
                                !document.hidden
                            ) {
                                const playback = playOnlyThisReel(video);

                                if (playback && playback.catch) {
                                    playback.catch((error) => {
                                        console.debug(
                                            "Reel autoplay unavailable:",
                                            error
                                        );
                                    });
                                }
                            } else {
                                video.pause();
                                video.dataset.manuallyPaused = "false";
                            }
                        },
                        { threshold: [0, 0.5, 1] }
                    );

                    // BLACKPILL_PLAY_PAUSE_ICONS_V1
                    const videoWrapper = document.createElement("div");
                    videoWrapper.style.position = "relative";
                    videoWrapper.style.width = "100%";

                    const playbackIcon = document.createElement("div");

                    playbackIcon.style.cssText = `
                        position: absolute;
                        top: 50%;
                        left: 50%;
                        transform: translate(-50%, -50%);
                        width: 66px;
                        height: 66px;
                        border-radius: 50%;
                        background: rgba(255,255,255,0.85);
                        display: flex;
                        align-items: center;
                        justify-content: center;
                        pointer-events: none;
                        opacity: 0;
                        transition: opacity 0.2s ease;
                        z-index: 5;
                    `;

                    let iconTimer;

                    function showPlaybackIcon(paused) {
                        playbackIcon.innerHTML = paused
                            ? `<svg width="32" height="32"
                                viewBox="0 0 24 24"
                                fill="black"
                                aria-hidden="true">
                                <rect x="5" y="3" width="5"
                                      height="18" rx="1"/>
                                <rect x="14" y="3" width="5"
                                      height="18" rx="1"/>
                               </svg>`
                            : `<svg width="32" height="32"
                                viewBox="0 0 24 24"
                                fill="black"
                                aria-hidden="true">
                                <path d="M6 3L21 12L6 21Z"/>
                               </svg>`;

                        playbackIcon.style.opacity = "1";

                        clearTimeout(iconTimer);

                        iconTimer = setTimeout(() => {
                            playbackIcon.style.opacity = "0";
                        }, 700);
                    }

                    // BLACKPILL_DOUBLE_TAP_SEEK_V1
                    const seekIndicator = document.createElement("div");

                    seekIndicator.style.cssText = `
                        position: absolute;
                        top: 50%;
                        left: 50%;
                        transform: translate(-50%, -50%);
                        padding: 12px 20px;
                        border-radius: 30px;
                        background: rgba(255,255,255,0.85);
                        color: black;
                        font-size: 22px;
                        font-weight: bold;
                        pointer-events: none;
                        opacity: 0;
                        transition: opacity 0.2s ease;
                        z-index: 6;
                    `;

                    videoWrapper.appendChild(seekIndicator);

                    let seekIndicatorTimer;
                    let singleTapTimer = null;
                    let lastTapTime = 0;
                    let lastTapSide = null;

                    function showSeekIndicator(text) {
                        seekIndicator.textContent = text;
                        seekIndicator.style.opacity = "1";

                        clearTimeout(seekIndicatorTimer);

                        seekIndicatorTimer = setTimeout(() => {
                            seekIndicator.style.opacity = "0";
                        }, 700);
                    }

                    function toggleVideoPlayback() {
                        if (video.paused) {
                            video.dataset.manuallyPaused = "false";
                            playOnlyThisReel(video);
                            showPlaybackIcon(false);
                        } else {
                            video.dataset.manuallyPaused = "true";
                            video.pause();
                            showPlaybackIcon(true);
                        }
                    }

                    video.style.cursor = "pointer";

                    video.addEventListener("click", (event) => {
                        const rect = video.getBoundingClientRect();
                        const tapX = event.clientX - rect.left;
                        const side = tapX < rect.width / 2
                            ? "left"
                            : "right";

                        const now = Date.now();

                        if (
                            now - lastTapTime < 300 &&
                            lastTapSide === side
                        ) {
                            clearTimeout(singleTapTimer);
                            singleTapTimer = null;
                            lastTapTime = 0;
                            lastTapSide = null;

                            if (!Number.isFinite(video.duration)) {
                                return;
                            }

                            const delta = side === "left" ? -10 : 10;

                            video.currentTime = Math.max(
                                0,
                                Math.min(
                                    video.duration,
                                    video.currentTime + delta
                                )
                            );

                            showSeekIndicator(
                                side === "left" ? "⏪ −10s" : "⏩ +10s"
                            );

                            return;
                        }

                        clearTimeout(singleTapTimer);

                        lastTapTime = now;
                        lastTapSide = side;

                        singleTapTimer = setTimeout(() => {
                            toggleVideoPlayback();
                            singleTapTimer = null;
                            lastTapTime = 0;
                            lastTapSide = null;
                        }, 300);
                    });

                    playbackObserver.observe(article);

                    videoWrapper.appendChild(video);
                    videoWrapper.appendChild(playbackIcon);

                    document.addEventListener(
                        "visibilitychange",
                        () => {
                            if (document.hidden) {
                                video.pause();
                            } else {
                                const rect =
                                    article.getBoundingClientRect();

                                const visibleHeight = Math.max(
                                    0,
                                    Math.min(rect.bottom, innerHeight) -
                                    Math.max(rect.top, 0)
                                );

                                if (
                                    visibleHeight >=
                                    article.offsetHeight * 0.5
                                ) {
                                    playOnlyThisReel(video);
                                }
                            }
                        }
                    );

                    article.appendChild(videoWrapper);
                }

                const caption = document.createElement("div");
                caption.className = "reel-post-caption";
                caption.textContent = reel.caption || "";

                article.appendChild(caption);

                // BLACKPILL_REEL_VIEW_TRACKING_V1
                const viewsLabel = document.createElement("div");
                viewsLabel.className = "reel-views-count";

                viewsLabel.style.cssText = `
                    margin: 10px 0;
                    color: #aeb8c8;
                    font-size: 14px;
                    font-weight: 600;
                `;

                let viewCount = Number(reel.view_count) || 0;

                function updateViewsLabel() {
                    viewsLabel.textContent =
                        "👁 " + viewCount.toLocaleString() +
                        (viewCount === 1 ? " view" : " views");
                }

                updateViewsLabel();
                article.appendChild(viewsLabel);

                let viewRequestStarted = false;

                const viewObserver = new IntersectionObserver(
                    async (entries, observer) => {
                        const entry = entries[0];

                        if (!entry.isIntersecting || viewRequestStarted) {
                            return;
                        }

                        viewRequestStarted = true;
                        observer.disconnect();

                        try {
                            const csrfToken = document.querySelector(
                                'meta[name="csrf-token"]'
                            )?.content;

                            if (!csrfToken) {
                                throw new Error("CSRF token unavailable.");
                            }

                            const response = await fetch(
                                "/api/reels/" + reel.id + "/view",
                                {
                                    method: "POST",
                                    headers: {
                                        "X-CSRFToken": csrfToken
                                    }
                                }
                            );

                            if (!response.ok) {
                                throw new Error("Unable to record view.");
                            }

                            const data = await response.json();

                            viewCount = Number(data.views) || 0;
                            updateViewsLabel();

                        } catch (error) {
                            console.error(
                                "Black Pill Reel view error:",
                                error
                            );
                        }
                    },
                    {
                        threshold: 0.5
                    }
                );

                viewObserver.observe(article);


                // Black Pill Reel emoji reactions.
                const emojis = ["👍", "❤️", "😂", "😍", "😮", "😢", "😡", "🔥"];

                let myReaction = reel.my_reaction || null;
                let counts = { ...reel.reaction_counts };
                let busy = false;

                // BLACKPILL_REEL_SOCKETIO_LISTENER_V1
                window.addEventListener(
                    "blackpill:reel-reactions-updated",
                    (event) => {
                        const data = event.detail;

                        if (!data || Number(data.reel_id) !== Number(reel.id)) {
                            return;
                        }

                        if (!data.reaction_counts) {
                            return;
                        }

                        counts = { ...data.reaction_counts };
                        refreshReactions();
                    }
                );

                const actions = document.createElement("div");
                actions.className = "reel-actions";

                const likeButton = document.createElement("button");
                likeButton.type = "button";
                likeButton.className = "reel-like-button";

                const picker = document.createElement("div");
                picker.className = "reel-reaction-picker";
                picker.hidden = true;

                function refreshReactions() {
                    const displayedEmoji = myReaction || "👍";
                    // BLACKPILL_TOTAL_REACTION_COUNT_V1
                    const displayedCount = Object.values(counts).reduce(
                        (total, value) => total + (Number(value) || 0),
                        0
                    );

                    likeButton.replaceChildren();

                    const symbol = document.createElement("span");
                    symbol.className = "reel-displayed-reaction";

                    if (displayedEmoji === "👍") {
                        symbol.classList.add("reel-thumb-symbol");

                        const svgNS = "http://www.w3.org/2000/svg";
                        const svg = document.createElementNS(svgNS, "svg");

                        svg.setAttribute("viewBox", "0 0 24 24");
                        svg.setAttribute("width", "24");
                        svg.setAttribute("height", "24");
                        svg.setAttribute("fill", "currentColor");
                        svg.setAttribute("aria-hidden", "true");

                        const shape = document.createElementNS(
                            svgNS,
                            "path"
                        );

                        shape.setAttribute(
                            "d",
                            "M1 21h4V9H1v12zM23 10c0-1.1-.9-2-2-2h-6.31l.95-4.57.03-.32c0-.41-.17-.79-.44-1.06L14.17 1 7.59 7.59C7.22 7.95 7 8.45 7 9v10c0 1.1.9 2 2 2h9c.83 0 1.54-.5 1.84-1.22l3.02-7.05c.09-.23.14-.47.14-.73v-2z"
                        );

                        svg.appendChild(shape);
                        symbol.appendChild(svg);
                    } else {
                        symbol.textContent = displayedEmoji;
                    }

                    const count = document.createElement("span");
                    count.textContent = " · " + displayedCount;

                    likeButton.append(symbol, count);

                    likeButton.classList.toggle(
                        "reaction-selected",
                        Boolean(myReaction)
                    );

                    likeButton.classList.toggle(
                        "reaction-thumb-selected",
                        myReaction === "👍"
                    );

                    likeButton.setAttribute(
                        "aria-pressed",
                        String(Boolean(myReaction))
                    );

                    picker.querySelectorAll("button").forEach(button => {
                        button.setAttribute(
                            "aria-pressed",
                            String(button.dataset.emoji === myReaction)
                        );
                        button.title =
                            button.dataset.emoji +
                            " · " +
                            (Number(counts[button.dataset.emoji]) || 0);
                    });
                }

                async function selectReaction(emoji) {
                    if (busy) return;

                    busy = true;

                    const removing = myReaction === emoji;

                    try {
                        const response = await fetch(
                            "/api/reels/" + reel.id + "/reaction",
                            removing
                                ? { method: "DELETE" }
                                : {
                                    method: "POST",
                                    headers: {
                                        "Content-Type": "application/json"
                                    },
                                    body: JSON.stringify({ emoji })
                                }
                        );

                        const result = await response.json();

                        if (!response.ok) {
                            throw new Error(
                                result.error || "Could not save reaction."
                            );
                        }

                        myReaction = result.my_reaction;
                        counts = result.reaction_counts;

                        refreshReactions();
                        picker.hidden = true;

                    } catch (error) {
                        console.error("Reel reaction error:", error);
                        alert(error.message);
                    } finally {
                        busy = false;
                    }
                }

                likeButton.addEventListener("click", () => {
                    selectReaction(myReaction || "👍");
                });

                for (const emoji of emojis.slice(1)) {
                    const button = document.createElement("button");
                    button.type = "button";
                    button.textContent = emoji;
                    button.dataset.emoji = emoji;
                    button.setAttribute("aria-label", "React " + emoji);

                    button.addEventListener("click", () => {
                        selectReaction(emoji);
                    });

                    picker.appendChild(button);
                }

                // Desktop: hover over the reaction button.
                // Mobile: long-press the reaction button.
                let longPressTimer = null;
                let longPressTriggered = false;
                let pointerStartX = 0;
                let pointerStartY = 0;

                function openPicker() {
                    picker.hidden = false;
                }

                function closePicker() {
                    picker.hidden = true;
                }

                function cancelLongPress() {
                    clearTimeout(longPressTimer);
                    longPressTimer = null;
                }

                // Keep the picker open while moving toward an emoji.
                let hoverCloseTimer = null;

                function cancelHoverClose() {
                    clearTimeout(hoverCloseTimer);
                    hoverCloseTimer = null;
                }

                actions.addEventListener("pointerenter", event => {
                    if (event.pointerType === "mouse") {
                        cancelHoverClose();
                        openPicker();
                    }
                });

                actions.addEventListener("pointerleave", event => {
                    if (event.pointerType === "mouse") {
                        cancelHoverClose();

                        hoverCloseTimer = setTimeout(() => {
                            closePicker();
                        }, 350);
                    }
                });

                picker.addEventListener("pointerenter", event => {
                    if (event.pointerType === "mouse") {
                        cancelHoverClose();
                        openPicker();
                    }
                });

                // Long-press behavior for touchscreens.
                likeButton.addEventListener("pointerdown", event => {
                    if (event.pointerType !== "touch") return;

                    longPressTriggered = false;
                    pointerStartX = event.clientX;
                    pointerStartY = event.clientY;

                    cancelLongPress();

                    longPressTimer = setTimeout(() => {
                        longPressTriggered = true;
                        openPicker();
                    }, 500);
                });

                likeButton.addEventListener("pointermove", event => {
                    if (event.pointerType !== "touch") return;

                    const dx = Math.abs(event.clientX - pointerStartX);
                    const dy = Math.abs(event.clientY - pointerStartY);

                    if (dx > 12 || dy > 12) {
                        cancelLongPress();
                    }
                });

                likeButton.addEventListener("pointerup", cancelLongPress);
                likeButton.addEventListener("pointercancel", cancelLongPress);

                // Prevent long-press from also triggering a Like.
                likeButton.addEventListener("click", event => {
                    if (!longPressTriggered) return;

                    event.preventDefault();
                    event.stopImmediatePropagation();
                    longPressTriggered = false;
                }, true);

                // Close the picker when clicking elsewhere.
                document.addEventListener("pointerdown", event => {
                    if (!actions.contains(event.target)) {
                        closePicker();
                    }
                });

                document.addEventListener("keydown", event => {
                    if (event.key === "Escape") {
                        closePicker();
                    }
                });

                refreshReactions();

                actions.appendChild(likeButton);
                actions.appendChild(picker);

                // BLACKPILL_REEL_COMMENTS_BUTTON_V1
                const commentsButton = document.createElement("button");
                commentsButton.type = "button";
                commentsButton.className = "reel-comments-button";
                commentsButton.textContent = "💬 Comments";
                commentsButton.setAttribute(
                    "aria-label",
                    "Show Reel comments"
                );
                commentsButton.setAttribute("aria-expanded", "false");

                const commentsSection = document.createElement("div");
                commentsSection.className = "reel-comments-section";
                commentsSection.hidden = true;
                // BLACKPILL_REEL_COMMENTS_FETCH_V1
                commentsSection.textContent = "";

                // BLACKPILL_REEL_COMMENT_POST_V1
                const commentForm = document.createElement("form");
                commentForm.className = "reel-comment-form";

                const commentInput = document.createElement("textarea");
                commentInput.className = "reel-comment-input";
                commentInput.placeholder = "Write a comment...";
                commentInput.maxLength = 1000;
                commentInput.rows = 2;
                commentInput.required = true;
                commentInput.setAttribute("aria-label", "Write a comment");

                const postCommentButton = document.createElement("button");
                postCommentButton.type = "submit";
                postCommentButton.className = "reel-comment-submit";
                postCommentButton.textContent = "Post Comment";

                commentForm.append(commentInput, postCommentButton);

                const commentsList = document.createElement("div");
                commentsList.className = "reel-comments-list";

                commentsSection.append(commentForm, commentsList);

                commentForm.addEventListener("submit", async (event) => {
                    event.preventDefault();

                    const content = commentInput.value.trim();

                    if (!content || content.length > 1000) {
                        alert("Comment must contain 1 to 1000 characters.");
                        return;
                    }

                    postCommentButton.disabled = true;
                    postCommentButton.textContent = "Posting...";

                    try {
                        const response = await fetch(
                            "/api/reels/" + reel.id + "/comments",
                            {
                                method: "POST",
                                headers: {
                                    "Content-Type": "application/json"
                                },
                                body: JSON.stringify({ content })
                            }
                        );

                        const data = await response.json();

                        if (!response.ok) {
                            throw new Error(
                                data.error || "Unable to post comment."
                            );
                        }

                        commentInput.value = "";
                        await loadReelComments();

                    } catch (error) {
                        console.error("Comment posting error:", error);
                        alert(error.message);
                    } finally {
                        postCommentButton.disabled = false;
                        postCommentButton.textContent = "Post Comment";
                    }
                });

                async function loadReelComments() {
                    commentsList.textContent = "Loading comments...";

                    try {
                        const response = await fetch(
                            "/api/reels/" + reel.id + "/comments"
                        );

                        if (!response.ok) {
                            throw new Error("Unable to load comments.");
                        }

                        const data = await response.json();

                        commentsList.replaceChildren();

                        if (data.comments.length === 0) {
                            const empty = document.createElement("p");
                            empty.textContent = "No comments yet.";
                            commentsList.appendChild(empty);
                            return;
                        }

                        for (const comment of data.comments) {
                            const item = document.createElement("div");
                            item.className = "reel-comment-item";

                            const username = document.createElement("strong");
                            username.textContent =
                                "@" + comment.user.username;

                            const content = document.createElement("p");
                            content.textContent = comment.content;

                            const date = document.createElement("small");
                            date.textContent = new Date(
                                comment.created_at
                            ).toLocaleString();

                            item.append(username, content, date);

                            // BLACKPILL_REEL_COMMENT_DELETE_V1
                            if (comment.can_delete) {
                                const deleteButton =
                                    document.createElement("button");

                                deleteButton.type = "button";
                                deleteButton.className =
                                    "reel-comment-delete";

                                deleteButton.textContent = "🗑️ Delete";
                                deleteButton.setAttribute(
                                    "aria-label",
                                    "Delete your comment"
                                );

                                deleteButton.addEventListener(
                                    "click",
                                    async () => {
                                        const confirmed = confirm(
                                            "Delete this comment?"
                                        );

                                        if (!confirmed) return;

                                        deleteButton.disabled = true;
                                        deleteButton.textContent =
                                            "Deleting...";

                                        try {
                                            const response = await fetch(
                                                "/api/reels/comments/" +
                                                comment.id,
                                                {
                                                    method: "DELETE"
                                                }
                                            );

                                            const data =
                                                await response.json();

                                            if (!response.ok) {
                                                throw new Error(
                                                    data.error ||
                                                    "Unable to delete comment."
                                                );
                                            }

                                            await loadReelComments();

                                        } catch (error) {
                                            console.error(
                                                "Comment deletion error:",
                                                error
                                            );

                                            alert(error.message);

                                            deleteButton.disabled = false;
                                            deleteButton.textContent =
                                                "🗑️ Delete";
                                        }
                                    }
                                );

                                item.appendChild(deleteButton);
                            }

                            commentsList.appendChild(item);
                        }

                    } catch (error) {
                        commentsList.textContent = error.message;
                        console.error("Comments error:", error);
                    }
                }

                // BLACKPILL_REEL_LIVE_COMMENTS_V1
                let liveCommentsRefreshPending = false;

                window.addEventListener(
                    "blackpill:reel-comments-updated",
                    async (event) => {
                        const data = event.detail;

                        if (!data || Number(data.reel_id) !== Number(reel.id)) {
                            return;
                        }

                        // Only refresh comments that are currently visible.
                        if (commentsSection.hidden) {
                            return;
                        }

                        // Prevent overlapping refresh requests.
                        if (liveCommentsRefreshPending) {
                            return;
                        }

                        liveCommentsRefreshPending = true;

                        try {
                            await loadReelComments();
                        } finally {
                            liveCommentsRefreshPending = false;
                        }
                    }
                );

                commentsButton.addEventListener("click", async () => {
                    commentsSection.hidden = !commentsSection.hidden;

                    commentsButton.setAttribute(
                        "aria-expanded",
                        String(!commentsSection.hidden)
                    );

                    if (!commentsSection.hidden) {
                        await loadReelComments();
                    }
                });

                actions.appendChild(commentsButton);

                // BLACKPILL_REEL_SHARE_BUTTON_V1
                const shareButton = document.createElement("button");
                shareButton.type = "button";
                shareButton.className = "reel-share-button";
                shareButton.textContent = "📤 Share";

                shareButton.style.cssText = `
                    padding: 9px 14px;
                    border-radius: 9px;
                    border: 1px solid #465166;
                    background: #192436;
                    color: white;
                    cursor: pointer;
                    font-weight: 600;
                `;

                shareButton.addEventListener("click", async () => {
                    const overlay = document.createElement("div");

                    overlay.style.cssText = `
                        position: fixed;
                        inset: 0;
                        background: rgba(0,0,0,0.8);
                        z-index: 9999;
                        display: flex;
                        align-items: center;
                        justify-content: center;
                        padding: 20px;
                    `;

                    const dialog = document.createElement("div");

                    dialog.style.cssText = `
                        width: min(100%, 400px);
                        max-height: 80vh;
                        overflow-y: auto;
                        background: #161d2a;
                        color: white;
                        padding: 20px;
                        border-radius: 16px;
                        border: 1px solid #465166;
                    `;

                    const heading = document.createElement("h3");
                    heading.textContent = "📤 Share Reel";

                    const closeButton = document.createElement("button");
                    closeButton.type = "button";
                    closeButton.textContent = "✕ Close";
                    closeButton.style.marginBottom = "12px";

                    closeButton.addEventListener("click", () => {
                        overlay.remove();
                    });

                    const statusText = document.createElement("p");
                    statusText.textContent = "Loading users...";

                    const usersContainer = document.createElement("div");

                    dialog.appendChild(heading);
                    dialog.appendChild(closeButton);
                    dialog.appendChild(statusText);
                    dialog.appendChild(usersContainer);

                    overlay.appendChild(dialog);
                    document.body.appendChild(overlay);

                    overlay.addEventListener("click", event => {
                        if (event.target === overlay) {
                            overlay.remove();
                        }
                    });

                    try {
                        const response = await fetch("/chat/users");

                        if (!response.ok) {
                            throw new Error("Could not load users.");
                        }

                        const data = await response.json();
                        const users = Array.isArray(data.users)
                            ? data.users
                            : [];

                        statusText.textContent = users.length
                            ? "Select a recipient:"
                            : "No users available.";

                        for (const user of users) {
                            const recipient = document.createElement("button");
                            recipient.type = "button";
                            recipient.textContent = "👤 @" + user.username;

                            recipient.style.cssText = `
                                display: block;
                                width: 100%;
                                margin: 8px 0;
                                padding: 12px;
                                background: #24344a;
                                color: white;
                                border: 1px solid #465166;
                                border-radius: 10px;
                                cursor: pointer;
                                text-align: left;
                            `;

                            recipient.addEventListener("click", async () => {
                                recipient.disabled = true;
                                statusText.textContent = "Sharing Reel...";

                                try {
                                    const csrfToken = document.querySelector(
                                        'meta[name="csrf-token"]'
                                    )?.content;

                                    if (!csrfToken) {
                                        throw new Error(
                                            "CSRF token unavailable."
                                        );
                                    }

                                    const sendResponse = await fetch(
                                        "/chat/share-reel",
                                        {
                                            method: "POST",
                                            headers: {
                                                "Content-Type": "application/json",
                                                "X-CSRFToken": csrfToken
                                            },
                                            body: JSON.stringify({
                                                receiver_id: user.id,
                                                reel_id: reel.id
                                            })
                                        }
                                    );

                                    const result = await sendResponse.json();

                                    if (!sendResponse.ok) {
                                        throw new Error(
                                            result.error || "Sharing failed."
                                        );
                                    }

                                    statusText.textContent =
                                        "✅ Reel shared with @" + user.username;

                                    usersContainer.replaceChildren();

                                    setTimeout(() => overlay.remove(), 1500);

                                } catch (error) {
                                    statusText.textContent =
                                        "❌ " + error.message;

                                    recipient.disabled = false;
                                }
                            });

                            usersContainer.appendChild(recipient);
                        }

                    } catch (error) {
                        statusText.textContent = "❌ " + error.message;
                    }
                });

                actions.appendChild(shareButton);
                article.appendChild(actions);
                article.appendChild(commentsSection);

                const date = document.createElement("div");
                date.className = "reel-post-date";

                const published = new Date(reel.created_at);

                date.textContent = Number.isNaN(published.getTime())
                    ? ""
                    : published.toLocaleString();

                article.appendChild(date);

                container.appendChild(article);
            }

            // BLACKPILL_REEL_DEEP_LINK_V1
            const params = new URLSearchParams(
                window.location.search
            );

            const requestedReelId = params.get("reel_id");

            if (requestedReelId !== null) {
                const validId = /^[1-9][0-9]*$/.test(
                    requestedReelId
                );

                const target = validId
                    ? document.getElementById(
                        `reel-${requestedReelId}`
                    )
                    : null;

                if (target) {
                    requestAnimationFrame(() => {
                        target.scrollIntoView({
                            behavior: "auto",
                            block: "start"
                        });
                    });
                } else {
                    status.textContent =
                        "The requested Reel is unavailable.";
                }
            }

        } catch (error) {
            status.textContent = "❌ " + error.message;
            console.error("Reels feed error:", error);
        }
    }

    window.loadBlackPillReels = loadReels;

    loadReels();
});


// BLACKPILL_REEL_SOCKETIO_CONNECTION_V1
(function connectReelsSocketIO() {
    if (window.blackpillReelsSocketInitialized) return;

    if (typeof io !== "function") {
        console.warn("SocketIO client library is not loaded.");
        return;
    }

    window.blackpillReelsSocketInitialized = true;

    const socket = io();

    socket.on("connect", () => {
        console.log("Black Pill Reels SocketIO connected.");
    });

    socket.on("reel_reactions_updated", (data) => {
        window.dispatchEvent(
            new CustomEvent(
                "blackpill:reel-reactions-updated",
                { detail: data }
            )
        );
    });

    socket.on("reel_comment_created", (data) => {
        window.dispatchEvent(
            new CustomEvent(
                "blackpill:reel-comments-updated",
                { detail: data }
            )
        );
    });

    socket.on("reel_comment_deleted", (data) => {
        window.dispatchEvent(
            new CustomEvent(
                "blackpill:reel-comments-updated",
                { detail: data }
            )
        );
    });

    socket.on("disconnect", () => {
        console.log("Black Pill Reels SocketIO disconnected.");
    });
})();
