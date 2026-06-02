import pandas as pd

sensor = pd.read_csv('data/semiconductor_final_data.csv')
wafer = pd.read_csv('data/wafer_map_metadata.csv')

# 중복 제거
sensor_clean = sensor.drop_duplicates(subset=['timestamp','chamber_id','wafer_id'])
wafer_clean = wafer.drop_duplicates(subset=['timestamp','chamber_id','wafer_id'])

# 저장
sensor_clean.to_csv('data/semiconductor_final_data.csv', index=False)
wafer_clean.to_csv('data/wafer_map_metadata.csv', index=False)

# 매칭 확인
merged = pd.merge(sensor_clean, wafer_clean, on=['timestamp','chamber_id','wafer_id'])

print(f'센서 데이터: {len(sensor_clean):,}행')
print(f'웨이퍼 맵:   {len(wafer_clean):,}행')
print(f'매칭 결과:   {len(merged):,}행')
print(f'\n클래스 분포:')
print(merged['failure_type_x'].value_counts())