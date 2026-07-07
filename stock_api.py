import requests
import time
import re
from config import STOCK_API_BASE_URL
from datetime import datetime


def fetch_stock_data(codes):
    if not codes:
        return []
    
    codes_str = ",".join(codes)
    url = f"{STOCK_API_BASE_URL}/q={codes_str}"
    
    try:
        response = requests.get(url, timeout=10)
        response.encoding = "gbk"
        data = response.text
        
        stock_list = []
        for line in data.split(";"):
            if line.strip():
                stock = parse_stock_line(line)
                if stock:
                    stock_list.append(stock)
        
        return stock_list
    except Exception as e:
        print(f"获取股票数据失败: {e}")
        return []


def parse_stock_line(line):
    try:
        parts = line.split("~")
        if len(parts) < 32:
            return None
        
        raw_code = parts[0].replace("v_", "").strip()
        match = re.search(r'([a-zA-Z]{2}\d{6})', raw_code)
        code = match.group(1) if match else raw_code.replace("=", "").replace("\"", "")
        name = parts[1]
        price = float(parts[3])
        open_price = float(parts[5])
        yesterday_close = float(parts[4])
        high = float(parts[33])
        low = float(parts[34])
        volume = int(parts[36])
        amount = float(parts[37])
        
        change = price - yesterday_close
        change_percent = (change / yesterday_close) * 100 if yesterday_close != 0 else 0
        
        return {
            "code": code,
            "name": name,
            "price": price,
            "open": open_price,
            "yesterday_close": yesterday_close,
            "high": high,
            "low": low,
            "volume": volume,
            "amount": amount,
            "change": round(change, 2),
            "change_percent": round(change_percent, 2),
            "update_time": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
        }
    except Exception as e:
        print(f"解析股票数据失败: {e}")
        return None


def fetch_single_stock(code):
    stocks = fetch_stock_data([code])
    return stocks[0] if stocks else None


def fetch_intraday_data(code):
    url = f"https://finance.sina.com.cn/realstock/company/{code}/hisdata/klc_kl.js"
    try:
        response = requests.get(url, timeout=10)
        response.encoding = "gbk"
        text = response.text
        return parse_intraday_data(text, code)
    except Exception as e:
        print(f"获取 {code} 分时数据失败: {e}")
        return []


def parse_intraday_data(text, code):
    try:
        match = re.search(r'data:\s*(\[.*?\])', text, re.DOTALL)
        if not match:
            return []
        
        data_str = match.group(1)
        import json
        data = json.loads(data_str)
        
        history = []
        today = datetime.now().strftime("%Y-%m-%d")
        
        for item in data:
            if len(item) >= 6:
                time_str = item[0]
                price = float(item[1])
                volume = int(float(item[5])) if len(item) > 5 else 0
                
                full_time = f"{today} {time_str}"
                
                history.append({
                    "time": full_time,
                    "price": price,
                    "volume": volume
                })
        
        return history
    except Exception as e:
        print(f"解析 {code} 分时数据失败: {e}")
        return []


def fetch_intraday_from_sina(code):
    url = f"https://quotes.sina.cn/cn/api/jsonp_v2.php/var%20_{code}_{int(time.time()*1000)}=/CN_MarketDataService.getKLineData?symbol={code}&scale=1&ma=no&datalen=480"
    try:
        response = requests.get(url, timeout=10)
        text = response.text
        return parse_sina_kline_data(text)
    except Exception as e:
        print(f"获取 {code} K线数据失败: {e}")
        return []


def parse_sina_kline_data(text):
    try:
        match = re.search(r'\(\[(.*?)\]\)', text, re.DOTALL)
        if not match:
            return []
        
        json_str = f"[{match.group(1)}]"
        import json
        data = json.loads(json_str)
        
        history = []
        for item in data:
            if 'day' in item and 'close' in item:
                history.append({
                    "time": item['day'],
                    "price": float(item['close']),
                    "volume": int(float(item.get('volume', 0)))
                })
        
        return history
    except Exception as e:
        print(f"解析新浪K线数据失败: {e}")
        return []


def fetch_today_minute_data(code):
    url = f"https://web.ifzq.gtimg.cn/appstock/app/minute/query?code={code}"
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        response = requests.get(url, headers=headers, timeout=10)
        import json
        result = json.loads(response.text)

        if result.get('code') != 0:
            return []

        data = result.get('data', {})
        stock_data = data.get(code, {})
        minute_data = stock_data.get('data', {})
        data_list = minute_data.get('data', [])

        history = []
        today = datetime.now().strftime("%Y-%m-%d")
        prev_volume = 0
        is_first = True

        for item in data_list:
            parts = item.split(" ")
            if len(parts) >= 2:
                time_str = parts[0]
                price = float(parts[1])
                cum_volume = int(float(parts[2])) if len(parts) > 2 else 0

                if is_first:
                    inc_volume = 0
                    is_first = False
                else:
                    inc_volume = max(cum_volume - prev_volume, 0)

                prev_volume = cum_volume

                hour = time_str[:2]
                minute = time_str[2:]
                full_time = f"{today} {hour}:{minute}:00"

                history.append({
                    "time": full_time,
                    "price": price,
                    "volume": inc_volume,
                    "cum_volume": cum_volume
                })

        return history
    except Exception as e:
        print(f"获取 {code} 今日分时数据失败: {e}")
        return []