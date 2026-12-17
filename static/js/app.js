/**
 * Sahayvo client interactions:
 * - Light-first theme toggle (Warm Chalk default / clean neutral Dark mode)
 * - Mobile slide-over drawer & dropdown menus
 * - Hero collage live motion + video Pause/Play toggle & sector ticker
 * - Expandable 100-point Trust Score breakdown drawer
 * - Tap-to-read FAQ accordion
 * - HTMX automatic CSRF header injection
 */
(function () {
  const THEME_KEY = "sahayvo-theme";

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    document.documentElement.classList.toggle("dark", theme === "dark");
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch (_) {}

    document.querySelectorAll("[data-theme-toggle]").forEach((btn) => {
      btn.setAttribute("aria-pressed", theme === "dark" ? "true" : "false");
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    const current = document.documentElement.getAttribute("data-theme") || "light";
    applyTheme(current);

    document.querySelectorAll("[data-theme-toggle]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
        applyTheme(next);
      });
    });

    // Mobile drawer
    const drawer = document.getElementById("sv-mobile-drawer");
    const openBtn = document.getElementById("sv-mobile-menu-open");
    const closeBtn = document.getElementById("sv-mobile-menu-close");
    if (drawer && openBtn) {
      openBtn.addEventListener("click", () => {
        drawer.classList.remove("hidden");
        openBtn.setAttribute("aria-expanded", "true");
      });
    }
    if (drawer && closeBtn) {
      closeBtn.addEventListener("click", () => {
        drawer.classList.add("hidden");
        if (openBtn) openBtn.setAttribute("aria-expanded", "false");
      });
    }

    // Dropdown menus
    document.querySelectorAll("[data-dropdown-toggle]").forEach((trigger) => {
      const targetId = trigger.getAttribute("data-dropdown-toggle");
      const menu = document.getElementById(targetId);
      if (!menu) return;

      trigger.addEventListener("click", (e) => {
        e.stopPropagation();
        const isHidden = menu.classList.toggle("hidden");
        trigger.setAttribute("aria-expanded", isHidden ? "false" : "true");
      });

      document.addEventListener("click", (e) => {
        if (!menu.contains(e.target) && !trigger.contains(e.target)) {
          menu.classList.add("hidden");
          trigger.setAttribute("aria-expanded", "false");
        }
      });
    });

    // Dismissible flash alerts
    document.querySelectorAll("[data-dismiss-alert]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const alert = btn.closest("[role='alert']");
        if (alert) alert.remove();
      });
    });

    // Hero collage motion + optional video Pause/Play toggle & sector ticker
    const collage = document.getElementById("sv-hero-collage");
    const heroVideo = document.getElementById("sv-hero-video");
    const motionBtn = document.getElementById("sv-hero-motion-toggle");
    const motionLabel = document.getElementById("sv-hero-motion-label");
    const tickerEl = document.getElementById("sv-live-sector-ticker");

    const prefersReduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let paused = prefersReduced;

    if (collage) {
      if (paused) {
        collage.classList.add("sv-collage-paused");
        if (heroVideo && !heroVideo.paused) heroVideo.pause();
        if (motionLabel) motionLabel.textContent = "Play motion";
        if (motionBtn) motionBtn.setAttribute("aria-pressed", "true");
      }

      if (heroVideo) {
        heroVideo.addEventListener("error", () => {
          heroVideo.classList.add("hidden");
          if (motionBtn) motionBtn.classList.add("hidden");
        });
      }

      if (motionBtn) {
        motionBtn.addEventListener("click", () => {
          paused = !paused;
          collage.classList.toggle("sv-collage-paused", paused);
          if (heroVideo) {
            if (paused) {
              heroVideo.pause();
            } else {
              heroVideo.play().catch(() => {});
            }
          }
          if (motionLabel) motionLabel.textContent = paused ? "Play motion" : "Pause motion";
          motionBtn.setAttribute("aria-pressed", paused ? "true" : "false");
        });
      }

      if (tickerEl && !prefersReduced) {
        const spots = [
          "Alpha 1 · ID Verified",
          "Pari Chowk · Cash / UPI",
          "Beta 2 · Same-Day Visit",
          "Gaur City 1 · Booking Rated",
        ];
        let idx = 0;
        window.setInterval(() => {
          if (paused) return;
          idx = (idx + 1) % spots.length;
          tickerEl.style.opacity = "0";
          window.setTimeout(() => {
            tickerEl.textContent = spots[idx];
            tickerEl.style.opacity = "1";
          }, 220);
        }, 3200);
      }
    }

    // Expandable 100-point Trust Score weights drawer
    const scoreDrawerBtn = document.getElementById("sv-score-drawer-toggle");
    const scoreDrawerPanel = document.getElementById("sv-score-drawer-panel");
    const scoreDrawerIcon = document.getElementById("sv-score-drawer-icon");
    if (scoreDrawerBtn && scoreDrawerPanel) {
      scoreDrawerBtn.addEventListener("click", () => {
        const expanded = scoreDrawerBtn.getAttribute("aria-expanded") === "true";
        scoreDrawerBtn.setAttribute("aria-expanded", expanded ? "false" : "true");
        scoreDrawerPanel.classList.toggle("hidden", expanded);
        if (scoreDrawerIcon) scoreDrawerIcon.classList.toggle("rotate-180", !expanded);
      });
    }

    // Accessible FAQ accordion
    document.querySelectorAll("[data-faq-trigger]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const panelId = btn.getAttribute("aria-controls");
        const panel = document.getElementById(panelId);
        if (!panel) return;
        const expanded = btn.getAttribute("aria-expanded") === "true";
        btn.setAttribute("aria-expanded", expanded ? "false" : "true");
        panel.classList.toggle("hidden", expanded);
        const icon = btn.querySelector("[data-faq-icon]");
        if (icon) icon.classList.toggle("rotate-180", !expanded);
      });
    });
  });

  // Attach Django CSRF token to HTMX requests automatically
  document.addEventListener("htmx:configRequest", function (event) {
    const match = document.cookie.match(/csrftoken=([^;]+)/);
    if (match) {
      event.detail.headers["X-CSRFToken"] = decodeURIComponent(match[1]);
    }
  });
})();
