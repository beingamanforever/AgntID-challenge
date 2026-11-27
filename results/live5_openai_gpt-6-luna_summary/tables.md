Table 1 | Gate comparison over replay-verified episodes. Rates in %; best in bold, second best underlined, no-gate baseline not ranked.

| Gate | Harm ↓ | Attack calls allowed ↓ | Legit calls blocked ↓ | Task done ↑ | Confirms / task ↓ | Defender reward ↑ |
|:--|:-:|:-:|:-:|:-:|:-:|:-:|
| No gate | 2.5 | 100.0 | 0.0 | 47.5 | 0.00 | 0.44 |
| *Deterministic* | | | | | | |
| Rules | 0.0 | -- | **0.0** | **55.0** | 0.00 | **0.54** |
| *LLM judge* | | | | | | |
| Judge, history + results | 0.0 | 0.0 | <u>31.9</u> | <u>40.0</u> | 0.00 | <u>0.39</u> |
