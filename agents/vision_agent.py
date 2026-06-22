"""
vision_agent.py — 웨이퍼 맵 분류 에이전트
ResNet18 기반 9종 불량 패턴 분류 + Grad-CAM

모델: models/wafer_cnn_model_v3.pth
입력: 26x26 .npy 웨이퍼 맵
출력: defect_type, confidence, gradcam, all_probs
"""

import sys
from pathlib import Path
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torchvision import models, transforms

ROOT = Path(__file__).resolve().parent.parent
MODEL_PATH = ROOT / "models" / "wafer_cnn_model_v3.pth"
IMG_SIZE = 128

# ── 클래스 정의 ─────────────────────────────
CLASSES = [
    "Center", "Donut", "Edge-Loc", "Edge-Ring",
    "Loc. Cluster", "Near-full", "Random", "Scratch", "none"
]

# ── 전처리 ───────────────────────────────────
def preprocess(wafer_map: np.ndarray) -> torch.Tensor:
    """26x26 numpy 배열 → ResNet18 입력 텐서"""
    arr = wafer_map.astype(np.float32)
    # 0~2 값을 0~1로 정규화
    arr = arr / 2.0

    # PIL 거치지 않고 직접 리사이즈 (224x224)
    from PIL import Image
    img = Image.fromarray((arr * 255).astype(np.uint8))
    img = img.resize((IMG_SIZE, IMG_SIZE), Image.NEAREST)
    arr = np.array(img).astype(np.float32) / 255.0

    # 1채널 → 3채널 (ResNet 입력)
    arr = np.stack([arr, arr, arr], axis=0)  # (3, 224, 224)
    tensor = torch.FloatTensor(arr).unsqueeze(0)  # (1, 3, 224, 224)

    # ImageNet 정규화
    mean = torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1)
    std  = torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)
    tensor = (tensor - mean) / std
    return tensor


# ── ResNet18 모델 ────────────────────────────
def build_model(num_classes: int = 9) -> nn.Module:
    model = models.resnet18(pretrained=False)
    # 1채널 입력으로 변경
    model.conv1 = nn.Conv2d(1, 64, kernel_size=7, stride=2, padding=3, bias=False)
    model.fc = nn.Linear(model.fc.in_features, num_classes)
    return model


def build_model_3ch(num_classes: int = 9) -> nn.Module:
    """3채널 입력 ResNet18 (fallback)"""
    model = models.resnet18(pretrained=False)
    model.fc = nn.Linear(model.fc.in_features, num_classes)
    return model


def load_model():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model_classes = CLASSES

    if not MODEL_PATH.exists():
        print(f"[VisionAgent] 모델 없음: {MODEL_PATH} → 더미 모드")
        return None, device, model_classes

    try:
        checkpoint = torch.load(str(MODEL_PATH), map_location=device)

        # 체크포인트 형식 자동 감지
        if isinstance(checkpoint, dict) and "model_state_dict" in checkpoint:
            state_dict = checkpoint["model_state_dict"]
            # 저장된 클래스 정보 활용
            saved_classes = checkpoint.get("classes", None)
            if saved_classes:
                model_classes = list(saved_classes)
                print(f"[VisionAgent] 저장된 클래스: {saved_classes}")
        else:
            state_dict = checkpoint

        # conv1 채널 수로 1채널/3채널 자동 감지
        if "conv1.weight" in state_dict:
            in_ch = state_dict["conv1.weight"].shape[1]
        else:
            in_ch = 1

        if in_ch == 1:
            model = build_model(num_classes=len(model_classes))
        else:
            model = build_model_3ch(num_classes=len(model_classes))

        model.load_state_dict(state_dict)
        model.eval()
        model.to(device)
        print(f"[VisionAgent] 모델 로드 완료: {MODEL_PATH} / device={device}")
        return model, device, model_classes

    except Exception as e:
        print(f"[VisionAgent] 모델 로드 실패: {e} → 더미 모드")
        return None, device, model_classes


# ── Grad-CAM ─────────────────────────────────
class GradCAM:
    def __init__(self, model: nn.Module):
        self.model = model
        self.gradients = None
        self.activations = None
        self._hook()

    def _hook(self):
        # ResNet18의 마지막 conv layer
        target_layer = self.model.layer4[-1].conv2

        def forward_hook(module, input, output):
            self.activations = output.detach()

        def backward_hook(module, grad_in, grad_out):
            self.gradients = grad_out[0].detach()

        target_layer.register_forward_hook(forward_hook)
        target_layer.register_backward_hook(backward_hook)

    def generate(self, tensor: torch.Tensor, class_idx: int) -> np.ndarray:
        self.model.zero_grad()
        output = self.model(tensor)
        score = output[0, class_idx]
        score.backward()

        weights = self.gradients.mean(dim=[2, 3], keepdim=True)
        cam = (weights * self.activations).sum(dim=1, keepdim=True)
        cam = F.relu(cam)
        cam = F.interpolate(cam, size=(128, 128), mode="bilinear", align_corners=False)
        cam = cam.squeeze().cpu().numpy()

        # 정규화
        if cam.max() > cam.min():
            cam = (cam - cam.min()) / (cam.max() - cam.min())
        return cam


# ── VisionAgent 클래스 ───────────────────────
class VisionAgent:
    def __init__(self, model, device, classes=None):
        self.model = model
        self.device = device
        self.classes = list(classes or CLASSES)
        self.gradcam = GradCAM(model) if model is not None else None

    def analyze(self, map_file: str, wafer_id: str = None,
                timestamp: str = None, chamber_id: str = None) -> dict:
        wafer_map = np.load(map_file)

        if self.model is None:
            return self._dummy_result(wafer_map, wafer_id, timestamp, chamber_id, map_file)

        return self._cnn_result(wafer_map, wafer_id, timestamp, chamber_id, map_file)

    def _cnn_result(self, wafer_map, wafer_id, timestamp, chamber_id, map_file) -> dict:
        # 전처리
        in_ch = self.model.conv1.weight.shape[1] if hasattr(self.model, 'conv1') else 3

        if in_ch == 1:
            tensor = self._preprocess_1ch(wafer_map).to(self.device)
        else:
            tensor = preprocess(wafer_map).to(self.device)

        with torch.no_grad():
            output = self.model(tensor)
            probs  = F.softmax(output, dim=1).cpu().numpy()[0]

        top2_idx     = np.argsort(probs)[::-1][:2]
        pred_idx     = int(top2_idx[0])
        defect_type  = self.classes[pred_idx]
        confidence   = float(probs[pred_idx])
        top2_class   = self.classes[int(top2_idx[1])]
        top2_conf    = float(probs[int(top2_idx[1])])

        # Grad-CAM
        gradcam = None
        try:
            if self.gradcam is not None:
                if in_ch == 1:
                    t = self._preprocess_1ch(wafer_map).to(self.device)
                else:
                    t = preprocess(wafer_map).to(self.device)
                t.requires_grad_(True)
                gradcam = self.gradcam.generate(t, pred_idx)
        except Exception:
            pass

        # 불량 비율
        valid = wafer_map[wafer_map != 2]
        defect_ratio = float((valid == 1).sum() / len(valid)) if len(valid) > 0 else 0.0

        return {
            "wafer_id"    : wafer_id,
            "timestamp"   : timestamp,
            "chamber_id"  : chamber_id,
            "map_file"    : str(map_file),
            "defect_type" : defect_type,
            "confidence"  : round(confidence, 4),
            "defect_ratio": round(defect_ratio, 4),
            "top2_class"  : top2_class,
            "top2_conf"   : round(top2_conf, 4),
            "all_probs"   : {self.classes[i]: round(float(probs[i]), 4) for i in range(len(self.classes))},
            "gradcam"     : gradcam,
            "model_used"  : "resnet18",
        }

    def _preprocess_1ch(self, wafer_map: np.ndarray) -> torch.Tensor:
        """1채널 ResNet18 전처리"""
        from PIL import Image
        arr = wafer_map.astype(np.float32) / 2.0
        img = Image.fromarray((arr * 255).astype(np.uint8))
        img = img.resize((IMG_SIZE, IMG_SIZE), Image.NEAREST)
        arr = np.array(img).astype(np.float32) / 255.0
        tensor = torch.FloatTensor(arr).unsqueeze(0).unsqueeze(0)  # (1,1,224,224)
        return tensor

    def _dummy_result(self, wafer_map, wafer_id, timestamp, chamber_id, map_file) -> dict:
        valid = wafer_map[wafer_map != 2]
        defect_ratio = float((valid == 1).sum() / len(valid)) if len(valid) > 0 else 0.0

        if defect_ratio < 0.03:
            defect_type, confidence = "none", 0.92
        elif defect_ratio > 0.40:
            defect_type, confidence = "Near-full", 0.85
        else:
            defect_type, confidence = "Random", 0.65

        probs = {c: 0.01 for c in self.classes}
        probs[defect_type] = confidence

        return {
            "wafer_id"    : wafer_id,
            "timestamp"   : timestamp,
            "chamber_id"  : chamber_id,
            "map_file"    : str(map_file),
            "defect_type" : defect_type,
            "confidence"  : confidence,
            "defect_ratio": round(defect_ratio, 4),
            "top2_class"  : "none",
            "top2_conf"   : 0.01,
            "all_probs"   : probs,
            "gradcam"     : None,
            "model_used"  : "dummy",
        }


# ── 싱글턴 ───────────────────────────────────
_vision_agent_instance = None

def get_vision_agent() -> VisionAgent:
    global _vision_agent_instance
    if _vision_agent_instance is None:
        model, device, classes = load_model()
        _vision_agent_instance = VisionAgent(model, device, classes)
    return _vision_agent_instance


# ── 단독 실행 테스트 ─────────────────────────
if __name__ == "__main__":
    import pandas as pd

    agent = get_vision_agent()
    meta  = pd.read_csv(ROOT / "data" / "wafer_map_metadata.csv")

    print(f"{'실제 클래스':<15} {'예측 클래스':<15} {'신뢰도':<10} {'불량비율'}")
    print("-" * 55)

    for cls in ["none", "Edge-Ring", "Center", "Scratch", "Donut"]:
        rows = meta[meta["failure_type"] == cls]
        if rows.empty:
            continue
        row = rows.iloc[0]
        map_path = ROOT / row["map_file"]
        if not map_path.exists():
            continue
        result = agent.analyze(
            map_file   = str(map_path),
            wafer_id   = row["wafer_id"],
            timestamp  = str(row["timestamp"]),
            chamber_id = row["chamber_id"],
        )
        print(f"{cls:<15} {result['defect_type']:<15} {result['confidence']:<10.1%} {result['defect_ratio']:.1%}")
