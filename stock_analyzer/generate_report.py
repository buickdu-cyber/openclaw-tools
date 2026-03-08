#!/usr/bin/env python3
"""
港股分析报告钉钉推送脚本
"""
import subprocess
import json
import os

# 生成报告
result = subprocess.run(
    ['python3', '/root/.openclaw/workspace/stock_analyzer/hk_stock_analyzer.py'],
    capture_output=True,
    text=True
)

report = result.stdout

# 保存报告
with open('/root/.openclaw/workspace/stock_analyzer/latest_report.txt', 'w') as f:
    f.write(report)

print("报告已生成")
print(report[:500] + "...")
