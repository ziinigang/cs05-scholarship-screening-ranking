// One public, versioned reference table per page. No applicant data goes to the provider.
let directoryRequest;
function loadDirectory() {
  if (!directoryRequest) directoryRequest = api('/api/psgc/directory').then(data => {
    if (!Array.isArray(data.places) || Object.entries(data.counts).some(([kind, count]) =>
      data.places.filter(p => p.kind === kind).length !== count)) throw Error('Incomplete directory');
    return data.places;
  });
  return directoryRequest;
}

function placeLabel(p) {
  if (p.kind === 'region') {
    const match = p.name.match(/^(Region [IVX]+(?:-[AB])?) \((.+)\)$/);
    if (match) return match[2] + ' (' + match[1] + ')';
  }
  return p.kind === 'city' && p.name.startsWith('City of ') ? p.name.slice(8) + ' City' : p.name;
}

function locationPicker(prefix, onChange) {
  const get = key => document.getElementById(prefix + key);
  const region = get('region'), province = get('province'), town = get('municipality');
  const note = get('geo-note');
  const controls = [region, province, town];
  const browse = Boolean(onChange);
  let places = [], scope = '', legacy = '', sequence = 0;

  function fill(control, first, rows, visible = true) {
    const options = rows.map(p => new Option(placeLabel(p), p.code))
      .sort((a, b) => a.text.localeCompare(b.text, 'en', { sensitivity: 'base' }));
    control.replaceChildren(new Option(first, ''), ...options);
    control.parentElement.hidden = !visible;
    control.disabled = !visible || !rows.length;
    control.required = !browse && !control.disabled;
    control.removeAttribute('aria-invalid');
  }

  function setTowns(saved) {
    const direct = province.value === '@' || province.disabled;
    const active = Boolean(region.value) && !['*', 'keep'].includes(region.value);
    const rows = active ? places.filter(p => p.region_code === region.value &&
      p.province_code === (direct ? null : province.value)) : [];
    fill(town, browse && province.value !== '@' ? 'All cities and municipalities' : 'Select city or municipality',
      rows, scope !== 'province' && region.value !== 'keep');
    if (saved && rows.some(p => p.code === saved.code)) town.value = saved.code;
    if (region.value === 'keep') note.textContent = 'Saved location: ' + legacy + '. Select a region to correct this unconfirmed location.';
    else if (direct && rows.length) note.textContent = 'These locations have no province parent. Select a city or municipality directly.' +
      (browse && province.value === '@' ? ' Until you choose one, results cover the whole region.' : '');
    else if (province.querySelector('option[value="@"]')) note.textContent = 'For independent cities or other locations directly under this region, choose “No province”.';
    else note.textContent = '';
  }

  function setProvinces(saved) {
    const rows = places.filter(p => p.kind === 'province' && p.region_code === region.value);
    const direct = places.some(p => p.region_code === region.value && p.province_code === null);
    fill(province, browse ? 'All provinces' : 'Select province', rows,
      region.value !== 'keep' && (rows.length > 0 || !direct));
    if (rows.length && direct && scope !== 'province') {
      province.add(new Option('No province · direct cities and towns', '@'));
    }
    if (saved) province.value = saved.kind === 'province' ? saved.code :
      (saved.province_code || (rows.length ? '@' : ''));
    setTowns(saved);
  }

  async function restore(mode, code, original = '') {
    const id = ++sequence;
    scope = mode;
    legacy = original;
    const enabled = browse || mode === 'province' || mode === 'municipality';
    for (const control of controls) fill(control, 'Loading locations…', [], enabled);
    note.textContent = '';
    if (!enabled) return;
    note.textContent = 'Loading the Philippine geographic directory…';
    try {
      const result = await loadDirectory();
      if (id !== sequence) return;
      places = result;
      const rows = places.filter(p => p.kind === 'region' && (mode !== 'province' ||
        places.some(other => other.kind === 'province' && other.region_code === p.code)));
      fill(region, browse ? 'All locations' : 'Select region', rows);
      if (browse) region.add(new Option('Nationwide only', '*'), 1);
      const saved = places.find(p => p.code === code);
      if (saved) region.value = saved.region_code;
      else if (legacy) {
        region.add(new Option('Keep saved location', 'keep'), 1);
        region.value = 'keep';
      }
      setProvinces(saved);
    } catch (err) {
      if (id !== sequence) return;
      for (const control of controls) fill(control, 'Directory unavailable', []);
      note.textContent = 'The complete location directory is unavailable. Reload to retry.';
    }
  }

  function problem() {
    if (browse || !['province', 'municipality'].includes(scope) || region.value === 'keep') return null;
    if (!region.value) return region.id;
    if (!province.disabled && !province.value) return province.id;
    if (scope === 'municipality' && !town.value) return town.id;
    return null;
  }

  function values() {
    if (!browse && !['province', 'municipality'].includes(scope)) return {};
    if (region.value === 'keep') return prefix ? {keep_coverage: true} : {keep_location: true};
    if (region.value === '*') return {coverage: 'nationwide'};
    const params = {};
    if (region.value) params.region_code = region.value;
    if (province.value && province.value !== '@') params.province_code = province.value;
    if (town.value && !town.disabled) params.locality_code = town.value;
    return params;
  }

  region.addEventListener('change', () => { setProvinces(); if (browse) onChange(); });
  province.addEventListener('change', () => { setTowns(); if (browse) onChange(); });
  town.addEventListener('change', () => { if (browse) onChange(); });
  return {restore, values, problem, lock: () => controls.forEach(c => { c.disabled = true; }),
          clear: () => { region.value = ''; setProvinces(); }};
}
