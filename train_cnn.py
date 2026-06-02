"""
train_cnn.py — 웨이퍼 맵 CNN 학습 스크립트
ResNet18 (1채널 입력, 9클래스 출력) + Grad-CAM
저장 경로: models/wafer_cnn_model_v3.pth
실행: python agents/train_cnn.py  (SCP_Agent 루트에서)
"""

import os
import random
import json
import logging
import numpy as np
import pandas as pd
from pathlib import Path

import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import Dataset, DataLoader, WeightedRandomSampler
from torchvision import models
import torch.nn.functional as F
from sklearn.metrics import confusion_matrix, classification_report

# ──────────────────────────────────────────────
# 로깅 설정
# ──────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s][%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.StreamHandler(),
    ]
)
log = logging.getLogger(__name__)

# ──────────────────────────────────────────────
# 경로 설정 (SCP_Agent 루트 기준)
# ──────────────────────────────────────────────
ROOT      = Path(__file__).resolve().parent.parent   # agents/ → SCP_Agent/
DATA_DIR  = ROOT / "data"
MAP_DIR   = DATA_DIR / "wafer_maps"
META_CSV  = DATA_DIR / "wafer_map_metadata.csv"
MODEL_DIR = ROOT / "models"
MODEL_DIR.mkdir(exist_ok=True)
SAVE_PATH = MODEL_DIR / "wafer_cnn_model_v3.pth"

# ──────────────────────────────────────────────
# 클래스 정의 (9개, 순서 고정)
# ──────────────────────────────────────────────
CLASSES = [
    "none",
    "Edge-Ring",
    "Edge-Loc",
    "Loc.Cluster",
    "Donut",
    "Center",
    "Near-full",
    "Random",
    "Scratch",
]
CLASS2IDX   = {c: i for i, c in enumerate(CLASSES)}
NUM_CLASSES = len(CLASSES)

# ──────────────────────────────────────────────
# 하이퍼파라미터
# ──────────────────────────────────────────────
IMG_SIZE   = 128
BATCH_SIZE = 64
EPOCHS     = 30
LR         = 1e-3
SEED       = 42

# ══════════════════════════════════════════════
# 재현성 고정 (논문 필수)
# ══════════════════════════════════════════════
def fix_seed(seed: int = SEED):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark     = False
    log.info(f"Seed fixed: {seed}  (cudnn.deterministic=True)")


# ══════════════════════════════════════════════
# 1. 데이터셋
# ══════════════════════════════════════════════
class WaferMapDataset(Dataset):
    """
    .npy 파일(26x26, 값 0/1/2)을 읽어
    128x128로 리사이즈 후 0~1 정규화해 반환
    """

    def __init__(self, meta: pd.DataFrame, map_dir: Path, augment: bool = False):
        self.meta    = meta.reset_index(drop=True)
        self.map_dir = map_dir
        self.augment = augment

    def __len__(self):
        return len(self.meta)

    def __getitem__(self, idx):
        row = self.meta.iloc[idx]
        npy_path = self.map_dir / row["wafer_map_file"]
        arr = np.load(npy_path).astype(np.float32)          # (26, 26)

        arr_tensor = torch.from_numpy(arr).unsqueeze(0).unsqueeze(0)  # (1,1,26,26)
        arr_tensor = F.interpolate(arr_tensor, size=(IMG_SIZE, IMG_SIZE),
                                   mode="nearest").squeeze(0)          # (1,128,128)
        arr_tensor = arr_tensor / 2.0                                  # 0~1 정규화

        if self.augment:
            arr_tensor = self._augment(arr_tensor)

        label = CLASS2IDX[row["defect_type"]]
        return arr_tensor, label

    @staticmethod
    def _augment(x: torch.Tensor) -> torch.Tensor:
        if torch.rand(1) < 0.5:
            x = torch.flip(x, dims=[2])
        if torch.rand(1) < 0.5:
            x = torch.flip(x, dims=[1])
        k = torch.randint(0, 4, (1,)).item()
        x = torch.rot90(x, k, dims=[1, 2])
        return x


def build_dataloaders(meta: pd.DataFrame, map_dir: Path):
    """train/val/test = 70/10/20 split + WeightedRandomSampler"""
    log.info("Building dataloaders (70/10/20 split) ...")
    meta = meta.sample(frac=1, random_state=SEED).reset_index(drop=True)
    n       = len(meta)
    n_train = int(n * 0.70)
    n_val   = int(n * 0.10)

    train_meta = meta.iloc[:n_train]
    val_meta   = meta.iloc[n_train:n_train + n_val]
    test_meta  = meta.iloc[n_train + n_val:]

    # WeightedRandomSampler
    class_counts = train_meta["defect_type"].value_counts().to_dict()
    weights = [1.0 / class_counts[row["defect_type"]]
               for _, row in train_meta.iterrows()]
    sampler = WeightedRandomSampler(weights, num_samples=len(weights), replacement=True)

    train_ds = WaferMapDataset(train_meta, map_dir, augment=True)
    val_ds   = WaferMapDataset(val_meta,   map_dir, augment=False)
    test_ds  = WaferMapDataset(test_meta,  map_dir, augment=False)

    train_loader = DataLoader(train_ds, batch_size=BATCH_SIZE,
                              sampler=sampler, num_workers=2, pin_memory=True)
    val_loader   = DataLoader(val_ds,   batch_size=BATCH_SIZE,
                              shuffle=False, num_workers=2, pin_memory=True)
    test_loader  = DataLoader(test_ds,  batch_size=BATCH_SIZE,
                              shuffle=False, num_workers=2, pin_memory=True)

    log.info(f"Dataset ready — train:{len(train_ds)}  val:{len(val_ds)}  test:{len(test_ds)}")
    return train_loader, val_loader, test_loader, test_meta


# ══════════════════════════════════════════════
# 2. 모델
# ══════════════════════════════════════════════
def build_model() -> nn.Module:
    """
    ResNet18 — 1채널 입력, 9클래스 출력
    pretrained=False : 완전 오프라인 환경, 랜덤 초기화
    """
    model = models.resnet18(weights=None)   # pretrained=False

    # 첫 conv: 3채널 → 1채널
    model.conv1 = nn.Conv2d(1, 64, kernel_size=7, stride=2, padding=3, bias=False)

    # 마지막 FC: 512 → 9
    model.fc = nn.Linear(512, NUM_CLASSES)

    total_params     = sum(p.numel() for p in model.parameters())
    trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)

    log.info(f"Model: ResNet18  |  input: 1ch  |  output: {NUM_CLASSES} classes")
    log.info(f"Pretrained: False (random init, offline environment)")
    log.info(f"Parameters — total: {total_params:,}  trainable: {trainable_params:,}")

    return model


# ══════════════════════════════════════════════
# 3. Grad-CAM
# ══════════════════════════════════════════════
class GradCAM:
    """
    ResNet18 layer4 기준 Grad-CAM
    gcam = GradCAM(model)
    cam  = gcam.compute(img_tensor, class_idx)  → (128,128) numpy 0~1
    """

    def __init__(self, model: nn.Module, target_layer: str = "layer4"):
        self.model    = model
        self.feature  = None
        self.gradient = None
        layer = dict(model.named_modules())[target_layer]
        layer.register_forward_hook(self._save_feature)
        layer.register_full_backward_hook(self._save_gradient)

    def _save_feature(self, module, input, output):
        self.feature = output.detach()

    def _save_gradient(self, module, grad_input, grad_output):
        self.gradient = grad_output[0].detach()

    def compute(self, img_tensor: torch.Tensor, class_idx: int) -> np.ndarray:
        self.model.eval()
        img_tensor = img_tensor.to(next(self.model.parameters()).device)
        img_tensor = img_tensor.clone().requires_grad_(True)

        logits = self.model(img_tensor)
        self.model.zero_grad()
        logits[0, class_idx].backward()

        weights = self.gradient.mean(dim=[2, 3], keepdim=True)
        cam     = F.relu((weights * self.feature).sum(dim=1, keepdim=True))
        cam     = F.interpolate(cam, size=(IMG_SIZE, IMG_SIZE),
                                mode="bilinear", align_corners=False)
        cam     = cam.squeeze().cpu().numpy()

        if cam.max() > 0:
            cam = (cam - cam.min()) / (cam.max() - cam.min())
        return cam


# ══════════════════════════════════════════════
# 4. 학습 / 평가 루프
# ══════════════════════════════════════════════
def train_one_epoch(model, loader, optimizer, criterion, device):
    model.train()
    total_loss, correct, total = 0.0, 0, 0
    for imgs, labels in loader:
        imgs, labels = imgs.to(device), labels.to(device)
        optimizer.zero_grad()
        logits = model(imgs)
        loss   = criterion(logits, labels)
        loss.backward()
        optimizer.step()
        total_loss += loss.item() * imgs.size(0)
        correct    += (logits.argmax(1) == labels).sum().item()
        total      += imgs.size(0)
    return total_loss / total, correct / total


@torch.no_grad()
def evaluate(model, loader, criterion, device):
    model.eval()
    total_loss, correct, total = 0.0, 0, 0
    for imgs, labels in loader:
        imgs, labels = imgs.to(device), labels.to(device)
        logits = model(imgs)
        loss   = criterion(logits, labels)
        total_loss += loss.item() * imgs.size(0)
        correct    += (logits.argmax(1) == labels).sum().item()
        total      += imgs.size(0)
    return total_loss / total, correct / total


@torch.no_grad()
def collect_predictions(model, loader, device):
    """전체 예측값 + 실제값 + confidence 수집"""
    model.eval()
    all_preds, all_labels, all_confs = [], [], []
    for imgs, labels in loader:
        imgs   = imgs.to(device)
        logits = model(imgs)
        probs  = torch.softmax(logits, dim=1)
        confs, preds = probs.max(dim=1)
        all_preds.extend(preds.cpu().numpy())
        all_labels.extend(labels.numpy())
        all_confs.extend(confs.cpu().numpy())
    return np.array(all_preds), np.array(all_labels), np.array(all_confs)


# ══════════════════════════════════════════════
# 5. Confusion Matrix + F1 출력
# ══════════════════════════════════════════════
def print_metrics(preds, labels):
    log.info("=" * 60)
    log.info("Classification Report (Precision / Recall / F1)")
    log.info("=" * 60)
    report = classification_report(labels, preds, target_names=CLASSES, digits=3)
    for line in report.splitlines():
        log.info(line)

    log.info("\nConfusion Matrix (행=실제, 열=예측)")
    cm = confusion_matrix(labels, preds)
    header = f"{'':>12}" + "".join(f"{c:>12}" for c in CLASSES)
    log.info(header)
    for i, row in enumerate(cm):
        row_str = f"{CLASSES[i]:>12}" + "".join(f"{v:>12}" for v in row)
        log.info(row_str)

    # 헷갈리는 클래스 Top-5 출력
    np.fill_diagonal(cm, 0)
    flat = cm.flatten()
    top5_idx = flat.argsort()[::-1][:5]
    log.info("\n자주 혼동되는 클래스 Top-5:")
    for idx in top5_idx:
        if flat[idx] == 0:
            break
        true_cls = CLASSES[idx // NUM_CLASSES]
        pred_cls = CLASSES[idx  % NUM_CLASSES]
        log.info(f"  실제:{true_cls:<15} → 예측:{pred_cls:<15}  ({flat[idx]}건)")

    return classification_report(labels, preds, target_names=CLASSES,
                                  digits=3, output_dict=True)


# ══════════════════════════════════════════════
# 6. Grad-CAM 샘플 저장 (정답 + 오답 분리)
# ══════════════════════════════════════════════
def save_gradcam_samples(model, test_loader, device):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        gcam    = GradCAM(model)
        out_dir = MODEL_DIR / "gradcam_samples"
        out_dir.mkdir(exist_ok=True)
        miss_dir = MODEL_DIR / "gradcam_misclassified"
        miss_dir.mkdir(exist_ok=True)

        seen_correct = set()
        seen_wrong   = set()
        model.eval()

        for imgs, labels in test_loader:
            for img, label in zip(imgs, labels):
                true_name = CLASSES[label.item()]
                inp       = img.unsqueeze(0).to(device)

                with torch.no_grad():
                    logits   = model(inp)
                    probs    = torch.softmax(logits, dim=1)
                    conf, pred_idx = probs.max(dim=1)
                pred_name = CLASSES[pred_idx.item()]
                conf_val  = conf.item()
                is_correct = (pred_idx.item() == label.item())

                cam = gcam.compute(inp, pred_idx.item())

                if is_correct and true_name not in seen_correct:
                    # 정답 샘플: confidence 포함 파일명
                    fname = f"correct_{true_name}_conf_{conf_val:.2f}.png"
                    _plot_gradcam(img, cam, true_name, pred_name, conf_val,
                                  out_dir / fname)
                    seen_correct.add(true_name)

                elif not is_correct:
                    key = (true_name, pred_name)
                    if key not in seen_wrong:
                        # 오답 샘플: true_X_pred_Y 형식
                        fname = f"miss_true_{true_name}_pred_{pred_name}_conf_{conf_val:.2f}.png"
                        _plot_gradcam(img, cam, true_name, pred_name, conf_val,
                                      miss_dir / fname, is_wrong=True)
                        seen_wrong.add(key)

            if len(seen_correct) == NUM_CLASSES and len(seen_wrong) >= 5:
                break

        log.info(f"Grad-CAM 정답 샘플 저장: {out_dir}  ({len(seen_correct)}개)")
        log.info(f"Grad-CAM 오답 샘플 저장: {miss_dir}  ({len(seen_wrong)}개)")

    except Exception as e:
        log.warning(f"Grad-CAM 시각화 오류 (학습 결과에는 영향 없음): {e}")


def _plot_gradcam(img, cam, true_name, pred_name, conf, save_path, is_wrong=False):
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(6, 3))
    title_color = "red" if is_wrong else "black"

    axes[0].imshow(img.squeeze().numpy(), cmap="gray", vmin=0, vmax=1)
    axes[0].set_title(f"웨이퍼 맵\n실제: {true_name}", color=title_color)
    axes[0].axis("off")

    axes[1].imshow(img.squeeze().numpy(), cmap="gray", vmin=0, vmax=1)
    axes[1].imshow(cam, cmap="jet", alpha=0.5)
    axes[1].set_title(f"Grad-CAM\n예측: {pred_name}  ({conf:.2f})", color=title_color)
    axes[1].axis("off")

    plt.tight_layout()
    plt.savefig(save_path, dpi=100)
    plt.close()


# ══════════════════════════════════════════════
# 7. predict_single_wafer — Vision Agent 연결용
# ══════════════════════════════════════════════
def predict_single_wafer(npy_path: str, model_path: str = str(SAVE_PATH),
                         device: str = "auto") -> dict:
    """
    단일 웨이퍼 맵 추론 — Vision Agent에서 호출하는 함수

    Args:
        npy_path  : .npy 파일 경로 (26x26)
        model_path: 학습된 모델 경로
        device    : "auto" / "cuda" / "cpu"

    Returns:
        {
            "defect_type": "Edge-Ring",
            "confidence" : 0.91,
            "all_probs"  : {"none": 0.02, "Edge-Ring": 0.91, ...},
            "gradcam"    : np.ndarray (128x128),
        }
    """
    if device == "auto":
        dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    else:
        dev = torch.device(device)

    # 모델 로드
    model = build_model().to(dev)
    ckpt  = torch.load(model_path, map_location=dev)
    model.load_state_dict(ckpt["model_state_dict"])
    model.eval()

    # 전처리
    arr = np.load(npy_path).astype(np.float32)
    arr_t = torch.from_numpy(arr).unsqueeze(0).unsqueeze(0)
    arr_t = F.interpolate(arr_t, size=(IMG_SIZE, IMG_SIZE), mode="nearest").squeeze(0)
    arr_t = arr_t / 2.0
    inp   = arr_t.unsqueeze(0).to(dev)

    # 추론
    with torch.no_grad():
        logits = model(inp)
        probs  = torch.softmax(logits, dim=1).squeeze().cpu().numpy()

    pred_idx  = int(probs.argmax())
    pred_name = CLASSES[pred_idx]
    confidence = float(probs[pred_idx])

    # Grad-CAM
    gcam = GradCAM(model)
    cam  = gcam.compute(inp, pred_idx)

    return {
        "defect_type": pred_name,
        "confidence" : round(confidence, 4),
        "all_probs"  : {cls: round(float(p), 4) for cls, p in zip(CLASSES, probs)},
        "gradcam"    : cam,
    }


# ══════════════════════════════════════════════
# 8. 메인
# ══════════════════════════════════════════════
def main():
    fix_seed()

    # ── 디바이스 ──
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    log.info(f"Device: {device}")
    if device.type == "cuda":
        log.info(f"GPU: {torch.cuda.get_device_name(0)}")

    # ── 메타데이터 로드 ──
    if not META_CSV.exists():
        raise FileNotFoundError(f"메타데이터 없음: {META_CSV}")
    log.info(f"Loading metadata: {META_CSV}")
    meta = pd.read_csv(META_CSV)
    log.info(f"Metadata loaded — {len(meta)} rows")

    if "defect_type" not in meta.columns:
        raise ValueError("meta CSV에 'defect_type' 컬럼이 없습니다.")
    if "wafer_map_file" not in meta.columns:
        raise ValueError("meta CSV에 'wafer_map_file' 컬럼이 없습니다.")

    log.info("Class distribution:")
    for cls, cnt in meta["defect_type"].value_counts().items():
        log.info(f"  {cls:<15}: {cnt:>5}개")

    # ── 데이터로더 ──
    train_loader, val_loader, test_loader, test_meta = build_dataloaders(meta, MAP_DIR)

    # ── 모델 ──
    log.info("Initializing ResNet18 ...")
    model = build_model().to(device)

    # ── 손실함수 & 옵티마이저 ──
    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(model.parameters(), lr=LR)
    scheduler = optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=EPOCHS)

    # ── 학습 ──
    log.info("Training started ...")
    best_val_acc = 0.0
    history      = []

    print("\n" + "=" * 62)
    print(f"{'에폭':>5} | {'학습손실':>8} | {'학습정확도':>8} | {'검증손실':>8} | {'검증정확도':>8}")
    print("=" * 62)

    for epoch in range(1, EPOCHS + 1):
        tr_loss, tr_acc = train_one_epoch(model, train_loader, optimizer, criterion, device)
        va_loss, va_acc = evaluate(model, val_loader, criterion, device)
        scheduler.step()

        history.append(dict(epoch=epoch,
                            train_loss=tr_loss, train_acc=tr_acc,
                            val_loss=va_loss,   val_acc=va_acc))

        improved = va_acc > best_val_acc
        marker   = " ★" if improved else ""
        print(f"{epoch:>5} | {tr_loss:>8.4f} | {tr_acc:>8.4f} | "
              f"{va_loss:>8.4f} | {va_acc:>8.4f}{marker}")

        if improved:
            best_val_acc = va_acc
            torch.save({
                "epoch"               : epoch,
                "model_state_dict"    : model.state_dict(),
                "optimizer_state_dict": optimizer.state_dict(),
                "val_acc"             : va_acc,
                "classes"             : CLASSES,
                "img_size"            : IMG_SIZE,
                "seed"                : SEED,
            }, SAVE_PATH)
            log.info(f"Validation accuracy improved → {va_acc:.4f}  |  Saving checkpoint ...")

    print("=" * 62)
    log.info(f"Best validation accuracy: {best_val_acc:.4f}")
    log.info(f"Model saved: {SAVE_PATH}")

    # ── 테스트 평가 ──
    log.info("Loading best checkpoint for test evaluation ...")
    ckpt = torch.load(SAVE_PATH, map_location=device)
    model.load_state_dict(ckpt["model_state_dict"])

    te_loss, te_acc = evaluate(model, test_loader, criterion, device)
    log.info(f"Test — loss: {te_loss:.4f}  accuracy: {te_acc:.4f}")

    # 전체 예측 수집
    preds, labels, confs = collect_predictions(model, test_loader, device)

    # Confusion Matrix + F1
    report_dict = print_metrics(preds, labels)

    # 클래스별 정확도 바
    log.info("\n클래스별 정확도:")
    for cls in CLASSES:
        if cls in report_dict:
            acc = report_dict[cls]["recall"]
            bar = "█" * int(acc * 20)
            log.info(f"  {cls:<15}: {acc:.3f}  {bar}")

    # ── Grad-CAM 샘플 저장 ──
    log.info("Saving Grad-CAM samples (correct + misclassified) ...")
    save_gradcam_samples(model, test_loader, device)

    # ── 학습 히스토리 저장 ──
    hist_path = MODEL_DIR / "train_history_v3.json"
    with open(hist_path, "w", encoding="utf-8") as f:
        json.dump({
            "seed"    : SEED,
            "epochs"  : EPOCHS,
            "lr"      : LR,
            "history" : history,
            "test_acc": te_acc,
            "best_val_acc": best_val_acc,
        }, f, indent=2, ensure_ascii=False)
    log.info(f"Training history saved: {hist_path}")
    log.info("✅ Training complete!")


if __name__ == "__main__":
    main()
