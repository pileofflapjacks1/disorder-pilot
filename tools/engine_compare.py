"""Second-engine check: SHELXL vs our smtbx pipeline (tools/xtal_lib.py). EXPLORATORY: outside the frozen round-2
analysis; it changes no system, scorer or decision rule. Written 2026-12-01 before any comparison was run.

engine_compare.py ROOT SHELXL_BIN SCRATCH ids...   reads ROOT/work/<id>/{model.res,data.hkl};
writes ROOT/engine_compare/<id>/{shelxl.res,shelxl.lst,smtbx.res,compare.json} and prints one line per structure.

Both engines start from the same deposited model and the same data:
  - SHELXL 2025/1: the model as an .ins with L.S. 30 and ACTA (other instructions as deposited); one run.
  - smtbx: xtal_lib.refine(model, hkl, cycles=40), exactly as every system in the benchmark uses it.
Tolerance = SHELXL's own standard uncertainties (from its ACTA CIF), non-H atoms only (H atoms ride).

Agreement criteria, fixed before the first run:
  1. |R1(smtbx) - R1(SHELXL)| <= 0.002, |wR2 difference| <= 0.005, |GooF difference| <= 0.02
     (R1 for I > 2 sigma(I) in both; wR2 on all data).
  2. Coordinates: >= 95% of non-H atoms have every fractional coordinate within 3 s.u. of SHELXL's.
  3. Displacement parameters: >= 95% of non-H atoms have every Uij (or Uiso) within 3 s.u.
  4. Refined occupancies (free variables, disordered structures only): every one within 3 s.u.
A structure AGREES if all applicable criteria hold. Differences are reported either way, with the worst atoms.
"""
import sys, os, re, json, shutil, subprocess, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xtal_lib as X
from iotbx import cif
from cctbx import adptbx

root, SHELXL, scratch = sys.argv[1], sys.argv[2], sys.argv[3]
# Input source: ENGINE_SRC=work (default; deposited files in work/<id>) or tasks (tasks/<id>/truth.res, the deposited
# model, and tasks/<id>/input/data.hkl, as the benchmark's reference refinement uses them).
SRC = os.environ.get('ENGINE_SRC', 'work'); assert SRC in ('work', 'tasks')
MODEL = lambda i: '%s/work/%s/model.res' % (root, i) if SRC == 'work' else '%s/tasks/%s/truth.res' % (root, i)
HKL = lambda i: '%s/work/%s/data.hkl' % (root, i) if SRC == 'work' else '%s/tasks/%s/input/data.hkl' % (root, i)
TOL = dict(R1=0.002, wR2=0.005, GooF=0.02, sigma=3.0, frac=0.95)


def num(s):
    """'0.1234(5)' -> (0.1234, 0.0005); '0.5' -> (0.5, None)."""
    s = str(s); m = re.match(r'^([-+]?\d*\.?\d+)(?:\((\d+)\))?$', s)
    if not m: return None, None
    v = float(m.group(1)); su = None
    if m.group(2):
        dec = len(m.group(1).split('.')[1]) if '.' in m.group(1) else 0
        su = int(m.group(2)) * 10 ** -dec
    return v, su


def shelx_hkl(src, dst):
    """Rewrite the .hkl for SHELXL from exactly what cctbx's SHELX reader (the benchmark's reader) gets from it,
    in SHELX's fixed 3I4,2F8.2 format with 2 decimals. Some CIF-extracted files carry 3+ decimals that SHELXL
    misreads. Unmerged, same order. Returns (HKLF scale factor, n reflections): intensities are divided by the factor
    if they would overflow F8.2, and HKLF 4 s multiplies them back. A file cctbx cannot read raises, so the
    structure is skipped for both engines."""
    from iotbx.shelx import hklf
    ma = hklf.reader(file_object=open(src)).as_miller_arrays()[0]
    I, sig = ma.data(), ma.sigmas(); top = max(max(abs(v) for v in I), max(sig)); s = 1
    while top / s > 99999.99: s *= 10
    with open(dst, 'w') as f:
        for h, v, e in zip(ma.indices(), I, sig):
            f.write('%4d%4d%4d%8.2f%8.2f\n' % (h[0], h[1], h[2], v / s, e / s))
        f.write('%4d%4d%4d%8.2f%8.2f\n' % (0, 0, 0, 0, 0))
    return s, ma.size()


def wrap80(line):
    """SHELX instruction lines may not exceed 80 characters. The benchmark's generated truth.res files have
    unwrapped atom lines, which cctbx accepts. Split at token boundaries with SHELX's ' =' continuation; the
    content is unchanged."""
    if len(line) <= 79: return [line]
    out, cur = [], ''
    for t in line.split():
        if cur and len(cur) + 1 + len(t) > 70: out.append(cur + ' ='); cur = '    ' + t
        else: cur = (cur + ' ' + t) if cur else t
    return out + [cur]


def run_shelxl(i, wd):
    text = open(MODEL(i)).read()
    lines = text.split('\n'); end = next(k for k, l in enumerate(lines) if X.keyword(l) == 'HKLF')
    body = []
    for l in lines[:end + 1]:
        kw = X.keyword(l)
        if kw in ('L.S.', 'CGLS'): body.append('L.S. 30'); continue
        if kw == 'ACTA': continue
        body.append(l)
    k = next(k for k, l in enumerate(body) if X.keyword(l) == 'FVAR')
    body.insert(k, 'ACTA')
    if not any(X.keyword(l) in ('L.S.', 'CGLS') for l in body): body.insert(k, 'L.S. 30')
    scale, nref = shelx_hkl(HKL(i), wd + '/s.hkl')
    if scale != 1:
        hk = next(k for k, l in enumerate(body) if X.keyword(l) == 'HKLF'); t = body[hk].split()
        if len(t) > 2: raise RuntimeError('HKLF already has a scale factor: ' + body[hk])
        body[hk] = 'HKLF %s %d' % (t[1], scale)
    open(wd + '/s.ins', 'w').write('\n'.join(w for l in body for w in wrap80(l)) + '\nEND\n')
    p = subprocess.run([SHELXL, 's'], cwd=wd, capture_output=True, text=True, timeout=1800)
    lst = open(wd + '/s.lst').read() if os.path.exists(wd + '/s.lst') else p.stdout
    if not os.path.exists(wd + '/s.cif'): raise RuntimeError('SHELXL wrote no CIF: ' + p.stdout[-300:])
    c = list(cif.reader(file_path=wd + '/s.cif').model().values())[0]
    g = lambda k: num(c.get(k))[0]
    stats = dict(R1=g('_refine_ls_R_factor_gt'), wR2=g('_refine_ls_wR_factor_ref'), GooF=g('_refine_ls_goodness_of_fit_ref'),
                 npar=int(g('_refine_ls_number_parameters')), n_gt=int(g('_reflns_number_gt')), n_all=int(g('_reflns_number_total')),
                 max_shift_su=g('_refine_ls_shift/su_max'))
    atoms = {}
    for k, lab in enumerate(c['_atom_site_label']):
        if str(c['_atom_site_type_symbol'][k]).upper() in ('H', 'D'): continue
        a = dict(xyz=[num(c['_atom_site_fract_%s' % ax][k]) for ax in 'xyz'], occ=num(c['_atom_site_occupancy'][k]),
                 uiso=num(c['_atom_site_U_iso_or_equiv'][k]), adp=str(c['_atom_site_adp_type'][k]))
        atoms[lab.upper()] = a
    if '_atom_site_aniso_label' in c:
        for k, lab in enumerate(c['_atom_site_aniso_label']):
            if lab.upper() in atoms:
                atoms[lab.upper()]['uij'] = [num(c['_atom_site_aniso_U_%s' % ij][k]) for ij in ('11', '22', '33', '12', '13', '23')]
    return stats, atoms, lst


def run_smtbx(i, wd):
    r = X.refine(open(MODEL(i)).read(), HKL(i), wd + '/_m.res', cycles=40)
    uc = r.xs.unit_cell(); atoms = {}
    for s in r.xs.scatterers():
        if s.scattering_type.upper() in ('H', 'D'): continue
        a = dict(xyz=list(s.site), occ=s.occupancy)
        if s.flags.use_u_aniso(): a['uij'] = list(adptbx.u_star_as_u_cif(uc, s.u_star))
        else: a['uiso'] = s.u_iso
        atoms[s.label.upper()] = a
    stats = dict(R1=r.r1, wR2=r.wr2, GooF=r.gof, npar=r.npar, n_obs=r.n_obs, n_iter=r.n_iter)
    return stats, atoms, r.model_text


def compare(i):
    bad = X.Model(open(MODEL(i)).read()).unsupported()
    if bad: raise RuntimeError('SKIPPED: instructions our pipeline rejects (%s), e.g. ABIN = solvent mask with no .fab' % ' '.join(bad))
    wd = os.path.join(scratch, i); shutil.rmtree(wd, ignore_errors=True); os.makedirs(wd)
    od = '%s/engine_compare/%s' % (root, i); os.makedirs(od, exist_ok=True)
    s_stats, s_atoms, lst = run_shelxl(i, wd)
    m_stats, m_atoms, m_text = run_smtbx(i, wd)
    shutil.copy(wd + '/s.res', od + '/shelxl.res'); open(od + '/shelxl.lst', 'w').write(lst); open(od + '/smtbx.res', 'w').write(m_text)
    rows = []; missing = sorted(set(s_atoms) ^ set(m_atoms))
    for lab in sorted(set(s_atoms) & set(m_atoms)):
        sa, ma = s_atoms[lab], m_atoms[lab]
        dz = []
        for (v, su), w in zip(sa['xyz'], ma['xyz']):
            d = (w - v + 0.5) % 1.0 - 0.5   # same position modulo a lattice translation
            dz.append(abs(d) / su if su else (0.0 if abs(d) < 1e-5 else float('inf')))
        du = []
        if 'uij' in sa and 'uij' in ma: du = [abs(w - v) / su if su else (0.0 if abs(w - v) < 1e-5 else float('inf')) for (v, su), w in zip(sa['uij'], ma['uij'])]
        elif 'uij' not in sa and 'uiso' in ma: v, su = sa['uiso']; du = [abs(ma['uiso'] - v) / su if su else (0.0 if abs(ma['uiso'] - v) < 1e-5 else float('inf'))]
        else: du = [float('inf')]   # aniso in one engine, iso in the other
        (ov, osu) = sa['occ']; do = abs(ma['occ'] - ov) / osu if osu else None
        rows.append(dict(label=lab, xyz_sigma=round(max(dz), 2), u_sigma=round(max(du), 2), occ_shelxl=ov, occ_smtbx=round(ma['occ'], 4),
                         occ_sigma=None if do is None else round(do, 2)))
    n = len(rows); frac = lambda key: sum(r[key] <= TOL['sigma'] for r in rows) / n if n else 0
    refined_occ = [r for r in rows if r['occ_sigma'] is not None]
    crit = dict(stats=all(abs(m_stats[k] - s_stats[k]) <= TOL[k] for k in ('R1', 'wR2', 'GooF')),
                coords=frac('xyz_sigma') >= TOL['frac'], adps=frac('u_sigma') >= TOL['frac'],
                occupancies=all(r['occ_sigma'] <= TOL['sigma'] for r in refined_occ) if refined_occ else None, labels_match=not missing)
    out = dict(id=i, shelxl=s_stats, smtbx=m_stats, n_atoms=n, missing_or_extra=missing,
               frac_coords_within=round(frac('xyz_sigma'), 3), frac_adps_within=round(frac('u_sigma'), 3), n_refined_occ=len(refined_occ),
               criteria=crit, agrees=all(v for v in crit.values() if v is not None),
               worst_coords=sorted(rows, key=lambda r: -r['xyz_sigma'])[:5], worst_adps=sorted(rows, key=lambda r: -r['u_sigma'])[:5],
               occupancies=refined_occ, atoms=rows)
    json.dump(out, open(od + '/compare.json', 'w'), indent=1)
    return out


if __name__ == '__main__':
    for i in sys.argv[4:]:
        try:
            o = compare(i)
            print(i, 'AGREES' if o['agrees'] else 'DIFFERS', '| R1 %.4f vs %.4f | wR2 %.4f vs %.4f | GooF %.3f vs %.3f | coords %.0f%% adps %.0f%% within 3 su | occ %s | %s'
                  % (o['shelxl']['R1'], o['smtbx']['R1'], o['shelxl']['wR2'], o['smtbx']['wR2'], o['shelxl']['GooF'], o['smtbx']['GooF'],
                     100 * o['frac_coords_within'], 100 * o['frac_adps_within'], o['criteria']['occupancies'], {k: v for k, v in o['criteria'].items() if v is False}), flush=True)
        except Exception as e:
            print(i, 'ERROR %s: %s' % (type(e).__name__, str(e)[:300]), flush=True)
