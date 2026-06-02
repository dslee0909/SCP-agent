import pandas as pd
import numpy as np

def load_data():
    df = pd.read_csv('data/semiconductor_dummy_data.csv')
    return df

def detect_anomaly(df):
    normal = df[df['event_type'] == 'normal']
    
    # 감지할 항목들
    sensors = {
        'rf_power': 'RF 전력 이상',
        'pressure': '압력 이상',
        'gas_flow_cl2': '가스량 이상'
    }
    
    results = []
    
    for chamber in ['CH-01', 'CH-02', 'CH-03']:
        chamber_normal = normal[normal['chamber_id'] == chamber]
        df_chamber = df[df['chamber_id'] == chamber].copy()
        
        for sensor, label in sensors.items():
            mean = chamber_normal[sensor].mean()
            std = chamber_normal[sensor].std()
            df_chamber[f'{sensor}_zscore'] = (df_chamber[sensor] - mean) / std
            
            anomalies = df_chamber[df_chamber[f'{sensor}_zscore'].abs() > 3]
            
            for _, row in anomalies.iterrows():
                results.append({
                    'timestamp': row['timestamp'],
                    'chamber': chamber,
                    'anomaly_type': label,
                    'sensor': sensor,
                    'value': round(row[sensor], 2),
                    'zscore': round(row[f'{sensor}_zscore'], 2),
                    'defect': row['failure_type'],
                    'lots_since_pm': row['lots_since_pm']
                })
    
    # 시간순 정렬
    results = sorted(results, key=lambda x: x['timestamp'])
    return results

if __name__ == '__main__':
    df = load_data()
    anomalies = detect_anomaly(df)
    
    print(f"총 이상 감지: {len(anomalies)}건")
    print()
    for a in anomalies[:10]:
        print(f"시간: {a['timestamp']}")
        print(f"챔버: {a['chamber']}")
        print(f"이상 유형: {a['anomaly_type']}")
        print(f"수치: {a['value']} (Z-score: {a['zscore']})")
        print(f"불량 종류: {a['defect']}")
        print(f"마지막 정비 후 작업 횟수: {a['lots_since_pm']}")
        print('---')