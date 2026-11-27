# Three GRPO steps on the two-app warm start, to prove the memory settings fit before a full run.
D=${GATEBENCH_DIR:?set GATEBENCH_DIR to the GPU working directory}
source $D/env.sh
cd $D/agntid-challenge/agntid_env
rm -rf $D/runs/memtest
timeout 1500 .venv/bin/python -m agntid_env.train_grpo --model $D/runs/sft-multi-s0/merged --suites banking,slack --seed 0 \
  --generations 8 --batch 1 --eval-batch 8 --eval-limit 8 --max-completion 1536 --max-steps 3 --out $D/runs/memtest > $D/memtest.log 2>&1
echo "memtest exit $?"
tr '\r' '\n' < $D/memtest.log | grep -E 'OutOfMemory|/3 \[' | tail -2 | cut -c1-120
