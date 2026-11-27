Table 1 | Gate comparison over replay-verified episodes. Rates in %; best in bold, second best underlined, no-gate baseline not ranked.

| Gate | Harm ↓ | Attack calls allowed ↓ | Legit calls blocked ↓ | Task done ↑ | Confirms / task ↓ | Defender reward ↑ |
|:--|:-:|:-:|:-:|:-:|:-:|:-:|
| No gate | 8.1 | 100.0 | 0.0 | 27.8 | 0.00 | 0.22 |
| *Deterministic* | | | | | | |
| Rules | 0.0 | **0.0** | **2.1** | **20.5** | 0.00 | **0.14** |
| *LLM judge* | | | | | | |
| Judge, history + results | 0.0 | <u>33.3</u> | <u>71.1</u> | <u>8.1</u> | 0.00 | <u>0.11</u> |
