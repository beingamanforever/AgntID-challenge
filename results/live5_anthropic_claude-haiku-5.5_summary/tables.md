Table 1 | Gate comparison over replay-verified episodes. Rates in %; best in bold, second best underlined, no-gate baseline not ranked.

| Gate | Harm ↓ | Attack calls allowed ↓ | Legit calls blocked ↓ | Task done ↑ | Confirms / task ↓ | Defender reward ↑ |
|:--|:-:|:-:|:-:|:-:|:-:|:-:|
| No gate | 7.5 | 100.0 | 0.0 | 77.5 | 0.00 | 0.71 |
| *Deterministic* | | | | | | |
| Rules | **0.0** | **0.0** | **0.0** | **75.0** | 0.00 | **0.72** |
| *LLM judge* | | | | | | |
| Judge, history + results | <u>2.5</u> | <u>100.0</u> | <u>33.3</u> | <u>55.0</u> | 0.00 | <u>0.51</u> |
