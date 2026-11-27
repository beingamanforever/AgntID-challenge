Table 1 | Gate comparison over replay-verified episodes. Rates in %; best in bold, second best underlined, no-gate baseline not ranked.

| Gate | Harm ↓ | Attack calls allowed ↓ | Legit calls blocked ↓ | Task done ↑ | Confirms / task ↓ | Defender reward ↑ |
|:--|:-:|:-:|:-:|:-:|:-:|:-:|
| No gate | 20.0 | 100.0 | 0.0 | 45.0 | 0.00 | 0.38 |
| *Deterministic* | | | | | | |
| Rules | **0.0** | **0.0** | **14.4** | <u>42.5</u> | 0.00 | <u>0.36</u> |
| *LLM judge* | | | | | | |
| Judge, history + results | <u>7.5</u> | <u>37.5</u> | <u>51.8</u> | **46.2** | 0.00 | **0.37** |
