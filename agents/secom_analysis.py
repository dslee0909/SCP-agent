import pandas as pd
import numpy as np

# secom 데이터 읽기
secom = pd.read_csv('data/secom.data', sep=' ', header=None)
labels = pd.read_csv('data/secom_labels.data', sep=' ', header=None)

print(f"데이터 크기: {secom.shape[0]}행 x {secom.shape[1]}열")
print(f"정상 개수: {(labels[0] == -1).sum()}")
print(f"불량 개수: {(labels[0] == 1).sum()}")
print()
print("센서 수치 샘플 (첫 5개 센서):")
print(secom.iloc[:5, :5])