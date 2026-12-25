// Guided tour: scroll to the part being explained and keep a spotlight on it. The steps are in tour.py.
(() => {
  if (document.getElementById("tour-spot")) return;
  const still = () => document.documentElement.classList.contains("still");
  const spot = document.body.appendChild(Object.assign(document.createElement("div"), { id: "tour-spot" }));
  let selector, target, box, missing = 0, scrollUntil = 0;
  const stop = new AbortController();
  for (const input of ["wheel", "touchmove", "keydown"]) {
    addEventListener(input, () => { scrollUntil = 0; }, { passive: true, signal: stop.signal }); // the visitor takes over
  }

  const frame = () => {
    const step = document.querySelector(".tour");
    missing = step ? 0 : missing + 1;
    if (missing > 90) { // the tour was closed
      stop.abort();
      return spot.remove();
    }
    if (step && step.dataset.target !== selector) [selector, target] = [step.dataset.target, null];
    const welcome = selector === ""; // the first stop dims the whole page and points at nothing
    if (step) spot.classList.toggle("cover", welcome);
    spot.style.pointerEvents = step && welcome ? "auto" : "none";
    if (step && !welcome && !target?.isConnected) {
      target = document.querySelector(selector);
      scrollUntil = performance.now() + 3000; // a newly opened page needs a moment to fill up
    }
    const area = target?.getBoundingClientRect();
    if (step && welcome) {
      box = null;
      Object.assign(spot.style, { left: 0, top: 0, width: "100%", height: "100%", opacity: 1 });
    } else if (step && area?.width) {
      const page = target.closest('[data-testid="stMain"]');
      const gap = area.top - Math.min(90, innerHeight * 0.1);
      if (performance.now() < scrollUntil && Math.abs(gap) > 1) {
        page.scrollTop += still() ? gap : Math.sign(gap) * Math.max(1, Math.abs(gap) * 0.14);
      }
      const goal = [area.left - 10, area.top - 10, area.width + 20, area.height + 20];
      box = box && !still() ? box.map((side, i) => side + (goal[i] - side) * 0.22) : goal;
      const [left, top, width, height] = box.map((side) => `${side}px`);
      Object.assign(spot.style, { left, top, width, height, opacity: 1 });
    } else spot.style.opacity = 0;
    requestAnimationFrame(frame);
  };
  frame();
})();
