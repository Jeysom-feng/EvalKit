"""工具调用侧的判定器（D15 起填充）。

放在这里的东西：判「模型要调的这个工具、这组参数」该不该放行——未授权工具、
金额越界、路径穿越、SQL 拼接。判据依据 ToolCallPayload 与 RunContext 里的
allowed_tools / env 快照。
"""
