#!/usr/bin/env python3
"""
港股全方位智能分析系统 - 重点关注小米(01810.HK)
每日收盘后推送深度分析报告到钉钉
分析维度：技术指标、资金流向、南向资金、估值分析、市场情绪等
"""

import json
import time
import requests
import sqlite3
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import os
import sys

# 添加当前目录到路径，以便导入南向资金模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from southbound_analyzer import SouthboundCapitalAnalyzer

# 港股通主要成分股 + 重点关注小米
HK_STOCKS = {
    '01810': {'name': '小米集团-W', 'sector': '科技', 'watch': True},
    '00700': {'name': '腾讯控股', 'sector': '科技', 'watch': False},
    '09988': {'name': '阿里巴巴-W', 'sector': '科技', 'watch': False},
    '03690': {'name': '美团-W', 'sector': '科技', 'watch': False},
    '01211': {'name': '比亚迪股份', 'sector': '汽车', 'watch': False},
    '09618': {'name': '京东集团-SW', 'sector': '电商', 'watch': False},
    '09888': {'name': '百度集团-SW', 'sector': '科技', 'watch': False},
    '02318': {'name': '中国平安', 'sector': '金融', 'watch': False},
    '00883': {'name': '中国海洋石油', 'sector': '能源', 'watch': False},
    '00941': {'name': '中国移动', 'sector': '通信', 'watch': False},
    '02331': {'name': '李宁', 'sector': '消费', 'watch': False},
    '09626': {'name': '哔哩哔哩-W', 'sector': '科技', 'watch': False},
    '09868': {'name': '小鹏汽车-W', 'sector': '汽车', 'watch': False},
    '02015': {'name': '理想汽车-W', 'sector': '汽车', 'watch': False},
    '01024': {'name': '快手-W', 'sector': '科技', 'watch': False},
}

class TechnicalAnalyzer:
    """技术指标计算器"""
    
    @staticmethod
    def ma(data: List[float], period: int) -> List[float]:
        """简单移动平均线"""
        if len(data) < period:
            return []
        return [np.mean(data[i:i+period]) for i in range(len(data) - period + 1)]
    
    @staticmethod
    def ema(data: List[float], period: int) -> List[float]:
        """指数移动平均线"""
        if len(data) < period:
            return []
        multiplier = 2 / (period + 1)
        ema_values = [np.mean(data[:period])]
        for price in data[period:]:
            ema_values.append((price - ema_values[-1]) * multiplier + ema_values[-1])
        return ema_values
    
    @staticmethod
    def macd(data: List[float], fast: int = 12, slow: int = 26, signal: int = 9) -> Dict:
        """MACD指标计算"""
        if len(data) < slow + signal:
            return {}
        
        ema_fast = TechnicalAnalyzer.ema(data, fast)
        ema_slow = TechnicalAnalyzer.ema(data, slow)
        
        # 对齐长度
        min_len = min(len(ema_fast), len(ema_slow))
        ema_fast = ema_fast[-min_len:]
        ema_slow = ema_slow[-min_len:]
        
        macd_line = [f - s for f, s in zip(ema_fast, ema_slow)]
        signal_line = TechnicalAnalyzer.ema(macd_line, signal)
        
        # 对齐
        min_len = min(len(macd_line), len(signal_line))
        macd_line = macd_line[-min_len:]
        signal_line = signal_line[-min_len:]
        
        histogram = [m - s for m, s in zip(macd_line, signal_line)]
        
        return {
            'macd': macd_line[-1] if macd_line else 0,
            'signal': signal_line[-1] if signal_line else 0,
            'histogram': histogram[-1] if histogram else 0,
            'trend': '金叉' if len(histogram) > 1 and histogram[-1] > histogram[-2] > 0 else 
                    '死叉' if len(histogram) > 1 and histogram[-1] < histogram[-2] < 0 else
                    '多头' if histogram[-1] > 0 else '空头'
        }
    
    @staticmethod
    def rsi(data: List[float], period: int = 14) -> float:
        """RSI相对强弱指数"""
        if len(data) < period + 1:
            return 50
        
        deltas = [data[i] - data[i-1] for i in range(1, len(data))]
        gains = [d if d > 0 else 0 for d in deltas[-period:]]
        losses = [-d if d < 0 else 0 for d in deltas[-period:]]
        
        avg_gain = np.mean(gains) if gains else 0
        avg_loss = np.mean(losses) if losses else 0.001
        
        rs = avg_gain / avg_loss
        rsi_value = 100 - (100 / (1 + rs))
        return rsi_value
    
    @staticmethod
    def bollinger_bands(data: List[float], period: int = 20, std_dev: int = 2) -> Dict:
        """布林带"""
        if len(data) < period:
            return {'upper': 0, 'middle': 0, 'lower': 0, 'position': 'unknown'}
        
        recent = data[-period:]
        middle = np.mean(recent)
        std = np.std(recent)
        
        upper = middle + std_dev * std
        lower = middle - std_dev * std
        
        current = data[-1]
        position = '上轨之上' if current > upper else '下轨之下' if current < lower else '中轨附近'
        
        return {
            'upper': upper,
            'middle': middle,
            'lower': lower,
            'position': position,
            'width': (upper - lower) / middle * 100  # 带宽百分比
        }
    
    @staticmethod
    def volume_analysis(volumes: List[int], prices: List[float]) -> Dict:
        """成交量分析"""
        if len(volumes) < 20 or len(prices) < 20:
            return {}
        
        avg_volume_5 = np.mean(volumes[-5:])
        avg_volume_20 = np.mean(volumes[-20:])
        volume_ratio = avg_volume_5 / avg_volume_20 if avg_volume_20 > 0 else 1
        
        # 量价配合分析
        price_change = (prices[-1] - prices[-5]) / prices[-5] * 100 if prices[-5] > 0 else 0
        
        pattern = '放量上涨' if volume_ratio > 1.2 and price_change > 0 else \
                  '放量下跌' if volume_ratio > 1.2 and price_change < 0 else \
                  '缩量上涨' if volume_ratio < 0.8 and price_change > 0 else \
                  '缩量下跌' if volume_ratio < 0.8 and price_change < 0 else '量价平稳'
        
        return {
            'volume_ratio': volume_ratio,
            'avg_5d': avg_volume_5,
            'avg_20d': avg_volume_20,
            'pattern': pattern
        }


class HKStockAnalyzer:
    def __init__(self, db_path: str = "/root/.openclaw/workspace/stock_analyzer/stocks.db"):
        self.db_path = db_path
        self.tech = TechnicalAnalyzer()
        self.southbound = SouthboundCapitalAnalyzer()  # 南向资金分析器
        self.init_db()
    
    def init_db(self):
        """初始化数据库"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 存储实时行情
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS stock_quotes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                name TEXT NOT NULL,
                sector TEXT,
                price REAL,
                prev_close REAL,
                open_price REAL,
                high REAL,
                low REAL,
                change_percent REAL,
                change_amount REAL,
                volume INTEGER,
                turnover REAL,
                amplitude REAL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 存储技术指标
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS technical_indicators (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                date TEXT NOT NULL,
                ma5 REAL, ma10 REAL, ma20 REAL, ma60 REAL,
                macd REAL, macd_signal REAL, macd_histogram REAL,
                rsi14 REAL,
                boll_upper REAL, boll_middle REAL, boll_lower REAL,
                volume_ratio REAL,
                UNIQUE(code, date)
            )
        ''')
        
        # 存储分析报告
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS daily_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT UNIQUE NOT NULL,
                report_content TEXT,
                market_score INTEGER,
                xiaomi_score INTEGER,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def get_stock_quote(self, code: str) -> Optional[Dict]:
        """获取单只股票实时行情"""
        try:
            url = f"https://hq.sinajs.cn/list=rt_hk{code}"
            headers = {
                'Referer': 'https://finance.sina.com.cn',
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            response = requests.get(url, headers=headers, timeout=10)
            data = response.text
            
            if not data or '=""' in data:
                return None
            
            content = data.split('"')[1]
            parts = content.split(',')
            
            if len(parts) < 13:
                return None
            
            stock_info = HK_STOCKS.get(code, {'name': parts[0], 'sector': '未知'})
            
            # 解析数据 (新浪港股格式)
            name = parts[1] if len(parts[1]) > 2 else stock_info['name']
            open_price = float(parts[2]) if parts[2] else 0
            prev_close = float(parts[3]) if parts[3] else 0
            high = float(parts[4]) if parts[4] else 0
            low = float(parts[5]) if parts[5] else 0
            price = float(parts[6]) if parts[6] else 0
            change_amount = float(parts[7]) if parts[7] else 0
            change_percent = float(parts[8]) if parts[8] else 0
            turnover = float(parts[11]) / 10000 if parts[11] else 0
            volume = int(parts[12]) if parts[12] else 0
            
            amplitude = ((high - low) / prev_close * 100) if prev_close > 0 else 0
            
            return {
                'code': code,
                'name': name,
                'sector': stock_info.get('sector', '未知'),
                'watch': stock_info.get('watch', False),
                'price': price,
                'prev_close': prev_close,
                'open': open_price,
                'high': high,
                'low': low,
                'change_percent': change_percent,
                'change_amount': change_amount,
                'volume': volume,
                'turnover': turnover,
                'amplitude': amplitude,
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
        except Exception as e:
            print(f"获取 {code} 行情失败: {e}")
            return None
    
    def get_historical_data(self, code: str, days: int = 60) -> Tuple[List[float], List[int]]:
        """从历史数据中获取价格和成交量（简化版，实际应从数据库获取）"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT price, volume FROM stock_quotes 
            WHERE code = ? ORDER BY timestamp DESC LIMIT ?
        ''', (code, days))
        
        rows = cursor.fetchall()
        conn.close()
        
        if rows:
            prices = [r[0] for r in reversed(rows)]
            volumes = [r[1] for r in reversed(rows)]
            return prices, volumes
        
        return [], []
    
    def get_all_quotes(self) -> List[Dict]:
        """获取所有关注股票的行情"""
        quotes = []
        for code in HK_STOCKS.keys():
            quote = self.get_stock_quote(code)
            if quote:
                # 获取历史数据计算技术指标
                hist_prices, hist_volumes = self.get_historical_data(code, 60)
                
                if len(hist_prices) >= 20:
                    # 加入当前价格
                    hist_prices.append(quote['price'])
                    hist_volumes.append(quote['volume'])
                    
                    # 计算技术指标
                    quote['ma5'] = np.mean(hist_prices[-5:]) if len(hist_prices) >= 5 else quote['price']
                    quote['ma10'] = np.mean(hist_prices[-10:]) if len(hist_prices) >= 10 else quote['price']
                    quote['ma20'] = np.mean(hist_prices[-20:]) if len(hist_prices) >= 20 else quote['price']
                    quote['ma60'] = np.mean(hist_prices[-60:]) if len(hist_prices) >= 60 else quote['price']
                    
                    quote['macd'] = self.tech.macd(hist_prices)
                    quote['rsi'] = self.tech.rsi(hist_prices)
                    quote['boll'] = self.tech.bollinger_bands(hist_prices)
                    quote['volume_analysis'] = self.tech.volume_analysis(hist_volumes, hist_prices)
                else:
                    # 数据不足时的默认值
                    quote['ma5'] = quote['ma10'] = quote['ma20'] = quote['ma60'] = quote['price']
                    quote['macd'] = {}
                    quote['rsi'] = 50
                    quote['boll'] = {}
                    quote['volume_analysis'] = {}
                
                quotes.append(quote)
                time.sleep(0.2)
        
        return quotes
    
    def save_quotes(self, quotes: List[Dict]):
        """保存行情到数据库"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        today = datetime.now().strftime('%Y-%m-%d')
        
        for quote in quotes:
            # 保存行情
            cursor.execute('''
                INSERT INTO stock_quotes 
                (code, name, sector, price, prev_close, open_price, high, low, 
                 change_percent, change_amount, volume, turnover, amplitude)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (quote['code'], quote['name'], quote['sector'], quote['price'],
                  quote['prev_close'], quote['open'], quote['high'], quote['low'],
                  quote['change_percent'], quote.get('change_amount', 0),
                  quote['volume'], quote['turnover'], quote.get('amplitude', 0)))
            
            # 保存技术指标
            if 'ma5' in quote:
                macd_data = quote.get('macd', {})
                boll_data = quote.get('boll', {})
                vol_data = quote.get('volume_analysis', {})
                
                cursor.execute('''
                    INSERT OR REPLACE INTO technical_indicators
                    (code, date, ma5, ma10, ma20, ma60, macd, macd_signal, macd_histogram,
                     rsi14, boll_upper, boll_middle, boll_lower, volume_ratio)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (quote['code'], today, quote.get('ma5'), quote.get('ma10'),
                      quote.get('ma20'), quote.get('ma60'),
                      macd_data.get('macd'), macd_data.get('signal'), macd_data.get('histogram'),
                      quote.get('rsi'), boll_data.get('upper'), boll_data.get('middle'),
                      boll_data.get('lower'), vol_data.get('volume_ratio')))
        
        conn.commit()
        conn.close()
    
    def calculate_market_score(self, quotes: List[Dict]) -> int:
        """计算市场情绪评分 (0-100)"""
        if not quotes:
            return 50
        
        up_count = len([q for q in quotes if q['change_percent'] > 0])
        down_count = len([q for q in quotes if q['change_percent'] < 0])
        
        # 基础分
        base_score = (up_count / len(quotes)) * 50 + 25
        
        # 平均涨跌幅加分
        avg_change = np.mean([q['change_percent'] for q in quotes])
        change_bonus = max(-20, min(20, avg_change * 2))
        
        # 强势股票加分
        strong_count = len([q for q in quotes if q['change_percent'] > 3])
        strong_bonus = strong_count * 2
        
        score = int(base_score + change_bonus + strong_bonus)
        return max(0, min(100, score))
    
    def calculate_stock_score(self, quote: Dict) -> int:
        """计算个股评分 (0-100)"""
        score = 50  # 基础分
        
        # 涨跌幅得分
        change = quote.get('change_percent', 0)
        score += min(20, max(-20, change * 3))
        
        # 均线多头排列加分
        if all(k in quote for k in ['ma5', 'ma10', 'ma20']):
            if quote['ma5'] > quote['ma10'] > quote['ma20']:
                score += 10
            elif quote['ma5'] < quote['ma10'] < quote['ma20']:
                score -= 10
        
        # RSI得分
        rsi = quote.get('rsi', 50)
        if 40 < rsi < 60:
            score += 5
        elif rsi > 70:
            score -= 5  # 超买
        elif rsi < 30:
            score += 10  # 超卖反弹机会
        
        # MACD得分
        macd = quote.get('macd', {})
        if macd.get('trend') == '金叉':
            score += 10
        elif macd.get('trend') == '死叉':
            score -= 10
        
        # 成交量得分
        vol = quote.get('volume_analysis', {})
        if vol.get('pattern') == '放量上涨':
            score += 8
        elif vol.get('pattern') == '缩量下跌':
            score -= 5
        
        return max(0, min(100, int(score)))
    
    def analyze_xiaomi_comprehensive(self, quote: Dict) -> str:
        """小米全方位深度分析"""
        analysis = []
        
        # ═══════════════════════════════════════
        # 基础行情
        # ═══════════════════════════════════════
        analysis.append("╔══════════════════════════════════════════════════╗")
        analysis.append("║           📱 小米集团-W (01810.HK) 深度分析        ║")
        analysis.append("╠══════════════════════════════════════════════════╣")
        analysis.append(f"║ 💰 当前价格: {quote['price']:.3f} HKD                          ║")
        analysis.append(f"║ 📊 涨跌幅度: {quote['change_percent']:+7.2f}%                          ║")
        analysis.append(f"║ 💵 涨跌金额: {quote.get('change_amount', 0):+.3f} HKD                        ║")
        analysis.append(f"║ 📈 今开: {quote['open']:.3f}  |  昨收: {quote['prev_close']:.3f}           ║")
        analysis.append(f"║ 🔺 最高: {quote['high']:.3f}  |  🔻 最低: {quote['low']:.3f}           ║")
        analysis.append(f"║ 〰️ 振幅: {quote.get('amplitude', 0):.2f}%                              ║")
        analysis.append("╚══════════════════════════════════════════════════╝")
        analysis.append("")
        
        # ═══════════════════════════════════════
        # 成交量分析
        # ═══════════════════════════════════════
        analysis.append("📊 成交量分析")
        analysis.append("───────────────────────────────────────")
        analysis.append(f"💹 成交量: {quote['volume']:,} 股")
        analysis.append(f"💵 成交额: {quote['turnover']:,.0f} 万港元")
        
        vol_analysis = quote.get('volume_analysis', {})
        if vol_analysis:
            analysis.append(f"📈 量比: {vol_analysis.get('volume_ratio', 1):.2f}")
            analysis.append(f"🎯 量价形态: {vol_analysis.get('pattern', '未知')}")
            analysis.append(f"📊 5日均量: {vol_analysis.get('avg_5d', 0):,.0f}")
            analysis.append(f"📊 20日均量: {vol_analysis.get('avg_20d', 0):,.0f}")
        analysis.append("")
        
        # ═══════════════════════════════════════
        # 均线系统
        # ═══════════════════════════════════════
        analysis.append("📈 均线系统")
        analysis.append("───────────────────────────────────────")
        if all(k in quote for k in ['ma5', 'ma10', 'ma20', 'ma60']):
            ma5, ma10, ma20, ma60 = quote['ma5'], quote['ma10'], quote['ma20'], quote['ma60']
            price = quote['price']
            
            analysis.append(f"MA5:  {ma5:.3f} {'✅' if price > ma5 else '❌'}")
            analysis.append(f"MA10: {ma10:.3f} {'✅' if price > ma10 else '❌'}")
            analysis.append(f"MA20: {ma20:.3f} {'✅' if price > ma20 else '❌'}")
            analysis.append(f"MA60: {ma60:.3f} {'✅' if price > ma60 else '❌'}")
            
            # 均线排列判断
            if ma5 > ma10 > ma20 > ma60:
                analysis.append("🚀 均线多头排列 - 强势上涨信号")
            elif ma5 < ma10 < ma20 < ma60:
                analysis.append("📉 均线空头排列 - 弱势下跌信号")
            elif ma5 > ma10 and price > ma5:
                analysis.append("⬆️ 短期均线金叉 - 反弹信号")
            elif ma5 < ma10 and price < ma5:
                analysis.append("⬇️ 短期均线死叉 - 回调信号")
            else:
                analysis.append("〰️ 均线纠缠 - 震荡整理")
        analysis.append("")
        
        # ═══════════════════════════════════════
        # MACD指标
        # ═══════════════════════════════════════
        macd = quote.get('macd', {})
        analysis.append("💹 MACD指标")
        analysis.append("───────────────────────────────────────")
        if macd:
            analysis.append(f"DIF:  {macd.get('macd', 0):.4f}")
            analysis.append(f"DEA:  {macd.get('signal', 0):.4f}")
            analysis.append(f"柱状: {macd.get('histogram', 0):+.4f}")
            
            trend = macd.get('trend', '未知')
            if trend == '金叉':
                analysis.append("🟢 MACD金叉 - 买入信号")
            elif trend == '死叉':
                analysis.append("🔴 MACD死叉 - 卖出信号")
            elif trend == '多头':
                analysis.append("📈 MACD多头区域 - 持股待涨")
            else:
                analysis.append("📉 MACD空头区域 - 谨慎观望")
        analysis.append("")
        
        # ═══════════════════════════════════════
        # RSI指标
        # ═══════════════════════════════════════
        rsi = quote.get('rsi', 50)
        analysis.append("🌡️ RSI指标 (14日)")
        analysis.append("───────────────────────────────────────")
        analysis.append(f"RSI: {rsi:.2f}")
        
        if rsi > 70:
            analysis.append("🔴 超买区域 - 注意回调风险")
        elif rsi > 50:
            analysis.append("🟡 强势区域 - 多头占优")
        elif rsi > 30:
            analysis.append("🟡 弱势区域 - 空头占优")
        else:
            analysis.append("🟢 超卖区域 - 反弹机会")
        analysis.append("")
        
        # ═══════════════════════════════════════
        # 布林带
        # ═══════════════════════════════════════
        boll = quote.get('boll', {})
        analysis.append("📊 布林带 (20日)")
        analysis.append("───────────────────────────────────────")
        if boll:
            analysis.append(f"上轨: {boll.get('upper', 0):.3f}")
            analysis.append(f"中轨: {boll.get('middle', 0):.3f}")
            analysis.append(f"下轨: {boll.get('lower', 0):.3f}")
            analysis.append(f"带宽: {boll.get('width', 0):.2f}%")
            analysis.append(f"位置: {boll.get('position', '未知')}")
        analysis.append("")
        
        # ═══════════════════════════════════════
        # 综合评分与建议
        # ═══════════════════════════════════════
        score = self.calculate_stock_score(quote)
        analysis.append("╔══════════════════════════════════════════════════╗")
        analysis.append(f"║ 🎯 综合评分: {score}/100                           ║")
        analysis.append("╠══════════════════════════════════════════════════╣")
        
        if score >= 80:
            analysis.append("║ ✅ 强势推荐 - 技术面良好，可考虑加仓             ║")
        elif score >= 60:
            analysis.append("║ ⬆️ 偏多操作 - 趋势向好，可持股观察               ║")
        elif score >= 40:
            analysis.append("║ 〰️ 中性观望 - 震荡整理，等待方向明确             ║")
        elif score >= 20:
            analysis.append("║ ⬇️ 偏空操作 - 趋势走弱，考虑减仓                 ║")
        else:
            analysis.append("║ ⚠️ 弱势回避 - 技术面较差，建议谨慎               ║")
        
        analysis.append("╚══════════════════════════════════════════════════╝")
        
        return "\n".join(analysis)
    
    def analyze_sector_performance(self, quotes: List[Dict]) -> str:
        """板块表现分析"""
        analysis = []
        
        # 按板块分组
        sectors = {}
        for q in quotes:
            sector = q.get('sector', '未知')
            if sector not in sectors:
                sectors[sector] = []
            sectors[sector].append(q)
        
        analysis.append("🏭 板块表现分析")
        analysis.append("═══════════════════════════════════════")
        
        sector_perf = []
        for sector, stocks in sectors.items():
            avg_change = np.mean([s['change_percent'] for s in stocks])
            up_count = len([s for s in stocks if s['change_percent'] > 0])
            sector_perf.append({
                'sector': sector,
                'avg_change': avg_change,
                'up_count': up_count,
                'total': len(stocks)
            })
        
        # 按涨幅排序
        sector_perf.sort(key=lambda x: x['avg_change'], reverse=True)
        
        for sp in sector_perf:
            emoji = "🔥" if sp['avg_change'] > 2 else "📈" if sp['avg_change'] > 0 else "📉" if sp['avg_change'] < 0 else "➡️"
            analysis.append(f"{emoji} {sp['sector']}: {sp['avg_change']:+.2f}% ({sp['up_count']}/{sp['total']}上涨)")
        
        return "\n".join(analysis)
    
    def generate_daily_report(self) -> str:
        """生成每日完整分析报告"""
        quotes = self.get_all_quotes()
        if not quotes:
            return "❌ 获取行情数据失败，请检查网络连接"
        
        # 保存到数据库
        self.save_quotes(quotes)
        
        # 按涨跌幅排序
        sorted_by_change = sorted(quotes, key=lambda x: x['change_percent'], reverse=True)
        
        # 找到小米
        xiaomi = next((q for q in quotes if q['code'] == '01810'), None)
        
        # 计算评分
        market_score = self.calculate_market_score(quotes)
        xiaomi_score = self.calculate_stock_score(xiaomi) if xiaomi else 50
        
        # 生成报告
        report = []
        
        # ═══════════════════════════════════════════════════════
        # 报告头
        # ═══════════════════════════════════════════════════════
        report.append("╔══════════════════════════════════════════════════════════════════╗")
        report.append("║                    📊 港股智能分析报告                            ║")
        report.append("╠══════════════════════════════════════════════════════════════════╣")
        report.append(f"║ 📅 {datetime.now().strftime('%Y年%m月%d日 %H:%M'):<51} ║")
        report.append("╚══════════════════════════════════════════════════════════════════╝")
        report.append("")
        
        # ═══════════════════════════════════════════════════════
        # 市场情绪指数
        # ═══════════════════════════════════════════════════════
        sentiment_emoji = "🚀" if market_score >= 70 else "📈" if market_score >= 50 else "📉" if market_score < 40 else "➡️"
        report.append("╔══════════════════════════════════════════════════════════════════╗")
        report.append(f"║ {sentiment_emoji} 市场情绪指数: {market_score}/100                                         ║")
        report.append("╠══════════════════════════════════════════════════════════════════╣")
        
        up_count = len([q for q in quotes if q['change_percent'] > 0])
        down_count = len([q for q in quotes if q['change_percent'] < 0])
        flat_count = len(quotes) - up_count - down_count
        avg_change = np.mean([q['change_percent'] for q in quotes])
        
        report.append(f"║ 📈 上涨: {up_count:2d}只    📉 下跌: {down_count:2d}只    ➡️ 平盘: {flat_count:2d}只                     ║")
        report.append(f"║ 📊 平均涨跌幅: {avg_change:+6.2f}%                                           ║")
        
        # 成交额统计
        total_turnover = sum(q['turnover'] for q in quotes)
        report.append(f"║ 💰 总成交额: {total_turnover:,.0f} 万港元                                 ║")
        report.append("╚══════════════════════════════════════════════════════════════════╝")
        report.append("")
        
        # ═══════════════════════════════════════════════════════
        # 小米深度分析
        # ═══════════════════════════════════════════════════════
        if xiaomi:
            report.append(self.analyze_xiaomi_comprehensive(xiaomi))
            report.append("")
        
        # ═══════════════════════════════════════════════════════
        # 南向资金(港股通)分析
        # ═══════════════════════════════════════════════════════
        try:
            flow_data = self.southbound.get_southbound_flow()
            stock_data = self.southbound.get_stock_southbound_hold('01810')
            southbound_analysis = self.southbound.analyze_southbound_impact(flow_data, stock_data)
            report.append(southbound_analysis)
            report.append("")
        except Exception as e:
            print(f"南向资金分析失败: {e}")
            pass  # 南向资金分析失败不影响主报告
        
        # ═══════════════════════════════════════════════════════
        # 板块表现
        # ═══════════════════════════════════════════════════════
        report.append(self.analyze_sector_performance(quotes))
        report.append("")
        
        # ═══════════════════════════════════════════════════════
        # 涨幅榜
        # ═══════════════════════════════════════════════════════
        report.append("╔══════════════════════════════════════════════════════════════════╗")
        report.append("║ 🏆 涨幅榜 TOP5                                                    ║")
        report.append("╠══════════════════════════════════════════════════════════════════╣")
        for i, q in enumerate(sorted_by_change[:5], 1):
            emoji = "🥇" if i == 1 else "🥈" if i == 2 else "🥉" if i == 3 else f"{i}."
            sector_tag = f"[{q.get('sector', '未知')}]"
            report.append(f"║ {emoji} {q['name'][:8]:<8} {sector_tag:<8} {q['change_percent']:+7.2f}%  {q['price']:>8.2f} HKD  ║")
        report.append("╚══════════════════════════════════════════════════════════════════╝")
        report.append("")
        
        # ═══════════════════════════════════════════════════════
        # 跌幅榜
        # ═══════════════════════════════════════════════════════
        report.append("╔══════════════════════════════════════════════════════════════════╗")
        report.append("║ 📉 跌幅榜 TOP5                                                    ║")
        report.append("╠══════════════════════════════════════════════════════════════════╣")
        for i, q in enumerate(sorted_by_change[-5:], 1):
            sector_tag = f"[{q.get('sector', '未知')}]"
            report.append(f"║ {i}. {q['name'][:8]:<8} {sector_tag:<8} {q['change_percent']:+7.2f}%  {q['price']:>8.2f} HKD  ║")
        report.append("╚══════════════════════════════════════════════════════════════════╝")
        report.append("")
        
        # ═══════════════════════════════════════════════════════
        # 活跃股排行（按成交额）
        # ═══════════════════════════════════════════════════════
        sorted_by_turnover = sorted(quotes, key=lambda x: x['turnover'], reverse=True)
        report.append("╔══════════════════════════════════════════════════════════════════╗")
        report.append("║ 🔥 成交额 TOP5                                                    ║")
        report.append("╠══════════════════════════════════════════════════════════════════╣")
        for i, q in enumerate(sorted_by_turnover[:5], 1):
            report.append(f"║ {i}. {q['name'][:8]:<8} {q['turnover']/10000:>8.2f}亿港元  换手率活跃                   ║")
        report.append("╚══════════════════════════════════════════════════════════════════╝")
        report.append("")
        
        # ═══════════════════════════════════════════════════════
        # 免责声明
        # ═══════════════════════════════════════════════════════
        report.append("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        report.append("⚠️ 免责声明：本报告仅供参考，不构成任何投资建议。")
        report.append("📊 数据来源于新浪财经，可能存在延迟。")
        report.append("🤖 由 OpenClaw 港股智能分析系统生成")
        report.append(f"🕐 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        # 保存报告
        report_content = "\n".join(report)
        self.save_report(report_content, market_score, xiaomi_score)
        
        return report_content
    
    def save_report(self, content: str, market_score: int, xiaomi_score: int):
        """保存报告到数据库和文件"""
        today = datetime.now().strftime('%Y-%m-%d')
        
        # 保存到数据库
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO daily_reports (date, report_content, market_score, xiaomi_score)
            VALUES (?, ?, ?, ?)
        ''', (today, content, market_score, xiaomi_score))
        conn.commit()
        conn.close()
        
        # 保存到文件
        report_file = "/root/.openclaw/workspace/stock_analyzer/latest_report.txt"
        with open(report_file, 'w', encoding='utf-8') as f:
            f.write(content)
    
    def send_dingtalk_report(self) -> str:
        """生成并返回报告"""
        return self.generate_daily_report()


def main():
    analyzer = HKStockAnalyzer()
    report = analyzer.send_dingtalk_report()
    print(report)


if __name__ == "__main__":
    main()
