import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.colors import ListedColormap
import io
import base64
from datetime import datetime

WAFER_SIZE = 64
WAFER_RADIUS = 30
CENTER = (32, 32)

DEFECT_PATTERNS = {
    'none': {
        'description': '정상',
        'color': '#2ecc71',
        'generate': lambda dr: _pattern_none(dr)
    },
    'Edge-Ring': {
        'description': '가장자리 링 불량',
        'color': '#e74c3c',
        'generate': lambda dr: _pattern_edge_ring(dr)
    },
    'Edge-Loc': {
        'description': '가장자리 국소 불량',
        'color': '#e67e22',
        'generate': lambda dr: _pattern_edge_loc(dr)
    },
    'Loc. Cluster': {
        'description': '국소 군집 불량',
        'color': '#9b59b6',
        'generate': lambda dr: _pattern_loc_cluster(dr)
    },
    'Donut': {
        'description': '도넛 형태 불량',
        'color': '#3498db',
        'generate': lambda dr: _pattern_donut(dr)
    },
    'Center': {
        'description': '중앙부 불량',
        'color': '#1abc9c',
        'generate': lambda dr: _pattern_center(dr)
    },
    'Near-full': {
        'description': '전체 불량 (심각)',
        'color': '#c0392b',
        'generate': lambda dr: _pattern_near_full(dr)
    },
    'Random': {
        'description': '무작위 분포 불량',
        'color': '#f39c12',
        'generate': lambda dr: _pattern_random(dr)
    },
    'Scratch': {
        'description': '선형 긁힘 불량',
        'color': '#7f8c8d',
        'generate': lambda dr: _pattern_scratch(dr)
    },
}

def _get_wafer_mask(size=WAFER_SIZE, radius=WAFER_RADIUS, center=CENTER):
    mask = np.zeros((size, size), dtype=bool)
    for i in range(size):
        for j in range(size):
            if (i - center[0])**2 + (j - center[1])**2 <= radius**2:
                mask[i][j] = True
    return mask

def _pattern_none(defect_rate, size=WAFER_SIZE):
    mask = _get_wafer_mask(size)
    wafer = np.zeros((size, size))
    for i in range(size):
        for j in range(size):
            if mask[i][j] and np.random.random() < defect_rate * 0.3:
                wafer[i][j] = 1
    return wafer

def _pattern_edge_ring(defect_rate, size=WAFER_SIZE):
    mask = _get_wafer_mask(size)
    wafer = np.zeros((size, size))
    inner_r = WAFER_RADIUS * 0.75
    for i in range(size):
        for j in range(size):
            if not mask[i][j]:
                continue
            dist = np.sqrt((i - CENTER[0])**2 + (j - CENTER[1])**2)
            if dist >= inner_r:
                prob = defect_rate * 2.5
            else:
                prob = defect_rate * 0.1
            if np.random.random() < prob:
                wafer[i][j] = 1
    return wafer

def _pattern_edge_loc(defect_rate, size=WAFER_SIZE):
    mask = _get_wafer_mask(size)
    wafer = np.zeros((size, size))
    angle = np.random.uniform(0, 2 * np.pi)
    for i in range(size):
        for j in range(size):
            if not mask[i][j]:
                continue
            dist = np.sqrt((i - CENTER[0])**2 + (j - CENTER[1])**2)
            pixel_angle = np.arctan2(j - CENTER[1], i - CENTER[0])
            angle_diff = abs(pixel_angle - angle)
            if angle_diff > np.pi:
                angle_diff = 2 * np.pi - angle_diff
            if dist >= WAFER_RADIUS * 0.70 and angle_diff < np.pi / 3:
                prob = defect_rate * 3.0
            else:
                prob = defect_rate * 0.05
            if np.random.random() < prob:
                wafer[i][j] = 1
    return wafer

def _pattern_loc_cluster(defect_rate, size=WAFER_SIZE):
    mask = _get_wafer_mask(size)
    wafer = np.zeros((size, size))
    cx = np.random.randint(CENTER[0] - 15, CENTER[0] + 15)
    cy = np.random.randint(CENTER[1] - 15, CENTER[1] + 15)
    cluster_r = 8
    for i in range(size):
        for j in range(size):
            if not mask[i][j]:
                continue
            dist = np.sqrt((i - cx)**2 + (j - cy)**2)
            if dist <= cluster_r:
                prob = defect_rate * 3.5
            else:
                prob = defect_rate * 0.05
            if np.random.random() < prob:
                wafer[i][j] = 1
    return wafer

def _pattern_donut(defect_rate, size=WAFER_SIZE):
    mask = _get_wafer_mask(size)
    wafer = np.zeros((size, size))
    inner_r = WAFER_RADIUS * 0.30
    outer_r = WAFER_RADIUS * 0.75
    for i in range(size):
        for j in range(size):
            if not mask[i][j]:
                continue
            dist = np.sqrt((i - CENTER[0])**2 + (j - CENTER[1])**2)
            if inner_r <= dist <= outer_r:
                prob = defect_rate * 2.5
            else:
                prob = defect_rate * 0.1
            if np.random.random() < prob:
                wafer[i][j] = 1
    return wafer

def _pattern_center(defect_rate, size=WAFER_SIZE):
    mask = _get_wafer_mask(size)
    wafer = np.zeros((size, size))
    center_r = WAFER_RADIUS * 0.35
    total = mask.sum()
    center_pixels = sum(
        1 for i in range(size) for j in range(size)
        if mask[i][j] and
        np.sqrt((i - CENTER[0])**2 + (j - CENTER[1])**2) <= center_r
    )
    scale = (total * defect_rate) / (center_pixels * 0.18 + 1e-6)
    for i in range(size):
        for j in range(size):
            if not mask[i][j]:
                continue
            dist = np.sqrt((i - CENTER[0])**2 + (j - CENTER[1])**2)
            if dist <= center_r:
                prob = min(defect_rate * scale, 0.95)
            else:
                prob = defect_rate * 0.05
            if np.random.random() < prob:
                wafer[i][j] = 1
    return wafer

def _pattern_near_full(defect_rate, size=WAFER_SIZE):
    mask = _get_wafer_mask(size)
    wafer = np.zeros((size, size))
    for i in range(size):
        for j in range(size):
            if not mask[i][j]:
                continue
            if np.random.random() < defect_rate:
                wafer[i][j] = 1
    return wafer

def _pattern_random(defect_rate, size=WAFER_SIZE):
    mask = _get_wafer_mask(size)
    wafer = np.zeros((size, size))
    for i in range(size):
        for j in range(size):
            if not mask[i][j]:
                continue
            if np.random.random() < defect_rate * 1.5:
                wafer[i][j] = 1
    return wafer

def _pattern_scratch(defect_rate, size=WAFER_SIZE):
    mask = _get_wafer_mask(size)
    wafer = np.zeros((size, size))
    angle = np.random.uniform(0, np.pi)
    thickness = 3
    for i in range(size):
        for j in range(size):
            if not mask[i][j]:
                continue
            dist_to_line = abs(
                (j - CENTER[1]) * np.cos(angle) -
                (i - CENTER[0]) * np.sin(angle)
            )
            if dist_to_line <= thickness:
                prob = min(defect_rate * 8.0, 0.95)
            else:
                prob = defect_rate * 0.05
            if np.random.random() < prob:
                wafer[i][j] = 1
    return wafer

def generate_wafer_map(failure_type, defect_rate, timestamp=None):
    if failure_type not in DEFECT_PATTERNS:
        failure_type = 'none'

    pattern_func = DEFECT_PATTERNS[failure_type]['generate']
    wafer_map = pattern_func(defect_rate)
    mask = _get_wafer_mask()

    return {
        'wafer_map': wafer_map,
        'mask': mask,
        'failure_type': failure_type,
        'defect_rate': defect_rate,
        'timestamp': timestamp or datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'description': DEFECT_PATTERNS[failure_type]['description'],
        'color': DEFECT_PATTERNS[failure_type]['color'],
        'actual_defect_rate': float(wafer_map[mask].mean())
    }

def visualize_wafer_map(wafer_data, save_path=None, show=True):
    fig, ax = plt.subplots(1, 1, figsize=(6, 6))

    display_map = np.zeros_like(wafer_data['wafer_map'])
    display_map[wafer_data['mask']] = 0.3
    display_map[wafer_data['wafer_map'] == 1] = 1.0
    display_map[~wafer_data['mask']] = -1.0

    cmap = ListedColormap(['white', '#ecf0f1', wafer_data['color']])
    ax.imshow(display_map, cmap=cmap, vmin=-1, vmax=1)

    circle = plt.Circle(
        (CENTER[1], CENTER[0]), WAFER_RADIUS,
        fill=False, color='black', linewidth=2
    )
    ax.add_patch(circle)

    ax.set_title(
        f"{wafer_data['failure_type']} | "
        f"불량률: {wafer_data['defect_rate']:.1%} | "
        f"{wafer_data['timestamp']}",
        fontsize=10, pad=10
    )
    ax.axis('off')

    plt.tight_layout()

    if save_path:
        plt.savefig(save_path, dpi=100, bbox_inches='tight')

    if show:
        plt.show()

    plt.close()
    return fig

if __name__ == '__main__':
    print("웨이퍼 맵 에이전트 테스트")
    print()

    test_cases = [
        ('none', 0.03),
        ('Edge-Ring', 0.15),
        ('Donut', 0.12),
        ('Center', 0.18),
        ('Scratch', 0.08),
        ('Near-full', 0.35),
    ]

    for failure_type, defect_rate in test_cases:
        result = generate_wafer_map(
            failure_type=failure_type,
            defect_rate=defect_rate,
            timestamp='2026-01-15 10:30:00'
        )
        print(f"{failure_type:15s} | "
              f"불량률: {defect_rate:.1%} | "
              f"실제 불량 픽셀: {result['actual_defect_rate']:.1%} | "
              f"{result['description']}")

    print()
    print("시각화 테스트 (전체 패턴)...")
    
    fig, axes = plt.subplots(3, 3, figsize=(12, 12))
    axes = axes.flatten()
    
    all_cases = [
        ('none', 0.03),
        ('Edge-Ring', 0.15),
        ('Edge-Loc', 0.12),
        ('Loc. Cluster', 0.13),
        ('Donut', 0.12),
        ('Center', 0.18),
        ('Near-full', 0.35),
        ('Random', 0.10),
        ('Scratch', 0.08),
    ]
    
    for ax, (failure_type, defect_rate) in zip(axes, all_cases):
        result = generate_wafer_map(failure_type, defect_rate, '2026-01-15')
        
        display_map = np.zeros_like(result['wafer_map'])
        display_map[result['mask']] = 0.3
        display_map[result['wafer_map'] == 1] = 1.0
        display_map[~result['mask']] = -1.0
        
        cmap = ListedColormap(['white', '#ecf0f1', result['color']])
        ax.imshow(display_map, cmap=cmap, vmin=-1, vmax=1)
        
        circle = plt.Circle(
            (CENTER[1], CENTER[0]), WAFER_RADIUS,
            fill=False, color='black', linewidth=1.5
        )
        ax.add_patch(circle)
        ax.set_title(f"{failure_type}\n불량률: {defect_rate:.1%}", fontsize=9)
        ax.axis('off')
    
    plt.suptitle('웨이퍼 맵 패턴 전체 테스트', fontsize=14, y=1.02)
    plt.tight_layout()
    plt.show()