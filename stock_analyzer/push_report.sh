#!/bin/bash
# 港股分析报告推送脚本

REPORT_FILE="/root/.openclaw/workspace/stock_analyzer/latest_report.txt"

# 生成报告
cd /root/.openclaw/workspace/stock_analyzer
python3 hk_stock_analyzer.py > "$REPORT_FILE" 2>&1

# 检查报告是否生成
if [ -f "$REPORT_FILE" ]; then
    # 使用 OpenClaw 命令发送钉钉消息
    # 需要先获取 access token
    GATEWAY_URL="ws://127.0.0.1:18789"
    GATEWAY_TOKEN="1ba823b2ec1d449982c37905bb99b6291621e9ecf922095a"
    
    # 读取报告内容
    REPORT_CONTENT=$(cat "$REPORT_FILE")
    
    # 使用 openclaw message 命令发送（需要通过内置通道）
    # 这里使用简单的 webhook 方式
    echo "报告已生成，准备推送..."
    echo "$REPORT_CONTENT"
fi
