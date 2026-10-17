/* Poltektalent UI behaviour: theme, liquid nav, reveal on scroll. */
(function () {
    "use strict";

    var root = document.documentElement;
    var STORAGE_KEY = "pt-theme";

    // --- Theme (light / dark), persisted, default follows the OS -----------
    function applyTheme(theme) {
        if (theme === "dark") {
            root.setAttribute("data-bs-theme", "dark");
        } else {
            root.setAttribute("data-bs-theme", "light");
        }
    }

    function switchTheme() {
        var next = root.getAttribute("data-bs-theme") === "dark" ? "light" : "dark";
        applyTheme(next);
        try {
            localStorage.setItem(STORAGE_KEY, next);
        } catch (e) { /* storage blocked: ignore */ }
    }

    function initTheme() {
        applyTheme(root.getAttribute("data-bs-theme") || "light");
        document.querySelectorAll("[data-pt-theme-toggle]").forEach(function (btn) {
            btn.addEventListener("click", switchTheme);
        });
    }

    // --- Liquid nav: pill slides to the hovered/active link -----------------
    function initNavPill() {
        var list = document.getElementById("ptNavLinks");
        if (!list) { return; }
        var pill = list.querySelector(".pt-nav-pill");
        if (!pill) { return; }
        var links = list.querySelectorAll(".pt-nav-link");
        if (!links.length) { return; }

        function moveTo(el) {
            pill.style.opacity = "1";
            pill.style.width = el.offsetWidth + "px";
            pill.style.transform = "translateY(-50%) translateX(" + el.offsetLeft + "px)";
        }

        function resetToActive() {
            var active = list.querySelector(".pt-nav-link.active") || links[0];
            if (active) { moveTo(active); }
        }

        links.forEach(function (link) {
            link.addEventListener("mouseenter", function () { moveTo(link); });
            link.addEventListener("focus", function () { moveTo(link); });
        });
        list.addEventListener("mouseleave", resetToActive);

        // Position after layout & on resize.
        window.addEventListener("resize", resetToActive);
        window.addEventListener("load", resetToActive);
        resetToActive();
    }

    // --- Floating glass navbar shadow on scroll ----------------------------
    function initNavScroll() {
        var nav = document.querySelector(".pt-nav");
        if (!nav) { return; }
        var onScroll = function () {
            nav.classList.toggle("is-scrolled", window.scrollY > 8);
        };
        window.addEventListener("scroll", onScroll, { passive: true });
        onScroll();
    }

    // --- Reveal elements as they scroll into view --------------------------
    function initReveal() {
        var items = document.querySelectorAll(".pt-reveal");
        if (!items.length) { return; }

        if (!("IntersectionObserver" in window)) {
            items.forEach(function (el) { el.classList.add("is-visible"); });
            return;
        }

        var observer = new IntersectionObserver(function (entries, obs) {
            entries.forEach(function (entry) {
                if (entry.isIntersecting) {
                    entry.target.classList.add("is-visible");
                    obs.unobserve(entry.target);
                }
            });
        }, { threshold: 0.12 });

        items.forEach(function (el) { observer.observe(el); });
    }

    function init() {
        initTheme();
        initNavPill();
        initNavScroll();
        initReveal();
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", init);
    } else {
        init();
    }
})();
