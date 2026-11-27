# Stop the pipeline and its servers; finished outputs (x_*.jsonl) are kept.
tmux kill-session -t gatebench-multi 2>/dev/null
for p in $(pgrep -f "agntid-live|agntid_env.agentdojo_eval|agntid_env.train_grpo|agntid_env.sft_warmstart"); do kill $p; done
for p in $(pgrep -f "vllm29/bin/vllm serve"); do kill $p; done
sleep 20
nvidia-smi --query-gpu=memory.used --format=csv,noheader
