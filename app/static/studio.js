const form = document.querySelector('form');
const result = document.querySelector('#result');
const button = form.querySelector('.predict');
const presetButtons = document.querySelectorAll('[data-preset]');
const calm = matchMedia('(prefers-reduced-motion: reduce)');
let revision = 0;

/* Sheets settle onto the board as they scroll into view. */
const sheets = document.querySelectorAll('.pinned');
if ('IntersectionObserver' in window) {
  const watcher = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (entry.isIntersecting) {
        entry.target.classList.add('in');
        watcher.unobserve(entry.target);
      }
    }
  }, {rootMargin: '0px 0px -12% 0px', threshold: 0.05});
  sheets.forEach(sheet => watcher.observe(sheet));
} else {
  sheets.forEach(sheet => sheet.classList.add('in'));
}

/* Slow parallax on the poster art while the page scrolls. */
const art = document.querySelector('.poster-art');
let ticking = false;
function parallax() {
  ticking = false;
  const shift = Math.min(window.scrollY * 0.05, 70);
  art.style.setProperty('--py', `${-shift.toFixed(1)}px`);
}
addEventListener('scroll', () => {
  if (!ticking && !calm.matches) {
    ticking = true;
    requestAnimationFrame(parallax);
  }
}, {passive: true});

/* Example profiles. Unlisted checkboxes are cleared. */
const PRESETS = {
  story: {
    checks: ['story_focus', 'branching_story', 'lore', 'exploration', 'single_player', 'controller', 'self_published'],
    genres: ['Adventure', 'RPG'],
    values: {ram_gb: '8', storage_gb: '8', vram_gb: '2', cpu_cores: '4', dedicated_gpu: '1', price_initial_usd: 19.99,
      n_languages: 8, n_audio_languages: 1, required_age: '13', n_achievements: 40, n_screenshots: 12, n_movies: 2},
  },
  cozy: {
    checks: ['single_player', 'platform_mac', 'self_published'],
    genres: ['Casual', 'Simulation'],
    values: {ram_gb: '2', storage_gb: '0.5', vram_gb: '-1', cpu_cores: '-1', dedicated_gpu: '0', price_initial_usd: 4.99,
      n_languages: 3, n_audio_languages: 0, required_age: '0', n_achievements: 15, n_screenshots: 6, n_movies: 1},
  },
  online: {
    checks: ['multiplayer', 'coop', 'controller', 'has_website'],
    genres: ['Action', 'Massively Multiplayer', 'Early Access'],
    values: {ram_gb: '8', storage_gb: '16', vram_gb: '4', cpu_cores: '4', dedicated_gpu: '1', price_initial_usd: 0,
      n_languages: 12, n_audio_languages: 1, required_age: '0', n_achievements: 0, n_screenshots: 10, n_movies: 3},
  },
  openworld: {
    checks: ['story_focus', 'lore', 'exploration', 'open_world', 'side_quests', 'single_player', 'controller', 'has_website'],
    genres: ['Action', 'Adventure', 'RPG'],
    values: {ram_gb: '16', storage_gb: '64', vram_gb: '6', cpu_cores: '6', dedicated_gpu: '1', price_initial_usd: 29.99,
      n_languages: 10, n_audio_languages: 2, required_age: '17', n_achievements: 50, n_screenshots: 14, n_movies: 3},
  },
};

function flash(element) {
  element.classList.remove('flash');
  void element.offsetWidth; // restart the animation
  element.classList.add('flash');
}

function applyPreset(name) {
  const preset = PRESETS[name];
  form.querySelectorAll('input[type=checkbox]').forEach(box => {
    box.checked = box.name === 'genres[]' ? preset.genres.includes(box.value) : preset.checks.includes(box.name);
  });
  for (const [field, value] of Object.entries(preset.values)) {
    const input = form.elements[field];
    if (String(input.value) !== String(value)) {
      input.value = value;
      flash(input);
    }
  }
  presetButtons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.preset === name)));
  form.dispatchEvent(new Event('input'));
}

presetButtons.forEach(b => b.addEventListener('click', () => applyPreset(b.dataset.preset)));

form.addEventListener('input', event => {
  revision++;
  result.hidden = true;
  if (event.isTrusted) presetButtons.forEach(b => b.setAttribute('aria-pressed', 'false'));
});

function show(message) {
  result.className = 'plain';
  result.textContent = message;
}

const percent = new Intl.NumberFormat('id-ID', {style: 'percent', minimumFractionDigits: 1, maximumFractionDigits: 1});

/* Count the number up while the stamp lands. */
function countUp(node, target) {
  if (calm.matches) {
    node.textContent = percent.format(target);
    return;
  }
  const start = performance.now();
  const duration = 1100;
  (function frame(now) {
    const t = Math.min((now - start) / duration, 1);
    const eased = 1 - Math.pow(1 - t, 4);
    node.textContent = percent.format(target * eased);
    if (t < 1) requestAnimationFrame(frame);
  })(start);
}

form.addEventListener('submit', async event => {
  event.preventDefault();
  const submitted = revision;
  button.disabled = true;
  button.setAttribute('aria-busy', 'true');
  const started = performance.now();
  try {
    const response = await fetch(form.action, {method: 'POST', body: new FormData(form), headers: {Accept: 'application/json'}});
    if (!response.ok) throw new Error(response.status === 422
      ? 'Ada nilai di luar rentang data. Periksa angka harga, bahasa, dan konten.'
      : 'Server prediksi tidak merespons. Muat ulang halaman lalu hitung lagi.');
    const {score} = await response.json();
    // Let the cylinder turn at least once so the change reads as deliberate.
    const wait = calm.matches ? 0 : Math.max(0, 650 - (performance.now() - started));
    await new Promise(done => setTimeout(done, wait));
    if (submitted !== revision) return;

    const pass = score > 0.5;
    const stamp = document.createElement('div');
    stamp.className = pass ? 'stamp' : 'stamp low';
    const value = document.createElement('strong');
    stamp.append(pass ? 'Diterima' : 'Belum', value, pass ? 'baik' : 'aman');
    const verdict = document.createElement('p');
    verdict.className = 'verdict';
    verdict.textContent = pass ? 'Kemungkinan besar disukai pemain' : 'Berisiko di bawah 80% ulasan positif';
    const detail = document.createElement('p');
    detail.textContent = `Model memperkirakan peluang ${percent.format(score)} game ini mendapat sedikitnya 80% ulasan positif. `
      + 'Ubah cerita, spesifikasi, atau harga lalu hitung lagi untuk membandingkan.';
    result.className = '';
    result.replaceChildren(stamp, verdict, detail);
    result.hidden = false;
    countUp(value, score);

    const pinned = form.closest('.pinned');
    setTimeout(() => {
      pinned.classList.remove('thud');
      void pinned.offsetWidth;
      pinned.classList.add('thud');
    }, 300);
    result.scrollIntoView({behavior: calm.matches ? 'auto' : 'smooth', block: 'nearest'});
  } catch (error) {
    if (submitted === revision) {
      result.hidden = false;
      show(error.message);
    }
  } finally {
    button.disabled = false;
    button.removeAttribute('aria-busy');
  }
});
