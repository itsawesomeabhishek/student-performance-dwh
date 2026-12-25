// Small effects for all pages. The pages are complete without them.
(() => {
  window.landingEffects?.abort();
  const stop = (window.landingEffects = new AbortController());
  const on = (type, run, target = document) => target.addEventListener(type, run, { signal: stop.signal, passive: type !== "click" });
  const root = document.documentElement;
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let still = calm;
  try { still = (localStorage.getItem("motion") ?? (calm ? "off" : "on")) === "off"; } catch {}

  const showMotion = () => document.querySelectorAll("[data-motion]").forEach((b) => {
    const pressed = String(!still);
    if (b.getAttribute("aria-pressed") !== pressed) b.setAttribute("aria-pressed", pressed);
  });
  const setMotion = (off) => {
    still = off;
    root.classList.toggle("still", off);
    showMotion();
    try { localStorage.setItem("motion", off ? "off" : "on"); } catch {}
  };

  // Sections slide in once. New elements are picked up after Streamlit redraws a part of the page.
  const seen = new IntersectionObserver((items) => items.forEach((i) => {
    if (i.isIntersecting) { i.target.classList.add("in"); seen.unobserve(i.target); }
  }), { rootMargin: "0px 0px -8% 0px" });
  const watch = () => {
    showMotion();
    document.querySelectorAll("[data-drawing]:empty").forEach((e) => { e.innerHTML = window.drawings[e.dataset.drawing]; });
    document.querySelectorAll(".reveal:not(.in), .crowd:not(.in)").forEach((e) => seen.observe(e));
  };
  const redraw = new MutationObserver(watch);
  redraw.observe(document.body, { childList: true, subtree: true });
  stop.signal.addEventListener("abort", () => { redraw.disconnect(); seen.disconnect(); });

  // Bizzy's eyes follow the pointer.
  on("pointermove", (e) => {
    const bee = document.querySelector(".bee");
    if (still || !bee) return;
    const box = bee.getBoundingClientRect();
    const x = e.clientX - (box.left + box.width / 2), y = e.clientY - (box.top + box.height * 0.36);
    const far = Math.hypot(x, y) || 1, reach = Math.min(far / 18, 14);
    bee.style.setProperty("--ex", `${(x / far) * reach}px`);
    bee.style.setProperty("--ey", `${(y / far) * reach}px`);
  });

  let fact = 0;
  on("click", (e) => {
    // A drawn button passes its click to the Streamlit link or button with this key.
    const press = e.target.closest("[data-press]");
    const real = press && !e.ctrlKey && !e.metaKey && document.querySelector(`.st-key-${press.dataset.press} :is(a, button)`);
    if (real) { e.preventDefault(); real.click(); return; }

    const link = e.target.closest('a[href^="#"]');
    const goal = link && document.getElementById(link.getAttribute("href").slice(1));
    if (goal) { e.preventDefault(); goal.scrollIntoView({ behavior: still ? "auto" : "smooth" }); return; }

    if (e.target.closest("[data-motion]")) return setMotion(!still);

    if (e.target.closest(".scene")) {
      const bubble = document.querySelector(".bubble"), facts = bubble.dataset.facts.split("|");
      bubble.textContent = facts[fact++ % facts.length];
      bubble.classList.remove("pop"); void bubble.offsetWidth; bubble.classList.add("pop");
      return;
    }

    const chip = e.target.closest("[data-show]");
    if (chip) {
      const crowd = document.querySelector(".crowd"), same = crowd.dataset.show === chip.dataset.show;
      if (same) delete crowd.dataset.show; else crowd.dataset.show = chip.dataset.show;
      document.querySelectorAll("[data-show].chip").forEach((c) => c.setAttribute("aria-pressed", String(!same && c === chip)));
    }
  });

  // On a narrow screen the menu scrolls sideways, so bring the open section into view.
  const showOpen = () => {
    const menu = document.querySelector(".st-key-menu");
    const open = menu?.querySelector(`.st-key-go-${document.querySelector("[data-here]").dataset.here}`);
    if (open) menu.scrollLeft += open.getBoundingClientRect().left - 70;
  };
  for (const wait of [0, 500, 1500]) setTimeout(showOpen, wait); // the menu gets wider while its font loads

  root.classList.add("fx");
  setMotion(still);
  watch();
})();
