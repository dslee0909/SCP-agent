import pandas as pd
import numpy as np
from datetime import datetime, timedelta

np.random.seed(42)

# SECOM 기반 정상 범위
RF_MEAN = 150.0
RF_STD = 1.2
GAS_CL2_MEAN = 50.5
GAS_CL2_STD = 0.8

def make_row(timestamp, lot_id, wafer_id, chamber_id, day,
             rf, pressure, temp_c, temp_e, gas_cl2, gas_ar,
             defect_rate, failure_type, trigger, lots_since_pm):
    return {
        'timestamp': timestamp,
        'lot_id': lot_id,
        'wafer_id': wafer_id,
        'chamber_id': chamber_id,
        'process_step': 'ETCH',
        'day': day,
        'rf_power': round(rf, 2),
        'pressure': round(pressure, 3),
        'chuck_temp_center': round(temp_c, 2),
        'chuck_temp_edge': round(temp_e, 2),
        'gas_flow_cl2': round(gas_cl2, 2),
        'gas_flow_ar': round(gas_ar, 2),
        'defect_rate': round(defect_rate, 4),
        'failure_type': failure_type,
        'trigger': trigger,
        'event_type': 'anomaly',
        'lots_since_pm': lots_since_pm
    }

rows = []
base_time = datetime(2026, 2, 1, 8, 0, 0)
lot_num = 300

# ─────────────────────────────────────────
# 1. Edge-Loc 시나리오 (온도 불균일)
# 중앙 온도는 정상인데 가장자리 온도가 올라감
# ─────────────────────────────────────────
for i in range(130):
    t = base_time + timedelta(minutes=i*2)
    temp_center = np.random.normal(20.0, 0.3)
    temp_edge = np.random.normal(23.5, 0.5)  # 가장자리 온도 높아짐
    defect = np.random.uniform(0.08, 0.18)
    
    rows.append(make_row(
        timestamp=t.strftime('%Y-%m-%d %H:%M:%S'),
        lot_id=f'LOT-{lot_num:04d}',
        wafer_id=f'LOT-{lot_num:04d}-W{i+1:02d}',
        chamber_id='CH-01',
        day=32,
        rf=np.random.normal(RF_MEAN, RF_STD),
        pressure=np.random.normal(10.0, 0.1),
        temp_c=temp_center,
        temp_e=temp_edge,
        gas_cl2=np.random.normal(GAS_CL2_MEAN, GAS_CL2_STD),
        gas_ar=np.random.normal(20.0, 0.2),
        defect_rate=defect,
        failure_type='Edge-Loc',
        trigger='temp_imbalance',
        lots_since_pm=85
    ))

lot_num += 1
base_time += timedelta(hours=3)

# ─────────────────────────────────────────
# 2. Near-full 시나리오 (복합 이상)
# rf_power 높아지고 pressure 낮아지고 gas도 감소
# ─────────────────────────────────────────
for i in range(130):
    t = base_time + timedelta(minutes=i*2)
    rf = np.random.normal(162.0, 1.5)       # RF 높아짐
    pressure = np.random.normal(8.8, 0.2)   # 압력 낮아짐
    gas_cl2 = np.random.normal(44.0, 1.0)   # 가스 감소
    defect = np.random.uniform(0.25, 0.45)  # 불량률 높음
    
    rows.append(make_row(
        timestamp=t.strftime('%Y-%m-%d %H:%M:%S'),
        lot_id=f'LOT-{lot_num:04d}',
        wafer_id=f'LOT-{lot_num:04d}-W{i+1:02d}',
        chamber_id='CH-02',
        day=32,
        rf=rf,
        pressure=pressure,
        temp_c=np.random.normal(20.0, 0.3),
        temp_e=np.random.normal(20.0, 0.3),
        gas_cl2=gas_cl2,
        gas_ar=np.random.normal(20.0, 0.2),
        defect_rate=defect,
        failure_type='Near-full',
        trigger='multi_sensor_fault',
        lots_since_pm=90
    ))

lot_num += 1
base_time += timedelta(hours=3)

# ─────────────────────────────────────────
# 3. Scratch 시나리오 (기계적 접촉)
# 센서 수치는 정상인데 defect_rate만 튀어오름
# ─────────────────────────────────────────
for i in range(130):
    t = base_time + timedelta(minutes=i*2)
    defect = np.random.uniform(0.06, 0.15)
    
    rows.append(make_row(
        timestamp=t.strftime('%Y-%m-%d %H:%M:%S'),
        lot_id=f'LOT-{lot_num:04d}',
        wafer_id=f'LOT-{lot_num:04d}-W{i+1:02d}',
        chamber_id='CH-03',
        day=32,
        rf=np.random.normal(RF_MEAN, RF_STD),
        pressure=np.random.normal(10.0, 0.1),
        temp_c=np.random.normal(20.0, 0.3),
        temp_e=np.random.normal(20.0, 0.3),
        gas_cl2=np.random.normal(GAS_CL2_MEAN, GAS_CL2_STD),
        gas_ar=np.random.normal(20.0, 0.2),
        defect_rate=defect,
        failure_type='Scratch',
        trigger='mechanical_contact',
        lots_since_pm=88
    ))

# 데이터프레임으로 만들기
df_new = pd.DataFrame(rows)

# 기존 데이터랑 합치기
df_original = pd.read_csv('data/semiconductor_dummy_data.csv')
df_combined = pd.concat([df_original, df_new], ignore_index=True)
df_combined = df_combined.sort_values('timestamp').reset_index(drop=True)

# 저장
df_combined.to_csv('data/semiconductor_dummy_data_v2.csv', index=False)

print(f"기존 데이터: {len(df_original)}행")
print(f"추가 데이터: {len(df_new)}행")
print(f"최종 데이터: {len(df_combined)}행")
print()
print("추가된 클래스:")
print(df_new['failure_type'].value_counts())