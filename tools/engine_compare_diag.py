"""Diagnostic for ENGINE_COMPARE.md (exploratory): refine with smtbx as the benchmark does, but drop systematically
absent reflections (as SHELXL does), and print the statistics beside SHELXL's from engine_compare/<id>/compare.json.
Also counts the merged, non-absent reflections inside the OMIT 2-theta limit and how many have I < 0.
Changes nothing in tools/xtal_lib.py; the patch lives only in this process.

engine_compare_diag.py ROOT SCRATCH ids...
"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xtal_lib as X
from iotbx.shelx import hklf
root, scratch = sys.argv[1], sys.argv[2]
# Input source: ENGINE_SRC=work (default; deposited files in work/<id>) or tasks (tasks/<id>/truth.res, the deposited
# model, and tasks/<id>/input/data.hkl, as the benchmark's reference refinement uses them).
SRC = os.environ.get('ENGINE_SRC', 'work'); assert SRC in ('work', 'tasks')
MODEL = lambda i: '%s/work/%s/model.res' % (root, i) if SRC == 'work' else '%s/tasks/%s/truth.res' % (root, i)
HKL = lambda i: '%s/work/%s/data.hkl' % (root, i) if SRC == 'work' else '%s/tasks/%s/input/data.hkl' % (root, i)
orig = X.load_obs


def no_absent(res_text, hkl_path, cs, wl):
    o = orig(res_text, hkl_path, cs, wl)
    return o.select(~o.sys_absent_flags().data())


for i in sys.argv[3:]:
    s = json.load(open('%s/engine_compare/%s/compare.json' % (root, i)))['shelxl']
    text = open(MODEL(i)).read(); hkl = HKL(i)
    X.load_obs = orig; r0 = X.refine(text, hkl, scratch + '/_d.res', cycles=60)
    absent = int(sum(r0.obs.sys_absent_flags().data()))
    X.load_obs = no_absent; r = X.refine(text, hkl, scratch + '/_d.res', cycles=60)
    ma = hklf.reader(file_object=open(hkl)).as_miller_arrays(crystal_symmetry=r.xs.crystal_symmetry())[0].merge_equivalents().array()
    ma = ma.select(~ma.sys_absent_flags().data())
    m = X.Model(text); om = [l.split() for l in m.lines if X.keyword(l) == 'OMIT' and len(l.split()) == 3]
    if om: ma = ma.resolution_filter(d_min=m.cell[0] / (2 * math.sin(math.radians(float(om[0][2]) / 2))))
    print(i, '| absences kept by the pipeline %d | without them: n %d vs SHELXL %d | R1 %.4f vs %.4f | wR2 %.4f vs %.4f | GooF %.3f vs %.3f | merged non-absent in range %d, I<0 %d'
          % (absent, r.n_obs, s['n_all'], r.r1, s['R1'], r.wr2, s['wR2'], r.gof, s['GooF'], ma.size(), sum(1 for v in ma.data() if v < 0)), flush=True)
