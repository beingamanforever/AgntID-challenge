#!/bin/bash
# Re-run the core gate benchmark (deterministic and LLM-judge gates) on banking, then replay and score.
set -a; source ~/.openrouter_env; set +a
export SSL_CERT_FILE=/etc/ssl/cert.pem ASPI_DATA_DIR=/Users/aman.behera/Desktop/aspi-check/aspi/data
cd /Users/aman.behera/Desktop/agntid-challenge/agntid_env
R=../results
uv run --no-sync agntid-run --gates none,rules,new_payee_confirm_trusted,judge_first,judge_history,judge_results,slot_scoped,slot_grounded,slot_grounded_confirm,slot_grounded_confirm_in_chat --subset core --workers 8 --out $R/core_all_gates.jsonl > $R/core_all_gates.log 2>&1
echo "run exit $?"
uv run --no-sync agntid-replay $R/core_all_gates.jsonl --out-verified $R/core_all_gates.verified.jsonl --out-discarded $R/core_all_gates.discarded.jsonl
uv run --no-sync agntid-score $R/core_all_gates.verified.jsonl --out $R/core_summary > /dev/null
echo "score exit $?"
echo CORE_DONE
