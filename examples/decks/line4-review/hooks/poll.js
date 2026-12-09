// Hook for the `poll` slide: Deck.hooks[<slide id>] = { steps, enter, step, leave, key, init }.
(function () {
  const SAY = ['Changeovers: 14.5 hours a week', 'Filler jams: 9.2 hours a week', 'Parts waits: 4.1 hours a week'];
  function pick(slide, k) {
    slide.querySelectorAll('.poll button').forEach(b => b.classList.toggle('sel', Number(b.dataset.k) === k));
    slide.querySelector('.poll-say').textContent = k >= 0 ? SAY[k] : 'Pick one.';
  }
  Deck.hooks['poll'] = {
    steps: 3,
    init(slide) { slide.querySelectorAll('.poll button').forEach(b => b.addEventListener('click', () => pick(slide, Number(b.dataset.k)))); },
    enter(slide, built) { pick(slide, built ? 2 : -1); },
    step(k, slide) { pick(slide, k - 1); },
    key(key, slide) { if (/^[1-3]$/.test(key)) { pick(slide, Number(key) - 1); return true; } return false; },
  };
})();
