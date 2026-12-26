/* =========================================================================
   Payal Chauhan Atmospheric Engine
   1. Smooth Day / Night Mode Switcher (Sun & Clouds / Moon & Twinkling Stars)
   2. 60fps HTML5 Canvas Snowfall Effect with Gentle / Blizzard Intensity
   Persists user preference across every page via localStorage!
   ========================================================================= */

(function () {
  const THEME_KEY = "team7_theme";
  const SNOW_KEY = "team7_snow_mode"; // "off" | "gentle" | "blizzard"

  function getInitialTheme() {
    return localStorage.getItem(THEME_KEY) || document.documentElement.getAttribute("data-theme") || "night";
  }

  function getInitialSnow() {
    return localStorage.getItem(SNOW_KEY) || "gentle";
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem(THEME_KEY, theme);
    document.querySelectorAll("[data-theme-toggle]").forEach((btn) => {
      btn.innerHTML = theme === "night" ? "🌙 Night" : "☀️ Day";
      btn.classList.toggle("active", true);
    });
    document.querySelectorAll("[data-theme-choice]").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-theme-choice") === theme);
    });
    window.dispatchEvent(new CustomEvent("team7:themechange", { detail: { theme } }));
  }

  // Generate Twinkling Stars inside any .stars-layer container
  function populateSkyLayers() {
    document.querySelectorAll(".stars-layer").forEach((layer) => {
      if (layer.dataset.populated) return;
      layer.dataset.populated = "1";
      const count = 65;
      for (let i = 0; i < count; i++) {
        const star = document.createElement("span");
        star.className = "star-dot";
        const size = Math.random() * 2.6 + 1;
        star.style.width = `${size}px`;
        star.style.height = `${size}px`;
        star.style.left = `${Math.random() * 100}%`;
        star.style.top = `${Math.random() * 88}%`;
        star.style.setProperty("--dur", `${(Math.random() * 3.2 + 1.8).toFixed(2)}s`);
        star.style.animationDelay = `${(Math.random() * 3).toFixed(2)}s`;
        layer.appendChild(star);
      }
    });

    document.querySelectorAll(".clouds-layer").forEach((layer) => {
      if (layer.dataset.populated) return;
      layer.dataset.populated = "1";
      const clouds = [
        { top: "14%", w: 180, h: 48, dur: 46, delay: -8 },
        { top: "28%", w: 140, h: 38, dur: 58, delay: -24 },
        { top: "48%", w: 220, h: 52, dur: 66, delay: -40 },
        { top: "68%", w: 150, h: 36, dur: 52, delay: -15 },
      ];
      clouds.forEach((c) => {
        const el = document.createElement("div");
        el.className = "cloud-puff";
        el.style.top = c.top;
        el.style.width = `${c.w}px`;
        el.style.height = `${c.h}px`;
        el.style.setProperty("--cdur", `${c.dur}s`);
        el.style.animationDelay = `${c.delay}s`;
        layer.appendChild(el);
      });
    });
  }

  // Snowfall Particle Canvas Engine
  const canvas = document.getElementById("snow-canvas");
  let ctx = canvas ? canvas.getContext("2d") : null;
  let flakes = [];
  let snowMode = getInitialSnow();
  let animId = null;

  function resizeCanvas() {
    if (!canvas) return;
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
  }

  function createFlakes(mode) {
    if (!canvas) return [];
    const targetCount = mode === "blizzard" ? 175 : mode === "gentle" ? 72 : 0;
    const arr = [];
    for (let i = 0; i < targetCount; i++) {
      const depth = Math.random();
      arr.push({
        x: Math.random() * canvas.width,
        y: Math.random() * canvas.height,
        r: mode === "blizzard" ? depth * 3.8 + 1.2 : depth * 3.0 + 1.0,
        speedY: (mode === "blizzard" ? 2.4 : 0.95) * (depth * 0.9 + 0.45),
        drift: (Math.random() - 0.5) * (mode === "blizzard" ? 1.8 : 0.65),
        swayAmp: Math.random() * 1.1 + 0.3,
        swayFreq: Math.random() * 0.02 + 0.008,
        phase: Math.random() * Math.PI * 2,
        opacity: depth * 0.55 + 0.3,
      });
    }
    return arr;
  }

  function renderSnow() {
    if (!canvas || !ctx || snowMode === "off") return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    const isDay = document.documentElement.getAttribute("data-theme") === "day";

    for (let i = 0; i < flakes.length; i++) {
      const f = flakes[i];
      f.phase += f.swayFreq;
      f.y += f.speedY;
      f.x += f.drift + Math.sin(f.phase) * f.swayAmp;

      if (f.y > canvas.height + 10) {
        f.y = -10;
        f.x = Math.random() * canvas.width;
      }
      if (f.x > canvas.width + 10) f.x = -10;
      if (f.x < -10) f.x = canvas.width + 10;

      ctx.beginPath();
      ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
      if (isDay) {
        ctx.fillStyle = `rgba(255, 255, 255, ${Math.min(f.opacity + 0.2, 0.95)})`;
        ctx.shadowColor = "rgba(124, 58, 237, 0.25)";
        ctx.shadowBlur = 4;
      } else {
        ctx.fillStyle = `rgba(245, 240, 255, ${f.opacity})`;
        ctx.shadowColor = "rgba(196, 181, 253, 0.7)";
        ctx.shadowBlur = 8;
      }
      ctx.fill();
    }
    ctx.shadowBlur = 0;
    animId = requestAnimationFrame(renderSnow);
  }

  function applySnow(mode) {
    snowMode = mode;
    localStorage.setItem(SNOW_KEY, mode);
    document.querySelectorAll("[data-snow-toggle]").forEach((btn) => {
      if (mode === "off") btn.innerHTML = "❄️ Snow Off";
      else if (mode === "gentle") btn.innerHTML = "🌨️ Snow On";
      else btn.innerHTML = "❄️ Blizzard";
      btn.classList.toggle("active", mode !== "off");
    });
    document.querySelectorAll("[data-snow-choice]").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-snow-choice") === mode);
    });

    if (!canvas) return;
    if (animId) cancelAnimationFrame(animId);
    if (mode === "off") {
      canvas.classList.remove("active");
      setTimeout(() => ctx && ctx.clearRect(0, 0, canvas.width, canvas.height), 450);
    } else {
      resizeCanvas();
      flakes = createFlakes(mode);
      canvas.classList.add("active");
      renderSnow();
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    populateSkyLayers();
    applyTheme(getInitialTheme());
    applySnow(getInitialSnow());

    document.querySelectorAll("[data-theme-toggle]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const next = document.documentElement.getAttribute("data-theme") === "night" ? "day" : "night";
        applyTheme(next);
      });
    });

    document.querySelectorAll("[data-theme-choice]").forEach((btn) => {
      btn.addEventListener("click", () => applyTheme(btn.getAttribute("data-theme-choice")));
    });

    document.querySelectorAll("[data-snow-toggle]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const order = { off: "gentle", gentle: "blizzard", blizzard: "off" };
        applySnow(order[snowMode] || "gentle");
      });
    });

    document.querySelectorAll("[data-snow-choice]").forEach((btn) => {
      btn.addEventListener("click", () => applySnow(btn.getAttribute("data-snow-choice")));
    });

    const navToggle = document.getElementById("nav-mobile-toggle");
    const navLinks = document.getElementById("nav-links");
    if (navToggle && navLinks) {
      navToggle.addEventListener("click", () => navLinks.classList.toggle("open"));
    }

    window.addEventListener("resize", () => {
      resizeCanvas();
      if (snowMode !== "off") flakes = createFlakes(snowMode);
    });
  });
})();
