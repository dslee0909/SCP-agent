import pandas as pd
import numpy as np

np.random.seed(42)

df = pd.read_csv('data/semiconductor_final_data.csv')

print("=== 조정 전 클래스 분포 ===")
print(df['failure_type'].value_counts())

sensor_cols = ['rf_power', 'pressure', 'chuck_temp_center',
               'chuck_temp_edge', 'gas_flow_cl2', 'gas_flow_ar',
               'defect_rate']

# 목표 개수
TARGET_NONE = 4000
TARGET_OTHER = 1500
TARGET_UPPER = 1500  # Near-full, Donut, Center, Edge-Loc 줄이기

augmented = []

for cls in df['failure_type'].unique():
    cls_df = df[df['failure_type'] == cls].copy()
    current = len(cls_df)

    if cls == 'none':
        target = TARGET_NONE
    else:
        target = TARGET_OTHER

    if current >= target:
        continue

    needed = target - current
    print(f"{cls}: {current}개 → {target}개 ({needed}개 증강)")

    for _ in range(needed):
        sample1 = cls_df.sample(1).iloc[0]
        sample2 = cls_df.sample(1).iloc[0]
        alpha = np.random.random()
        new_row = sample1.copy()

        for col in sensor_cols:
            new_row[col] = round(
                alpha * sample1[col] + (1 - alpha) * sample2[col], 4
            )

        new_row['wafer_id'] = f"AUG-{cls[:3]}-{_:04d}"
        augmented.append(new_row)

# none 줄이기
none_df = df[df['failure_type'] == 'none']
none_sampled = none_df.sample(n=TARGET_NONE, random_state=42)
df_no_none = df[df['failure_type'] != 'none']
df = pd.concat([df_no_none, none_sampled], ignore_index=True)

# 많은 클래스 줄이기
upper_classes = ['Near-full', 'Donut', 'Center', 'Edge-Loc']
dfs = []
for cls in df['failure_type'].unique():
    cls_df = df[df['failure_type'] == cls]
    if cls in upper_classes and len(cls_df) > TARGET_UPPER:
        cls_df = cls_df.sample(n=TARGET_UPPER, random_state=42)
    dfs.append(cls_df)
df = pd.concat(dfs, ignore_index=True)

# 증강 데이터 합치기
if augmented:
    df_aug = pd.DataFrame(augmented)
    df_final = pd.concat([df, df_aug], ignore_index=True)
else:
    df_final = df.copy()

df_final = df_final.sort_values('timestamp').reset_index(drop=True)
df_final.to_csv('data/semiconductor_final_data.csv', index=False)

print("\n=== 최종 클래스 분포 ===")
print(df_final['failure_type'].value_counts())
print(f"\n총 데이터: {len(df_final):,}행")