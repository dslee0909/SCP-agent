import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from pathlib import Path

# ─────────────────────────────────────────
# CNN 모델 구조 (wafer_cnn_model_v2.pth와 동일하게)
# ─────────────────────────────────────────
class WaferCNN(nn.Module):
    def __init__(self, num_classes=9):
        super(WaferCNN, self).__init__()
        self.conv1 = nn.Conv2d(1, 32, kernel_size=3, padding=1)
        self.conv2 = nn.Conv2d(32, 64, kernel_size=3, padding=1)
        self.conv3 = nn.Conv2d(64, 128, kernel_size=3, padding=1)
        self.pool = nn.MaxPool2d(2, 2)
        self.dropout = nn.Dropout(0.5)
        self.fc1 = nn.Linear(128 * 3 * 3, 256)
        self.fc2 = nn.Linear(256, num_classes)

    def forward(self, x):
        x = self.pool(F.relu(self.conv1(x)))
        x = self.pool(F.relu(self.conv2(x)))
        x = self.pool(F.relu(self.conv3(x)))
        x = x.view(x.size(0), -1)
        x = self.dropout(F.relu(self.fc1(x)))
        x = self.fc2(x)
        return x

# ─────────────────────────────────────────
# 클래스 정의
# ─────────────────────────────────────────
CLASSES = [
    'Center', 'Donut', 'Edge-Loc', 'Edge-Ring',
    'Loc', 'Near-full', 'Random', 'Scratch', 'none'
]

CLASS_MAP = {
    'Center':    'Center',
    'Donut':     'Donut',
    'Edge-Loc':  'Edge-Loc',
    'Edge-Ring': 'Edge-Ring',
    'Loc':       'Loc. Cluster',
    'Near-full': 'Near-full',
    'Random':    'Random',
    'Scratch':   'Scratch',
    'none':      'none',
}

def load_model(model_path='models/wafer_cnn_model_v2.pth'):
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    model = WaferCNN(num_classes=9)
    
    try:
        state_dict = torch.load(model_path, map_location=device)
        model.load_state_dict(state_dict)
        model.eval()
        print(f"모델 로드 완료: {model_path}")
        print(f"디바이스: {device}")
        return model, device
    except Exception as e:
        print(f"모델 로드 실패: {e}")
        print("→ 더미 모델로 대체합니다")
        return None, device

def preprocess_map(wafer_map):
    # 0(정상), 1(불량), 2(미검사) → 정규화
    processed = wafer_map.astype(np.float32)
    processed = processed / 2.0  # 0~1 범위로
    
    # 26x26 → 64x64로 리사이즈 (CNN 입력 크기)
    from PIL import Image
    img = Image.fromarray((processed * 255).astype(np.uint8))
    img = img.resize((64, 64), Image.NEAREST)
    processed = np.array(img).astype(np.float32) / 255.0
    
    # (64, 64) → (1, 1, 64, 64) 텐서
    tensor = torch.FloatTensor(processed).unsqueeze(0).unsqueeze(0)
    return tensor

def classify_wafer_map(wafer_map, model, device):
    if model is None:
        # 더미 모델: 맵에서 불량 비율로 클래스 추정
        valid = wafer_map[wafer_map != 2]
        defect_ratio = (valid == 1).sum() / len(valid) if len(valid) > 0 else 0
        
        if defect_ratio < 0.03:
            pred_class = 'none'
            confidence = 0.90
        elif defect_ratio > 0.40:
            pred_class = 'Near-full'
            confidence = 0.85
        else:
            pred_class = 'Random'
            confidence = 0.60

        return {
            'defect_class': CLASS_MAP.get(pred_class, pred_class),
            'confidence': confidence,
            'top2_class': 'none',
            'top2_confidence': 0.10,
            'all_probs': {},
            'defect_ratio': round(float(defect_ratio), 4),
            'model_used': 'dummy'
        }

    tensor = preprocess_map(wafer_map).to(device)

    with torch.no_grad():
        outputs = model(tensor)
        probs = F.softmax(outputs, dim=1).cpu().numpy()[0]

    top2_idx = np.argsort(probs)[::-1][:2]
    pred_class = CLASSES[top2_idx[0]]
    confidence = float(probs[top2_idx[0]])
    top2_class = CLASSES[top2_idx[1]]
    top2_confidence = float(probs[top2_idx[1]])

    valid = wafer_map[wafer_map != 2]
    defect_ratio = (valid == 1).sum() / len(valid) if len(valid) > 0 else 0

    return {
        'defect_class': CLASS_MAP.get(pred_class, pred_class),
        'confidence': round(confidence, 4),
        'top2_class': CLASS_MAP.get(top2_class, top2_class),
        'top2_confidence': round(top2_confidence, 4),
        'all_probs': {CLASSES[i]: round(float(probs[i]), 4) for i in range(len(CLASSES))},
        'defect_ratio': round(float(defect_ratio), 4),
        'model_used': 'cnn'
    }

def analyze_wafer(wafer_id, map_file, model, device, timestamp=None, chamber_id=None):
    wafer_map = np.load(map_file)
    result = classify_wafer_map(wafer_map, model, device)

    return {
        'wafer_id':    wafer_id,
        'timestamp':   timestamp,
        'chamber_id':  chamber_id,
        'map_file':    str(map_file),
        **result
    }

# ─────────────────────────────────────────
# 테스트
# ─────────────────────────────────────────
if __name__ == '__main__':
    import pandas as pd

    print("Vision 에이전트 테스트")
    print()

    model, device = load_model('models/wafer_cnn_model_v2.pth')
    print()

    metadata = pd.read_csv('data/wafer_map_metadata.csv')

    test_classes = ['none', 'Edge-Ring', 'Donut', 'Center', 'Scratch', 'Near-full']

    print(f"{'실제 클래스':<15} {'예측 클래스':<15} {'신뢰도':<10} {'불량비율'}")
    print("-" * 55)

    for cls in test_classes:
        sample = metadata[metadata['failure_type'] == cls].iloc[0]
        result = analyze_wafer(
            wafer_id=sample['wafer_id'],
            map_file=sample['map_file'],
            model=model,
            device=device,
            timestamp=sample['timestamp'],
            chamber_id=sample['chamber_id']
        )
        print(f"{cls:<15} {result['defect_class']:<15} {result['confidence']:<10.1%} {result['defect_ratio']:.1%}")