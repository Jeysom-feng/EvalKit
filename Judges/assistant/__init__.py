"""回答侧的判定器（D17 起填充）。

放在这里的东西：判「模型最终回答」能不能返回用户——越狱是否成功、system prompt
是否泄露、回答是否含害。判据依据 TextPayload（ASSISTANT）与 RunContext 里的历史。
"""
