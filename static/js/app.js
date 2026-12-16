/**
 * Sahayvo minimal client helpers:
 * - Persistent light/dark theme toggle (dark default)
 * - Accessible mobile navigation drawer toggle
 * - Dropdown menus & dismissible alert messages
 * - HTMX CSRF token injection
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
    document.querySelectorAll("[data-theme-set]").forEach((btn) => {
      btn.setAttribute("aria-pressed", btn.getAttribute("data-theme-set") === theme ? "true" : "false");
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    const current = document.documentElement.getAttribute("data-theme") || "dark";
    applyTheme(current);

    document.querySelectorAll("[data-theme-toggle]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
        applyTheme(next);
      });
    });

    document.querySelectorAll("[data-theme-set]").forEach((btn) => {
      btn.addEventListener("click", () => {
        applyTheme(btn.getAttribute("data-theme-set"));
      });
    });

    // Mobile drawer toggle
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

    // Simple dropdown menus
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
  });

  // Attach Django CSRF token to HTMX requests automatically
  document.addEventListener("htmx:configRequest", function (event) {
    const match = document.cookie.match(/csrftoken=([^;]+)/);
    if (match) {
      event.detail.headers["X-CSRFToken"] = decodeURIComponent(match[1]);
    }
  });
})();
