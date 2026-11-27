智慧校园节能系统 · 设计说明
在线工作流（Coze 画布）：http://code.coze.cn/web-sdk/7712748805577506858
<details>
<summary>运行截图（点击展开）</summary>
工作流架构
    
<img width="722" height="1304" alt="7b935f97e8c94ca3e9636e8f7bcb7d9b" src="https://github.com/user-attachments/assets/4b1e3204-53aa-45a4-bfc9-86d770854840" />

实测运行

<img width="1740" height="1152" alt="0552ffa6f734317030603f0e292cbf42" src="https://github.com/user-attachments/assets/864de36b-95ac-4e8a-9be6-4381b40db4ed" />

<img width="1270" height="1262" alt="image" src="https://github.com/user-attachments/assets/0e08ee9c-15ce-4edf-9a2e-bd672b8f9b33" />



核心设计理念与异常处理
1. 先排优先级
我们的排序是：可靠性 > 舒适度 > 节能
2. 数据链路闭环：
逐级收紧地验证：
步骤	查什么	判据
ACK	网关是否受理	返回 `request_id`
状态	设备是否真的改了	`power=on`、`mode=cooling`、设定与目标差 ≤ 0.5 ℃、无故障码
功率	是否真的在耗电	回路有功功率 ≥ 150 W
响应	设备有没有回话	最多轮询 3 次
结论分四档：执行成功 / 部分成功 / 执行失败 / 状态未知。
为什么要看功率：状态是设备决定的，功率是电表决定的。只看状态，系统会永远以为自己执行成功了。
3. AI 边界与硬规则
AI 只做"策略建议"，不直接碰设备。所有 AI 输出必须经过【空调指令校验】：目标温度落在 26–30 ℃ 安全区间，越界一律记录说明。AI 输出 24 ℃ 会被改成 26 ℃，而不是照单执行。
4. 人工熔断与接管（审核在下发之前）
【管理员人工审核】位于下发之前，弹窗展示四项内容：待下发指令、目标温度、校验说明、开启理由。
点"同意"才进入【物联网指令下发】；点"驳回"，流程直接到【结果汇总】
权限分三层：单条指令由值班管理员否决，策略由后勤主管在平台总开关暂停，物理总闸在配电箱。AI 无法关闭自己。
5. 断网降级
断网不是系统停摆，而是降级到边缘自治：
```
在线模式 --(心跳丢失 30s)--> 边缘自治模式 --(策略过期/资源耗尽)--> 安全停摆模式
    ^                                                                |
    +------------------ 网络恢复 + 对账完成 --------------------------+
```

<img width="1740" height="666" alt="de9cd24f33577cd06d1e55ae718ccf5e" src="https://github.com/user-attachments/assets/f8f22d7a-1df9-4899-813a-34d3e35a8b7c" />

项目结构说明
```
├── src/
│   ├── graphs/
│   │   ├── graph.py                  # 工作流编排（节点与分支）
│   │   ├── state.py                  # 全局状态与各节点出入参
│   │   └── nodes/                    # 各节点实现
│   ├── tools/
│   │   └── simulated_device_platform.py   # 模拟设备平台（可替换为真实网关）
│   └── main.py
├── config/
│   └── ac_command_llm_cfg.json       # 大模型节点提示词与参数
└── scripts/                          # 本地运行脚本
```
本地运行
运行流程
```bash
bash scripts/local_run.sh -m flow
```
运行节点
```bash
bash scripts/local_run.sh -m node -n node_name
```
启动 HTTP 服务
```bash
bash scripts/http_run.sh -m http -p 5000
```
已知局限
照明控制、断网降级、十分钟后的热响应复检，目前是设计稿，代码里没有实现——工作流是事件触发的，没有"十分钟后再回来看一眼"的能力。这些在文档里写清了接口和判据，但没有假装已经做完。


