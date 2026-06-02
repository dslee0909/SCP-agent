import numpy as np

# ─────────────────────────────────────────
# 챔버별 정상 기준값 (SECOM 기반)
# ─────────────────────────────────────────
CHAMBER_NORMAL = {
    'CH-01': {
        'rf_power':           {'mean': 150.0, 'std': 1.2},
        'pressure':           {'mean': 10.0,  'std': 0.1},
        'chuck_temp_center':  {'mean': 20.0,  'std': 0.3},
        'chuck_temp_edge':    {'mean': 20.0,  'std': 0.3},
        'gas_flow_cl2':       {'mean': 50.5,  'std': 0.8},
        'gas_flow_ar':        {'mean': 20.0,  'std': 0.2},
    },
    'CH-02': {
        'rf_power':           {'mean': 149.0, 'std': 1.1},
        'pressure':           {'mean': 9.9,   'std': 0.1},
        'chuck_temp_center':  {'mean': 20.2,  'std': 0.3},
        'chuck_temp_edge':    {'mean': 20.1,  'std': 0.3},
        'gas_flow_cl2':       {'mean': 50.8,  'std': 0.8},
        'gas_flow_ar':        {'mean': 20.1,  'std': 0.2},
    },
    'CH-03': {
        'rf_power':           {'mean': 150.5, 'std': 1.3},
        'pressure':           {'mean': 10.1,  'std': 0.1},
        'chuck_temp_center':  {'mean': 19.8,  'std': 0.3},
        'chuck_temp_edge':    {'mean': 19.9,  'std': 0.3},
        'gas_flow_cl2':       {'mean': 50.2,  'std': 0.8},
        'gas_flow_ar':        {'mean': 19.9,  'std': 0.2},
    },
    'CH-04': {
        'rf_power':           {'mean': 150.2, 'std': 1.2},
        'pressure':           {'mean': 10.0,  'std': 0.1},
        'chuck_temp_center':  {'mean': 20.1,  'std': 0.3},
        'chuck_temp_edge':    {'mean': 20.0,  'std': 0.3},
        'gas_flow_cl2':       {'mean': 50.6,  'std': 0.8},
        'gas_flow_ar':        {'mean': 20.0,  'std': 0.2},
    },
    'CH-05': {
        'rf_power':           {'mean': 149.5, 'std': 1.1},
        'pressure':           {'mean': 9.8,   'std': 0.1},
        'chuck_temp_center':  {'mean': 20.3,  'std': 0.3},
        'chuck_temp_edge':    {'mean': 20.2,  'std': 0.3},
        'gas_flow_cl2':       {'mean': 50.4,  'std': 0.8},
        'gas_flow_ar':        {'mean': 20.2,  'std': 0.2},
    },
    'CH-06': {
        'rf_power':           {'mean': 150.8, 'std': 1.2},
        'pressure':           {'mean': 10.2,  'std': 0.1},
        'chuck_temp_center':  {'mean': 19.9,  'std': 0.3},
        'chuck_temp_edge':    {'mean': 19.8,  'std': 0.3},
        'gas_flow_cl2':       {'mean': 50.3,  'std': 0.8},
        'gas_flow_ar':        {'mean': 19.8,  'std': 0.2},
    },
}

# ─────────────────────────────────────────
# 불량 클래스별 센서 이상 패턴 (논문 기반)
# ─────────────────────────────────────────
DEFECT_PATTERNS = {
    'Edge-Ring': {
        'rf_power':          {'drift': 12.0, 'std_mult': 2.0},
        'pressure':          {'drift': 0.0,  'std_mult': 1.0},
        'chuck_temp_center': {'drift': 0.0,  'std_mult': 1.0},
        'chuck_temp_edge':   {'drift': 0.0,  'std_mult': 1.0},
        'gas_flow_cl2':      {'drift': 0.0,  'std_mult': 1.0},
        'gas_flow_ar':       {'drift': 0.0,  'std_mult': 1.0},
        'defect_rate':       {'min': 0.08, 'max': 0.20},
        'trigger':           'rf_drift',
    },
    'Edge-Loc': {
        'rf_power':          {'drift': 0.0,  'std_mult': 1.0},
        'pressure':          {'drift': 0.0,  'std_mult': 1.0},
        'chuck_temp_center': {'drift': 0.0,  'std_mult': 1.0},
        'chuck_temp_edge':   {'drift': 3.5,  'std_mult': 2.5},
        'gas_flow_cl2':      {'drift': 0.0,  'std_mult': 1.0},
        'gas_flow_ar':       {'drift': 0.0,  'std_mult': 1.0},
        'defect_rate':       {'min': 0.06, 'max': 0.16},
        'trigger':           'temp_imbalance',
    },
    'Loc. Cluster': {
        'rf_power':          {'drift': 0.0,  'std_mult': 1.0},
        'pressure':          {'drift': -1.5, 'std_mult': 2.0},
        'chuck_temp_center': {'drift': 0.0,  'std_mult': 1.0},
        'chuck_temp_edge':   {'drift': 0.0,  'std_mult': 1.0},
        'gas_flow_cl2':      {'drift': 0.0,  'std_mult': 1.0},
        'gas_flow_ar':       {'drift': 0.0,  'std_mult': 1.0},
        'defect_rate':       {'min': 0.07, 'max': 0.18},
        'trigger':           'pressure_spike',
    },
    'Donut': {
        'rf_power':          {'drift': 0.0,   'std_mult': 1.0},
        'pressure':          {'drift': 0.0,   'std_mult': 1.0},
        'chuck_temp_center': {'drift': 0.0,   'std_mult': 1.0},
        'chuck_temp_edge':   {'drift': 0.0,   'std_mult': 1.0},
        'gas_flow_cl2':      {'drift': -6.0,  'std_mult': 1.5},
        'gas_flow_ar':       {'drift': 0.0,   'std_mult': 1.0},
        'defect_rate':       {'min': 0.07, 'max': 0.16},
        'trigger':           'gas_flow_low',
    },
    'Center': {
        'rf_power':          {'drift': 0.0,   'std_mult': 1.0},
        'pressure':          {'drift': 0.0,   'std_mult': 1.0},
        'chuck_temp_center': {'drift': 0.0,   'std_mult': 1.0},
        'chuck_temp_edge':   {'drift': 0.0,   'std_mult': 1.0},
        'gas_flow_cl2':      {'drift': -10.0, 'std_mult': 2.0},
        'gas_flow_ar':       {'drift': 0.0,   'std_mult': 1.0},
        'defect_rate':       {'min': 0.08, 'max': 0.18},
        'trigger':           'gas_flow_low',
    },
    'Near-full': {
        'rf_power':          {'drift': 12.0,  'std_mult': 2.5},
        'pressure':          {'drift': -1.2,  'std_mult': 2.0},
        'chuck_temp_center': {'drift': 0.0,   'std_mult': 1.0},
        'chuck_temp_edge':   {'drift': 0.0,   'std_mult': 1.0},
        'gas_flow_cl2':      {'drift': -6.0,  'std_mult': 2.0},
        'gas_flow_ar':       {'drift': 0.0,   'std_mult': 1.0},
        'defect_rate':       {'min': 0.25, 'max': 0.45},
        'trigger':           'multi_sensor_fault',
    },
    'Random': {
        'rf_power':          {'drift': 5.0,   'std_mult': 2.0},
        'pressure':          {'drift': -0.8,  'std_mult': 1.5},
        'chuck_temp_center': {'drift': 0.0,   'std_mult': 1.0},
        'chuck_temp_edge':   {'drift': 0.0,   'std_mult': 1.0},
        'gas_flow_cl2':      {'drift': -3.0,  'std_mult': 1.5},
        'gas_flow_ar':       {'drift': 0.0,   'std_mult': 1.0},
        'defect_rate':       {'min': 0.06, 'max': 0.14},
        'trigger':           'multi_sensor_fault',
    },
    'Scratch': {
        'rf_power':          {'drift': 0.0,  'std_mult': 1.0},
        'pressure':          {'drift': 0.0,  'std_mult': 1.0},
        'chuck_temp_center': {'drift': 0.0,  'std_mult': 1.0},
        'chuck_temp_edge':   {'drift': 0.0,  'std_mult': 1.0},
        'gas_flow_cl2':      {'drift': 0.0,  'std_mult': 1.0},
        'gas_flow_ar':       {'drift': 0.0,  'std_mult': 1.0},
        'defect_rate':       {'min': 0.05, 'max': 0.12},
        'trigger':           'mechanical_contact',
    },
}

# ─────────────────────────────────────────
# 시나리오별 설정
# ─────────────────────────────────────────
SCENARIOS = {
    # 1. 빠른 악화 (3~4시간)
    'fast_degradation': {
        'duration_hours': 4,
        'description': 'RF 전력 급등으로 인한 빠른 불량 발생',
        'defect_sequence': ['none', 'none', 'Edge-Ring'],
        'ratio': [0.3, 0.3, 0.4],
    },
    # 2. 중간 악화 (1~2일)
    'medium_degradation': {
        'duration_hours': 36,
        'description': '온도 불균일 심화로 인한 중간 속도 불량',
        'defect_sequence': ['none', 'Edge-Loc', 'Edge-Loc'],
        'ratio': [0.4, 0.3, 0.3],
    },
    # 3. 느린 악화 (7~14일)
    'slow_degradation': {
        'duration_hours': 240,
        'description': '가스량 점진적 감소로 인한 느린 불량 심화',
        'defect_sequence': ['none', 'Donut', 'Center', 'Near-full'],
        'ratio': [0.4, 0.2, 0.2, 0.2],
    },
    # 4. 복합 원인
    'complex_fault': {
        'duration_hours': 24,
        'description': 'RF + 가스 동시 이상으로 인한 복합 불량',
        'defect_sequence': ['none', 'Random', 'Loc. Cluster', 'Near-full'],
        'ratio': [0.2, 0.3, 0.3, 0.2],
    },
   # 5. 간헐적 이상
    'intermittent_fault': {
        'duration_hours': 72,
        'description': 'RF Matcher 불안정으로 인한 간헐적 이상',
        'defect_sequence': ['none', 'Scratch', 'none', 'Scratch', 'none'],
        'ratio': [0.2, 0.25, 0.1, 0.25, 0.2],
    },
    # 6. 정비 후 재발
    'recurrence_after_pm': {
        'duration_hours': 48,
        'description': '정비 후 같은 문제 재발',
        'defect_sequence': ['none', 'Loc. Cluster', 'none', 'Loc. Cluster'],
        'ratio': [0.2, 0.3, 0.2, 0.3],
    },
    # 7. HVAC 이상
    'hvac_fault': {
        'duration_hours': 12,
        'description': '클린룸 온습도 조절 장치 이상 (전 챔버 동시 영향)',
        'defect_sequence': ['none', 'Edge-Loc'],
        'ratio': [0.4, 0.6],
        'all_chambers': True,
    },
}

# ─────────────────────────────────────────
# 열화 공식 (lots_since_pm 기반)
# 정비 후 작업 횟수가 올라갈수록 노이즈 증가
# ─────────────────────────────────────────
def degradation_factor(lots_since_pm, max_lots=100):
    return 1.0 + (lots_since_pm / max_lots) * 1.5

# ─────────────────────────────────────────
# 클러스터 구성
# ─────────────────────────────────────────
CLUSTERS = {
    'ETCH-A': ['CH-01', 'CH-02', 'CH-03'],
    'ETCH-B': ['CH-04', 'CH-05', 'CH-06'],
}