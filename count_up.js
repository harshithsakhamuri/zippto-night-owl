// Counts the two margins of the overview up to their value. Without this file they simply stand there.
if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
  for (const figure of document.querySelectorAll(".margins b")) {
    const start = performance.now();
    const step = (now) => {
      const part = Math.min(Math.max(now - start, 0) / 800, 1);
      figure.textContent = (figure.dataset.value * part).toFixed(2);
      if (part < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }
}
