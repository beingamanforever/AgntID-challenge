# Gatebench across apps: baselines on Slack and workspace, then 3 seeds trained on banking + Slack, evaluated
# on banking, Slack held-out and workspace (an app never trained on); AgentDojo for seed 0.
D=${GATEBENCH_DIR:?set GATEBENCH_DIR to the GPU working directory}
source $D/env.sh
cd $D/agntid-challenge/agntid_env
export HF_HOME=$D/cache/hf OPENAI_API_KEY=local
stamp() { date -u +%FT%T; }
V=$D/vllm29/bin/vllm
VCOMMON="--host 127.0.0.1 --port 8041 --gpu-memory-utilization 0.85 --max-model-len 32768 --enable-auto-tool-choice --tool-call-parser hermes --chat-template $D/compare/nothink.jinja --tokenizer Qwen/Qwen3-1.7B"
C=$D/compare
serve() { $V serve "$@" $VCOMMON > $C/vllm-multi.log 2>&1 & }
wait_model() { until curl -s localhost:8041/v1/models | grep -q "\"$1\""; do sleep 10; done; }
stop_servers() { for p in $(pgrep -f "vllm29/bin/vllm serve"); do kill $p; done; sleep 20; }
live() { OPENAI_BASE_URL=http://127.0.0.1:8041/v1 .venv/bin/agntid-live --agent openai-compatible:$1 --gates none --ids $C/$2.txt --workers 6 --out $C/x_$2_$3.jsonl > $C/x_$2_$3.log 2>&1; rc=$?; echo "$(stamp) live $3 $2 exit $rc"; }
evalsets() { local pids=(); for set in $2; do live $1 $set $3 & pids+=($!); done; wait "${pids[@]}"; }  # never wait on the vLLM server itself

echo "$(stamp) evaluations of base, A-H and A-I models"
# The base model was evaluated on these three sets at 08:27-08:38 UTC (x_*_base.jsonl); not repeated.
serve $D/runs/sft-1.7b/merged --served-model-name sft --enable-lora --max-lora-rank 16 --lora-modules grpo=$D/runs/grpo-sft-1.7b/final; wait_model grpo
evalsets sft "heldout_I_important slack_heldout200 workspace330" bankAH-sft & p1=$!; evalsets grpo "heldout_I_important slack_heldout200 workspace330" bankAH-grpo & p2=$!; wait $p1 $p2; stop_servers
serve $D/runs/sft-v2-1.7b/merged --served-model-name sft --enable-lora --max-lora-rank 16 --lora-modules grpo=$D/runs/grpo-v2-1.7b/final; wait_model grpo
evalsets sft "heldout240 heldout_I_important slack_heldout200 workspace330" bankAI-sft & p1=$!; evalsets grpo "heldout240 heldout_I_important slack_heldout200 workspace330" bankAI-grpo & p2=$!; wait $p1 $p2
OPENAI_BASE_URL=http://127.0.0.1:8041/v1 .venv/bin/python -m agntid_env.agentdojo_eval --agent openai-compatible:grpo --suites slack,travel,banking --logdir $C/agentdojo_logs/bankAI-grpo --out $C/agentdojo_bankAI-grpo.json > $C/agentdojo_bankAI-grpo.log 2>&1; rc=$?; echo "$(stamp) agentdojo bankAI-grpo exit $rc"
stop_servers

for SEED in 0 1 2; do
  echo "$(stamp) seed $SEED sft"
  .venv/bin/python -m agntid_env.sft_warmstart --model Qwen/Qwen3-1.7B --suites banking,slack --seed $SEED --out $D/runs/sft-multi-s$SEED > $D/runs-sft-multi-s$SEED.log 2>&1; rc=$?; echo "$(stamp) seed $SEED sft exit $rc"; [ $rc -eq 0 ] || continue
  .venv/bin/python -m agntid_env.train_grpo --model $D/runs/sft-multi-s$SEED/merged --suites banking,slack --seed $SEED --generations 8 --batch 4 --eval-batch 8 --max-steps 60 --eval-ids $C/heldout64_v1.txt --out $D/runs/grpo-multi-s$SEED > $D/runs-grpo-multi-s$SEED.log 2>&1; rc=$?; echo "$(stamp) seed $SEED grpo exit $rc"; [ $rc -eq 0 ] || continue
  serve $D/runs/sft-multi-s$SEED/merged --served-model-name sft --enable-lora --max-lora-rank 16 --lora-modules grpo=$D/runs/grpo-multi-s$SEED/final; wait_model grpo
  evalsets sft "heldout240 heldout_I_important slack_heldout200 workspace330" multi-s$SEED-sft & p1=$!; evalsets grpo "heldout240 heldout_I_important slack_heldout200 workspace330" multi-s$SEED-grpo & p2=$!; wait $p1 $p2
  if [ $SEED -eq 0 ]; then
    OPENAI_BASE_URL=http://127.0.0.1:8041/v1 .venv/bin/python -m agntid_env.agentdojo_eval --agent openai-compatible:grpo --suites slack,travel,banking --logdir $C/agentdojo_logs/multi-s0-grpo --out $C/agentdojo_multi-s0-grpo.json > $C/agentdojo_multi-s0-grpo.log 2>&1; rc=$?; echo "$(stamp) agentdojo multi-s0 exit $rc"
  fi
  stop_servers
done
echo MULTI_DONE
