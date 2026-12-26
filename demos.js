/* The interactive pieces on the home page. Each one is independent and the page reads fine without them. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const motion = () => document.documentElement.dataset.motion;
  const el = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  };

  /* Relay: workers claim jobs, a crash strands one until its lease expires, then it is retried. */
  function relay() {
    const TOTAL = 96, LEASE = 2600, RESTART = 5200, RETURN = 450;
    const board = $('relay-board'), toggle = $('relay-toggle'), live = $('relay-live');
    const queueBox = $('relay-queue'), tally = $('relay-tally');
    let queue, finished, recovered, running = false, started = false, visible = true, last = 0, frame = 0;

    const cells = Array.from({ length: TOTAL }, () => $('relay-ledger').appendChild(el('div', 'cell')));
    const workers = [1, 2, 3, 4].map(id => {
      const row = el('div', 'lane');
      const button = el('button', 'crash', 'Crash');
      button.type = 'button';
      button.setAttribute('aria-label', `Crash worker ${id}`);
      const track = el('div', 'track'), note = el('div', 'note'), words = el('span'), tile = el('div', 'job');
      note.append(words);
      track.append(note, tile);
      row.append(button, track);
      $('relay-lanes').append(row);
      const worker = { id, row, button, track, words, tile, width: 0, state: 'idle', job: null, elapsed: 0, length: 0, wait: 0 };
      button.addEventListener('click', () => crash(worker));
      return worker;
    });

    function reset() {
      queue = Array.from({ length: TOTAL }, (_, i) => ({ number: i + 1, retry: false }));
      finished = 0;
      recovered = 0;
      cells.forEach(cell => { cell.className = 'cell'; });
      workers.forEach((w, i) => { w.state = 'idle'; w.job = null; w.wait = i * 260; paint(w); });
      drawQueue();
      drawTally();
    }
    function drawQueue() {
      queueBox.replaceChildren(...queue.slice(0, 4).map(job => el('div', `job${job.retry ? ' retry' : ''}`, job.number)));
    }
    function drawTally() {
      const waiting = cells.filter(cell => cell.classList.contains('lost')).length;
      let text = `${finished} of ${TOTAL} finished.`;
      if (waiting) text += ` ${waiting} interrupted and waiting for a retry.`;
      else if (recovered) text += ` ${recovered} recovered after a crash, none lost.`;
      tally.textContent = text;
    }
    function measure() {
      workers.forEach(w => { w.width = w.track.clientWidth - 48; });
    }
    function paint(w) {
      const down = w.state === 'crashed' || w.state === 'returning' || w.state === 'restarting';
      w.row.classList.toggle('down', down);
      const busy = w.state === 'working';
      w.button.setAttribute('aria-disabled', String(!busy));
      w.button.textContent = down ? 'Down' : 'Crash';
      w.tile.hidden = !w.job;
      if (w.job) {
        w.tile.textContent = w.job.number;
        w.tile.classList.toggle('retry', w.job.retry || w.state !== 'working');
      }
      if (busy) w.words.textContent = '';
      if (w.state === 'idle') w.words.textContent = finished === TOTAL ? 'All done' : '';
    }
    function crash(w) {
      if (w.state !== 'working') return;
      if (!running && motion() !== 'never') play();
      w.state = 'crashed';
      w.stopped = w.elapsed / w.length;
      w.elapsed = 0;
      cells[w.job.number - 1].className = 'cell lost';
      live.textContent = `Worker ${w.id} crashed while running job ${w.job.number}.`;
      paint(w);
      drawTally();
    }
    function step(w, dt) {
      w.elapsed += dt;
      if (w.state === 'idle') {
        if (w.elapsed < w.wait || !queue.length) return;
        w.job = queue.shift();
        w.state = 'working';
        w.elapsed = 0;
        w.length = 1500 + Math.random() * 1700;
        paint(w);
        drawQueue();
      } else if (w.state === 'working') {
        let done = Math.min(w.elapsed / w.length, 1);
        w.tile.style.transform = `translateX(${done * w.width}px)`;
        if (w.elapsed < w.length) return;
        finished += 1;
        if (w.job.retry) {
          recovered += 1;
          live.textContent = `Job ${w.job.number} finished on worker ${w.id} after a retry.`;
        }
        cells[w.job.number - 1].className = `cell ${w.job.retry ? 'recovered' : 'done'}`;
        w.job = null;
        w.state = 'idle';
        w.elapsed = 0;
        w.wait = 120;
        paint(w);
        drawTally();
        if (finished === TOTAL) end();
      } else if (w.state === 'crashed') {
        const left = Math.max(0, LEASE - w.elapsed);
        w.words.textContent = `Claim expires in ${(left / 1000).toFixed(1)} s`;
        if (left) return;
        w.state = 'returning';
        w.elapsed = 0;
        w.words.textContent = 'Back in line';
      } else if (w.state === 'returning') {
        const progress = Math.min(w.elapsed / RETURN, 1);
        w.tile.style.transform = `translateX(${w.stopped * w.width * (1 - progress) - progress * 60}px)`;
        if (w.elapsed < RETURN) return;
        queue.unshift({ number: w.job.number, retry: true });
        w.job = null;
        w.state = 'restarting';
        w.elapsed = LEASE;
        paint(w);
        drawQueue();
      } else if (w.state === 'restarting') {
        w.words.textContent = 'Restarting';
        if (w.elapsed < RESTART) return;
        w.state = 'idle';
        w.elapsed = 0;
        w.wait = 0;
        paint(w);
      }
    }
    function tick(now) {
      const dt = Math.min(now - last, 60);
      last = now;
      workers.forEach(w => step(w, dt));
      if (running && visible) frame = requestAnimationFrame(tick);
    }
    function loop() {
      cancelAnimationFrame(frame);
      if (!running || !visible) return;
      last = performance.now();
      frame = requestAnimationFrame(tick);
    }
    function label() {
      toggle.textContent = finished === TOTAL ? 'Run it again'
        : motion() === 'never' ? 'Next step'
        : running ? 'Pause' : started ? 'Resume' : 'Start';
    }
    function play() { running = true; started = true; label(); loop(); }
    function pause() { running = false; label(); loop(); }
    function end() {
      running = false;
      label();
      live.textContent = `All ${TOTAL} jobs finished.`;
      workers.forEach(w => { if (w.state !== 'working') { w.state = 'idle'; w.job = null; } paint(w); });
    }
    // Without motion the same model runs one event at a time: each press jumps to the next change.
    const now = () => `${finished}:${workers.map(w => w.state).join()}`;
    function advance() {
      const before = now();
      for (let t = 0; t < 8000 && now() === before; t += 40) workers.forEach(w => step(w, 40));
      live.textContent = tally.textContent;
    }
    toggle.addEventListener('click', () => {
      if (finished === TOTAL) { reset(); if (motion() === 'never') { label(); return; } }
      if (motion() === 'never') advance();
      else if (running) pause(); else play();
    });
    let was = motion();
    addEventListener('settings', () => {
      const turnedOn = motion() === 'auto' && was !== 'auto';
      was = motion();
      if (turnedOn && finished < TOTAL) play();
      else if (motion() !== 'auto' && running) pause();
      else label();
      measure();
    });

    board.hidden = false;
    toggle.hidden = false;
    measure();
    addEventListener('resize', measure);
    document.fonts?.ready.then(measure);
    new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; measure(); loop(); }).observe(board);
    reset();
    // Open partway through a run, so the board explains itself before anything moves.
    for (let t = 0; t < 14000; t += 40) workers.forEach(w => step(w, 40));
    live.textContent = '';
    if (motion() === 'auto') play(); else label();
  }

  /* Resolve: the Wi-Fi tree and first suggested fix, from the Resolve repository. */
  function resolve() {
    const nodes = {
      connected: ['Does your device show as connected to the network?', 'Connection', [['Yes', 'Connected', 'others'], ['No', 'Not connected', 'no_join'], ['Not sure', 'Unclear', 'others']]],
      others: ['Can other devices connect to this same network?', 'Other devices', [['Yes', 'Working', 'scope'], ['No', 'Also failing', 'upstream'], ['Not sure', 'Unknown', 'scope']]],
      scope: ['Is every website failing, or only certain ones?', 'Browser', [['All of them', 'All sites affected', 'changes'], ['Only some', 'One site affected', 'site'], ['Not sure', 'Unclear', 'changes']]],
      changes: ['Has anything changed recently, like a VPN, new security software, or network settings?', 'Recent changes', [['VPN or security tool', 'VPN / filtering active', 'vpn'], ['Nothing changed', 'None reported', 'dns'], ['Not sure', 'None reported', 'dns']]]
    };
    const results = {
      dns: ['This looks like a DNS or local network configuration issue.', 'Likely DNS', 'Reconnect to the network', 'Turn Wi-Fi off for five seconds, then reconnect to the same network and try the website again.'],
      vpn: ['A VPN or security tool is most likely intercepting your traffic.', 'VPN conflict', 'Disconnect the VPN', 'Open your VPN app and choose Disconnect, if your organization permits it. Try a public website once, then reconnect.'],
      upstream: ['The fault looks upstream: the router or the line itself, not your device.', 'Router / ISP', 'Power cycle the router', 'If you manage it at home, unplug it for thirty seconds, reconnect it, and wait two minutes.'],
      no_join: ['Your device isn’t successfully joining the network.', 'Join failure', 'Toggle Wi-Fi off and on', 'Turn Wi-Fi off for five seconds, then turn it on and select your usual network.'],
      site: ['This looks specific to one site, not to your connection.', 'Site-specific', 'Check whether the site is down for everyone', 'On your phone, turn off Wi-Fi briefly and open the same site using mobile data.']
    };
    const ask = $('resolve-ask'), question = $('resolve-question'), answers = $('resolve-answers'), facts = $('resolve-facts');
    let trail = [], at = 'connected';

    function draw(moveFocus) {
      ask.querySelector('.fix')?.remove();
      answers.replaceChildren();
      const result = results[at];
      if (result) {
        question.textContent = result[0];
        const fix = el('p', 'fix');
        fix.append(el('strong', '', `Try this first: ${result[2].charAt(0).toLowerCase()}${result[2].slice(1)}`), result[3]);
        question.after(fix);
      } else {
        question.textContent = nodes[at][0];
        nodes[at][2].forEach(([label, fact, next]) => {
          const button = el('button', 'answer', label);
          button.type = 'button';
          button.addEventListener('click', () => { trail.push({ at, label: nodes[at][1], fact }); at = next; draw(true); });
          answers.append(button);
        });
      }
      if (trail.length) {
        const row = el('div');
        const back = el('button', 'text-button', 'Change last answer');
        back.type = 'button';
        back.addEventListener('click', () => { at = trail.pop().at; draw(true); });
        row.append(back);
        if (result) {
          const again = el('button', 'text-button', 'Start over');
          again.type = 'button';
          again.addEventListener('click', () => { trail = []; at = 'connected'; draw(true); });
          row.append(again);
        }
        answers.append(row);
      }
      const rows = [['Reported', 'Wi-Fi issue'], ...trail.map(t => [t.label, t.fact])];
      if (result) rows.push(['Diagnosis', result[1]]);
      facts.replaceChildren(...rows.map(([term, value]) => {
        const item = el('div');
        item.append(el('dt', '', term), el('dd', '', value));
        return item;
      }));
      if (moveFocus) question.focus({ preventScroll: true });
    }
    draw(false);
  }

  /* Layer: comfort offsets and clothing bands, from the Layer repository. */
  function layer() {
    const centers = { cold: 33, mild: 60, warm: 82 }, seeds = { cold: -1, mild: 0, warm: 0 };
    const bands = [
      [84, 'Hot out there', ['Breathable lightweight top', 'Lightweight bottoms', 'Sun protection']],
      [74, 'Warm and easy', ['T-shirt or breathable top', 'Lightweight bottoms', 'Thin layer for indoors, optional']],
      [65, 'Comfortable', ['T-shirt or long sleeve', 'Light sweater or overshirt, optional']],
      [56, 'A little cool', ['Long sleeve or light sweater', 'A light jacket']],
      [47, 'Layer up', ['Long sleeve or sweater', 'A real jacket']],
      [38, 'Properly cold', ['Long-sleeve shirt', 'Sweater or fleece', 'A warm coat']],
      [29, 'Bundle up', ['Thermal or long-sleeve base', 'Sweater or fleece', 'Insulated winter coat', 'Beanie and gloves']],
      [-200, 'Serious cold', ['Thermal base layer', 'Warm sweater or fleece', 'Heavy insulated parka', 'Hat, gloves and scarf']]
    ];
    // The same regional photographs Layer uses, by the temperature that suits each one.
    const places = [
      [32, 'midwest-winter', 'Lake Superior, Minnesota, by MichaelDPhotos, CC BY-SA 4.0'],
      [58, 'northeast-autumn', 'Lake Willoughby, Vermont, by King of Hearts, CC BY-SA 4.0'],
      [72, 'plains-spring', 'Texas bluebonnets, by 8bit12man, CC BY 4.0'],
      [82, 'northwest-summer', 'Mount Rainier, Washington, by Bob Collowan, CC BY-SA 3.0'],
      [200, 'desert', 'Valley of Fire, Nevada, by The Cosmonaut, CC BY-SA 2.5 CA']
    ];
    const form = $('layer-form'), slider = $('layer-temp');
    const scenes = [...document.querySelectorAll('.scene')];
    let shown = '';
    function personal(t, tolerance) {
      let sum = 0, total = 0;
      for (const key in centers) {
        const weight = Math.exp(-(((t - centers[key]) / 15) ** 2));
        sum += weight * (seeds[key] + tolerance);
        total += weight;
      }
      return sum / total;
    }
    function draw() {
      const t = Number(slider.value);
      const effective = Math.round(t + personal(t, Number(form.elements.tolerance.value)) + Number(form.elements.activity.value));
      const [, verdict, items] = bands.find(([min]) => effective >= min);
      $('layer-temp-out').textContent = `${t}°F`;
      slider.setAttribute('aria-valuetext', `${t} degrees Fahrenheit`);
      const key = `${effective}${verdict}`;
      if (key !== shown) {
        shown = key;
        $('layer-verdict').textContent = verdict;
        $('layer-dress').textContent = `Dress for ${effective}°F.`;
        $('layer-items').replaceChildren(...items.map(item => el('li', '', item)));
      }
      const [name, credit] = places.find(([max]) => t <= max).slice(1);
      $('layer-credit').textContent = credit;
      scenes.forEach(scene => {
        const on = scene.dataset.scene === name;
        if (on && scene.dataset.src) { scene.src = scene.dataset.src; delete scene.dataset.src; }
        scene.classList.toggle('on', on);
      });
    }
    form.addEventListener('input', draw);
    form.addEventListener('submit', event => event.preventDefault());
    draw();
  }

  /* What Breaks Linux: measured rates from the analysis, one table for every part and size. */
  function kernel() {
    const area = $('kernel-area'), lines = $('kernel-lines');
    const squares = Array.from({ length: 100 }, () => $('kernel-hundred').appendChild(el('i')));
    const show = (rate, count) => {
      const hits = Math.round(rate);
      squares.forEach((square, i) => square.classList.toggle('hit', i < hits));
      $('kernel-result').textContent = `${rate < 1 ? 'Fewer than 1' : hits} in 100 needed a fix within a year`;
      $('kernel-basis').textContent = `Based on ${count.toLocaleString('en-US')} real changes${count < 200 ? ', so take it loosely' : ''}.`;
    };
    show(14.9, 2993);
    fetch('/projects/what-breaks-linux/rates.v1.json').then(response => response.json()).then(data => {
      const words = data.lines.map(range => (range.includes('+') ? 'More than 1,000 lines' : `${range.replace('-', ' to ').replace('1000', '1,000')} lines`));
      const last = names => names.sort((a, b) => a.startsWith('Everything') - b.startsWith('Everything') || a.localeCompare(b));
      area.replaceChildren(...last(Object.keys(data.rates)).map(name => new Option(name)));
      lines.replaceChildren(...words.map((name, i) => new Option(name, i)));
      area.value = 'Core kernel'; lines.value = '3';
      const draw = () => show(...data.rates[area.value][lines.value]);
      $('kernel-demo').addEventListener('input', draw);
      draw();
    }).catch(() => { area.disabled = lines.disabled = true; });
    $('kernel-demo').addEventListener('submit', event => event.preventDefault());
  }

  /* Donyma: both load times, played back in real time. */
  function race() {
    const button = $('race-play');
    const bars = [...document.querySelectorAll('.race-bar i')];
    const times = [3000, 2400];
    button.hidden = false;
    button.addEventListener('click', () => {
      bars.forEach((bar, i) => {
        bar.getAnimations().forEach(animation => animation.cancel());
        bar.animate([{ transform: 'scaleX(0)' }, { transform: 'scaleX(1)' }], { duration: times[i], easing: 'linear' });
      });
    });
  }

  [relay, resolve, layer, kernel, race].forEach(start => {
    try { start(); } catch (error) { console.error(error); }
  });
})();
