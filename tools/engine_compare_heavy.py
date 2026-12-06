"""Diagnostic for ENGINE_COMPARE.md (exploratory): is a heavy atom's ADP disagreement with SHELXL caused by the
anomalous-dispersion values (Sasaki in our pipeline, International Tables in SHELXL)? Refines the deposited model
three ways and prints max |U(smtbx) - U(SHELXL)| / s.u.(SHELXL) for one atom:
  pipeline (as the benchmark), SHELXL's merged data, and SHELXL's merged data + SHELXL's f', f''.
Needs SCRATCH/<id>/{s.cif,fcf.hkl} from engine_compare.py and engine_compare_inputs.py. Patches stay in this process.

ENGINE_SRC=tasks engine_compare_heavy.py ROOT SCRATCH ID LABEL [ID LABEL ...]
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xtal_lib as X
from cctbx import xray, adptbx
from iotbx import cif
root, scratch = sys.argv[1], sys.argv[2]
SRC = os.environ.get('ENGINE_SRC', 'work'); assert SRC in ('work', 'tasks')
MODEL = lambda i: '%s/work/%s/model.res' % (root, i) if SRC == 'work' else '%s/tasks/%s/truth.res' % (root, i)
HKL = lambda i: '%s/work/%s/data.hkl' % (root, i) if SRC == 'work' else '%s/tasks/%s/input/data.hkl' % (root, i)
orig = xray.structure.set_inelastic_form_factors


def num(s):
    m = re.match(r'^([-+]?\d*\.?\d+)(?:\((\d+)\))?$', str(s)); d = len(m.group(1).split('.')[1]) if '.' in m.group(1) else 0
    return float(m.group(1)), (int(m.group(2)) * 10 ** -d if m.group(2) else None)


args = sys.argv[3:]
for i, lab in zip(args[::2], args[1::2]):
    lab = lab.upper(); wd = os.path.join(scratch, i)
    c = list(cif.reader(file_path=wd + '/s.cif').model().values())[0]
    k = [str(x).upper() for x in c['_atom_site_aniso_label']].index(lab)
    sh = [num(c['_atom_site_aniso_U_%s' % ij][k]) for ij in ('11', '22', '33', '12', '13', '23')]
    disp = {str(e).upper(): (float(a), float(b)) for e, a, b in zip(c['_atom_type_symbol'], c['_atom_type_scat_dispersion_real'], c['_atom_type_scat_dispersion_imag'])}

    def patched(self, photon, table, set_use_fp_fdp=True):
        for s in self.scatterers():
            s.fp, s.fdp = disp[s.scattering_type.upper()]; s.flags.set_use_fp_fdp(True)
        return self
    out = []
    for name, hkl, p in (('pipeline', HKL(i), False), ('SHELXL merged data', wd + '/fcf.hkl', False), ('merged + SHELXL dispersion', wd + '/fcf.hkl', True)):
        xray.structure.set_inelastic_form_factors = patched if p else orig
        r = X.refine(open(MODEL(i)).read(), hkl, wd + '/_heavy.res', cycles=60)
        sc = [s for s in r.xs.scatterers() if s.label.upper() == lab][0]
        u = adptbx.u_star_as_u_cif(r.xs.unit_cell(), sc.u_star)
        out.append('%s %.1f' % (name, max(abs(a - v) / su for a, (v, su) in zip(u, sh) if su)))
    xray.structure.set_inelastic_form_factors = orig
    print(i, lab, 'max |dU|/su:', ' | '.join(out), flush=True)
