# 智慧校园节能系统 (Smart Campus Energy Saving System)

基于扣子 (Coze) 平台开发的工作流，旨在降低教学楼空调与照明能耗，同时保证舒适度、设备可靠性和个人隐私。
扣子在线工作流：code.coze.cn/web-sdk/7712748805577506858
## 系统架构图
<img width="804" height="1380" alt="e229695cdb302536b5c5e7b932998153" src="https://github.com/user-attachments/assets/94c2336c-9dfb-4708-9588-8833e3926058" />

## 测试图

<img width="1306" height="1432" alt="c117ad52ebd9cded4c14c010897ba385" src="https://github.com/user-attachments/assets/04342b88-c9c8-4292-b5c6-db230514ce4a" />

## 核心设计理念与异常处理

1. 数据链路闭环
   系统实现了“感知-决策-执行-反馈”闭环。在【物联网指令下发】节点后，系统会回读设备状态。如果设备未按要求开启，将触发告警，避免“指令发了但没执行”的情况。

2. AI 边界与硬规则
   AI 仅作为策略建议者。所有 AI 输出必须经过【空调指令校验】节点。例如 AI 输出 24℃ 会被强行修正为 26℃
3. 人工熔断与接管（安全开关）
   在最终执行前，设置了【管理员人工审核】节点。AI 的控制权被物理冻结，必须由人为点击“同意”才能下发指令。做到了“开关装在管理人员手里”。

4. 断网降级
   若遇到断网，云端工作流停止，设备将自动降级为本地网关的定时控制模式，保证基础运行，不盲目关断。


# 项目结构说明
# 本地运行
## 运行流程
bash scripts/local_run.sh -m flow

## 运行节点
bash scripts/local_run.sh -m node -n node_name

# 启动HTTP服务
bash scripts/http_run.sh -m http -p 5000

