(() => {
  const viewer = document.querySelector('.screenshot-viewer');
  if (typeof viewer?.showModal !== 'function') return;

  const preview = viewer.querySelector('.screenshot-preview');
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  let activeLink;
  let animation;

  function transformTo(rect, base) {
    return `translate(${rect.left - base.left}px, ${rect.top - base.top}px) scale(${rect.width / base.width}, ${rect.height / base.height})`;
  }

  function animatePreview(from, to) {
    return preview.animate([{ transform: from }, { transform: to }], {
      duration: 260,
      easing: 'cubic-bezier(0.2, 0.7, 0.25, 1)',
      fill: 'both'
    });
  }

  async function closePreview() {
    if (viewer.classList.contains('is-closing')) return;
    const link = activeLink;
    viewer.classList.add('is-closing');

    const current = preview.getBoundingClientRect();
    animation?.cancel();
    if (!reducedMotion.matches && preview.animate) {
      const base = preview.getBoundingClientRect();
      const thumbnail = link.querySelector('img').getBoundingClientRect();
      animation = animatePreview(transformTo(current, base), transformTo(thumbnail, base));
      await animation.finished;
      animation.cancel();
    }

    animation = undefined;
    link.classList.remove('is-previewed');
    viewer.close();
    viewer.classList.remove('is-closing');
    activeLink = undefined;
    link.focus({ preventScroll: true });
  }

  for (const link of document.querySelectorAll('.game-feature-image')) {
    link.setAttribute('aria-haspopup', 'dialog');
    link.addEventListener('click', async event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      if (viewer.open) return;

      const thumbnail = link.querySelector('img');
      preview.src = thumbnail.currentSrc || thumbnail.src;
      preview.alt = thumbnail.alt;
      activeLink = link;
      viewer.showModal();
      link.classList.add('is-previewed');

      if (!reducedMotion.matches && preview.animate) {
        const start = thumbnail.getBoundingClientRect();
        const end = preview.getBoundingClientRect();
        animation = animatePreview(transformTo(start, end), 'none');
      }

      const fullSize = new Image();
      fullSize.src = link.href;
      try {
        await fullSize.decode();
        if (activeLink === link && !viewer.classList.contains('is-closing')) {
          preview.src = fullSize.src;
        }
      } catch {
        // Keep the already visible thumbnail if the larger image cannot be decoded.
      }
    });
  }

  viewer.addEventListener('click', closePreview);
  viewer.addEventListener('cancel', event => {
    event.preventDefault();
    closePreview();
  });
})();
