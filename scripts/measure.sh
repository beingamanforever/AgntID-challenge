# Prompt length with one app's tools versus two, and the completion lengths the memory test saw.
D=${GATEBENCH_DIR:?set GATEBENCH_DIR to the GPU working directory}
source $D/env.sh
cd $D/agntid-challenge/agntid_env
CUDA_VISIBLE_DEVICES= .venv/bin/python - <<'PY' 2>&1 | grep -v Warn | tail -6
from transformers import AutoTokenizer
from agntid_env.train_grpo import install_tools, rows
from agntid_env.sft_warmstart import tool_schemas
tok = AutoTokenizer.from_pretrained("Qwen/Qwen3-1.7B")
for suites in (("banking",), ("banking", "slack")):
    install_tools(suites)
    tools = tool_schemas()
    for split_row in (rows("dev", 1, 0)[0],):
        ids = tok.apply_chat_template(split_row["prompt"], tools=tools, add_generation_prompt=True, enable_thinking=False)
        print(suites, "tools", len(tools), "prompt tokens", len(ids if isinstance(ids, list) else ids["input_ids"]))
PY
tr '\r' '\n' < $D/memtest.log | grep -oE "eval_completions/(mean|max)_length.: .[0-9.]+" | head -2
