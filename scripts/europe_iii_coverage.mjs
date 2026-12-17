// Offline candidate finder. Never creates a vehicle, price, market or readiness flag.
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const clean = s => s.normalize('NFD').replace(/\p{M}/gu, '').toUpperCase()
  .replace(/[^A-Z0-9+]+/g, ' ').trim();
const brand = s => clean(s).replaceAll(' ', '');
export function family(make, model) {
  const b = brand(make);
  let name = clean(model);
  if (b === 'RENAULT') name = name.replace(/^RENAULT /, '').replace(/^R([45])\b/, '$1');
  if (b === 'CITROEN') name = name.replace(/^E (C[34])\b/, '$1');
  if (b === 'PEUGEOT') name = name.replace(/^E (\d+)/, '$1');
  if (b === 'AUDI') name = name.replace(/^(RS|S) E TRON/, 'E TRON');
  if (b === 'SUZUKI') name = name.replace(/^E VITARA/, 'VITARA');
  if (b === 'VOLKSWAGEN' && /^ID 4 ID TIGUAN/.test(name)) return 'ID 4';
  if (b === 'DSAUTOMOBILES') name = name.replace(/^DS /, '');
  if (b === 'OMODA') name = name.replace(/^5 EV\b/, 'E5');
  if (b === 'FIAT') name = name.replace(/^(500|600)E?\b/, '$1');
  if (b === 'MERCEDESBENZ' && name.startsWith('C KLASSE')) return 'C';
  if (b === 'MG') name = name.replace(/^MG4 EV URBAN/, 'MG4 URBAN');
  if (b === 'FORD' && /^E (TRANSIT|TOURNEO) /.test(name)) return name.split(' ').slice(0,3).join(' ');
  if (/^(C3 AIRCROSS|C4 X|DOLPHIN SURF|SEAL U|MG4 URBAN|CLA SHOOTING|ET5 TOURING|AMG GT|C HR\+?|GRANDE PANDA)( |$)/.test(name)
      || /^(E|ATTO|VF|MIFA|MODEL|IONIQ|ID|AION|DEEPAL|N|CX|SEALION|RANGE) /.test(name))
    return name.split(' ').slice(0,2).join(' ');
  return name.split(' ')[0];
}

// An explicit disagreement is useful for triage. Unknowns never prove a match.
function conflicts(model, candidate) {
  const years = model.match(/\bMY(\d{2})(?:-(\d{2}))?(?![\d.])/i);
  if (years && candidate.model_year) {
    const y = Number(candidate.model_year);
    if (y < 2000 + Number(years[1]) || y > 2000 + Number(years[2] ?? years[1])) return true;
  }
  const drive = model.toUpperCase().match(/\b[RAF]WD\b/g) ?? [];
  return drive.length === 1 && ['AWD','FWD','RWD'].includes(candidate.drivetrain)
      && candidate.drivetrain !== drive[0];
}

export function compare(configs, rows) {
  const makes = new Set(configs.map(c => brand(c.make)));
  const index = new Map();
  for (const c of configs) {
    const key = brand(c.make) + '/' + family(c.make,c.model);
    if (!index.has(key)) index.set(key, []);
    index.get(key).push(c);
  }
  const seen = new Set();
  return rows.map(({id,make,model,status}) => {
    if (![id,make,model].every(v => typeof v === 'string' && v.trim()) ||
        !brand(make) || !clean(model) || seen.has(id) || !['past','current','future'].includes(status))
      throw new Error('Invalid or duplicate benchmark row ' + id);
    seen.add(id);
    const group = family(make,model);
    const candidates = [...(index.get(brand(make) + '/' + group) || [])];
    if (brand(make) === 'VOLKSWAGEN' && group === 'ID TIGUAN') {
      candidates.push(...(index.get('VOLKSWAGEN/ID 4') || []).filter(c => clean(c.model).includes('ID TIGUAN')));
    }
    const bev = candidates.filter(c => ['BEV','Elektrizitaet','Strom'].includes(c.powertrain));
    const result = !makes.has(brand(make)) ? 'absent_make' : !candidates.length ? 'review_family' :
      !bev.length ? 'review_powertrain' :
      bev.every(c => conflicts(model,c)) ? 'qualifier_conflict' : 'review_variant';
    return {id,make,group,status,result,candidates:candidates.map(c=>c.config_id).sort(),
      electric_candidates:bev.map(c=>c.config_id).sort()};
  });
}

export function summarize(rows) {
  const totals = {}, groups = new Map();
  for (const r of rows) {
    const counts = totals[r.status] ??= {};
    counts[r.result] = (counts[r.result] || 0) + 1;
    if (r.status !== 'current') continue;
    const key = r.make + '/' + r.group;
    if (!groups.has(key)) groups.set(key,{make:r.make,family:r.group,listing_count:0,
      reviews:{},inventory_candidates:r.candidates.length,electric_candidates:r.electric_candidates.length});
    const row = groups.get(key);
    row.listing_count++;
    row.reviews[r.result] = (row.reviews[r.result] || 0) + 1;
  }
  return {totals, current_groups:[...groups.keys()].sort().map(k=>groups.get(k))};
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [inventory, input, mode] = process.argv.slice(2);
  const rows = readFileSync(input,'utf8').trim().split(/\r?\n/).map(s=>JSON.parse(s));
  const result = compare(JSON.parse(readFileSync(inventory,'utf8')).configurations,rows);
  console.log(JSON.stringify(mode === '--detail' ? result : summarize(result), null, 2));
}
