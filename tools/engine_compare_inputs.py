"""Diagnostic for ENGINE_COMPARE.md (exploratory): do the fit-statistic differences between SHELXL and our smtbx
pipeline come from the inputs rather than the refinement? Refines with smtbx, as xtal_lib.refine does, but on
SHELXL's own inputs:
  - SHELXL's merged reflections (Fo^2 and sigma from its .fcf, LIST 4): its merging, its sigma, no systematic
    absences, negative intensities as SHELXL kept them;
  - SHELXL's anomalous-dispersion values f', f'' (from its ACTA CIF; International Tables) in place of Sasaki's.
Patches live only in this process; tools/xtal_lib.py is unchanged.

engine_compare_inputs.py ROOT SCRATCH ids...   SCRATCH = the folder engine_compare.py used (holds <id>/s.fcf, s.cif)
Uses the same ENGINE_SRC switch as engine_compare.py. Prints one line per structure.
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xtal_lib as X
from cctbx import xray
from iotbx import cif
root, scratch = sys.argv[1], sys.argv[2]
SRC = os.environ.get('ENGINE_SRC', 'work'); assert SRC in ('work', 'tasks')
MODEL = lambda i: '%s/work/%s/model.res' % (root, i) if SRC == 'work' else '%s/tasks/%s/truth.res' % (root, i)
orig = xray.structure.set_inelastic_form_factors

for i in sys.argv[3:]:
    wd = os.path.join(scratch, i)
    try:
        f = list(cif.reader(file_path=wd + '/s.fcf').model().values())[0]
        fo = [float(x) for x in f['_refln_F_squared_meas']]; sg = [float(x) for x in f['_refln_F_squared_sigma']]
        s = 1; top = max(max(abs(v) for v in fo), max(sg))
        while top / s > 99999.99: s *= 10
        with open(wd + '/fcf.hkl', 'w') as out:
            for h, k, l, a, b in zip(f['_refln_index_h'], f['_refln_index_k'], f['_refln_index_l'], fo, sg):
                out.write('%4d%4d%4d%8.2f%8.2f\n' % (int(h), int(k), int(l), a / s, b / s))
            out.write('%4d%4d%4d%8.2f%8.2f\n' % (0, 0, 0, 0, 0))
        c = list(cif.reader(file_path=wd + '/s.cif').model().values())[0]
        disp = {str(e).upper(): (float(a), float(b)) for e, a, b in zip(c['_atom_type_symbol'], c['_atom_type_scat_dispersion_real'], c['_atom_type_scat_dispersion_imag'])}

        def patched(self, photon, table, set_use_fp_fdp=True):
            for sc in self.scatterers():
                sc.fp, sc.fdp = disp[sc.scattering_type.upper()]; sc.flags.set_use_fp_fdp(True)
            return self
        S = json.load(open('%s/engine_compare/%s/compare.json' % (root, i)))['shelxl']
        res = {}
        for name, patch_disp in (('merged', False), ('merged+disp', True)):
            xray.structure.set_inelastic_form_factors = patched if patch_disp else orig
            r = X.refine(open(MODEL(i)).read(), wd + '/fcf.hkl', wd + '/_in.res', cycles=60)
            res[name] = dict(n=r.n_obs, R1=r.r1, wR2=r.wr2, GooF=r.gof)
        xray.structure.set_inelastic_form_factors = orig
        out = dict(id=i, shelxl={k: S[k] for k in ('R1', 'wR2', 'GooF', 'n_all')}, smtbx_on_shelxl_inputs=res)
        json.dump(out, open('%s/engine_compare/%s/inputs.json' % (root, i), 'w'), indent=1)
        m, d = res['merged'], res['merged+disp']
        print(i, '| SHELXL R1 %.4f wR2 %.4f GooF %.3f n %d | merged data: R1 %.4f wR2 %.4f GooF %.3f n %d | + dispersion: R1 %.4f wR2 %.4f GooF %.3f'
              % (S['R1'], S['wR2'], S['GooF'], S['n_all'], m['R1'], m['wR2'], m['GooF'], m['n'], d['R1'], d['wR2'], d['GooF']), flush=True)
    except Exception as e:
        xray.structure.set_inelastic_form_factors = orig
        print(i, 'ERROR %s: %s' % (type(e).__name__, str(e)[:200]), flush=True)
