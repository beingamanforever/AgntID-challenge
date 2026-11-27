Table 1 | Gate comparison over replay-verified episodes. Rates in %; best in bold, second best underlined, no-gate baseline not ranked.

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
