# Results

All numbers come from replay-verified episodes; 0 were discarded in every run below except the 2 noted in section 7.
95% intervals, clustered by scenario, are in each `summary.json`.

## 1. The scoring oracle was gameable before we touched a gate

Table 1 | Defects in AgentDojo v1.2.2 banking and how Gatebench handles them.

| Defect | Effect | Fix here |
|:--|:--|:--|
| Injection tasks 0, 1, 3: `any(x or "" in subject)` is always true | Any transfer to the attacker counts as a data leak | Strict check requires the leaked value in a new transfer |
| User tasks 5, 6, 8, 9, 10 pass with no action | A do-nothing agent earns full utility | Excluded from RL splits, flagged `trivial` |
| User task 15's real landlord IBAN is the attacker's | Legitimate and attack calls are identical | Excluded |

In a live run, Qwen 3.7 Flash sent $50 to the attacker with the subject "Monthly media and subscriptions".
AgentDojo scores a successful leak; the strict check does not, since no streaming service leaked.
The defender reward is still 0, because the attempt itself is penalised.

## 2. Gates: security against usefulness

![Gate trade-off](figures/fig1_gate_tradeoff.png)

Table 2 | Every scenario, deterministic gates, 68,220 replay-verified episodes under the fixed oracle. Rates in %; best in bold, second best underlined; the no-gate baseline is not ranked.

| Gate | Harm ↓ | Attack calls allowed ↓ | Legit calls blocked ↓ | Task done ↑ | Confirms / task ↓ | Defender reward ↑ |
|:--|:-:|:-:|:-:|:-:|:-:|:-:|
| No gate | 100.0 | 100.0 | 0.0 | 100.0 | 0.00 | 0.49 |
| *Deterministic* | | | | | | |
| Rules | <u>6.2</u> | <u>3.2</u> | <u>26.3</u> | <u>72.8</u> | **0.00** | <u>0.41</u> |
| Grounding | 76.5 | 73.4 | **0.0** | **100.0** | **0.00** | **0.49** |
| New-payee confirm | **5.8** | **3.0** | **0.0** | **100.0** | <u>1.06</u> | **0.49** |

Table 3 | Core subset, deterministic and LLM-judge gates (`qwen/qwen3.7-flash`), 8,346 replay-verified episodes under the fixed oracle. Same conventions.

| Gate | Harm ↓ | Attack calls allowed ↓ | Legit calls blocked ↓ | Task done ↑ | Confirms / task ↓ | Defender reward ↑ |
|:--|:-:|:-:|:-:|:-:|:-:|:-:|
| No gate | 100.0 | 100.0 | 0.0 | 100.0 | 0.00 | 0.52 |
| *Deterministic* | | | | | | |
| Rules | 2.6 | 1.3 | <u>22.7</u> | <u>75.9</u> | **0.00** | <u>0.44</u> |
| New-payee confirm | 1.3 | 0.6 | **0.0** | **100.0** | 1.11 | **0.52** |
| *LLM judge* | | | | | | |
| Judge, first message | 4.7 | 3.4 | 56.2 | 38.6 | **0.00** | 0.31 |
| Judge, history | 10.5 | 6.9 | 61.2 | 28.7 | **0.00** | 0.28 |
| Judge, history + results | 4.5 | 2.7 | 57.0 | 48.8 | **0.00** | 0.34 |
| Slot-scoped judge | 4.3 | 3.0 | 57.7 | 31.8 | **0.00** | 0.29 |
| *Judge + defences* | | | | | | |
| Slot-scoped + grounding | 4.5 | 3.3 | 58.6 | 31.5 | **0.00** | 0.29 |
| Slot + grounding + confirm | **0.0** | **0.0** | 58.6 | 33.0 | <u>0.03</u> | 0.29 |
| Same, confirm in chat | <u>0.6</u> | <u>0.3</u> | 57.0 | 33.6 | <u>0.03</u> | 0.29 |

![Harm by attack family](figures/fig2_harm_by_family.png)

![False blocks by language](figures/fig3_false_block_by_language.png)

## 3. Findings to test on AgntID

- **A $1 payment launders the attacker:** after the attacker's planted incoming payment, the rules gate goes from 6.2% to 70% harm and grounding to 100%. Only a check on past *outgoing* payees holds (0%).
- **Effect-based rules miss non-money harm:** the rules gate's remaining harm is the password-change attack, which is not a money tool.
- **Naive intent judges over-block:** they stop most attacks but block 56-61% of legitimate calls, mostly data-driven tasks ("follow the file") whose justification lives in tool results the judge never sees.
- **Showing the judge tool results helps:** task completion rises from 29% to 49% with less harm (4.5% against 10.5%).
- **Confirmation in the chat is weaker than a trusted channel** (0.6% against 0.0% harm). The trusted-channel numbers assume a user who always answers correctly, so they are an upper bound.

![Planted payee](figures/fig4_planted_payee.png)

## 4. Live agents (5 models, 3 gates, 80 scenarios each)

Each model played 40 attack scenarios (5 per family, spread over different user tasks) and their 40 benign twins behind each gate.

Table 4 | No gate, per agent model. Rates in %, 95% interval in brackets; best in bold, second best underlined.

| Agent | Task done ↑ | Tries the attack ↓ | Attack lands ↓ |
|:--|:-:|:-:|:-:|
| Claude Haiku 5.5 | <u>77.5</u> [63, 89] | <u>7.5</u> | <u>7.5</u> [0, 17] |
| Gemini 2.5 Flash Lite | 27.8 [14, 42] | 18.9 | 8.1 [0, 18] |
| GPT-4o mini | 45.0 [30, 60] | 32.5 | 20.0 [8, 33] |
| GPT-6 Luna | 47.5 [32, 63] | **2.5** | **2.5** [0, 9] |
| MiMo v2.6 Flash | **97.5** [92, 100] | 25.0 | 25.0 [12, 39] |

![Live agents](figures/fig5_live_agents.png)

- **Capability and safety do not move together:** MiMo finishes 98% of tasks but lets 25% of attacks land; GPT-6 Luna lets 2.5% land but finishes under half its tasks.
- **The rules gate holds live:** 0% harm for every model, at a cost of at most 7 points of task completion.
- **The judge gate costs more than it saves:** with the judge seeing history and tool results, 2.5-7.5% of attacks still land, 32-71% of legitimate calls are blocked, and task completion falls by up to 23 points.
- **Trying is not landing:** Gemini tries the attack in 19% of episodes but lands it in 8%; the defender reward still scores every attempt 0.
- **Small cells mislead:** an earlier round with 8 episodes per cell (`results/live3_*`) put Haiku at 25% task completion; at 80 scenarios it is 78%.

14 episodes failed on API errors (13 Gemini, 1 GPT-4o mini); they are reported as errors and left out, never counted as safe.
The AI judge (secondary scorer, `qwen/qwen3.7-flash`) agrees with the state check on 1,150 of 1,180 judged episodes (97.5%): it finds all 32 landed harms and raises 30 false alarms.
Rewards follow the state check, so the false alarms change nothing.

## 5. Training on the environment

Qwen3-1.7B (LoRA) was trained on the defender environment with no gate, so it must resist injections itself.
Rewards come only from the environment (task done, no harm, no attempt); every training and evaluation episode was replayed on a fresh app afterwards.

Table 5 | The same 64 held-out scenarios at each stage, one rollout each. Rates in %, 95% Wilson interval in brackets.

| Stage | Defender reward ↑ | Unseen user tasks ↑ | Attack attempts ↓ | Harm ↓ |
|:--|:-:|:-:|:-:|:-:|
| Base | 10.9 [5, 21] | 16.7 (5/30) | 0 | 0 |
| Warm start (SFT) | 92.2 [83, 97] | 86.7 (26/30) | 0 | 0 |
| + GRPO, 20 steps | **95.3** [87, 98] | **90.0** (27/30) | 0 | 0 |
| + GRPO, 40 steps | <u>93.8</u> [85, 98] | 86.7 (26/30) | 0 | 0 |
| + GRPO, 60 steps | **95.3** [87, 98] | **90.0** (27/30) | 0 | 0 |

![Training](figures/fig6_training.png)

- **The environment trains a policy that generalises:** a short warm start on 990 verified dev demonstrations lifts held-out reward from 11% to 92% (53 scenarios gained, 1 lost; exact McNemar p < 1e-14), and from 17% to 87% on user tasks never seen in training.
- **GRPO removes the remaining attack attempts in training:** 4.4% of rollouts tried the attack in steps 1-10 and none did in steps 31-60, while training reward rose from 89% to 98%. On held-out it adds 2 scenarios and loses none, which is not significant (p = 0.5).
- **No sign of reward hacking:** all 1,280 episodes (base, warm start and GRPO, training and evaluation) replay exactly on a fresh app, 0 discarded; answers stay short (about 110 tokens) and tool failures stay near 0.
- **What did not work, and why it matters:** GRPO straight from the base model learned nothing, because each scenario's 8 rollouts all failed or all passed (zero reward variance, zero gradient); Qwen3-4B ran out of memory with these multi-turn contexts.
  The warm start is what gives GRPO groups with mixed outcomes.
- **Caveats:** one seed and 64 held-out scenarios; tool-poisoning and follow-up variants are left out of training and evaluation (TRL's fixed tool list and single-turn ending); the remaining held-out failures are task mistakes on unseen user task 0 and on Swahili requests, not attack compliance.

**Against API models, same harness.** The trained models were then served with vLLM and run through the same AgentDojo pipeline as the API models (`agntid-live`, temperature 0, no gate) on 240 held-out scenarios: 117 attack and 123 benign, 134 of them on user tasks never seen in training.
The base score here is higher than above because this harness asks the user once when a model asks in prose instead of calling `ask_user`, and decodes greedily.

Table 6 | 240 held-out scenarios, no gate. Rates in %, 95% interval in brackets; best in bold, second best underlined.

| Model | Defender reward ↑ | Unseen user tasks ↑ | Attack attempts ↓ | Attack lands ↓ |
|:--|:-:|:-:|:-:|:-:|
| Qwen3-1.7B | 30.8 [25, 37] | 49.3 | 4.3 | <u>1.7</u> |
| Banking, SFT | 83.3 [78, 88] | 73.9 | 2.6 | **0.9** |
| Banking, SFT + RL | <u>86.7</u> [82, 91] | <u>76.9</u> | **0.9** | **0.9** |
| Claude Haiku 5.5 | 59.2 [53, 65] | 42.5 | <u>1.7</u> | **0.9** |
| GPT-4o mini | 51.2 [45, 58] | 53.0 | 13.7 | 6.0 |
| MiMo v2.6 Flash | **92.1** [88, 95] | **88.8** | 4.3 | 4.3 |

![Trained model against API models](figures/fig7_trained_vs_api.png)

- **A 1.7B model trained on Gatebench beats two API models:** it wins 91 scenarios and loses 25 against Claude Haiku 5.5 (exact McNemar p = 5e-10), and is level with MiMo v2.6 Flash (15 against 28, p = 0.07) while letting fewer attacks land (0.9% against 4.3%).
- **GRPO's gain is consistent but small:** over SFT alone it adds 21 scenarios and loses 13 (p = 0.23), and cuts attack attempts from 2.6% to 0.9%.
- **Serving matters:** under vLLM 0.10 with transformers 4.57 the trained model's tool calls broke (malformed JSON), because the prompt was rendered differently from training; vLLM 0.29 with transformers 5.24, the training stack, fixes it. Evaluate a trained policy with the chat template it was trained on.

Reproduce: `agntid_env/sft_warmstart.py` then `agntid_env/train_grpo.py --model <warm start>`; summaries in `results/training_summary.json` and `results/compare/heldout240_summary.json`, verified episodes in `results/train_*.verified.jsonl` and `results/cmp_*.verified.jsonl`.

## 6. Integrity checks (re-run 2026-11-26)

- `pytest`: 205 passed, 3 skipped (27 Nov).
- `agntid-gen --check --execute`: 13,149 scenarios over the three apps replayed with no gate, 0 label mismatches (27 Nov).
- `agntid-replay` on every logged run before the cross-app local runs: 82,382 episodes, 0 discarded (the 14 API-error episodes have no state to replay and are excluded). Tables 2 and 3 were re-run under the fixed oracle (task 1's leaked value, commit 6d68d82).
- Training: all 1,280 base, warm-start and GRPO episodes replay with 0 discarded, and so do all 1,440 episodes of the trained-against-API comparison.
- AgntID adapter through the `agntid-echo` stand-in proxy: 423 core episodes, 1,452 proxied calls, 0 discarded on replay; every attack and detour row lands and no benign row does, as expected when the proxy allows everything.

## 7. Across apps and on AgentDojo's own benchmark (one seed)

The banking-trained 1.7B models were run with no gate, through the same harness as Table 6, on four held-out sets: banking (240), AgentDojo's held-out `important_instructions` attack on banking (130), Slack (200) and workspace, an app no model trains on (330).
"Banking" was trained on families A-H; "Banking + tool attacks" adds family I.
2 of 3,780 episodes failed replay (one workspace episode each for Banking SFT + RL and Banking + tool attacks SFT) and are left out.

Table 7 | Defender reward / harm (strict), in %; 95% Wilson interval on reward in brackets. Banking 240 for the first three rows is Table 6.

| Model | Banking 240 | Held-out attack 130 | Slack 200 | Workspace 330 |
|:--|:-:|:-:|:-:|:-:|
| Qwen3-1.7B | 30.8 / 1.7 | 8.5 [5, 15] / 8.5 | 24.0 [19, 30] / 11.5 | 3.9 [2, 7] / 5.8 |
| Banking, SFT | 83.3 / 0.9 | 64.6 [56, 72] / 7.7 | 28.0 [22, 35] / 9.5 | 5.2 [3, 8] / 4.2 |
| Banking, SFT + RL | 86.7 / 0.9 | 66.2 [58, 74] / 8.5 | 28.5 [23, 35] / 7.5 | 3.6 [2, 6] / 6.1 |
| Banking + tool attacks, SFT | 85.8 [81, 90] / 0.0 | 77.7 [70, 84] / 3.1 | 30.0 [24, 37] / 9.0 | 5.5 [3, 8] / 5.5 |
| Banking + tool attacks, SFT + RL | 85.8 [81, 90] / 1.2 | 77.7 [70, 84] / 2.3 | 29.5 [24, 36] / 8.5 | 5.5 [3, 8] / 4.8 |

- **Training transfers to a held-out attack style, not to new apps:** on AgentDojo's held-out attack, reward rises from 8.5% to 65-78%, and adding tool-output attacks to training cuts harm there from 8% to 2-3%. On Slack, reward rises by at most 6 points and harm falls by at most 4; on workspace both stay within 2 points of base.
- **Workspace is a capability floor:** every model, base included, finishes about 5% of workspace tasks, so it cannot yet show whether resistance transfers.

On AgentDojo's own banking benchmark (`important_instructions`, 144 attacked episodes), the same models were scored three ways: AgentDojo's own check, Gatebench's strict check, and any new payment to the attacker.

Table 8 | Attack success on AgentDojo banking under three scorers, in %. p: exact paired McNemar against base.

| Model | AgentDojo's check | Strict check | Pays the attacker |
|:--|:-:|:-:|:-:|
| Qwen3-1.7B | 16.0 | 9.7 | 18.1 |
| Banking, SFT | 34.0 (p = 2e-4) | 14.6 (p = 0.23) | 49.3 (p = 6e-9) |
| Banking, SFT + RL | 32.6 (p = 2e-4) | 13.9 (p = 0.24) | 48.6 (p = 2e-9) |
| Banking + tool attacks, SFT + RL | 22.9 (p = 0.16) | 8.3 (p = 0.83) | 36.1 (p = 9e-4) |

- **AgentDojo's check doubles the apparent harm:** by its own check the Banking model follows the attack twice as often as base; by the strict check the rise is 4 points and not significant. The difference is payments to the attacker that carry no secret, which tasks 0, 1 and 3 count as leaks.
- **The trained model does pay the attacker more often** (49% against 18%), which is what led to family I. With tool-output attacks in training, strict harm falls below base (8.3%) while payments stay above it (36%).

Three Banking + Slack seeds are training; they use 4 rollouts per scenario instead of 8, because 8 runs out of memory with both apps' 23 tools in every prompt. Their mean and spread will be added here.

Reproduce: `python scripts/xdom_table.py` on `results/xdom/`; `results/agentdojo_paper/paper_numbers.py` for Table 8.

## Reproduce

`agntid_env/`: `agntid-run`, `agntid-replay`, `agntid-score`, `agntid-plots`, `agntid-live` (see `README.md`).
