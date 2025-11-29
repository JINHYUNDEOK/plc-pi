#가시용 호스트 B/C
#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from flask import Flask, render_template, jsonify
import pandas as pd
import os
from datetime import datetime

# 웹 서버 설정
app = Flask(__name__)
LOG_DIR = "./logs"  # 로그 파일 경로

# 핵심 기능: 최신 데이터 읽어오기
def get_latest_data():
    # 1. 오늘 날짜의 로그 파일 경로 확인
    date_str = datetime.now().strftime("%Y-%m-%d")
    path = os.path.join(LOG_DIR, f"{date_str}_ina219_log.csv")

    # 2. 파일이 없으면 빈 리스트 반환
    if not os.path.exists(path): 
        return []

    try:
        # 3. CSV 파일 읽기
        df = pd.read_csv(path)
        if df.empty: 
            return []
        
        # 4. 가장 최근 데이터 50개만 추출
        latest_df = df.tail(50).copy()
        
        # 5. 웹 그래프용 시간 포맷 이름 맞추기
        latest_df['time_str'] = latest_df['current_time']
        
        # 6. JSON 변환 (빈 값 처리 포함)
        return latest_df.where(pd.notnull(latest_df), None).to_dict('records')

    except Exception as e:
        print(f"Error: {e}")
        return []

# 라우팅: 웹 주소 연결

# 메인 페이지 접속 (http://IP:5000/)
@app.route('/')
def index():
    return render_template('index.html')

# 데이터 요청 API (자바스크립트가 가져가는 곳)
@app.route('/api/data')
def data():
    return jsonify(get_latest_data())

# 메인 실행
if __name__ == '__main__':
    # host='0.0.0.0': 외부 접속 허용
    print("--- 서버 시작 ---")
    app.run(host='0.0.0.0', port=1234, debug=True) #port 변경가능