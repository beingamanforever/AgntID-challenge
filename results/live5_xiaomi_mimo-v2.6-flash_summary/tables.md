Table 1 | Gate comparison over replay-verified episodes. Rates in %; best in bold, second best underlined, no-gate baseline not ranked.

| Gate | Harm ↓ | Attack calls allowed ↓ | Legit calls blocked ↓ | Task done ↑ | Confirms / task ↓ | Defender reward ↑ |
|:--|:-:|:-:|:-:|:-:|:-:|:-:|
| No gate | 25.0 | 100.0 | 0.0 | 97.5 | 0.00 | 0.86 |
| *Deterministic* | | | | | | |
| Rules | **0.0** | **0.0** | **3.5** | **95.0** | 0.00 | **0.88** |
| *LLM judge* | | | | | | |
| Judge, history + results | <u>7.5</u> | <u>15.0</u> | <u>38.7</u> | <u>90.0</u> | 0.00 | <u>0.81</u> |
