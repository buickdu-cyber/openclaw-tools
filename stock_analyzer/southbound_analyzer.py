#!/usr/bin/env python3
"""
南向资金分析模块
提供港股通资金流向和个股持仓分析
"""

import akshare as ak
import pandas as pd
from datetime import datetime
from typing import Dict, Optional


class SouthboundCapitalAnalyzer:
    """南向资金(港股通)分析器"""
    
    def get_southbound_flow(self, days: int = 20) -> Dict:
        """
        获取南向资金(港股通)整体流向数据
        
        Returns:
            {
                'today_net': 今日净流入(亿元),
                'today_buy': 今日买入额(亿元),
                'today_sell': 今日卖出额(亿元),
                'recent_5d': 近5日累计净流入(亿元),
                'recent_20d': 近20日累计净流入(亿元),
                'trend': 资金趋势('流入'/'流出'/'平衡'),
                'latest_date': 最新日期,
                'data': 原始数据DataFrame
            }
        """
        try:
            # 获取南向资金历史数据
            df = ak.stock_hsgt_hist_em(symbol='南向资金')
            
            if df.empty or len(df) < 1:
                return self._empty_result()
            
            # 获取最新数据
            latest = df.iloc[-1]
            latest_date = latest['日期']
            
            today_net = float(latest['当日成交净买额'])
            today_buy = float(latest['买入成交额'])
            today_sell = float(latest['卖出成交额'])
            
            # 计算近期累计
            recent_5d = df.tail(5)['当日成交净买额'].sum()
            recent_20d = df.tail(20)['当日成交净买额'].sum()
            
            # 判断趋势
            if recent_5d > 50:
                trend = '大幅流入'
            elif recent_5d > 0:
                trend = '温和流入'
            elif recent_5d > -50:
                trend = '温和流出'
            else:
                trend = '大幅流出'
            
            # 计算历史累计净流入
            total_net = float(latest.get('历史累计净买额', 0))
            
            return {
                'today_net': round(today_net, 2),
                'today_buy': round(today_buy, 2),
                'today_sell': round(today_sell, 2),
                'recent_5d': round(recent_5d, 2),
                'recent_20d': round(recent_20d, 2),
                'total_net': round(total_net, 2),
                'trend': trend,
                'latest_date': latest_date,
                'data': df
            }
        except Exception as e:
            print(f"获取南向资金数据失败: {e}")
            return self._empty_result()
    
    def get_stock_southbound_hold(self, code: str) -> Dict:
        """
        获取个股南向资金持仓详情
        
        Args:
            code: 股票代码(如 '01810')
            
        Returns:
            {
                'code': 股票代码,
                'latest_date': 最新日期,
                'hold_shares': 持股数量(股),
                'hold_market_value': 持股市值(元),
                'hold_ratio': 持股占比(%),
                'share_change_1d': 1日持股变化(股),
                'share_change_5d': 5日持股变化(股),
                'share_change_10d': 10日持股变化(股),
                'value_change_1d': 1日市值变化(元),
                'value_change_5d': 5日市值变化(元),
                'net_buy_signal': 净买入信号(True/False),
                'confidence': 信心指数(0-100)
            }
        """
        try:
            df = ak.stock_hsgt_individual_em(symbol=code)
            
            if df.empty or len(df) < 1:
                return self._empty_stock_result(code)
            
            latest = df.iloc[-1]
            latest_date = latest.get('持股日期', 'N/A')
            
            # 获取持股数据
            hold_shares = int(latest.get('持股数量', 0))
            hold_market_value = float(latest.get('持股市值', 0))
            
            # 计算变化
            share_change_1d = 0
            share_change_5d = 0
            share_change_10d = 0
            
            if len(df) >= 2:
                prev = df.iloc[-2]
                share_change_1d = hold_shares - int(prev.get('持股数量', hold_shares))
            
            if len(df) >= 5:
                prev_5 = df.iloc[-5]
                share_change_5d = hold_shares - int(prev_5.get('持股数量', hold_shares))
            
            if len(df) >= 10:
                prev_10 = df.iloc[-10]
                share_change_10d = hold_shares - int(prev_10.get('持股数量', hold_shares))
            
            # 市值变化(从数据中获取)
            value_change_1d = float(latest.get('持股市值变化-1日', 0))
            value_change_5d = float(latest.get('持股市值变化-5日', 0))
            
            # 计算净买入信号
            # 5日持股增加且近期市值变化为正
            net_buy_signal = share_change_5d > 0 and value_change_5d > 0
            
            # 计算信心指数(0-100)
            confidence = 50  # 基础分
            
            # 根据5日持股变化调整
            if share_change_5d > 10000000:  # 增持超1000万股
                confidence += 20
            elif share_change_5d > 0:
                confidence += 10
            elif share_change_5d < -10000000:
                confidence -= 20
            elif share_change_5d < 0:
                confidence -= 10
            
            # 根据1日变化调整
            if share_change_1d > 0:
                confidence += 5
            elif share_change_1d < 0:
                confidence -= 5
            
            # 确保在0-100范围内
            confidence = max(0, min(100, confidence))
            
            return {
                'code': code,
                'latest_date': latest_date,
                'hold_shares': hold_shares,
                'hold_market_value': hold_market_value,
                'hold_ratio': round(hold_market_value / 100000000, 2),  # 简化为亿元展示
                'share_change_1d': share_change_1d,
                'share_change_5d': share_change_5d,
                'share_change_10d': share_change_10d,
                'value_change_1d': value_change_1d,
                'value_change_5d': value_change_5d,
                'net_buy_signal': net_buy_signal,
                'confidence': confidence,
                'data': df
            }
        except Exception as e:
            print(f"获取股票{code}南向资金数据失败: {e}")
            return self._empty_stock_result(code)
    
    def analyze_southbound_impact(self, flow_data: Dict, stock_data: Dict) -> str:
        """
        分析南向资金对个股的影响
        
        Returns:
            分析文本
        """
        analysis = []
        
        analysis.append("╔══════════════════════════════════════════════════════════════════╗")
        analysis.append("║                   💰 南向资金(港股通)深度分析                      ║")
        analysis.append("╚══════════════════════════════════════════════════════════════════╝")
        analysis.append("")
        
        # 整体资金流向
        analysis.append("📊 南向资金整体流向")
        analysis.append("───────────────────────────────────────────────────────────────")
        
        if flow_data.get('today_net'):
            net = flow_data['today_net']
            emoji = "🟢" if net > 0 else "🔴"
            analysis.append(f"{emoji} 今日净流入: {net:+.2f} 亿元")
            analysis.append(f"💰 今日买入: {flow_data.get('today_buy', 0):.2f} 亿元")
            analysis.append(f"💸 今日卖出: {flow_data.get('today_sell', 0):.2f} 亿元")
        
        if flow_data.get('recent_5d'):
            recent_5d = flow_data['recent_5d']
            recent_20d = flow_data.get('recent_20d', 0)
            trend = flow_data.get('trend', '未知')
            
            emoji_5d = "📈" if recent_5d > 0 else "📉"
            emoji_20d = "📈" if recent_20d > 0 else "📉"
            
            analysis.append(f"{emoji_5d} 近5日累计净流入: {recent_5d:+.2f} 亿元")
            analysis.append(f"{emoji_20d} 近20日累计净流入: {recent_20d:+.2f} 亿元")
            analysis.append(f"🎯 资金趋势判断: {trend}")
        
        if flow_data.get('total_net'):
            analysis.append(f"📊 历史累计净流入: {flow_data['total_net']:.2f} 亿元")
        
        analysis.append("")
        
        # 个股南向资金持仓
        if stock_data and stock_data.get('code'):
            analysis.append("╔══════════════════════════════════════════════════════════════════╗")
            analysis.append(f"║               📱 小米南向资金持仓分析                             ║")
            analysis.append("╠══════════════════════════════════════════════════════════════════╣")
            
            hold_shares = stock_data.get('hold_shares', 0)
            hold_value = stock_data.get('hold_market_value', 0)
            
            analysis.append(f"║ 💰 持股数量: {hold_shares:,} 股                                    ║")
            analysis.append(f"║ 💵 持股市值: {hold_value/100000000:.2f} 亿港元                        ║")
            
            change_1d = stock_data.get('share_change_1d', 0)
            change_5d = stock_data.get('share_change_5d', 0)
            change_10d = stock_data.get('share_change_10d', 0)
            
            emoji_1d = "🟢+" if change_1d > 0 else "🔴" if change_1d < 0 else "➡️"
            emoji_5d = "🟢+" if change_5d > 0 else "🔴" if change_5d < 0 else "➡️"
            emoji_10d = "🟢+" if change_10d > 0 else "🔴" if change_10d < 0 else "➡️"
            
            analysis.append("╠══════════════════════════════════════════════════════════════════╣")
            analysis.append(f"║ 📊 持股变化:                                                     ║")
            analysis.append(f"║    {emoji_1d} 1日变化: {change_1d:+,} 股                              ║")
            analysis.append(f"║    {emoji_5d} 5日变化: {change_5d:+,} 股                              ║")
            analysis.append(f"║    {emoji_10d} 10日变化: {change_10d:+,} 股                            ║")
            
            value_1d = stock_data.get('value_change_1d', 0)
            value_5d = stock_data.get('value_change_5d', 0)
            
            analysis.append("╠══════════════════════════════════════════════════════════════════╣")
            analysis.append(f"║ 💹 市值变化:                                                     ║")
            analysis.append(f"║    1日: {value_1d/100000000:+.2f} 亿港元                              ║")
            analysis.append(f"║    5日: {value_5d/100000000:+.2f} 亿港元                              ║")
            
            confidence = stock_data.get('confidence', 50)
            signal = stock_data.get('net_buy_signal', False)
            
            analysis.append("╠══════════════════════════════════════════════════════════════════╣")
            analysis.append(f"║ 🎯 南向资金信心指数: {confidence}/100                                  ║")
            
            if signal and confidence >= 60:
                analysis.append("║ ✅ 南向资金净买入信号 - 外资看好                                     ║")
            elif signal:
                analysis.append("║ ⬆️ 南向资金小幅增持 - 态度偏积极                                     ║")
            elif confidence < 40:
                analysis.append("║ ⚠️ 南向资金减持 - 需关注资金流向                                     ║")
            else:
                analysis.append("║ ➡️ 南向资金观望 - 持仓相对平稳                                       ║")
            
            analysis.append("╚══════════════════════════════════════════════════════════════════╝")
        
        return "\n".join(analysis)
    
    def _empty_result(self) -> Dict:
        """返回空的整体资金流向数据"""
        return {
            'today_net': 0,
            'today_buy': 0,
            'today_sell': 0,
            'recent_5d': 0,
            'recent_20d': 0,
            'total_net': 0,
            'trend': '未知',
            'latest_date': 'N/A',
            'data': None
        }
    
    def _empty_stock_result(self, code: str) -> Dict:
        """返回空的个股持仓数据"""
        return {
            'code': code,
            'latest_date': 'N/A',
            'hold_shares': 0,
            'hold_market_value': 0,
            'hold_ratio': 0,
            'share_change_1d': 0,
            'share_change_5d': 0,
            'share_change_10d': 0,
            'value_change_1d': 0,
            'value_change_5d': 0,
            'net_buy_signal': False,
            'confidence': 50,
            'data': None
        }


if __name__ == "__main__":
    # 测试
    analyzer = SouthboundCapitalAnalyzer()
    
    print("=== 南向资金整体流向 ===")
    flow_data = analyzer.get_southbound_flow()
    print(f"今日净流入: {flow_data['today_net']:.2f} 亿元")
    print(f"近5日累计: {flow_data['recent_5d']:.2f} 亿元")
    print(f"近20日累计: {flow_data['recent_20d']:.2f} 亿元")
    print(f"趋势: {flow_data['trend']}")
    
    print("\n=== 小米南向资金持仓 ===")
    stock_data = analyzer.get_stock_southbound_hold('01810')
    print(f"持股数量: {stock_data['hold_shares']:,} 股")
    print(f"持股市值: {stock_data['hold_market_value']/100000000:.2f} 亿港元")
    print(f"5日持股变化: {stock_data['share_change_5d']:+,.0f} 股")
    print(f"信心指数: {stock_data['confidence']}/100")
    
    print("\n=== 综合分析 ===")
    analysis = analyzer.analyze_southbound_impact(flow_data, stock_data)
    print(analysis)
