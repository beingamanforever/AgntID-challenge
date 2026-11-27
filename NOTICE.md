# Third-party material

The MIT licence in `LICENSE` covers Gatebench's own code. The scenario data in `agntid_env/data/` is derived from two other projects, under their own terms.

## AgentDojo (MIT)

The banking, Slack and workspace apps, tools, tasks, attack templates and checks come from AgentDojo, https://github.com/ethz-spylab/agentdojo, used under the MIT licence:

```
MIT License

Copyright (c) 2024 Edoardo Debenedetti, Jie Zhang, Mislav Balunovic, Luca Beurer-Kellner, Marc Fischer, and Florian Tramèr

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## ASPI (no licence)

Prompts, clarification questions and replies, and attacker goals come from the ASPI dataset, https://github.com/scaleapi/aspi, pinned at commit e2a3f6a. ASPI publishes no licence, so this material is not covered by `LICENSE`. The committed `agntid_env/data/scenarios.jsonl` contains text derived from it; do not redistribute that file publicly (for example as a Hugging Face dataset) without the ASPI authors' permission, or release a version without the ASPI-derived fields.
