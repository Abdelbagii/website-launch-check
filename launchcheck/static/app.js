const $ = (id) => document.getElementById(id);
const escapeHtml = (value) => String(value).replace(/[&<>"']/g, (char) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[char]));

$('check-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const button = $('submit');
  $('error').hidden = true;
  $('results').hidden = true;
  button.disabled = true;
  button.textContent = 'Checking…';
  try {
    const response = await fetch('/api/check', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({url: $('url').value})
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || 'The check could not finish.');
    $('checked-url').textContent = result.final_url;
    $('passed').textContent = result.passed;
    $('issues').textContent = result.issues;
    $('not-tested').textContent = result.not_tested;
    $('scope').textContent = `Scope: ${result.pages_scanned} page scanned, ${result.links.length} internal links tested, ${result.links_not_checked} internal links skipped. External links were not tested.`;
    const order = {issue: 0, pass: 1, not_tested: 2};
    const sorted = [...result.findings].sort((a, b) => order[a.status] - order[b.status]);
    $('findings').innerHTML = sorted.map((item) => `<article class="finding ${item.status}"><div><span class="finding-icon">${item.status === 'pass' ? '✓' : item.status === 'issue' ? '!' : '—'}</span></div><div><div class="finding-top"><h3>${escapeHtml(item.title)}</h3><span class="finding-status">${item.status === 'pass' ? 'Passed' : item.status === 'issue' ? 'Needs review' : 'Not tested'}</span></div><p>${escapeHtml(item.detail)}</p>${item.status === 'issue' ? `<div class="finding-action"><b>Next step</b> ${escapeHtml(item.action)}</div>` : ''}</div></article>`).join('');
    const broken = result.links.filter((item) => item.error || item.status >= 400);
    if (broken.length) $('findings').insertAdjacentHTML('beforeend', `<article class="finding issue"><div><span class="finding-icon">!</span></div><div><h3>Links to fix</h3>${broken.map((item) => `<p class="broken-link">${escapeHtml(item.url)} · ${escapeHtml(item.error || item.status)}</p>`).join('')}</div></article>`);
    $('results').hidden = false;
    $('results').scrollIntoView({behavior: 'smooth', block: 'start'});
  } catch (error) {
    $('error').textContent = error.message;
    $('error').hidden = false;
  } finally {
    button.disabled = false;
    button.innerHTML = 'Check website <span>↗</span>';
  }
});
