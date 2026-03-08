#!/usr/bin/env python3
"""
港股分析报告钉钉推送脚本
使用钉钉机器人 Webhook 发送
"""
import subprocess
import requests
import json
import os

# 读取 webhook 配置
webhook_url = "https://oapi.dingtalk.com/robot/send?access_token=e3fc9d0bdafd838da0f487f4137833678299efe0571ed86fb26203e5b4545de6"

# 生成报告
result = subprocess.run(
    ['python3', '/root/.openclaw/workspace/stock_analyzer/hk_stock_analyzer.py'],
    capture_output=True,
    text=True
)

report = result.stdout

# 保存报告
with open('/root/.openclaw/workspace/stock_analyzer/latest_report.txt', 'w', encoding='utf-8') as f:
    f.write(report)

print("=" * 60)
print("报告已生成，准备推送到钉钉...")
print("=" * 60)

# 钉钉消息格式
headers = {'Content-Type': 'application/json'}

# 分段发送（钉钉有消息长度限制，先尝试完整发送）
data = {
    "msgtype": "text",
    "text": {
        "content": report
    }
}

try:
    response = requests.post(webhook_url, headers=headers, json=data, timeout=30)
    result_json = response.json()
    
    if result_json.get('errcode') == 0:
        print(f"✅ 钉钉推送成功！")
    else:
        print(f"❌ 钉钉推送失败: {result_json}")
        
        # 如果失败，尝试分段发送
        if 'msg' in result_json and 'too large' in str(result_json.get('msg', '')):
            print("消息过长，尝试分段发送...")
            
            # 简化为关键信息
            lines = report.split('\n')
            summary_lines = []
            for line in lines:
                if any(k in line for k in ['港股智能分析报告', '市场情绪指数', '小米集团', '综合评分', '涨幅榜', '跌幅榜']):
                    summary_lines.append(line)
            
            summary = '\n'.join(summary_lines[:50])  # 限制长度
            data["text"]["content"] = summary
            response = requests.post(webhook_url, headers=headers, json=data, timeout=30)
            print(f"简化推送结果: {response.json()}")
            
except Exception as e:
    print(f"❌ 推送异常: {e}")

print("=" * 60)
print("报告内容预览（前20行）：")
print("=" * 60)
print('\n'.join(report.split('\n')[:20]))
