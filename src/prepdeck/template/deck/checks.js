// Behaviour checks for a built deck. smoke.mjs runs them in jsdom: window.runChecks(window, {source}) returns [{name, ok, detail}].
window.runChecks = async function (w, opt) {
  const d = w.document, D = w.Deck, out = [];
  const ok = (name, cond, detail) => out.push({ name, ok: !!cond, detail: cond ? '' : (detail || '') });
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const key = k => d.dispatchEvent(new w.KeyboardEvent('keydown', { key: k, bubbles: true }));
  const cfg = D.config || {};
  const slides = D.slides;

  ok('deck engine loaded', D && typeof D.go === 'function');
  ok('slide count matches the build', slides.length === (cfg.slides || []).length && slides.length > 0,
    slides.length + ' slides in the page, ' + (cfg.slides || []).length + ' in the config');
  ok('opens on slide 1', D.idx === 0 && slides[0].classList.contains('active'));
  ok('one slide is active', d.querySelectorAll('#stage > .slide.active').length === 1);
  const ids = slides.map(s => s.id);
  ok('slide ids are unique', new Set(ids).size === ids.length);
  ok('page numbers are filled in', Array.from(d.querySelectorAll('.pg')).every(p => /^\d+ \/ \d+$/.test(p.textContent)));

  // Click builds: every slide steps through exactly the builds the config lists, then moves on.
  let stepErr = '';
  for (let i = 0; i < slides.length; i++) {
    D.go(i);
    const want = (cfg.slides[i] || {}).steps || 0;
    if (D.stepsFor(slides[i]) !== want) { stepErr = 'slide ' + (i + 1) + ' has ' + D.stepsFor(slides[i]) + ' steps, config says ' + want; break; }
    for (let k = 1; k <= want; k++) {
      D.next();
      if (D.idx !== i || D.step !== k) { stepErr = 'slide ' + (i + 1) + ' build ' + k + ' moved to slide ' + (D.idx + 1); break; }
      const shown = Array.from(slides[i].querySelectorAll('.frag')).every(f => (parseInt(f.dataset.step, 10) <= k) === f.classList.contains('on'));
      if (!shown) { stepErr = 'slide ' + (i + 1) + ' build ' + k + ' shows the wrong items'; break; }
    }
    if (stepErr) break;
    if (i < slides.length - 1) { D.next(); if (D.idx !== i + 1) { stepErr = 'slide ' + (i + 1) + ' did not advance after its builds'; break; } }
  }
  ok('next walks every build, then the next slide', !stepErr, stepErr);

  // Back from a slide lands on the previous slide fully built.
  const withBuilds = slides.findIndex((s, i) => i > 0 && D.stepsFor(s) > 0);
  if (withBuilds > 0 && withBuilds < slides.length - 1) {
    D.go(withBuilds + 1);
    D.prev();
    const s = slides[withBuilds];
    ok('back lands on the previous slide fully built', D.idx === withBuilds && D.step === D.stepsFor(s) && s.classList.contains('built')
      && Array.from(s.querySelectorAll('.frag')).every(f => f.classList.contains('on')));
    D.prev();
    ok('back steps out one build at a time', D.idx === withBuilds && D.step === D.stepsFor(s) - 1);
  }

  // Keys
  D.go(0);
  key('ArrowRight'); ok('right arrow advances', D.idx === 1 || D.step === 1);
  key('End'); ok('End goes to the last slide', D.idx === slides.length - 1);
  key('Home'); ok('Home goes to the first slide', D.idx === 0);
  key('PageDown'); const afterPd = D.idx * 100 + D.step; key('PageUp');
  ok('Page Down and Page Up (clickers) move and return', afterPd > 0 && D.idx === 0 && D.step === 0);
  key('b'); const bOn = d.getElementById('blackout').classList.contains('on'); key('b');
  ok('B blacks the screen and returns', bOn && !d.getElementById('blackout').classList.contains('on'));
  key('?'); const hOn = d.getElementById('help').classList.contains('on'); key('Escape');
  ok('? shows the help; Esc hides it', hOn && !d.getElementById('help').classList.contains('on'));

  // Hash routing (a deck may have only two slides)
  const far = Math.min(2, slides.length - 1);
  D.go(far);
  ok('the address shows the slide number', w.location.hash === '#' + (far + 1), w.location.hash);
  w.location.hash = '#1';
  await wait(50);
  ok('changing the address opens that slide', D.idx === 0, 'on slide ' + (D.idx + 1));
  w.location.hash = '#2';
  await wait(50);
  ok('changing the address to #2 opens slide 2', D.idx === 1, 'on slide ' + (D.idx + 1));

  // Glossary overlay
  const g = cfg.glossary || [];
  if (g.length) {
    // The build counts the terms it marked on each slide. A deck whose slides never use a glossary term is fine.
    const marked = slides.map(s => s.querySelectorAll('abbr.gl').length);
    const want = (cfg.slides || []).map(s => s.terms || 0);
    const off = marked.findIndex((n, i) => n !== want[i]);
    ok('glossary terms are marked on the slides', off < 0,
      off < 0 ? '' : 'slide ' + (off + 1) + ' shows ' + marked[off] + ' marked terms, the build marked ' + want[off]);
    const termSlide = slides.findIndex(s => s.querySelector('abbr.gl'));
    if (termSlide >= 0) {
      const a = slides[termSlide].querySelector('abbr.gl');
      ok('a marked term shows its spelled-out form on hover', / = |: /.test(a.title), a.title);
    }
    if (termSlide >= 0) D.go(termSlide);
    const before = D.idx, stepBefore = D.step;
    key('g');
    const ov = d.getElementById('glossary');
    ok('G opens the glossary', ov.classList.contains('on'));
    ok('the glossary lists every term', d.querySelectorAll('#glossList .gi').length === g.length);
    ok('terms on this slide are highlighted', termSlide < 0 || d.querySelectorAll('#glossList .gi.here').length > 0);
    ok('the Back button names the slide', d.getElementById('glossFrom').textContent === String(before + 1));
    key('ArrowRight');
    ok('arrows do not move slides while the glossary is open', D.idx === before && D.step === stepBefore);
    d.getElementById('glossBack').click();
    ok('Back returns to the same slide', !ov.classList.contains('on') && D.idx === before && D.step === stepBefore);
    key('G'); key('Escape');
    ok('Esc also closes the glossary', !ov.classList.contains('on') && D.idx === before);
    const navG = d.querySelector('#navpanel [data-nav="glossary"]');
    navG.click();
    ok('the navigation panel opens the glossary', ov.classList.contains('on'));
    key('Backspace');
    ok('Backspace closes the glossary without leaving the slide', !ov.classList.contains('on') && D.idx === before);
  }

  // Navigation panel
  D.go(3 < slides.length ? 3 : slides.length - 1);
  const navBtn = a => d.querySelector('#navpanel [data-nav="' + a + '"]');
  const start = D.idx;
  navBtn('-2').click(); const m2 = D.idx;
  navBtn('1').click(); const p1 = D.idx;
  navBtn('last').click(); const last = D.idx;
  navBtn('home').click();
  ok('navigation panel buttons move as labelled', m2 === Math.max(0, start - 2) && p1 === m2 + 1 && last === slides.length - 1 && D.idx === 0,
    [start, m2, p1, last, D.idx].join(','));
  ok('Home and Back are disabled on slide 1', navBtn('home').disabled && navBtn('-1').disabled);
  key('n');
  ok('N opens the navigation panel', d.getElementById('navpanel').classList.contains('open'));
  key('Escape');

  // Presenter view: notes and next slide go to the presenter window
  const sent = [];
  w.open = () => ({ closed: false, focus() {}, postMessage(m) { sent.push(m); } });
  // An audience copy has its notes removed, so the presenter view gets none there.
  const found = slides.findIndex(s => ((s.querySelector('.notes') || {}).textContent || '').trim());
  const noteSlide = Math.max(0, found);
  D.go(noteSlide);
  key('p');
  await wait(400);
  const msg = sent[sent.length - 1] || {};
  const notesOk = cfg.share ? !(msg.notes || '').trim() : (found < 0 || (msg.notes || '').length > 0);
  ok(cfg.share ? 'P opens the presenter view with no notes in the audience copy' : 'P opens the presenter view and sends the notes',
    msg.deckState && msg.idx === noteSlide && notesOk, JSON.stringify(msg).slice(0, 160));
  ok('the presenter view names the next slide', msg.next && msg.next.length > 0);
  D.next();
  ok('the presenter view follows each move', sent.length >= 2 && sent[sent.length - 1].idx * 100 + sent[sent.length - 1].step === D.idx * 100 + D.step);
  w.postMessage({ deckCmd: 'prev' }, '*');
  await wait(50);
  ok('the presenter view can move the deck back', D.idx * 100 + D.step < sent[sent.length - 2].idx * 100 + sent[sent.length - 2].step + 1);

  // Count-ups end on their final values when a slide is shown built
  let countErr = '';
  slides.forEach((s, i) => {
    D.go(i, { built: true });
    s.querySelectorAll('[data-count]').forEach(el => {
      const want = D.format(parseFloat(el.dataset.count), parseInt(el.dataset.dec || '0', 10), el.dataset.prefix, el.dataset.suffix);
      if (el.textContent !== want) countErr = 'slide ' + (i + 1) + ': ' + el.textContent + ' should be ' + want;
    });
  });
  ok('numbers show their final values', !countErr, countErr);

  // Offline, notes hidden, print
  const src = opt.source || d.documentElement.outerHTML;
  ok('no remote resources', !/(?:src|href)\s*=\s*["']?\s*(?:https?:)?\/\//i.test(src) && !/url\(\s*["']?(?:https?:)?\/\//i.test(src));
  const notes = d.querySelector('.slide .notes');
  ok('speaker notes are hidden on the slides', !notes || w.getComputedStyle(notes).display === 'none');
  ok('print layout is defined', /@media print/.test(src) && /@page/.test(src));
  ok('fonts load from the package', !!d.querySelector('link[href="assets/fonts.css"]'));
  if (cfg.share) ok('audience copy holds no speaker notes', Array.from(d.querySelectorAll('.notes')).every(n => !n.textContent.trim()));
  // Fit check (O): runs over every slide and comes back to where it started. jsdom has no layout, so it only proves it runs.
  D.go(1);
  const rep = await D.fitReport();
  ok('the fit check covers every slide and returns to the same slide', rep.length === slides.length && D.idx === 1);
  key('o'); await wait(1500);
  ok('O shows the fit report', d.getElementById('fitreport').classList.contains('on') && /slides (fit|need a fix)/.test(d.getElementById('fitreport').textContent));
  key('Escape');
  D.go(0);
  return out;
};
