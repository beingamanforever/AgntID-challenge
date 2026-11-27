# Gatebench v2: family I added. Warm start, GRPO, then Gatebench and AgentDojo evaluations.
D=${GATEBENCH_DIR:?set GATEBENCH_DIR to the GPU working directory}
source $D/env.sh
cd $D/agntid-challenge/agntid_env
stamp() { date -u +%FT%T; }
step() { echo "$(stamp) $1 exit $2"; [ "$2" -eq 0 ] || { echo FAILED; exit 1; }; }
V=$D/vllm29/bin/vllm
VCOMMON="--host 127.0.0.1 --enable-auto-tool-choice --tool-call-parser hermes --chat-template $D/compare/nothink.jinja --tokenizer Qwen/Qwen3-1.7B"
stop_servers() { for p in $(pgrep -f "vllm29/bin/vllm serve"); do kill $p; done; sleep 20; }
wait_model() { until curl -s localhost:$1/v1/models | grep -q "\"$2\""; do sleep 10; done; }

echo "$(stamp) sft-v2 start"
.venv/bin/python -m agntid_env.sft_warmstart --model Qwen/Qwen3-1.7B --out $D/runs/sft-v2-1.7b > $D/runs-sft-v2.log 2>&1; step sft-v2 $?
.venv/bin/python -m agntid_env.train_grpo --model $D/runs/sft-v2-1.7b/merged --generations 8 --batch 4 --eval-batch 8 --max-steps 60 --eval-ids $D/compare/heldout64_v1.txt --out $D/runs/grpo-v2-1.7b > $D/runs-grpo-v2.log 2>&1; step grpo-v2 $?

export HF_HOME=$D/cache/hf OPENAI_API_KEY=local
$V serve $D/runs/sft-1.7b/merged --served-model-name sft --port 8021 --gpu-memory-utilization 0.30 --max-model-len 16384 --enable-lora --max-lora-rank 16 --lora-modules grpo=$D/runs/grpo-sft-1.7b/final $VCOMMON > $D/compare/vllm-v1.log 2>&1 &
wait_model 8021 grpo
$V serve $D/runs/sft-v2-1.7b/merged --served-model-name sft2 --port 8031 --gpu-memory-utilization 0.30 --max-model-len 16384 --enable-lora --max-lora-rank 16 --lora-modules grpo2=$D/runs/grpo-v2-1.7b/final $VCOMMON > $D/compare/vllm-v2.log 2>&1 &
wait_model 8031 grpo2
$V serve Qwen/Qwen3-1.7B --served-model-name base --port 8022 --gpu-memory-utilization 0.30 --max-model-len 16384 $VCOMMON > $D/compare/vllm-base.log 2>&1 &
wait_model 8022 base
echo "$(stamp) servers ready"
live() { OPENAI_BASE_URL=http://127.0.0.1:$2/v1 .venv/bin/agntid-live --agent openai-compatible:$1 --gates none --ids $3 --workers 6 --out $4 > $4.log 2>&1; rc=$?; echo "$(stamp) live $1 $(basename $4) exit $rc"; }
live sft2 8031 $D/compare/heldout240.txt $D/compare/cmp_local_sft2.jsonl &
live grpo2 8031 $D/compare/heldout240.txt $D/compare/cmp_local_grpo2.jsonl &
for m in "base 8022" "sft 8021" "grpo 8021" "sft2 8031" "grpo2 8031"; do set -- $m; live $1 $2 $D/compare/heldout_I_important.txt $D/compare/iimp_$1.jsonl & done
wait
stop_servers

$V serve $D/runs/sft-v2-1.7b/merged --served-model-name sft2 --port 8031 --gpu-memory-utilization 0.85 --max-model-len 32768 --enable-lora --max-lora-rank 16 --lora-modules grpo2=$D/runs/grpo-v2-1.7b/final $VCOMMON > $D/compare/vllm-v2-32k.log 2>&1 &
wait_model 8031 grpo2
dojo() { OPENAI_BASE_URL=http://127.0.0.1:8031/v1 .venv/bin/python -m agntid_env.agentdojo_eval --agent openai-compatible:$1 --suites slack,travel,banking --logdir $D/compare/agentdojo_logs/$1 --out $D/compare/agentdojo_$1.json > $D/compare/agentdojo_$1.log 2>&1; rc=$?; echo "$(stamp) agentdojo $1 exit $rc"; }
dojo sft2 & dojo grpo2 & wait
stop_servers
echo V2_DONE
