import numpy as np
import pandas as pd
import os
from pathlib import Path

np.random.seed(42)

WAFER_SIZE = 26
CENTER = (13, 13)
RADIUS = 11

def get_wafer_mask():
    mask = np.zeros((WAFER_SIZE, WAFER_SIZE), dtype=bool)
    for i in range(WAFER_SIZE):
        for j in range(WAFER_SIZE):
            if (i - CENTER[0])**2 + (j - CENTER[1])**2 <= RADIUS**2:
                mask[i][j] = True
    return mask

MASK = get_wafer_mask()

def generate_map(failure_type, defect_rate, progress=1.0):
    wafer = np.full((WAFER_SIZE, WAFER_SIZE), 2)  # 2 = 미검사
    wafer[MASK] = 0  # 검사 영역 = 정상

    dr = defect_rate * progress

    if failure_type == 'none':
        for i in range(WAFER_SIZE):
            for j in range(WAFER_SIZE):
                if MASK[i][j] and np.random.random() < dr * 0.3:
                    wafer[i][j] = 1

    elif failure_type == 'Edge-Ring':
        inner_r = RADIUS * 0.72
        for i in range(WAFER_SIZE):
            for j in range(WAFER_SIZE):
                if not MASK[i][j]: continue
                dist = np.sqrt((i-CENTER[0])**2 + (j-CENTER[1])**2)
                prob = dr * 2.5 if dist >= inner_r else dr * 0.05
                if np.random.random() < prob:
                    wafer[i][j] = 1

    elif failure_type == 'Edge-Loc':
        angle = np.random.uniform(0, 2*np.pi)
        for i in range(WAFER_SIZE):
            for j in range(WAFER_SIZE):
                if not MASK[i][j]: continue
                dist = np.sqrt((i-CENTER[0])**2 + (j-CENTER[1])**2)
                pixel_angle = np.arctan2(j-CENTER[1], i-CENTER[0])
                angle_diff = abs(pixel_angle - angle)
                if angle_diff > np.pi:
                    angle_diff = 2*np.pi - angle_diff
                prob = dr * 3.0 if (dist >= RADIUS*0.70 and angle_diff < np.pi/3) else dr * 0.05
                if np.random.random() < prob:
                    wafer[i][j] = 1

    elif failure_type == 'Loc. Cluster':
        cx = np.random.randint(CENTER[0]-6, CENTER[0]+6)
        cy = np.random.randint(CENTER[1]-6, CENTER[1]+6)
        for i in range(WAFER_SIZE):
            for j in range(WAFER_SIZE):
                if not MASK[i][j]: continue
                dist = np.sqrt((i-cx)**2 + (j-cy)**2)
                prob = dr * 3.5 if dist <= 4 else dr * 0.05
                if np.random.random() < prob:
                    wafer[i][j] = 1

    elif failure_type == 'Donut':
        inner_r = RADIUS * 0.30
        outer_r = RADIUS * 0.75
        for i in range(WAFER_SIZE):
            for j in range(WAFER_SIZE):
                if not MASK[i][j]: continue
                dist = np.sqrt((i-CENTER[0])**2 + (j-CENTER[1])**2)
                prob = dr * 2.5 if inner_r <= dist <= outer_r else dr * 0.08
                if np.random.random() < prob:
                    wafer[i][j] = 1

    elif failure_type == 'Center':
        center_r = RADIUS * 0.35
        for i in range(WAFER_SIZE):
            for j in range(WAFER_SIZE):
                if not MASK[i][j]: continue
                dist = np.sqrt((i-CENTER[0])**2 + (j-CENTER[1])**2)
                prob = dr * 3.5 if dist <= center_r else dr * 0.05
                if np.random.random() < prob:
                    wafer[i][j] = 1

    elif failure_type == 'Near-full':
        for i in range(WAFER_SIZE):
            for j in range(WAFER_SIZE):
                if not MASK[i][j]: continue
                if np.random.random() < dr:
                    wafer[i][j] = 1

    elif failure_type == 'Random':
        for i in range(WAFER_SIZE):
            for j in range(WAFER_SIZE):
                if not MASK[i][j]: continue
                if np.random.random() < dr * 1.2:
                    wafer[i][j] = 1

    elif failure_type == 'Scratch':
        angle = np.random.uniform(0, np.pi)
        for i in range(WAFER_SIZE):
            for j in range(WAFER_SIZE):
                if not MASK[i][j]: continue
                dist_to_line = abs(
                    (j-CENTER[1]) * np.cos(angle) -
                    (i-CENTER[0]) * np.sin(angle)
                )
                prob = min(dr * 6.0, 0.95) if dist_to_line <= 1.5 else dr * 0.03
                if np.random.random() < prob:
                    wafer[i][j] = 1

    return wafer

# ─────────────────────────────────────────
# 메인 생성
# ─────────────────────────────────────────
print("센서 데이터 로드 중...")
df = pd.read_csv('data/semiconductor_final_data.csv')

maps_dir = Path('data/wafer_maps')
maps_dir.mkdir(exist_ok=True)

metadata = []
total = len(df)

print(f"웨이퍼 맵 생성 시작: 총 {total:,}개")

for idx, row in df.iterrows():
    wafer_map = generate_map(
        failure_type=row['failure_type'],
        defect_rate=row['defect_rate'],
        progress=1.0
    )

    map_filename = f"{row['wafer_id']}.npy"
    np.save(maps_dir / map_filename, wafer_map)

    metadata.append({
        'timestamp':    row['timestamp'],
        'lot_id':       row['lot_id'],
        'wafer_id':     row['wafer_id'],
        'chamber_id':   row['chamber_id'],
        'cluster_id':   row['cluster_id'],
        'day':          row['day'],
        'failure_type': row['failure_type'],
        'defect_rate':  row['defect_rate'],
        'scenario_type':row['scenario_type'],
        'lots_since_pm':row['lots_since_pm'],
        'map_file':     f"data/wafer_maps/{map_filename}",
    })

    if (idx + 1) % 2000 == 0:
        print(f"  {idx+1:,} / {total:,} 완료...")

metadata_df = pd.DataFrame(metadata)
metadata_df.to_csv('data/wafer_map_metadata.csv', index=False)

print(f"\n완료!")
print(f"웨이퍼 맵: {total:,}개 → data/wafer_maps/")
print(f"메타데이터: data/wafer_map_metadata.csv")
print(f"\n클래스 분포:")
print(metadata_df['failure_type'].value_counts())

# 샘플 확인
print(f"\n샘플 확인 (Edge-Ring 첫 번째):")
sample = metadata_df[metadata_df['failure_type']=='Edge-Ring'].iloc[0]
sample_map = np.load(sample['map_file'])
print(f"타임스탬프: {sample['timestamp']}")
print(f"챔버: {sample['chamber_id']}")
print(f"불량률: {sample['defect_rate']}")
print(f"맵 크기: {sample_map.shape}")
print(f"정상(0): {(sample_map==0).sum()}, 불량(1): {(sample_map==1).sum()}, 미검사(2): {(sample_map==2).sum()}")