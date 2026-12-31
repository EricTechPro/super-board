(function(paths) {
  const main = document.querySelector('.sm-main');
  const sub = main.querySelector('.sm-sub');
  const panel = document.createElement('div');
  panel.id = 'routes';
  panel.innerHTML = `
    <section aria-label="Skill paths" class="pathboard">
      <p><strong>One chat is enough.</strong> Pick only the skills you need. Replace the [inputs].</p>
    </section>
    <dialog aria-labelledby="pathTitle">
      <button class="pathClose" aria-label="Close prompt">×</button>
      <small></small><h2 id="pathTitle"></h2>
      <h3>When to use</h3><p></p>
      <h3>Output</h3><p class="pathOutput"></p>
      <div class="pathActions"><h3>Prompt format</h3><button data-copy="format">Copy format</button></div>
      <pre id="format"></pre>
      <details><summary>Example prompt</summary>
        <pre id="example"></pre>
        <button data-copy="example">Copy example</button>
      </details>
      <span role="status"></span>
    </dialog>`;
  sub.before(panel);
  const board = panel.querySelector('section');
  const dialog = panel.querySelector('dialog');
  const formatBox = dialog.querySelector('#format');
  const status = dialog.querySelector('[role=status]');
  const colors = ['blue','teal','violet'];
  paths.forEach(({title,steps},i) => {
    const lane = document.createElement('section');
    lane.style.setProperty('--tone', 'var(--sm-'+colors[i]+')');
    lane.innerHTML = '<header><small>PATH 0'+(i+1)+'</small><h2></h2></header><div class="chain"></div>';
    lane.querySelector('h2').textContent = title;
    if (steps.some(step => step.build)) {
      lane.classList.add('hasBuild');
      lane.lastElementChild.insertAdjacentHTML('beforebegin','<strong>Design</strong>');
    }
    steps.forEach(({skill,goal,when,output,format,prompt,build}) => {
      if (build) lane.insertAdjacentHTML('beforeend','<strong>Build · Pick one</strong><div class="chain"></div>');
      const node = document.createElement('button');
      node.innerHTML = '<b></b><span></span>';
      node.querySelector('b').textContent = '/'+skill;
      node.querySelector('span').textContent = goal;
      node.setAttribute('aria-haspopup','dialog');
      node.onclick = () => {
        dialog.style.setProperty('--tone',lane.style.getPropertyValue('--tone'));
        dialog.querySelector('small').textContent = title;
        dialog.querySelector('h2').textContent = '/'+skill;
        dialog.querySelector('p').textContent = when;
        dialog.querySelector('.pathOutput').textContent = output;
        const prefix = '/'+skill+'\n';
        formatBox.replaceChildren(prefix);
        for (const piece of format.split(/(\[[^\]]+\])/)) {
          if (piece.startsWith('[')) {
            const input = document.createElement('strong');
            input.textContent = piece;
            formatBox.append(input);
          } else {
            formatBox.append(piece);
          }
        }
        dialog.querySelector('details').open = false;
        dialog.querySelector('#example').textContent = prefix+prompt;
        dialog.scrollTop = 0;
        status.textContent = '';
        dialog.showModal();
      };
      lane.lastElementChild.append(node);
    });
    board.append(lane);
  });
  board.insertAdjacentHTML('beforeend','<footer>Slash labels show the skill to select. If your agent has no slash menu, ask it to use the named skill. The first two steps of Path 02 use the Stitch Design plugin.</footer>');
  dialog.querySelector('.pathClose').onclick = () => dialog.close();
  dialog.onclick = e => {
    const b = dialog.getBoundingClientRect();
    if (e.target===dialog && (e.clientX<b.left || e.clientX>b.right || e.clientY<b.top || e.clientY>b.bottom)) dialog.close();
  };
  dialog.querySelectorAll('[data-copy]').forEach(button => {
    const code = dialog.querySelector('#'+button.dataset.copy);
    button.onclick = async () => {
      try {
        await navigator.clipboard.writeText(code.textContent);
        status.textContent = button.dataset.copy === 'format' ? 'Format copied' : 'Example copied';
      } catch {
        window.getSelection().selectAllChildren(code);
        status.textContent = 'Text selected. Copy manually.';
      }
    };
  });
  // Preserve existing skill deep links without displaying the catalog on the paths page.
  function update() {
    const id = location.hash.replace(/^#(skill-)?/, '');
    const library = Object.hasOwn(MODELS, id);
    main.classList.toggle('showPaths', !library);
    panel.hidden = library;
    if (dialog.open) dialog.close();
  }
  window.addEventListener('hashchange', update);
  update();
})(/*PATHS*/);
