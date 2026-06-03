import pandas as pd

df = pd.read_csv('data/semiconductor_final_data.csv')
normal = df[df['scenario_type'] == 'normal']
sensors = ['rf_power', 'pressure', 'chuck_temp_center', 'chuck_temp_edge', 'gas_flow_cl2', 'gas_flow_ar']

for ch in sorted(df['chamber_id'].unique()):
    ch_normal = normal[normal['chamber_id'] == ch]
    print(f'\n{ch} (정상 샘플 수: {len(ch_normal)})')
    for s in sensors:
        if s in ch_normal.columns:
            print(f'  {s}: mean={ch_normal[s].mean():.2f}, std={ch_normal[s].std():.2f}')
