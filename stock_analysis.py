import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from io import BytesIO
import base64


def calculate_ma(data, period):
    if len(data) < period:
        return []
    prices = np.array(data)
    weights = np.ones(period) / period
    ma = np.convolve(prices, weights, mode='valid')
    return ma.tolist()


def generate_trend_chart(history_data):
    if len(history_data) < 2:
        return None
    
    try:
        prices = [d['price'] for d in history_data]
        times = [d['update_time'][-8:] for d in history_data]
        
        fig, ax = plt.subplots(figsize=(12, 4))
        ax.plot(times, prices, 'b-', linewidth=2, label='价格')
        
        if len(prices) >= 5:
            ma5 = calculate_ma(prices, 5)
            ax.plot(times[-len(ma5):], ma5, 'r--', linewidth=1.5, label='MA5')
        
        if len(prices) >= 10:
            ma10 = calculate_ma(prices, 10)
            ax.plot(times[-len(ma10):], ma10, 'g--', linewidth=1.5, label='MA10')
        
        ax.set_xlabel('时间')
        ax.set_ylabel('价格')
        ax.set_title('股票价格走势')
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        plt.xticks(rotation=45, ha='right')
        plt.tight_layout()
        
        buffer = BytesIO()
        plt.savefig(buffer, format='png')
        buffer.seek(0)
        img_data = base64.b64encode(buffer.getvalue()).decode('utf-8')
        
        plt.close(fig)
        return img_data
    except Exception as e:
        print(f"生成图表失败: {e}")
        return None


def analyze_trend(history_data):
    if len(history_data) < 3:
        return {
            "trend": "稳定",
            "signal": "持有",
            "volatility": 0,
            "max_price": 0,
            "min_price": 0,
            "avg_price": 0
        }
    
    prices = [d['price'] for d in history_data]
    recent_prices = prices[-5:]
    early_prices = prices[:5]
    
    recent_avg = sum(recent_prices) / len(recent_prices)
    early_avg = sum(early_prices) / len(early_prices)
    
    change_ratio = (recent_avg - early_avg) / early_avg if early_avg != 0 else 0
    
    if change_ratio > 0.02:
        trend = "上涨"
        signal = "买入"
    elif change_ratio < -0.02:
        trend = "下跌"
        signal = "卖出"
    else:
        trend = "震荡"
        signal = "持有"
    
    volatility = np.std(prices) / np.mean(prices) if np.mean(prices) != 0 else 0
    
    return {
        "trend": trend,
        "signal": signal,
        "volatility": round(volatility * 100, 2),
        "max_price": max(prices),
        "min_price": min(prices),
        "avg_price": round(sum(prices) / len(prices), 2)
    }


def format_volume(volume):
    if volume >= 100000000:
        return f"{volume / 100000000:.2f}亿"
    elif volume >= 10000:
        return f"{volume / 10000:.2f}万"
    else:
        return str(volume)


def format_amount(amount):
    if amount >= 100000000:
        return f"{amount / 100000000:.2f}亿"
    elif amount >= 10000:
        return f"{amount / 10000:.2f}万"
    else:
        return str(amount)