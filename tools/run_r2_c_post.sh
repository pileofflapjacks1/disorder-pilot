#!/bin/bash
# Round 2, after C has run (Amendment 1): score C, check plausibility, add C's R1-lowering false positives to the
# blinded adjudication (batch 2), then write the report. Laptop only, no API cost.
# run_r2_c_post.sh ROOT IDS_FILE N D2
cd "$1" || exit 1
cat "$2" | xargs -P 4 -n 1 sh -c '
  [ -f tasks/$0/C/score.json ] || env/bin/python tools/score.py $PWD C $0
  [ -f tasks/$0/C/plausible.json ] || env/bin/python tools/plausible.py $PWD C $0' >> r2_c_post.log 2>&1
env/bin/python tools/adjudicate_r2.py $PWD batch2 | tee -a r2_c_post.log
for NN in $(env/bin/python -I -c "import json; k=json.load(open('adjudication_r2/_key.json')); print(' '.join(n for n, v in k.items() if v[1] == 'C'))"); do
  [ -f adjudication_r2/case$NN/stats.json ] || env/bin/python tools/adjudicate_r2.py $PWD case $NN >> r2_c_post.log 2>&1
done
env/bin/python tools/adjudicate_r2.py $PWD index >> r2_c_post.log 2>&1
env/bin/python -I tools/report_r2.py $PWD "$3" "$4"
