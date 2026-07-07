from flask import Flask, render_template, jsonify, request
from flask_cors import CORS
from stock_api import fetch_stock_data, fetch_single_stock, fetch_today_minute_data
from stock_analysis import generate_trend_chart, analyze_trend, format_volume, format_amount
from config import DEFAULT_STOCKS, UPDATE_INTERVAL, HISTORY_MINUTES, MAX_HISTORY_SIZE
import threading
import time
import webbrowser
import os
from datetime import datetime, timedelta

app = Flask(__name__)
CORS(app)

@app.after_request
def add_header(response):
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, post-check=0, pre-check=0, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '-1'
    return response

user_stocks = DEFAULT_STOCKS.copy()
stock_history = {}
stock_intraday_data = {}
_intraday_loaded_today = None


def is_trading_hours():
    now = datetime.now()
    if now.weekday() >= 5:
        return False
    t = now.time()
    morning = datetime.strptime("09:30", "%H:%M").time() <= t <= datetime.strptime("11:30", "%H:%M").time()
    afternoon = datetime.strptime("13:00", "%H:%M").time() <= t <= datetime.strptime("15:00", "%H:%M").time()
    return morning or afternoon


def is_after_close():
    now = datetime.now()
    if now.weekday() >= 5:
        return True
    return now.time() > datetime.strptime("15:00", "%H:%M").time()


def load_intraday_data():
    global stock_intraday_data
    print("  正在预加载今日分时数据...")
    codes = [s['code'] for s in user_stocks]
    count = 0
    for code in codes:
        data = fetch_today_minute_data(code)
        if data:
            stock_intraday_data[code] = data
            count += 1
            print(f"    {code}: {len(data)} 条记录")
        time.sleep(0.1)
    print(f"  已加载 {count} 只股票的今日分时数据")
    print()


def update_stock_data():
    global stock_history
    last_close_refresh_date = None
    while True:
        codes = [s['code'] for s in user_stocks]
        stocks_data = fetch_stock_data(codes)
        
        for stock in stocks_data:
            code = stock['code']
            if code not in stock_history:
                stock_history[code] = []
            
            stock_history[code].append(stock)
            
            if len(stock_history[code]) > MAX_HISTORY_SIZE:
                stock_history[code] = stock_history[code][-MAX_HISTORY_SIZE:]
        
        today = datetime.now().date().isoformat()
        if is_after_close() and last_close_refresh_date != today:
            print(f"  [{datetime.now().strftime('%H:%M:%S')}] 已收盘，重新加载完整分时数据...")
            refresh_intraday_for_all()
            last_close_refresh_date = today
        
        time.sleep(UPDATE_INTERVAL)


def refresh_intraday_for_all():
    global stock_intraday_data
    codes = [s['code'] for s in user_stocks]
    count = 0
    for code in codes:
        data = fetch_today_minute_data(code)
        if data:
            stock_intraday_data[code] = data
            count += 1
        time.sleep(0.05)
    print(f"  已刷新 {count} 只股票的分时数据")


def get_full_history(code):
    intraday = stock_intraday_data.get(code, [])
    realtime = stock_history.get(code, [])
    
    if not intraday and not realtime:
        return []
    
    if not intraday:
        return realtime
    
    if is_after_close():
        result = []
        for item in intraday:
            result.append({
                "code": code,
                "price": item["price"],
                "volume": item["volume"],
                "update_time": item["time"]
            })
        return result
    
    if not realtime:
        result = []
        for item in intraday:
            result.append({
                "code": code,
                "price": item["price"],
                "volume": item["volume"],
                "update_time": item["time"]
            })
        return result
    
    last_intraday_time = intraday[-1]["time"] if intraday else ""
    
    result = []
    for item in intraday:
        result.append({
            "code": code,
            "price": item["price"],
            "volume": item["volume"],
            "update_time": item["time"]
        })
    
    for item in realtime:
        item_time = item.get("update_time", "")
        if item_time > last_intraday_time:
            result.append(item)
    
    return result


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/stocks', methods=['GET'])
def get_stocks():
    codes = [s['code'] for s in user_stocks]
    stocks_data = fetch_stock_data(codes)

    for stock in stocks_data:
        stock['volume_str'] = format_volume(stock['volume'])
        stock['amount_str'] = format_amount(stock['amount'])
        history = get_full_history(stock['code'])
        analysis = analyze_trend(history)
        stock['analysis'] = analysis
        stock['history'] = history

    return jsonify({"stocks": stocks_data, "user_stocks": user_stocks})


@app.route('/api/stocks/<code>', methods=['GET'])
def get_stock_detail(code):
    stock = fetch_single_stock(code)
    if not stock:
        return jsonify({"error": "股票不存在"}), 404
    
    stock['volume_str'] = format_volume(stock['volume'])
    stock['amount_str'] = format_amount(stock['amount'])
    
    history = get_full_history(code)
    analysis = analyze_trend(history)
    chart_data = generate_trend_chart(history)
    
    return jsonify({
        "stock": stock,
        "analysis": analysis,
        "chart": chart_data,
        "history": history
    })


def normalize_code(raw):
    code = raw.strip().lower()
    if len(code) == 6 and code.isdigit():
        if code.startswith('6'):
            return 'sh' + code
        else:
            return 'sz' + code
    return code


@app.route('/api/stocks', methods=['POST'])
def add_stock():
    data = request.json
    raw_code = data.get('code', '').strip()
    code = normalize_code(raw_code)

    if not code:
        return jsonify({"error": "股票代码不能为空"}), 400

    if code in [s['code'] for s in user_stocks]:
        return jsonify({"error": "股票已存在"}), 400

    stock = fetch_single_stock(code)
    if not stock:
        return jsonify({"error": "无法获取股票信息，请检查代码是否正确"}), 400

    user_stocks.append({"code": code, "name": stock['name']})

    intraday = fetch_today_minute_data(code)
    if intraday:
        stock_intraday_data[code] = intraday

    return jsonify({"success": True, "stock": {"code": code, "name": stock['name']}})


@app.route('/api/stocks/<code>', methods=['DELETE'])
def remove_stock(code):
    global user_stocks
    user_stocks = [s for s in user_stocks if s['code'] != code]
    
    if code in stock_history:
        del stock_history[code]
    if code in stock_intraday_data:
        del stock_intraday_data[code]
    
    return jsonify({"success": True})


@app.route('/api/history/<code>', methods=['GET'])
def get_history(code):
    history = get_full_history(code)
    return jsonify({"history": history})


def open_browser():
    time.sleep(1.5)
    webbrowser.open('http://127.0.0.1:5000')


if __name__ == '__main__':
    print("=" * 50)
    print("  股票动向监控系统启动中...")
    print("=" * 50)
    print(f"  默认股票: {len(DEFAULT_STOCKS)} 只")
    print(f"  更新间隔: {UPDATE_INTERVAL} 秒")
    print(f"  走势范围: 今日开盘至今")
    print("=" * 50)
    print()
    
    load_intraday_data()

    update_thread = threading.Thread(target=update_stock_data, daemon=True)
    update_thread.start()

    print("=" * 50)
    print("  访问地址: http://127.0.0.1:5000")
    print("  按 Ctrl+C 停止服务")
    print("=" * 50)
    print()

    if not os.environ.get('WERKZEUG_RUN_MAIN'):
        browser_thread = threading.Thread(target=open_browser, daemon=True)
        browser_thread.start()

    app.run(host='0.0.0.0', port=5000, debug=False)