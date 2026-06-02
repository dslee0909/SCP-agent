import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from scenario_config import (
    CHAMBER_NORMAL, DEFECT_PATTERNS, SCENARIOS,
    CLUSTERS, degradation_factor
)

np.random.seed(42)

# ─────────────────────────────────────────
# 기본 설정
# ─────────────────────────────────────────
START_DATE = datetime(2026, 1, 1, 8, 0, 0)
TOTAL_DAYS = 60
INTERVAL_MIN = 2
WAFERS_PER_LOT = 25
LOT_INTERVAL_HOURS = 3

def make_sensor_value(chamber_id, sensor, defect_type, progress, lots_since_pm):
    normal = CHAMBER_NORMAL[chamber_id][sensor]
    base_mean = normal['mean']
    base_std = normal['std']

    deg = degradation_factor(lots_since_pm)

    if defect_type == 'none':
        value = np.random.normal(base_mean, base_std * deg)
    else:
        pattern = DEFECT_PATTERNS[defect_type]
        drift = pattern[sensor]['drift'] * progress
        std_mult = pattern[sensor]['std_mult']
        value = np.random.normal(
            base_mean + drift,
            base_std * std_mult * deg
        )
    return round(value, 3)

def make_defect_rate(defect_type, progress, lots_since_pm):
    deg = degradation_factor(lots_since_pm)
    if defect_type == 'none':
        base = np.random.uniform(0.01, 0.07)
        return round(base * deg, 4)
    else:
        pattern = DEFECT_PATTERNS[defect_type]
        min_r = pattern['defect_rate']['min']
        max_r = pattern['defect_rate']['max']
        rate = np.random.uniform(min_r, max_r) * progress * deg
        return round(min(rate, 0.99), 4)

def make_row(timestamp, lot_id, wafer_id, chamber_id, cluster_id,
             day, defect_type, progress, lots_since_pm, scenario_type):

    sensors = {}
    for sensor in ['rf_power', 'pressure', 'chuck_temp_center',
                   'chuck_temp_edge', 'gas_flow_cl2', 'gas_flow_ar']:
        sensors[sensor] = make_sensor_value(
            chamber_id, sensor, defect_type, progress, lots_since_pm
        )

    trigger = 'normal' if defect_type == 'none' \
        else DEFECT_PATTERNS[defect_type]['trigger']

    return {
        'timestamp':         timestamp.strftime('%Y-%m-%d %H:%M:%S'),
        'lot_id':            lot_id,
        'wafer_id':          wafer_id,
        'chamber_id':        chamber_id,
        'cluster_id':        cluster_id,
        'process_step':      'ETCH',
        'day':               day,
        'rf_power':          sensors['rf_power'],
        'pressure':          sensors['pressure'],
        'chuck_temp_center': sensors['chuck_temp_center'],
        'chuck_temp_edge':   sensors['chuck_temp_edge'],
        'gas_flow_cl2':      sensors['gas_flow_cl2'],
        'gas_flow_ar':       sensors['gas_flow_ar'],
        'defect_rate':       make_defect_rate(defect_type, progress, lots_since_pm),
        'failure_type':      defect_type,
        'trigger':           trigger,
        'event_type':        'normal' if defect_type == 'none' else 'anomaly',
        'lots_since_pm':     lots_since_pm,
        'scenario_type':     scenario_type,
    }

def get_defect_type(scenario_key, progress):
    if scenario_key == 'normal':
        return 'none'
    scenario = SCENARIOS[scenario_key]
    sequence = scenario['defect_sequence']
    ratio = scenario['ratio']
    cumsum = np.cumsum(ratio)
    for i, threshold in enumerate(cumsum):
        if progress <= threshold:
            return sequence[i]
    return sequence[-1]

# ─────────────────────────────────────────
# 메인 데이터 생성
# ─────────────────────────────────────────
rows = []
lot_num = 0
lots_since_pm = {ch: 0 for ch in
                 ['CH-01','CH-02','CH-03','CH-04','CH-05','CH-06']}
pm_interval = 80  # 80 lot마다 정비

# 60일치 시나리오 배정
# 각 채널별로 시나리오를 날짜에 맞게 배정
channel_scenarios = {
    'CH-01': [
        (1,  8,   'slow_degradation'),
        (9,  10,  'fast_degradation'),
        (11, 15,  'normal'),
        (16, 18,  'intermittent_fault'),
        (19, 25,  'slow_degradation'),
        (26, 27,  'fast_degradation'),
        (28, 35,  'recurrence_after_pm'),
        (36, 45,  'slow_degradation'),
        (46, 47,  'complex_fault'),
        (48, 60,  'slow_degradation'),
    ],
    'CH-02': [
        (1,  5,   'normal'),
        (6,  8,   'fast_degradation'),
        (9,  20,  'medium_degradation'),
        (21, 23,  'intermittent_fault'),
        (24, 30,  'normal'),
        (31, 33,  'complex_fault'),
        (34, 45,  'slow_degradation'),
        (46, 48,  'fast_degradation'),
        (49, 60,  'slow_degradation'),
    ],
    'CH-03': [
        (1,  8,   'normal'),
        (9,  11,  'fast_degradation'),
        (12, 22,  'medium_degradation'),
        (23, 25,  'intermittent_fault'),
        (26, 30,  'normal'),
        (31, 31,  'hvac_fault'),
        (32, 42,  'slow_degradation'),
        (43, 45,  'fast_degradation'),
        (46, 60,  'slow_degradation'),
    ],
    'CH-04': [
        (1,  6,   'normal'),
        (7,  9,   'fast_degradation'),
        (10, 22,  'slow_degradation'),
        (23, 25,  'intermittent_fault'),
        (26, 30,  'normal'),
        (31, 31,  'hvac_fault'),
        (32, 42,  'medium_degradation'),
        (43, 50,  'complex_fault'),
        (51, 60,  'slow_degradation'),
    ],
    'CH-05': [
        (1,  4,   'normal'),
        (5,  7,   'fast_degradation'),
        (8,  18,  'medium_degradation'),
        (19, 25,  'intermittent_fault'),
        (26, 35,  'normal'),
        (36, 38,  'complex_fault'),
        (39, 48,  'slow_degradation'),
        (49, 51,  'fast_degradation'),
        (52, 60,  'slow_degradation'),
    ],
    'CH-06': [
        (1,  10,  'normal'),
        (11, 13,  'fast_degradation'),
        (14, 25,  'slow_degradation'),
        (26, 28,  'intermittent_fault'),
        (29, 30,  'normal'),
        (31, 31,  'hvac_fault'),
        (32, 42,  'recurrence_after_pm'),
        (43, 50,  'complex_fault'),
        (51, 60,  'slow_degradation'),
    ],
}

def get_scenario_for_day(chamber_id, day):
    for start, end, scenario in channel_scenarios[chamber_id]:
        if start <= day <= end:
            return scenario
    return 'normal'

def get_progress(day, start_day, end_day):
    total = max(end_day - start_day, 1)
    elapsed = day - start_day
    return min(elapsed / total, 1.0)

print("데이터 생성 시작...")

for day in range(1, TOTAL_DAYS + 1):
    for cluster_id, chambers in CLUSTERS.items():
        for chamber_id in chambers:
            scenario_key = get_scenario_for_day(chamber_id, day)

            # 해당 날짜의 시나리오 시작/끝 찾기
            start_day, end_day = day, day
            for s, e, sc in channel_scenarios[chamber_id]:
                if sc == scenario_key and s <= day <= e:
                    start_day, end_day = s, e
                    break

            # 하루 3개 lot 처리
            for lot_offset in range(3):
                lot_id = f'LOT-{lot_num:04d}'
                lot_time = START_DATE + timedelta(
                    days=day-1,
                    hours=lot_offset * LOT_INTERVAL_HOURS
                )

                # 정비 여부 확인
                if lots_since_pm[chamber_id] >= pm_interval:
                    lots_since_pm[chamber_id] = 0

                progress = get_progress(day, start_day, end_day)

                # HVAC 시나리오면 같은 클러스터 전체 영향
                if scenario_key == 'hvac_fault':
                    defect_type = get_defect_type(scenario_key, progress)
                else:
                    defect_type = get_defect_type(scenario_key, progress)

                # 웨이퍼 25장 생성
                for w in range(1, WAFERS_PER_LOT + 1):
                    wafer_time = lot_time + timedelta(minutes=(w-1) * INTERVAL_MIN)
                    wafer_id = f'{lot_id}-W{w:02d}'

                    row = make_row(
                        timestamp=wafer_time,
                        lot_id=lot_id,
                        wafer_id=wafer_id,
                        chamber_id=chamber_id,
                        cluster_id=cluster_id,
                        day=day,
                        defect_type=defect_type,
                        progress=progress,
                        lots_since_pm=lots_since_pm[chamber_id],
                        scenario_type=scenario_key,
                    )
                    rows.append(row)

                lots_since_pm[chamber_id] += 1
                lot_num += 1

    if day % 10 == 0:
        print(f"  {day}일 완료...")

# ─────────────────────────────────────────
# 저장
# ─────────────────────────────────────────
df = pd.DataFrame(rows)
df = df.sort_values('timestamp').reset_index(drop=True)
df.to_csv('data/semiconductor_final_data.csv', index=False)

print(f"\n완료!")
print(f"총 데이터: {len(df):,}행")
print(f"\n클래스 분포:")
print(df['failure_type'].value_counts())
print(f"\n시나리오 분포:")
print(df['scenario_type'].value_counts())
print(f"\n챔버별 데이터:")
print(df['chamber_id'].value_counts().sort_index())