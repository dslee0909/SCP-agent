import pandas as pd
import numpy as np

secom = pd.read_csv('data/secom.data', sep=' ', header=None)
labels = pd.read_csv('data/secom_labels.data', sep=' ', header=None)

secom = secom.fillna(secom.median())

normal = secom[labels[0] == -1]
abnormal = secom[labels[0] == 1]

stats_normal = pd.DataFrame({
    'mean': normal.mean(),
    'std': normal.std(),
    'min': normal.min(),
    'max': normal.max()
})

stats_abnormal = pd.DataFrame({
    'mean': abnormal.mean(),
    'std': abnormal.std(),
    'min': abnormal.min(),
    'max': abnormal.max()
})

# 정상 vs 불량 차이가 큰 센서 찾기
diff = (stats_abnormal['mean'] - stats_normal['mean']).abs()
diff_ratio = diff / (stats_normal['std'] + 0.0001)

top_sensors = diff_ratio.nlargest(20)

print("=== 정상 vs 불량 차이가 큰 센서 Top 20 ===\n")
for idx, score in top_sensors.items():
    n_mean = stats_normal.loc[idx, 'mean']
    a_mean = stats_abnormal.loc[idx, 'mean']
    n_std = stats_normal.loc[idx, 'std']
    print(f"센서 #{idx}: 정상평균={n_mean:.2f} / 불량평균={a_mean:.2f} / 정상std={n_std:.2f} / 차이점수={score:.2f}")