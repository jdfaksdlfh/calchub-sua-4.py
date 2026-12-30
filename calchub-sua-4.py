# -*- coding: utf-8 -*-
"""CalcHub — Sổ tay Toán Đại học (single-file NiceGUI app).

Run locally:
    python calchub.py

Bao gồm:
    • Ba môn tách riêng: Giải tích, Đại số tuyến tính, Xác suất thống kê (công thức, ký hiệu, điều kiện, ví dụ giải chi tiết)
    • SQLite storage: tiến độ, bookmark ★, cần ôn lại, đã thuộc vững, công thức tự thêm
    • Tìm kiếm không dấu + chip từ khoá + gợi ý trực tiếp khi gõ
    • Flashcard, Quiz 4 đáp án (xem lại câu sai), /saved, /admin (live preview + JSON)
    • Đăng ký / đăng nhập; tiến độ, công thức đã lưu và tự thêm tách riêng từng tài khoản
"""
from __future__ import annotations

import copy
import functools
import hashlib
import hmac
import html as html_lib
import json
import logging
import os
import random
import re
import secrets
import sqlite3
import time
import unicodedata
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import quote

from nicegui import app, context, run, ui
from starlette.responses import RedirectResponse

log = logging.getLogger(__name__)

# ============================================================================
# 1. CHƯƠNG TRÌNH HỌC — GIẢI TÍCH, ĐẠI SỐ TUYẾN TÍNH, XÁC SUẤT THỐNG KÊ
# ============================================================================

CHAPTERS: list[dict[str, Any]] = [
    {
        'id': 'c1-gioi-han', 'slug': 'c1-gioi-han',
        'name': 'Chương 1 · Giới hạn & Hàm số liên tục', 'icon': '∞', 'order': 1,
        'chapters': [
            {'id': 'c1-day-so', 'name': 'Giới hạn dãy số', 'order': 1},
            {'id': 'c1-ham-so', 'name': 'Giới hạn hàm số', 'order': 2},
            {'id': 'c1-vo-cung-be', 'name': 'Vô cùng bé & ngắt bậc', 'order': 3},
            {'id': 'c1-lien-tuc', 'name': 'Hàm số liên tục', 'order': 4},
            {'id': 'c1-lhopital', 'name': "Quy tắc L'Hôpital", 'order': 5},
        ],
    },
    {
        'id': 'c2-dao-ham', 'slug': 'c2-dao-ham',
        'name': 'Chương 2 · Đạo hàm & Vi phân', 'icon': '∂', 'order': 2,
        'chapters': [
            {'id': 'c2-dinh-nghia', 'name': 'Định nghĩa & quy tắc đạo hàm', 'order': 1},
            {'id': 'c2-co-ban', 'name': 'Bảng đạo hàm cơ bản', 'order': 2},
            {'id': 'c2-cap-cao', 'name': 'Đạo hàm cấp cao & vi phân', 'order': 3},
            {'id': 'c2-trung-binh', 'name': 'Các định lý giá trị trung bình', 'order': 4},
            {'id': 'c2-ung-dung', 'name': 'Ứng dụng đạo hàm', 'order': 5},
        ],
    },
    {
        'id': 'c3-tich-phan', 'slug': 'c3-tich-phan',
        'name': 'Chương 3 · Tích phân một biến', 'icon': '∫', 'order': 3,
        'chapters': [
            {'id': 'c3-nguyen-ham', 'name': 'Nguyên hàm & bảng cơ bản', 'order': 1},
            {'id': 'c3-phuong-phap', 'name': 'Đổi biến & từng phần', 'order': 2},
            {'id': 'c3-xac-dinh', 'name': 'Tích phân xác định', 'order': 3},
            {'id': 'c3-ung-dung', 'name': 'Ứng dụng hình học', 'order': 4},
            {'id': 'c3-suy-rong', 'name': 'Tích phân suy rộng', 'order': 5},
        ],
    },
    {
        'id': 'c4-chuoi', 'slug': 'c4-chuoi',
        'name': 'Chương 4 · Chuỗi số & Chuỗi lũy thừa', 'icon': 'Σ', 'order': 4,
        'chapters': [
            {'id': 'c4-chuoi-so', 'name': 'Chuỗi số & sự hội tụ', 'order': 1},
            {'id': 'c4-tieu-chuan', 'name': 'Tiêu chuẩn hội tụ', 'order': 2},
            {'id': 'c4-luy-thua', 'name': 'Chuỗi lũy thừa', 'order': 3},
            {'id': 'c4-taylor', 'name': 'Taylor & Maclaurin', 'order': 4},
        ],
    },
    {
        'id': 'c5-ham-nhieu-bien', 'slug': 'c5-ham-nhieu-bien',
        'name': 'Chương 5 · Giải tích hàm nhiều biến', 'icon': '∇', 'order': 5,
        'chapters': [
            {'id': 'c5-dao-ham-rieng', 'name': 'Đạo hàm riêng & vi phân toàn phần', 'order': 1},
            {'id': 'c5-cuc-tri', 'name': 'Cực trị & nhân tử Lagrange', 'order': 2},
            {'id': 'c5-tich-phan-boi', 'name': 'Tích phân bội & đổi biến', 'order': 3},
            {'id': 'c5-truong-vector', 'name': 'Trường vector & các định lý', 'order': 4},
        ],
    },
    {
        'id': 'c6-ptvp', 'slug': 'c6-ptvp',
        'name': 'Chương 6 · Phương trình vi phân', 'icon': 'ⅆ', 'order': 6,
        'chapters': [
            {'id': 'c6-cap-1', 'name': 'PTVP cấp một', 'order': 1},
            {'id': 'c6-cap-2', 'name': 'PTVP cấp hai & hệ PTVP', 'order': 2},
            {'id': 'c6-ung-dung', 'name': 'Ứng dụng PTVP', 'order': 3},
        ],
    },
    # Đại số tuyến tính
    {
        'id': 'd1-so-phuc', 'slug': 'd1-so-phuc',
        'name': 'Chương 1 · Tập hợp, ánh xạ & Số phức', 'icon': 'i', 'order': 1,
        'chapters': [
            {'id': 'd1-tap-hop', 'name': 'Tập hợp & ánh xạ', 'order': 1},
            {'id': 'd1-dang-dai-so', 'name': 'Số phức dạng đại số', 'order': 2},
            {'id': 'd1-dang-luong-giac', 'name': 'Số phức dạng lượng giác', 'order': 3},
        ],
    },
    {
        'id': 'd2-ma-tran', 'slug': 'd2-ma-tran',
        'name': 'Chương 2 · Ma trận & Định thức', 'icon': '▦', 'order': 2,
        'chapters': [
            {'id': 'd2-phep-toan', 'name': 'Phép toán ma trận', 'order': 1},
            {'id': 'd2-dinh-thuc', 'name': 'Định thức', 'order': 2},
            {'id': 'd2-nghich-dao', 'name': 'Ma trận nghịch đảo', 'order': 3},
            {'id': 'd2-hang', 'name': 'Hạng của ma trận', 'order': 4},
        ],
    },
    {
        'id': 'd3-he-phuong-trinh', 'slug': 'd3-he-phuong-trinh',
        'name': 'Chương 3 · Hệ phương trình tuyến tính', 'icon': '≡', 'order': 3,
        'chapters': [
            {'id': 'd3-cramer', 'name': 'Hệ Cramer', 'order': 1},
            {'id': 'd3-gauss', 'name': 'Phương pháp Gauss & biện luận', 'order': 2},
            {'id': 'd3-thuan-nhat', 'name': 'Hệ thuần nhất & cấu trúc nghiệm', 'order': 3},
        ],
    },
    {
        'id': 'd4-khong-gian-vecto', 'slug': 'd4-khong-gian-vecto',
        'name': 'Chương 4 · Không gian vectơ', 'icon': 'V', 'order': 4,
        'chapters': [
            {'id': 'd4-khong-gian-con', 'name': 'Không gian con', 'order': 1},
            {'id': 'd4-doc-lap', 'name': 'Độc lập tuyến tính & hạng', 'order': 2},
            {'id': 'd4-co-so', 'name': 'Cơ sở, chiều & toạ độ', 'order': 3},
        ],
    },
    {
        'id': 'd5-anh-xa-tuyen-tinh', 'slug': 'd5-anh-xa-tuyen-tinh',
        'name': 'Chương 5 · Ánh xạ tuyến tính & Trị riêng', 'icon': 'λ', 'order': 5,
        'chapters': [
            {'id': 'd5-khai-niem', 'name': 'Khái niệm, hạt nhân & ảnh', 'order': 1},
            {'id': 'd5-ma-tran', 'name': 'Ma trận của ánh xạ tuyến tính', 'order': 2},
            {'id': 'd5-tri-rieng', 'name': 'Trị riêng & vectơ riêng', 'order': 3},
            {'id': 'd5-cheo-hoa', 'name': 'Chéo hoá ma trận', 'order': 4},
        ],
    },
    {
        'id': 'd6-euclid-toan-phuong', 'slug': 'd6-euclid-toan-phuong',
        'name': 'Chương 6 · Không gian Euclid & Dạng toàn phương', 'icon': '⊥', 'order': 6,
        'chapters': [
            {'id': 'd6-tich-vo-huong', 'name': 'Tích vô hướng', 'order': 1},
            {'id': 'd6-truc-giao', 'name': 'Trực giao hoá & chéo hoá trực giao', 'order': 2},
            {'id': 'd6-toan-phuong', 'name': 'Dạng toàn phương', 'order': 3},
        ],
    },
    # Xác suất thống kê
    {
        'id': 'x1-bien-co', 'slug': 'x1-bien-co',
        'name': 'Chương 1 · Biến cố & Xác suất', 'icon': 'Ω', 'order': 1,
        'chapters': [
            {'id': 'x1-dem', 'name': 'Giải tích tổ hợp', 'order': 1},
            {'id': 'x1-co-dien', 'name': 'Xác suất cổ điển & công thức cộng', 'order': 2},
            {'id': 'x1-dieu-kien', 'name': 'Xác suất có điều kiện & độc lập', 'order': 3},
            {'id': 'x1-bayes', 'name': 'Xác suất đầy đủ, Bayes & Bernoulli', 'order': 4},
        ],
    },
    {
        'id': 'x2-bien-ngau-nhien', 'slug': 'x2-bien-ngau-nhien',
        'name': 'Chương 2 · Biến ngẫu nhiên', 'icon': 'X', 'order': 2,
        'chapters': [
            {'id': 'x2-phan-phoi', 'name': 'Luật phân phối', 'order': 1},
            {'id': 'x2-dac-trung', 'name': 'Các số đặc trưng', 'order': 2},
        ],
    },
    {
        'id': 'x3-phan-phoi', 'slug': 'x3-phan-phoi',
        'name': 'Chương 3 · Các phân phối thông dụng', 'icon': 'σ', 'order': 3,
        'chapters': [
            {'id': 'x3-roi-rac', 'name': 'Phân phối rời rạc', 'order': 1},
            {'id': 'x3-lien-tuc', 'name': 'Phân phối liên tục', 'order': 2},
            {'id': 'x3-xap-xi', 'name': 'Các công thức xấp xỉ', 'order': 3},
        ],
    },
    {
        'id': 'x4-vecto-ngau-nhien', 'slug': 'x4-vecto-ngau-nhien',
        'name': 'Chương 4 · Vectơ ngẫu nhiên & Định lý giới hạn', 'icon': 'ρ', 'order': 4,
        'chapters': [
            {'id': 'x4-dong-thoi', 'name': 'Phân phối đồng thời', 'order': 1},
            {'id': 'x4-hiep-phuong-sai', 'name': 'Hiệp phương sai', 'order': 2},
            {'id': 'x4-gioi-han', 'name': 'Luật số lớn & giới hạn trung tâm', 'order': 3},
        ],
    },
    {
        'id': 'x5-uoc-luong', 'slug': 'x5-uoc-luong',
        'name': 'Chương 5 · Mẫu & Ước lượng tham số', 'icon': 'θ', 'order': 5,
        'chapters': [
            {'id': 'x5-mau', 'name': 'Mẫu & thống kê mẫu', 'order': 1},
            {'id': 'x5-diem', 'name': 'Ước lượng điểm', 'order': 2},
            {'id': 'x5-khoang', 'name': 'Khoảng tin cậy', 'order': 3},
        ],
    },
    {
        'id': 'x6-kiem-dinh', 'slug': 'x6-kiem-dinh',
        'name': 'Chương 6 · Kiểm định giả thuyết', 'icon': 'α', 'order': 6,
        'chapters': [
            {'id': 'x6-khai-niem', 'name': 'Khái niệm & sai lầm', 'order': 1},
            {'id': 'x6-mot-mau', 'name': 'Kiểm định một mẫu', 'order': 2},
            {'id': 'x6-hai-mau', 'name': 'So sánh hai mẫu', 'order': 3},
            {'id': 'x6-khi-binh-phuong', 'name': 'Kiểm định khi bình phương', 'order': 4},
        ],
    },
    {
        'id': 'x7-hoi-quy', 'slug': 'x7-hoi-quy',
        'name': 'Chương 7 · Tương quan & Hồi quy', 'icon': 'β', 'order': 7,
        'chapters': [
            {'id': 'x7-tuong-quan', 'name': 'Hệ số tương quan', 'order': 1},
            {'id': 'x7-hoi-quy-don', 'name': 'Hồi quy tuyến tính đơn', 'order': 2},
        ],
    },
]

# Ba môn tách riêng: mỗi lúc app chỉ hiện chương và công thức của môn đang chọn.
SUBJECTS: list[dict[str, Any]] = [
    {
        'id': 'giai-tich', 'name': 'Giải tích', 'icon': '∫',
        'topics': [c['id'] for c in CHAPTERS if c['id'].startswith('c')],
        'keywords': [
            "L'Hôpital", 'Vô cùng bé', 'Taylor', 'Maclaurin', 'Tích phân từng phần',
            'Newton-Leibniz', "D'Alembert", 'Gradient', 'Lagrange', 'Tọa độ cực',
            'Đổi biến', 'Green',
        ],
    },
    {
        'id': 'dai-so', 'name': 'Đại số tuyến tính', 'icon': '▦',
        'topics': [c['id'] for c in CHAPTERS if c['id'].startswith('d')],
        'keywords': [
            'Định thức', 'Ma trận nghịch đảo', 'Hạng', 'Cramer', 'Gauss', 'Cơ sở',
            'Trị riêng', 'Chéo hoá', 'Gram-Schmidt', 'Dạng toàn phương', 'Số phức',
        ],
    },
    {
        'id': 'xac-suat', 'name': 'Xác suất thống kê', 'icon': 'σ',
        'topics': [c['id'] for c in CHAPTERS if c['id'].startswith('x')],
        'keywords': [
            'Bayes', 'Kỳ vọng', 'Phương sai', 'Nhị thức', 'Poisson', 'Phân phối chuẩn',
            'Khoảng tin cậy', 'Kiểm định', 'Khi bình phương', 'Student', 'Hồi quy',
        ],
    },
]
SUBJECT_BY_ID: dict[str, dict[str, Any]] = {s['id']: s for s in SUBJECTS}


def subject_of(topic_id: str) -> str:
    return next((s['id'] for s in SUBJECTS if topic_id in s['topics']), SUBJECTS[0]['id'])


CHAPTER_BY_ID: dict[str, dict[str, Any]] = {c['id']: c for c in CHAPTERS}
SECTION_BY_ID: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {
    sec['id']: (chapter, sec)
    for chapter in CHAPTERS
    for sec in chapter['chapters']
}

CHAPTER_ACCENTS: dict[str, str] = {
    'c1-gioi-han': '#22D3EE',
    'c2-dao-ham': '#FB923C',
    'c3-tich-phan': '#A78BFA',
    'c4-chuoi': '#4ADE80',
    'c5-ham-nhieu-bien': '#FBBF24',
    'c6-ptvp': '#F472B6',
    'd1-so-phuc': '#22D3EE',
    'd2-ma-tran': '#FB923C',
    'd3-he-phuong-trinh': '#A78BFA',
    'd4-khong-gian-vecto': '#4ADE80',
    'd5-anh-xa-tuyen-tinh': '#FBBF24',
    'd6-euclid-toan-phuong': '#F472B6',
    'x1-bien-co': '#22D3EE',
    'x2-bien-ngau-nhien': '#FB923C',
    'x3-phan-phoi': '#A78BFA',
    'x4-vecto-ngau-nhien': '#4ADE80',
    'x5-uoc-luong': '#FBBF24',
    'x6-kiem-dinh': '#F472B6',
    'x7-hoi-quy': '#60A5FA',
}


def normalize_ascii(value: str) -> str:
    """Lowercase, strip Vietnamese diacritics and punctuation, collapse spaces."""
    if not value:
        return ''
    try:
        decomposed = unicodedata.normalize('NFD', value)
        stripped = ''.join(
            ch for ch in decomposed if unicodedata.category(ch) != 'Mn'
        )
        stripped = stripped.replace('đ', 'd').replace('Đ', 'D')
        stripped = stripped.replace("'", '').replace('’', '')
        stripped = re.sub(r"[^a-z0-9]+", ' ', stripped.casefold())
        return ' '.join(stripped.split())
    except Exception:  # pragma: no cover - extremely defensive
        return ' '.join(value.casefold().split())


def F(
    id: str,
    topic: str,
    section: str,
    name: str,
    latex: str,
    statement: str,
    *,
    symbols: list[tuple[str, str]] | None = None,
    conditions: list[str] | None = None,
    examples: list[tuple[str, list[str], str]] | None = None,
    tags: list[str] | None = None,
) -> dict[str, Any]:
    """Compact formula builder. Examples are (problem, steps, answer)."""
    return {
        'id': id,
        'topicId': topic,
        'chapterId': section,
        'name': name,
        'nameAscii': normalize_ascii(name),
        'latex': latex,
        'statementText': statement,
        'symbols': [{'symbol': s, 'meaning': m} for s, m in (symbols or [])],
        'conditions': list(conditions or []),
        'examples': [
            {'problemLatex': p, 'stepsLatex': list(st), 'answerLatex': a}
            for p, st, a in (examples or [])
        ],
        'tags': list(tags or []),
        'source': 'seed',
        'quizAnswerLatex': None,
    }


SEED_FORMULAS: list[dict[str, Any]] = []

# ---------------------------------------------------------------- CHƯƠNG 1
SEED_FORMULAS += [
    F(
        'dinh-nghia-gioi-han-day-so', 'c1-gioi-han', 'c1-day-so',
        'Định nghĩa giới hạn dãy số (ε–N)',
        r'\lim_{n\to\infty} a_n = L \iff \forall \varepsilon>0,\ \exists N\in\mathbb{N}:\ \forall n>N,\ |a_n-L|<\varepsilon',
        'Dãy số (aₙ) có giới hạn L khi n dần tới vô cực nếu với mọi số dương ε đều tồn tại chỉ số N sao cho từ N trở đi, khoảng cách giữa aₙ và L nhỏ hơn ε.',
        symbols=[
            (r'a_n', 'số hạng tổng quát thứ n của dãy'),
            (r'L', 'giới hạn của dãy (một số thực)'),
            (r'\varepsilon', 'sai số dương tuỳ ý, nhỏ bao nhiêu cũng được'),
            (r'N', 'chỉ số ngưỡng, phụ thuộc vào ε'),
        ],
        conditions=[
            'Dãy số xác định với mọi n đủ lớn',
            r'ε > 0 chọn tuỳ ý trước, sau đó mới chọn N = N(ε)',
        ],
        examples=[(
            r'Chứng minh $\lim_{n\to\infty}\dfrac{1}{n}=0$ theo định nghĩa.',
            [
                r'Với $\varepsilon>0$ tuỳ ý, ta cần $\left|\dfrac{1}{n}-0\right|=\dfrac{1}{n}<\varepsilon$.',
                r'Chọn $N=\left\lfloor\dfrac{1}{\varepsilon}\right\rfloor+1$. Khi đó $n>N \Rightarrow n>\dfrac{1}{\varepsilon} \Rightarrow \dfrac{1}{n}<\varepsilon$.',
                r'Vậy mọi số hạng từ chỉ số $N+1$ trở đi đều cách $0$ ít hơn $\varepsilon$, nên $\lim a_n=0$.',
            ],
            r'0',
        )],
        tags=['định nghĩa', 'epsilon-N', 'dãy số', 'giới hạn'],
    ),
    F(
        'nguyen-ly-kep', 'c1-gioi-han', 'c1-day-so',
        'Nguyên lý kẹp (Squeeze theorem)',
        r'a_n\le b_n\le c_n\ \ \forall n\ge n_0,\qquad \lim_{n\to\infty}a_n=\lim_{n\to\infty}c_n=L\ \Rightarrow\ \lim_{n\to\infty}b_n=L',
        'Nếu dãy (bₙ) bị kẹp giữa hai dãy (aₙ) và (cₙ) cùng tiến tới L thì bₙ cũng tiến tới L. Dùng khi không tính trực tiếp được giới hạn.',
        symbols=[
            (r'a_n,\ c_n', 'hai dãy chặn dưới và chặn trên, cùng giới hạn L'),
            (r'b_n', 'dãy cần tìm giới hạn'),
            (r'L', 'giới hạn chung'),
        ],
        conditions=[
            r'Bất đẳng thức $a_n\le b_n\le c_n$ đúng với mọi $n$ đủ lớn',
            r'Giới hạn của hai dãy chặn phải bằng nhau và hữu hạn',
        ],
        examples=[(
            r'Tính $\lim_{n\to\infty}\dfrac{\sin n}{n}$.',
            [
                r'Vì $|\sin n|\le 1$ nên $0\le \left|\dfrac{\sin n}{n}\right|\le \dfrac{1}{n}$.',
                r'Ta có $\lim_{n\to\infty}0=0$ và $\lim_{n\to\infty}\dfrac{1}{n}=0$.',
                r'Theo nguyên lý kẹp, $\lim_{n\to\infty}\left|\dfrac{\sin n}{n}\right|=0$, suy ra $\lim_{n\to\infty}\dfrac{\sin n}{n}=0$.',
            ],
            r'0',
        )],
        tags=['kẹp', 'squeeze', 'giới hạn', 'dãy số'],
    ),
    F(
        'gioi-han-dac-biet-luong-giac', 'c1-gioi-han', 'c1-vo-cung-be',
        'Giới hạn đặc biệt: sin x / x và số e',
        r'\lim_{x\to 0}\frac{\sin x}{x}=1,\qquad \lim_{x\to 0}\frac{1-\cos x}{x^2}=\frac{1}{2},\qquad \lim_{n\to\infty}\left(1+\frac{1}{n}\right)^n=e',
        'Ba giới hạn nền tảng của Giải tích: sin x chia x tiến tới 1 khi x tiến tới 0; (1 − cos x) chia x² tiến tới 1/2; và (1 + 1/n)ⁿ tiến tới số e.',
        symbols=[
            (r'x', 'góc đo bằng radian'),
            (r'e', 'số Euler, e ≈ 2,71828'),
        ],
        conditions=[
            r'x → 0 và x đo bằng radian (không dùng độ)',
            r'Có thể thay $x$ bởi $u(x)$ miễn là $u(x)\to 0$',
        ],
        examples=[(
            r'Tính $\lim_{x\to 0}\dfrac{\sin 3x}{x}$.',
            [
                r'Nhân tử và mẫu cho 3: $\dfrac{\sin 3x}{x}=3\cdot\dfrac{\sin 3x}{3x}$.',
                r'Đặt $u=3x\to 0$, ta có $\lim_{u\to 0}\dfrac{\sin u}{u}=1$.',
                r'Do đó giới hạn bằng $3\cdot 1=3$.',
            ],
            r'3',
        )],
        tags=['giới hạn đặc biệt', 'sin x/x', 'số e', 'vô cùng bé', 'lượng giác'],
    ),
    F(
        'vo-cung-be-tuong-duong', 'c1-gioi-han', 'c1-vo-cung-be',
        'Vô cùng bé tương đương (x → 0)',
        r'\sin x\sim x,\quad \tan x\sim x,\quad e^x-1\sim x,\quad \ln(1+x)\sim x,\quad 1-\cos x\sim\frac{x^2}{2},\quad (1+x)^\alpha-1\sim\alpha x',
        'Khi x tiến tới 0, mỗi hàm sơ cấp có thể thay bằng vô cùng bé tương đương đơn giản hơn để khử dạng vô định 0/0.',
        symbols=[
            (r'\sim', 'tương đương: tỉ số tiến tới 1'),
            (r'\alpha', 'số mũ thực bất kỳ'),
        ],
        conditions=[
            r'$x\to 0$ (hoặc $f(x)\to 0$ khi thay $x$ bởi $f(x)$)',
            'Chỉ thay tương đương cho thừa số trong tích/thương; với tổng/hiệu phải khai triển đến bậc cần thiết',
        ],
        examples=[(
            r'Tính $\lim_{x\to 0}\dfrac{\ln(1+3x)}{x}$.',
            [
                r'Khi $x\to 0$ thì $3x\to 0$, nên $\ln(1+3x)\sim 3x$.',
                r'Thay vào: $\dfrac{\ln(1+3x)}{x}\sim \dfrac{3x}{x}=3$.',
                r'Vậy giới hạn bằng $3$.',
            ],
            r'3',
        )],
        tags=['vô cùng bé', 'VCB', 'tương đương', 'khai triển', "L'Hôpital"],
    ),
    F(
        'quy-tac-ngat-bac', 'c1-gioi-han', 'c1-vo-cung-be',
        'Quy tắc ngắt bậc (bậc tăng trưởng)',
        r'\ln^{\alpha}x\ll x^{\beta}\ll e^{\gamma x}\qquad (x\to+\infty,\ \alpha>0,\ \beta>0,\ \gamma>0)',
        'Khi x tiến tới dương vô cực, hàm logarit tăng chậm hơn mọi luỹ thừa dương, và luỹ thừa tăng chậm hơn mọi hàm mũ. Dùng để bỏ số hạng tăng chậm khi tính giới hạn vô cực.',
        symbols=[
            (r'\ll', 'nhỏ hơn nhiều về tốc độ tăng trưởng'),
            (r'\alpha,\beta,\gamma', 'các số mũ dương'),
        ],
        conditions=[
            r'$x\to+\infty$ (không áp dụng cho $x\to 0$ hoặc $x\to-\infty$ với $x^\beta$)',
            'Trong tổng/hiệu, giữ lại số hạng có tốc độ tăng lớn nhất',
        ],
        examples=[(
            r'Tính $\lim_{x\to+\infty}\dfrac{x^2+\ln x}{3x^2+e^x}$.',
            [
                r'Chia cả tử và mẫu cho $e^x$: $\dfrac{x^2e^{-x}+e^{-x}\ln x}{3x^2e^{-x}+1}$.',
                r'Theo ngắt bậc, $x^2e^{-x}\to 0$ và $e^{-x}\ln x\to 0$ khi $x\to+\infty$.',
                r'Vậy giới hạn bằng $\dfrac{0+0}{0+1}=0$.',
            ],
            r'0',
        )],
        tags=['ngắt bậc', 'tăng trưởng', 'giới hạn vô cực', 'logarit', 'hàm mũ'],
    ),
    F(
        'dinh-nghia-gioi-han-ham-so', 'c1-gioi-han', 'c1-ham-so',
        'Định nghĩa giới hạn hàm số (ε–δ)',
        r'\lim_{x\to a} f(x)=L \iff \forall\varepsilon>0,\ \exists\delta>0:\ 0<|x-a|<\delta\Rightarrow |f(x)-L|<\varepsilon',
        'Hàm f có giới hạn L khi x tiến tới a nếu với mọi ε > 0 đều có δ > 0 sao cho hễ x nằm trong khoảng δ quanh a (nhưng khác a) thì f(x) cách L ít hơn ε.',
        symbols=[
            (r'a', 'điểm tiến tới (có thể không thuộc tập xác định)'),
            (r'L', 'giới hạn của hàm số'),
            (r'\varepsilon', 'sai số cho trước'),
            (r'\delta', 'bán kính lân cận của a'),
        ],
        conditions=[
            r'$f$ xác định trên một lân cận bị thủng của $a$',
            r'Điều kiện $0<|x-a|$ nghĩa là không xét giá trị tại $x=a$',
        ],
        examples=[(
            r'Chứng minh $\lim_{x\to 2}(2x+1)=5$ theo định nghĩa.',
            [
                r'Ta có $|(2x+1)-5|=|2x-4|=2|x-2|$.',
                r'Với $\varepsilon>0$ tuỳ ý, chọn $\delta=\dfrac{\varepsilon}{2}>0$.',
                r'Khi $0<|x-2|<\delta$ thì $|(2x+1)-5|=2|x-2|<2\delta=\varepsilon$. Vậy giới hạn bằng $5$.',
            ],
            r'5',
        )],
        tags=['định nghĩa', 'epsilon-delta', 'giới hạn hàm số'],
    ),
    F(
        'gioi-han-mot-phia', 'c1-gioi-han', 'c1-ham-so',
        'Giới hạn một phía & điều kiện tồn tại',
        r'\lim_{x\to a}f(x)=L\iff \lim_{x\to a^-}f(x)=\lim_{x\to a^+}f(x)=L',
        'Giới hạn hai phía của f tại a tồn tại khi và chỉ khi giới hạn bên trái và bên phải đều tồn tại và bằng nhau.',
        symbols=[
            (r'a^-', 'x tiến tới a từ bên trái (x < a)'),
            (r'a^+', 'x tiến tới a từ bên phải (x > a)'),
        ],
        conditions=[
            'Cần xét cả hai phía với các hàm chứa giá trị tuyệt đối, căn thức, phần nguyên hoặc hàm ghép',
        ],
        examples=[(
            r'Xét $\lim_{x\to 1}\dfrac{|x-1|}{x-1}$.',
            [
                r'Với $x>1$: $|x-1|=x-1$ nên $\dfrac{|x-1|}{x-1}=1 \Rightarrow \lim_{x\to 1^+}f(x)=1$.',
                r'Với $x<1$: $|x-1|=1-x$ nên $\dfrac{|x-1|}{x-1}=-1 \Rightarrow \lim_{x\to 1^-}f(x)=-1$.',
                r'Hai giới hạn một phía khác nhau ($1\ne -1$), do đó giới hạn hai phía không tồn tại.',
            ],
            r'Không tồn tại',
        )],
        tags=['một phía', 'trái phải', 'giới hạn hàm số'],
    ),
    F(
        'quy-tac-lhopital', 'c1-gioi-han', 'c1-lhopital',
        "Quy tắc L'Hôpital",
        r"\lim_{x\to a}\frac{f(x)}{g(x)}=\lim_{x\to a}\frac{f'(x)}{g'(x)}",
        "Với dạng vô định 0/0 hoặc ∞/∞, giới hạn của thương f/g bằng giới hạn của thương các đạo hàm f'/g' nếu giới hạn sau cùng tồn tại.",
        symbols=[
            (r'f,\ g', 'hai hàm khả vi trên lân cận bị thủng của a'),
            (r"f'(x),\ g'(x)", 'đạo hàm của tử và mẫu (lấy riêng, không phải đạo hàm thương)'),
        ],
        conditions=[
            r'Dạng vô định $\dfrac{0}{0}$ hoặc $\dfrac{\infty}{\infty}$',
            r"$f,\ g$ khả vi và $g'(x)\ne 0$ trên lân cận bị thủng của $a$",
            'Giới hạn vế phải tồn tại (hữu hạn hoặc vô cực); nếu vẫn vô định thì lặp lại',
            'Có thể quy về x → a, a⁺, a⁻, +∞ hoặc −∞',
        ],
        examples=[(
            r"Tính $\lim_{x\to 0}\dfrac{e^x-1-x}{x^2}$.",
            [
                r"Thay $x=0$: tử $=e^0-0-1=0$, mẫu $=0$ → dạng $\dfrac{0}{0}$, dùng L'Hôpital.",
                r"Áp dụng lần 1: $\lim_{x\to 0}\dfrac{e^x-1}{2x}$ — vẫn là $\dfrac{0}{0}$.",
                r"Áp dụng lần 2: $\lim_{x\to 0}\dfrac{e^x}{2}=\dfrac{1}{2}$.",
                r"Vậy $\lim_{x\to 0}\dfrac{e^x-1-x}{x^2}=\dfrac{1}{2}$.",
            ],
            r'\frac{1}{2}',
        )],
        tags=["L'Hôpital", 'lhopital', 'vô định', '0/0', '∞/∞', 'giới hạn hàm số'],
    ),
    F(
        'gioi-han-dang-1-vo-cung', 'c1-gioi-han', 'c1-lhopital',
        'Giới hạn dạng 1^∞ (dùng số e)',
        r'\lim_{x\to a} u(x)^{v(x)}=\exp\!\left(\lim_{x\to a} v(x)\bigl(u(x)-1\bigr)\right)\qquad (u\to 1,\ v\to\infty)',
        'Khi biểu thức có dạng 1 mũ vô cùng, lấy lôgarit để đưa về dạng 0·∞ rồi dùng công thức mũ với giới hạn v·(u − 1).',
        symbols=[
            (r'u(x)', 'hàm cơ số tiến tới 1'),
            (r'v(x)', 'số mũ tiến tới vô cực'),
        ],
        conditions=[
            r'$u(x)\to 1$ và $v(x)\to\infty$ (hoặc $-\infty$)',
            r'Hoặc viết lại $u^v=e^{v\ln u}$ rồi dùng $\ln u\sim u-1$',
        ],
        examples=[(
            r'Tính $\lim_{x\to\infty}\left(1+\dfrac{2}{x}\right)^x$.',
            [
                r'Dạng $1^\infty$ với $u=1+\dfrac{2}{x}$, $v=x$.',
                r'Ta có $v(u-1)=x\cdot\dfrac{2}{x}=2$.',
                r'Vậy giới hạn $=e^{2}$.',
            ],
            r'e^{2}',
        )],
        tags=['1 vô cùng', 'số e', 'vô định', 'giới hạn hàm số'],
    ),
    F(
        'ham-so-lien-tuc', 'c1-gioi-han', 'c1-lien-tuc',
        'Hàm số liên tục tại một điểm',
        r'\lim_{x\to a}f(x)=f(a)',
        'Hàm số liên tục tại a nếu giới hạn của f khi x tiến tới a tồn tại và đúng bằng giá trị của hàm tại a.',
        symbols=[
            (r'a', 'điểm đang xét, thuộc tập xác định của f'),
        ],
        conditions=[
            r'$f$ xác định tại $a$',
            r'$\lim_{x\to a}f(x)$ tồn tại (hai giới hạn một phía bằng nhau)',
            r'Giới hạn đó bằng $f(a)$',
        ],
        examples=[(
            r'Cho $f(x)=\dfrac{x^2-1}{x-1}$ với $x\ne 1$ và $f(1)=m$. Tìm $m$ để $f$ liên tục tại $1$.',
            [
                r'Với $x\ne 1$: $f(x)=\dfrac{(x-1)(x+1)}{x-1}=x+1$.',
                r'$\lim_{x\to 1}f(x)=\lim_{x\to 1}(x+1)=2$.',
                r'Để liên tục tại $1$ cần $f(1)=\lim_{x\to 1}f(x)$, tức $m=2$.',
            ],
            r'm=2',
        )],
        tags=['liên tục', 'hàm số', 'gián đoạn'],
    ),
    F(
        'phan-loai-diem-gian-doan', 'c1-gioi-han', 'c1-lien-tuc',
        'Phân loại điểm gián đoạn',
        r'L_1=\lim_{x\to a^-}f(x),\qquad L_2=\lim_{x\to a^+}f(x)',
        'Điểm gián đoạn loại 1 khi hai giới hạn một phía đều hữu hạn (bỏ được nếu L₁ = L₂, nhảy nếu L₁ ≠ L₂). Loại 2 khi ít nhất một giới hạn một phía bằng vô cực hoặc không tồn tại.',
        symbols=[
            (r'L_1', 'giới hạn bên trái tại a'),
            (r'L_2', 'giới hạn bên phải tại a'),
        ],
        conditions=[
            r'Loại 1 – bỏ được: $L_1=L_2$ hữu hạn nhưng $f(a)$ không xác định hoặc $\ne L_1$',
            r'Loại 1 – nhảy: $L_1\ne L_2$ và cả hai hữu hạn',
            r'Loại 2: một phía bằng $\pm\infty$ hoặc dao động không có giới hạn (vd. $\sin(1/x)$)',
        ],
        examples=[(
            r'Phân loại điểm gián đoạn của $f(x)=\dfrac{1}{x}$ tại $x=0$ và của $f(x)=\dfrac{\sin x}{x}$ tại $x=0$ (với $f(0)=1$).',
            [
                r'Với $g(x)=\dfrac{1}{x}$: $\lim_{x\to 0^+}g(x)=+\infty$, $\lim_{x\to 0^-}g(x)=-\infty$ → gián đoạn loại 2.',
                r'Với $f(x)=\dfrac{\sin x}{x}$: $\lim_{x\to 0}f(x)=1=f(0)$ → thực ra liên tục tại $0$.',
                r'Nếu không định nghĩa $f(0)=1$ thì đó là gián đoạn loại 1 bỏ được.',
            ],
            r'1/x: loại 2; sin x/x: bỏ được',
        )],
        tags=['gián đoạn', 'phân loại', 'liên tục'],
    ),
    F(
        'dinh-ly-bolzano-weierstrass', 'c1-gioi-han', 'c1-lien-tuc',
        'Định lý Bolzano–Cauchy & Weierstrass',
        r'f\in C[a,b],\ f(a)f(b)<0\ \Rightarrow\ \exists c\in(a,b):\ f(c)=0',
        'Hàm liên tục trên đoạn [a, b] nhận mọi giá trị trung gian giữa f(a) và f(b). Đặc biệt, nếu f(a) và f(b) trái dấu thì phương trình f(x) = 0 có ít nhất một nghiệm trong (a, b). Hàm liên tục trên đoạn đóng còn đạt giá trị lớn nhất và nhỏ nhất.',
        symbols=[
            (r'C[a,b]', 'tập các hàm liên tục trên đoạn [a, b]'),
            (r'c', 'điểm nghiệm trung gian'),
        ],
        conditions=[
            r'$f$ liên tục trên toàn bộ đoạn $[a,b]$',
            r'$f(a)$ và $f(b)$ trái dấu (cho kết luận có nghiệm)',
        ],
        examples=[(
            r'Chứng minh phương trình $x^3+x-1=0$ có ít nhất một nghiệm trong $(0,1)$.',
            [
                r'Xét $f(x)=x^3+x-1$, là hàm đa thức nên liên tục trên $[0,1]$.',
                r'$f(0)=-1<0$ và $f(1)=1+1-1=1>0$.',
                r'Vì $f(0)f(1)<0$, định lý Bolzano–Cauchy cho $c\in(0,1)$ với $f(c)=0$.',
            ],
            r'x\in(0,1):\ x^3+x-1=0',
        )],
        tags=['Bolzano', 'giá trị trung gian', 'Weierstrass', 'liên tục', 'nghiệm'],
    ),
]
# ---------------------------------------------------------------- CHƯƠNG 2
SEED_FORMULAS += [
    F(
        'dinh-nghia-dao-ham', 'c2-dao-ham', 'c2-dinh-nghia',
        'Định nghĩa đạo hàm tại một điểm',
        r"f'(x_0)=\lim_{\Delta x\to 0}\frac{f(x_0+\Delta x)-f(x_0)}{\Delta x}=\lim_{x\to x_0}\frac{f(x)-f(x_0)}{x-x_0}",
        'Đạo hàm của f tại x₀ là giới hạn của tỉ số biến thiên (số gia hàm chia số gia đối số) khi số gia đối số tiến tới 0.',
        symbols=[
            (r'x_0', 'điểm lấy đạo hàm'),
            (r'\Delta x', 'số gia của biến, tiến tới 0'),
            (r'\Delta y=f(x_0+\Delta x)-f(x_0)', 'số gia của hàm số'),
            (r"f'(x_0)", 'đạo hàm tại x₀ (hệ số góc tiếp tuyến)'),
        ],
        conditions=[
            r'$f$ xác định trên một lân cận của $x_0$',
            'Giới hạn tỉ số tồn tại hữu hạn (khi đó f khả vi tại x₀)',
        ],
        examples=[(
            r"Tính $f'(2)$ với $f(x)=x^2$ theo định nghĩa.",
            [
                r"$f'(2)=\lim_{x\to 2}\dfrac{x^2-4}{x-2}=\lim_{x\to 2}\dfrac{(x-2)(x+2)}{x-2}$.",
                r"Rút gọn: $\lim_{x\to 2}(x+2)=4$.",
                r"Vậy $f'(2)=4$.",
            ],
            r'4',
        )],
        tags=['định nghĩa', 'đạo hàm', 'tỉ số biến thiên'],
    ),
    F(
        'quy-tac-tich-thuong', 'c2-dao-ham', 'c2-dinh-nghia',
        'Quy tắc tích, thương và hàm hợp (chain rule)',
        r"(uv)'=u'v+uv',\qquad \left(\frac{u}{v}\right)'=\frac{u'v-uv'}{v^2},\qquad \bigl(f(g(x))\bigr)'=f'(g(x))\cdot g'(x)",
        'Ba quy tắc cơ bản để lấy đạo hàm của tích, thương và hàm hợp nhiều lớp.',
        symbols=[
            (r'u,\ v', 'các hàm khả vi của x'),
            (r'g(x)', 'hàm bên trong; đạo hàm nhân thêm $g\'(x)$ theo quy tắc dây xích'),
        ],
        conditions=[
            r'$u,v$ khả vi; với thương cần $v\ne 0$',
            'Hàm hợp f∘g khả vi khi g khả vi tại x và f khả vi tại g(x)',
        ],
        examples=[(
            r"Tính đạo hàm của $y=(x^2+1)\sin x$.",
            [
                r"Đặt $u=x^2+1\Rightarrow u'=2x$; $v=\sin x\Rightarrow v'=\cos x$.",
                r"$y'=u'v+uv'=2x\sin x+(x^2+1)\cos x$.",
                r"Kết quả: $y'=2x\sin x+(x^2+1)\cos x$.",
            ],
            r"2x\sin x+(x^2+1)\cos x",
        )],
        tags=['quy tắc', 'tích', 'thương', 'hàm hợp', 'chain rule'],
    ),
    F(
        'dao-ham-ham-an-nguoc', 'c2-dao-ham', 'c2-dinh-nghia',
        'Đạo hàm hàm ẩn & hàm ngược',
        r"\frac{dy}{dx}=-\frac{F_x(x,y)}{F_y(x,y)},\qquad \bigl(f^{-1}\bigr)'(y)=\frac{1}{f'(x)},\quad y=f(x)",
        'Với phương trình ẩn F(x, y) = 0, lấy đạo hàm hai vế theo x rồi giải ra y′ (hoặc dùng công thức F_x, F_y). Với hàm ngược, đạo hàm bằng nghịch đảo đạo hàm tại điểm tương ứng.',
        symbols=[
            (r'F_x,\ F_y', 'đạo hàm riêng của F theo x và theo y'),
            (r'f^{-1}', 'hàm ngược của f'),
        ],
        conditions=[
            r'$F_y\ne 0$ (định lý hàm ẩn)',
            r"$f'(x)\ne 0$ để hàm ngược khả vi tại $y=f(x)$",
        ],
        examples=[(
            r"Cho $x^2+y^2=25$. Tính $y'$ tại điểm $(3,4)$.",
            [
                r"Lấy đạo hàm hai vế theo $x$: $2x+2y\,y'=0$.",
                r"Suy ra $y'=-\dfrac{x}{y}$.",
                r"Tại $(3,4)$: $y'=-\dfrac{3}{4}$.",
            ],
            r"-\frac{3}{4}",
        )],
        tags=['hàm ẩn', 'hàm ngược', 'đạo hàm', 'vi phân'],
    ),
    F(
        'bang-dao-ham-co-ban', 'c2-dao-ham', 'c2-co-ban',
        'Bảng đạo hàm các hàm sơ cấp',
        r"(x^\alpha)'=\alpha x^{\alpha-1},\ \ (e^x)'=e^x,\ \ (a^x)'=a^x\ln a,\ \ (\ln x)'=\frac{1}{x},\ \ (\sin x)'=\cos x,\ \ (\cos x)'=-\sin x",
        'Các công thức đạo hàm nền tảng của luỹ thừa, hàm mũ, logarit và hàm lượng giác dùng thường xuyên.',
        symbols=[
            (r'\alpha', 'số mũ thực'),
            (r'a', r'cơ số hàm mũ, $a>0,\ a\ne 1$'),
        ],
        conditions=[
            r'$x>0$ với $x^\alpha$ và $\ln x$ tổng quát',
            r'Góc $x$ đo bằng radian',
        ],
        examples=[(
            r"Tính đạo hàm của $f(x)=x^3\ln x$.",
            [
                r"Áp dụng quy tắc tích với $u=x^3$, $v=\ln x$: $u'=3x^2$, $v'=\dfrac{1}{x}$.",
                r"$f'(x)=3x^2\ln x+x^3\cdot\dfrac{1}{x}$.",
                r"$f'(x)=3x^2\ln x+x^2=x^2(3\ln x+1)$.",
            ],
            r"x^2(3\ln x+1)",
        )],
        tags=['bảng đạo hàm', 'sơ cấp', 'luỹ thừa', 'lượng giác', 'logarit'],
    ),
    F(
        'dao-ham-luong-giac-mo-rong', 'c2-dao-ham', 'c2-co-ban',
        'Đạo hàm tan, cot và hàm lượng giác ngược',
        r"(\tan x)'=\frac{1}{\cos^2 x}=1+\tan^2x,\qquad (\arcsin x)'=\frac{1}{\sqrt{1-x^2}},\qquad (\arctan x)'=\frac{1}{1+x^2}",
        'Đạo hàm của tan, cot, arcsin, arccos, arctan — các công thức bổ sung cho bảng đạo hàm cơ bản.',
        symbols=[
            (r'\arcsin x,\ \arctan x', 'hàm lượng giác ngược, $|x|<1$ với arcsin'),
        ],
        conditions=[
            r'$\tan x,\cot x$ xác định (mẫu khác 0)',
            r'$\arcsin x$: $-1<x<1$; $\arctan x$: mọi $x\in\mathbb{R}$',
        ],
        examples=[(
            r"Tính đạo hàm của $y=\arctan(2x)$.",
            [
                r"Đặt $u=2x$, $u'=2$.",
                r"$y'=\dfrac{1}{1+u^2}\cdot u'=\dfrac{2}{1+4x^2}$.",
            ],
            r"\frac{2}{1+4x^2}",
        )],
        tags=['đạo hàm', 'lượng giác', 'lượng giác ngược', 'arctan', 'arcsin'],
    ),
    F(
        'dao-ham-cap-cao-leibniz', 'c2-dao-ham', 'c2-cap-cao',
        'Đạo hàm cấp cao & công thức Leibniz',
        r"(uv)^{(n)}=\sum_{k=0}^{n}\binom{n}{k}u^{(k)}v^{(n-k)}",
        'Đạo hàm cấp n của tích hai hàm được tính theo công thức Leibniz, tương tự nhị thức Newton.',
        symbols=[
            (r'u^{(k)}', 'đạo hàm cấp k của u (với $u^{(0)}=u$)'),
            (r'\binom{n}{k}', 'tổ hợp chập k của n'),
        ],
        conditions=['u, v khả vi đến cấp n trong lân cận đang xét'],
        examples=[(
            r"Tính đạo hàm cấp 2 của $y=x e^x$.",
            [
                r"$y'=e^x+x e^x=(x+1)e^x$.",
                r"$y''=e^x+(x+1)e^x=(x+2)e^x$.",
                r"Hoặc dùng Leibniz: $y''=x''e^x+2x'(e^x)'+x(e^x)''=0+2e^x+xe^x=(x+2)e^x$.",
            ],
            r"(x+2)e^x",
        )],
        tags=['đạo hàm cấp cao', 'Leibniz', 'cấp hai'],
    ),
    F(
        'vi-phan-toan-phan-1bien', 'c2-dao-ham', 'c2-cap-cao',
        'Vi phân & xấp xỉ tuyến tính',
        r"df=f'(x)\,dx,\qquad f(x_0+\Delta x)\approx f(x_0)+f'(x_0)\,\Delta x",
        'Vi phân của f là f′(x) nhân với vi phân dx của biến. Công thức xấp xỉ tuyến tính dùng để tính gần đúng giá trị hàm gần x₀.',
        symbols=[
            (r'dx', 'vi phân của biến độc lập (số gia nhỏ)'),
            (r'df', 'vi phân của hàm số'),
            (r'\Delta x', 'số gia thực tế của đối số'),
        ],
        conditions=[
            r'$f$ khả vi tại $x_0$',
            r'$\Delta x$ đủ nhỏ thì sai số $o(\Delta x)$ không đáng kể',
        ],
        examples=[(
            r"Tính gần đúng $\sqrt{4.02}$.",
            [
                r"Chọn $f(x)=\sqrt{x}$, $x_0=4$, $\Delta x=0{,}02$.",
                r"$f(4)=2$, $f'(x)=\dfrac{1}{2\sqrt{x}}\Rightarrow f'(4)=\dfrac{1}{4}$.",
                r"$\sqrt{4{,}02}\approx 2+\dfrac{1}{4}\cdot 0{,}02=2{,}005$.",
            ],
            r'2{,}005',
        )],
        tags=['vi phân', 'xấp xỉ', 'tuyến tính', 'tính gần đúng'],
    ),
    F(
        'dinh-ly-rolle', 'c2-dao-ham', 'c2-trung-binh',
        'Định lý Rolle',
        r"f\in C[a,b],\ f\in D(a,b),\ f(a)=f(b)\ \Rightarrow\ \exists c\in(a,b):\ f'(c)=0",
        'Nếu hàm liên tục trên [a, b], khả vi trên (a, b) và hai đầu mút bằng nhau thì có ít nhất một điểm trong (a, b) mà đạo hàm bằng 0 (tiếp tuyến nằm ngang).',
        symbols=[
            (r'c', 'điểm tới hạn trong khoảng mở (a, b)'),
            (r'C[a,b]', 'hàm liên tục trên đoạn [a, b]'),
        ],
        conditions=[
            r'Liên tục trên đoạn đóng $[a,b]$',
            r'Khả vi trên khoảng mở $(a,b)$',
            r'$f(a)=f(b)$',
        ],
        examples=[(
            r"Kiểm tra định lý Rolle cho $f(x)=x^2-4x+3$ trên $[1,3]$.",
            [
                r"$f$ là đa thức nên liên tục trên $[1,3]$, khả vi trên $(1,3)$.",
                r"$f(1)=0$, $f(3)=0$ nên $f(1)=f(3)$.",
                r"$f'(x)=2x-4=0\Rightarrow x=2\in(1,3)$. Vậy $c=2$.",
            ],
            r'c=2',
        )],
        tags=['Rolle', 'định lý', 'giá trị trung bình', 'cực trị'],
    ),
    F(
        'dinh-ly-lagrange', 'c2-dao-ham', 'c2-trung-binh',
        'Định lý Lagrange (giá trị trung bình)',
        r"f(b)-f(a)=f'(c)(b-a),\qquad c\in(a,b)",
        'Trên một khoảng, tỉ số biến thiên trung bình bằng đạo hàm tại một điểm trung gian nào đó — hệ số góc của dây cung bằng hệ số góc của tiếp tuyến song song.',
        symbols=[
            (r'c', 'điểm trung gian $a<c<b$'),
            (r'\dfrac{f(b)-f(a)}{b-a}', 'tốc độ biến thiên trung bình trên $[a,b]$'),
        ],
        conditions=[
            r'$f$ liên tục trên $[a,b]$ và khả vi trên $(a,b)$',
            r"Công thức tương đương $f'(c)=\dfrac{f(b)-f(a)}{b-a}$",
        ],
        examples=[(
            r"Áp dụng định lý Lagrange cho $f(x)=\sqrt{x}$ trên $[0,4]$.",
            [
                r"$f$ liên tục trên $[0,4]$, khả vi trên $(0,4)$.",
                r"$\dfrac{f(4)-f(0)}{4-0}=\dfrac{2-0}{4}=\dfrac{1}{2}$.",
                r"$f'(c)=\dfrac{1}{2\sqrt{c}}=\dfrac{1}{2}\Rightarrow \sqrt{c}=1\Rightarrow c=1\in(0,4)$.",
            ],
            r'c=1',
        )],
        tags=['Lagrange', 'giá trị trung bình', 'định lý', 'đạo hàm'],
    ),
    F(
        'ung-dung-cuc-tri-dao-ham', 'c2-dao-ham', 'c2-ung-dung',
        'Cực trị & dấu đạo hàm bậc hai',
        r"f'(x_0)=0,\qquad f''(x_0)>0\Rightarrow \text{min},\qquad f''(x_0)<0\Rightarrow \text{max}",
        'Điểm tới hạn là nơi đạo hàm bằng 0 hoặc không tồn tại. Dấu của đạo hàm bậc hai tại điểm tới hạn cho biết đó là cực tiểu (lõm lên) hay cực đại (lõm xuống).',
        symbols=[
            (r'x_0', 'điểm tới hạn, $f\'(x_0)=0$'),
            (r"f''(x_0)", 'đạo hàm cấp hai tại $x_0$'),
        ],
        conditions=[
            r'$f$ khả vi tới cấp 2 quanh $x_0$',
            r"Nếu $f''(x_0)=0$ thì tiêu chuẩn này không kết luận, cần xét dấu $f'$ hoặc đạo hàm cấp cao hơn",
        ],
        examples=[(
            r"Tìm cực trị của $f(x)=x^3-3x$.",
            [
                r"$f'(x)=3x^2-3=3(x-1)(x+1)=0\Rightarrow x=\pm 1$.",
                r"$f''(x)=6x$: $f''(1)=6>0\Rightarrow$ cực tiểu tại $x=1$, $f(1)=-2$.",
                r"$f''(-1)=-6<0\Rightarrow$ cực đại tại $x=-1$, $f(-1)=2$.",
            ],
            r"CT: (1,-2);\ CĐ: (-1,2)",
        )],
        tags=['cực trị', 'cực đại', 'cực tiểu', 'ứng dụng', 'đạo hàm'],
    ),
    F(
        'dao-ham-logarit', 'c2-dao-ham', 'c2-ung-dung',
        'Đạo hàm lôgarit (logarithmic differentiation)',
        r"y=f(x)^{g(x)}\ \Rightarrow\ \frac{y'}{y}=g'(x)\ln f(x)+g(x)\frac{f'(x)}{f(x)}",
        'Với hàm có dạng luỹ thừa phụ thuộc biến (u^v), lấy ln hai vế rồi đạo hàm ẩn để đưa về tổng đạo hàm đơn giản.',
        symbols=[
            (r'f(x)', 'cơ số phụ thuộc x, $f(x)>0$'),
            (r'g(x)', 'số mũ phụ thuộc x'),
        ],
        conditions=[
            r'$f(x)>0$ trên khoảng đang xét để $\ln f(x)$ xác định',
            r'$f,g$ khả vi',
        ],
        examples=[(
            r"Tính đạo hàm của $y=x^x$ với $x>0$.",
            [
                r"Lấy $\ln$: $\ln y=x\ln x$.",
                r"Đạo hàm hai vế: $\dfrac{y'}{y}=\ln x+1$.",
                r"$y'=x^x(\ln x+1)$.",
            ],
            r"x^x(\ln x+1)",
        )],
        tags=['logarit', 'luỹ thừa', 'đạo hàm', 'x^x'],
    ),
]
# ---------------------------------------------------------------- CHƯƠNG 3
SEED_FORMULAS += [
    F(
        'bang-nguyen-ham-co-ban', 'c3-tich-phan', 'c3-nguyen-ham',
        'Bảng nguyên hàm cơ bản',
        r'\int x^\alpha\,dx=\frac{x^{\alpha+1}}{\alpha+1}+C\ (\alpha\ne-1),\quad \int\frac{dx}{x}=\ln|x|+C,\quad \int e^x\,dx=e^x+C,\quad \int \cos x\,dx=\sin x+C',
        'Các nguyên hàm nền tảng của luỹ thừa, phân thức, hàm mũ và lượng giác — nền tảng để tính mọi tích phân.',
        symbols=[
            (r'C', 'hằng số tích phân tuỳ ý'),
            (r'\alpha', 'số mũ thực khác −1'),
        ],
        conditions=[
            r'$\alpha\ne -1$ trong công thức luỹ thừa',
            r'$\ln|x|$ dùng giá trị tuyệt đối để xác định cả khi $x<0$',
            r'Mỗi nguyên hàm sai khác nhau hằng số $C$',
        ],
        examples=[(
            r"Tính $\int\left(3x^2-\dfrac{2}{x}+e^x\right)\mathrm{d}x$.",
            [
                r"Tích phân từng hạng: $\int 3x^2dx=3\cdot\dfrac{x^3}{3}=x^3$.",
                r"$\int\dfrac{2}{x}dx=2\ln|x|$; $\int e^x dx=e^x$.",
                r"Vậy kết quả $x^3-2\ln|x|+e^x+C$.",
            ],
            r"x^3-2\ln|x|+e^x+C",
        )],
        tags=['nguyên hàm', 'bảng cơ bản', 'tích phân bất định'],
    ),
    F(
        'nguyen-ham-luong-giac-mo-rong', 'c3-tich-phan', 'c3-nguyen-ham',
        'Nguyên hàm lượng giác & hạ bậc',
        r'\int\frac{dx}{\cos^2x}=\tan x+C,\qquad \int\sin^2x\,dx=\frac{x}{2}-\frac{\sin 2x}{4}+C,\qquad \int\frac{dx}{a^2+x^2}=\frac{1}{a}\arctan\frac{x}{a}+C',
        'Các nguyên hàm lượng giác thường gặp và công thức hạ bậc để tích phân bình phương sin, cos.',
        symbols=[
            (r'a', 'hằng số dương $a\ne 0$'),
            (r'\sin^2x=\dfrac{1-\cos 2x}{2}', 'công thức hạ bậc'),
        ],
        conditions=[
            r'$a\ne 0$ trong công thức arctan',
            r'Biến đổi hạ bậc trước khi tích phân $\sin^m x\cos^n x$ với m, n chẵn',
        ],
        examples=[(
            r"Tính $\int\sin^2x\,dx$.",
            [
                r"Dùng hạ bậc: $\sin^2x=\dfrac{1-\cos 2x}{2}$.",
                r"$\int\left(\dfrac{1}{2}-\dfrac{\cos 2x}{2}\right)dx=\dfrac{x}{2}-\dfrac{\sin 2x}{4}+C$.",
            ],
            r"\frac{x}{2}-\frac{\sin 2x}{4}+C",
        )],
        tags=['nguyên hàm', 'lượng giác', 'hạ bậc'],
    ),
    F(
        'tich-phan-doi-bien', 'c3-tich-phan', 'c3-phuong-phap',
        'Phương pháp đổi biến số (u-substitution)',
        r"\int f\bigl(u(x)\bigr)u'(x)\,dx=\int f(u)\,du,\qquad u=u(x)",
        'Đổi biến để đưa tích phân về dạng cơ bản: đặt u = u(x), tính du = u′(x)dx rồi thay toàn bộ biểu thức theo u.',
        symbols=[
            (r'u(x)', 'biến mới, hàm khả vi của x'),
            (r'du', 'vi phân của biến mới, $du=u\'(x)dx$'),
        ],
        conditions=[
            r'Hàm $u(x)$ khả vi liên tục trên miền tích phân',
            'Sau khi đổi biến phải thay hết x và dx theo u, du (hoặc đổi cận nếu là tích phân xác định)',
        ],
        examples=[(
            r"Tính $\int 2x\cos(x^2)\,dx$.",
            [
                r"Đặt $u=x^2\Rightarrow du=2x\,dx$.",
                r"Tích phân trở thành $\int\cos u\,du=\sin u+C$.",
                r"Thay lại $u=x^2$: $\sin(x^2)+C$.",
            ],
            r"\sin(x^2)+C",
        )],
        tags=['đổi biến', 'u-substitution', 'tích phân', 'nguyên hàm'],
    ),
    F(
        'tich-phan-tung-phan', 'c3-tich-phan', 'c3-phuong-phap',
        'Tích phân từng phần (Integration by Parts)',
        r'\int u\,dv=uv-\int v\,du',
        'Đảo chiều quy tắc đạo hàm của tích để tính tích phân của tích hai hàm, thường dùng với đa thức nhân hàm mũ hoặc lượng giác.',
        symbols=[
            (r'u', 'hàm chọn để lấy đạo hàm ($du$ đơn giản hơn)'),
            (r'dv', 'phần còn lại chọn để lấy nguyên hàm ($v$)'),
        ],
        conditions=[
            r'Chọn $u$ theo thứ tự ưu tiên: logarit, đa thức, lượng giác, hàm mũ (LIATE)',
            r'Có thể lặp lại nhiều lần, hoặc dùng vòng lặp để giải phương trình với tích phân cần tìm',
        ],
        examples=[(
            r"Tính $\int x e^x\,dx$.",
            [
                r"Đặt $u=x\Rightarrow du=dx$; $dv=e^x dx\Rightarrow v=e^x$.",
                r"$\int x e^x dx=x e^x-\int e^x dx$.",
                r"$=x e^x-e^x+C=e^x(x-1)+C$.",
            ],
            r"e^x(x-1)+C",
        )],
        tags=['tích phân từng phần', 'từng phần', 'nguyên hàm', 'IBP'],
    ),
    F(
        'tich-phan-ham-huu-ti', 'c3-tich-phan', 'c3-phuong-phap',
        'Tích phân hàm hữu tỉ (phân tích phân thức đơn giản)',
        r'\frac{P(x)}{Q(x)}=\sum\frac{A_i}{(x-a_i)^{k}}+\sum\frac{B_jx+C_j}{(x^2+px+q)^{m}}',
        'Phân tích phân thức hữu tỉ thành tổng các phân thức đơn giản rồi tích phân từng phần bằng logarit hoặc arctan.',
        symbols=[
            (r'P,Q', 'đa thức, bậc P nhỏ hơn bậc Q (nếu không thì chia đa thức trước)'),
            (r'a_i', 'nghiệm thực của mẫu'),
        ],
        conditions=[
            'Bậc tử nhỏ hơn bậc mẫu; nếu không, thực hiện phép chia đa thức',
            r'Phân tích mẫu thành nhân tử bậc 1 và bậc 2 vô nghiệm thực',
        ],
        examples=[(
            r"Tính $\int\dfrac{x+1}{x^2-1}\,dx$ (với $x\ne\pm 1$).",
            [
                r"Phân tích: $\dfrac{x+1}{(x-1)(x+1)}=\dfrac{1}{x-1}$.",
                r"$\int\dfrac{dx}{x-1}=\ln|x-1|+C$.",
            ],
            r"\ln|x-1|+C",
        )],
        tags=['hữu tỉ', 'phân thức', 'tích phân', 'đồng nhất hệ số'],
    ),
    F(
        'dinh-nghia-tich-phan-xac-dinh', 'c3-tich-phan', 'c3-xac-dinh',
        'Định nghĩa tích phân xác định (Riemann)',
        r'\int_a^b f(x)\,dx=\lim_{n\to\infty}\sum_{i=1}^{n}f(x_i)\Delta x,\qquad \Delta x=\frac{b-a}{n}',
        'Tích phân xác định là giới hạn của tổng Riemann khi chia đoạn [a, b] thành n phần đều và cho n tiến tới vô cực.',
        symbols=[
            (r'\Delta x', 'độ dài mỗi đoạn nhỏ $(b-a)/n$'),
            (r'x_i', 'điểm lấy mẫu trong đoạn thứ i'),
            (r'[a,b]', 'đoạn lấy tích phân'),
        ],
        conditions=[
            r'$f$ liên tục (hoặc khả tích) trên $[a,b]$',
            r'$\int_a^a f=0$, $\int_a^b f=-\int_b^a f$',
        ],
        examples=[(
            r"Dùng định nghĩa tính $\int_0^1 x\,dx$.",
            [
                r"Chia $[0,1]$ thành $n$ phần, $\Delta x=\dfrac{1}{n}$, chọn $x_i=\dfrac{i}{n}$.",
                r"Tổng Riemann: $\sum_{i=1}^n \dfrac{i}{n}\cdot\dfrac{1}{n}=\dfrac{1}{n^2}\cdot\dfrac{n(n+1)}{2}$.",
                r"Cho $n\to\infty$: $\dfrac{n(n+1)}{2n^2}\to\dfrac{1}{2}$. Vậy $\int_0^1 x\,dx=\dfrac{1}{2}$.",
            ],
            r'\frac{1}{2}',
        )],
        tags=['định nghĩa', 'Riemann', 'tích phân xác định', 'tổng tích phân'],
    ),
    F(
        'tich-phan-newton-leibniz', 'c3-tich-phan', 'c3-xac-dinh',
        'Công thức Newton–Leibniz (Định lý cơ bản)',
        r"\int_a^b f(x)\,dx=F(b)-F(a)=\Bigl[F(x)\Bigr]_a^b,\qquad F'(x)=f(x)",
        'Tích phân xác định của f trên [a, b] bằng hiệu giá trị của một nguyên hàm F tại hai đầu mút.',
        symbols=[
            (r'F', 'một nguyên hàm bất kỳ của $f$: $F\'=f$'),
            (r'[F(x)]_a^b', 'ký hiệu $F(b)-F(a)$'),
        ],
        conditions=[
            r'$f$ liên tục trên $[a,b]$',
            r'Mọi nguyên hàm $F$ đều cho cùng kết quả (hằng số $C$ triệt tiêu)',
        ],
        examples=[(
            r"Tính $\int_1^3 (2x+1)\,dx$.",
            [
                r"Nguyên hàm: $F(x)=x^2+x$.",
                r"$F(3)-F(1)=(9+3)-(1+1)=12-2=10$.",
                r"Vậy tích phân bằng $10$.",
            ],
            r'10',
        )],
        tags=['Newton-Leibniz', 'Newton', 'Leibniz', 'tích phân xác định', 'FTC'],
    ),
    F(
        'tich-phan-xac-dinh-doi-bien', 'c3-tich-phan', 'c3-xac-dinh',
        'Đổi biến & từng phần trong tích phân xác định',
        r"\int_a^b f(u(x))u'(x)\,dx=\int_{u(a)}^{u(b)}f(u)\,du,\qquad \int_a^b u\,dv=\Bigl[uv\Bigr]_a^b-\int_a^b v\,du",
        'Với tích phân xác định, khi đổi biến phải đổi cả hai cận; khi tích phân từng phần phải thay cận vào phần uv.',
        symbols=[
            (r'u(a),u(b)', 'cận mới sau khi đổi biến'),
        ],
        conditions=[
            r'Đổi cận ở đổi biến; không quên thay cận khi tính phần $uv$',
            r'Áp dụng điều kiện của từng phương pháp như tích phân bất định',
        ],
        examples=[(
            r"Tính $\int_0^1 x e^{x^2}\,dx$.",
            [
                r"Đặt $u=x^2\Rightarrow du=2x\,dx$; đổi cận $x=0\to u=0$, $x=1\to u=1$.",
                r"$\int_0^1 x e^{x^2}dx=\dfrac{1}{2}\int_0^1 e^u du$.",
                r"$=\dfrac{1}{2}\Bigl[e^u\Bigr]_0^1=\dfrac{1}{2}(e-1)$.",
            ],
            r"\frac{e-1}{2}",
        )],
        tags=['đổi biến', 'đổi cận', 'từng phần', 'tích phân xác định'],
    ),
    F(
        'dien-tich-hinh-phang', 'c3-tich-phan', 'c3-ung-dung',
        'Diện tích hình phẳng (giữa hai đường cong)',
        r'S=\int_a^b\bigl|f(x)-g(x)\bigr|\,dx',
        'Diện tích miền phẳng giới hạn bởi hai đồ thị y = f(x), y = g(x) và hai đường x = a, x = b; nếu biết đường nào nằm trên thì bỏ dấu giá trị tuyệt đối.',
        symbols=[
            (r'S', 'diện tích miền phẳng'),
            (r'f(x)-g(x)', 'khoảng cách thẳng đứng giữa hai đồ thị'),
        ],
        conditions=[
            r'Xác định hoành độ giao điểm để chia đoạn và xử lý dấu $\bigl|f-g\bigr|$',
            r'Các hàm liên tục trên $[a,b]$',
        ],
        examples=[(
            r"Tính diện tích giới hạn bởi $y=x^2$ và $y=x$ trên $[0,1]$.",
            [
                r"Trên $[0,1]$, $x\ge x^2$ nên $S=\int_0^1(x-x^2)dx$.",
                r"$=\Bigl[\dfrac{x^2}{2}-\dfrac{x^3}{3}\Bigr]_0^1=\dfrac{1}{2}-\dfrac{1}{3}$.",
                r"$S=\dfrac{1}{6}$.",
            ],
            r'\frac{1}{6}',
        )],
        tags=['diện tích', 'hình phẳng', 'ứng dụng', 'tích phân'],
    ),
    F(
        'the-tich-tron-xoay', 'c3-tich-phan', 'c3-ung-dung',
        'Thể tích vật thể tròn xoay (phương pháp đĩa)',
        r'V=\pi\int_a^b\bigl[f(x)\bigr]^2\,dx,\qquad V=\pi\int_a^b\bigl(f^2(x)-g^2(x)\bigr)\,dx',
        'Quay hình phẳng quanh trục Ox tạo vật thể tròn xoay; thiết diện vuông góc trục là hình tròn/ hình vành khăn.',
        symbols=[
            (r'V', 'thể tích vật thể tròn xoay'),
            (r'f^2-g^2', 'bán kính ngoài trừ bán kính trong (washer)'),
        ],
        conditions=[
            r'Quay quanh $Ox$; nếu quay quanh $Oy$ dùng $x=f(y)$ hoặc phương pháp vỏ trụ',
            r'$f$ liên tục, không âm trên $[a,b]$ với công thức đĩa',
        ],
        examples=[(
            r"Tính thể tích khi quay $y=\sqrt{x}$ trên $[0,4]$ quanh trục $Ox$.",
            [
                r"$V=\pi\int_0^4 (\sqrt{x})^2dx=\pi\int_0^4 x\,dx$.",
                r"$=\pi\Bigl[\dfrac{x^2}{2}\Bigr]_0^4=\pi\cdot 8$.",
                r"$V=8\pi$.",
            ],
            r'8\pi',
        )],
        tags=['thể tích', 'tròn xoay', 'ứng dụng', 'tích phân', 'đĩa'],
    ),
    F(
        'do-dai-cung', 'c3-tich-phan', 'c3-ung-dung',
        'Độ dài cung đường cong',
        r"L=\int_a^b\sqrt{1+\bigl(f'(x)\bigr)^2}\,dx,\qquad L=\int_{\alpha}^{\beta}\sqrt{\bigl(x'(t)\bigr)^2+\bigl(y'(t)\bigr)^2}\,dt",
        'Độ dài cung của đồ thị y = f(x) hoặc đường cong tham số (x(t), y(t)) được tính bằng tích phân phần tử cung ds.',
        symbols=[
            (r'ds', r'vi phân độ dài cung: $\sqrt{(dx)^2+(dy)^2}$'),
            (r'L', 'độ dài cung'),
        ],
        conditions=[
            r'$f$ khả vi liên tục trên $[a,b]$ (hàm tham số khả vi liên tục)',
        ],
        examples=[(
            r"Tính độ dài cung $y=\dfrac{2}{3}x^{3/2}$ trên $[0,3]$.",
            [
                r"$y'=\sqrt{x}\Rightarrow 1+(y')^2=1+x$.",
                r"$L=\int_0^3\sqrt{1+x}\,dx=\Bigl[\dfrac{2}{3}(1+x)^{3/2}\Bigr]_0^3$.",
                r"$=\dfrac{2}{3}(8-1)=\dfrac{14}{3}$.",
            ],
            r'\frac{14}{3}',
        )],
        tags=['độ dài cung', 'ứng dụng', 'tích phân'],
    ),
    F(
        'tich-phan-suy-rong', 'c3-tich-phan', 'c3-suy-rong',
        'Tích phân suy rộng & tiêu chuẩn p',
        r'\int_a^{+\infty}\frac{dx}{x^p}\ \text{HT}\iff p>1\ (a>0),\qquad \int_1^{+\infty}\frac{dx}{x^p}=\frac{1}{p-1}\ (p>1)',
        'Tích phân suy rộng mở rộng tích phân cho miền vô hạn hoặc hàm không bị chặn. Tích phân 1/xᵖ trên [1, +∞) hội tụ khi và chỉ khi p > 1.',
        symbols=[
            (r'p', 'số mũ của mẫu, tiêu chuẩn hội tụ'),
            (r'+\infty', 'cận vô hạn (hoặc điểm kỳ dị bên trong)'),
        ],
        conditions=[
            r'Định nghĩa: $\int_a^{+\infty}f=\lim_{b\to+\infty}\int_a^b f$',
            r'Tại điểm kỳ dị $c$: tách thành $\int_a^c+\int_c^b$ và xét giới hạn',
            r'Tiêu chuẩn so sánh dùng cho hàm không âm',
        ],
        examples=[(
            r"Khảo sát sự hội tụ của $\int_1^{+\infty}\dfrac{dx}{x^2}$.",
            [
                r"Đây là dạng $\int_1^\infty x^{-p}dx$ với $p=2>1$.",
                r"Tính trực tiếp: $\lim_{b\to\infty}\int_1^b x^{-2}dx=\lim_{b\to\infty}\Bigl[-\dfrac{1}{x}\Bigr]_1^b$.",
                r"$=\lim_{b\to\infty}\left(1-\dfrac{1}{b}\right)=1$. Vậy hội tụ và bằng $1$.",
            ],
            r'1',
        )],
        tags=['tích phân suy rộng', 'suy rộng', 'hội tụ', 'tiêu chuẩn p'],
    ),
]
# ---------------------------------------------------------------- CHƯƠNG 4
SEED_FORMULAS += [
    F(
        'dinh-nghia-chuoi-hoi-tu', 'c4-chuoi', 'c4-chuoi-so',
        'Định nghĩa chuỗi số & điều kiện cần hội tụ',
        r'\sum_{n=1}^{\infty}a_n\ \text{HT}\iff S_N=\sum_{n=1}^{N}a_n\to S\in\mathbb{R};\qquad \text{HT}\Rightarrow a_n\to 0',
        'Chuỗi số hội tụ khi dãy tổng riêng S_N có giới hạn hữu hạn. Hệ quả: nếu chuỗi hội tụ thì số hạng tổng quát aₙ phải dần tới 0.',
        symbols=[
            (r'a_n', 'số hạng tổng quát thứ n'),
            (r'S_N', 'tổng riêng thứ N của chuỗi'),
            (r'\text{HT}', 'hội tụ (converges)'),
        ],
        conditions=[
            r'$a_n\to 0$ chỉ là điều kiện cần (không đủ): phản ví dụ chuỗi điều hoà $\sum 1/n$ phân kỳ',
            r'Nếu $a_n\not\to 0$ thì chuỗi phân kỳ ngay',
        ],
        examples=[(
            r"Xét sự hội tụ của $\sum_{n=1}^{\infty}\dfrac{n}{n+1}$.",
            [
                r"Ta có $a_n=\dfrac{n}{n+1}\to 1$ khi $n\to\infty$.",
                r"Vì $a_n\not\to 0$, điều kiện cần bị vi phạm.",
                r"Kết luận: chuỗi phân kỳ.",
            ],
            r'Phân kỳ',
        )],
        tags=['chuỗi số', 'định nghĩa', 'hội tụ', 'phân kỳ', 'điều kiện cần'],
    ),
    F(
        'chuoi-hinh-hoc', 'c4-chuoi', 'c4-chuoi-so',
        'Chuỗi hình học (geometric series)',
        r'\sum_{n=0}^{\infty}q^n=\frac{1}{1-q}\quad (|q|<1),\qquad \sum_{n=0}^{\infty}q^n\ \text{PK}\ (|q|\ge 1)',
        'Chuỗi cấp số nhân với công bội q hội tụ khi và chỉ khi |q| < 1, và khi đó tổng bằng 1/(1 − q).',
        symbols=[
            (r'q', 'công bội của cấp số nhân'),
            (r'\text{PK}', 'phân kỳ (diverges)'),
        ],
        conditions=[
            r'$|q|<1$: hội tụ; $|q|\ge 1$: phân kỳ',
            r'Công thức tổng quát hơn: $\sum_{n=0}^\infty a q^n=\dfrac{a}{1-q}$ với $|q|<1$',
        ],
        examples=[(
            r"Tính tổng $S=\sum_{n=0}^{\infty}\left(\dfrac{2}{3}\right)^n$.",
            [
                r"Đây là chuỗi hình học với $q=\dfrac{2}{3}$, $a=1$.",
                r"Vì $|q|=\dfrac{2}{3}<1$ nên hội tụ.",
                r"$S=\dfrac{1}{1-\tfrac{2}{3}}=3$.",
            ],
            r'3',
        )],
        tags=['chuỗi hình học', 'geometric', 'cấp số nhân', 'hội tụ', 'tổng chuỗi'],
    ),
    F(
        'chuoi-p-va-dieu-hoa', 'c4-chuoi', 'c4-chuoi-so',
        'Chuỗi p & chuỗi điều hoà',
        r'\sum_{n=1}^{\infty}\frac{1}{n^p}\ \text{HT}\iff p>1,\qquad \sum_{n=1}^{\infty}\frac{1}{n}\ \text{PK}',
        'Chuỗi p hội tụ khi p > 1 và phân kỳ khi p ≤ 1; chuỗi điều hoà (p = 1) phân kỳ rất chậm về +∞.',
        symbols=[
            (r'p', 'số mũ dương'),
        ],
        conditions=[
            r'$p>1$: hội tụ; $0<p\le 1$: phân kỳ',
            'Thường dùng làm chuỗi chuẩn để so sánh',
        ],
        examples=[(
            r"Xét sự hội tụ của $\sum_{n=1}^{\infty}\dfrac{1}{n^{3/2}}$.",
            [
                r"Đây là chuỗi p với $p=\dfrac{3}{2}$.",
                r"Vì $p=\dfrac{3}{2}>1$ nên chuỗi hội tụ.",
            ],
            r'Hội tụ',
        )],
        tags=['chuỗi p', 'p-series', 'chuỗi điều hòa', 'hội tụ', 'phân kỳ'],
    ),
    F(
        'tieu-chuan-so-sanh', 'c4-chuoi', 'c4-tieu-chuan',
        'Tiêu chuẩn so sánh & so sánh giới hạn',
        r'0\le a_n\le b_n,\ \sum b_n\ \text{HT}\Rightarrow\sum a_n\ \text{HT};\qquad 0<\lim_{n\to\infty}\frac{a_n}{b_n}=c<\infty\Rightarrow\sum a_n\ \text{HT}\iff\sum b_n\ \text{HT}',
        'Với chuỗi dương, so sánh trực tiếp hoặc dùng giới hạn tỉ số: nếu tỉ số tiến tới một hằng số dương hữu hạn thì hai chuỗi cùng hội tụ hoặc cùng phân kỳ.',
        symbols=[
            (r'a_n,\ b_n', 'các số hạng dương'),
            (r'c', 'giới hạn tỉ số dương hữu hạn'),
        ],
        conditions=[
            r'Các chuỗi xét phải có số hạng không âm (dương)',
            r'Với so sánh giới hạn, nếu $c=0$ và $\sum b_n$ HT thì $\sum a_n$ HT; nếu $c=\infty$ và $\sum b_n$ PK thì $\sum a_n$ PK',
        ],
        examples=[(
            r"Xét sự hội tụ của $\sum_{n=1}^{\infty}\dfrac{1}{n^2+1}$.",
            [
                r"So sánh với $\sum\dfrac{1}{n^2}$: có $\dfrac{1}{n^2+1}<\dfrac{1}{n^2}$.",
                r"Chuỗi $\sum\dfrac{1}{n^2}$ hội tụ ($p=2>1$).",
                r"Theo tiêu chuẩn so sánh, $\sum\dfrac{1}{n^2+1}$ hội tụ.",
            ],
            r'Hội tụ',
        )],
        tags=['so sánh', 'tiêu chuẩn', 'chuỗi dương', 'hội tụ'],
    ),
    F(
        'tieu-chuan-dalembert', 'c4-chuoi', 'c4-tieu-chuan',
        "Tiêu chuẩn D'Alembert (tỉ số)",
        r'\lim_{n\to\infty}\frac{a_{n+1}}{a_n}=L:\quad L<1\Rightarrow\text{HT},\quad L>1\Rightarrow\text{PK}',
        "Với chuỗi dương, nếu giới hạn tỉ số hai số hạng liên tiếp nhỏ hơn 1 thì chuỗi hội tụ, lớn hơn 1 thì phân kỳ; bằng 1 thì tiêu chuẩn không kết luận.",
        symbols=[
            (r'L', 'giới hạn của tỉ số $a_{n+1}/a_n$'),
        ],
        conditions=[
            r'$a_n>0$ (hoặc xét $|a_n|$ với chuỗi có dấu bất kỳ)',
            r'$L=1$: không kết luận, cần tiêu chuẩn khác (so sánh, tích phân, Raabe...)',
            r'Rất hiệu quả khi $a_n$ chứa giai thừa, luỹ thừa, $n^n$',
        ],
        examples=[(
            r"Xét sự hội tụ của $\sum_{n=1}^{\infty}\dfrac{2^n}{n!}$.",
            [
                r"$a_n=\dfrac{2^n}{n!}>0$; $\dfrac{a_{n+1}}{a_n}=\dfrac{2^{n+1}}{(n+1)!}\cdot\dfrac{n!}{2^n}=\dfrac{2}{n+1}$.",
                r"$\lim_{n\to\infty}\dfrac{2}{n+1}=0<1$.",
                r"Theo tiêu chuẩn D'Alembert, chuỗi hội tụ.",
            ],
            r'Hội tụ',
        )],
        tags=["D'Alembert", 'dalembert', 'tỉ số', 'ratio test', 'tiêu chuẩn', 'giai thừa'],
    ),
    F(
        'tieu-chuan-cauchy', 'c4-chuoi', 'c4-tieu-chuan',
        'Tiêu chuẩn Cauchy (căn thức)',
        r'\lim_{n\to\infty}\sqrt[n]{a_n}=L:\quad L<1\Rightarrow\text{HT},\quad L>1\Rightarrow\text{PK}',
        'Với chuỗi dương, nếu giới hạn căn bậc n của số hạng thứ n nhỏ hơn 1 thì chuỗi hội tụ, lớn hơn 1 thì phân kỳ.',
        symbols=[
            (r'L', r'giới hạn của $\sqrt[n]{a_n}$'),
        ],
        conditions=[
            r'$a_n\ge 0$',
            r'$L=1$: không kết luận',
            r'Hiệu quả khi $a_n$ chứa luỹ thừa bậc $n$',
        ],
        examples=[(
            r"Xét sự hội tụ của $\sum_{n=1}^{\infty}\left(\dfrac{n}{2n+1}\right)^n$.",
            [
                r"$\sqrt[n]{a_n}=\dfrac{n}{2n+1}$.",
                r"$\lim_{n\to\infty}\dfrac{n}{2n+1}=\dfrac{1}{2}<1$.",
                r"Theo tiêu chuẩn Cauchy, chuỗi hội tụ.",
            ],
            r'Hội tụ',
        )],
        tags=['Cauchy', 'căn thức', 'root test', 'tiêu chuẩn', 'hội tụ'],
    ),
    F(
        'tieu-chuan-tich-phan', 'c4-chuoi', 'c4-tieu-chuan',
        'Tiêu chuẩn tích phân',
        r'\sum_{n=1}^{\infty}f(n)\ \text{HT}\iff\int_1^{+\infty}f(x)\,dx\ \text{HT}',
        'Nếu f là hàm liên tục, dương, giảm trên [1, +∞) thì chuỗi ∑f(n) hội tụ khi và chỉ khi tích phân suy rộng của f hội tụ.',
        symbols=[
            (r'f(x)', 'hàm liên tục, dương, giảm, $f(n)=a_n$'),
        ],
        conditions=[
            r'$f$ liên tục, dương và nghịch biến trên $[1,+\infty)$',
            r'Dùng để chứng minh chuỗi p và ước lượng phần dư',
        ],
        examples=[(
            r"Dùng tiêu chuẩn tích phân chứng minh $\sum_{n=1}^{\infty}\dfrac{1}{n^2}$ hội tụ.",
            [
                r"Xét $f(x)=\dfrac{1}{x^2}$: liên tục, dương, giảm trên $[1,+\infty)$.",
                r"$\int_1^{+\infty}\dfrac{dx}{x^2}=1$ hữu hạn (hội tụ).",
                r"Vậy $\sum\dfrac{1}{n^2}$ hội tụ theo tiêu chuẩn tích phân.",
            ],
            r'Hội tụ',
        )],
        tags=['tiêu chuẩn tích phân', 'integral test', 'hội tụ', 'chuỗi số'],
    ),
    F(
        'chuoi-dan-dau-leibniz', 'c4-chuoi', 'c4-tieu-chuan',
        'Chuỗi đan dấu & tiêu chuẩn Leibniz',
        r'\sum_{n=1}^{\infty}(-1)^{n-1}a_n,\quad a_n\downarrow 0\ \Rightarrow\ \text{HT}; \qquad |S-S_N|\le a_{N+1}',
        'Chuỗi đan dấu hội tụ nếu dãy giá trị tuyệt đối của các số hạng giảm dần về 0; khi đó sai số khi cắt tại N không vượt quá số hạng kế tiếp.',
        symbols=[
            (r'a_n', r'phần của số hạng không âm, $a_n\ge 0$'),
            (r'S_N', 'tổng riêng tới số hạng $N$'),
        ],
        conditions=[
            r'$a_n$ giảm đơn điệu: $a_{n+1}\le a_n$',
            r'$a_n\to 0$',
            r'Hội tụ có thể là bán hội tụ (không hội tụ tuyệt đối)',
        ],
        examples=[(
            r"Xét sự hội tụ của $\sum_{n=1}^{\infty}\dfrac{(-1)^{n-1}}{n}$.",
            [
                r"$a_n=\dfrac{1}{n}$ giảm dần và $a_n\to 0$.",
                r"Theo tiêu chuẩn Leibniz, chuỗi hội tụ.",
                r"Nhưng $\sum\dfrac{1}{n}$ phân kỳ, nên đây là hội tụ bán hội tụ (có tổng bằng $\ln 2$).",
            ],
            r'Hội tụ (bán hội tụ)',
        )],
        tags=['Leibniz', 'đan dấu', 'chuỗi xen kẽ', 'hội tụ', 'sai số'],
    ),
    F(
        'chuoi-luy-thua-ban-kinh', 'c4-chuoi', 'c4-luy-thua',
        'Chuỗi lũy thừa & bán kính hội tụ',
        r'R=\frac{1}{\limsup_{n\to\infty}\sqrt[n]{|c_n|}}=\lim_{n\to\infty}\left|\frac{c_n}{c_{n+1}}\right|,\qquad |x|<R\Rightarrow\text{HT}',
        'Chuỗi lũy thừa ∑cₙ(x − x₀)ⁿ hội tụ tuyệt đối trên khoảng (x₀ − R, x₀ + R); bán kính R tính bằng công thức Cauchy–Hadamard hoặc giới hạn tỉ số.',
        symbols=[
            (r'R', 'bán kính hội tụ'),
            (r'x_0', 'tâm của chuỗi lũy thừa'),
            (r'c_n', 'hệ số của số hạng thứ n'),
        ],
        conditions=[
            r'Miền hội tụ là một khoảng (có thể kèm đầu mút), luôn đối xứng quanh $x_0$',
            r'Kiểm tra riêng hai đầu mút $x=x_0\pm R$ để biết có lấy hay không',
        ],
        examples=[(
            r"Tìm bán kính và miền hội tụ của $\sum_{n=1}^{\infty}\dfrac{x^n}{n}$.",
            [
                r"$c_n=\dfrac{1}{n}\Rightarrow R=\lim\left|\dfrac{c_n}{c_{n+1}}\right|=\lim\dfrac{n+1}{n}=1$.",
                r"Miền hội tụ tuyệt đối: $|x|<1$, tức $(-1,1)$.",
                r"Tại $x=-1$: $\sum\dfrac{(-1)^n}{n}$ HT (Leibniz); tại $x=1$: $\sum\dfrac{1}{n}$ PK. Miền: $[-1,1)$.",
            ],
            r'R=1,\ x\in[-1,1)',
        )],
        tags=['chuỗi lũy thừa', 'bán kính hội tụ', 'miền hội tụ', 'Hadamard', 'D\'Alembert'],
    ),
    F(
        'tich-phan-dao-ham-chuoi', 'c4-chuoi', 'c4-luy-thua',
        'Đạo hàm & tích phân chuỗi lũy thừa',
        r"\left(\sum c_n(x-a)^n\right)'=\sum n c_n(x-a)^{n-1},\qquad \int\sum c_n(x-a)^n\,dx=\sum\frac{c_n(x-a)^{n+1}}{n+1}+C",
        'Trong khoảng hội tụ, chuỗi lũy thừa được lấy đạo hàm và tích phân từng số hạng; bán kính hội tụ không đổi.',
        symbols=[
            (r'c_n', 'hệ số của chuỗi'),
            (r'R', 'bán kính hội tụ giữ nguyên khi lấy đạo hàm/tích phân'),
        ],
        conditions=[
            r'Thao tác thực hiện trên khoảng mở $|x-a|<R$',
            r'Có thể dùng để tính tổng chuỗi bằng cách nhận dạng đạo hàm hoặc tích phân của chuỗi hình học',
        ],
        examples=[(
            r"Tính $\sum_{n=1}^{\infty} n x^{n-1}$ với $|x|<1$.",
            [
                r"Xuất phát từ $\sum_{n=0}^{\infty}x^n=\dfrac{1}{1-x}$.",
                r"Đạo hàm hai vế: $\sum_{n=1}^{\infty}n x^{n-1}=\dfrac{1}{(1-x)^2}$.",
            ],
            r"\frac{1}{(1-x)^2}",
        )],
        tags=['chuỗi lũy thừa', 'đạo hàm từng số hạng', 'tích phân từng số hạng', 'tổng chuỗi'],
    ),
    F(
        'cong-thuc-taylor', 'c4-chuoi', 'c4-taylor',
        'Công thức Taylor & phần dư',
        r'f(x)=\sum_{k=0}^{n}\frac{f^{(k)}(a)}{k!}(x-a)^k+R_n(x),\qquad R_n(x)=\frac{f^{(n+1)}(c)}{(n+1)!}(x-a)^{n+1},\quad c\in(a,x)',
        'Khai triển hàm khả vi thành đa thức Taylor bậc n quanh a, kèm phần dư Lagrange biểu diễn sai số.',
        symbols=[
            (r'a', 'tâm khai triển'),
            (r'f^{(k)}(a)', 'đạo hàm cấp k tại a'),
            (r'R_n(x)', 'phần dư (sai số) bậc n'),
            (r'c', 'điểm trung gian giữa a và x'),
        ],
        conditions=[
            r'$f$ khả vi liên tục đến cấp $n+1$ trên khoảng chứa $a$ và $x$',
            r'Khi $a=0$ gọi là chuỗi Maclaurin; $R_n(x)\to 0$ thì khai triển hội tụ về $f(x)$',
        ],
        examples=[(
            r"Khai triển $f(x)=e^x$ quanh $a=0$ đến bậc 3.",
            [
                r"$f^{(k)}(x)=e^x\Rightarrow f^{(k)}(0)=1$ với mọi $k$.",
                r"$e^x=1+x+\dfrac{x^2}{2!}+\dfrac{x^3}{3!}+R_3(x)$.",
                r"Phần dư $R_3(x)=\dfrac{e^c}{4!}x^4$ với $c$ giữa $0$ và $x$.",
            ],
            r"e^x\approx 1+x+\frac{x^2}{2}+\frac{x^3}{6}",
        )],
        tags=['Taylor', 'công thức Taylor', 'phần dư', 'khai triển', 'Maclaurin'],
    ),
    F(
        'chuoi-maclaurin-co-ban', 'c4-chuoi', 'c4-taylor',
        'Chuỗi Maclaurin cơ bản cần nhớ',
        r'e^x=\sum_{n=0}^{\infty}\frac{x^n}{n!},\quad \sin x=\sum_{n=0}^{\infty}\frac{(-1)^n x^{2n+1}}{(2n+1)!},\quad \cos x=\sum_{n=0}^{\infty}\frac{(-1)^n x^{2n}}{(2n)!},\quad \frac{1}{1-x}=\sum_{n=0}^{\infty}x^n',
        'Các khai triển Maclaurin nền tảng của hàm mũ, sin, cos, chuỗi hình học, logarit và nhị thức — dùng để tính giới hạn và xấp xỉ.',
        symbols=[
            (r'n!', 'giai thừa của n'),
            (r'|x|<1', 'điều kiện hội tụ cho một số khai triển'),
        ],
        conditions=[
            r'$\ln(1+x)=\sum_{n=1}^\infty(-1)^{n-1}\dfrac{x^n}{n}$, $|x|<1$ (cả $x=1$)',
            r'$(1+x)^\alpha=\sum_{n=0}^\infty\binom{\alpha}{n}x^n$, $|x|<1$',
            r'$e^x,\ \sin x,\ \cos x$ hội tụ với mọi $x\in\mathbb{R}$',
        ],
        examples=[(
            r"Tính $\lim_{x\to 0}\dfrac{\sin x-x}{x^3}$ bằng khai triển Maclaurin.",
            [
                r"$\sin x=x-\dfrac{x^3}{6}+o(x^3)$.",
                r"Tử số: $\sin x-x=-\dfrac{x^3}{6}+o(x^3)$.",
                r"Chia cho $x^3$: $\lim_{x\to 0}\left(-\dfrac{1}{6}+\dfrac{o(x^3)}{x^3}\right)=-\dfrac{1}{6}$.",
            ],
            r'-\frac{1}{6}',
        )],
        tags=['Maclaurin', 'chuỗi Maclaurin', 'Taylor', 'khai triển', 'e^x', 'sin', 'cos'],
    ),
]
# ---------------------------------------------------------------- CHƯƠNG 5
SEED_FORMULAS += [
    F(
        'dao-ham-rieng-gradient', 'c5-ham-nhieu-bien', 'c5-dao-ham-rieng',
        'Đạo hàm riêng & Gradient',
        r'\frac{\partial f}{\partial x}=\lim_{\Delta x\to 0}\frac{f(x+\Delta x,y)-f(x,y)}{\Delta x},\qquad \nabla f=\left(\frac{\partial f}{\partial x},\frac{\partial f}{\partial y}\right)',
        'Đạo hàm riêng theo từng biến cho biết tốc độ biến thiên của f khi chỉ một biến thay đổi. Gradient là vector gom mọi đạo hàm riêng, chỉ hướng tăng nhanh nhất của hàm.',
        symbols=[
            (r'\partial', 'ký hiệu đạo hàm riêng'),
            (r'\nabla f', 'gradient của f (vector đạo hàm riêng)'),
            (r'\left|\nabla f\right|', 'độ lớn gradient — tốc độ tăng lớn nhất'),
        ],
        conditions=[
            r'Với hàm $n$ biến: $\nabla f=(f_{x_1},\dots,f_{x_n})$',
            r'Gradient vuông góc với đường mức/ mặt mức tại điểm đang xét',
        ],
        examples=[(
            r"Tính gradient của $f(x,y)=x^2y+e^{xy}$ tại $P(1,0)$.",
            [
                r"$f_x=2xy+y e^{xy}$; tại $(1,0)$: $f_x=0+0=0$.",
                r"$f_y=x^2+x e^{xy}$; tại $(1,0)$: $f_y=1+1=2$.",
                r"Vậy $\nabla f(1,0)=(0,2)$.",
            ],
            r'(0,2)',
        )],
        tags=['gradient', 'đạo hàm riêng', 'hàm nhiều biến', '∇'],
    ),
    F(
        'vi-phan-toan-phan', 'c5-ham-nhieu-bien', 'c5-dao-ham-rieng',
        'Vi phân toàn phần & quy tắc hàm hợp',
        r'df=f_x\,dx+f_y\,dy=\nabla f\cdot (dx,dy),\qquad \frac{dz}{dt}=f_x\frac{dx}{dt}+f_y\frac{dy}{dt}',
        'Vi phân toàn phần xấp xỉ sự thay đổi của hàm nhiều biến theo các vi phân của biến. Với hàm hợp z = f(x(t), y(t)), đạo hàm theo t là tổng các đạo hàm riêng nhân đạo hàm biến.',
        symbols=[
            (r'df', 'vi phân toàn phần của f'),
            (r'dx,\ dy', 'vi phân của các biến độc lập'),
            (r'\cdot', 'tích vô hướng của hai vector'),
        ],
        conditions=[
            r'$f$ khả vi tại điểm đang xét (có các đạo hàm riêng liên tục)',
            r'Công thức xấp xỉ: $f(x+\Delta x,y+\Delta y)\approx f(x,y)+f_x\Delta x+f_y\Delta y$',
        ],
        examples=[(
            r"Tính xấp xỉ $f(1{,}02;\,3{,}01)$ với $f(x,y)=x^y$.",
            [
                r"Tại $(1,3)$: $f=1^3=1$, $f_x=yx^{y-1}=3$, $f_y=x^y\ln x=0$.",
                r"$df\approx 3\cdot 0{,}02+0\cdot 0{,}01=0{,}06$.",
                r"$f(1{,}02;3{,}01)\approx 1+0{,}06=1{,}06$.",
            ],
            r'1{,}06',
        )],
        tags=['vi phân toàn phần', 'hàm hợp', 'xấp xỉ', 'hàm nhiều biến'],
    ),
    F(
        'dao-ham-theo-huong', 'c5-ham-nhieu-bien', 'c5-dao-ham-rieng',
        'Đạo hàm theo hướng',
        r'D_{\vec{u}}f=\nabla f\cdot\vec{u}=\left|\nabla f\right|\cos\theta,\qquad \vec{u}=(\cos\alpha,\cos\beta),\ \left|\vec{u}\right|=1',
        'Đạo hàm theo hướng u là tốc độ biến thiên của f khi đi theo hướng vector đơn vị u; bằng tích vô hướng của gradient và u.',
        symbols=[
            (r'\vec{u}', r'vector đơn vị chỉ hướng, $\left|\vec{u}\right|=1$'),
            (r'\theta', 'góc giữa gradient và hướng u'),
        ],
        conditions=[
            r'$\vec{u}$ phải là vector đơn vị (chuẩn hoá nếu cần)',
            r'$f$ khả vi tại điểm đang xét',
            r'Giá trị lớn nhất của $D_{\vec{u}}f$ là $\left|\nabla f\right|$, đạt khi $\vec{u}$ cùng hướng $\nabla f$',
        ],
        examples=[(
            r"Tính đạo hàm của $f(x,y)=x^2+3xy$ tại $(1,2)$ theo hướng $\vec{u}=(3,4)$.",
            [
                r"Chuẩn hoá: $\left|\vec{u}\right|=5\Rightarrow\vec{u}=\left(\dfrac{3}{5},\dfrac{4}{5}\right)$.",
                r"$\nabla f=(2x+3y,3x)$; tại $(1,2)$: $(8,3)$.",
                r"$D_{\vec{u}}f=8\cdot\dfrac{3}{5}+3\cdot\dfrac{4}{5}=\dfrac{36}{5}$.",
            ],
            r'\frac{36}{5}',
        )],
        tags=['đạo hàm theo hướng', 'hướng', 'gradient', 'hàm nhiều biến'],
    ),
    F(
        'hessian-cuc-tri-tu-do', 'c5-ham-nhieu-bien', 'c5-cuc-tri',
        'Cực trị tự do & tiêu chuẩn Hessian',
        r'D=\begin{vmatrix}f_{xx}&f_{xy}\\f_{yx}&f_{yy}\end{vmatrix}=f_{xx}f_{yy}-f_{xy}^2',
        'Điểm dừng có f_x = f_y = 0. Xét D và f_xx: D > 0 và f_xx > 0 là cực tiểu; D > 0 và f_xx < 0 là cực đại; D < 0 là điểm yên ngựa; D = 0 cần xét thêm.',
        symbols=[
            (r'D', 'định thức Hessian (discriminant) tại điểm dừng'),
            (r'f_{xx}', 'đạo hàm riêng cấp hai theo x'),
            (r'f_{xy}', 'đạo hàm hỗn hợp'),
        ],
        conditions=[
            r'Điểm dừng: $\nabla f=0$ (hoặc đạo hàm riêng không tồn tại)',
            r'$f$ có đạo hàm riêng cấp hai liên tục ở lân cận điểm dừng',
        ],
        examples=[(
            r"Tìm cực trị của $f(x,y)=x^2+y^2-2x-4y+5$.",
            [
                r"$f_x=2x-2=0\Rightarrow x=1$; $f_y=2y-4=0\Rightarrow y=2$. Điểm dừng $(1,2)$.",
                r"$f_{xx}=2$, $f_{yy}=2$, $f_{xy}=0\Rightarrow D=4>0$.",
                r"$D>0$ và $f_{xx}=2>0\Rightarrow$ cực tiểu tại $(1,2)$, $f(1,2)=-2$.",
            ],
            r"CT:\ (1,2),\ f_{\min}=-2",
        )],
        tags=['Hessian', 'cực trị', 'hàm nhiều biến', 'điểm yên ngựa', 'cực tiểu'],
    ),
    F(
        'nhan-tu-lagrange', 'c5-ham-nhieu-bien', 'c5-cuc-tri',
        'Phương pháp nhân tử Lagrange',
        r'\nabla f=\lambda\nabla g,\qquad g(x,y)=c',
        'Tìm cực trị của f với điều kiện ràng buộc g = c bằng cách giải hệ gradient f song song với gradient g kết hợp phương trình ràng buộc.',
        symbols=[
            (r'\lambda', 'nhân tử Lagrange (số thực)'),
            (r'g(x,y)=c', 'phương trình ràng buộc'),
        ],
        conditions=[
            r'$f,\ g$ khả vi liên tục và $\nabla g\ne 0$ trên đường/mặt ràng buộc',
            r'Giải hệ $\nabla f=\lambda\nabla g$ cùng $g=c$, sau đó so sánh giá trị tại các điểm tìm được',
        ],
        examples=[(
            r"Tìm giá trị lớn nhất, nhỏ nhất của $f(x,y)=x+y$ trên đường tròn $x^2+y^2=2$.",
            [
                r"$\nabla f=(1,1)=\lambda(2x,2y)\Rightarrow 2\lambda x=1,\ 2\lambda y=1\Rightarrow x=y$.",
                r"Thay vào $x^2+y^2=2$: $2x^2=2\Rightarrow x=y=\pm 1$.",
                r"$f(1,1)=2$ (lớn nhất), $f(-1,-1)=-2$ (nhỏ nhất).",
            ],
            r"\max=2,\ \min=-2",
        )],
        tags=['Lagrange', 'nhân tử Lagrange', 'cực trị có điều kiện', 'ràng buộc'],
    ),
    F(
        'tich-phan-boi-fubini', 'c5-ham-nhieu-bien', 'c5-tich-phan-boi',
        'Tích phân bội hai & định lý Fubini',
        r'\iint_D f(x,y)\,dA=\int_a^b\left(\int_{g_1(x)}^{g_2(x)}f(x,y)\,dy\right)dx',
        'Tích phân bội hai trên miền D được tính bằng tích phân lặp: tích phân theo y trước (với cận là hàm của x), rồi theo x.',
        symbols=[
            (r'D', 'miền lấy tích phân trong mặt phẳng'),
            (r'dA=dx\,dy', 'phần tử diện tích'),
            (r'g_1,g_2', 'biên dưới và biên trên theo y của miền'),
        ],
        conditions=[
            r'$f$ liên tục trên miền đóng bị chặn $D$',
            r'Có thể đổi thứ tự tích phân nếu miền cho phép; chia miền phức tạp thành các miền đơn giản',
        ],
        examples=[(
            r"Tính $I=\iint_D xy\,dA$ với $D=\{(x,y):0\le x\le 1,\ 0\le y\le x\}$.",
            [
                r"$I=\int_0^1\left(\int_0^x xy\,dy\right)dx=\int_0^1 x\cdot\dfrac{x^2}{2}\,dx$.",
                r"$=\dfrac{1}{2}\int_0^1 x^3\,dx=\dfrac{1}{2}\cdot\dfrac{1}{4}$.",
                r"$I=\dfrac{1}{8}$.",
            ],
            r'\frac{1}{8}',
        )],
        tags=['tích phân bội', 'Fubini', 'tích phân kép', 'tích phân lặp'],
    ),
    F(
        'doi-bien-jacobian', 'c5-ham-nhieu-bien', 'c5-tich-phan-boi',
        'Đổi biến trong tích phân bội (Jacobian)',
        r'\iint_D f(x,y)\,dx\,dy=\iint_{D^{*}}f\bigl(x(u,v),y(u,v)\bigr)\left|J\right|\,du\,dv,\qquad J=\frac{\partial(x,y)}{\partial(u,v)}=\begin{vmatrix}x_u&x_v\\y_u&y_v\end{vmatrix}',
        'Khi đổi biến (u, v) → (x, y), phần tử diện tích được nhân với trị tuyệt đối định thức Jacobian.',
        symbols=[
            (r'J', 'định thức Jacobian của phép đổi biến'),
            (r'D^{*}', 'miền ảnh trong mặt phẳng (u, v)'),
        ],
        conditions=[
            r'Phép đổi biếnkhả vi, đơn ánh trên miền (trừ biên), $J\ne 0$ hầu khắp nơi',
            r'Phải đổi cả miền lấy tích phân sang biến mới',
        ],
        examples=[(
            r"Tính Jacobian của phép đổi biến cực $x=r\cos\varphi,\ y=r\sin\varphi$.",
            [
                r"$x_r=\cos\varphi,\ x_\varphi=-r\sin\varphi$; $y_r=\sin\varphi,\ y_\varphi=r\cos\varphi$.",
                r"$J=\cos\varphi\cdot r\cos\varphi-(-r\sin\varphi)\sin\varphi=r(\cos^2\varphi+\sin^2\varphi)=r$.",
                r"Vậy $\left|J\right|=r$, suy ra $dx\,dy=r\,dr\,d\varphi$.",
            ],
            r'J=r',
        )],
        tags=['Jacobian', 'đổi biến', 'tích phân bội', 'tọa độ cực'],
    ),
    F(
        'toa-do-cuc-tich-phan', 'c5-ham-nhieu-bien', 'c5-tich-phan-boi',
        'Tích phân trong tọa độ cực',
        r'\iint_D f(x,y)\,dx\,dy=\iint_{D^{*}}f(r\cos\varphi,r\sin\varphi)\,r\,dr\,d\varphi,\qquad x^2+y^2=r^2',
        'Với miền tròn, hình quạt hoặc biểu thức chứa x² + y², chuyển sang tọa độ cực (r, φ) giúp tích phân đơn giản hơn; nhớ nhân thêm r.',
        symbols=[
            (r'r', r'bán kính, $r\ge 0$'),
            (r'\varphi', r'góc cực, $0\le\varphi\le 2\pi$'),
            (r'r\,dr\,d\varphi', 'phần tử diện tích trong tọa độ cực'),
        ],
        conditions=[
            r'$x=r\cos\varphi,\ y=r\sin\varphi$; $dx\,dy=r\,dr\,d\varphi$',
            r'Miền tròn tâm O bán kính R: $0\le r\le R,\ 0\le\varphi\le 2\pi$',
        ],
        examples=[(
            r"Tính $I=\iint_D e^{-(x^2+y^2)}\,dx\,dy$ với $D:x^2+y^2\le 1$.",
            [
                r"Chuyển tọa độ cực: $e^{-(x^2+y^2)}=e^{-r^2}$, $dx\,dy=r\,dr\,d\varphi$.",
                r"$I=\int_0^{2\pi}\int_0^1 e^{-r^2}r\,dr\,d\varphi=2\pi\cdot\left[-\dfrac{e^{-r^2}}{2}\right]_0^1$.",
                r"$I=2\pi\cdot\dfrac{1-e^{-1}}{2}=\pi(1-e^{-1})$.",
            ],
            r'\pi(1-e^{-1})',
        )],
        tags=['tọa độ cực', 'cực', 'tích phân bội', 'đổi biến', 'Jacobian'],
    ),
    F(
        'toa-do-tru-cau', 'c5-ham-nhieu-bien', 'c5-tich-phan-boi',
        'Tọa độ trụ & tọa độ cầu (tích phân bội ba)',
        r'dV_{\text{tru}}=r\,dr\,d\varphi\,dz,\qquad dV_{\text{cau}}=\rho^2\sin\theta\,d\rho\,d\theta\,d\varphi',
        'Phần tử thể tích trong tọa độ trụ là r dr dφ dz; trong tọa độ cầu (ρ, θ, φ) là ρ² sin θ dρ dθ dφ.',
        symbols=[
            (r'\rho', r'bán kính cầu, $\rho\ge 0$'),
            (r'\theta', r'góc cực (từ trục z), $0\le\theta\le\pi$'),
            (r'\varphi', r'góc phương vị, $0\le\varphi\le 2\pi$'),
        ],
        conditions=[
            r'Trụ: $(r,\varphi,z)$ với $x=r\cos\varphi,\ y=r\sin\varphi,\ z=z$',
            r'Cầu: $x=\rho\sin\theta\cos\varphi,\ y=\rho\sin\theta\sin\varphi,\ z=\rho\cos\theta$',
        ],
        examples=[(
            r"Tính thể tích khối cầu bán kính $R$ bằng tọa độ cầu.",
            [
                r"$V=\int_0^{2\pi}\int_0^\pi\int_0^R\rho^2\sin\theta\,d\rho\,d\theta\,d\varphi$.",
                r"Tách tích phân: $2\pi\cdot\left[-\cos\theta\right]_0^\pi\cdot\dfrac{R^3}{3}$.",
                r"$=2\pi\cdot 2\cdot\dfrac{R^3}{3}=\dfrac{4\pi R^3}{3}$.",
            ],
            r'\frac{4\pi R^3}{3}',
        )],
        tags=['tọa độ trụ', 'tọa độ cầu', 'tích phân bội ba', 'thể tích'],
    ),
    F(
        'dinh-ly-green', 'c5-ham-nhieu-bien', 'c5-truong-vector',
        "Định lý Green",
        r'\oint_{\partial D}(P\,dx+Q\,dy)=\iint_D\left(\frac{\partial Q}{\partial x}-\frac{\partial P}{\partial y}\right)dx\,dy',
        'Tích phân đường dọc theo biên kín ∂D của một trường vector bằng tích phân bội hai của xoáy (∂Q/∂x − ∂P/∂y) trên miền D mà biên bao quanh (biên hướng dương ngược chiều kim đồng hồ).',
        symbols=[
            (r'P,\ Q', r'thành phần của trường vector $\vec{F}=(P,Q)$'),
            (r'\partial D', 'biên của miền $D$, hướng dương'),
        ],
        conditions=[
            r'$P,Q$ có đạo hàm riêng liên tục trên miền đơn liên $D$',
            r'Biên $\partial D$ định hướng dương (miền nằm bên trái khi đi dọc biên)',
        ],
        examples=[(
            r"Dùng Green tính $\oint_C(x^2-y^2)\,dx+2xy\,dy$ với $C$ là biên hình chữ nhật $[0,1]\times[0,1]$ hướng dương.",
            [
                r"$P=x^2-y^2\Rightarrow P_y=-2y$; $Q=2xy\Rightarrow Q_x=2y$.",
                r"$Q_x-P_y=2y-(-2y)=4y$.",
                r"$\iint_D 4y\,dA=\int_0^1\int_0^1 4y\,dy\,dx=\int_0^1 2\,dx=2$.",
            ],
            r'2',
        )],
        tags=['Green', 'định lý Green', 'tích phân đường', 'trường vector'],
    ),
    F(
        'dinh-ly-gauss-stokes', 'c5-ham-nhieu-bien', 'c5-truong-vector',
        'Định lý Gauss (phân kỳ) & Stokes',
        r'\oiint_S\vec{F}\cdot\vec{n}\,dS=\iiint_V\nabla\cdot\vec{F}\,dV,\qquad \oint_C\vec{F}\cdot d\vec{r}=\iint_S(\nabla\times\vec{F})\cdot\vec{n}\,dS',
        'Định lý Gauss chuyển thông lượng qua mặt kín thành tích phân bội ba của div F. Định lý Stokes chuyển lưu số dọc đường cong kín thành tích phân mặt của curl F.',
        symbols=[
            (r'\nabla\cdot\vec{F}', 'divergence (phân kỳ) của trường vector'),
            (r'\nabla\times\vec{F}', 'curl (xoáy) của trường vector'),
            (r'\vec{n}', 'vector pháp tuyến đơn vị hướng ra ngoài'),
        ],
        conditions=[
            r'$\vec{F}$ khả vi liên tục trên miền/mặt đang xét',
            r'Mặt $S$ kín (Gauss) hoặc có biên $C$ hướng dương phù hợp (Stokes)',
        ],
        examples=[(
            r"Tính thông lượng của $\vec{F}=(x,y,z)$ qua mặt cầu $S:x^2+y^2+z^2=R^2$ hướng ra ngoài.",
            [
                r"$\nabla\cdot\vec{F}=\dfrac{\partial x}{\partial x}+\dfrac{\partial y}{\partial y}+\dfrac{\partial z}{\partial z}=3$.",
                r"Theo Gauss: $\oiint_S\vec{F}\cdot\vec{n}\,dS=\iiint_V 3\,dV$.",
                r"$=3\cdot\dfrac{4\pi R^3}{3}=4\pi R^3$.",
            ],
            r'4\pi R^3',
        )],
        tags=['Gauss', 'Stokes', 'divergence', 'curl', 'trường vector', 'thông lượng'],
    ),
]
# ---------------------------------------------------------------- CHƯƠNG 6
SEED_FORMULAS += [
    F(
        'ptvp-tach-bien', 'c6-ptvp', 'c6-cap-1',
        'Phương trình vi phân tách biến',
        r'\frac{dy}{dx}=f(x)g(y)\ \Rightarrow\ \int\frac{dy}{g(y)}=\int f(x)\,dx+C',
        'Phương trình tách được hai vế: đưa mọi y sang một vế với dy, mọi x sang vế kia với dx, rồi lấy tích phân hai vế.',
        symbols=[
            (r'f(x)', 'hàm chỉ phụ thuộc x'),
            (r'g(y)', 'hàm chỉ phụ thuộc y, $g(y)\ne 0$'),
            (r'C', 'hằng số tích phân'),
        ],
        conditions=[
            r'$g(y)\ne 0$ khi chia; nếu $g(y_0)=0$ thì $y=y_0$ là nghiệm hằng cần xét riêng',
            r'Phương trình dạng $M(x)N(y)\,dx+P(x)Q(y)\,dy=0$ cũng tách biến được',
        ],
        examples=[(
            r"Giải phương trình $y'=2xy$.",
            [
                r"Tách biến: $\dfrac{dy}{y}=2x\,dx$ (với $y\ne 0$).",
                r"Tích phân hai vế: $\ln|y|=x^2+C_1$.",
                r"Suy ra $y=Ce^{x^2}$ (C tuỳ ý, kể cả $y=0$).",
            ],
            r'y=Ce^{x^2}',
        )],
        tags=['tách biến', 'PTVP cấp 1', 'vi phân', 'nghiệm tổng quát'],
    ),
    F(
        'ptvp-tuyen-tinh-cap-1', 'c6-ptvp', 'c6-cap-1',
        'PTVP tuyến tính cấp một',
        r"y'+p(x)y=q(x)\ \Rightarrow\ y=e^{-\int p\,dx}\left(\int q(x)e^{\int p\,dx}\,dx+C\right)",
        'Phương trình tuyến tính bậc nhất theo y và y′. Nhân với thừa số tích phân μ(x) = e^{∫p dx} để vế trái trở thành đạo hàm của μy.',
        symbols=[
            (r'p(x),\ q(x)', 'các hàm liên tục của x'),
            (r'\mu(x)=e^{\int p\,dx}', 'thừa số tích phân'),
        ],
        conditions=[
            r'$p,\ q$ liên tục trên khoảng đang xét',
            r'Công thức nghiệm đúng trên mọi khoảng mà $p, q$ liên tục',
        ],
        examples=[(
            r"Giải $y'+y=e^x$.",
            [
                r"$p(x)=1\Rightarrow\mu=e^{\int 1\,dx}=e^x$.",
                r"Nhân hai vế: $(e^x y)'=e^{2x}$.",
                r"$e^x y=\dfrac{1}{2}e^{2x}+C\Rightarrow y=\dfrac{1}{2}e^x+Ce^{-x}$.",
            ],
            r'y=\frac{1}{2}e^x+Ce^{-x}',
        )],
        tags=['tuyến tính cấp 1', 'thừa số tích phân', 'PTVP cấp 1', 'vi phân'],
    ),
    F(
        'ptvp-dang-cap', 'c6-ptvp', 'c6-cap-1',
        'PTVP đẳng cấp (homogeneous)',
        r"y'=f\!\left(\frac{y}{x}\right)\ \Rightarrow\ y=xu,\quad xu'=f(u)-u",
        'Phương trình đẳng cấp bậc 0: vế phải chỉ phụ thuộc tỉ số y/x. Đặt y = xu để đưa về phương trình tách biến theo u và x.',
        symbols=[
            (r'u=\dfrac{y}{x}', 'biến mới, $y=xu$'),
            (r"y'=u+xu'", 'đạo hàm theo quy tắc tích'),
        ],
        conditions=[
            r'Vế phải viết được dưới dạng hàm của $\dfrac{y}{x}$',
            r'$x\ne 0$ khi chia; xét riêng trường hợp $x=0$',
        ],
        examples=[(
            r"Giải $y'=\dfrac{y}{x}+1$ (với $x>0$).",
            [
                r"Đặt $y=xu\Rightarrow y'=u+xu'$; phương trình thành $u+xu'=u+1$.",
                r"$xu'=1\Rightarrow du=\dfrac{dx}{x}$.",
                r"$u=\ln|x|+C\Rightarrow y=x(\ln x+C)$.",
            ],
            r'y=x(\ln|x|+C)',
        )],
        tags=['đẳng cấp', 'homogeneous', 'PTVP cấp 1', 'đặt y=ux'],
    ),
    F(
        'ptvp-bernoulli', 'c6-ptvp', 'c6-cap-1',
        'Phương trình Bernoulli',
        r"y'+p(x)y=q(x)y^{\alpha}\ \Rightarrow\ z=y^{1-\alpha},\quad z'+(1-\alpha)pz=(1-\alpha)q",
        'Phương trình Bernoulli có dạng y′ + p y = q y^α. Đặt z = y^{1−α} để đưa về phương trình tuyến tính cấp một theo z.',
        symbols=[
            (r'\alpha', 'số mũ thực khác 0 và 1'),
            (r'z=y^{1-\alpha}', 'biến đổi về tuyến tính'),
        ],
        conditions=[
            r'$\alpha\ne 0,\ 1$ (nếu $\alpha=0$ hoặc $1$ là tuyến tính/tách biến)',
            r'$y>0$ khi luỹ thừa không nguyên',
        ],
        examples=[(
            r"Giải $y'+y=xy^2$.",
            [
                r"Bernoulli với $\alpha=2$: đặt $z=y^{-1}\Rightarrow z'=-y^{-2}y'$.",
                r"Chia phương trình cho $y^2$: $y^{-2}y'+y^{-1}=x\Rightarrow -z'+z=x$.",
                r"$z'-z=-x$ tuyến tính; $\mu=e^{-x}$: $(ze^{-x})'=-xe^{-x}$.",
                r"$z=x+1+Ce^x\Rightarrow y=\dfrac{1}{x+1+Ce^x}$.",
            ],
            r'y=\frac{1}{x+1+Ce^x}',
        )],
        tags=['Bernoulli', 'PTVP cấp 1', 'đổi biến', 'vi phân'],
    ),
    F(
        'ptvp-vi-phan-toan-phan', 'c6-ptvp', 'c6-cap-1',
        'PTVP vi phân toàn phần (exact)',
        r'M(x,y)\,dx+N(x,y)\,dy=0,\quad \frac{\partial M}{\partial y}=\frac{\partial N}{\partial x}\ \Rightarrow\ \exists u:\ du=M\,dx+N\,dy',
        'Nếu M dx + N dy là vi phân toàn phần của hàm u(x, y) (điều kiện ∂M/∂y = ∂N/∂x) thì nghiệm của phương trình là u(x, y) = C.',
        symbols=[
            (r'M,\ N', 'hai hàm của x, y'),
            (r'u(x,y)', r'hàm thế với $u_x=M,\ u_y=N$'),
        ],
        conditions=[
            r'$M, N$ có đạo hàm riêng liên tục trên miền đơn liên',
            r'Điều kiện exact: $\dfrac{\partial M}{\partial y}=\dfrac{\partial N}{\partial x}$',
        ],
        examples=[(
            r"Giải $(2x+y)\,dx+(x+2y)\,dy=0$.",
            [
                r"$M=2x+y\Rightarrow M_y=1$; $N=x+2y\Rightarrow N_x=1$ nên exact.",
                r"Tìm $u$: $u=\int(2x+y)dx=x^2+xy+g(y)$.",
                r"$u_y=x+g'(y)=x+2y\Rightarrow g'(y)=2y\Rightarrow g=y^2$.",
                r"Nghiệm: $x^2+xy+y^2=C$.",
            ],
            r'x^2+xy+y^2=C',
        )],
        tags=['vi phân toàn phần', 'exact', 'PTVP cấp 1', 'hàm thế'],
    ),
    F(
        'ptvp-cap-2-thuan-nhat', 'c6-ptvp', 'c6-cap-2',
        'PTVP cấp hai thuần nhất hệ số hằng',
        r"ay''+by'+cy=0\ \Rightarrow\ ar^2+br+c=0,\qquad y=C_1e^{r_1x}+C_2e^{r_2x}",
        'Với phương trình thuần nhất hệ số hằng, tìm nghiệm dạng e^{rx} rồi giải phương trình đặc trưng bậc hai; dạng nghiệm phụ thuộc dấu của biệt thức Δ.',
        symbols=[
            (r'r', 'nghiệm của phương trình đặc trưng $ar^2+br+c=0$'),
            (r'\Delta=b^2-4ac', 'biệt thức của phương trình đặc trưng'),
        ],
        conditions=[
            r'$\Delta>0$ (hai nghiệm thực phân biệt $r_1,r_2$): $y=C_1e^{r_1x}+C_2e^{r_2x}$',
            r'$\Delta=0$ (nghiệm kép $r$): $y=(C_1+C_2x)e^{rx}$',
            r'$\Delta<0$ (nghiệm phức $r=\alpha\pm\beta i$): $y=e^{\alpha x}(C_1\cos\beta x+C_2\sin\beta x)$',
        ],
        examples=[(
            r"Giải $y''-3y'+2y=0$.",
            [
                r"Phương trình đặc trưng: $r^2-3r+2=0\Rightarrow r=1$ hoặc $r=2$.",
                r"Hai nghiệm thực phân biệt, $\Delta=1>0$.",
                r"Nghiệm tổng quát: $y=C_1e^{x}+C_2e^{2x}$.",
            ],
            r'y=C_1e^x+C_2e^{2x}',
        )],
        tags=['PTVP cấp 2', 'thuần nhất', 'phương trình đặc trưng', 'hệ số hằng'],
    ),
    F(
        'ptvp-cap-2-khong-thuan-nhat', 'c6-ptvp', 'c6-cap-2',
        'PTVP cấp hai không thuần nhất (nghiệm riêng)',
        r"ay''+by'+cy=f(x)\ \Rightarrow\ y=y_{tn}+y_{r},\qquad y_{tn}=C_1y_1+C_2y_2",
        'Nghiệm tổng quát = nghiệm tổng quát của phương trình thuần nhất (y_tn) cộng một nghiệm riêng y_r của phương trình không thuần nhất.',
        symbols=[
            (r'y_{tn}', 'nghiệm tổng quát của phương trình thuần nhất tương ứng'),
            (r'y_{r}', 'một nghiệm riêng nào đó của phương trình không thuần nhất'),
        ],
        conditions=[
            r'$f(x)$ có dạng đa thức, $e^{\alpha x}P(x)$, $P(x)\cos\beta x+Q(x)\sin\beta x$ hoặc tổng các dạng này → chọn $y_r$ cùng dạng',
            r'Nếu dạng $y_r$ trùng nghiệm của phương trình đặc trưng thì nhân thêm $x^s$ ($s$ là bội nghiệm)',
        ],
        examples=[(
            r"Giải $y''-y=e^{2x}$.",
            [
                r"Thuần nhất: $r^2-1=0\Rightarrow r=\pm 1$, $y_{tn}=C_1e^x+C_2e^{-x}$.",
                r"Vì $2$ không là nghiệm đặc trưng, chọn $y_r=Ae^{2x}$.",
                r"$4Ae^{2x}-Ae^{2x}=e^{2x}\Rightarrow 3A=1\Rightarrow A=\dfrac{1}{3}$.",
                r"$y=C_1e^x+C_2e^{-x}+\dfrac{1}{3}e^{2x}$.",
            ],
            r'y=C_1e^x+C_2e^{-x}+\frac{1}{3}e^{2x}',
        )],
        tags=['PTVP cấp 2', 'không thuần nhất', 'nghiệm riêng', 'hệ số hằng', 'đặc trưng'],
    ),
    F(
        'bien-thien-hang-so', 'c6-ptvp', 'c6-cap-2',
        'Phương pháp biến thiên hằng số',
        r"y_p=-y_1\int\frac{y_2 f}{aW}\,dx+y_2\int\frac{y_1 f}{aW}\,dx,\qquad W=y_1y_2'-y_1'y_2",
        'Khi không đoán được nghiệm riêng, dùng hai nghiệm độc lập y₁, y₂ của phương trình thuần nhất và Wronskian W để tìm nghiệm riêng bằng tích phân.',
        symbols=[
            (r'y_1,\ y_2', 'hai nghiệm độc lập của phương trình thuần nhất'),
            (r'W', 'Wronskian: $W=y_1y_2\'-y_1\'y_2\ne 0$'),
            (r'f(x)', 'vế phải của phương trình dạng $y\'\'+py\'+qy=f$ (a = 1)'),
        ],
        conditions=[
            r"Phương trình đưa về dạng chuẩn $y''+p(x)y'+q(x)y=f(x)$ (hệ số $a=1$)",
            r'$W\ne 0$ trên khoảng xét',
        ],
        examples=[(
            r"Tìm nghiệm riêng của $y''+y=\dfrac{1}{\sin x}$ bằng biến thiên hằng số.",
            [
                r"Thuần nhất: $y_1=\cos x,\ y_2=\sin x$, $W=\cos^2x+\sin^2x=1$.",
                r"$y_p=-\cos x\int\sin x\cdot\dfrac{dx}{\sin x}+\sin x\int\cos x\cdot\dfrac{dx}{\sin x}$.",
                r"$=-\cos x\cdot x+\sin x\cdot\ln|\sin x|$.",
                r"$y_p=-x\cos x+\sin x\ln|\sin x|$.",
            ],
            r'-x\cos x+\sin x\ln|\sin x|',
        )],
        tags=['biến thiên hằng số', 'Wronskian', 'PTVP cấp 2', 'nghiệm riêng'],
    ),
    F(
        'ptvp-he-tuyen-tinh', 'c6-ptvp', 'c6-cap-2',
        'Hệ PTVP tuyến tính hệ số hằng (phương pháp trị riêng)',
        r"\begin{cases}x'=ax+by\\y'=cx+dy\end{cases}\ \Rightarrow\ \det(A-\lambda I)=0",
        'Hệ tuyến tính X′ = AX giải bằng cách tìm trị riêng λ và vector riêng v của ma trận A; nghiệm là tổ hợp các e^{λt}v.',
        symbols=[
            (r'A', r'ma trận hệ số $\begin{pmatrix}a&b\\c&d\end{pmatrix}$'),
            (r'\lambda,\ \vec{v}', 'trị riêng và vector riêng của A'),
        ],
        conditions=[
            r'Trị riêng thực phân biệt $\lambda_1\ne\lambda_2$: $X=C_1e^{\lambda_1 t}\vec{v}_1+C_2e^{\lambda_2 t}\vec{v}_2$',
            r'Trị riêng phức $\alpha\pm\beta i$: tách phần thực và phần ảo thành hai nghiệm thực độc lập',
        ],
        examples=[(
            r"Giải hệ $\begin{cases}x'=y\\y'=x\end{cases}$.",
            [
                r"$A=\begin{pmatrix}0&1\\1&0\end{pmatrix}$; $\det(A-\lambda I)=\lambda^2-1=0\Rightarrow\lambda=\pm 1$.",
                r"$\lambda_1=1\Rightarrow\vec{v}_1=(1,1)$; $\lambda_2=-1\Rightarrow\vec{v}_2=(1,-1)$.",
                r"$x=C_1e^t+C_2e^{-t},\quad y=C_1e^t-C_2e^{-t}$.",
            ],
            r'x=C_1e^t+C_2e^{-t},\ y=C_1e^t-C_2e^{-t}',
        )],
        tags=['hệ PTVP', 'trị riêng', 'vector riêng', 'tuyến tính', 'hệ số hằng'],
    ),
    F(
        'ung-dung-ptvp-dao-dong', 'c6-ptvp', 'c6-ung-dung',
        'Ứng dụng: dao động điều hoà & tăng trưởng phân rã',
        r"y''+\omega^2 y=0\Rightarrow y=A\cos(\omega t+\varphi),\qquad \frac{dy}{dt}=ky\Rightarrow y=y_0e^{kt}",
        'Dao động điều hoà mô tả bằng phương trình vi phân bậc hai y″ + ω²y = 0 với nghiệm hình sin tần số ω. Quá trình tăng trưởng/phân rã theo thời gian tuân theo y′ = ky.',
        symbols=[
            (r'\omega', 'tần số góc riêng của dao động'),
            (r'A', 'biên độ dao động'),
            (r'\varphi', 'pha ban đầu'),
            (r'k', 'hằng số tốc độ tăng trưởng ($k>0$) hoặc phân rã ($k<0$)'),
        ],
        conditions=[
            r"Dao động điều hoà: $k=\omega^2>0$; hai hằng số $A,\varphi$ được xác định từ điều kiện đầu $y(0),\ y'(0)$",
            r'Tăng trưởng $k>0$, phân rã $k<0$; chu kỳ bán rã $T=\dfrac{\ln 2}{-k}$',
        ],
        examples=[(
            r"Một chất phóng xạ phân rã theo $N'= -kN$, chu kỳ bán rã $T=10$ ngày. Ban đầu có $100$ g. Tìm khối lượng sau $t$ ngày và số còn lại sau $30$ ngày.",
            [
                r"Nghiệm: $N(t)=N_0e^{-kt}$; $N_0=100$.",
                r"$N(T)=\dfrac{N_0}{2}\Rightarrow e^{-kT}=\dfrac{1}{2}\Rightarrow k=\dfrac{\ln 2}{10}$.",
                r"$N(30)=100\cdot 2^{-30/10}=100\cdot\dfrac{1}{8}=12{,}5$ g.",
            ],
            r'N(t)=100e^{-\frac{\ln 2}{10}t};\ N(30)=12{,}5\ \text{g}',
        )],
        tags=['ứng dụng', 'dao động', 'phân rã', 'tăng trưởng', 'PTVP', 'bán rã'],
    ),
]
# ============================================================ ĐẠI SỐ TUYẾN TÍNH
# ------------------------------------- Đại số 1 · Tập hợp, ánh xạ & số phức
SEED_FORMULAS += [
    F(
        'ds-luat-de-morgan', 'd1-so-phuc', 'd1-tap-hop',
        'Luật De Morgan',
        r'\overline{A\cup B}=\overline{A}\cap\overline{B},\qquad \overline{A\cap B}=\overline{A}\cup\overline{B}',
        'Phần bù của hợp bằng giao các phần bù; phần bù của giao bằng hợp các phần bù.',
        symbols=[(r'\overline{A}', 'phần bù của A trong tập vũ trụ U')],
        conditions=[r'$A, B$ là các tập con của cùng một tập $U$'],
        examples=[(
            r'Cho $U=\{1,2,3,4,5,6\}$, $A=\{1,2,3\}$, $B=\{3,4\}$. Tìm $\overline{A\cup B}$.',
            [
                r'$\overline{A}=\{4,5,6\}$ và $\overline{B}=\{1,2,5,6\}$.',
                r'Theo De Morgan: $\overline{A\cup B}=\overline{A}\cap\overline{B}=\{5,6\}$.',
                r'Kiểm tra: $A\cup B=\{1,2,3,4\}$ nên phần bù đúng là $\{5,6\}$.',
            ],
            r'\{5,6\}',
        )],
        tags=['tập hợp', 'De Morgan', 'phần bù'],
    ),
    F(
        'ds-nguyen-ly-bao-ham-loai-tru', 'd1-so-phuc', 'd1-tap-hop',
        'Số phần tử của hợp (bao hàm – loại trừ)',
        r'|A\cup B|=|A|+|B|-|A\cap B|',
        'Đếm số phần tử của hợp hai tập hữu hạn: cộng số phần tử từng tập rồi trừ phần bị đếm hai lần.',
        symbols=[(r'|A|', 'số phần tử của tập A')],
        conditions=[r'$A, B$ là tập hữu hạn'],
        examples=[(
            r'Một lớp có 25 bạn học tiếng Anh, 18 bạn học tiếng Pháp, 10 bạn học cả hai. Có bao nhiêu bạn học ít nhất một thứ tiếng?',
            [
                r'$|A|=25$, $|B|=18$, $|A\cap B|=10$.',
                r'$|A\cup B|=25+18-10=33$.',
            ],
            r'33',
        )],
        tags=['tập hợp', 'đếm', 'bao hàm loại trừ'],
    ),
    F(
        'ds-don-anh-toan-anh-song-anh', 'd1-so-phuc', 'd1-tap-hop',
        'Đơn ánh, toàn ánh, song ánh',
        r'\text{đơn ánh: } f(x_1)=f(x_2)\Rightarrow x_1=x_2;\qquad \text{toàn ánh: } \forall y\in Y,\ \exists x\in X:\ f(x)=y',
        'Phân loại ánh xạ: hai phần tử khác nhau có ảnh khác nhau, và mọi phần tử của tập đích đều có nghịch ảnh. Ánh xạ có cả hai tính chất là song ánh và có ánh xạ ngược.',
        symbols=[
            (r'f:X\to Y', 'ánh xạ từ tập nguồn X vào tập đích Y'),
            (r'f^{-1}', 'ánh xạ ngược, chỉ tồn tại khi f là song ánh'),
        ],
        conditions=['Kết luận phụ thuộc vào tập nguồn và tập đích, không chỉ vào biểu thức của f'],
        examples=[(
            r'Chứng minh $f:\mathbb{R}\to\mathbb{R}$, $f(x)=2x+3$ là song ánh và tìm $f^{-1}$.',
            [
                r'Đơn ánh: $2x_1+3=2x_2+3\Rightarrow x_1=x_2$.',
                r'Toàn ánh: với mọi $y$, phương trình $2x+3=y$ có nghiệm $x=\dfrac{y-3}{2}$.',
                r'Vậy $f$ là song ánh và $f^{-1}(y)=\dfrac{y-3}{2}$.',
            ],
            r'f^{-1}(y)=\frac{y-3}{2}',
        )],
        tags=['ánh xạ', 'đơn ánh', 'toàn ánh', 'song ánh', 'ánh xạ ngược'],
    ),
    F(
        'ds-so-phuc-dai-so', 'd1-so-phuc', 'd1-dang-dai-so',
        'Số phức dạng đại số, môđun & phép chia',
        r'z=a+bi,\quad \bar z=a-bi,\quad |z|=\sqrt{a^2+b^2},\quad \frac{z}{w}=\frac{z\,\bar w}{|w|^2}',
        'Biểu diễn số phức qua phần thực và phần ảo; môđun là độ dài vectơ biểu diễn; muốn chia thì nhân tử và mẫu với liên hợp của mẫu.',
        symbols=[
            (r'i', 'đơn vị ảo, $i^2=-1$'),
            (r'\bar z', 'số phức liên hợp của z'),
            (r'|z|', 'môđun của z'),
        ],
        conditions=[r'$w\ne 0$ khi thực hiện phép chia'],
        examples=[(
            r'Tính $\dfrac{3+4i}{1-2i}$.',
            [
                r'Nhân liên hợp của mẫu: $\dfrac{(3+4i)(1+2i)}{(1-2i)(1+2i)}$.',
                r'Mẫu: $1^2+2^2=5$. Tử: $3+6i+4i+8i^2=-5+10i$.',
                r'Kết quả: $\dfrac{-5+10i}{5}=-1+2i$.',
            ],
            r'-1+2i',
        )],
        tags=['số phức', 'môđun', 'liên hợp'],
    ),
    F(
        'ds-cong-thuc-moivre', 'd1-so-phuc', 'd1-dang-luong-giac',
        'Dạng lượng giác & công thức Moivre',
        r'z=r(\cos\varphi+i\sin\varphi)\ \Rightarrow\ z^n=r^n(\cos n\varphi+i\sin n\varphi)',
        'Muốn nâng số phức lên luỹ thừa n, viết nó theo môđun và argument, rồi luỹ thừa môđun và nhân argument với n.',
        symbols=[
            (r'r=|z|', 'môđun của z'),
            (r'\varphi', 'argument của z'),
            (r'n', 'số mũ nguyên'),
        ],
        conditions=[r'$z\ne 0$', r'$\varphi$ xác định sai khác bội của $2\pi$'],
        examples=[(
            r'Tính $(1+i)^8$.',
            [
                r'$r=\sqrt{1^2+1^2}=\sqrt2$ và $\varphi=\dfrac{\pi}{4}$.',
                r'$(1+i)^8=(\sqrt2)^8\left(\cos\dfrac{8\pi}{4}+i\sin\dfrac{8\pi}{4}\right)$.',
                r'$=16(\cos 2\pi+i\sin 2\pi)=16$.',
            ],
            r'16',
        )],
        tags=['số phức', 'Moivre', 'dạng lượng giác', 'argument'],
    ),
    F(
        'ds-can-bac-n-so-phuc', 'd1-so-phuc', 'd1-dang-luong-giac',
        'Căn bậc n của số phức',
        r'\sqrt[n]{z}=\sqrt[n]{r}\left(\cos\frac{\varphi+2k\pi}{n}+i\sin\frac{\varphi+2k\pi}{n}\right),\quad k=0,1,\dots,n-1',
        'Mỗi số phức khác 0 có đúng n căn bậc n, là các đỉnh của một đa giác đều n cạnh nội tiếp đường tròn tâm O.',
        symbols=[
            (r'r,\ \varphi', 'môđun và argument của z'),
            (r'k', 'chỉ số của từng căn'),
        ],
        conditions=[r'$z\ne 0$, $n$ nguyên, $n\ge 2$'],
        examples=[(
            r'Tìm các căn bậc ba của $8$.',
            [
                r'$8=8(\cos 0+i\sin 0)$ nên các căn là $2\left(\cos\dfrac{2k\pi}{3}+i\sin\dfrac{2k\pi}{3}\right)$, $k=0,1,2$.',
                r'$k=0$: $z_0=2$.',
                r'$k=1$: $z_1=-1+i\sqrt3$; $k=2$: $z_2=-1-i\sqrt3$.',
            ],
            r'2,\quad -1+i\sqrt3,\quad -1-i\sqrt3',
        )],
        tags=['số phức', 'căn bậc n', 'dạng lượng giác'],
    ),
]
# ------------------------------------- Đại số 2 · Ma trận & định thức
SEED_FORMULAS += [
    F(
        'ds-nhan-ma-tran', 'd2-ma-tran', 'd2-phep-toan',
        'Phép nhân ma trận',
        r'(AB)_{ij}=\sum_{k=1}^{n}a_{ik}b_{kj}',
        'Phần tử ở hàng i cột j của tích bằng tổng các tích tương ứng giữa hàng i của ma trận trước và cột j của ma trận sau.',
        symbols=[
            (r'A', r'ma trận cỡ $m\times n$'),
            (r'B', r'ma trận cỡ $n\times p$'),
        ],
        conditions=[
            'Số cột của A bằng số hàng của B; kết quả có cỡ m × p',
            r'Nói chung $AB\ne BA$',
        ],
        examples=[(
            r'Tính $\begin{pmatrix}1&2\\3&4\end{pmatrix}\begin{pmatrix}0&1\\1&2\end{pmatrix}$.',
            [
                r'Hàng 1: $1\cdot0+2\cdot1=2$ và $1\cdot1+2\cdot2=5$.',
                r'Hàng 2: $3\cdot0+4\cdot1=4$ và $3\cdot1+4\cdot2=11$.',
            ],
            r'\begin{pmatrix}2&5\\4&11\end{pmatrix}',
        )],
        tags=['ma trận', 'nhân ma trận'],
    ),
    F(
        'ds-ma-tran-chuyen-vi', 'd2-ma-tran', 'd2-phep-toan',
        'Tính chất ma trận chuyển vị',
        r'(A+B)^T=A^T+B^T,\qquad (AB)^T=B^TA^T,\qquad (A^T)^T=A',
        'Đổi hàng thành cột; khi áp dụng cho một tích thì thứ tự hai thừa số bị đảo ngược.',
        symbols=[(r'A^T', r'ma trận chuyển vị: $(A^T)_{ij}=a_{ji}$')],
        conditions=['Các phép cộng và nhân tương ứng phải thực hiện được'],
        examples=[(
            r'Cho $A=\begin{pmatrix}1&2\\3&4\end{pmatrix}$, $B=\begin{pmatrix}0&1\\1&2\end{pmatrix}$. Tính $(AB)^T$.',
            [
                r'$(AB)^T=B^TA^T=\begin{pmatrix}0&1\\1&2\end{pmatrix}\begin{pmatrix}1&3\\2&4\end{pmatrix}$.',
                r'Nhân ra: $\begin{pmatrix}2&4\\5&11\end{pmatrix}$.',
            ],
            r'\begin{pmatrix}2&4\\5&11\end{pmatrix}',
        )],
        tags=['ma trận', 'chuyển vị', 'đối xứng'],
    ),
    F(
        'ds-dinh-thuc-cap-2-3', 'd2-ma-tran', 'd2-dinh-thuc',
        'Định thức cấp 2 và cấp 3 (quy tắc Sarrus)',
        r'\begin{vmatrix}a&b\\c&d\end{vmatrix}=ad-bc,\qquad \det A=a_{11}a_{22}a_{33}+a_{12}a_{23}a_{31}+a_{13}a_{21}a_{32}-a_{13}a_{22}a_{31}-a_{12}a_{21}a_{33}-a_{11}a_{23}a_{32}',
        'Tính trực tiếp định thức cỡ nhỏ: lấy tổng tích theo các đường chéo chính trừ tổng tích theo các đường chéo phụ.',
        symbols=[(r'\det A,\ |A|', 'định thức của ma trận vuông A')],
        conditions=['Quy tắc Sarrus chỉ dùng cho định thức cấp 3'],
        examples=[(
            r'Tính $\begin{vmatrix}1&2&3\\0&1&4\\5&6&0\end{vmatrix}$.',
            [
                r'Các tích mang dấu cộng: $1\cdot1\cdot0+2\cdot4\cdot5+3\cdot0\cdot6=40$.',
                r'Các tích mang dấu trừ: $3\cdot1\cdot5+2\cdot0\cdot0+1\cdot4\cdot6=39$.',
                r'Định thức bằng $40-39=1$.',
            ],
            r'1',
        )],
        tags=['định thức', 'Sarrus', 'ma trận'],
    ),
    F(
        'ds-khai-trien-laplace', 'd2-ma-tran', 'd2-dinh-thuc',
        'Khai triển định thức theo hàng, cột (Laplace)',
        r'\det A=\sum_{j=1}^{n}a_{ij}A_{ij}=\sum_{j=1}^{n}(-1)^{i+j}a_{ij}M_{ij}',
        'Đưa định thức cấp n về các định thức cấp n − 1 bằng cách khai triển theo một hàng (hoặc một cột). Nên chọn hàng hay cột có nhiều số 0.',
        symbols=[
            (r'M_{ij}', 'định thức còn lại sau khi bỏ hàng i, cột j'),
            (r'A_{ij}', r'phần bù đại số: $A_{ij}=(-1)^{i+j}M_{ij}$'),
        ],
        conditions=['A là ma trận vuông cấp n'],
        examples=[(
            r'Tính $\begin{vmatrix}2&0&1\\3&0&5\\1&4&2\end{vmatrix}$.',
            [
                r'Cột 2 chỉ có một phần tử khác 0 là $a_{32}=4$, nên khai triển theo cột 2.',
                r'$\det A=4\cdot(-1)^{3+2}\begin{vmatrix}2&1\\3&5\end{vmatrix}$.',
                r'$=-4\cdot(10-3)=-28$.',
            ],
            r'-28',
        )],
        tags=['định thức', 'Laplace', 'phần bù đại số', 'khai triển'],
    ),
    F(
        'ds-tinh-chat-dinh-thuc', 'd2-ma-tran', 'd2-dinh-thuc',
        'Tính chất của định thức',
        r'\det(AB)=\det A\cdot\det B,\qquad \det(A^T)=\det A,\qquad \det(kA)=k^n\det A,\qquad \det(A^{-1})=\frac{1}{\det A}',
        'Các quy tắc tính nhanh định thức của tích, chuyển vị, bội số và nghịch đảo mà không cần khai triển.',
        symbols=[
            (r'n', 'cấp của ma trận vuông A, B'),
            (r'k', 'một số thực'),
        ],
        conditions=[
            r'$A,B$ vuông cùng cấp; công thức cuối cần $\det A\ne 0$',
            'Đổi chỗ hai hàng thì định thức đổi dấu; cộng vào một hàng bội của hàng khác thì định thức không đổi',
        ],
        examples=[(
            r'Cho $A$ vuông cấp 3, $\det A=2$. Tính $\det(3A^2)$.',
            [
                r'$\det(3A^2)=3^3\det(A^2)$ vì $A^2$ có cấp 3.',
                r'$\det(A^2)=(\det A)^2=4$.',
                r'Kết quả: $27\cdot4=108$.',
            ],
            r'108',
        )],
        tags=['định thức', 'tính chất'],
    ),
    F(
        'ds-ma-tran-nghich-dao-phu-hop', 'd2-ma-tran', 'd2-nghich-dao',
        'Ma trận nghịch đảo qua ma trận phụ hợp',
        r'A^{-1}=\frac{1}{\det A}\,A^{*},\qquad A^{*}=(A_{ij})^T;\qquad \begin{pmatrix}a&b\\c&d\end{pmatrix}^{-1}=\frac{1}{ad-bc}\begin{pmatrix}d&-b\\-c&a\end{pmatrix}',
        'Tìm ma trận B sao cho AB = BA = E bằng cách lập bảng các phần bù đại số, chuyển vị rồi chia cho định thức.',
        symbols=[
            (r'A^{*}', 'ma trận phụ hợp của A'),
            (r'A_{ij}', 'phần bù đại số của phần tử hàng i, cột j'),
        ],
        conditions=[r'$A$ vuông và $\det A\ne 0$'],
        examples=[(
            r'Tìm nghịch đảo của $A=\begin{pmatrix}2&1\\5&3\end{pmatrix}$.',
            [
                r'$\det A=2\cdot3-1\cdot5=1\ne0$ nên $A$ khả nghịch.',
                r'$A^{-1}=\dfrac{1}{1}\begin{pmatrix}3&-1\\-5&2\end{pmatrix}$.',
                r'Thử lại: $A\,A^{-1}=\begin{pmatrix}1&0\\0&1\end{pmatrix}$.',
            ],
            r'\begin{pmatrix}3&-1\\-5&2\end{pmatrix}',
        )],
        tags=['ma trận nghịch đảo', 'ma trận phụ hợp', 'định thức'],
    ),
    F(
        'ds-nghich-dao-gauss-jordan', 'd2-ma-tran', 'd2-nghich-dao',
        'Tìm nghịch đảo bằng Gauss–Jordan',
        r'\bigl[\,A\mid E\,\bigr]\ \xrightarrow{\ \text{biến đổi sơ cấp theo hàng}\ }\ \bigl[\,E\mid A^{-1}\,\bigr]',
        'Ghép ma trận đơn vị vào bên phải rồi chỉ biến đổi sơ cấp trên hàng cho tới khi vế trái thành ma trận đơn vị; vế phải lúc đó là ma trận cần tìm.',
        symbols=[(r'E', 'ma trận đơn vị cùng cấp với A')],
        conditions=[
            'Chỉ biến đổi trên hàng, không trộn với biến đổi trên cột',
            'Nếu vế trái xuất hiện hàng toàn 0 thì A không khả nghịch',
        ],
        examples=[(
            r'Tìm nghịch đảo của $A=\begin{pmatrix}1&2\\3&7\end{pmatrix}$.',
            [
                r'Lập $\left[\begin{array}{cc|cc}1&2&1&0\\3&7&0&1\end{array}\right]$.',
                r'$h_2-3h_1$: $\left[\begin{array}{cc|cc}1&2&1&0\\0&1&-3&1\end{array}\right]$.',
                r'$h_1-2h_2$: $\left[\begin{array}{cc|cc}1&0&7&-2\\0&1&-3&1\end{array}\right]$.',
            ],
            r'\begin{pmatrix}7&-2\\-3&1\end{pmatrix}',
        )],
        tags=['ma trận nghịch đảo', 'Gauss-Jordan', 'biến đổi sơ cấp'],
    ),
    F(
        'ds-hang-ma-tran', 'd2-ma-tran', 'd2-hang',
        'Hạng của ma trận',
        r'r(A)=\text{số hàng khác không }\allowbreak\text{của dạng bậc thang của }A,\qquad r(A)=r(A^T)\le\min(m,n)',
        'Đưa ma trận về dạng bậc thang rồi đếm số hàng khác không. Số này cũng bằng cấp cao nhất của định thức con khác 0.',
        symbols=[
            (r'r(A)', 'hạng của ma trận A'),
            (r'm,\ n', 'số hàng và số cột của A'),
        ],
        conditions=['Biến đổi sơ cấp không làm thay đổi hạng'],
        examples=[(
            r'Tìm hạng của $A=\begin{pmatrix}1&2&3\\2&4&6\\1&1&1\end{pmatrix}$.',
            [
                r'$h_2-2h_1$ cho hàng $(0,0,0)$; $h_3-h_1$ cho hàng $(0,-1,-2)$.',
                r'Đổi chỗ hai hàng cuối: $\begin{pmatrix}1&2&3\\0&-1&-2\\0&0&0\end{pmatrix}$.',
                r'Có 2 hàng khác không nên $r(A)=2$.',
            ],
            r'r(A)=2',
        )],
        tags=['hạng', 'ma trận', 'bậc thang'],
    ),
]
# ------------------------------------- Đại số 3 · Hệ phương trình tuyến tính
SEED_FORMULAS += [
    F(
        'ds-quy-tac-cramer', 'd3-he-phuong-trinh', 'd3-cramer',
        'Quy tắc Cramer',
        r'x_j=\frac{D_j}{D},\qquad D=\det A\ne 0,\quad j=1,\dots,n',
        'Hệ có số phương trình bằng số ẩn và định thức hệ số khác 0 thì có nghiệm duy nhất; mỗi ẩn là thương của hai định thức.',
        symbols=[
            (r'D', 'định thức của ma trận hệ số A'),
            (r'D_j', 'định thức nhận được khi thay cột j của A bằng cột vế phải'),
        ],
        conditions=['A là ma trận vuông', r'$D\ne 0$'],
        examples=[(
            r'Giải hệ $\begin{cases}2x+y=5\\x-3y=-1\end{cases}$.',
            [
                r'$D=\begin{vmatrix}2&1\\1&-3\end{vmatrix}=-7$.',
                r'$D_x=\begin{vmatrix}5&1\\-1&-3\end{vmatrix}=-14$, $D_y=\begin{vmatrix}2&5\\1&-1\end{vmatrix}=-7$.',
                r'$x=\dfrac{-14}{-7}=2$, $y=\dfrac{-7}{-7}=1$.',
            ],
            r'(x,y)=(2,1)',
        )],
        tags=['Cramer', 'hệ phương trình', 'định thức'],
    ),
    F(
        'ds-giai-he-bang-nghich-dao', 'd3-he-phuong-trinh', 'd3-cramer',
        'Giải hệ bằng ma trận nghịch đảo',
        r'AX=B\ \Rightarrow\ X=A^{-1}B,\qquad XA=B\ \Rightarrow\ X=BA^{-1}',
        'Viết hệ dưới dạng phương trình ma trận rồi nhân hai vế với nghịch đảo của ma trận hệ số, đúng phía.',
        symbols=[
            (r'A', 'ma trận hệ số'),
            (r'X', 'ma trận (cột) ẩn'),
            (r'B', 'ma trận (cột) vế phải'),
        ],
        conditions=[r'$\det A\ne 0$', 'Phải nhân nghịch đảo đúng bên trái hoặc bên phải'],
        examples=[(
            r'Giải $\begin{pmatrix}2&1\\5&3\end{pmatrix}X=\begin{pmatrix}1\\2\end{pmatrix}$.',
            [
                r'$A^{-1}=\begin{pmatrix}3&-1\\-5&2\end{pmatrix}$ vì $\det A=1$.',
                r'$X=\begin{pmatrix}3&-1\\-5&2\end{pmatrix}\begin{pmatrix}1\\2\end{pmatrix}=\begin{pmatrix}1\\-1\end{pmatrix}$.',
            ],
            r'X=\begin{pmatrix}1\\-1\end{pmatrix}',
        )],
        tags=['hệ phương trình', 'phương trình ma trận', 'ma trận nghịch đảo'],
    ),
    F(
        'ds-kronecker-capelli', 'd3-he-phuong-trinh', 'd3-gauss',
        'Định lý Kronecker–Capelli',
        r'\begin{cases}r(A)<r(\bar A): & \text{vô nghiệm}\\ r(A)=r(\bar A)=n: & \text{nghiệm duy nhất}\\ r(A)=r(\bar A)<n: & \text{vô số nghiệm}\end{cases}',
        'Biện luận số nghiệm của hệ tuyến tính bằng cách so sánh hạng của ma trận hệ số, hạng của ma trận mở rộng và số ẩn.',
        symbols=[
            (r'\bar A=[A\mid B]', 'ma trận mở rộng'),
            (r'n', 'số ẩn của hệ'),
        ],
        conditions=['Khi có vô số nghiệm, số ẩn tự do bằng n − r(A)'],
        examples=[(
            r'Tìm $m$ để hệ $\begin{cases}x+y=1\\2x+2y=m\end{cases}$ có nghiệm.',
            [
                r'$h_2-2h_1$: $\left[\begin{array}{cc|c}1&1&1\\0&0&m-2\end{array}\right]$.',
                r'$r(A)=1$. Hệ có nghiệm khi $r(\bar A)=1$, tức $m-2=0$.',
                r'Với $m=2$ hệ có vô số nghiệm $(1-t,\ t)$; với $m\ne2$ hệ vô nghiệm.',
            ],
            r'm=2',
        )],
        tags=['Kronecker-Capelli', 'biện luận', 'hạng', 'hệ phương trình'],
    ),
    F(
        'ds-phuong-phap-gauss', 'd3-he-phuong-trinh', 'd3-gauss',
        'Phương pháp khử Gauss',
        r'[A\mid B]\ \xrightarrow{\ h_i\leftrightarrow h_j,\ \ kh_i\,(k\ne0),\ \ h_i+kh_j\ }\ [\text{bậc thang}]\ \Rightarrow\ \text{giải ngược từ dưới lên}',
        'Dùng ba phép biến đổi sơ cấp trên hàng để đưa ma trận mở rộng về dạng bậc thang rồi tìm ẩn từ phương trình cuối.',
        symbols=[(r'h_i', 'hàng thứ i của ma trận mở rộng')],
        conditions=['Chỉ biến đổi trên hàng', 'Dùng được cho mọi hệ, kể cả khi số phương trình khác số ẩn'],
        examples=[(
            r'Giải hệ $\begin{cases}x+y+z=6\\2x+y-z=1\\x-y+z=2\end{cases}$.',
            [
                r'$h_2-2h_1$: $-y-3z=-11$; $h_3-h_1$: $-2y=-4$.',
                r'Từ phương trình cuối: $y=2$. Thay vào: $-2-3z=-11\Rightarrow z=3$.',
                r'$x=6-2-3=1$.',
            ],
            r'(x,y,z)=(1,2,3)',
        )],
        tags=['Gauss', 'khử Gauss', 'hệ phương trình', 'biến đổi sơ cấp'],
    ),
    F(
        'ds-he-thuan-nhat', 'd3-he-phuong-trinh', 'd3-thuan-nhat',
        'Hệ thuần nhất có nghiệm không tầm thường',
        r'AX=0\ \text{có nghiệm}\ X\ne0\iff r(A)<n\qquad(\text{khi } A \text{ vuông}:\ \det A=0)',
        'Hệ có vế phải bằng 0 luôn có nghiệm 0; hệ có thêm nghiệm khác 0 khi và chỉ khi hạng nhỏ hơn số ẩn.',
        symbols=[(r'n', 'số ẩn'), (r'r(A)', 'hạng ma trận hệ số')],
        conditions=['Mọi vế phải bằng 0'],
        examples=[(
            r'Tìm $m$ để hệ $\begin{cases}x+2y=0\\3x+my=0\end{cases}$ có nghiệm khác $(0,0)$.',
            [
                r'$\det A=\begin{vmatrix}1&2\\3&m\end{vmatrix}=m-6$.',
                r'Hệ có nghiệm khác không khi $m-6=0$, tức $m=6$.',
            ],
            r'm=6',
        )],
        tags=['hệ thuần nhất', 'nghiệm không tầm thường', 'định thức'],
    ),
    F(
        'ds-cau-truc-nghiem', 'd3-he-phuong-trinh', 'd3-thuan-nhat',
        'Cấu trúc nghiệm của hệ tuyến tính',
        r'X=X_r+c_1X_1+\dots+c_{k}X_{k},\qquad k=n-r(A)',
        'Nghiệm tổng quát của hệ không thuần nhất bằng một nghiệm riêng cộng với nghiệm tổng quát của hệ thuần nhất tương ứng.',
        symbols=[
            (r'X_r', 'một nghiệm riêng của AX = B'),
            (r'X_1,\dots,X_k', 'hệ nghiệm cơ bản của AX = 0'),
            (r'c_i', 'hằng số tuỳ ý'),
        ],
        conditions=['Hệ AX = B có nghiệm'],
        examples=[(
            r'Viết nghiệm tổng quát của $x+y+z=3$ trong $\mathbb{R}^3$.',
            [
                r'Nghiệm riêng: $X_r=(3,0,0)$. Số ẩn tự do: $3-1=2$.',
                r'Hệ thuần nhất $x=-y-z$ có hệ nghiệm cơ bản $(-1,1,0)$, $(-1,0,1)$.',
                r'Vậy $X=(3,0,0)+s(-1,1,0)+t(-1,0,1)$.',
            ],
            r'X=(3,0,0)+s(-1,1,0)+t(-1,0,1)',
        )],
        tags=['nghiệm tổng quát', 'hệ nghiệm cơ bản', 'nghiệm riêng'],
    ),
]
# ------------------------------------- Đại số 4 · Không gian vectơ
SEED_FORMULAS += [
    F(
        'ds-khong-gian-con', 'd4-khong-gian-vecto', 'd4-khong-gian-con',
        'Tiêu chuẩn không gian vectơ con',
        r'W\le V\iff W\ne\varnothing\ \text{và}\ \forall u,v\in W,\ \forall\alpha,\beta\in\mathbb{R}:\ \alpha u+\beta v\in W',
        'Một tập con khác rỗng của không gian vectơ là không gian con khi nó đóng kín với mọi tổ hợp tuyến tính.',
        symbols=[
            (r'W\le V', 'W là không gian con của V'),
            (r'\alpha,\ \beta', 'các số thực bất kỳ'),
        ],
        conditions=['Nếu vectơ 0 không thuộc W thì W chắc chắn không phải không gian con'],
        examples=[(
            r'Chứng minh $W=\{(x,y,z)\mid x+y-z=0\}$ là không gian con của $\mathbb{R}^3$.',
            [
                r'$(0,0,0)\in W$ nên $W\ne\varnothing$.',
                r'Lấy $u=(x_1,y_1,z_1)$, $v=(x_2,y_2,z_2)$ thuộc $W$ và $\alpha,\beta\in\mathbb{R}$.',
                r'$(\alpha x_1+\beta x_2)+(\alpha y_1+\beta y_2)-(\alpha z_1+\beta z_2)=\alpha\cdot0+\beta\cdot0=0$ nên $\alpha u+\beta v\in W$.',
            ],
            r'W là không gian con của $\mathbb{R}^3$',
        )],
        tags=['không gian con', 'không gian vectơ'],
    ),
    F(
        'ds-doc-lap-tuyen-tinh', 'd4-khong-gian-vecto', 'd4-doc-lap',
        'Độc lập tuyến tính',
        r'c_1v_1+c_2v_2+\dots+c_kv_k=0\ \Rightarrow\ c_1=c_2=\dots=c_k=0',
        'Một hệ vectơ mà tổ hợp tuyến tính bằng 0 chỉ xảy ra khi mọi hệ số bằng 0; không vectơ nào biểu diễn được qua các vectơ còn lại.',
        symbols=[(r'v_1,\dots,v_k', 'hệ vectơ đang xét'), (r'c_i', 'các hệ số thực')],
        conditions=[
            r'Tương đương: ma trận lập từ $k$ vectơ có hạng bằng $k$',
            r'Với $n$ vectơ trong $\mathbb{R}^n$: định thức khác 0',
        ],
        examples=[(
            r'Xét tính độc lập tuyến tính của $v_1=(1,2)$, $v_2=(3,4)$.',
            [
                r'$\begin{vmatrix}1&2\\3&4\end{vmatrix}=4-6=-2\ne0$.',
                r'Định thức khác 0 nên hệ độc lập tuyến tính.',
            ],
            r'Hệ độc lập tuyến tính',
        )],
        tags=['độc lập tuyến tính', 'phụ thuộc tuyến tính', 'hạng'],
    ),
    F(
        'ds-chieu-bao-tuyen-tinh', 'd4-khong-gian-vecto', 'd4-doc-lap',
        'Số chiều của không gian sinh bởi hệ vectơ',
        r'\dim\operatorname{span}\{v_1,\dots,v_k\}=r(v_1,\dots,v_k)',
        'Tập mọi tổ hợp tuyến tính của một hệ vectơ là không gian con có số chiều bằng hạng của hệ đó.',
        symbols=[
            (r'\operatorname{span}', 'bao tuyến tính, tập mọi tổ hợp tuyến tính'),
            (r'r', 'hạng của ma trận có các hàng là $v_1,\\dots,v_k$'),
        ],
        conditions=['Các hàng khác 0 của dạng bậc thang tạo thành một cơ sở của không gian sinh'],
        examples=[(
            r'Tìm số chiều của không gian sinh bởi $(1,0,1)$, $(0,1,1)$, $(1,1,2)$.',
            [
                r'Nhận thấy $(1,1,2)=(1,0,1)+(0,1,1)$.',
                r'Hai vectơ đầu không tỉ lệ nên độc lập tuyến tính, hạng bằng 2.',
            ],
            r'2',
        )],
        tags=['bao tuyến tính', 'span', 'số chiều', 'hạng'],
    ),
    F(
        'ds-toa-do-theo-co-so', 'd4-khong-gian-vecto', 'd4-co-so',
        'Cơ sở và toạ độ của vectơ',
        r'v=x_1e_1+x_2e_2+\dots+x_ne_n\iff [v]_{\mathcal B}=(x_1,x_2,\dots,x_n)^T',
        'Khi có một hệ vừa sinh ra không gian vừa độc lập tuyến tính, mỗi vectơ viết được duy nhất thành tổ hợp tuyến tính của hệ đó; các hệ số là toạ độ.',
        symbols=[
            (r'\mathcal B=\{e_1,\dots,e_n\}', 'cơ sở của không gian V'),
            (r'[v]_{\mathcal B}', 'cột toạ độ của v'),
        ],
        conditions=[r'Trong không gian $n$ chiều, $n$ vectơ độc lập tuyến tính luôn là một cơ sở'],
        examples=[(
            r'Tìm toạ độ của $v=(5,1)$ theo cơ sở $e_1=(1,1)$, $e_2=(1,-1)$.',
            [
                r'Giải $x_1(1,1)+x_2(1,-1)=(5,1)$: $\begin{cases}x_1+x_2=5\\x_1-x_2=1\end{cases}$.',
                r'Suy ra $x_1=3$, $x_2=2$.',
            ],
            r'[v]_{\mathcal B}=(3,2)^T',
        )],
        tags=['cơ sở', 'toạ độ', 'số chiều'],
    ),
    F(
        'ds-doi-co-so', 'd4-khong-gian-vecto', 'd4-co-so',
        'Công thức đổi cơ sở',
        r"[v]_{\mathcal B}=P\,[v]_{\mathcal B'},\qquad [v]_{\mathcal B'}=P^{-1}[v]_{\mathcal B}",
        'Liên hệ giữa toạ độ của cùng một vectơ trong hai cơ sở khác nhau thông qua ma trận chuyển.',
        symbols=[
            (r'P', "ma trận chuyển từ cơ sở B sang B′: các cột là toạ độ của vectơ trong B′ theo B"),
        ],
        conditions=['Ma trận chuyển luôn khả nghịch'],
        examples=[(
            r"Cho $\mathcal B$ là cơ sở chính tắc, $\mathcal B'=\{(1,1),(1,-1)\}$. Tìm toạ độ của $v=(4,2)$ theo $\mathcal B'$.",
            [
                r'$P=\begin{pmatrix}1&1\\1&-1\end{pmatrix}$, $P^{-1}=\dfrac12\begin{pmatrix}1&1\\1&-1\end{pmatrix}$.',
                r"$[v]_{\mathcal B'}=\dfrac12\begin{pmatrix}1&1\\1&-1\end{pmatrix}\begin{pmatrix}4\\2\end{pmatrix}=\begin{pmatrix}3\\1\end{pmatrix}$.",
            ],
            r"[v]_{\mathcal B'}=(3,1)^T",
        )],
        tags=['đổi cơ sở', 'ma trận chuyển', 'toạ độ'],
    ),
    F(
        'ds-chieu-tong-giao', 'd4-khong-gian-vecto', 'd4-co-so',
        'Số chiều của tổng và giao hai không gian con',
        r'\dim(U+W)=\dim U+\dim W-\dim(U\cap W)',
        'Số chiều của tổng hai không gian con bằng tổng hai số chiều trừ số chiều phần chung.',
        symbols=[
            (r'U+W', 'tập các tổng u + w với u thuộc U, w thuộc W'),
            (r'U\cap W', 'giao của hai không gian con'),
        ],
        conditions=[r'$U,W$ là không gian con hữu hạn chiều', r'Tổng trực tiếp khi $U\cap W=\{0\}$'],
        examples=[(
            r'Trong $\mathbb{R}^3$, $U$ và $W$ là hai mặt phẳng phân biệt qua gốc toạ độ. Tính $\dim(U\cap W)$.',
            [
                r'$\dim U=\dim W=2$. Vì $U\ne W$ nên $U+W=\mathbb{R}^3$, $\dim(U+W)=3$.',
                r'$\dim(U\cap W)=2+2-3=1$: giao tuyến là một đường thẳng.',
            ],
            r'1',
        )],
        tags=['tổng', 'giao', 'số chiều', 'không gian con'],
    ),
]
# ------------------------------------- Đại số 5 · Ánh xạ tuyến tính & trị riêng
SEED_FORMULAS += [
    F(
        'ds-dinh-nghia-anh-xa-tuyen-tinh', 'd5-anh-xa-tuyen-tinh', 'd5-khai-niem',
        'Định nghĩa ánh xạ tuyến tính',
        r'f(\alpha u+\beta v)=\alpha f(u)+\beta f(v),\qquad \forall u,v\in V,\ \forall\alpha,\beta\in\mathbb{R}',
        'Ánh xạ giữa hai không gian vectơ bảo toàn phép cộng và phép nhân với số.',
        symbols=[(r'f:V\to W', 'ánh xạ giữa hai không gian vectơ')],
        conditions=[r'Hệ quả: $f(0)=0$. Nếu $f(0)\ne0$ thì $f$ không tuyến tính'],
        examples=[(
            r'Chứng minh $f(x,y)=(x+y,\ 2x)$ là ánh xạ tuyến tính.',
            [
                r'Lấy $u=(x_1,y_1)$, $v=(x_2,y_2)$. Khi đó $\alpha u+\beta v=(\alpha x_1+\beta x_2,\ \alpha y_1+\beta y_2)$.',
                r'$f(\alpha u+\beta v)=(\alpha(x_1+y_1)+\beta(x_2+y_2),\ 2\alpha x_1+2\beta x_2)$.',
                r'Biểu thức này đúng bằng $\alpha f(u)+\beta f(v)$.',
            ],
            r'f là ánh xạ tuyến tính',
        )],
        tags=['ánh xạ tuyến tính', 'định nghĩa'],
    ),
    F(
        'ds-nhan-anh-dinh-ly-chieu', 'd5-anh-xa-tuyen-tinh', 'd5-khai-niem',
        'Hạt nhân, ảnh & định lý về số chiều',
        r'\ker f=\{v\in V\mid f(v)=0\},\qquad \dim\ker f+\dim\operatorname{Im}f=\dim V',
        'Số chiều của tập các vectơ bị biến thành 0 cộng với số chiều của tập giá trị bằng số chiều của không gian nguồn.',
        symbols=[
            (r'\ker f', 'hạt nhân của f'),
            (r'\operatorname{Im}f', 'ảnh của f, có số chiều bằng hạng của f'),
        ],
        conditions=[r'$V$ hữu hạn chiều', r'$f$ đơn ánh $\iff\ker f=\{0\}$'],
        examples=[(
            r'Cho $f:\mathbb{R}^3\to\mathbb{R}^2$, $f(x,y,z)=(x+y,\ y+z)$. Tìm $\ker f$ và $\dim\operatorname{Im}f$.',
            [
                r'$\ker f$: $x+y=0$, $y+z=0$ nên $x=-y$, $z=-y$.',
                r'$\ker f=\operatorname{span}\{(1,-1,1)\}$, số chiều bằng 1.',
                r'$\dim\operatorname{Im}f=3-1=2$, nên $f$ là toàn ánh.',
            ],
            r'\ker f=\operatorname{span}\{(1,-1,1)\},\quad \dim\operatorname{Im}f=2',
        )],
        tags=['hạt nhân', 'ker', 'ảnh', 'Im', 'số chiều'],
    ),
    F(
        'ds-ma-tran-anh-xa', 'd5-anh-xa-tuyen-tinh', 'd5-ma-tran',
        'Ma trận của ánh xạ tuyến tính',
        r"A=\bigl(\,[f(e_1)]_{\mathcal B'}\ \ [f(e_2)]_{\mathcal B'}\ \cdots\ [f(e_n)]_{\mathcal B'}\,\bigr),\qquad [f(v)]_{\mathcal B'}=A\,[v]_{\mathcal B}",
        'Các cột là toạ độ của ảnh các vectơ cơ sở nguồn. Nhờ đó tính ảnh của một vectơ chỉ còn là phép nhân ma trận.',
        symbols=[
            (r'\mathcal B=\{e_1,\dots,e_n\}', 'cơ sở của không gian nguồn'),
            (r"\mathcal B'", 'cơ sở của không gian đích'),
        ],
        conditions=['Ma trận phụ thuộc vào cơ sở đã chọn ở cả hai không gian'],
        examples=[(
            r'Tìm ma trận của $f(x,y)=(2x+y,\ x-y)$ theo cơ sở chính tắc.',
            [
                r'$f(1,0)=(2,1)$ là cột 1; $f(0,1)=(1,-1)$ là cột 2.',
                r'$A=\begin{pmatrix}2&1\\1&-1\end{pmatrix}$.',
            ],
            r'\begin{pmatrix}2&1\\1&-1\end{pmatrix}',
        )],
        tags=['ánh xạ tuyến tính', 'ma trận của ánh xạ', 'cơ sở'],
    ),
    F(
        'ds-ma-tran-dong-dang', 'd5-anh-xa-tuyen-tinh', 'd5-ma-tran',
        'Ma trận đồng dạng khi đổi cơ sở',
        r"A'=P^{-1}AP",
        'Quan hệ giữa hai ma trận của cùng một phép biến đổi tuyến tính trong hai cơ sở khác nhau. Hai ma trận này có cùng định thức, vết, hạng và trị riêng.',
        symbols=[
            (r"A,\ A'", 'ma trận của phép biến đổi trong cơ sở cũ và cơ sở mới'),
            (r'P', 'ma trận chuyển từ cơ sở cũ sang cơ sở mới'),
        ],
        conditions=[r'$P$ khả nghịch'],
        examples=[(
            r"Cho $A=\begin{pmatrix}2&1\\1&2\end{pmatrix}$ và cơ sở mới $\{(1,1),(1,-1)\}$. Tìm $A'$.",
            [
                r'$P=\begin{pmatrix}1&1\\1&-1\end{pmatrix}$, $AP=\begin{pmatrix}3&1\\3&-1\end{pmatrix}$.',
                r"$A'=\dfrac12\begin{pmatrix}1&1\\1&-1\end{pmatrix}\begin{pmatrix}3&1\\3&-1\end{pmatrix}=\begin{pmatrix}3&0\\0&1\end{pmatrix}$.",
            ],
            r'\begin{pmatrix}3&0\\0&1\end{pmatrix}',
        )],
        tags=['đồng dạng', 'đổi cơ sở', 'ma trận'],
    ),
    F(
        'ds-tri-rieng-vecto-rieng', 'd5-anh-xa-tuyen-tinh', 'd5-tri-rieng',
        'Trị riêng & vectơ riêng',
        r'Av=\lambda v\ (v\ne0)\iff \det(A-\lambda E)=0,\quad (A-\lambda E)v=0',
        'Tìm các số λ và vectơ khác 0 mà ma trận chỉ làm co giãn chứ không đổi phương: giải phương trình đặc trưng rồi giải hệ thuần nhất ứng với từng nghiệm.',
        symbols=[
            (r'\lambda', 'trị riêng (giá trị riêng)'),
            (r'v', 'vectơ riêng ứng với λ, luôn khác 0'),
            (r'\det(A-\lambda E)', 'đa thức đặc trưng'),
        ],
        conditions=['A là ma trận vuông'],
        examples=[(
            r'Tìm trị riêng và vectơ riêng của $A=\begin{pmatrix}4&1\\2&3\end{pmatrix}$.',
            [
                r'$\begin{vmatrix}4-\lambda&1\\2&3-\lambda\end{vmatrix}=\lambda^2-7\lambda+10=0\Rightarrow\lambda_1=5,\ \lambda_2=2$.',
                r'$\lambda=5$: $-x+y=0$, vectơ riêng $c(1,1)$, $c\ne0$.',
                r'$\lambda=2$: $2x+y=0$, vectơ riêng $c(1,-2)$, $c\ne0$.',
            ],
            r'\lambda_1=5,\ v_1=(1,1);\qquad \lambda_2=2,\ v_2=(1,-2)',
        )],
        tags=['trị riêng', 'vectơ riêng', 'đa thức đặc trưng'],
    ),
    F(
        'ds-vet-dinh-thuc-tri-rieng', 'd5-anh-xa-tuyen-tinh', 'd5-tri-rieng',
        'Vết, định thức và trị riêng',
        r'\sum_{i=1}^{n}\lambda_i=\operatorname{tr}A,\qquad \prod_{i=1}^{n}\lambda_i=\det A',
        'Tổng các trị riêng bằng tổng đường chéo chính, tích các trị riêng bằng định thức. Dùng để kiểm tra nhanh kết quả.',
        symbols=[(r'\operatorname{tr}A', 'vết của A, tổng các phần tử trên đường chéo chính')],
        conditions=['Tính cả trị riêng phức và tính theo số bội'],
        examples=[(
            r'Tìm nhanh trị riêng của $A=\begin{pmatrix}1&2\\2&4\end{pmatrix}$.',
            [
                r'$\operatorname{tr}A=5$ và $\det A=4-4=0$.',
                r'Hai số có tổng 5 và tích 0 là $0$ và $5$.',
            ],
            r'\lambda_1=0,\ \lambda_2=5',
        )],
        tags=['vết', 'trace', 'trị riêng', 'định thức'],
    ),
    F(
        'ds-cheo-hoa', 'd5-anh-xa-tuyen-tinh', 'd5-cheo-hoa',
        'Chéo hoá ma trận & tính luỹ thừa',
        r'A=PDP^{-1}\ \Rightarrow\ A^n=PD^nP^{-1},\qquad D=\operatorname{diag}(\lambda_1,\dots,\lambda_n)',
        'Viết ma trận qua ma trận đường chéo chứa trị riêng và ma trận có các cột là vectơ riêng; nhờ đó tính được luỹ thừa bậc cao.',
        symbols=[
            (r'D', 'ma trận đường chéo gồm các trị riêng'),
            (r'P', 'ma trận có các cột là vectơ riêng, xếp cùng thứ tự với D'),
        ],
        conditions=[
            r'$A$ cấp $n$ chéo hoá được $\iff$ $A$ có $n$ vectơ riêng độc lập tuyến tính',
            r'Điều kiện đủ: $A$ có $n$ trị riêng thực phân biệt',
        ],
        examples=[(
            r'Tính $A^n$ với $A=\begin{pmatrix}4&1\\2&3\end{pmatrix}$.',
            [
                r'Trị riêng $5$ và $2$, vectơ riêng $(1,1)$ và $(1,-2)$.',
                r'$P=\begin{pmatrix}1&1\\1&-2\end{pmatrix}$, $P^{-1}=\dfrac13\begin{pmatrix}2&1\\1&-1\end{pmatrix}$, $D^n=\begin{pmatrix}5^n&0\\0&2^n\end{pmatrix}$.',
                r'Nhân lại $PD^nP^{-1}$. Thử $n=1$ cho đúng $A$.',
            ],
            r'A^n=\frac13\begin{pmatrix}2\cdot5^n+2^n&5^n-2^n\\2\cdot5^n-2^{n+1}&5^n+2^{n+1}\end{pmatrix}',
        )],
        tags=['chéo hoá', 'luỹ thừa ma trận', 'trị riêng'],
    ),
    F(
        'ds-cayley-hamilton', 'd5-anh-xa-tuyen-tinh', 'd5-cheo-hoa',
        'Định lý Cayley–Hamilton',
        r'p(\lambda)=\det(A-\lambda E)\ \Rightarrow\ p(A)=0;\qquad n=2:\ A^2-(\operatorname{tr}A)A+(\det A)E=0',
        'Mọi ma trận vuông đều là nghiệm của đa thức đặc trưng của chính nó; dùng để hạ bậc luỹ thừa hoặc tìm nghịch đảo.',
        symbols=[(r'p(\lambda)', 'đa thức đặc trưng của A'), (r'E', 'ma trận đơn vị')],
        conditions=['A là ma trận vuông'],
        examples=[(
            r'Dùng định lý tính $A^2$ với $A=\begin{pmatrix}4&1\\2&3\end{pmatrix}$.',
            [
                r'$\operatorname{tr}A=7$, $\det A=10$ nên $A^2=7A-10E$.',
                r'$A^2=\begin{pmatrix}28-10&7\\14&21-10\end{pmatrix}=\begin{pmatrix}18&7\\14&11\end{pmatrix}$.',
            ],
            r'\begin{pmatrix}18&7\\14&11\end{pmatrix}',
        )],
        tags=['Cayley-Hamilton', 'đa thức đặc trưng'],
    ),
]
# ------------------------------------- Đại số 6 · Không gian Euclid & dạng toàn phương
SEED_FORMULAS += [
    F(
        'ds-tich-vo-huong-cauchy-schwarz', 'd6-euclid-toan-phuong', 'd6-tich-vo-huong',
        'Độ dài, góc & bất đẳng thức Cauchy–Schwarz',
        r'\|u\|=\sqrt{\langle u,u\rangle},\qquad |\langle u,v\rangle|\le\|u\|\,\|v\|,\qquad \cos\theta=\frac{\langle u,v\rangle}{\|u\|\,\|v\|}',
        'Trong không gian Euclid, trị tuyệt đối của tích vô hướng không vượt quá tích hai độ dài; nhờ đó định nghĩa được góc giữa hai vectơ.',
        symbols=[
            (r'\langle u,v\rangle', 'tích vô hướng của u và v'),
            (r'\|u\|', 'độ dài (chuẩn) của u'),
            (r'\theta', 'góc giữa u và v'),
        ],
        conditions=[r'Công thức góc cần $u,v\ne0$', r'$u\perp v\iff\langle u,v\rangle=0$'],
        examples=[(
            r'Tính côsin của góc giữa $u=(1,2,2)$ và $v=(2,0,1)$.',
            [
                r'$\langle u,v\rangle=2+0+2=4$.',
                r'$\|u\|=\sqrt{1+4+4}=3$, $\|v\|=\sqrt{4+0+1}=\sqrt5$.',
                r'$\cos\theta=\dfrac{4}{3\sqrt5}$.',
            ],
            r'\frac{4}{3\sqrt5}',
        )],
        tags=['tích vô hướng', 'Cauchy-Schwarz', 'độ dài', 'góc'],
    ),
    F(
        'ds-gram-schmidt', 'd6-euclid-toan-phuong', 'd6-truc-giao',
        'Trực giao hoá Gram–Schmidt',
        r'u_1=v_1,\qquad u_k=v_k-\sum_{j=1}^{k-1}\frac{\langle v_k,u_j\rangle}{\langle u_j,u_j\rangle}\,u_j',
        'Biến một hệ độc lập tuyến tính thành hệ trực giao sinh ra cùng không gian, bằng cách trừ đi hình chiếu lên các vectơ đã dựng.',
        symbols=[
            (r'v_k', 'các vectơ ban đầu'),
            (r'u_k', 'các vectơ trực giao thu được'),
        ],
        conditions=[r'Hệ $\{v_k\}$ độc lập tuyến tính', r'Muốn có hệ trực chuẩn thì chia: $e_k=u_k/\|u_k\|$'],
        examples=[(
            r'Trực giao hoá $v_1=(1,1,0)$, $v_2=(1,0,1)$.',
            [
                r'$u_1=(1,1,0)$, $\langle v_2,u_1\rangle=1$, $\langle u_1,u_1\rangle=2$.',
                r'$u_2=(1,0,1)-\dfrac12(1,1,0)=\left(\dfrac12,-\dfrac12,1\right)$.',
                r'Kiểm tra: $\langle u_1,u_2\rangle=\dfrac12-\dfrac12+0=0$.',
            ],
            r'u_1=(1,1,0),\quad u_2=\left(\tfrac12,-\tfrac12,1\right)',
        )],
        tags=['Gram-Schmidt', 'trực giao', 'trực chuẩn'],
    ),
    F(
        'ds-hinh-chieu-truc-giao', 'd6-euclid-toan-phuong', 'd6-truc-giao',
        'Hình chiếu trực giao',
        r'\operatorname{pr}_{W}v=\sum_{i=1}^{k}\frac{\langle v,u_i\rangle}{\langle u_i,u_i\rangle}\,u_i,\qquad v-\operatorname{pr}_Wv\perp W',
        'Vectơ gần v nhất trong một không gian con: cộng các thành phần của v theo từng vectơ của một cơ sở trực giao.',
        symbols=[
            (r'\{u_1,\dots,u_k\}', 'cơ sở trực giao của W'),
            (r'\operatorname{pr}_Wv', 'hình chiếu của v lên W'),
        ],
        conditions=['Cơ sở của W phải trực giao; nếu chưa thì dùng Gram–Schmidt trước'],
        examples=[(
            r'Tìm hình chiếu của $v=(2,3)$ lên đường thẳng sinh bởi $u=(1,1)$.',
            [
                r'$\langle v,u\rangle=5$, $\langle u,u\rangle=2$.',
                r'$\operatorname{pr}v=\dfrac52(1,1)=\left(\dfrac52,\dfrac52\right)$.',
            ],
            r'\left(\tfrac52,\tfrac52\right)',
        )],
        tags=['hình chiếu', 'trực giao', 'khoảng cách'],
    ),
    F(
        'ds-cheo-hoa-truc-giao', 'd6-euclid-toan-phuong', 'd6-truc-giao',
        'Chéo hoá trực giao ma trận đối xứng',
        r'A=A^T\ \Rightarrow\ A=QDQ^T,\qquad Q^TQ=E,\quad Q^{-1}=Q^T',
        'Ma trận đối xứng thực luôn có trị riêng thực và chéo hoá được nhờ một cơ sở trực chuẩn gồm các vectơ riêng.',
        symbols=[
            (r'Q', 'ma trận trực giao, các cột là vectơ riêng trực chuẩn'),
            (r'D', 'ma trận đường chéo gồm các trị riêng'),
        ],
        conditions=['A đối xứng thực', 'Trị riêng bội cần trực giao hoá các vectơ riêng tương ứng'],
        examples=[(
            r'Chéo hoá trực giao $A=\begin{pmatrix}2&1\\1&2\end{pmatrix}$.',
            [
                r'$(2-\lambda)^2-1=0\Rightarrow\lambda_1=3,\ \lambda_2=1$.',
                r'Vectơ riêng $(1,1)$ và $(1,-1)$, chuẩn hoá bằng cách chia cho $\sqrt2$.',
                r'$Q=\dfrac{1}{\sqrt2}\begin{pmatrix}1&1\\1&-1\end{pmatrix}$, $D=\begin{pmatrix}3&0\\0&1\end{pmatrix}$.',
            ],
            r'A=Q\begin{pmatrix}3&0\\0&1\end{pmatrix}Q^T,\quad Q=\frac{1}{\sqrt2}\begin{pmatrix}1&1\\1&-1\end{pmatrix}',
        )],
        tags=['chéo hoá trực giao', 'ma trận đối xứng', 'ma trận trực giao'],
    ),
    F(
        'ds-ma-tran-dang-toan-phuong', 'd6-euclid-toan-phuong', 'd6-toan-phuong',
        'Ma trận của dạng toàn phương',
        r'q(x)=x^TAx=\sum_{i=1}^{n}a_{ii}x_i^2+2\sum_{i<j}a_{ij}x_ix_j,\qquad A=A^T',
        'Viết đa thức thuần nhất bậc hai qua một ma trận đối xứng: hệ số của bình phương nằm trên đường chéo, hệ số của tích chéo chia đôi.',
        symbols=[
            (r'x', 'cột các biến'),
            (r'a_{ij}', r'với $i\ne j$: một nửa hệ số của $x_ix_j$'),
        ],
        conditions=['A phải là ma trận đối xứng để biểu diễn là duy nhất'],
        examples=[(
            r'Tìm ma trận của $q=x^2+4xy+3y^2$.',
            [
                r'Đường chéo: $a_{11}=1$, $a_{22}=3$.',
                r'Hệ số của $xy$ là 4 nên $a_{12}=a_{21}=2$.',
            ],
            r'\begin{pmatrix}1&2\\2&3\end{pmatrix}',
        )],
        tags=['dạng toàn phương', 'ma trận đối xứng'],
    ),
    F(
        'ds-dua-ve-chinh-tac-lagrange', 'd6-euclid-toan-phuong', 'd6-toan-phuong',
        'Đưa dạng toàn phương về chính tắc (Lagrange)',
        r'q=ax^2+2bxy+cy^2=a\left(x+\frac{b}{a}y\right)^2+\left(c-\frac{b^2}{a}\right)y^2',
        'Gom các số hạng chứa một biến thành bình phương đủ, lần lượt cho tới khi chỉ còn tổng các bình phương.',
        symbols=[(r'a,\ 2b,\ c', r'hệ số của $x^2$, $xy$, $y^2$')],
        conditions=[
            r'$a\ne0$; nếu không có bình phương nào thì đổi biến $x=u+v$, $y=u-v$ trước',
            'Số bình phương mang dấu dương và âm không phụ thuộc cách đưa về chính tắc (luật quán tính)',
        ],
        examples=[(
            r'Đưa $q=x^2+4xy+3y^2$ về dạng chính tắc.',
            [
                r'$x^2+4xy=(x+2y)^2-4y^2$.',
                r'$q=(x+2y)^2-4y^2+3y^2=(x+2y)^2-y^2$.',
                r'Đặt $u=x+2y$, $w=y$: $q=u^2-w^2$.',
            ],
            r'q=u^2-w^2',
        )],
        tags=['dạng chính tắc', 'Lagrange', 'dạng toàn phương', 'luật quán tính'],
    ),
    F(
        'ds-tieu-chuan-sylvester', 'd6-euclid-toan-phuong', 'd6-toan-phuong',
        'Tiêu chuẩn Sylvester',
        r'q\ \text{xác định dương}\iff D_1>0,\ D_2>0,\dots,D_n>0;\qquad q\ \text{xác định âm}\iff(-1)^kD_k>0,\ \forall k',
        'Xét dấu của một dạng toàn phương bằng dấu của các định thức con chính góc trái trên.',
        symbols=[(r'D_k', 'định thức con chính cấp k ở góc trên bên trái của A')],
        conditions=['A đối xứng', 'Tương đương: xác định dương khi mọi trị riêng đều dương'],
        examples=[(
            r'Xét dấu $q=2x^2+2xy+3y^2$.',
            [
                r'$A=\begin{pmatrix}2&1\\1&3\end{pmatrix}$.',
                r'$D_1=2>0$, $D_2=6-1=5>0$.',
                r'Vậy $q$ xác định dương.',
            ],
            r'q xác định dương',
        )],
        tags=['Sylvester', 'xác định dương', 'xác định âm', 'dạng toàn phương'],
    ),
]
# ============================================================ XÁC SUẤT THỐNG KÊ
# ------------------------------------- Xác suất 1 · Biến cố & xác suất
SEED_FORMULAS += [
    F(
        'xs-dem-to-hop', 'x1-bien-co', 'x1-dem',
        'Hoán vị, chỉnh hợp, tổ hợp',
        r'P_n=n!,\qquad A_n^k=\frac{n!}{(n-k)!},\qquad C_n^k=\frac{n!}{k!\,(n-k)!}',
        'Ba công thức đếm: xếp thứ tự toàn bộ n phần tử, chọn k phần tử có thứ tự, và chọn k phần tử không kể thứ tự.',
        symbols=[(r'n', 'số phần tử'), (r'k', 'số phần tử được chọn')],
        conditions=[r'$0\le k\le n$', 'Các phần tử khác nhau và không lặp lại'],
        examples=[(
            r'Có bao nhiêu cách chọn 3 sinh viên từ 10 sinh viên vào một nhóm?',
            [
                r'Không kể thứ tự nên dùng tổ hợp $C_{10}^3$.',
                r'$C_{10}^3=\dfrac{10\cdot9\cdot8}{3\cdot2\cdot1}=120$.',
            ],
            r'120',
        )],
        tags=['tổ hợp', 'chỉnh hợp', 'hoán vị', 'đếm'],
    ),
    F(
        'xs-xac-suat-co-dien', 'x1-bien-co', 'x1-co-dien',
        'Định nghĩa cổ điển của xác suất',
        r'P(A)=\frac{|A|}{|\Omega|},\qquad 0\le P(A)\le1,\qquad P(\overline A)=1-P(A)',
        'Xác suất bằng số kết quả thuận lợi chia cho tổng số kết quả đồng khả năng.',
        symbols=[
            (r'\Omega', 'không gian mẫu'),
            (r'\overline A', 'biến cố đối của A'),
        ],
        conditions=['Không gian mẫu hữu hạn và các kết quả đồng khả năng'],
        examples=[(
            r'Gieo hai con xúc xắc cân đối. Tính xác suất tổng số chấm bằng 7.',
            [
                r'$|\Omega|=6\cdot6=36$.',
                r'Các kết quả thuận lợi: $(1,6),(2,5),(3,4),(4,3),(5,2),(6,1)$, có 6 kết quả.',
                r'$P=\dfrac{6}{36}=\dfrac16$.',
            ],
            r'\frac16',
        )],
        tags=['xác suất cổ điển', 'không gian mẫu', 'biến cố đối'],
    ),
    F(
        'xs-cong-thuc-cong', 'x1-bien-co', 'x1-co-dien',
        'Công thức cộng xác suất',
        r'P(A\cup B)=P(A)+P(B)-P(AB)',
        'Xác suất để ít nhất một trong hai biến cố xảy ra.',
        symbols=[
            (r'A\cup B', 'ít nhất một trong hai biến cố xảy ra'),
            (r'AB', 'cả hai biến cố cùng xảy ra'),
        ],
        conditions=[r'Nếu $A,B$ xung khắc thì $P(AB)=0$ và $P(A\cup B)=P(A)+P(B)$'],
        examples=[(
            r'Rút một lá từ bộ bài 52 lá. Tính xác suất được lá rô hoặc lá át.',
            [
                r'$P(\text{rô})=\dfrac{13}{52}$, $P(\text{át})=\dfrac{4}{52}$, $P(\text{át rô})=\dfrac{1}{52}$.',
                r'$P=\dfrac{13+4-1}{52}=\dfrac{16}{52}=\dfrac{4}{13}$.',
            ],
            r'\frac{4}{13}',
        )],
        tags=['công thức cộng', 'xung khắc', 'biến cố'],
    ),
    F(
        'xs-dieu-kien-va-nhan', 'x1-bien-co', 'x1-dieu-kien',
        'Xác suất có điều kiện & công thức nhân',
        r'P(A\mid B)=\frac{P(AB)}{P(B)},\qquad P(AB)=P(B)\,P(A\mid B)',
        'Xác suất của A khi biết B đã xảy ra; từ đó suy ra xác suất để hai biến cố cùng xảy ra.',
        symbols=[(r'P(A\mid B)', 'xác suất của A với điều kiện B')],
        conditions=[r'$P(B)>0$'],
        examples=[(
            r'Hộp có 5 bi đỏ và 3 bi xanh. Lấy lần lượt 2 bi không hoàn lại. Tính xác suất cả hai đều đỏ.',
            [
                r'$P(A_1)=\dfrac58$.',
                r'Sau khi lấy 1 bi đỏ còn 4 đỏ trong 7 bi: $P(A_2\mid A_1)=\dfrac47$.',
                r'$P(A_1A_2)=\dfrac58\cdot\dfrac47=\dfrac{5}{14}$.',
            ],
            r'\frac{5}{14}',
        )],
        tags=['xác suất có điều kiện', 'công thức nhân'],
    ),
    F(
        'xs-bien-co-doc-lap', 'x1-bien-co', 'x1-dieu-kien',
        'Biến cố độc lập',
        r'A,B\ \text{độc lập}\iff P(AB)=P(A)\,P(B);\qquad P\Bigl(\bigcup_{i=1}^{n}A_i\Bigr)=1-\prod_{i=1}^{n}P(\overline{A_i})',
        'Hai biến cố mà việc biến cố này xảy ra không ảnh hưởng tới xác suất của biến cố kia; kèm công thức tính xác suất có ít nhất một biến cố xảy ra.',
        symbols=[(r'A_1,\dots,A_n', 'các biến cố độc lập toàn phần')],
        conditions=['Độc lập khác với xung khắc', 'Công thức thứ hai cần độc lập toàn phần'],
        examples=[(
            r'Hai xạ thủ bắn độc lập, xác suất trúng là $0{,}8$ và $0{,}7$. Tính xác suất có ít nhất một người trúng.',
            [
                r'Xác suất cả hai trượt: $0{,}2\cdot0{,}3=0{,}06$.',
                r'$P=1-0{,}06=0{,}94$.',
            ],
            r'0{,}94',
        )],
        tags=['độc lập', 'ít nhất một', 'biến cố'],
    ),
    F(
        'xs-xac-suat-day-du', 'x1-bien-co', 'x1-bayes',
        'Công thức xác suất đầy đủ',
        r'P(A)=\sum_{i=1}^{n}P(H_i)\,P(A\mid H_i)',
        'Tính xác suất của một biến cố bằng cách chia thành các trường hợp loại trừ nhau và phủ kín mọi khả năng.',
        symbols=[(r'H_1,\dots,H_n', 'hệ biến cố đầy đủ')],
        conditions=[r'Các $H_i$ xung khắc từng đôi, $\sum P(H_i)=1$ và $P(H_i)>0$'],
        examples=[(
            r'Máy 1 làm 60% sản phẩm với tỉ lệ lỗi 2%, máy 2 làm 40% với tỉ lệ lỗi 5%. Lấy ngẫu nhiên một sản phẩm, tính xác suất nó bị lỗi.',
            [
                r'$P(H_1)=0{,}6$, $P(H_2)=0{,}4$.',
                r'$P(A)=0{,}6\cdot0{,}02+0{,}4\cdot0{,}05=0{,}012+0{,}02=0{,}032$.',
            ],
            r'0{,}032',
        )],
        tags=['xác suất đầy đủ', 'xác suất toàn phần', 'hệ đầy đủ'],
    ),
    F(
        'xs-bayes', 'x1-bien-co', 'x1-bayes',
        'Công thức Bayes',
        r'P(H_k\mid A)=\frac{P(H_k)\,P(A\mid H_k)}{\sum_{i=1}^{n}P(H_i)\,P(A\mid H_i)}',
        'Biết kết quả đã xảy ra, tính lại xác suất của từng nguyên nhân.',
        symbols=[
            (r'P(H_k)', 'xác suất tiên nghiệm của nguyên nhân'),
            (r'P(H_k\mid A)', 'xác suất hậu nghiệm sau khi biết A'),
        ],
        conditions=[r'$H_1,\dots,H_n$ là hệ đầy đủ và $P(A)>0$'],
        examples=[(
            r'Máy 1 làm 60% sản phẩm (lỗi 2%), máy 2 làm 40% (lỗi 5%). Một sản phẩm bị lỗi, tính xác suất nó do máy 2 làm.',
            [
                r'$P(A)=0{,}6\cdot0{,}02+0{,}4\cdot0{,}05=0{,}032$.',
                r'$P(H_2\mid A)=\dfrac{0{,}4\cdot0{,}05}{0{,}032}=\dfrac{0{,}02}{0{,}032}=0{,}625$.',
            ],
            r'0{,}625',
        )],
        tags=['Bayes', 'hậu nghiệm', 'xác suất có điều kiện'],
    ),
    F(
        'xs-cong-thuc-bernoulli', 'x1-bien-co', 'x1-bayes',
        'Công thức Bernoulli',
        r'P_n(k)=C_n^k\,p^k(1-p)^{n-k}',
        'Xác suất để biến cố xảy ra đúng k lần trong n phép thử độc lập, mỗi lần có cùng xác suất p.',
        symbols=[(r'p', 'xác suất biến cố xảy ra trong một phép thử'), (r'k', 'số lần xảy ra')],
        conditions=['Các phép thử độc lập', r'$p$ không đổi qua các phép thử'],
        examples=[(
            r'Gieo đồng xu cân đối 5 lần. Tính xác suất được đúng 3 mặt ngửa.',
            [
                r'$n=5$, $k=3$, $p=\dfrac12$.',
                r'$P_5(3)=C_5^3\left(\dfrac12\right)^3\left(\dfrac12\right)^2=\dfrac{10}{32}=0{,}3125$.',
            ],
            r'0{,}3125',
        )],
        tags=['Bernoulli', 'phép thử độc lập'],
    ),
]
# ------------------------------------- Xác suất 2 · Biến ngẫu nhiên
SEED_FORMULAS += [
    F(
        'xs-bang-phan-phoi', 'x2-bien-ngau-nhien', 'x2-phan-phoi',
        'Bảng phân phối xác suất (biến rời rạc)',
        r'p_i=P(X=x_i)\ge0,\qquad \sum_i p_i=1',
        'Liệt kê các giá trị của biến ngẫu nhiên rời rạc cùng xác suất tương ứng; tổng các xác suất luôn bằng 1.',
        symbols=[(r'x_i', 'các giá trị có thể nhận'), (r'p_i', 'xác suất nhận giá trị đó')],
        conditions=['X nhận hữu hạn hoặc đếm được giá trị'],
        examples=[(
            r'$X$ nhận các giá trị $0,1,2$ với xác suất $0{,}2;\ 0{,}5;\ a$. Tìm $a$ và $P(X\ge1)$.',
            [
                r'$0{,}2+0{,}5+a=1\Rightarrow a=0{,}3$.',
                r'$P(X\ge1)=0{,}5+0{,}3=0{,}8$.',
            ],
            r'a=0{,}3,\quad P(X\ge1)=0{,}8',
        )],
        tags=['bảng phân phối', 'biến rời rạc'],
    ),
    F(
        'xs-ham-phan-phoi', 'x2-bien-ngau-nhien', 'x2-phan-phoi',
        'Hàm phân phối xác suất',
        r'F(x)=P(X\le x),\qquad P(a<X\le b)=F(b)-F(a),\qquad F(-\infty)=0,\ F(+\infty)=1',
        'Hàm cho biết xác suất tích luỹ tới một giá trị; hàm này không giảm và nhận giá trị từ 0 đến 1.',
        symbols=[(r'F(x)', 'hàm phân phối (tích luỹ) của X')],
        conditions=[r'Một số giáo trình định nghĩa $F(x)=P(X<x)$; với biến liên tục hai cách cho cùng kết quả'],
        examples=[(
            r'Cho $F(x)=x^2$ với $0\le x\le1$ ($F=0$ khi $x<0$, $F=1$ khi $x>1$). Tính $P(0{,}5<X\le1)$.',
            [
                r'$P(0{,}5<X\le1)=F(1)-F(0{,}5)$.',
                r'$=1-0{,}25=0{,}75$.',
            ],
            r'0{,}75',
        )],
        tags=['hàm phân phối', 'tích luỹ'],
    ),
    F(
        'xs-ham-mat-do', 'x2-bien-ngau-nhien', 'x2-phan-phoi',
        'Hàm mật độ xác suất (biến liên tục)',
        r"f(x)\ge0,\quad \int_{-\infty}^{+\infty}f(x)\,dx=1,\quad P(a\le X\le b)=\int_a^bf(x)\,dx,\quad f(x)=F'(x)",
        'Với biến ngẫu nhiên liên tục, xác suất rơi vào một khoảng bằng diện tích dưới đồ thị trên khoảng đó.',
        symbols=[(r'f(x)', 'hàm mật độ của X'), (r'F(x)', 'hàm phân phối của X')],
        conditions=[r'Với biến liên tục, $P(X=a)=0$ nên dấu $<$ hay $\le$ không ảnh hưởng'],
        examples=[(
            r'Cho $f(x)=kx^2$ với $0\le x\le3$, bằng 0 ở ngoài. Tìm $k$ và $P(X\le1)$.',
            [
                r'$\int_0^3kx^2\,dx=9k=1\Rightarrow k=\dfrac19$.',
                r'$P(X\le1)=\int_0^1\dfrac{x^2}{9}\,dx=\dfrac{1}{27}$.',
            ],
            r'k=\frac19,\quad P(X\le1)=\frac{1}{27}',
        )],
        tags=['hàm mật độ', 'biến liên tục'],
    ),
    F(
        'xs-ky-vong', 'x2-bien-ngau-nhien', 'x2-dac-trung',
        'Kỳ vọng',
        r'E(X)=\sum_i x_ip_i\quad\text{(rời rạc)},\qquad E(X)=\int_{-\infty}^{+\infty}xf(x)\,dx\quad\text{(liên tục)}',
        'Giá trị trung bình theo xác suất của biến ngẫu nhiên.',
        symbols=[(r'E(X)', 'kỳ vọng của X, còn viết μ')],
        conditions=['Chuỗi hoặc tích phân phải hội tụ tuyệt đối'],
        examples=[(
            r'$X$ nhận $0,1,2$ với xác suất $0{,}2;\ 0{,}5;\ 0{,}3$. Tính $E(X)$.',
            [r'$E(X)=0\cdot0{,}2+1\cdot0{,}5+2\cdot0{,}3=1{,}1$.'],
            r'1{,}1',
        )],
        tags=['kỳ vọng', 'trung bình', 'đặc trưng'],
    ),
    F(
        'xs-phuong-sai', 'x2-bien-ngau-nhien', 'x2-dac-trung',
        'Phương sai & độ lệch chuẩn',
        r'V(X)=E\bigl[(X-EX)^2\bigr]=E(X^2)-(EX)^2,\qquad \sigma(X)=\sqrt{V(X)}',
        'Đo mức độ phân tán của biến ngẫu nhiên quanh giá trị trung bình.',
        symbols=[(r'V(X)', 'phương sai, còn viết D(X) hoặc Var(X)'), (r'\sigma(X)', 'độ lệch chuẩn')],
        conditions=[r'$V(X)\ge0$', r'$E(X^2)$ hữu hạn'],
        examples=[(
            r'$X$ nhận $0,1,2$ với xác suất $0{,}2;\ 0{,}5;\ 0{,}3$. Tính $V(X)$ và $\sigma(X)$.',
            [
                r'$E(X)=1{,}1$; $E(X^2)=0+0{,}5+4\cdot0{,}3=1{,}7$.',
                r'$V(X)=1{,}7-1{,}1^2=0{,}49$.',
                r'$\sigma(X)=\sqrt{0{,}49}=0{,}7$.',
            ],
            r'V(X)=0{,}49,\quad \sigma(X)=0{,}7',
        )],
        tags=['phương sai', 'độ lệch chuẩn', 'đặc trưng'],
    ),
    F(
        'xs-tinh-chat-ky-vong-phuong-sai', 'x2-bien-ngau-nhien', 'x2-dac-trung',
        'Tính chất của kỳ vọng và phương sai',
        r'E(aX+b)=aE(X)+b,\qquad V(aX+b)=a^2V(X),\qquad E(X+Y)=E(X)+E(Y)',
        'Quy tắc biến đổi các đặc trưng khi nhân biến ngẫu nhiên với hằng số, cộng hằng số hoặc cộng hai biến.',
        symbols=[(r'a,\ b', 'các hằng số')],
        conditions=[
            'Kỳ vọng của tổng luôn bằng tổng kỳ vọng, không cần độc lập',
            r'$V(X+Y)=V(X)+V(Y)$ khi $X,Y$ độc lập (hoặc không tương quan)',
        ],
        examples=[(
            r'Cho $E(X)=1{,}1$, $V(X)=0{,}49$ và $Y=2X+3$. Tính $E(Y)$, $V(Y)$.',
            [
                r'$E(Y)=2\cdot1{,}1+3=5{,}2$.',
                r'$V(Y)=2^2\cdot0{,}49=1{,}96$.',
            ],
            r'E(Y)=5{,}2,\quad V(Y)=1{,}96',
        )],
        tags=['kỳ vọng', 'phương sai', 'tính chất'],
    ),
    F(
        'xs-trung-vi-phan-vi', 'x2-bien-ngau-nhien', 'x2-dac-trung',
        'Trung vị, phân vị & mốt',
        r'F(x_p)=p,\qquad \operatorname{Med}X=x_{0{,}5},\qquad \operatorname{Mod}X=\arg\max_x f(x)',
        'Các đặc trưng vị trí: giá trị chia đôi xác suất, giá trị có xác suất tích luỹ p cho trước, và giá trị có khả năng cao nhất.',
        symbols=[
            (r'x_p', 'phân vị mức p'),
            (r'\operatorname{Mod}X', 'mốt; với biến rời rạc là giá trị có xác suất lớn nhất'),
        ],
        conditions=['Công thức F(x) = p dùng cho biến liên tục có F tăng ngặt'],
        examples=[(
            r'Cho $F(x)=1-e^{-x}$ với $x\ge0$. Tìm trung vị.',
            [
                r'Giải $1-e^{-m}=0{,}5\Rightarrow e^{-m}=0{,}5$.',
                r'$m=\ln2\approx0{,}693$.',
            ],
            r'\ln 2\approx0{,}693',
        )],
        tags=['trung vị', 'phân vị', 'mốt', 'median'],
    ),
]
# ------------------------------------- Xác suất 3 · Các phân phối thông dụng
SEED_FORMULAS += [
    F(
        'xs-phan-phoi-nhi-thuc', 'x3-phan-phoi', 'x3-roi-rac',
        'Phân phối nhị thức B(n, p)',
        r'X\sim B(n,p):\quad P(X=k)=C_n^kp^kq^{n-k},\quad E(X)=np,\quad V(X)=npq',
        'Phân phối của số lần thành công trong n phép thử Bernoulli độc lập, kèm kỳ vọng và phương sai.',
        symbols=[(r'n', 'số phép thử'), (r'p', 'xác suất thành công'), (r'q=1-p', 'xác suất thất bại')],
        conditions=[r'$k=0,1,\dots,n$', 'Phép thử độc lập với p không đổi'],
        examples=[(
            r'Tỉ lệ phế phẩm là 20%. Lấy 10 sản phẩm (có hoàn lại). Tính xác suất có đúng 2 phế phẩm và số phế phẩm trung bình.',
            [
                r'$X\sim B(10;\,0{,}2)$.',
                r'$P(X=2)=C_{10}^2\cdot0{,}2^2\cdot0{,}8^8\approx0{,}302$.',
                r'$E(X)=10\cdot0{,}2=2$.',
            ],
            r'P(X=2)\approx0{,}302,\quad E(X)=2',
        )],
        tags=['nhị thức', 'binomial', 'phân phối rời rạc'],
    ),
    F(
        'xs-phan-phoi-poisson', 'x3-phan-phoi', 'x3-roi-rac',
        'Phân phối Poisson P(λ)',
        r'X\sim P(\lambda):\quad P(X=k)=\frac{e^{-\lambda}\lambda^k}{k!},\quad E(X)=V(X)=\lambda',
        'Phân phối của số lần một sự kiện hiếm xảy ra trong một khoảng thời gian hoặc không gian, với kỳ vọng bằng phương sai.',
        symbols=[(r'\lambda', 'số lần xảy ra trung bình trong khoảng đang xét')],
        conditions=[r'$\lambda>0$, $k=0,1,2,\dots$', 'Các sự kiện xảy ra độc lập với tốc độ không đổi'],
        examples=[(
            r'Tổng đài nhận trung bình 3 cuộc gọi mỗi phút. Tính xác suất có đúng 2 cuộc gọi trong 1 phút.',
            [
                r'$\lambda=3$, $k=2$.',
                r'$P(X=2)=\dfrac{e^{-3}3^2}{2!}=4{,}5e^{-3}\approx0{,}224$.',
            ],
            r'0{,}224',
        )],
        tags=['Poisson', 'phân phối rời rạc'],
    ),
    F(
        'xs-phan-phoi-sieu-boi', 'x3-phan-phoi', 'x3-roi-rac',
        'Phân phối siêu bội H(N, M, n)',
        r'P(X=k)=\frac{C_M^k\,C_{N-M}^{n-k}}{C_N^n},\qquad E(X)=n\frac MN',
        'Phân phối của số phần tử có tính chất cần xét khi lấy mẫu không hoàn lại từ một tập hữu hạn.',
        symbols=[
            (r'N', 'số phần tử của tập'),
            (r'M', 'số phần tử có tính chất cần xét'),
            (r'n', 'cỡ mẫu lấy ra'),
        ],
        conditions=['Lấy không hoàn lại', r'$\max(0,n-N+M)\le k\le\min(n,M)$'],
        examples=[(
            r'Lô 10 sản phẩm có 4 phế phẩm. Lấy ngẫu nhiên 3 sản phẩm, tính xác suất có đúng 1 phế phẩm.',
            [
                r'$P(X=1)=\dfrac{C_4^1C_6^2}{C_{10}^3}=\dfrac{4\cdot15}{120}$.',
                r'$=0{,}5$.',
            ],
            r'0{,}5',
        )],
        tags=['siêu bội', 'không hoàn lại', 'phân phối rời rạc'],
    ),
    F(
        'xs-phan-phoi-hinh-hoc', 'x3-phan-phoi', 'x3-roi-rac',
        'Phân phối hình học',
        r'P(X=k)=(1-p)^{k-1}p,\ k=1,2,\dots,\qquad E(X)=\frac1p,\quad V(X)=\frac{1-p}{p^2}',
        'Phân phối của số phép thử cần thực hiện cho tới lần thành công đầu tiên.',
        symbols=[(r'p', 'xác suất thành công ở mỗi phép thử'), (r'k', 'thứ tự của lần thành công đầu tiên')],
        conditions=['Phép thử độc lập, p không đổi', 'Một số tài liệu đếm số lần thất bại, khi đó k bắt đầu từ 0'],
        examples=[(
            r'Xác suất trúng mỗi lần bắn là $0{,}25$. Tính xác suất lần trúng đầu tiên là lần thứ 3.',
            [
                r'$P(X=3)=0{,}75^2\cdot0{,}25$.',
                r'$\approx0{,}141$. Trung bình cần $1/0{,}25=4$ lần bắn.',
            ],
            r'0{,}141',
        )],
        tags=['hình học', 'geometric', 'phân phối rời rạc'],
    ),
    F(
        'xs-phan-phoi-deu', 'x3-phan-phoi', 'x3-lien-tuc',
        'Phân phối đều U(a, b)',
        r'f(x)=\frac{1}{b-a}\ (a\le x\le b),\qquad E(X)=\frac{a+b}{2},\qquad V(X)=\frac{(b-a)^2}{12}',
        'Mọi giá trị trong một đoạn có khả năng như nhau; xác suất tỉ lệ với độ dài khoảng.',
        symbols=[(r'a,\ b', 'hai đầu mút của đoạn')],
        conditions=[r'$a<b$; $f(x)=0$ ngoài đoạn $[a,b]$'],
        examples=[(
            r'Thời gian chờ xe buýt phân phối đều trên $[0,10]$ phút. Tính xác suất chờ không quá 3 phút và thời gian chờ trung bình.',
            [
                r'$P(X\le3)=\dfrac{3-0}{10-0}=0{,}3$.',
                r'$E(X)=\dfrac{0+10}{2}=5$ phút.',
            ],
            r'P(X\le3)=0{,}3,\quad E(X)=5',
        )],
        tags=['phân phối đều', 'uniform', 'phân phối liên tục'],
    ),
    F(
        'xs-phan-phoi-mu', 'x3-phan-phoi', 'x3-lien-tuc',
        'Phân phối mũ Exp(λ)',
        r'f(x)=\lambda e^{-\lambda x}\ (x\ge0),\qquad P(X>x)=e^{-\lambda x},\qquad E(X)=\frac1\lambda,\quad V(X)=\frac{1}{\lambda^2}',
        'Mô hình cho thời gian chờ giữa hai sự kiện liên tiếp hoặc tuổi thọ thiết bị; có tính chất không nhớ.',
        symbols=[(r'\lambda', 'tốc độ xảy ra sự kiện, số lần trên một đơn vị thời gian')],
        conditions=[r'$\lambda>0$', r'Không nhớ: $P(X>s+t\mid X>s)=P(X>t)$'],
        examples=[(
            r'Tuổi thọ thiết bị (năm) có phân phối mũ với $\lambda=0{,}5$. Tính xác suất thiết bị bền hơn 2 năm.',
            [
                r'$P(X>2)=e^{-0{,}5\cdot2}=e^{-1}\approx0{,}368$.',
                r'Tuổi thọ trung bình: $1/0{,}5=2$ năm.',
            ],
            r'e^{-1}\approx0{,}368',
        )],
        tags=['phân phối mũ', 'exponential', 'không nhớ', 'phân phối liên tục'],
    ),
    F(
        'xs-phan-phoi-chuan', 'x3-phan-phoi', 'x3-lien-tuc',
        'Phân phối chuẩn & chuẩn hoá',
        r'X\sim N(\mu,\sigma^2):\quad f(x)=\frac{1}{\sigma\sqrt{2\pi}}e^{-\frac{(x-\mu)^2}{2\sigma^2}},\qquad P(a<X<b)=\Phi\left(\frac{b-\mu}{\sigma}\right)-\Phi\left(\frac{a-\mu}{\sigma}\right)',
        'Phân phối hình chuông đối xứng quanh trung bình; tính xác suất bằng cách trừ trung bình, chia độ lệch chuẩn rồi tra bảng.',
        symbols=[
            (r'\mu,\ \sigma', 'kỳ vọng và độ lệch chuẩn'),
            (r'\Phi(z)', r'hàm phân phối của $Z\sim N(0,1)$: $\Phi(z)=P(Z\le z)$'),
        ],
        conditions=[
            r'$\Phi(-z)=1-\Phi(z)$',
            r'Có bảng tra tích phân Laplace $\varphi_0(z)=\Phi(z)-0{,}5$; hãy xem bảng đang dùng là loại nào',
        ],
        examples=[(
            r'Chiều cao $X\sim N(170;\,5^2)$ (cm). Tính $P(165<X<180)$.',
            [
                r'Chuẩn hoá: $\dfrac{165-170}{5}=-1$, $\dfrac{180-170}{5}=2$.',
                r'$P=\Phi(2)-\Phi(-1)=0{,}9772-0{,}1587$.',
                r'$\approx0{,}8185$.',
            ],
            r'0{,}8185',
        )],
        tags=['phân phối chuẩn', 'chuẩn hoá', 'Laplace', 'Gauss'],
    ),
    F(
        'xs-quy-tac-3-sigma', 'x3-phan-phoi', 'x3-lien-tuc',
        'Quy tắc 1–2–3 sigma',
        r'P(|X-\mu|<\sigma)\approx0{,}6827,\quad P(|X-\mu|<2\sigma)\approx0{,}9545,\quad P(|X-\mu|<3\sigma)\approx0{,}9973',
        'Với phân phối chuẩn, gần như toàn bộ giá trị nằm trong ba độ lệch chuẩn quanh trung bình.',
        symbols=[(r'\mu', 'kỳ vọng'), (r'\sigma', 'độ lệch chuẩn')],
        conditions=['Biến ngẫu nhiên có phân phối chuẩn'],
        examples=[(
            r'Khối lượng gói hàng $X\sim N(500;\,4^2)$ (gam). Tìm khoảng chứa khoảng 99,73% số gói.',
            [
                r'Dùng quy tắc $3\sigma$: $500\pm3\cdot4$.',
                r'Khoảng cần tìm là $(488;\,512)$ gam.',
            ],
            r'(488;\,512)',
        )],
        tags=['3 sigma', 'phân phối chuẩn'],
    ),
    F(
        'xs-xap-xi-nhi-thuc-chuan', 'x3-phan-phoi', 'x3-xap-xi',
        'Xấp xỉ nhị thức bằng phân phối chuẩn',
        r'P(a\le X\le b)\approx\Phi\left(\frac{b+0{,}5-np}{\sqrt{npq}}\right)-\Phi\left(\frac{a-0{,}5-np}{\sqrt{npq}}\right)',
        'Khi số phép thử lớn và p không quá gần 0 hoặc 1, tính xác suất nhị thức bằng bảng chuẩn, có hiệu chỉnh liên tục nửa đơn vị.',
        symbols=[(r'np,\ npq', 'kỳ vọng và phương sai của biến nhị thức'), (r'0{,}5', 'hiệu chỉnh liên tục')],
        conditions=[r'Thường yêu cầu $np\ge5$ và $nq\ge5$', 'Một số giáo trình bỏ phần hiệu chỉnh 0,5'],
        examples=[(
            r'Gieo đồng xu cân đối 100 lần. Tính gần đúng xác suất số mặt ngửa từ 45 đến 55.',
            [
                r'$np=50$, $\sqrt{npq}=5$.',
                r'$P\approx\Phi\left(\dfrac{55{,}5-50}{5}\right)-\Phi\left(\dfrac{44{,}5-50}{5}\right)=\Phi(1{,}1)-\Phi(-1{,}1)$.',
                r'$=2\cdot0{,}8643-1\approx0{,}7286$.',
            ],
            r'0{,}7286',
        )],
        tags=['xấp xỉ', 'Moivre-Laplace', 'nhị thức', 'phân phối chuẩn'],
    ),
    F(
        'xs-xap-xi-nhi-thuc-poisson', 'x3-phan-phoi', 'x3-xap-xi',
        'Xấp xỉ nhị thức bằng Poisson',
        r'C_n^kp^k(1-p)^{n-k}\approx\frac{e^{-np}(np)^k}{k!}',
        'Khi số phép thử rất lớn còn xác suất thành công rất nhỏ, thay phân phối nhị thức bằng phân phối của sự kiện hiếm.',
        symbols=[(r'np', 'đóng vai trò λ')],
        conditions=[r'$n$ lớn, $p$ nhỏ, $np$ vừa phải (thường $n\ge50$, $p\le0{,}1$)'],
        examples=[(
            r'Xác suất mỗi sản phẩm lỗi là $0{,}002$. Tính gần đúng xác suất 1000 sản phẩm không có lỗi nào.',
            [
                r'$\lambda=np=1000\cdot0{,}002=2$.',
                r'$P(X=0)\approx e^{-2}\approx0{,}135$.',
            ],
            r'e^{-2}\approx0{,}135',
        )],
        tags=['xấp xỉ', 'Poisson', 'nhị thức'],
    ),
]
# ------------------------------------- Xác suất 4 · Vectơ ngẫu nhiên & định lý giới hạn
SEED_FORMULAS += [
    F(
        'xs-phan-phoi-dong-thoi', 'x4-vecto-ngau-nhien', 'x4-dong-thoi',
        'Phân phối đồng thời, phân phối biên & độc lập',
        r'P(X=x_i)=\sum_jp_{ij},\quad P(Y=y_j)=\sum_ip_{ij};\qquad X,Y\ \text{độc lập}\iff p_{ij}=P(X=x_i)P(Y=y_j)\ \forall i,j',
        'Từ bảng xác suất của cặp (X, Y), cộng theo hàng hoặc theo cột để có phân phối riêng của từng biến, rồi so với tích để xét tính độc lập.',
        symbols=[(r'p_{ij}', r'$P(X=x_i,\,Y=y_j)$')],
        conditions=[r'$\sum_{i,j}p_{ij}=1$', 'Chỉ cần một ô không thoả đẳng thức tích là X, Y không độc lập'],
        examples=[(
            r'Cho $p_{00}=0{,}1$; $p_{01}=0{,}3$; $p_{10}=0{,}2$; $p_{11}=0{,}4$ với $p_{ij}=P(X=i,Y=j)$. Xét tính độc lập.',
            [
                r'$P(X=1)=0{,}2+0{,}4=0{,}6$; $P(Y=1)=0{,}3+0{,}4=0{,}7$.',
                r'$P(X=1)P(Y=1)=0{,}42\ne0{,}4=p_{11}$.',
                r'Vậy $X,Y$ không độc lập.',
            ],
            r'X, Y không độc lập',
        )],
        tags=['phân phối đồng thời', 'phân phối biên', 'độc lập'],
    ),
    F(
        'xs-hiep-phuong-sai', 'x4-vecto-ngau-nhien', 'x4-hiep-phuong-sai',
        'Hiệp phương sai & hệ số tương quan',
        r'\operatorname{Cov}(X,Y)=E(XY)-E(X)E(Y),\qquad \rho_{XY}=\frac{\operatorname{Cov}(X,Y)}{\sigma_X\sigma_Y},\quad |\rho_{XY}|\le1',
        'Đo mức độ phụ thuộc tuyến tính giữa hai biến ngẫu nhiên; bản đã chuẩn hoá luôn nằm trong đoạn từ −1 đến 1.',
        symbols=[
            (r'\operatorname{Cov}(X,Y)', 'hiệp phương sai'),
            (r'\rho_{XY}', 'hệ số tương quan'),
        ],
        conditions=[r'$\sigma_X,\sigma_Y>0$', r'Độc lập suy ra $\rho=0$, nhưng $\rho=0$ chưa suy ra độc lập'],
        examples=[(
            r'Cho $X,Y$ nhận giá trị $0,1$ với $P(X=1)=0{,}6$; $P(Y=1)=0{,}7$; $P(X=1,Y=1)=0{,}4$. Tính $\operatorname{Cov}(X,Y)$ và $\rho$.',
            [
                r'$E(XY)=0{,}4$ nên $\operatorname{Cov}=0{,}4-0{,}6\cdot0{,}7=-0{,}02$.',
                r'$V(X)=0{,}24$, $V(Y)=0{,}21$.',
                r'$\rho=\dfrac{-0{,}02}{\sqrt{0{,}24\cdot0{,}21}}\approx-0{,}089$.',
            ],
            r'\operatorname{Cov}=-0{,}02,\quad \rho\approx-0{,}089',
        )],
        tags=['hiệp phương sai', 'covariance', 'hệ số tương quan'],
    ),
    F(
        'xs-phuong-sai-cua-tong', 'x4-vecto-ngau-nhien', 'x4-hiep-phuong-sai',
        'Phương sai của tổng hai biến',
        r'V(aX+bY)=a^2V(X)+b^2V(Y)+2ab\operatorname{Cov}(X,Y)',
        'Phương sai của một tổ hợp tuyến tính hai biến ngẫu nhiên, kể cả khi chúng phụ thuộc nhau.',
        symbols=[(r'a,\ b', 'các hằng số')],
        conditions=[r'Nếu $X,Y$ độc lập thì $V(X\pm Y)=V(X)+V(Y)$'],
        examples=[(
            r'Cho $V(X)=4$, $V(Y)=9$, $\operatorname{Cov}(X,Y)=-2$. Tính $V(X+Y)$ và $V(X-Y)$.',
            [
                r'$V(X+Y)=4+9+2\cdot(-2)=9$.',
                r'$V(X-Y)=4+9-2\cdot(-2)=17$.',
            ],
            r'V(X+Y)=9,\quad V(X-Y)=17',
        )],
        tags=['phương sai', 'tổng', 'hiệp phương sai'],
    ),
    F(
        'xs-bat-dang-thuc-chebyshev', 'x4-vecto-ngau-nhien', 'x4-gioi-han',
        'Bất đẳng thức Chebyshev',
        r'P(|X-\mu|\ge\varepsilon)\le\frac{\sigma^2}{\varepsilon^2},\qquad P(|X-\mu|<\varepsilon)\ge1-\frac{\sigma^2}{\varepsilon^2}',
        'Chặn xác suất để biến ngẫu nhiên lệch xa trung bình khi chỉ biết kỳ vọng và phương sai, không cần biết phân phối.',
        symbols=[(r'\varepsilon', 'độ lệch cho phép, dương')],
        conditions=['Phương sai hữu hạn', r'Chỉ có ích khi $\varepsilon>\sigma$'],
        examples=[(
            r'Cho $\mu=50$, $\sigma^2=25$. Đánh giá $P(40<X<60)$.',
            [
                r'$P(|X-50|<10)\ge1-\dfrac{25}{10^2}$.',
                r'$=0{,}75$.',
            ],
            r'P(40<X<60)\ge0{,}75',
        )],
        tags=['Chebyshev', 'bất đẳng thức'],
    ),
    F(
        'xs-luat-so-lon', 'x4-vecto-ngau-nhien', 'x4-gioi-han',
        'Luật số lớn',
        r'\lim_{n\to\infty}P\left(\left|\frac{X_1+\dots+X_n}{n}-\mu\right|<\varepsilon\right)=1,\qquad \forall\varepsilon>0',
        'Trung bình cộng của nhiều biến ngẫu nhiên độc lập, cùng phân phối tiến theo xác suất tới kỳ vọng chung.',
        symbols=[(r'X_1,\dots,X_n', 'các biến độc lập, cùng phân phối'), (r'\mu', 'kỳ vọng chung')],
        conditions=['Các biến độc lập, cùng phân phối, kỳ vọng và phương sai hữu hạn'],
        examples=[(
            r'Gieo đồng xu cân đối 10000 lần. Dùng Chebyshev đánh giá xác suất tần suất mặt ngửa lệch khỏi $0{,}5$ ít hơn $0{,}02$.',
            [
                r'Phương sai của tần suất: $\dfrac{0{,}25}{10000}=0{,}000025$.',
                r'$P\ge1-\dfrac{0{,}000025}{0{,}02^2}=1-0{,}0625=0{,}9375$.',
            ],
            r'P\ge0{,}9375',
        )],
        tags=['luật số lớn', 'hội tụ theo xác suất'],
    ),
    F(
        'xs-dinh-ly-gioi-han-trung-tam', 'x4-vecto-ngau-nhien', 'x4-gioi-han',
        'Định lý giới hạn trung tâm',
        r'\frac{\overline X-\mu}{\sigma/\sqrt n}\ \xrightarrow{\ d\ }\ N(0,1)\quad\Rightarrow\quad \overline X\approx N\left(\mu,\frac{\sigma^2}{n}\right)',
        'Khi cỡ mẫu lớn, trung bình mẫu có phân phối xấp xỉ chuẩn dù phân phối gốc là gì.',
        symbols=[(r'\overline X', 'trung bình của n biến độc lập, cùng phân phối'), (r'n', 'số biến (cỡ mẫu)')],
        conditions=[r'$0<\sigma^2<\infty$', r'Thực hành thường dùng khi $n\ge30$'],
        examples=[(
            r'Tổng thể có $\mu=100$, $\sigma=12$. Lấy mẫu cỡ 36, tính gần đúng $P(\overline X>103)$.',
            [
                r'$\sigma/\sqrt n=12/6=2$.',
                r'$P(\overline X>103)\approx1-\Phi\left(\dfrac{103-100}{2}\right)=1-\Phi(1{,}5)$.',
                r'$\approx1-0{,}9332=0{,}0668$.',
            ],
            r'0{,}0668',
        )],
        tags=['giới hạn trung tâm', 'CLT', 'phân phối chuẩn'],
    ),
]
# ------------------------------------- Xác suất 5 · Mẫu & ước lượng
SEED_FORMULAS += [
    F(
        'xs-trung-binh-phuong-sai-mau', 'x5-uoc-luong', 'x5-mau',
        'Trung bình mẫu & phương sai mẫu hiệu chỉnh',
        r'\bar x=\frac1n\sum_{i=1}^{n}x_i,\qquad s^2=\frac{1}{n-1}\sum_{i=1}^{n}(x_i-\bar x)^2=\frac{n}{n-1}\left(\overline{x^2}-\bar x^2\right)',
        'Hai đặc trưng cơ bản tính từ số liệu quan sát; mẫu số n − 1 giúp ước lượng phương sai tổng thể không bị chệch.',
        symbols=[
            (r'n', 'cỡ mẫu'),
            (r's', 'độ lệch chuẩn mẫu hiệu chỉnh'),
            (r'\overline{x^2}', 'trung bình của các bình phương'),
        ],
        conditions=[r'$n\ge2$'],
        examples=[(
            r'Cho mẫu $4,\ 6,\ 8,\ 10$. Tính $\bar x$, $s^2$ và $s$.',
            [
                r'$\bar x=\dfrac{28}{4}=7$.',
                r'$\sum(x_i-\bar x)^2=9+1+1+9=20$, $s^2=\dfrac{20}{3}\approx6{,}667$.',
                r'$s\approx2{,}582$.',
            ],
            r'\bar x=7,\quad s^2\approx6{,}667,\quad s\approx2{,}582',
        )],
        tags=['trung bình mẫu', 'phương sai mẫu', 'thống kê mô tả'],
    ),
    F(
        'xs-phan-phoi-cua-thong-ke-mau', 'x5-uoc-luong', 'x5-mau',
        'Phân phối của các thống kê mẫu',
        r'\frac{\overline X-\mu}{\sigma/\sqrt n}\sim N(0,1),\qquad \frac{\overline X-\mu}{S/\sqrt n}\sim T(n-1),\qquad \frac{(n-1)S^2}{\sigma^2}\sim\chi^2(n-1)',
        'Ba phân phối nền tảng để lập khoảng tin cậy và kiểm định khi tổng thể có phân phối chuẩn.',
        symbols=[
            (r'T(n-1)', 'phân phối Student với n − 1 bậc tự do'),
            (r'\chi^2(n-1)', 'phân phối khi bình phương với n − 1 bậc tự do'),
            (r'S', 'độ lệch chuẩn mẫu hiệu chỉnh'),
        ],
        conditions=['Mẫu ngẫu nhiên độc lập từ tổng thể có phân phối chuẩn'],
        examples=[(
            r'Tổng thể $N(\mu;\,10^2)$, mẫu cỡ 25. Tìm phân phối và độ lệch chuẩn của $\overline X$.',
            [
                r'$V(\overline X)=\dfrac{\sigma^2}{n}=\dfrac{100}{25}=4$.',
                r'$\overline X\sim N(\mu;\,4)$ nên độ lệch chuẩn (sai số chuẩn) bằng 2.',
            ],
            r'\overline X\sim N(\mu;\,4),\quad \sigma_{\overline X}=2',
        )],
        tags=['Student', 'khi bình phương', 'phân phối mẫu', 'sai số chuẩn'],
    ),
    F(
        'xs-uoc-luong-khong-chech', 'x5-uoc-luong', 'x5-diem',
        'Ước lượng điểm không chệch',
        r'E(\hat\theta)=\theta;\qquad E(\overline X)=\mu,\quad E(S^2)=\sigma^2,\quad E(F)=p',
        'Một thống kê dùng làm ước lượng được xem là tốt khi trung bình của nó đúng bằng tham số cần tìm.',
        symbols=[
            (r'\hat\theta', 'ước lượng của tham số θ'),
            (r'F', 'tần suất mẫu, ước lượng của tỉ lệ p'),
        ],
        conditions=['Trong các ước lượng không chệch, ước lượng có phương sai nhỏ nhất là hiệu quả nhất'],
        examples=[(
            r'Mẫu $X_1,X_2,X_3$ có kỳ vọng $\mu$. Xét $\hat\mu=\dfrac{X_1+2X_2+X_3}{4}$ có không chệch không?',
            [
                r'$E(\hat\mu)=\dfrac{\mu+2\mu+\mu}{4}=\mu$ nên không chệch.',
                r'$V(\hat\mu)=\dfrac{1+4+1}{16}\sigma^2=0{,}375\sigma^2>\dfrac{\sigma^2}{3}=V(\overline X)$ nên $\overline X$ vẫn hiệu quả hơn.',
            ],
            r'Ước lượng không chệch nhưng kém hiệu quả hơn trung bình mẫu',
        )],
        tags=['ước lượng điểm', 'không chệch', 'hiệu quả'],
    ),
    F(
        'xs-hop-ly-cuc-dai', 'x5-uoc-luong', 'x5-diem',
        'Ước lượng hợp lý cực đại (MLE)',
        r'L(\theta)=\prod_{i=1}^{n}f(x_i;\theta)\to\max,\qquad \frac{d\ln L(\theta)}{d\theta}=0',
        'Chọn giá trị tham số làm cho số liệu đã quan sát có khả năng xảy ra cao nhất.',
        symbols=[(r'L(\theta)', 'hàm hợp lý'), (r'f(x;\theta)', 'mật độ hoặc xác suất theo tham số θ')],
        conditions=['Mẫu độc lập', 'Cần kiểm tra nghiệm tìm được là điểm cực đại'],
        examples=[(
            r'Mẫu $2,\ 3,\ 7$ lấy từ phân phối mũ $f(x)=\lambda e^{-\lambda x}$. Ước lượng $\lambda$.',
            [
                r'$\ln L=n\ln\lambda-\lambda\sum x_i$.',
                r'$\dfrac{n}{\lambda}-\sum x_i=0\Rightarrow\hat\lambda=\dfrac{n}{\sum x_i}=\dfrac{1}{\bar x}$.',
                r'$\bar x=4$ nên $\hat\lambda=0{,}25$.',
            ],
            r'\hat\lambda=0{,}25',
        )],
        tags=['hợp lý cực đại', 'MLE', 'ước lượng điểm'],
    ),
    F(
        'xs-khoang-tin-cay-mu-biet-sigma', 'x5-uoc-luong', 'x5-khoang',
        'Khoảng tin cậy của trung bình (đã biết σ)',
        r'\mu\in\left(\bar x-z_{\alpha/2}\frac{\sigma}{\sqrt n};\ \bar x+z_{\alpha/2}\frac{\sigma}{\sqrt n}\right)',
        'Ước lượng khoảng cho trung bình tổng thể khi biết độ lệch chuẩn của tổng thể, dùng phân vị chuẩn.',
        symbols=[
            (r'1-\alpha', 'độ tin cậy'),
            (r'z_{\alpha/2}', r'giá trị thoả $\Phi(z_{\alpha/2})=1-\alpha/2$; với 95% là 1,96'),
        ],
        conditions=[r'Tổng thể chuẩn, hoặc $n\ge30$'],
        examples=[(
            r'Cho $\bar x=50$, $\sigma=6$, $n=36$. Tìm khoảng tin cậy 95% của $\mu$.',
            [
                r'Độ chính xác: $\varepsilon=1{,}96\cdot\dfrac{6}{6}=1{,}96$.',
                r'Khoảng: $(50-1{,}96;\ 50+1{,}96)=(48{,}04;\ 51{,}96)$.',
            ],
            r'(48{,}04;\ 51{,}96)',
        )],
        tags=['khoảng tin cậy', 'trung bình', 'ước lượng khoảng'],
    ),
    F(
        'xs-khoang-tin-cay-mu-chua-biet-sigma', 'x5-uoc-luong', 'x5-khoang',
        'Khoảng tin cậy của trung bình (chưa biết σ)',
        r'\mu\in\left(\bar x-t_{\alpha/2}^{(n-1)}\frac{s}{\sqrt n};\ \bar x+t_{\alpha/2}^{(n-1)}\frac{s}{\sqrt n}\right)',
        'Ước lượng khoảng cho trung bình tổng thể khi phải thay độ lệch chuẩn tổng thể bằng độ lệch chuẩn mẫu, dùng phân vị Student.',
        symbols=[(r't_{\alpha/2}^{(n-1)}', 'phân vị Student mức α/2 (phía phải) với n − 1 bậc tự do'), (r's', 'độ lệch chuẩn mẫu hiệu chỉnh')],
        conditions=['Tổng thể có phân phối chuẩn', r'Khi $n\ge30$ có thể thay bằng $z_{\alpha/2}$'],
        examples=[(
            r'Cho $n=16$, $\bar x=20$, $s=4$. Tìm khoảng tin cậy 95% của $\mu$, biết $t_{0{,}025}^{(15)}=2{,}131$.',
            [
                r'$\varepsilon=2{,}131\cdot\dfrac{4}{4}=2{,}131$.',
                r'Khoảng: $(17{,}869;\ 22{,}131)$.',
            ],
            r'(17{,}869;\ 22{,}131)',
        )],
        tags=['khoảng tin cậy', 'Student', 'trung bình'],
    ),
    F(
        'xs-khoang-tin-cay-ti-le', 'x5-uoc-luong', 'x5-khoang',
        'Khoảng tin cậy của tỉ lệ',
        r'p\in\left(f-z_{\alpha/2}\sqrt{\frac{f(1-f)}{n}};\ f+z_{\alpha/2}\sqrt{\frac{f(1-f)}{n}}\right)',
        'Ước lượng khoảng cho tỉ lệ phần tử có một tính chất nào đó trong tổng thể, dựa trên tần suất mẫu.',
        symbols=[(r'f=m/n', 'tần suất mẫu'), (r'p', 'tỉ lệ tổng thể cần ước lượng')],
        conditions=[r'Mẫu đủ lớn: $nf\ge10$ và $n(1-f)\ge10$'],
        examples=[(
            r'Kiểm tra 400 sản phẩm thấy 80 phế phẩm. Tìm khoảng tin cậy 95% của tỉ lệ phế phẩm.',
            [
                r'$f=\dfrac{80}{400}=0{,}2$; $\sqrt{\dfrac{0{,}2\cdot0{,}8}{400}}=0{,}02$.',
                r'$\varepsilon=1{,}96\cdot0{,}02=0{,}0392$.',
                r'Khoảng: $(0{,}1608;\ 0{,}2392)$.',
            ],
            r'(0{,}1608;\ 0{,}2392)',
        )],
        tags=['khoảng tin cậy', 'tỉ lệ', 'tần suất'],
    ),
    F(
        'xs-khoang-tin-cay-phuong-sai', 'x5-uoc-luong', 'x5-khoang',
        'Khoảng tin cậy của phương sai',
        r'\sigma^2\in\left(\frac{(n-1)s^2}{\chi^2_{\alpha/2}(n-1)};\ \frac{(n-1)s^2}{\chi^2_{1-\alpha/2}(n-1)}\right)',
        'Ước lượng khoảng cho độ phân tán của tổng thể chuẩn, dùng phân phối khi bình phương; khoảng này không đối xứng.',
        symbols=[(r'\chi^2_{\alpha/2}(n-1)', 'giá trị có xác suất bên phải bằng α/2')],
        conditions=['Tổng thể có phân phối chuẩn'],
        examples=[(
            r'Cho $n=20$, $s^2=4$. Tìm khoảng tin cậy 95% của $\sigma^2$, biết $\chi^2_{0{,}025}(19)=32{,}852$ và $\chi^2_{0{,}975}(19)=8{,}907$.',
            [
                r'$(n-1)s^2=76$.',
                r'Cận dưới: $\dfrac{76}{32{,}852}\approx2{,}313$; cận trên: $\dfrac{76}{8{,}907}\approx8{,}533$.',
            ],
            r'(2{,}313;\ 8{,}533)',
        )],
        tags=['khoảng tin cậy', 'phương sai', 'khi bình phương'],
    ),
    F(
        'xs-xac-dinh-co-mau', 'x5-uoc-luong', 'x5-khoang',
        'Xác định cỡ mẫu',
        r'n\ge\left(\frac{z_{\alpha/2}\,\sigma}{\varepsilon}\right)^2,\qquad n\ge\frac{z_{\alpha/2}^2\,f(1-f)}{\varepsilon^2}',
        'Tính số quan sát tối thiểu cần có để ước lượng trung bình hoặc tỉ lệ đạt độ chính xác mong muốn.',
        symbols=[(r'\varepsilon', 'sai số cho phép (độ chính xác)')],
        conditions=['Luôn làm tròn lên', r'Chưa có thông tin về $f$ thì lấy $f=0{,}5$'],
        examples=[(
            r'Cho $\sigma=10$. Cần mẫu cỡ bao nhiêu để ước lượng $\mu$ với độ tin cậy 95% và sai số không quá 2?',
            [
                r'$n\ge\left(\dfrac{1{,}96\cdot10}{2}\right)^2=9{,}8^2=96{,}04$.',
                r'Làm tròn lên: $n=97$.',
            ],
            r'97',
        )],
        tags=['cỡ mẫu', 'độ chính xác', 'ước lượng'],
    ),
]
# ------------------------------------- Xác suất 6 · Kiểm định giả thuyết
SEED_FORMULAS += [
    F(
        'xs-sai-lam-loai-1-2', 'x6-kiem-dinh', 'x6-khai-niem',
        'Sai lầm loại I, loại II & lực lượng kiểm định',
        r'\alpha=P(\text{bác bỏ }H_0\mid H_0\text{ đúng}),\qquad \beta=P(\text{không bác bỏ }H_0\mid H_0\text{ sai}),\qquad \text{lực lượng}=1-\beta',
        'Hai kiểu kết luận nhầm có thể gặp khi kiểm định giả thuyết và xác suất của chúng.',
        symbols=[
            (r'H_0', 'giả thuyết gốc'),
            (r'\alpha', 'mức ý nghĩa'),
        ],
        conditions=['Với cỡ mẫu cố định, giảm α thì β tăng; muốn giảm cả hai phải tăng cỡ mẫu'],
        examples=[(
            r'Kiểm định $H_0:\mu=100$ với $\sigma=10$, $n=25$; bác bỏ khi $\bar x>103{,}29$. Tính $\alpha$, và tính $\beta$ khi thực ra $\mu=105$.',
            [
                r'Sai số chuẩn: $10/5=2$.',
                r'$\alpha=1-\Phi\left(\dfrac{103{,}29-100}{2}\right)=1-\Phi(1{,}645)\approx0{,}05$.',
                r'$\beta=\Phi\left(\dfrac{103{,}29-105}{2}\right)=\Phi(-0{,}855)\approx0{,}196$.',
            ],
            r'\alpha\approx0{,}05,\quad \beta\approx0{,}196',
        )],
        tags=['sai lầm loại I', 'sai lầm loại II', 'mức ý nghĩa', 'kiểm định'],
    ),
    F(
        'xs-kiem-dinh-trung-binh-z', 'x6-kiem-dinh', 'x6-mot-mau',
        'Kiểm định trung bình (đã biết σ)',
        r'H_0:\mu=\mu_0,\qquad z=\frac{\bar x-\mu_0}{\sigma/\sqrt n},\qquad \text{bác bỏ }H_0\text{ nếu }|z|>z_{\alpha/2}',
        'So sánh trung bình tổng thể với một giá trị cho trước khi biết độ lệch chuẩn tổng thể.',
        symbols=[(r'\mu_0', 'giá trị cần kiểm định'), (r'z_{\alpha/2}', 'giá trị tới hạn hai phía; với α = 5% là 1,96')],
        conditions=[
            r'Tổng thể chuẩn hoặc $n\ge30$',
            r'Một phía: bác bỏ khi $z>z_\alpha$ (đối thuyết $\mu>\mu_0$) hoặc $z<-z_\alpha$ (đối thuyết $\mu<\mu_0$)',
        ],
        examples=[(
            r'Máy đóng gói quy định 500 g, $\sigma=10$. Mẫu 25 gói có $\bar x=496$. Với $\alpha=5\%$, máy có còn đúng quy định không (tổng thể chuẩn)?',
            [
                r'$H_0:\mu=500$; $H_1:\mu\ne500$.',
                r'$z=\dfrac{496-500}{10/5}=-2$.',
                r'$|z|=2>1{,}96$ nên bác bỏ $H_0$: khối lượng trung bình khác 500 g.',
            ],
            r'z=-2, bác bỏ giả thuyết gốc',
        )],
        tags=['kiểm định', 'trung bình', 'z-test'],
    ),
    F(
        'xs-kiem-dinh-trung-binh-t', 'x6-kiem-dinh', 'x6-mot-mau',
        'Kiểm định trung bình (chưa biết σ)',
        r'H_0:\mu=\mu_0,\qquad t=\frac{\bar x-\mu_0}{s/\sqrt n},\qquad \text{bác bỏ }H_0\text{ nếu }|t|>t_{\alpha/2}^{(n-1)}',
        'So sánh trung bình tổng thể với một giá trị cho trước khi chỉ có độ lệch chuẩn tính từ mẫu.',
        symbols=[(r't_{\alpha/2}^{(n-1)}', 'giá trị tới hạn Student với n − 1 bậc tự do')],
        conditions=['Tổng thể có phân phối chuẩn', r'Với $n\ge30$ có thể dùng bảng chuẩn'],
        examples=[(
            r'Mẫu $n=16$ có $\bar x=12{,}6$; $s=1{,}2$. Kiểm định $H_0:\mu=12$ (hai phía, $\alpha=5\%$), biết $t_{0{,}025}^{(15)}=2{,}131$.',
            [
                r'$t=\dfrac{12{,}6-12}{1{,}2/4}=2$.',
                r'$|t|=2<2{,}131$ nên chưa đủ cơ sở bác bỏ $H_0$.',
            ],
            r't=2, chưa đủ cơ sở bác bỏ giả thuyết gốc',
        )],
        tags=['kiểm định', 'trung bình', 't-test', 'Student'],
    ),
    F(
        'xs-kiem-dinh-ti-le', 'x6-kiem-dinh', 'x6-mot-mau',
        'Kiểm định tỉ lệ',
        r'H_0:p=p_0,\qquad z=\frac{f-p_0}{\sqrt{p_0(1-p_0)/n}}',
        'So sánh tỉ lệ của tổng thể với một mức cho trước dựa trên tần suất mẫu.',
        symbols=[(r'f', 'tần suất mẫu'), (r'p_0', 'tỉ lệ cần kiểm định')],
        conditions=[r'$np_0\ge5$ và $n(1-p_0)\ge5$', r'Mẫu số dùng $p_0$, không dùng $f$'],
        examples=[(
            r'Nhà máy nói tỉ lệ lỗi là 10%. Kiểm tra 400 sản phẩm thấy 52 lỗi. Với $\alpha=5\%$, tỉ lệ lỗi có cao hơn 10% không?',
            [
                r'$H_0:p=0{,}1$; $H_1:p>0{,}1$; $f=\dfrac{52}{400}=0{,}13$.',
                r'$z=\dfrac{0{,}13-0{,}1}{\sqrt{0{,}1\cdot0{,}9/400}}=\dfrac{0{,}03}{0{,}015}=2$.',
                r'$z=2>z_{0{,}05}=1{,}645$ nên bác bỏ $H_0$: tỉ lệ lỗi cao hơn 10%.',
            ],
            r'z=2, bác bỏ giả thuyết gốc',
        )],
        tags=['kiểm định', 'tỉ lệ', 'một phía'],
    ),
    F(
        'xs-so-sanh-hai-trung-binh', 'x6-kiem-dinh', 'x6-hai-mau',
        'So sánh hai trung bình',
        r'H_0:\mu_1=\mu_2,\qquad z=\frac{\bar x_1-\bar x_2}{\sqrt{\dfrac{\sigma_1^2}{n_1}+\dfrac{\sigma_2^2}{n_2}}}',
        'Kiểm tra trung bình của hai tổng thể có khác nhau không, dựa trên hai mẫu độc lập.',
        symbols=[(r'n_1,\ n_2', 'cỡ của hai mẫu'), (r'\sigma_1^2,\ \sigma_2^2', 'phương sai hai tổng thể')],
        conditions=[
            'Hai mẫu độc lập; tổng thể chuẩn hoặc cả hai mẫu lớn',
            r'Chưa biết $\sigma$ nhưng $n_1,n_2\ge30$: thay bằng $s_1^2,\ s_2^2$',
        ],
        examples=[(
            r'Nhóm 1: $n_1=36$, $\bar x_1=75$, $\sigma_1=6$. Nhóm 2: $n_2=64$, $\bar x_2=72$, $\sigma_2=8$. So sánh hai trung bình với $\alpha=5\%$.',
            [
                r'$\dfrac{36}{36}+\dfrac{64}{64}=2$.',
                r'$z=\dfrac{75-72}{\sqrt2}\approx2{,}121$.',
                r'$|z|>1{,}96$ nên bác bỏ $H_0$: hai trung bình khác nhau.',
            ],
            r'z≈2,121, bác bỏ giả thuyết gốc',
        )],
        tags=['kiểm định', 'hai mẫu', 'so sánh trung bình'],
    ),
    F(
        'xs-so-sanh-hai-ti-le', 'x6-kiem-dinh', 'x6-hai-mau',
        'So sánh hai tỉ lệ',
        r'H_0:p_1=p_2,\qquad z=\frac{f_1-f_2}{\sqrt{\bar f(1-\bar f)\left(\dfrac1{n_1}+\dfrac1{n_2}\right)}},\qquad \bar f=\frac{m_1+m_2}{n_1+n_2}',
        'Kiểm tra tỉ lệ của hai tổng thể có khác nhau không, dùng tần suất gộp của cả hai mẫu.',
        symbols=[(r'f_1,\ f_2', 'tần suất của từng mẫu'), (r'\bar f', 'tần suất gộp')],
        conditions=['Hai mẫu độc lập và đủ lớn'],
        examples=[(
            r'Phương pháp A: 60/200 đạt. Phương pháp B: 40/200 đạt. So sánh hai tỉ lệ với $\alpha=5\%$.',
            [
                r'$f_1=0{,}3$; $f_2=0{,}2$; $\bar f=\dfrac{100}{400}=0{,}25$.',
                r'$z=\dfrac{0{,}1}{\sqrt{0{,}25\cdot0{,}75\cdot0{,}01}}\approx2{,}309$.',
                r'$|z|>1{,}96$ nên bác bỏ $H_0$: hai tỉ lệ khác nhau.',
            ],
            r'z≈2,309, bác bỏ giả thuyết gốc',
        )],
        tags=['kiểm định', 'hai mẫu', 'so sánh tỉ lệ'],
    ),
    F(
        'xs-khi-binh-phuong-phu-hop', 'x6-kiem-dinh', 'x6-khi-binh-phuong',
        'Kiểm định sự phù hợp của phân phối (χ²)',
        r'\chi^2=\sum_{i=1}^{k}\frac{(n_i-np_i)^2}{np_i},\qquad \text{bác bỏ }H_0\text{ nếu }\chi^2>\chi^2_\alpha(k-r-1)',
        'So sánh tần số quan sát với tần số kỳ vọng để xem số liệu có tuân theo một phân phối giả định hay không.',
        symbols=[
            (r'n_i,\ np_i', 'tần số quan sát và tần số kỳ vọng của nhóm i'),
            (r'k', 'số nhóm'),
            (r'r', 'số tham số phải ước lượng từ mẫu'),
        ],
        conditions=[r'Mỗi $np_i\ge5$, nếu không thì gộp nhóm'],
        examples=[(
            r'Gieo xúc xắc 60 lần được số lần các mặt là $8,12,9,11,6,14$. Với $\alpha=5\%$, xúc xắc có cân đối không? Biết $\chi^2_{0{,}05}(5)=11{,}070$.',
            [
                r'Tần số kỳ vọng mỗi mặt: $60/6=10$.',
                r'$\chi^2=\dfrac{4+4+1+1+16+16}{10}=4{,}2$.',
                r'$4{,}2<11{,}070$ nên chưa đủ cơ sở bác bỏ: có thể coi xúc xắc cân đối.',
            ],
            r'χ²=4,2, chưa đủ cơ sở bác bỏ giả thuyết gốc',
        )],
        tags=['khi bình phương', 'phù hợp', 'kiểm định phân phối'],
    ),
    F(
        'xs-khi-binh-phuong-doc-lap', 'x6-kiem-dinh', 'x6-khi-binh-phuong',
        'Kiểm định tính độc lập (χ²)',
        r'\chi^2=\sum_{i=1}^{h}\sum_{j=1}^{k}\frac{(n_{ij}-e_{ij})^2}{e_{ij}},\qquad e_{ij}=\frac{n_{i\cdot}\,n_{\cdot j}}{n},\qquad df=(h-1)(k-1)',
        'Từ bảng chéo hai dấu hiệu định tính, kiểm tra xem chúng có liên quan với nhau hay không.',
        symbols=[
            (r'n_{ij}', 'tần số quan sát ở ô (i, j)'),
            (r'n_{i\cdot},\ n_{\cdot j}', 'tổng hàng i và tổng cột j'),
            (r'e_{ij}', 'tần số kỳ vọng khi hai dấu hiệu độc lập'),
        ],
        conditions=[r'Mỗi $e_{ij}\ge5$', r'Bác bỏ độc lập khi $\chi^2>\chi^2_\alpha(df)$'],
        examples=[(
            r'Bảng $2\times2$: hàng 1 là $(30,20)$, hàng 2 là $(20,30)$. Kiểm định độc lập với $\alpha=5\%$, biết $\chi^2_{0{,}05}(1)=3{,}841$.',
            [
                r'Mọi tổng hàng và tổng cột bằng 50, $n=100$ nên $e_{ij}=25$.',
                r'$\chi^2=4\cdot\dfrac{5^2}{25}=4$.',
                r'$4>3{,}841$ nên bác bỏ: hai dấu hiệu có liên quan.',
            ],
            r'χ²=4, hai dấu hiệu không độc lập',
        )],
        tags=['khi bình phương', 'độc lập', 'bảng chéo'],
    ),
]
# ------------------------------------- Xác suất 7 · Tương quan & hồi quy
SEED_FORMULAS += [
    F(
        'xs-he-so-tuong-quan-mau', 'x7-hoi-quy', 'x7-tuong-quan',
        'Hệ số tương quan mẫu',
        r'r=\frac{S_{xy}}{\sqrt{S_{xx}S_{yy}}}=\frac{\sum(x_i-\bar x)(y_i-\bar y)}{\sqrt{\sum(x_i-\bar x)^2\ \sum(y_i-\bar y)^2}}',
        'Đo mức độ và chiều của liên hệ tuyến tính giữa hai dãy số liệu, giá trị nằm giữa −1 và 1.',
        symbols=[
            (r'S_{xy}', r'$\sum(x_i-\bar x)(y_i-\bar y)$'),
            (r'S_{xx},\ S_{yy}', r'$\sum(x_i-\bar x)^2$ và $\sum(y_i-\bar y)^2$'),
        ],
        conditions=['r gần 0 chỉ cho biết không có liên hệ tuyến tính', 'Tương quan không có nghĩa là quan hệ nhân quả'],
        examples=[(
            r'Cho $x=(1,2,3,4,5)$, $y=(2,4,5,4,5)$. Tính $r$.',
            [
                r'$\bar x=3$, $\bar y=4$.',
                r'$S_{xy}=4+0+0+0+2=6$; $S_{xx}=10$; $S_{yy}=4+0+1+0+1=6$.',
                r'$r=\dfrac{6}{\sqrt{60}}\approx0{,}775$.',
            ],
            r'r\approx0{,}775',
        )],
        tags=['tương quan', 'Pearson', 'hệ số tương quan'],
    ),
    F(
        'xs-kiem-dinh-tuong-quan', 'x7-hoi-quy', 'x7-tuong-quan',
        'Kiểm định hệ số tương quan',
        r'H_0:\rho=0,\qquad t=r\sqrt{\frac{n-2}{1-r^2}}\sim T(n-2)',
        'Kiểm tra liên hệ tuyến tính quan sát được trong mẫu có thật sự tồn tại trong tổng thể hay chỉ do ngẫu nhiên.',
        symbols=[(r'\rho', 'hệ số tương quan của tổng thể'), (r'n', 'số cặp quan sát')],
        conditions=[r'$(X,Y)$ có phân phối chuẩn hai chiều', r'Bác bỏ khi $|t|>t_{\alpha/2}^{(n-2)}$'],
        examples=[(
            r'Với $n=5$, $r^2=0{,}6$, $r>0$. Kiểm định $H_0:\rho=0$ ở mức 5%, biết $t_{0{,}025}^{(3)}=3{,}182$.',
            [
                r'$t=\sqrt{0{,}6}\cdot\sqrt{\dfrac{3}{0{,}4}}=\sqrt{4{,}5}\approx2{,}121$.',
                r'$2{,}121<3{,}182$ nên chưa đủ cơ sở kết luận có tương quan.',
            ],
            r't≈2,121, chưa đủ cơ sở bác bỏ giả thuyết gốc',
        )],
        tags=['kiểm định', 'tương quan', 'Student'],
    ),
    F(
        'xs-hoi-quy-tuyen-tinh', 'x7-hoi-quy', 'x7-hoi-quy-don',
        'Đường hồi quy tuyến tính (bình phương bé nhất)',
        r'\hat y=a+bx,\qquad b=\frac{S_{xy}}{S_{xx}}=\frac{\overline{xy}-\bar x\,\bar y}{\overline{x^2}-\bar x^2},\qquad a=\bar y-b\bar x',
        'Tìm đường thẳng khớp nhất với số liệu theo nghĩa tổng bình phương sai lệch dọc nhỏ nhất.',
        symbols=[
            (r'b', 'hệ số góc: mức thay đổi của y khi x tăng 1 đơn vị'),
            (r'a', 'hệ số chặn'),
        ],
        conditions=['Các giá trị x không bằng nhau hết', r'Đường hồi quy luôn đi qua điểm $(\bar x,\bar y)$'],
        examples=[(
            r'Cho $x=(1,2,3,4,5)$, $y=(2,4,5,4,5)$. Viết phương trình hồi quy của $y$ theo $x$.',
            [
                r'$\bar x=3$, $\bar y=4$, $S_{xy}=6$, $S_{xx}=10$.',
                r'$b=\dfrac{6}{10}=0{,}6$; $a=4-0{,}6\cdot3=2{,}2$.',
            ],
            r'\hat y=2{,}2+0{,}6x',
        )],
        tags=['hồi quy', 'bình phương bé nhất', 'OLS'],
    ),
    F(
        'xs-he-so-xac-dinh', 'x7-hoi-quy', 'x7-hoi-quy-don',
        'Hệ số xác định R²',
        r'R^2=1-\frac{SSE}{SST}=\frac{SSR}{SST},\qquad SST=SSR+SSE',
        'Cho biết bao nhiêu phần biến động của y được mô hình hồi quy giải thích.',
        symbols=[
            (r'SST=\sum(y_i-\bar y)^2', 'tổng biến động của y'),
            (r'SSE=\sum(y_i-\hat y_i)^2', 'phần dư, không giải thích được'),
            (r'SSR=\sum(\hat y_i-\bar y)^2', 'phần do hồi quy giải thích'),
        ],
        conditions=[r'$0\le R^2\le1$', r'Hồi quy đơn có hệ số chặn: $R^2=r^2$'],
        examples=[(
            r'Với $x=(1,2,3,4,5)$, $y=(2,4,5,4,5)$ và $\hat y=2{,}2+0{,}6x$. Tính $R^2$.',
            [
                r'$\hat y=(2{,}8;\ 3{,}4;\ 4;\ 4{,}6;\ 5{,}2)$.',
                r'$SSE=0{,}64+0{,}36+1+0{,}36+0{,}04=2{,}4$; $SST=6$.',
                r'$R^2=1-\dfrac{2{,}4}{6}=0{,}6$.',
            ],
            r'R^2=0{,}6',
        )],
        tags=['hệ số xác định', 'R bình phương', 'hồi quy'],
    ),
    F(
        'xs-sai-so-chuan-du-bao', 'x7-hoi-quy', 'x7-hoi-quy-don',
        'Sai số chuẩn & dự báo bằng hồi quy',
        r'\hat y_0=a+bx_0,\qquad s_e=\sqrt{\frac{SSE}{n-2}}',
        'Thay một giá trị x mới vào phương trình để dự báo y, kèm số đo độ lệch điển hình của số liệu quanh đường hồi quy.',
        symbols=[(r'x_0', 'giá trị x cần dự báo'), (r's_e', 'sai số chuẩn của hồi quy')],
        conditions=['Không nên dự báo xa ngoài khoảng giá trị x đã quan sát', r'$n>2$'],
        examples=[(
            r'Với $\hat y=2{,}2+0{,}6x$, $SSE=2{,}4$, $n=5$. Dự báo $y$ khi $x=6$ và tính $s_e$.',
            [
                r'$\hat y_0=2{,}2+0{,}6\cdot6=5{,}8$.',
                r'$s_e=\sqrt{\dfrac{2{,}4}{3}}=\sqrt{0{,}8}\approx0{,}894$.',
            ],
            r'\hat y_0=5{,}8,\quad s_e\approx0{,}894',
        )],
        tags=['dự báo', 'sai số chuẩn', 'hồi quy'],
    ),
]


# ============================================================================
# 2. CATALOG, SEARCH, SUGGESTIONS
# ============================================================================

def topic_name(topic_id: str) -> str:
    chapter = CHAPTER_BY_ID.get(topic_id)
    return chapter['name'] if chapter else '—'


def section_name(section_id: str) -> str:
    hit = SECTION_BY_ID.get(section_id)
    return hit[1]['name'] if hit else '—'


def chapter_short_name(topic_id: str) -> str:
    name = topic_name(topic_id)
    return name.split('·', 1)[1].strip() if '·' in name else name


def build_haystack(formula: dict[str, Any]) -> str:
    parts = [
        formula.get('name', ''),
        formula.get('nameAscii', ''),
        formula.get('statementText', ''),
        topic_name(formula.get('topicId', '')),
        section_name(formula.get('chapterId', '')),
        formula.get('topicId', '').replace('-', ' '),
        formula.get('chapterId', '').replace('-', ' '),
        ' '.join(formula.get('tags') or []),
    ]
    return normalize_ascii(' '.join(parts))


def matches(formula: dict[str, Any], query: str) -> bool:
    normalized = normalize_ascii(query)
    if not normalized:
        return True
    haystack = build_haystack(formula)
    return all(token in haystack for token in normalized.split())


def search_formulas(
    formulas: list[dict[str, Any]],
    query: str = '',
    *,
    topic_id: str | None = None,
    chapter_id: str | None = None,
    favorite_ids: set[str] | None = None,
    weak_ids: set[str] | None = None,
    mastered_ids: set[str] | None = None,
) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for formula in formulas:
        if topic_id and formula['topicId'] != topic_id:
            continue
        if chapter_id and formula['chapterId'] != chapter_id:
            continue
        if favorite_ids is not None and formula['id'] not in favorite_ids:
            continue
        if weak_ids is not None and formula['id'] not in weak_ids:
            continue
        if mastered_ids is not None and formula['id'] not in mastered_ids:
            continue
        if not matches(formula, query):
            continue
        result.append(formula)
    return result


def sort_formulas(formulas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(formulas, key=lambda f: normalize_ascii(f.get('name', '')))


def suggest_formulas(
    formulas: list[dict[str, Any]], query: str, limit: int = 7
) -> list[dict[str, Any]]:
    """Live suggestions while typing: prefix matches rank first."""
    normalized = normalize_ascii(query)
    if not normalized:
        return []
    tokens = normalized.split()
    scored: list[tuple[int, dict[str, Any]]] = []
    for formula in formulas:
        name = normalize_ascii(formula.get('name', ''))
        haystack = build_haystack(formula)
        if not all(token in haystack for token in tokens):
            continue
        score = 0
        if name.startswith(normalized):
            score += 100
        elif normalized in name:
            score += 60
        if any(normalize_ascii(tag).startswith(normalized) for tag in formula.get('tags') or []):
            score += 40
        if normalized in haystack:
            score += 10
        scored.append((score, formula))
    scored.sort(key=lambda item: (-item[0], normalize_ascii(item[1].get('name', ''))))
    return [formula for _, formula in scored[:limit]]


def normalize_formula(raw: Any) -> dict[str, Any] | None:
    """Coerce a dict from JSON/storage into the canonical formula shape."""
    if not isinstance(raw, dict):
        return None
    for key in ('id', 'topicId', 'chapterId', 'name', 'latex'):
        if not isinstance(raw.get(key), str) or not raw[key].strip():
            return None
    symbols = []
    for item in raw.get('symbols') or []:
        if isinstance(item, dict) and isinstance(item.get('symbol'), str):
            symbols.append({
                'symbol': item['symbol'],
                'meaning': str(item.get('meaning') or ''),
            })
    examples = []
    for item in raw.get('examples') or []:
        if not isinstance(item, dict):
            continue
        examples.append({
            'problemLatex': str(item.get('problemLatex') or ''),
            'stepsLatex': [str(s) for s in (item.get('stepsLatex') or []) if isinstance(s, str)],
            'answerLatex': str(item.get('answerLatex') or ''),
        })
    name = raw['name']
    return {
        'id': raw['id'],
        'topicId': raw['topicId'],
        'chapterId': raw['chapterId'],
        'name': name,
        'nameAscii': normalize_ascii(str(raw.get('nameAscii') or name)),
        'latex': raw['latex'],
        'statementText': str(raw.get('statementText') or ''),
        'symbols': symbols,
        'conditions': [str(c) for c in (raw.get('conditions') or []) if isinstance(c, str)],
        'examples': examples,
        'tags': [str(t) for t in (raw.get('tags') or []) if isinstance(t, str)],
        'source': 'seed' if raw.get('source') == 'seed' else 'user',
        'quizAnswerLatex': raw.get('quizAnswerLatex') if isinstance(raw.get('quizAnswerLatex'), str) else None,
    }


# ============================================================================
# 3. SQLITE STORAGE
# ============================================================================

DEFAULT_DB_PATH = Path(
    os.environ.get('CALCHUB_DB', str(Path(__file__).resolve().with_name('calchub.db')))
)

# progress / favorites / custom_formulas là bảng của bản chưa có tài khoản. Dữ liệu
# trong đó được chép cho tài khoản đầu tiên đăng ký và bản cũ được giữ nguyên.
_SCHEMA = """
CREATE TABLE IF NOT EXISTS progress (
    formula_id TEXT PRIMARY KEY,
    seen       INTEGER NOT NULL DEFAULT 0,
    correct    INTEGER NOT NULL DEFAULT 0,
    weak       INTEGER NOT NULL DEFAULT 0,
    mastered   INTEGER NOT NULL DEFAULT 0,
    last_seen  REAL    NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS favorites (
    formula_id TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS custom_formulas (
    id         TEXT PRIMARY KEY,
    data_json  TEXT,
    is_deleted INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS app_meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
    id            TEXT PRIMARY KEY,
    username      TEXT NOT NULL,
    username_key  TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at    REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS user_progress (
    user_id    TEXT    NOT NULL REFERENCES users(id),
    formula_id TEXT    NOT NULL,
    seen       INTEGER NOT NULL DEFAULT 0,
    correct    INTEGER NOT NULL DEFAULT 0,
    weak       INTEGER NOT NULL DEFAULT 0,
    mastered   INTEGER NOT NULL DEFAULT 0,
    last_seen  REAL    NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, formula_id)
);
CREATE TABLE IF NOT EXISTS user_favorites (
    user_id    TEXT NOT NULL REFERENCES users(id),
    formula_id TEXT NOT NULL,
    PRIMARY KEY (user_id, formula_id)
);
CREATE TABLE IF NOT EXISTS user_formulas (
    user_id    TEXT    NOT NULL REFERENCES users(id),
    id         TEXT    NOT NULL,
    data_json  TEXT,
    is_deleted INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, id)
);
"""

USERNAME_MIN, USERNAME_MAX = 2, 32
PASSWORD_MIN, PASSWORD_MAX = 8, 128


class AccountError(ValueError):
    """Lỗi tài khoản có thông báo hiển thị được cho người dùng."""


def clean_username(username: str) -> str:
    return unicodedata.normalize('NFKC', username or '').strip()


def username_key(username: str) -> str:
    """Khoá so trùng: 'An', 'an' và ' AN ' là cùng một tài khoản."""
    return unicodedata.normalize('NFKC', clean_username(username).casefold())


def hash_password(password: str) -> str:
    n, r, p = 2 ** 14, 8, 5
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode('utf-8'), salt=salt, n=n, r=r, p=p)
    return f'scrypt${n}${r}${p}${salt.hex()}${digest.hex()}'


def session_tag(password_hash: str) -> str:
    """Dấu gắn với mật khẩu hiện tại; đổi mật khẩu thì các phiên đăng nhập cũ hết hiệu lực."""
    return hashlib.sha256(password_hash.encode('ascii')).hexdigest()[:32]


def check_new_password(password: str) -> None:
    if not PASSWORD_MIN <= len(password) <= PASSWORD_MAX:
        raise AccountError(f'Mật khẩu phải dài từ {PASSWORD_MIN} đến {PASSWORD_MAX} ký tự.')


def verify_password(password: str, encoded: str) -> bool:
    try:
        _, n, r, p, salt, digest = encoded.split('$')
        actual = hashlib.scrypt(
            password.encode('utf-8'), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p)
        )
        return hmac.compare_digest(actual, bytes.fromhex(digest))
    except ValueError:
        return False


class Storage:
    """Small synchronous SQLite gateway; every method is defensive.

    Dữ liệu học tập luôn thuộc về ``user_id``. Khi ``user_id`` là None (khách),
    các hàm đọc trả về rỗng và các hàm ghi không lưu gì.
    """

    def __init__(self, db_path: str | Path | None = None, user_id: str | None = None) -> None:
        self.user_id = user_id
        self.db_path = str(db_path if db_path is not None else DEFAULT_DB_PATH)
        self._memory_conn: sqlite3.Connection | None = None
        self.init()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        if self.db_path == ':memory:':
            if self._memory_conn is None:
                self._memory_conn = sqlite3.connect(':memory:', timeout=15)
                self._memory_conn.row_factory = sqlite3.Row
            conn = self._memory_conn
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            return
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path, timeout=15)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init(self) -> None:
        try:
            with self._connect() as conn:
                conn.executescript(_SCHEMA)
                columns = {row['name'] for row in conn.execute('PRAGMA table_info(progress)')}
                if 'mastered' not in columns:
                    conn.execute(
                        'ALTER TABLE progress ADD COLUMN mastered INTEGER NOT NULL DEFAULT 0'
                    )
                if self.db_path != ':memory:':
                    conn.execute('PRAGMA journal_mode=WAL')
        except sqlite3.Error as exc:  # pragma: no cover
            log.error('Could not initialise database %s: %s', self.db_path, exc)

    def for_user(self, user_id: str | None) -> Storage:
        """Cùng cơ sở dữ liệu nhưng chỉ thấy dữ liệu của một tài khoản."""
        scoped = copy.copy(self)
        scoped.user_id = user_id
        return scoped

    # ------------------------------------------------------------- tài khoản
    def session_secret(self) -> str:
        """Khoá ký cookie, tạo một lần để không bị đăng xuất khi khởi động lại."""
        with self._connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO app_meta (key, value) VALUES ('session_secret', ?)",
                (secrets.token_urlsafe(48),),
            )
            return conn.execute(
                "SELECT value FROM app_meta WHERE key = 'session_secret'"
            ).fetchone()['value']

    def create_user(self, username: str, password: str) -> dict[str, str]:
        name = clean_username(username)
        if not USERNAME_MIN <= len(name) <= USERNAME_MAX:
            raise AccountError(
                f'Tên tài khoản phải dài từ {USERNAME_MIN} đến {USERNAME_MAX} ký tự.'
            )
        if not re.fullmatch(r'[\w.-]+', name):
            raise AccountError(
                'Tên tài khoản chỉ gồm chữ, số và các dấu . _ - (không có khoảng trắng).'
            )
        check_new_password(password)
        user_id = secrets.token_hex(16)
        password_hash = hash_password(password)
        try:
            with self._connect() as conn:
                conn.execute('BEGIN IMMEDIATE')
                is_first = conn.execute('SELECT 1 FROM users LIMIT 1').fetchone() is None
                conn.execute(
                    'INSERT INTO users (id, username, username_key, password_hash, created_at) '
                    'VALUES (?, ?, ?, ?, ?)',
                    (user_id, name, username_key(name), password_hash, self._now()),
                )
                if is_first:
                    self._claim_legacy_data(conn, user_id)
        except sqlite3.IntegrityError as exc:
            raise AccountError('Tên tài khoản này đã có người dùng.') from exc
        except sqlite3.Error as exc:
            log.error('create_user failed: %s', exc)
            raise AccountError('Không tạo được tài khoản, hãy thử lại.') from exc
        return {'id': user_id, 'username': name, 'tag': session_tag(password_hash)}

    @staticmethod
    def _claim_legacy_data(conn: sqlite3.Connection, user_id: str) -> None:
        conn.execute(
            'INSERT INTO user_progress '
            '(user_id, formula_id, seen, correct, weak, mastered, last_seen) '
            'SELECT ?, formula_id, seen, correct, weak, mastered, last_seen '
            'FROM progress WHERE formula_id IS NOT NULL ORDER BY rowid',
            (user_id,),
        )
        conn.execute(
            'INSERT INTO user_favorites (user_id, formula_id) '
            'SELECT ?, formula_id FROM favorites WHERE formula_id IS NOT NULL ORDER BY rowid',
            (user_id,),
        )
        conn.execute(
            'INSERT INTO user_formulas (user_id, id, data_json, is_deleted) '
            'SELECT ?, id, data_json, is_deleted FROM custom_formulas '
            'WHERE id IS NOT NULL ORDER BY rowid',
            (user_id,),
        )

    def authenticate(self, username: str, password: str) -> dict[str, str] | None:
        if len(password) > PASSWORD_MAX:
            return None
        try:
            with self._connect() as conn:
                row = conn.execute(
                    'SELECT id, username, password_hash FROM users WHERE username_key = ?',
                    (username_key(username),),
                ).fetchone()
        except sqlite3.Error as exc:
            log.error('authenticate failed: %s', exc)
            raise AccountError('Không đọc được dữ liệu tài khoản, hãy thử lại.') from exc
        if row is None:
            hash_password(password)  # thời gian phản hồi như khi tài khoản tồn tại
            return None
        if not verify_password(password, row['password_hash']):
            return None
        return {
            'id': row['id'], 'username': row['username'],
            'tag': session_tag(row['password_hash']),
        }

    def change_password(self, user_id: str, current: str, new: str) -> str:
        """Đổi mật khẩu và trả về dấu phiên mới."""
        check_new_password(new)
        if new == current:
            raise AccountError('Mật khẩu mới phải khác mật khẩu hiện tại.')
        try:
            with self._connect() as conn:
                row = conn.execute(
                    'SELECT password_hash FROM users WHERE id = ?', (user_id,)
                ).fetchone()
            if (
                row is None or len(current) > PASSWORD_MAX
                or not verify_password(current, row['password_hash'])
            ):
                raise AccountError('Mật khẩu hiện tại không đúng.')
            password_hash = hash_password(new)
            with self._connect() as conn:
                changed = conn.execute(
                    'UPDATE users SET password_hash = ? WHERE id = ? AND password_hash = ?',
                    (password_hash, user_id, row['password_hash']),
                ).rowcount
        except sqlite3.Error as exc:
            log.error('change_password failed: %s', exc)
            raise AccountError('Không đổi được mật khẩu, hãy thử lại.') from exc
        if not changed:
            raise AccountError('Mật khẩu vừa được đổi ở nơi khác, hãy thử lại.')
        return session_tag(password_hash)

    def get_user(self, user_id: str | None) -> dict[str, str] | None:
        if not user_id:
            return None
        try:
            with self._connect() as conn:
                row = conn.execute(
                    'SELECT id, username, password_hash FROM users WHERE id = ?', (user_id,)
                ).fetchone()
        except sqlite3.Error as exc:
            log.error('get_user failed: %s', exc)
            return None
        if row is None:
            return None
        return {
            'id': row['id'], 'username': row['username'],
            'tag': session_tag(row['password_hash']),
        }

    # ------------------------------------------------ dữ liệu của tài khoản
    def _now(self) -> float:
        return time.time()

    @staticmethod
    def _row_to_progress(row: sqlite3.Row) -> dict[str, Any]:
        keys = row.keys()
        return {
            'formula_id': row['formula_id'],
            'seen': int(row['seen'] or 0),
            'correct': int(row['correct'] or 0),
            'weak': bool(row['weak']),
            'mastered': bool(row['mastered']) if 'mastered' in keys else False,
            'last_seen': float(row['last_seen'] or 0.0),
        }

    def get_progress(self, formula_id: str) -> dict[str, Any] | None:
        try:
            with self._connect() as conn:
                row = conn.execute(
                    'SELECT * FROM user_progress WHERE user_id = ? AND formula_id = ?',
                    (self.user_id, formula_id),
                ).fetchone()
        except sqlite3.Error as exc:
            log.error('get_progress(%s) failed: %s', formula_id, exc)
            return None
        return self._row_to_progress(row) if row else None

    def all_progress(self) -> dict[str, dict[str, Any]]:
        result: dict[str, dict[str, Any]] = {}
        try:
            with self._connect() as conn:
                rows = conn.execute(
                    'SELECT * FROM user_progress WHERE user_id = ?', (self.user_id,)
                ).fetchall()
        except sqlite3.Error as exc:
            log.error('all_progress failed: %s', exc)
            return result
        for row in rows:
            item = self._row_to_progress(row)
            result[item['formula_id']] = item
        return result

    def _upsert_progress(
        self, conn: sqlite3.Connection, formula_id: str, *,
        seen_delta: int = 0, correct_delta: int = 0,
        weak: bool | None = None, mastered: bool | None = None,
    ) -> None:
        row = conn.execute(
            'SELECT seen, correct, weak, mastered FROM user_progress WHERE user_id = ? AND formula_id = ?',
            (self.user_id, formula_id),
        ).fetchone()
        seen = (int(row['seen'] or 0) if row else 0) + seen_delta
        correct = (int(row['correct'] or 0) if row else 0) + correct_delta
        weak_value = int(weak) if weak is not None else (int(row['weak']) if row else 0)
        mastered_value = (
            int(mastered) if mastered is not None else (int(row['mastered']) if row else 0)
        )
        conn.execute(
            """
            INSERT INTO user_progress
                (user_id, formula_id, seen, correct, weak, mastered, last_seen)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, formula_id) DO UPDATE SET
                seen = excluded.seen,
                correct = excluded.correct,
                weak = excluded.weak,
                mastered = excluded.mastered,
                last_seen = excluded.last_seen
            """,
            (self.user_id, formula_id, seen, correct, weak_value, mastered_value, self._now()),
        )

    def record_rating(self, formula_id: str, rating: str) -> dict[str, Any] | None:
        """Self-rating: 'know' → mastered; 'unsure'/'forgot' → need review."""
        try:
            with self._connect() as conn:
                self._upsert_progress(
                    conn, formula_id, seen_delta=1,
                    weak=rating != 'know', mastered=rating == 'know',
                )
        except sqlite3.Error as exc:
            log.error('record_rating(%s) failed: %s', formula_id, exc)
            return None
        return self.get_progress(formula_id)

    def record_quiz(self, formula_id: str, correct: bool) -> dict[str, Any] | None:
        try:
            with self._connect() as conn:
                self._upsert_progress(
                    conn, formula_id, seen_delta=1,
                    correct_delta=1 if correct else 0,
                    weak=not correct, mastered=correct,
                )
        except sqlite3.Error as exc:
            log.error('record_quiz(%s) failed: %s', formula_id, exc)
            return None
        return self.get_progress(formula_id)

    def weak_ids(self) -> set[str]:
        try:
            with self._connect() as conn:
                rows = conn.execute(
                    'SELECT formula_id FROM user_progress WHERE user_id = ? AND weak = 1',
                    (self.user_id,),
                ).fetchall()
        except sqlite3.Error as exc:
            log.error('weak_ids failed: %s', exc)
            return set()
        return {row['formula_id'] for row in rows}

    def mastered_ids(self) -> set[str]:
        try:
            with self._connect() as conn:
                rows = conn.execute(
                    'SELECT formula_id FROM user_progress WHERE user_id = ? AND mastered = 1',
                    (self.user_id,),
                ).fetchall()
        except sqlite3.Error as exc:
            log.error('mastered_ids failed: %s', exc)
            return set()
        return {row['formula_id'] for row in rows}

    def favorites(self) -> list[str]:
        try:
            with self._connect() as conn:
                rows = conn.execute(
                    'SELECT formula_id FROM user_favorites WHERE user_id = ? ORDER BY rowid',
                    (self.user_id,),
                ).fetchall()
        except sqlite3.Error as exc:
            log.error('favorites failed: %s', exc)
            return []
        return [row['formula_id'] for row in rows]

    def is_favorite(self, formula_id: str) -> bool:
        try:
            with self._connect() as conn:
                row = conn.execute(
                    'SELECT 1 FROM user_favorites WHERE user_id = ? AND formula_id = ?',
                    (self.user_id, formula_id),
                ).fetchone()
        except sqlite3.Error as exc:
            log.error('is_favorite(%s) failed: %s', formula_id, exc)
            return False
        return row is not None

    def toggle_favorite(self, formula_id: str) -> bool:
        try:
            with self._connect() as conn:
                row = conn.execute(
                    'SELECT 1 FROM user_favorites WHERE user_id = ? AND formula_id = ?',
                    (self.user_id, formula_id),
                ).fetchone()
                if row:
                    conn.execute(
                        'DELETE FROM user_favorites WHERE user_id = ? AND formula_id = ?',
                        (self.user_id, formula_id),
                    )
                    return False
                conn.execute(
                    'INSERT INTO user_favorites (user_id, formula_id) VALUES (?, ?)',
                    (self.user_id, formula_id),
                )
                return True
        except sqlite3.Error as exc:
            log.error('toggle_favorite(%s) failed: %s', formula_id, exc)
            return False

    def set_favorite(self, formula_id: str, saved: bool) -> None:
        if self.is_favorite(formula_id) != saved:
            self.toggle_favorite(formula_id)

    def save_custom_formula(self, formula: dict[str, Any]) -> bool:
        payload = dict(formula)
        payload['source'] = 'user'
        try:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO user_formulas (user_id, id, data_json, is_deleted)
                    VALUES (?, ?, ?, 0)
                    ON CONFLICT(user_id, id) DO UPDATE SET
                        data_json = excluded.data_json,
                        is_deleted = 0
                    """,
                    (self.user_id, formula['id'], json.dumps(payload, ensure_ascii=False)),
                )
            return True
        except sqlite3.Error as exc:
            log.error('save_custom_formula(%s) failed: %s', formula.get('id'), exc)
            return False

    def delete_formula(self, formula_id: str) -> bool:
        try:
            with self._connect() as conn:
                row = conn.execute(
                    'SELECT id FROM user_formulas WHERE user_id = ? AND id = ?',
                    (self.user_id, formula_id),
                ).fetchone()
                if row:
                    conn.execute(
                        'UPDATE user_formulas SET is_deleted = 1 '
                        'WHERE user_id = ? AND id = ?',
                        (self.user_id, formula_id),
                    )
                else:
                    conn.execute(
                        'INSERT INTO user_formulas (user_id, id, data_json, is_deleted) '
                        'VALUES (?, ?, NULL, 1)',
                        (self.user_id, formula_id),
                    )
            return True
        except sqlite3.Error as exc:
            log.error('delete_formula(%s) failed: %s', formula_id, exc)
            return False

    def custom_formulas(self) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        try:
            with self._connect() as conn:
                rows = conn.execute(
                    'SELECT data_json FROM user_formulas '
                    'WHERE user_id = ? AND is_deleted = 0 AND data_json IS NOT NULL ORDER BY rowid',
                    (self.user_id,),
                ).fetchall()
        except sqlite3.Error as exc:
            log.error('custom_formulas failed: %s', exc)
            return result
        for row in rows:
            try:
                formula = normalize_formula(json.loads(row['data_json']))
                if formula:
                    result.append(formula)
            except Exception as exc:
                log.warning('Skipping invalid custom formula: %s', exc)
        return result

    def deleted_ids(self) -> set[str]:
        try:
            with self._connect() as conn:
                rows = conn.execute(
                    'SELECT id FROM user_formulas WHERE user_id = ? AND is_deleted = 1',
                    (self.user_id,),
                ).fetchall()
        except sqlite3.Error as exc:
            log.error('deleted_ids failed: %s', exc)
            return set()
        return {row['id'] for row in rows}

    def export_state(self) -> dict[str, Any]:
        return {
            'schemaVersion': 1,
            'exportedAt': datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'progress': self.all_progress(),
            'favorites': self.favorites(),
            'customFormulas': self.custom_formulas(),
            'deletedIds': sorted(self.deleted_ids()),
        }

    def import_state(self, data: dict[str, Any] | str) -> dict[str, Any]:
        try:
            raw = json.loads(data) if isinstance(data, str) else data
            if not isinstance(raw, dict):
                raise ValueError('dữ liệu gốc không phải object')
        except Exception as exc:
            raise ValueError(f'Tệp JSON không hợp lệ: {exc}') from exc

        progress_raw = raw.get('progress') or {}
        if not isinstance(progress_raw, dict):
            raise ValueError('Tệp JSON không hợp lệ: progress phải là object')
        progress: dict[str, dict[str, Any]] = {}
        for key, value in progress_raw.items():
            if not isinstance(value, dict):
                raise ValueError(f'Tệp JSON không hợp lệ: progress[{key}]')
            progress[str(key)] = {
                'formula_id': str(value.get('formula_id') or key),
                'seen': int(value.get('seen') or 0),
                'correct': int(value.get('correct') or 0),
                'weak': bool(value.get('weak')),
                'mastered': bool(value.get('mastered')),
                'last_seen': float(value.get('last_seen') or 0),
            }

        favorites = raw.get('favorites') or []
        if not isinstance(favorites, list):
            raise ValueError('Tệp JSON không hợp lệ: favorites phải là mảng')
        deleted = raw.get('deletedIds') or []
        if not isinstance(deleted, list):
            raise ValueError('Tệp JSON không hợp lệ: deletedIds phải là mảng')
        custom_raw = raw.get('customFormulas') or []
        if not isinstance(custom_raw, list):
            raise ValueError('Tệp JSON không hợp lệ: customFormulas phải là mảng')
        custom: list[dict[str, Any]] = []
        for item in custom_raw:
            formula = normalize_formula(item)
            if not formula:
                raise ValueError('Tệp JSON không hợp lệ: công thức tuỳ chỉnh thiếu trường')
            formula['source'] = 'user'
            custom.append(formula)

        deleted_set = {str(x) for x in deleted if isinstance(x, str)}
        custom = [f for f in custom if f['id'] not in deleted_set]

        with self._connect() as conn:
            conn.execute('DELETE FROM user_progress WHERE user_id = ?', (self.user_id,))
            conn.execute('DELETE FROM user_favorites WHERE user_id = ?', (self.user_id,))
            conn.execute('DELETE FROM user_formulas WHERE user_id = ?', (self.user_id,))
            for formula_id, item in progress.items():
                conn.execute(
                    'INSERT OR REPLACE INTO user_progress '
                    '(user_id, formula_id, seen, correct, weak, mastered, last_seen) '
                    'VALUES (?, ?, ?, ?, ?, ?, ?)',
                    (self.user_id, formula_id, item['seen'], item['correct'], int(item['weak']),
                     int(item['mastered']), item['last_seen']),
                )
            for formula_id in favorites:
                if isinstance(formula_id, str):
                    conn.execute(
                        'INSERT OR IGNORE INTO user_favorites (user_id, formula_id) '
                        'VALUES (?, ?)',
                        (self.user_id, formula_id),
                    )
            for formula in custom:
                conn.execute(
                    'INSERT OR REPLACE INTO user_formulas '
                    '(user_id, id, data_json, is_deleted) VALUES (?, ?, ?, 0)',
                    (self.user_id, formula['id'], json.dumps(formula, ensure_ascii=False)),
                )
            for formula_id in deleted_set:
                conn.execute(
                    'INSERT INTO user_formulas (user_id, id, data_json, is_deleted) '
                    'VALUES (?, ?, NULL, 1) ON CONFLICT(user_id, id) DO UPDATE SET '
                    'is_deleted = 1, data_json = NULL',
                    (self.user_id, formula_id),
                )
        return raw

    def reset_all(self) -> None:
        try:
            with self._connect() as conn:
                conn.execute('DELETE FROM user_progress WHERE user_id = ?', (self.user_id,))
                conn.execute('DELETE FROM user_favorites WHERE user_id = ?', (self.user_id,))
                conn.execute('DELETE FROM user_formulas WHERE user_id = ?', (self.user_id,))
        except sqlite3.Error as exc:
            log.error('reset_all failed: %s', exc)

    def stats(self) -> dict[str, int]:
        try:
            with self._connect() as conn:
                progress_rows = conn.execute(
                    'SELECT COUNT(*) FROM user_progress WHERE user_id = ?', (self.user_id,)
                ).fetchone()[0]
                favorites_rows = conn.execute(
                    'SELECT COUNT(*) FROM user_favorites WHERE user_id = ?', (self.user_id,)
                ).fetchone()[0]
                custom_rows = conn.execute(
                    'SELECT COUNT(*) FROM user_formulas WHERE user_id = ? AND is_deleted = 0',
                    (self.user_id,),
                ).fetchone()[0]
        except sqlite3.Error as exc:
            log.error('stats failed: %s', exc)
            return {'progress': 0, 'favorites': 0, 'custom': 0}
        return {
            'progress': int(progress_rows),
            'favorites': int(favorites_rows),
            'custom': int(custom_rows),
        }


_storage: Storage | None = None


def get_storage() -> Storage:
    global _storage
    if _storage is None:
        _storage = Storage()
    return _storage


def set_storage(storage: Storage | None) -> None:
    global _storage
    _storage = storage


def seed_formulas() -> list[dict[str, Any]]:
    return list(SEED_FORMULAS)


def get_catalog(storage: Storage | None = None) -> list[dict[str, Any]]:
    storage = storage or get_storage()
    deleted = storage.deleted_ids()
    custom_list = storage.custom_formulas()
    custom = {formula['id']: formula for formula in custom_list}
    merged: list[dict[str, Any]] = []
    used: set[str] = set()
    for seed in SEED_FORMULAS:
        if seed['id'] in deleted:
            continue
        merged.append(custom.get(seed['id']) or seed)
        used.add(seed['id'])
    for formula in custom_list:
        if formula['id'] in used or formula['id'] in deleted:
            continue
        merged.append(formula)
    return merged


# ============================================================================
# 4. FLASHCARD DECK & QUIZ ENGINE
# ============================================================================

ALL = 'all'
WEAK = 'weak'
FAVORITES = 'favorites'
MASTERED = 'mastered'


REVIEW_AFTER_DAYS = 7


def review_priority(item: dict[str, Any] | None, now: float) -> tuple[int, float]:
    """Nhỏ hơn thì ôn trước: hay quên, đã học nhưng lâu chưa ôn, chưa học, vừa ôn xong.

    Trong mỗi nhóm, công thức ôn lần cuối càng lâu càng đứng trước.
    """
    if not item or not item.get('last_seen'):
        return (2, 0.0)
    last_seen = item['last_seen']
    if item.get('weak'):
        return (0, last_seen)
    if now - last_seen >= REVIEW_AFTER_DAYS * 86400:
        return (1, last_seen)
    return (3, last_seen)


def build_deck(
    formulas: list[dict[str, Any]],
    scope: str = ALL,
    *,
    progress: dict[str, dict[str, Any]] | None = None,
    favorites: list[str] | None = None,
    max_cards: int | None = None,
    do_shuffle: bool = True,
    smart: bool = False,
    seed: int | None = None,
) -> list[dict[str, Any]]:
    progress = progress or {}
    favorite_ids = set(favorites or [])
    if scope == ALL:
        deck = list(formulas)
    elif scope == WEAK:
        deck = [f for f in formulas if (progress.get(f['id']) or {}).get('weak')]
    elif scope == FAVORITES:
        deck = [f for f in formulas if f['id'] in favorite_ids]
    elif scope == MASTERED:
        deck = [f for f in formulas if (progress.get(f['id']) or {}).get('mastered')]
    else:
        deck = [f for f in formulas if f['topicId'] == scope]
    if do_shuffle:
        random.Random(seed).shuffle(deck)
    if smart:  # sắp xếp ổn định nên các công thức cùng mức ưu tiên vẫn xáo ngẫu nhiên
        now = time.time()
        deck.sort(key=lambda f: review_priority(progress.get(f['id']), now))
    if max_cards is not None and max_cards > 0:
        deck = deck[:max_cards]
    return deck


def _pick_distractors(
    formula: dict[str, Any], pool: list[dict[str, Any]], rng: random.Random, count: int = 3
) -> list[dict[str, Any]]:
    seen_latex = {formula['latex'].strip()}
    same_topic = [
        c for c in pool
        if c['id'] != formula['id']
        and c['topicId'] == formula['topicId']
        and c['latex'].strip() not in seen_latex
    ]
    others = [
        c for c in pool
        if c['id'] != formula['id'] and c['latex'].strip() not in seen_latex
    ]
    rng.shuffle(same_topic)
    rng.shuffle(others)
    picked: list[dict[str, Any]] = []
    for candidate in same_topic + others:
        key = candidate['latex'].strip()
        if key in seen_latex:
            continue
        seen_latex.add(key)
        picked.append(candidate)
        if len(picked) == count:
            break
    return picked


def _quiz_prompt(formula: dict[str, Any]) -> str:
    statement = (formula.get('statementText') or '').strip()
    return statement or f'Chọn công thức đúng cho: {formula["name"]}'


def build_quiz_questions(
    deck: list[dict[str, Any]], seed: int | None = None,
    pool: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """``pool`` là nguồn lấy đáp án nhiễu, mặc định là chính bộ câu hỏi."""
    pool = deck if pool is None else pool
    if len({f['latex'].strip() for f in pool}) < 4:
        raise ValueError('Quiz cần ít nhất 4 công thức khác nhau.')
    questions: list[dict[str, Any]] = []
    for index, formula in enumerate(deck):
        rng = random.Random(seed + index * 7) if seed is not None else random.Random()
        distractors = _pick_distractors(formula, pool, rng)
        options = [{'latex': formula['latex'], 'correct': True, 'formula_id': formula['id']}] + [
            {'latex': c['latex'], 'correct': False, 'formula_id': c['id']}
            for c in distractors
        ]
        option_rng = random.Random(seed + index * 13) if seed is not None else random.Random()
        option_rng.shuffle(options)
        questions.append({
            'formula_id': formula['id'],
            'prompt': _quiz_prompt(formula),
            'options': options,
            'correct_index': next(i for i, o in enumerate(options) if o['correct']),
            'topic_id': formula['topicId'],
            'name': formula['name'],
            'answer_latex': formula['latex'],
            'chapter_id': formula['chapterId'],
        })
    return questions


QUIZ_COUNTS: dict[int, str] = {10: '10 câu', 20: '20 câu', 0: 'Tất cả'}


class QuizSession:
    def __init__(self, questions: list[dict[str, Any]]) -> None:
        self.questions = questions
        self.index = 0
        self.selected: int | None = None
        self.confirmed = False
        self.score = 0
        self.answered = 0
        self.results: list[bool] = []
        self.history: list[dict[str, Any]] = []

    @property
    def current(self) -> dict[str, Any] | None:
        if 0 <= self.index < len(self.questions):
            return self.questions[self.index]
        return None

    @property
    def finished(self) -> bool:
        return not (0 <= self.index < len(self.questions))

    @property
    def is_correct(self) -> bool:
        q = self.current
        return bool(
            q is not None and self.confirmed and self.selected is not None
            and self.selected == q['correct_index']
        )

    def select(self, option_index: int) -> None:
        q = self.current
        if self.confirmed or q is None:
            return
        if 0 <= option_index < len(q['options']):
            self.selected = option_index

    def confirm(self) -> bool | None:
        q = self.current
        if q is None or self.confirmed or self.selected is None:
            return None
        correct = self.selected == q['correct_index']
        self.confirmed = True
        self.answered += 1
        self.results.append(correct)
        if correct:
            self.score += 1
        self.history.append({
            'question': q,
            'selected': self.selected,
            'correct': correct,
        })
        return correct

    def next_question(self) -> None:
        if not self.confirmed:
            return
        self.index += 1
        self.selected = None
        self.confirmed = False

    def percent(self) -> int:
        if self.answered == 0:
            return 0
        return round(100 * self.score / self.answered)


# ============================================================================
# 5. UI SHELL — FONTS, KATEX, DARK THEME, NAVBAR, MATH HELPERS
# ============================================================================

KATEX_VERSION = '0.16.11'

_HEAD = f"""
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@{KATEX_VERSION}/dist/katex.min.css">
<script defer src="https://cdn.jsdelivr.net/npm/katex@{KATEX_VERSION}/dist/katex.min.js"></script>
<script defer src="https://cdn.jsdelivr.net/npm/katex@{KATEX_VERSION}/dist/contrib/auto-render.min.js"></script>
<script>
(function () {{
  const KATEX_OPTIONS = {{
    throwOnError: false,
    strict: false,
    trust: false,
    macros: {{
      '\\\\dd': '\\\\mathrm{{d}}',
      '\\\\ddx': '\\\\,\\\\mathrm{{d}}x',
      '\\\\ddy': '\\\\,\\\\mathrm{{d}}y',
      '\\\\ddt': '\\\\,\\\\mathrm{{d}}t',
      '\\\\R': '\\\\mathbb{{R}}',
      '\\\\C': '\\\\mathbb{{C}}',
      '\\\\N': '\\\\mathbb{{N}}',
      '\\\\Z': '\\\\mathbb{{Z}}',
      '\\\\Q': '\\\\mathbb{{Q}}'
    }},
    delimiters: [
      {{left: '$$', right: '$$', display: true}},
      {{left: '\\\\[', right: '\\\\]', display: true}},
      {{left: '\\\\(', right: '\\\\)', display: false}},
      {{left: '$', right: '$', display: false}}
    ]
  }};

  function isMathNode(node) {{
    return node && node.nodeType === 1 && node.classList &&
      node.classList.contains('calchub-math') && !node.dataset.chRendered;
  }}

  function renderNode(node) {{
    if (!window.renderMathInElement) return;
    try {{
      window.renderMathInElement(node, KATEX_OPTIONS);
    }} catch (err) {{
      console.warn('[CalcHub] KaTeX render failed', err);
    }}
    node.dataset.chRendered = '1';
  }}

  // Công thức tự xuống dòng ở dấu quan hệ; phần nào vẫn rộng hơn khung thì thu nhỏ chữ.
  const FIT = '.ch-fit, .calchub-block';
  const MIN_SCALE = 0.6;
  const fitWidths = new WeakMap();

  function fit(node) {{
    node.style.fontSize = '';
    const base = parseFloat(getComputedStyle(node).fontSize);
    let scale = 1;
    for (let i = 0; i < 4 && node.clientWidth && node.scrollWidth > node.clientWidth + 1 && scale > MIN_SCALE; i++) {{
      scale = Math.max(MIN_SCALE, scale * node.clientWidth / node.scrollWidth * 0.99);
      node.style.fontSize = (base * scale) + 'px';
    }}
  }}

  const fitObserver = new ResizeObserver(function (entries) {{
    for (const entry of entries) {{
      const width = entry.target.clientWidth;
      if (fitWidths.get(entry.target) === width) continue;
      fitWidths.set(entry.target, width);
      fit(entry.target);
    }}
  }});

  function watchFit(root) {{
    if (root.nodeType !== 1) return;
    const outer = root.closest(FIT);
    if (outer) {{ fitObserver.observe(outer); if (fitWidths.has(outer)) fit(outer); }}
    root.querySelectorAll(FIT).forEach(function (node) {{ fitObserver.observe(node); }});
  }}

  if (document.fonts && document.fonts.addEventListener) {{
    document.fonts.addEventListener('loadingdone', function () {{
      document.querySelectorAll(FIT).forEach(fit);
    }});
  }}

  // Màn hình nhỏ: chi tiết công thức mở đè lên danh sách, nút Back của máy sẽ đóng lại.
  window.chOpenDetail = function () {{
    if (!window.matchMedia('(max-width: 999px)').matches) return;
    if (!document.body.dataset.detail) history.pushState({{chDetail: true}}, '');
    document.body.dataset.detail = '1';
    const panel = document.querySelector('.lib-detail');
    if (panel) panel.scrollTop = 0;
  }};
  window.chCloseDetail = function () {{
    if (document.body.dataset.detail) history.back();
  }};
  window.addEventListener('popstate', function () {{ delete document.body.dataset.detail; }});
  window.chToggleTree = function (open) {{
    const show = open === undefined ? !document.body.dataset.tree : open;
    if (show) document.body.dataset.tree = '1'; else delete document.body.dataset.tree;
  }};

  function sweep(root) {{
    if (!root) return;
    if (root.nodeType === 1 && isMathNode(root)) renderNode(root);
    if (root.querySelectorAll) {{
      root.querySelectorAll('.calchub-math:not([data-ch-rendered])').forEach(renderNode);
      watchFit(root);
    }}
  }}

  function boot() {{
    sweep(document.body);
    const observer = new MutationObserver(function (mutations) {{
      for (const mutation of mutations) {{
        for (const added of mutation.addedNodes) {{
          if (added.nodeType === 1) sweep(added);
        }}
      }}
    }});
    observer.observe(document.body, {{childList: true, subtree: true}});
  }}

  if (document.readyState === 'loading') {{
    document.addEventListener('DOMContentLoaded', boot);
  }} else {{
    boot();
  }}
  window.addEventListener('load', function () {{ sweep(document.body); }});
}})();
</script>
<style>
  :root {{
    --nav-h: 64px;
    --ch-bg: #0B0F17;
    --ch-card: #151B26;
    --ch-border: rgba(255, 255, 255, 0.10);
    --ch-cyan: #22D3EE;
    --ch-orange: #FB923C;
    --ch-text: #E6EDF7;
    --ch-muted: #94A3B8;
    --ch-faint: #8C9BB0;
  }}
  html, body, .q-page, .nicegui-content {{
    background: var(--ch-bg) !important;
    color: var(--ch-text);
    font-family: 'Be Vietnam Pro', ui-sans-serif, system-ui, -apple-system, sans-serif;
  }}
  .nicegui-content {{
    padding: 0 !important; gap: 0 !important;
    background: radial-gradient(1100px 460px at 50% -120px, rgba(34, 211, 238, .08), transparent 70%), var(--ch-bg) !important;
  }}
  /* Quasar cho .flex tự xuống dòng; ở đây chỉ xuống dòng khi có flex-wrap. */
  .flex:not(.flex-wrap) {{ flex-wrap: nowrap; }}
  .q-btn {{ border-radius: 10px; transition: filter .15s ease, background .15s ease; }}
  .q-btn:hover {{ filter: brightness(1.1); }}
  .q-btn.q-btn--dense {{ padding: 5px 12px; }}
  .q-btn:focus-visible, .ch-nav-link:focus-visible {{ outline: 2px solid var(--ch-cyan); outline-offset: 2px; }}
  .q-field--outlined .q-field__control {{ border-radius: 10px; }}
  .q-field--outlined .q-field__control:before {{ border-color: rgba(255, 255, 255, .14) !important; }}
  .q-field--outlined .q-field__control:hover:before {{ border-color: rgba(34, 211, 238, .45) !important; }}
  .q-field--outlined.q-field--focused .q-field__control:after {{ border-color: var(--ch-cyan) !important; border-width: 1.5px; }}
  .q-field--focused .q-field__label {{ color: #67E8F9 !important; }}
  .q-menu {{ background: #151B26 !important; border: 1px solid var(--ch-border); border-radius: 12px; }}
  .q-expansion-item .q-item {{ border-radius: 10px; background: rgba(34, 211, 238, .07); }}
  .q-expansion-item .q-focus-helper {{ display: none; }}
  body {{ overflow-x: hidden; }}
  .q-header {{ background: #0B0F17 !important; border-bottom: 1px solid var(--ch-border); }}
  .q-field--dark .q-field__control, .q-field--dark .q-field__native {{ color: var(--ch-text); }}
  .ch-card {{
    background: linear-gradient(180deg, #18202D, #141A25);
    border: 1px solid var(--ch-border);
    border-radius: 16px;
  }}
  .ch-icon {{
    display: flex; align-items: center; justify-content: center; flex-shrink: 0;
    width: 46px; height: 46px; border-radius: 13px; font-size: 22px; line-height: 1;
  }}
  .ch-card-hover {{ transition: border-color .16s ease, box-shadow .16s ease, transform .16s ease; }}
  .ch-card-hover:hover {{
    border-color: rgba(34, 211, 238, .45);
    box-shadow: 0 0 0 1px rgba(34, 211, 238, .12), 0 10px 32px rgba(0, 0, 0, .38);
    transform: translateY(-2px);
  }}
  .ch-chip {{
    display: inline-flex; align-items: center; gap: 4px;
    border: 1px solid var(--ch-border); border-radius: 999px;
    padding: 2px 8px; font-size: 10px; color: var(--ch-muted);
    background: rgba(255, 255, 255, .03);
  }}
  .ch-scroll {{ scrollbar-width: thin; scrollbar-color: #2b3648 transparent; }}
  .ch-scroll::-webkit-scrollbar {{ width: 8px; height: 8px; }}
  .ch-scroll::-webkit-scrollbar-thumb {{ background: #2b3648; border-radius: 8px; }}
  .ch-scroll::-webkit-scrollbar-track {{ background: transparent; }}
  .calchub-math {{ max-width: 100%; }}
  .calchub-block {{ display: block; width: 100%; overflow-x: auto; overflow-y: visible; }}
  .calchub-block .katex-display {{ margin: .3em 0; }}
  .calchub-block::-webkit-scrollbar {{ height: 6px; }}
  .ch-answer {{ width: 100%; min-width: 0; text-align: left; overflow-x: auto; overflow-y: visible; }}
  .ch-answer .katex-display {{ text-align: left; }}
  .katex-display {{ max-width: 100%; }}
  .katex-display > .katex {{ white-space: normal; }}
  .ch-parts {{ display: inline-flex; flex-wrap: wrap; align-items: center; gap: 4px 1.8em; max-width: 100%; }}
  .ch-parts > .calchub-math {{ min-width: 0; }}
  .ch-parts.calchub-block {{ display: flex; justify-content: center; gap: 10px 2.2em; padding: .4em 0; }}
  .ch-fit {{ width: 100%; min-width: 0; overflow-x: auto; overflow-y: hidden; padding: 4px 0; line-height: 1.9; }}
  .katex {{ font-size: 1.02em; }}
  /* Vietnamese text inside \\text{{...}} should use the Vietnamese UI font,
     not KaTeX_Main (which lacks precomposed Vietnamese glyphs). */
  .katex .mord.text, .katex .mord.text *, .katex .text {{ font-family: 'Be Vietnam Pro', ui-sans-serif, sans-serif !important; }}
  .katex-error {{ color: var(--ch-orange) !important; }}
  code, pre, .ch-mono, textarea.ch-mono {{ font-family: 'JetBrains Mono', ui-monospace, monospace; }}
  a {{ color: inherit; text-decoration: none; }}
  .ch-kw {{
    display: inline-flex; align-items: center; gap: 4px; cursor: pointer;
    border: 1px solid rgba(34, 211, 238, .28); border-radius: 999px;
    padding: 4px 10px; font-size: 11.5px; color: #67E8F9;
    background: rgba(34, 211, 238, .07); transition: all .14s ease; white-space: nowrap;
    font-family: 'Be Vietnam Pro', sans-serif;
  }}
  .ch-kw:hover {{ background: rgba(34, 211, 238, .16); border-color: rgba(34, 211, 238, .55); }}
  .ch-suggest {{
    background: #121926; border: 1px solid rgba(34, 211, 238, .28);
    border-radius: 10px; overflow: hidden; box-shadow: 0 14px 34px rgba(0, 0, 0, .45);
  }}
  .ch-suggest-item {{
    display: flex; flex-direction: column; gap: 2px; padding: 8px 11px;
    cursor: pointer; border-bottom: 1px solid rgba(255, 255, 255, .05);
    transition: background .12s ease;
  }}
  .ch-suggest-item:last-child {{ border-bottom: none; }}
  .ch-suggest-item:hover {{ background: rgba(34, 211, 238, .10); }}
  .ch-nav {{
    position: sticky; top: 0; z-index: 40; width: 100%; height: var(--nav-h); padding: 0 20px;
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
    background: rgba(11, 15, 23, .86); backdrop-filter: blur(12px);
    border-bottom: 1px solid rgba(255, 255, 255, .10);
  }}
  .ch-links, .ch-account {{ display: flex; align-items: center; gap: 2px; }}
  .ch-links {{ margin-left: auto; }}
  .ch-subjects {{ margin-left: auto; }}
  .ch-nav-link {{
    display: flex; align-items: center; gap: 4px;
    cursor: pointer; padding: 6px 10px; border-radius: 8px; font-size: 12.5px;
    color: #94A3B8; transition: all .14s ease; white-space: nowrap;
  }}
  .ch-nav-link:hover {{ color: #E6EDF7; background: rgba(255, 255, 255, .05); }}
  .ch-nav-link.active {{ color: #22D3EE; background: rgba(34, 211, 238, .10); }}
  .ch-subjects {{
    display: flex; gap: 2px; padding: 3px; border-radius: 12px; flex-shrink: 0;
    border: 1px solid var(--ch-border); background: rgba(255, 255, 255, .03);
  }}
  .ch-subject {{
    display: flex; align-items: center; justify-content: center; gap: 5px;
    cursor: pointer; padding: 5px 11px; border-radius: 9px; font-size: 12.5px; font-weight: 600;
    color: #94A3B8; white-space: nowrap; transition: all .14s ease;
  }}
  .ch-subject:hover {{ color: #E6EDF7; }}
  .ch-subject.active {{ color: #04121A; background: #22D3EE; }}
  .qz-question {{
    position: relative; overflow: hidden; border-radius: 18px; padding: 24px 26px;
    border: 1px solid rgba(34, 211, 238, .20);
    background: linear-gradient(135deg, rgba(34, 211, 238, .10), rgba(251, 146, 60, .06)), #151B26;
    box-shadow: 0 18px 44px rgba(0, 0, 0, .28);
  }}
  .qz-stat {{
    display: inline-flex; align-items: center; border-radius: 999px; padding: 4px 11px;
    font-size: 11.5px; font-weight: 600; border: 1px solid var(--ch-border);
    background: rgba(255, 255, 255, .03);
  }}
  .qz-option {{
    display: flex; align-items: center; gap: 14px; width: 100%; min-width: 0;
    padding: 15px 16px; border-radius: 14px; background: #131925;
    border: 1px solid var(--ch-border);
    transition: border-color .16s ease, background .16s ease, transform .16s ease, opacity .16s ease;
  }}
  .qz-option.open {{ cursor: pointer; }}
  .qz-option.open:hover {{
    border-color: rgba(34, 211, 238, .55); background: rgba(34, 211, 238, .07);
    transform: translateY(-1px);
  }}
  .qz-badge {{
    display: flex; align-items: center; justify-content: center; flex-shrink: 0;
    width: 30px; height: 30px; border-radius: 9px; font-size: 13px; font-weight: 700;
    color: var(--ch-muted); background: rgba(255, 255, 255, .06);
  }}
  .qz-option.right {{ border-color: rgba(34, 197, 94, .65); background: rgba(34, 197, 94, .10); }}
  .qz-option.right .qz-badge {{ background: #22C55E; color: #04120A; }}
  .qz-option.wrong {{ border-color: rgba(239, 68, 68, .65); background: rgba(239, 68, 68, .10); }}
  .qz-option.wrong .qz-badge {{ background: #EF4444; color: #FFFFFF; }}
  .qz-option.dim {{ opacity: .45; }}
  .qz-feedback {{
    width: 100%; min-width: 0; border-radius: 18px; padding: 20px 22px; background: #151B26;
    border: 1px solid; animation: qz-in .22s ease-out;
    scroll-margin-top: calc(var(--nav-h) + 16px); scroll-margin-bottom: 84px;
  }}
  .qz-panel {{ border-radius: 12px; padding: 12px 14px; min-width: 0; width: 100%; border: 1px solid; }}
  .qz-panel.good {{ background: rgba(34, 197, 94, .07); border-color: rgba(34, 197, 94, .32); }}
  .qz-panel.bad {{ background: rgba(239, 68, 68, .07); border-color: rgba(239, 68, 68, .32); }}
  .qz-actions {{
    position: sticky; bottom: var(--tab-h, 0px); z-index: 10; padding: 14px 0;
    background: linear-gradient(to top, #0B0F17 72%, transparent);
  }}
  .lib-grid {{
    display: grid; grid-template-columns: 256px minmax(0, 1fr) 440px;
    height: calc(100vh - var(--nav-h)); overflow: hidden; background: #0B0F17; width: 100%;
  }}
  .lib-side {{
    display: flex; flex-direction: column; min-height: 0; overflow-y: auto;
    border-right: 1px solid rgba(255, 255, 255, .10);
  }}
  .lib-mid {{ min-width: 0; min-height: 0; overflow-y: auto; padding: 22px 24px 48px; }}
  .lib-detail {{
    min-width: 0; min-height: 0; overflow-y: auto; padding: 20px 20px 48px;
    border-left: 1px solid rgba(255, 255, 255, .10);
  }}
  .lib-cards {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; width: 100%; }}
  .q-btn.lib-small-only {{ display: none; }}

  /* Màn hình vừa: thanh đầu trang hai hàng, thư viện vẫn ba cột nhưng hẹp hơn */
  @media (max-width: 1239px) {{
    :root {{ --nav-h: 106px; }}
    .ch-nav {{ flex-wrap: wrap; align-content: center; gap: 6px 10px; }}
    .ch-nav > :first-child {{ order: 1; flex: 1 0 calc(100% - 320px); }}
    .ch-account {{ order: 2; margin-left: auto; }}
    .ch-subjects {{ order: 3; margin-left: 0; }}
    .ch-links {{ order: 4; }}
    .lib-grid {{ grid-template-columns: 220px minmax(0, 1fr) 360px; }}
    .lib-cards {{ grid-template-columns: minmax(0, 1fr); }}
  }}
  /* Máy tính bảng và điện thoại: một cột, chi tiết mở đè lên danh sách */
  @media (max-width: 999px) {{
    html {{ overflow: hidden auto !important; }}
    body {{ overflow: visible !important; }}
    .lib-grid {{ display: block; height: auto; overflow: visible; }}
    .lib-side {{ border-right: none; overflow: visible; }}
    .lib-mid {{ overflow: visible; padding: 8px 16px 40px; }}
    .lib-cards {{ grid-template-columns: repeat(auto-fill, minmax(min(100%, 320px), 1fr)); }}
    .lib-quick, .lib-tree {{ display: none; }}
    body[data-tree] .lib-tree {{ display: block; }}
    .lib-detail {{ display: none; }}
    body[data-detail] {{ overflow: hidden !important; }}
    body[data-detail] .lib-detail {{
      display: block; position: fixed; inset: 0; z-index: 60; background: #0B0F17;
      border: none; overscroll-behavior: contain; padding: 0 16px 40px;
    }}
    .q-btn.lib-small-only {{ display: inline-flex; }}
    .q-btn.lib-back {{ position: sticky; top: 10px; z-index: 2; margin: 10px 0 14px; background: #151B26 !important; }}
  }}
  /* Điện thoại: các mục chính nằm ở thanh dưới cùng */
  @media (max-width: 767px) {{
    :root {{ --nav-h: 98px; --tab-h: calc(58px + env(safe-area-inset-bottom)); }}
    .nicegui-content {{ padding-bottom: var(--tab-h) !important; }}
    .nicegui-content .px-6 {{ padding-left: 16px; padding-right: 16px; }}
    .ch-nav {{ padding: 0 12px; backdrop-filter: none; background: #0B0F17; }}
    .ch-subjects {{ width: 100%; }}
    .ch-subject {{ flex: 1; padding: 6px 4px; font-size: 12px; }}
    .ch-subject-icon {{ display: none; }}
    .ch-links {{
      position: fixed; left: 0; right: 0; bottom: 0; height: var(--tab-h); z-index: 45;
      padding: 0 4px env(safe-area-inset-bottom); justify-content: space-around;
      background: #0F1520; border-top: 1px solid rgba(255, 255, 255, .12);
    }}
    .ch-links .ch-nav-link {{ flex: 1; flex-direction: column; gap: 1px; padding: 6px 2px; font-size: 10.5px; }}
    .ch-nav-icon {{ font-size: 17px; line-height: 1.2; }}
    .ch-kbd {{ display: none; }}
    .qz-question {{ padding: 18px; }}
    .qz-option {{ padding: 13px 12px; gap: 11px; }}
    .qz-feedback {{ padding: 16px 14px; scroll-margin-bottom: 150px; }}
    .q-notifications__list--bottom {{ margin-bottom: 64px; }}
  }}
  @keyframes qz-in {{ from {{ opacity: 0; transform: translateY(8px); }} to {{ opacity: 1; transform: none; }} }}
  @media (prefers-reduced-motion: reduce) {{
    .qz-feedback {{ animation: none; }}
    .qz-option, .qz-option.open:hover, .ch-card-hover, .ch-card-hover:hover {{ transition: none; transform: none; }}
  }}
</style>
"""


def inject_assets() -> None:
    ui.add_head_html(_HEAD, shared=True)
    try:
        ui.dark_mode().enable()
    except Exception:  # pragma: no cover
        pass


def set_body_scroll(locked: bool) -> None:
    # Chỉ <html> được cuộn; nếu cả <body> cũng cuộn thì position:sticky mất tác dụng.
    try:
        ui.query('html').style('overflow:hidden' if locked else 'overflow:hidden auto')
        ui.query('body').style('overflow:hidden' if locked else 'overflow:visible')
        if locked:
            ui.run_javascript('window.scrollTo(0, 0)')
    except Exception:  # pragma: no cover
        pass


def safe_html(content: str, tag: str = 'div'):
    try:
        return ui.html(content, sanitize=False, tag=tag)
    except TypeError:
        return ui.html(content, tag=tag)


def parse_rich(text: str) -> list[tuple[str, str]]:
    """Split rich text into ('text'|'inline'|'block', value) segments."""
    segments: list[tuple[str, str]] = []
    buffer: list[str] = []
    index = 0

    def flush() -> None:
        if buffer:
            segments.append(('text', ''.join(buffer)))
            buffer.clear()

    while index < len(text):
        if text[index] == '\\' and index + 1 < len(text) and text[index + 1] == '$':
            buffer.append('$')
            index += 2
            continue
        if text.startswith('$$', index):
            end = text.find('$$', index + 2)
            if end == -1:
                buffer.append('$$')
                index += 2
                continue
            flush()
            segments.append(('block', text[index + 2:end]))
            index = end + 2
            continue
        if text[index] == '$':
            end = text.find('$', index + 1)
            if end == -1:
                buffer.append('$')
                index += 1
                continue
            flush()
            segments.append(('inline', text[index + 1:end]))
            index = end + 1
            continue
        buffer.append(text[index])
        index += 1
    flush()
    return segments


def _math_span(latex: str, display_mode: bool) -> str:
    escaped = html_lib.escape(latex, quote=False)
    if display_mode:
        return (
            '<span class="calchub-math calchub-block" '
            f'aria-label="{html_lib.escape(latex, quote=True)}">\\[{escaped}\\]</span>'
        )
    return (
        '<span class="calchub-math calchub-inline" '
        f'aria-label="{html_lib.escape(latex, quote=True)}">\\({escaped}\\)</span>'
    )


def split_latex(latex: str) -> list[str]:
    """Tách công thức ở \\quad, \\qquad ngoài cùng để mỗi vế xuống dòng nguyên vẹn."""
    parts, start, depth = [], 0, 0
    for match in re.finditer(r'\\(?:begin|end|left|right|qquad|quad)(?![A-Za-z])|\\.|[{}]', latex):
        token = match.group()
        if token in ('{', r'\begin', r'\left'):
            depth += 1
        elif token in ('}', r'\end', r'\right'):
            depth -= 1
        elif token in (r'\quad', r'\qquad') and depth == 0:
            parts.append(latex[start:match.start()])
            start = match.end()
    parts.append(latex[start:])
    return [part.strip() for part in parts if re.sub(r'\\[ ,;:]', '', part).strip()]


def math_html(latex: str, display_mode: bool) -> str:
    parts = split_latex(latex)
    if len(parts) < 2:
        return _math_span(latex, display_mode)
    prefix = r'\displaystyle ' if display_mode else ''
    kind = 'ch-parts calchub-block' if display_mode else 'ch-parts'
    return (
        f'<span class="{kind}" aria-label="{html_lib.escape(latex, quote=True)}">'
        + ''.join(_math_span(prefix + part, False) for part in parts) + '</span>'
    )


def render_latex(latex: str, display_mode: bool = False):
    latex = (latex or '').strip()
    if not latex:
        return safe_html('<span class="text-slate-500 italic">—</span>', tag='span')
    return safe_html(math_html(latex, display_mode), tag='span')


def render_latex_html(latex: str, display_mode: bool = False) -> str:
    latex = (latex or '').strip()
    return math_html(latex, display_mode) if latex else ''


def render_rich_math(text: str):
    pieces: list[str] = []
    for kind, value in parse_rich(text or ''):
        if kind == 'text':
            escaped = html_lib.escape(value, quote=False).replace('\n', '<br>')
            pieces.append(f'<span class="whitespace-pre-wrap">{escaped}</span>')
        else:
            pieces.append(_math_span(value.strip(), display_mode=(kind == 'block')))
    return safe_html(''.join(pieces), tag='span')


def _answer_is_rich(answer: str) -> bool:
    return '$' in answer or bool(re.search(r'[À-ỹ]', answer))


def copy_text(text: str, message: str = 'Đã copy LaTeX') -> None:
    try:
        ui.clipboard.write(text)
        ui.notify(message, type='positive')
    except Exception as exc:  # pragma: no cover
        ui.notify(f'Không copy được: {exc}', type='negative')


def plain_button(text: str = '', **kwargs):
    """ui.button không gán màu 'primary', để màu đặt trong .style() có tác dụng."""
    return ui.button(text, color=None, **kwargs)


def add_button(label: str, on_click, *, style: str = '', props: str = 'unelevated no-caps dense',
               classes: str = 'text-[12px]'):
    return plain_button(label, on_click=on_click).props(props).classes(classes).style(style)


def go(url: str):
    ui.navigate.to(url)


def current_user() -> dict[str, str] | None:
    """Tài khoản đang đăng nhập ở trình duyệt này."""
    user = get_storage().get_user(app.storage.user.get('user_id'))
    if user and hmac.compare_digest(user['tag'], app.storage.user.get('session_tag') or ''):
        return user
    return None


def sign_in(user: dict[str, str]) -> None:
    app.storage.user.update({'user_id': user['id'], 'session_tag': user['tag']})


def user_storage() -> Storage:
    user = current_user()
    return get_storage().for_user(user['id'] if user else None)


def current_subject() -> dict[str, Any]:
    """Môn đang chọn ở trình duyệt này. Link tới một công thức hay chương sẽ mở đúng môn đó."""
    params = query_params()
    topic_id = params.get('topic') or params.get('scope') or ''
    if params.get('formula'):
        for formula in get_catalog(user_storage()):
            if formula['id'] == params['formula']:
                topic_id = formula['topicId']
                break
    if topic_id in CHAPTER_BY_ID:
        app.storage.user['subject'] = subject_of(topic_id)
    return SUBJECT_BY_ID.get(app.storage.user.get('subject'), SUBJECTS[0])


def subject_chapters(subject: dict[str, Any]) -> list[dict[str, Any]]:
    return [CHAPTER_BY_ID[topic_id] for topic_id in subject['topics']]


def subject_catalog(storage: Storage, subject: dict[str, Any]) -> list[dict[str, Any]]:
    return [f for f in get_catalog(storage) if subject_of(f['topicId']) == subject['id']]


def switch_subject(subject_id: str, path: str) -> None:
    app.storage.user['subject'] = subject_id
    go(path)


def safe_next(target: str | None) -> str:
    """Chỉ cho chuyển tiếp tới trang trong CalcHub, tránh bị dẫn sang web khác."""
    target = target or ''
    if (
        not target.startswith('/') or target.startswith('//') or '\\' in target
        or any(ord(ch) < 32 for ch in target)
        or target.split('?', 1)[0] in {'/login', '/register'}
    ):
        return '/library'
    return target


def login_required(page):
    @functools.wraps(page)
    def wrapper():
        if current_user() is None:
            url = context.client.request.url
            target = url.path + (f'?{url.query}' if url.query else '')
            return RedirectResponse(f"/login?next={quote(target, safe='')}")
        return page()
    return wrapper


def logout() -> None:
    app.storage.user.pop('user_id', None)
    app.storage.user.pop('session_tag', None)
    go('/login')


LOGIN_MAX_FAILURES = 5
LOGIN_LOCK_SECONDS = 60.0
_login_attempts: dict[str, list[float]] = {}


def reserve_login_attempt(username: str) -> bool:
    """Ghi nhận một lần thử; False nếu tên này vừa thử sai quá nhiều lần."""
    now = time.monotonic()
    for key, times in list(_login_attempts.items()):
        if now - times[-1] >= LOGIN_LOCK_SECONDS:
            del _login_attempts[key]
    times = _login_attempts.setdefault(username_key(username), [])
    if len(times) >= LOGIN_MAX_FAILURES:
        return False
    times.append(now)
    return True


# Đóng ô chọn thì bỏ focus khỏi nó, nếu không phím tắt 1–4, Space, Enter không chạy
BLUR_JS = '() => setTimeout(() => document.activeElement && document.activeElement.blur(), 60)'


def navbar(active: str = '') -> None:
    links = [
        ('library', '📚 Thư viện', '/library'),
        ('saved', '★ Kho lưu trữ', '/saved'),
        ('flashcard', '🃏 Flashcard', '/review/flashcard'),
        ('quiz', '🎯 Quiz', '/review/quiz'),
        ('admin', '⚙️ Quản trị', '/admin'),
    ]
    with ui.element('div').classes('ch-nav'):
        with ui.element('div').classes('flex items-center gap-2.5 cursor-pointer').on(
            'click', lambda: go('/')
        ):
            ui.label('∫').classes('text-xl font-extrabold').style(
                'color:#22D3EE;line-height:1;'
            )
            ui.label('CalcHub').classes('text-[16px] font-extrabold tracking-tight').style(
                'color:#F1F5F9'
            )

        subject = current_subject()
        # Trang đăng nhập giữ ?next=..., các trang khác mở lại với môn mới
        here = {key: url for key, _, url in links}.get(active, '/')
        if active not in {'login', 'register'}:
            with ui.element('div').classes('ch-subjects'):
                for item in SUBJECTS:
                    with ui.element('div').classes(
                        'ch-subject' + (' active' if item['id'] == subject['id'] else '')
                    ).on('click', lambda _, sid=item['id']: switch_subject(sid, here)):
                        ui.label(item['icon']).classes('ch-subject-icon')
                        ui.label(item['name'])

        with ui.element('div').classes('ch-links'):
            for key, label, path in links:
                icon, text = label.split(' ', 1)
                with ui.element('div').classes(
                    'ch-nav-link' + (' active' if active == key else '')
                ).on('click', lambda _, target=path: go(target)):
                    ui.label(icon).classes('ch-nav-icon')
                    ui.label(text)
        with ui.element('div').classes('ch-account'):
            user = current_user()
            if user:
                ui.label(f"👤 {user['username']}").classes(
                    'ch-nav-link truncate font-semibold' + (' active' if active == 'account' else '')
                ).style('color:#67E8F9;max-width:130px').tooltip('Tài khoản & đổi mật khẩu').on(
                    'click', lambda: go('/account')
                )
                ui.label('Đăng xuất').classes('ch-nav-link').on('click', lambda: logout())
            else:
                ui.label('Đăng nhập').classes(
                    'ch-nav-link' + (' active' if active == 'login' else '')
                ).on('click', lambda: go('/login'))
                ui.label('Đăng ký').classes(
                    'ch-nav-link' + (' active' if active == 'register' else '')
                ).on('click', lambda: go('/register'))


def formula_card_html(formula: dict[str, Any], *, selected: bool = False, icon_buttons: str = '') -> str:
    """Not used directly; cards are built as elements for click handlers."""
    raise NotImplementedError


def render_formula_card(formula: dict[str, Any], *, selected: bool = False) -> Any:
    chapter = CHAPTER_BY_ID.get(formula['topicId'])
    section = section_name(formula['chapterId'])
    with ui.element('div').classes(
        'ch-card ch-card-hover p-4 cursor-pointer w-full min-w-0 flex flex-col gap-2'
    ) as card:
        if selected:
            card.style(
                'border-color:rgba(34,211,238,.62);'
                'box-shadow:0 0 0 1px rgba(34,211,238,.18),0 10px 34px rgba(0,0,0,.35);'
            )
        with ui.element('div').classes('flex items-center justify-between gap-2'):
            ui.label(
                f"{chapter['icon'] if chapter else ''} {section}"
            ).classes('text-[11px] font-medium truncate min-w-0').style(
                f"color:{CHAPTER_ACCENTS.get(formula['topicId'], '#8C9BB0')}"
            )
            with ui.element('div').classes('flex items-center gap-1 shrink-0'):
                if formula.get('source') == 'user':
                    ui.label('của bạn').classes('ch-chip').style(
                        'color:#FB923C;border-color:rgba(251,146,60,.35)'
                    )
        ui.label(formula['name']).classes('text-[13.5px] font-semibold leading-snug').style(
            'color:#E6EDF7'
        )
        with ui.element('div').classes('ch-fit ch-scroll').style('color:#A9B6C8'):
            render_latex(formula['latex'])
    return card


def render_conditions(formula: dict[str, Any]) -> None:
    if formula.get('conditions'):
        ui.label('ĐIỀU KIỆN ÁP DỤNG').classes(
            'mt-5 text-[10px] font-semibold uppercase tracking-[0.14em]'
        ).style('color:#8C9BB0')
        with ui.element('div').classes('mt-1.5 flex flex-col gap-1'):
            for condition in formula['conditions']:
                with ui.element('div').classes('flex gap-2 text-[12.5px] leading-relaxed'):
                    ui.label('•').style('color:#22D3EE')
                    with ui.element('div').classes('min-w-0'):
                        render_rich_math(condition)


def render_symbols(formula: dict[str, Any]) -> None:
    if formula.get('symbols'):
        ui.label('KÝ HIỆU').classes(
            'mt-5 text-[10px] font-semibold uppercase tracking-[0.14em]'
        ).style('color:#8C9BB0')
        with ui.element('div').classes('mt-1.5 flex flex-col gap-1.5'):
            for symbol in formula['symbols']:
                with ui.element('div').classes('flex items-start gap-2'):
                    with ui.element('div').classes('w-24 shrink-0 overflow-x-auto ch-scroll'):
                        render_latex(symbol['symbol'])
                    with ui.element('div').classes('flex-1 min-w-0 text-[12.5px]').style(
                        'color:#A9B6C8'
                    ):
                        render_rich_math(symbol['meaning'])


def render_example(example: dict[str, Any], title: str) -> None:
    with ui.element('div').classes('ch-card mt-4 p-4 w-full min-w-0'):
        ui.label(title).classes(
            'text-[10px] font-semibold uppercase tracking-[0.14em]'
        ).style('color:#8C9BB0')
        with ui.element('div').classes('mt-1.5 text-[13px] leading-relaxed w-full min-w-0'):
            render_rich_math(example.get('problemLatex', ''))

        steps = example.get('stepsLatex') or []
        if steps:
            ui.label('LỜI GIẢI').classes(
                'mt-3 text-[10px] font-semibold uppercase tracking-[0.14em]'
            ).style('color:#8C9BB0')
            with ui.element('div').classes('mt-1 flex flex-col gap-1'):
                for step_index, step in enumerate(steps, start=1):
                    with ui.element('div').classes('flex gap-2 text-[12.5px] leading-relaxed'):
                        ui.label(f'{step_index}.').style('color:rgba(34,211,238,.8)')
                        with ui.element('div').classes('flex-1 min-w-0'):
                            render_rich_math(step)

        ui.label('ĐÁP ÁN').classes(
            'mt-3 text-[10px] font-semibold uppercase tracking-[0.14em]'
        ).style('color:rgba(34,211,238,.85)')
        with ui.element('div').classes(
            'ch-answer mt-1 w-full min-w-0 text-left overflow-x-auto ch-scroll'
        ):
            answer = example.get('answerLatex', '')
            if _answer_is_rich(answer):
                with ui.element('div').classes(
                    'text-[13px] leading-relaxed text-left w-full min-w-0'
                ):
                    render_rich_math(answer)
            else:
                render_latex(answer, display_mode=True)


def render_detail(formula: dict[str, Any] | None, storage: Storage, *, badge_refresh=None,
                  on_favorite_changed=None) -> None:
    """Right-hand detail panel shared by library and saved pages."""
    if formula is None:
        ui.label('Chọn một công thức để xem chi tiết.').classes('text-[13px] italic').style(
            'color:#8C9BB0'
        )
        return
    chapter = CHAPTER_BY_ID.get(formula['topicId'])

    with ui.element('div').classes('flex items-start justify-between gap-3'):
        with ui.element('div').classes('min-w-0'):
            ui.label(formula['name']).classes('text-[17px] font-bold leading-snug').style(
                'color:#F1F5F9'
            )
            ui.label(
                f"{chapter['icon'] if chapter else ''} {topic_name(formula['topicId'])} · "
                f"{section_name(formula['chapterId'])}"
            ).classes('mt-1 text-[11px]').style('color:#8C9BB0')

        with ui.element('div').classes('flex items-center gap-1.5 shrink-0'):
            def toggle_fav(button, fid=formula['id']):
                saved = storage.toggle_favorite(fid)
                button.set_text('★' if saved else '☆')
                ui.notify('Đã lưu công thức' if saved else 'Đã bỏ lưu', type='positive')
                if badge_refresh:
                    badge_refresh()
                if on_favorite_changed:
                    on_favorite_changed()

            fav = plain_button('★' if storage.is_favorite(formula['id']) else '☆').props(
                'flat dense no-caps'
            ).style('color:#FBBF24;font-size:16px')
            fav.on('click', lambda _, b=fav: toggle_fav(b))

            add_button(
                'Copy LaTeX',
                lambda: copy_text(formula['latex']),
                style=(
                    'background:rgba(34,211,238,.14);color:#67E8F9;'
                    'border:1px solid rgba(34,211,238,.35);border-radius:8px'
                ),
                classes='text-[11px]',
            )

    with ui.element('div').classes('ch-card mt-4 p-4 w-full min-w-0'):
        with ui.element('div').classes('w-full overflow-x-auto ch-scroll text-left'):
            render_latex(formula['latex'], display_mode=True)

    @ui.refreshable
    def progress_badge() -> None:
        progress = storage.get_progress(formula['id'])
        with ui.element('div').classes('flex items-center gap-2 mt-3 flex-wrap'):
            if progress:
                ui.label(f"Đã xem {progress['seen']} lần").classes('ch-chip')
                ui.label(f"Đúng {progress['correct']}").classes('ch-chip')
                if progress.get('weak'):
                    ui.label('Hay quên').classes('ch-chip').style(
                        'color:#FB923C;border-color:rgba(251,146,60,.35)'
                    )
                if progress.get('mastered'):
                    ui.label('Đã thuộc').classes('ch-chip').style(
                        'color:#22D3EE;border-color:rgba(34,211,238,.35)'
                    )
            else:
                ui.label('Chưa ôn lần nào').classes('ch-chip')

    progress_badge()

    if formula.get('statementText'):
        ui.label('MÔ TẢ').classes(
            'mt-5 text-[10px] font-semibold uppercase tracking-[0.14em]'
        ).style('color:#8C9BB0')
        with ui.element('div').classes('mt-1.5 text-[12.5px] leading-relaxed').style(
            'color:#CBD5E1'
        ):
            render_rich_math(formula['statementText'])

    render_conditions(formula)
    render_symbols(formula)
    for index, example in enumerate(formula.get('examples') or [], start=1):
        render_example(example, f'VÍ DỤ {index}')

    ui.label('TỰ ĐÁNH GIÁ').classes(
        'mt-5 text-[10px] font-semibold uppercase tracking-[0.14em]'
    ).style('color:#8C9BB0')

    def rate(rating: str, label: str) -> None:
        storage.record_rating(formula['id'], rating)
        ui.notify(f'Đã ghi nhận: {label}', type='positive')
        progress_badge.refresh()
        if badge_refresh:
            badge_refresh()

    with ui.element('div').classes('mt-2 flex items-stretch gap-2 w-full'):
        for rating, label, color, border in [
            ('know', '1 · Biết', '#22D3EE', 'rgba(34,211,238,.40)'),
            ('unsure', '2 · Không chắc', '#FBBF24', 'rgba(251,191,36,.40)'),
            ('forgot', '3 · Quên', '#FB923C', 'rgba(251,146,60,.40)'),
        ]:
            add_button(
                label,
                lambda _, r=rating, l=label: rate(r, l),
                style=(
                    f'color:{color};border:1px solid {border};'
                    'background:rgba(255,255,255,.03);border-radius:9px'
                ),
                classes='flex-1 h-10 text-[12px]',
            )


# ============================================================================
# 6. PAGES
# ============================================================================

def query_params() -> dict[str, str]:
    try:
        request = context.client.request
        return {k: v for k, v in request.query_params.items()}
    except Exception:
        return {}


@ui.page('/')
def landing_page() -> None:
    inject_assets()
    navbar('')
    storage = user_storage()
    subject = current_subject()
    chapters = subject_chapters(subject)
    formulas = subject_catalog(storage, subject)

    with ui.element('div').classes('flex w-full flex-col items-center gap-9 px-6 py-14').style(
        'min-height:calc(100vh - var(--nav-h));'
        'background:radial-gradient(900px 420px at 50% -10%, rgba(34,211,238,.13), transparent 70%),'
        'radial-gradient(700px 380px at 85% 110%, rgba(251,146,60,.08), transparent 70%);'
    ):
        with ui.element('div').classes('flex max-w-3xl flex-col items-center gap-4 text-center'):
            ui.label(f"{subject['icon']} Sổ tay {subject['name']} Đại học").classes(
                'text-[11px] font-semibold uppercase tracking-[0.28em]'
            ).style('color:#22D3EE')
            ui.label('Tra cứu nhanh. Hiểu sâu. Nhớ lâu.').classes(
                'text-4xl md:text-5xl font-extrabold tracking-tight'
            ).style('color:#F1F5F9')
            ui.label(
                f"Toàn bộ {subject['name']} Đại học chia thành {len(chapters)} chương — "
                'công thức cốt lõi, giải thích ký hiệu, '
                'điều kiện áp dụng và ví dụ giải từng bước. Gõ không dấu vẫn tìm ra, kèm Flashcard và Quiz.'
            ).classes('max-w-2xl text-[15px] leading-relaxed').style('color:#94A3B8')

            with ui.element('div').classes('mt-2 flex items-center gap-3 flex-wrap justify-center'):
                add_button(
                    'Bắt đầu tra cứu ngay',
                    lambda: go('/library'),
                    style='background:linear-gradient(135deg,#22D3EE,#67E8F9);color:#04121A;'
                          'border-radius:12px;height:46px;padding:0 26px;font-weight:600',
                    classes='text-[14px]',
                )
                add_button(
                    'Ôn tập Flashcard',
                    lambda: go('/review/flashcard'),
                    style='color:#E6EDF7;border:1px solid rgba(255,255,255,.18);border-radius:12px;'
                          'height:46px;padding:0 22px',
                    classes='text-[14px]',
                    props='flat no-caps',
                )

        with ui.element('div').classes('flex w-full max-w-4xl items-stretch justify-center gap-4 flex-wrap'):
            for value, label, accent in [
                (str(len(formulas)), 'công thức chuẩn', '#22D3EE'),
                (str(len(chapters)), f"chương {subject['name']}", '#FB923C'),
                ('∞', 'ví dụ giải từng bước', '#A78BFA'),
            ]:
                with ui.element('div').classes('ch-card flex-1 min-w-[150px] px-6 py-5 text-center'):
                    ui.label(value).classes('text-3xl font-extrabold').style(f'color:{accent}')
                    ui.label(label).classes('mt-1 text-[12px] uppercase tracking-wider').style(
                        'color:#8C9BB0'
                    )

        with ui.element('div').classes('w-full max-w-4xl flex flex-col gap-2.5'):
            ui.label('TỪ KHOÁ NỔI BẬT').classes(
                'text-[10px] font-semibold uppercase tracking-[0.16em]'
            ).style('color:#8C9BB0')
            with ui.element('div').classes('flex flex-wrap items-center gap-2.5'):
                for chip in subject['keywords']:
                    ui.label(chip).classes('ch-kw').on(
                        'click', lambda _, q=chip: go(f'/library?q={quote(q)}')
                    )

        with ui.element('div').classes('grid w-full max-w-5xl grid-cols-1 md:grid-cols-2 gap-3'):
            for chapter in chapters:
                count = sum(1 for f in formulas if f['topicId'] == chapter['id'])
                with ui.element('div').classes(
                    'ch-card ch-card-hover p-5 cursor-pointer flex items-start gap-4'
                ).on('click', lambda _, tid=chapter['id']: go(f'/library?topic={tid}')):
                    accent = CHAPTER_ACCENTS.get(chapter['id'], '#22D3EE')
                    ui.label(chapter['icon']).classes('ch-icon').style(
                        f'color:{accent};background:{accent}1F'
                    )
                    with ui.element('div').classes('flex-1 min-w-0'):
                        ui.label(chapter['name']).classes('text-[13.5px] font-semibold').style(
                            'color:#E6EDF7'
                        )
                        ui.label(' · '.join(s['name'] for s in chapter['chapters'])).classes(
                            'mt-1 text-[11px] leading-relaxed'
                        ).style('color:#8C9BB0')
                    ui.label(f'{count}').classes('text-[12px] font-bold shrink-0').style(
                        'color:#7F8EA3'
                    )

        ui.label(
            'Phím tắt: Space lật thẻ · 1/2/3 đánh giá · 1–4 chọn đáp án · Enter câu tiếp · Esc thoát'
        ).classes('text-[12px]').style('color:#7F8EA3')


def auth_page(register: bool) -> None:
    inject_assets()
    set_body_scroll(False)
    navbar('register' if register else 'login')
    target = safe_next(query_params().get('next'))
    other_url = ('/login' if register else '/register') + f"?next={quote(target, safe='')}"

    async def submit() -> None:
        name = username_input.value or ''
        password = password_input.value or ''
        error_label.set_text('')
        if not name.strip() or not password:
            error_label.set_text('Hãy nhập tên tài khoản và mật khẩu.')
            return
        if register and password != confirm_input.value:
            error_label.set_text('Hai lần nhập mật khẩu không giống nhau.')
            return
        if not register and not reserve_login_attempt(name):
            error_label.set_text('Bạn đã thử sai nhiều lần. Hãy đợi 1 phút rồi thử lại.')
            return
        submit_button.disable()
        try:
            action = get_storage().create_user if register else get_storage().authenticate
            user = await run.io_bound(action, name, password)
        except AccountError as exc:
            error_label.set_text(str(exc))
            return
        finally:
            submit_button.enable()
        if user is None:
            error_label.set_text('Tên tài khoản hoặc mật khẩu không đúng.')
            return
        _login_attempts.pop(username_key(name), None)
        sign_in(user)
        go(target)

    with ui.element('div').classes('w-full flex justify-center px-6 py-14').style(
        'min-height:calc(100vh - var(--nav-h))'
    ):
        with ui.element('div').classes('ch-card p-7 flex flex-col gap-3').style(
            'width:400px;max-width:94vw;height:fit-content'
        ):
            ui.label('Tạo tài khoản' if register else 'Đăng nhập').classes(
                'text-2xl font-bold tracking-tight'
            ).style('color:#F1F5F9')
            ui.label(
                'Công thức đã lưu, hay quên và tự thêm được giữ riêng cho từng tài khoản.'
            ).classes('text-[12.5px] leading-relaxed').style('color:#94A3B8')
            username_input = ui.input(label='Tên tài khoản').props(
                'outlined dense dark autofocus autocomplete=username'
            ).classes('w-full')
            password_input = ui.input(
                label='Mật khẩu', password=True, password_toggle_button=True
            ).props(
                'outlined dense dark autocomplete='
                + ('new-password' if register else 'current-password')
            ).classes('w-full')
            inputs = [username_input, password_input]
            if register:
                confirm_input = ui.input(
                    label='Nhập lại mật khẩu', password=True, password_toggle_button=True
                ).props('outlined dense dark autocomplete=new-password').classes('w-full')
                inputs.append(confirm_input)
                ui.label(
                    f'Mật khẩu cần ít nhất {PASSWORD_MIN} ký tự. Hãy nhớ kỹ, vì hiện chưa có '
                    'cách lấy lại mật khẩu.'
                ).classes('text-[11.5px]').style('color:#8C9BB0')
            error_label = ui.label('').classes('text-[12.5px]').style('color:#F87171')
            submit_button = add_button(
                'Đăng ký' if register else 'Đăng nhập', submit,
                style='background:#22D3EE;color:#04121A;border-radius:10px;height:42px;'
                      'font-weight:600',
                classes='w-full text-[14px]',
            )
            for field in inputs:
                field.on('keydown.enter', submit)
            ui.label(
                'Đã có tài khoản? Đăng nhập' if register else 'Chưa có tài khoản? Đăng ký'
            ).classes('text-[12.5px] cursor-pointer text-center').style('color:#67E8F9').on(
                'click', lambda: go(other_url)
            )


@ui.page('/login')
def login_page() -> None:
    auth_page(register=False)


@ui.page('/register')
def register_page() -> None:
    auth_page(register=True)


@ui.page('/account')
@login_required
def account_page() -> None:
    inject_assets()
    set_body_scroll(False)
    navbar('account')
    user = current_user()

    async def submit() -> None:
        current, new = current_input.value or '', new_input.value or ''
        error_label.set_text('')
        if not current or not new:
            error_label.set_text('Hãy nhập mật khẩu hiện tại và mật khẩu mới.')
            return
        if new != confirm_input.value:
            error_label.set_text('Hai lần nhập mật khẩu mới không giống nhau.')
            return
        if not reserve_login_attempt(user['username']):
            error_label.set_text('Bạn đã thử sai nhiều lần. Hãy đợi 1 phút rồi thử lại.')
            return
        submit_button.disable()
        try:
            tag = await run.io_bound(get_storage().change_password, user['id'], current, new)
        except AccountError as exc:
            error_label.set_text(str(exc))
            return
        finally:
            submit_button.enable()
        _login_attempts.pop(username_key(user['username']), None)
        sign_in({**user, 'tag': tag})
        for field in inputs:
            field.value = ''
        ui.notify('Đã đổi mật khẩu. Các thiết bị khác cần đăng nhập lại.', type='positive')

    with ui.element('div').classes('w-full flex justify-center px-6 py-14').style(
        'min-height:calc(100vh - var(--nav-h))'
    ):
        with ui.element('div').classes('ch-card p-7 flex flex-col gap-3').style(
            'width:400px;max-width:100%;height:fit-content'
        ):
            ui.label('Đổi mật khẩu').classes('text-2xl font-bold tracking-tight').style(
                'color:#F1F5F9'
            )
            ui.label(f"Tài khoản: {user['username']}").classes('text-[12.5px]').style(
                'color:#94A3B8;overflow-wrap:anywhere'
            )
            inputs = [
                ui.input(label=label, password=True, password_toggle_button=True).props(
                    f'outlined dense dark autocomplete={autocomplete}'
                ).classes('w-full').on('keydown.enter', submit)
                for label, autocomplete in [
                    ('Mật khẩu hiện tại', 'current-password'),
                    ('Mật khẩu mới', 'new-password'),
                    ('Nhập lại mật khẩu mới', 'new-password'),
                ]
            ]
            current_input, new_input, confirm_input = inputs
            ui.label(f'Mật khẩu mới cần ít nhất {PASSWORD_MIN} ký tự.').classes(
                'text-[11.5px]'
            ).style('color:#8C9BB0')
            error_label = ui.label('').classes('text-[12.5px]').style('color:#F87171')
            submit_button = add_button(
                'Đổi mật khẩu', submit,
                style='background:#22D3EE;color:#04121A;border-radius:10px;height:42px;'
                      'font-weight:600',
                classes='w-full text-[14px]',
            )


@ui.page('/library')
@login_required
def library_page() -> None:
    inject_assets()
    set_body_scroll(True)
    navbar('library')
    storage = user_storage()
    subject = current_subject()
    chapters = subject_chapters(subject)
    all_formulas = sort_formulas(subject_catalog(storage, subject))
    params = query_params()
    by_id = {f['id']: f for f in all_formulas}

    init_formula = by_id.get(params.get('formula', ''))
    init_topic = params.get('topic') or (init_formula['topicId'] if init_formula else None)
    init_chapter = params.get('chapter') or (init_formula['chapterId'] if init_formula else None)
    init_query = params.get('q', '')
    if init_topic and init_topic not in CHAPTER_BY_ID:
        init_topic = None
    if init_chapter and init_chapter not in SECTION_BY_ID:
        init_chapter = None

    state: dict[str, Any] = {
        'query': init_query,
        'topic': init_topic,
        'chapter': init_chapter,
        'facet': 'all',
        'selected': init_formula['id'] if init_formula else None,
        'expanded': {init_topic} if init_topic else set(),
        'show_suggest': False,
    }

    def visible_formulas() -> list[dict[str, Any]]:
        facet = state['facet']
        favorite_ids = storage.favorites() if facet == 'favorites' else None
        weak_ids = storage.weak_ids() if facet == 'weak' else None
        mastered_ids = storage.mastered_ids() if facet == 'mastered' else None
        return sort_formulas(search_formulas(
            all_formulas,
            state['query'],
            topic_id=state['topic'],
            chapter_id=state['chapter'],
            favorite_ids=favorite_ids,
            weak_ids=weak_ids,
            mastered_ids=mastered_ids,
        ))

    def ensure_selection() -> None:
        formulas = visible_formulas()
        ids = {f['id'] for f in formulas}
        if state['selected'] not in ids:
            state['selected'] = formulas[0]['id'] if formulas else None

    def selected_formula() -> dict[str, Any] | None:
        if not state['selected']:
            return None
        return by_id.get(state['selected'])

    def refresh_results(reset_selection: bool = True) -> None:
        if reset_selection:
            state['selected'] = None
        ensure_selection()
        suggestions_box.refresh()
        middle.refresh()
        detail.refresh()

    def on_search_change(event) -> None:
        value = event.value or ''
        if value == state['query']:
            return
        state['query'] = value
        state['show_suggest'] = bool(value.strip())
        refresh_results()

    def apply_keyword(chip: str) -> None:
        state['query'] = chip
        state['show_suggest'] = False
        if search_input.value != chip:
            search_input.value = chip  # triggers on_search_change; state already matches
        refresh_results()

    def pick_suggestion(formula_id: str) -> None:
        formula = by_id.get(formula_id)
        if not formula:
            return
        state['query'] = ''
        state['show_suggest'] = False
        state['topic'] = None
        state['chapter'] = None
        state['facet'] = 'all'
        state['selected'] = formula_id
        if search_input.value != '':
            search_input.value = ''
        tree.refresh()
        facets.refresh()
        refresh_results(reset_selection=False)
        ui.run_javascript('window.chOpenDetail()')

    def select_formula(formula_id: str) -> None:
        state['selected'] = formula_id
        middle.refresh()
        detail.refresh()
        ui.run_javascript('window.chOpenDetail()')

    def set_facet(value: str) -> None:
        state['facet'] = value
        facets.refresh()
        refresh_results()

    def select_topic(topic_id: str | None) -> None:
        if topic_id is None:
            state['topic'] = None
            state['chapter'] = None
        elif state['topic'] == topic_id:
            if topic_id in state['expanded']:
                state['expanded'].discard(topic_id)
            else:
                state['expanded'].add(topic_id)
            state['topic'] = topic_id
            state['chapter'] = None
        else:
            state['topic'] = topic_id
            state['chapter'] = None
            state['expanded'].add(topic_id)
        tree.refresh()
        refresh_results()

    def select_chapter(topic_id: str, chapter_id: str) -> None:
        state['topic'] = topic_id
        state['chapter'] = chapter_id
        state['expanded'].add(topic_id)
        tree.refresh()
        refresh_results()
        ui.run_javascript('window.chToggleTree(false)')

    with ui.element('div').classes('lib-grid'):
        # left -------------------------------------------------------------
        with ui.element('div').classes('lib-side ch-scroll'):
            with ui.element('div').classes('p-3 flex flex-col gap-2'):
                search_input = ui.input(
                    placeholder='🔍 Tìm công thức, từ khoá...',
                    value=state['query'],
                    on_change=on_search_change,
                ).props('outlined dense clearable dark debounce=150').classes('w-full').style(
                    'background:#151B26;border-radius:10px'
                )

                @ui.refreshable
                def suggestions_box() -> None:
                    if not state['show_suggest'] or not (state['query'] or '').strip():
                        return
                    items = suggest_formulas(all_formulas, state['query'])
                    if not items:
                        return
                    with ui.element('div').classes('ch-suggest w-full'):
                        for item in items:
                            with ui.element('div').classes('ch-suggest-item').on(
                                'click', lambda _, fid=item['id']: pick_suggestion(fid)
                            ):
                                ui.label(item['name']).classes(
                                    'text-[12px] font-medium leading-snug'
                                ).style('color:#E6EDF7')
                                ui.label(
                                    f"{chapter_short_name(item['topicId'])} · "
                                    f"{section_name(item['chapterId'])}"
                                ).classes('text-[10px]').style('color:#8C9BB0')

                suggestions_box()

                @ui.refreshable
                def facets() -> None:
                    with ui.element('div').classes('grid grid-cols-2 gap-1.5 w-full'):
                        for key, label, color in [
                            ('all', 'Tất cả', '#22D3EE'),
                            ('favorites', '★ Đã lưu', '#FBBF24'),
                            ('weak', '⚠ Hay quên', '#FB923C'),
                            ('mastered', '✓ Đã thuộc', '#4ADE80'),
                        ]:
                            active = state['facet'] == key
                            add_button(
                                label,
                                lambda _, k=key: set_facet(k),
                                style=(
                                    f"color:{color if active else '#94A3B8'};"
                                    f"border:1px solid {('rgba(34,211,238,.45)' if active else 'rgba(255,255,255,.10)')};"
                                    f"background:{('rgba(34,211,238,.10)' if active else 'rgba(255,255,255,.02)')};"
                                    'border-radius:8px'
                                ),
                                props='flat no-caps dense',
                                classes='text-[11px] h-8 w-full',
                            )

                facets()

                plain_button('☰ Chọn chương').props('outline no-caps dense').classes(
                    'lib-small-only w-full text-[12.5px]'
                ).style('color:#67E8F9').on('click', js_handler='() => window.chToggleTree()')

            tree_container = ui.element('div').classes('lib-tree flex-1 px-2 pb-3')

            @ui.refreshable
            def tree() -> None:
                with ui.element('div'):
                    with ui.element('div').classes('ch-row px-2.5 py-2 mb-1 rounded').on(
                        'click', lambda: select_topic(None)
                    ):
                        ui.label('Tất cả công thức').classes('text-[12px]').style(
                            'color:#22D3EE' if state['topic'] is None else 'color:#94A3B8'
                        )
                    for chapter in chapters:
                        topic_id = chapter['id']
                        count = sum(1 for f in all_formulas if f['topicId'] == topic_id)
                        is_open = topic_id in state['expanded']
                        is_active = state['topic'] == topic_id and state['chapter'] is None
                        with ui.element('div').classes(
                            'ch-row px-2 py-1.5 flex items-start gap-2 rounded'
                        ).on('click', lambda _, tid=topic_id: select_topic(tid)):
                            ui.label(chapter['icon']).classes('text-[13px] opacity-80 mt-0.5')
                            ui.label(chapter['name']).classes(
                                'flex-1 text-[11.5px] leading-snug'
                            ).style('color:#22D3EE' if is_active else 'color:#CBD5E1')
                            ui.label(str(count)).classes('text-[10px] mt-0.5').style(
                                'color:#7F8EA3'
                            )
                            ui.label('›').classes('text-[12px] mt-0.5').style(
                                'color:#8C9BB0;transform:rotate(90deg)' if is_open else 'color:#8C9BB0'
                            )
                        if is_open:
                            with ui.element('div').classes('ml-3 pl-2').style(
                                'border-left:1px solid rgba(255,255,255,.10)'
                            ):
                                for section in chapter['chapters']:
                                    section_count = sum(
                                        1 for f in all_formulas if f['chapterId'] == section['id']
                                    )
                                    active_chapter = state['chapter'] == section['id']
                                    with ui.element('div').classes(
                                        'ch-row px-2 py-1 flex items-center gap-2 rounded'
                                    ).on(
                                        'click',
                                        lambda _, tid=topic_id, cid=section['id']: select_chapter(tid, cid),
                                    ):
                                        ui.label('·').style('color:#7F8EA3')
                                        ui.label(section['name']).classes(
                                            'flex-1 text-[11px] leading-snug'
                                        ).style('color:#22D3EE' if active_chapter else 'color:#94A3B8')
                                        ui.label(str(section_count)).classes('text-[9px]').style(
                                            'color:#7F8EA3'
                                        )

            with tree_container:
                tree()

            with ui.element('div').classes('lib-quick p-3 flex flex-col gap-1.5').style(
                'border-top:1px solid rgba(255,255,255,.10)'
            ):
                for label, path, color in [
                    ('🃏 Flashcard', '/review/flashcard', '#22D3EE'),
                    ('🎯 Quiz 4 đáp án', '/review/quiz', '#FB923C'),
                    ('★ Kho lưu trữ', '/saved', '#FBBF24'),
                    ('⚙️ Quản trị', '/admin', '#94A3B8'),
                ]:
                    add_button(
                        label, lambda _, target=path: go(target),
                        style=f'color:{color}', props='flat no-caps dense align=left',
                        classes='w-full justify-start text-[12px]',
                    )

        # middle -----------------------------------------------------------
        with ui.element('div').classes('lib-mid ch-scroll'):
            @ui.refreshable
            def middle() -> None:
                formulas = visible_formulas()

                if state['chapter']:
                    title = section_name(state['chapter'])
                elif state['topic']:
                    title = topic_name(state['topic'])
                elif state['facet'] == 'favorites':
                    title = 'Công thức đã lưu ★'
                elif state['facet'] == 'weak':
                    title = 'Công thức hay quên'
                elif state['facet'] == 'mastered':
                    title = 'Công thức đã thuộc vững'
                else:
                    title = f"Tất cả công thức {subject['name']}"

                with ui.element('div').classes('flex items-end justify-between gap-4'):
                    with ui.element('div'):
                        ui.label(title).classes('text-2xl font-bold tracking-tight').style(
                            'color:#F1F5F9'
                        )
                        ui.label(f'{len(formulas)} công thức').classes('mt-1 text-[12px]').style(
                            'color:#8C9BB0'
                        )
                    ui.label('Sắp xếp: A→Z').classes('ch-chip')

                # Keyword chips -------------------------------------------------
                with ui.element('div').classes('flex flex-wrap gap-1.5 mt-3'):
                    for chip in subject['keywords']:
                        active_chip = normalize_ascii(state['query']) == normalize_ascii(chip)
                        ui.label(chip).classes('ch-kw').style(
                            'border-color:rgba(34,211,238,.6);background:rgba(34,211,238,.18)'
                            if active_chip else ''
                        ).on('click', lambda _, c=chip: apply_keyword(c))

                ui.element('div').classes('w-full my-4').style(
                    'height:1px;background:rgba(255,255,255,.08)'
                )

                if not formulas:
                    with ui.element('div').classes('ch-card p-6 mt-2'):
                        ui.label(
                            'Không có công thức nào. Thử bỏ bộ lọc hoặc từ khoá khác.'
                        ).classes('text-[13px] italic').style('color:#8C9BB0')
                    return

                with ui.element('div').classes('lib-cards'):
                    for formula in formulas:
                        card = render_formula_card(
                            formula, selected=formula['id'] == state['selected']
                        )
                        card.on('click', lambda _, fid=formula['id']: select_formula(fid))

            with ui.element('div'):
                middle()

        # right ------------------------------------------------------------
        with ui.element('div').classes('lib-detail ch-scroll'):
            plain_button('← Danh sách công thức').props('outline no-caps dense').classes(
                'lib-small-only lib-back text-[12.5px]'
            ).style('color:#67E8F9').on('click', js_handler='() => window.chCloseDetail()')

            @ui.refreshable
            def detail() -> None:
                render_detail(selected_formula(), storage)

            with ui.element('div'):
                detail()

    if init_formula:
        ui.run_javascript('window.chOpenDetail()')


@ui.page('/saved')
@login_required
def saved_page() -> None:
    inject_assets()
    set_body_scroll(False)
    navbar('saved')
    storage = user_storage()
    all_formulas = sort_formulas(subject_catalog(storage, current_subject()))
    by_id = {f['id']: f for f in all_formulas}

    state: dict[str, Any] = {'tab': 'favorites'}

    TABS = [
        ('favorites', '★ Đã lưu', 'Công thức đã lưu (Bookmark)', '#FBBF24'),
        ('weak', '⚠ Hay quên', 'Công thức hay quên', '#FB923C'),
        ('mastered', '✓ Đã thuộc vững', 'Công thức đã thuộc vững', '#4ADE80'),
    ]

    def ids_for(tab: str) -> set[str]:
        if tab == 'favorites':
            ids = set(storage.favorites())
        elif tab == 'weak':
            ids = storage.weak_ids()
        else:
            ids = storage.mastered_ids()
        return ids & set(by_id)

    with ui.element('div').classes('w-full px-6 py-7').style('min-height:calc(100vh - var(--nav-h))'):
        with ui.element('div').classes('w-full max-w-7xl mx-auto flex flex-col gap-4'):
            with ui.element('div').classes('flex items-end justify-between gap-4 flex-wrap'):
                with ui.element('div'):
                    ui.label('Kho lưu trữ cá nhân').classes(
                        'text-2xl font-bold tracking-tight'
                    ).style('color:#F1F5F9')
                    ui.label(
                        'Quản lý riêng công thức đã lưu ★, hay quên và đã thuộc vững — '
                        'chuyển thẳng sang Flashcard hoặc Quiz trên đúng danh sách này.'
                    ).classes('mt-1 text-[12px]').style('color:#8C9BB0')

            @ui.refreshable
            def tabs_row() -> None:
                with ui.element('div').classes('flex items-center gap-2 flex-wrap'):
                    for key, label, _title, color in TABS:
                        count = len(ids_for(key))
                        active = state['tab'] == key
                        add_button(
                            f'{label} ({count})',
                            lambda _, k=key: set_tab(k),
                            style=(
                                f'color:{color if active else "#94A3B8"};'
                                f'border:1px solid {("rgba(34,211,238,.45)" if active else "rgba(255,255,255,.12)")};'
                                f'background:{("rgba(34,211,238,.10)" if active else "rgba(255,255,255,.02)")};'
                                'border-radius:9px;height:34px;padding:0 14px'
                            ),
                            props='flat no-caps dense',
                            classes='text-[12.5px]',
                        )

            def set_tab(key: str) -> None:
                state['tab'] = key
                tabs_row.refresh()
                content.refresh()

            tabs_row()

            @ui.refreshable
            def content() -> None:
                tab = state['tab']
                title = next((t[2] for t in TABS if t[0] == tab), '')
                ids = ids_for(tab)
                formulas = [by_id[fid] for fid in sorted(
                    ids & set(by_id), key=lambda i: normalize_ascii(by_id[i]['name'])
                )] if ids else []

                with ui.element('div').classes('flex items-center justify-between gap-3 flex-wrap'):
                    with ui.element('div'):
                        ui.label(title).classes('text-[16px] font-bold').style('color:#E6EDF7')
                        ui.label(f'{len(formulas)} công thức').classes('mt-0.5 text-[11.5px]').style(
                            'color:#8C9BB0'
                        )
                    if formulas:
                        with ui.element('div').classes('flex items-center gap-2'):
                            add_button(
                                '🃏 Ôn Flashcard danh sách này',
                                lambda: go(f'/review/flashcard?scope={tab}'),
                                style='background:#22D3EE;color:#04121A;border-radius:9px;height:34px;'
                                      'padding:0 14px',
                                classes='text-[12px] font-semibold',
                            )
                            add_button(
                                '🎯 Làm Quiz trên danh sách này',
                                lambda: go(f'/review/quiz?scope={tab}'),
                                style='background:#FB923C;color:#1A0B02;border-radius:9px;height:34px;'
                                      'padding:0 14px',
                                classes='text-[12px] font-semibold',
                            )

                if not formulas:
                    with ui.element('div').classes('ch-card p-8 mt-2 text-center'):
                        ui.label('Danh sách này đang trống.').classes('text-[14px]').style(
                            'color:#94A3B8'
                        )
                        ui.label(
                            'Hãy bấm ★ để lưu công thức, hoặc tự đánh giá 1/2/3 trong phần chi tiết '
                            'công thức để đưa vào Hay quên / Đã thuộc vững.'
                        ).classes('mt-2 text-[12px]').style('color:#8C9BB0')
                    return

                with ui.element('div').classes('grid grid-cols-1 lg:grid-cols-2 gap-3 mt-1'):
                    for formula in formulas:
                        with ui.element('div').classes('ch-card ch-card-hover p-4 flex flex-col gap-2'):
                            with ui.element('div').classes(
                                'flex items-center justify-between gap-2'
                            ):
                                ui.label(
                                    f"{CHAPTER_BY_ID.get(formula['topicId'], {}).get('icon', '')} "
                                    f"{chapter_short_name(formula['topicId'])} · "
                                    f"{section_name(formula['chapterId'])}"
                                ).classes('text-[11px] font-medium truncate min-w-0').style(
                                    f"color:{CHAPTER_ACCENTS.get(formula['topicId'], '#8C9BB0')}"
                                )
                                progress = storage.get_progress(formula['id'])
                                with ui.element('div').classes('flex items-center gap-1 shrink-0'):
                                    if progress and progress.get('weak'):
                                        ui.label('Hay quên').classes('ch-chip').style(
                                            'color:#FB923C;border-color:rgba(251,146,60,.35)'
                                        )
                                    if progress and progress.get('mastered'):
                                        ui.label('Đã thuộc').classes('ch-chip').style(
                                            'color:#4ADE80;border-color:rgba(74,222,128,.35)'
                                        )
                                    if storage.is_favorite(formula['id']):
                                        ui.label('★').style('color:#FBBF24;font-size:12px')
                            ui.label(formula['name']).classes(
                                'text-[13.5px] font-semibold leading-snug'
                            ).style('color:#E6EDF7')
                            with ui.element('div').classes('ch-fit ch-scroll').style(
                                'color:#A9B6C8'
                            ):
                                render_latex(formula['latex'])
                            with ui.element('div').classes('flex items-center gap-2 mt-1'):
                                add_button(
                                    'Xem chi tiết →',
                                    lambda _, fid=formula['id']: go(f'/library?formula={fid}'),
                                    style='color:#67E8F9;border:1px solid rgba(34,211,238,.32);'
                                          'border-radius:8px',
                                    props='flat no-caps dense',
                                    classes='text-[11.5px]',
                                )
                                add_button(
                                    '★ Bỏ lưu' if formula['id'] in set(storage.favorites())
                                    else '☆ Lưu',
                                    lambda _, fid=formula['id']: (
                                        storage.toggle_favorite(fid),
                                        ui.notify('Đã cập nhật danh sách đã lưu', type='positive'),
                                        tabs_row.refresh(),
                                        content.refresh(),
                                    ),
                                    style='color:#FBBF24', props='flat no-caps dense',
                                    classes='text-[11.5px]',
                                )

            with ui.element('div'):
                content()


@ui.page('/review/flashcard')
@login_required
def flashcard_page() -> None:
    inject_assets()
    set_body_scroll(False)
    navbar('flashcard')
    storage = user_storage()
    subject = current_subject()
    formulas = subject_catalog(storage, subject)
    params = query_params()

    scope_options: dict[str, str] = {'all': f"Tất cả {subject['name']}"}
    for chapter in subject_chapters(subject):
        scope_options[chapter['id']] = f"{chapter['icon']} {chapter['name']}".strip()
    scope_options['weak'] = '⚠ Hay quên'
    scope_options['favorites'] = '★ Đã lưu'
    scope_options['mastered'] = '✓ Đã thuộc vững'

    initial_scope = params.get('scope', 'all')
    if initial_scope not in scope_options:
        initial_scope = 'all'

    state: dict[str, Any] = {
        'scope': initial_scope,
        'deck': [],
        'index': 0,
        'flipped': False,
        'ratings': {'know': 0, 'unsure': 0, 'forgot': 0},
    }

    def blur_active() -> None:
        try:
            # Ô chọn lấy lại focus sau khi menu đóng, nên bỏ focus thêm một lần để phím tắt chạy được
            ui.run_javascript(
                'const off = () => document.activeElement && document.activeElement.blur();'
                'off(); setTimeout(off, 300);'
            )
        except Exception:
            pass

    def rebuild(scope: str | None = None) -> None:
        blur_active()
        if scope:
            state['scope'] = scope
        state['deck'] = build_deck(
            formulas, state['scope'],
            progress=storage.all_progress(),
            favorites=storage.favorites(),
            smart=True,
        )
        state['index'] = 0
        state['flipped'] = False
        state['ratings'] = {'know': 0, 'unsure': 0, 'forgot': 0}
        hud.refresh()
        stage.refresh()

    def current() -> dict[str, Any] | None:
        deck = state['deck']
        if not deck or state['index'] >= len(deck):
            return None
        return deck[state['index']]

    def flip() -> None:
        if state['index'] >= len(state['deck']):
            return
        state['flipped'] = not state['flipped']
        stage.refresh()

    def move(delta: int) -> None:
        new_index = state['index'] + delta
        if 0 <= new_index < len(state['deck']):
            state['index'] = new_index
            state['flipped'] = False
            hud.refresh()
            stage.refresh()

    def rate(rating: str, label: str) -> None:
        blur_active()
        formula = current()
        if formula is None or not state['flipped']:
            ui.notify('Lật thẻ trước rồi hãy đánh giá.', type='warning')
            return
        storage.record_rating(formula['id'], rating)
        state['ratings'][rating] = state['ratings'].get(rating, 0) + 1
        ui.notify(f'Đã ghi nhận: {label}', timeout=700)
        if state['index'] + 1 < len(state['deck']):
            state['index'] += 1
            state['flipped'] = False
        else:
            state['index'] = len(state['deck'])
            state['flipped'] = False
        hud.refresh()
        stage.refresh()

    def handle_key(event) -> None:
        if event.action.keyup:
            return
        key = event.key
        if key.escape:
            go('/library')
        elif key.space or key.arrow_right:
            flip()
        elif key.arrow_left:
            move(-1)
        elif key.number in (1, 2, 3):
            rate(
                {1: 'know', 2: 'unsure', 3: 'forgot'}[key.number],
                {1: 'Biết', 2: 'Không chắc', 3: 'Quên'}[key.number],
            )

    with ui.element('div').classes('w-full flex flex-col items-center px-6 py-8').style(
        'min-height:calc(100vh - var(--nav-h));'
        'background:radial-gradient(900px 400px at 50% -10%, rgba(34,211,238,.09), transparent 70%);'
    ):
        with ui.element('div').classes('w-full max-w-3xl flex flex-col gap-4'):
            with ui.element('div').classes('flex items-center justify-between gap-4 flex-wrap'):
                with ui.element('div'):
                    ui.label('Ôn tập Flashcard').classes(
                        'text-2xl font-bold tracking-tight'
                    ).style('color:#F1F5F9')
                    ui.label(
                        'Space / → để lật · 1/2/3 để chấm · ← quay lại · Esc thoát'
                    ).classes('ch-kbd mt-1 text-[11.5px]').style('color:#8C9BB0')
                    ui.label('Ưu tiên công thức hay quên và lâu chưa ôn').classes(
                        'mt-1 text-[11.5px]'
                    ).style('color:#8C9BB0')
                with ui.element('div').classes('flex items-center gap-2'):
                    ui.select(
                        scope_options, value=initial_scope, label='Phạm vi',
                        on_change=lambda event: rebuild(event.value),
                    ).props('outlined dense dark options-dense').style(
                        'background:#151B26;border-radius:9px;min-width:240px'
                    ).on('popup-hide', js_handler=BLUR_JS)
                    add_button(
                        'Thư viện', lambda: go('/library'),
                        style='color:#94A3B8', props='flat no-caps dense',
                    )

            @ui.refreshable
            def hud() -> None:
                total = len(state['deck'])
                index = min(state['index'] + 1, total) if total else 0
                with ui.element('div').classes('flex items-center justify-between gap-2 flex-wrap'):
                    ui.label(f'Thẻ {index} / {total}' if total else 'Chưa có thẻ').classes(
                        'text-[13px] font-semibold'
                    ).style('color:#E6EDF7')
                    with ui.element('div').classes('flex items-center gap-2'):
                        for label, value, color in [
                            ('Biết', state['ratings']['know'], '#22D3EE'),
                            ('Không chắc', state['ratings']['unsure'], '#FBBF24'),
                            ('Quên', state['ratings']['forgot'], '#FB923C'),
                        ]:
                            ui.label(f'{label} {value}').classes('qz-stat').style(f'color:{color}')
                ratio = (index / total) if total else 0
                with ui.element('div').classes('w-full mt-2 overflow-hidden rounded-full').style(
                    'height:7px;background:rgba(255,255,255,.06)'
                ):
                    ui.element('div').style(
                        f'height:7px;border-radius:999px;transition:width .2s ease;'
                        f'width:{max(0, min(100, ratio * 100))}%;'
                        'background:linear-gradient(90deg,#22D3EE,#FB923C);'
                    )

            @ui.refreshable
            def stage() -> None:
                formula = current()
                if not state['deck']:
                    with ui.element('div').classes('ch-card p-10 text-center w-full'):
                        ui.label('Không có thẻ nào trong phạm vi này.').classes(
                            'text-[14px]'
                        ).style('color:#94A3B8')
                        ui.label(
                            'Thử chọn phạm vi khác hoặc đánh dấu ★ / tự đánh giá ở thư viện.'
                        ).classes('mt-2 text-[12px]').style('color:#8C9BB0')
                        add_button(
                            'Về thư viện', lambda: go('/library'),
                            style='background:#22D3EE;color:#04121A;border-radius:9px',
                        )
                    return

                if formula is None:
                    with ui.element('div').classes('ch-card p-10 text-center w-full'):
                        ui.label('🎉 Đã ôn xong bộ thẻ!').classes(
                            'text-2xl font-bold'
                        ).style('color:#F1F5F9')
                        ui.label(
                            f"Biết {state['ratings']['know']} · Không chắc {state['ratings']['unsure']} · "
                            f"Quên {state['ratings']['forgot']}"
                        ).classes('mt-2 text-[13px]').style('color:#94A3B8')
                        with ui.element('div').classes(
                            'flex items-center justify-center gap-2 mt-5'
                        ):
                            add_button(
                                'Ôn lại bộ này', lambda: rebuild(),
                                style='background:#22D3EE;color:#04121A;border-radius:9px',
                            )
                            add_button(
                                'Làm Quiz bộ này', lambda: go(
                                    f"/review/quiz?scope={quote(state['scope'])}"
                                ),
                                style='background:#FB923C;color:#1A0B02;border-radius:9px',
                            )
                            add_button(
                                'Về thư viện', lambda: go('/library'),
                                style='color:#E6EDF7;border:1px solid rgba(255,255,255,.18);'
                                      'border-radius:9px',
                                props='outline no-caps',
                            )
                    return

                chapter = CHAPTER_BY_ID.get(formula['topicId'])
                with ui.element('div').classes(
                    'qz-question w-full min-h-[420px] flex flex-col cursor-pointer'
                ).on('click', flip):
                    with ui.element('div').classes('flex items-center justify-between gap-3'):
                        ui.label(
                            f"{chapter['icon'] if chapter else ''} "
                            f"{chapter_short_name(formula['topicId'])} · "
                            f"{section_name(formula['chapterId'])}"
                        ).classes('text-[11px] font-semibold').style('color:#67E8F9')
                        ui.label('Câu hỏi' if not state['flipped'] else 'Đáp án').classes(
                            'ch-chip'
                        ).style('color:#22D3EE;border-color:rgba(34,211,238,.3)')

                    if not state['flipped']:
                        with ui.element('div').classes(
                            'flex-1 flex flex-col justify-center gap-4 py-8'
                        ):
                            with ui.element('div').classes(
                                'text-xl font-semibold leading-relaxed text-center'
                            ).style('color:#F1F5F9'):
                                render_rich_math(formula.get('statementText') or formula['name'])
                            if formula.get('tags'):
                                with ui.element('div').classes(
                                    'flex justify-center gap-2 flex-wrap'
                                ):
                                    for tag in formula['tags']:
                                        ui.label(tag).classes('ch-chip')
                        ui.label('Nhấn Space hoặc click để lật thẻ').classes(
                            'text-center text-[11.5px]'
                        ).style('color:#7F8EA3')
                    else:
                        with ui.element('div').classes(
                            'flex-1 flex flex-col justify-center gap-4 py-6'
                        ):
                            ui.label(formula['name']).classes(
                                'text-[14px] font-semibold text-center'
                            ).style('color:#94A3B8')
                            with ui.element('div').classes(
                                'w-full overflow-x-auto ch-scroll text-left'
                            ):
                                render_latex(formula['latex'], display_mode=True)
                            if formula.get('conditions'):
                                with ui.element('div').classes(
                                    'ch-card p-3 w-full text-[12.5px] leading-relaxed'
                                ).style('background:rgba(255,255,255,.02)'):
                                    for condition in formula['conditions']:
                                        with ui.element('div').classes('flex gap-2'):
                                            ui.label('•').style('color:#22D3EE')
                                            with ui.element('div').classes('min-w-0'):
                                                render_rich_math(condition)

                if state['flipped']:
                    with ui.element('div').classes('flex items-stretch gap-2 w-full mt-3'):
                        for rating, label, color, border in [
                            ('know', '1 · Biết', '#22D3EE', 'rgba(34,211,238,.40)'),
                            ('unsure', '2 · Không chắc', '#FBBF24', 'rgba(251,191,36,.40)'),
                            ('forgot', '3 · Quên', '#FB923C', 'rgba(251,146,60,.40)'),
                        ]:
                            add_button(
                                label,
                                lambda _, r=rating, l=label: rate(r, l),
                                style=(
                                    f'color:{color};border:1px solid {border};'
                                    'background:rgba(255,255,255,.03);border-radius:9px'
                                ),
                                classes='flex-1 h-10 text-[12px]',
                            )

            with ui.element('div').classes('w-full'):
                hud()
                with ui.element('div').classes('mt-3'):
                    stage()

        ui.keyboard(on_key=handle_key)

    rebuild()


@ui.page('/review/quiz')
@login_required
def quiz_page() -> None:
    inject_assets()
    set_body_scroll(False)
    navbar('quiz')
    storage = user_storage()
    subject = current_subject()
    formulas = subject_catalog(storage, subject)
    by_id = {f['id']: f for f in formulas}
    params = query_params()

    scope_options: dict[str, str] = {'all': f"Tất cả {subject['name']}"}
    for chapter in subject_chapters(subject):
        scope_options[chapter['id']] = f"{chapter['icon']} {chapter['name']}".strip()
    scope_options['weak'] = '⚠ Hay quên'
    scope_options['favorites'] = '★ Đã lưu'
    scope_options['mastered'] = '✓ Đã thuộc vững'

    initial_scope = params.get('scope', 'all')
    if initial_scope not in scope_options:
        initial_scope = 'all'

    saved_count = app.storage.user.get('quiz_count', 10)
    state: dict[str, Any] = {
        'scope': initial_scope,
        'count': saved_count if saved_count in QUIZ_COUNTS else 10,
        'session': None,
        'error': '',
        'deck': [],
    }

    def blur_active() -> None:
        try:
            # Ô chọn lấy lại focus sau khi menu đóng, nên bỏ focus thêm một lần để phím tắt chạy được
            ui.run_javascript(
                'const off = () => document.activeElement && document.activeElement.blur();'
                'off(); setTimeout(off, 300);'
            )
        except Exception:
            pass

    def start(scope: str | None = None) -> None:
        blur_active()
        if scope:
            state['scope'] = scope
        deck = build_deck(
            formulas, state['scope'],
            progress=storage.all_progress(),
            favorites=storage.favorites(),
            max_cards=state['count'] or None,
            smart=True,
        )
        state['deck'] = deck
        state['session'] = None
        state['error'] = ''
        if not deck:
            state['error'] = 'Chưa có công thức nào trong phạm vi này. Hãy chọn phạm vi khác.'
        else:
            try:
                # Đáp án nhiễu lấy từ cả môn, nên danh sách ngắn vẫn làm quiz được
                state['session'] = QuizSession(build_quiz_questions(deck, pool=formulas))
            except ValueError as exc:
                state['error'] = str(exc)
        hud.refresh()
        stage.refresh()

    def set_count(value: int) -> None:
        state['count'] = value
        app.storage.user['quiz_count'] = value
        start()

    def choose(option_index: int) -> None:
        """Chọn là chấm ngay; không còn bước xác nhận."""
        session = state['session']
        if session is None or session.confirmed:
            return
        question = session.current
        session.select(option_index)
        correct = session.confirm()
        if correct is None or question is None:
            return
        blur_active()
        storage.record_quiz(question['formula_id'], correct)
        hud.refresh()
        stage.refresh()
        ui.run_javascript(
            "setTimeout(() => document.querySelector('.qz-feedback')"
            "?.scrollIntoView({behavior: 'smooth', block: 'nearest'}), 120)"
        )

    def next_question() -> None:
        session = state['session']
        if session is None or session.finished:
            return
        if not session.confirmed:
            ui.notify('Hãy chọn một đáp án (phím 1–4).', type='info')
            return
        blur_active()
        session.next_question()
        hud.refresh()
        stage.refresh()
        ui.run_javascript('window.scrollTo({top: 0})')

    def render_choice(label: str, option: dict[str, Any], kind: str) -> None:
        """Ô 'Bạn đã chọn' / 'Đáp án đúng' kèm tên công thức."""
        color = '#4ADE80' if kind == 'good' else '#F87171'
        formula = by_id.get(option['formula_id'])
        with ui.element('div').classes(f'qz-panel {kind}'):
            ui.label(label + (f": {formula['name']}" if formula else '')).classes(
                'text-[12.5px] font-semibold leading-snug'
            ).style(f'color:{color}')
            with ui.element('div').classes('mt-1 ch-fit ch-scroll text-left'):
                render_latex(option['latex'])

    def render_solution(question: dict[str, Any], picked: dict[str, Any]) -> None:
        """Lời giải: vì sao đúng/sai, ký hiệu, điều kiện và ví dụ giải từng bước."""
        formula = by_id.get(question['formula_id'])
        if formula is None:
            return
        ui.label('LỜI GIẢI').classes(
            'mt-5 text-[11px] font-bold uppercase tracking-[0.14em]'
        ).style('color:#22D3EE')
        with ui.element('div').classes('mt-1.5 text-[13px] leading-relaxed').style('color:#CBD5E1'):
            ui.label(f"Mô tả trong câu hỏi là của công thức “{formula['name']}”.")
            other = by_id.get(picked['formula_id'])
            if not picked['correct'] and other is not None and other.get('statementText'):
                with ui.element('div').classes('mt-1.5'):
                    render_rich_math(f"Còn “{other['name']}” nói về: {other['statementText']}")
        render_symbols(formula)
        render_conditions(formula)
        examples = formula.get('examples') or []
        for index, example in enumerate(examples, start=1):
            render_example(
                example,
                'VÍ DỤ ÁP DỤNG' if len(examples) == 1 else f'VÍ DỤ ÁP DỤNG {index}',
            )

    def handle_key(event) -> None:
        if event.action.keyup:
            return
        key = event.key
        if key.escape:
            go('/library')
        elif key.number in (1, 2, 3, 4):
            choose(key.number - 1)
        elif key.enter:
            next_question()

    with ui.element('div').classes('w-full flex flex-col items-center px-6 py-8').style(
        'min-height:calc(100vh - var(--nav-h));'
        'background:radial-gradient(900px 400px at 50% -10%, rgba(251,146,60,.07), transparent 70%);'
    ):
        with ui.element('div').classes('w-full max-w-3xl flex flex-col gap-4'):
            with ui.element('div').classes('flex items-center justify-between gap-4 flex-wrap'):
                with ui.element('div'):
                    ui.label('Quiz 4 đáp án').classes(
                        'text-2xl font-bold tracking-tight'
                    ).style('color:#F1F5F9')
                    ui.label(
                        'Phím 1–4 chọn đáp án · Enter sang câu tiếp · Esc thoát'
                    ).classes('ch-kbd mt-1 text-[11.5px]').style('color:#8C9BB0')
                    ui.label('Ưu tiên công thức hay quên và lâu chưa ôn').classes(
                        'mt-1 text-[11.5px]'
                    ).style('color:#8C9BB0')
                with ui.element('div').classes('flex items-center gap-2 flex-wrap'):
                    ui.select(
                        QUIZ_COUNTS, value=state['count'], label='Số câu',
                        on_change=lambda event: set_count(event.value),
                    ).props('outlined dense dark options-dense').style(
                        'background:#151B26;border-radius:9px;min-width:104px'
                    ).on('popup-hide', js_handler=BLUR_JS)
                    ui.select(
                        scope_options, value=initial_scope, label='Phạm vi',
                        on_change=lambda event: start(event.value),
                    ).props('outlined dense dark options-dense').style(
                        'background:#151B26;border-radius:9px;min-width:240px'
                    ).on('popup-hide', js_handler=BLUR_JS)
                    add_button(
                        'Thoát', lambda: go('/library'),
                        style='color:#94A3B8', props='flat no-caps dense',
                    )

            @ui.refreshable
            def hud() -> None:
                session: QuizSession | None = state['session']
                total = len(session.questions) if session else 0
                index = (
                    min(session.index + 1, total) if session and total else 0
                )
                with ui.element('div').classes('flex items-center justify-between gap-3'):
                    ui.label(
                        f'Câu {index} / {total}' if total else 'Chưa bắt đầu'
                    ).classes('text-[13px] font-semibold').style('color:#E6EDF7')
                    if session is not None:
                        with ui.element('div').classes('flex items-center gap-2'):
                            ui.label(f'✓ {session.score} đúng').classes('qz-stat').style('color:#4ADE80')
                            ui.label(f'✗ {session.answered - session.score} sai').classes(
                                'qz-stat'
                            ).style('color:#F87171')
                            if session.answered > 0:
                                ui.label(f'{session.percent()}%').classes('qz-stat').style(
                                    'color:#FB923C'
                                )
                ratio = (session.answered / total) if session and total else 0
                with ui.element('div').classes('w-full mt-2 overflow-hidden rounded-full').style(
                    'height:7px;background:rgba(255,255,255,.06)'
                ):
                    ui.element('div').style(
                        f'height:7px;border-radius:999px;transition:width .2s ease;'
                        f'width:{max(0, min(100, ratio * 100))}%;'
                        'background:linear-gradient(90deg,#FB923C,#22D3EE);'
                    )

            @ui.refreshable
            def stage() -> None:
                session: QuizSession | None = state['session']
                if session is None:
                    with ui.element('div').classes('ch-card p-10 text-center w-full'):
                        ui.label(state['error'] or 'Chưa có bộ câu hỏi.').classes(
                            'text-[14px] leading-relaxed'
                        ).style('color:#94A3B8')
                        add_button(
                            'Về thư viện', lambda: go('/library'),
                            style='background:#22D3EE;color:#04121A;border-radius:9px',
                            classes='mt-4 text-[12px] font-semibold',
                        )
                    return

                if session.finished:
                    with ui.element('div').classes('ch-card p-8 text-center w-full'):
                        ui.label('Hoàn thành!').classes('text-3xl font-extrabold tracking-tight').style(
                            'color:#F1F5F9'
                        )
                        ui.label(
                            f'{session.score} / {session.answered} câu đúng · '
                            f'{session.percent()}%'
                        ).classes('mt-2 text-[15px]').style('color:#22D3EE')
                        with ui.element('div').classes(
                            'flex items-center justify-center gap-2 mt-5 flex-wrap'
                        ):
                            add_button(
                                'Làm lại', lambda: start(state['scope']),
                                style='background:#FB923C;color:#1A0B02;border-radius:9px',
                                classes='text-[12px] font-semibold',
                            )
                            add_button(
                                'Ôn Flashcard bộ này',
                                lambda: go(f"/review/flashcard?scope={quote(state['scope'])}"),
                                style='color:#22D3EE;border:1px solid rgba(34,211,238,.35);'
                                      'border-radius:9px', props='flat no-caps',
                                classes='text-[12px]',
                            )
                            add_button(
                                'Về thư viện', lambda: go('/library'),
                                style='color:#E6EDF7;border:1px solid rgba(255,255,255,.18);'
                                      'border-radius:9px', props='outline no-caps',
                                classes='text-[12px]',
                            )

                    wrong_items = [item for item in session.history if not item['correct']]
                    with ui.element('div').classes('w-full mt-3 text-left'):
                        ui.label(
                            f'XEM LẠI CÂU SAI ({len(wrong_items)})'
                            if wrong_items else 'KHÔNG CÓ CÂU SAI — TUYỆT VỜI!'
                        ).classes('text-[10px] font-semibold uppercase tracking-[0.14em]').style(
                            'color:#FB923C' if wrong_items else '#4ADE80'
                        )
                        for item in wrong_items:
                            question = item['question']
                            picked = question['options'][item['selected']]
                            correct_opt = question['options'][question['correct_index']]
                            with ui.element('div').classes('ch-card mt-2 p-4 w-full min-w-0'):
                                with ui.element('div').classes(
                                    'text-[13px] font-medium leading-relaxed'
                                ).style('color:#E6EDF7'):
                                    render_rich_math(question['prompt'])
                                ui.label(
                                    f"{chapter_short_name(question['topic_id'])} · "
                                    f"{section_name(question['chapter_id'])} · {question['name']}"
                                ).classes('mt-1 text-[10.5px]').style('color:#8C9BB0')
                                with ui.element('div').classes('mt-3 flex flex-col gap-2'):
                                    render_choice('Bạn đã chọn', picked, 'bad')
                                    render_choice('Đáp án đúng', correct_opt, 'good')
                                with ui.expansion('Xem lời giải').props('dense').classes(
                                    'w-full mt-2 text-[12.5px]'
                                ).style('color:#67E8F9'):
                                    render_solution(question, picked)
                                add_button(
                                    'Xem chi tiết công thức →',
                                    lambda _, fid=question['formula_id']: go(
                                        f'/library?formula={fid}'
                                    ),
                                    style='color:#67E8F9;margin-top:8px',
                                    props='flat no-caps dense', classes='text-[11.5px]',
                                )
                    return

                question = session.current
                if question is None:
                    return
                chapter = CHAPTER_BY_ID.get(question['topic_id'])
                with ui.element('div').classes('qz-question w-full'):
                    ui.label(
                        f"{chapter['icon'] if chapter else ''} "
                        f"{chapter_short_name(question['topic_id'])}"
                        f" · {section_name(question['chapter_id'])}"
                    ).classes('text-[11px] font-semibold').style('color:#67E8F9')
                    with ui.element('div').classes(
                        'mt-2.5 text-[17px] font-semibold leading-relaxed'
                    ).style('color:#F1F5F9'):
                        render_rich_math(question['prompt'])
                    ui.label('Công thức nào đúng với mô tả trên?').classes(
                        'mt-2 text-[12px]'
                    ).style('color:#94A3B8')

                for option_index, option in enumerate(question['options']):
                    picked = session.selected == option_index
                    status, badge = 'open', str(option_index + 1)
                    if session.confirmed:
                        if option['correct']:
                            status, badge = 'right', '✓'
                        elif picked:
                            status, badge = 'wrong', '✗'
                        else:
                            status = 'dim'
                    with ui.element('div').classes(f'qz-option {status}').on(
                        'click', lambda _, i=option_index: choose(i)
                    ):
                        ui.label(badge).classes('qz-badge')
                        with ui.element('div').classes('ch-fit ch-scroll flex-1 text-left'):
                            render_latex(option['latex'])

                if session.confirmed:
                    is_correct = session.is_correct
                    picked_option = question['options'][session.selected]
                    correct_option = question['options'][question['correct_index']]
                    with ui.element('div').classes('qz-feedback').style(
                        'border-color:rgba(34,197,94,.45)' if is_correct
                        else 'border-color:rgba(239,68,68,.45)'
                    ):
                        ui.label(
                            'Chính xác!' if is_correct else 'Chưa đúng, xem lại nhé'
                        ).classes('text-[17px] font-bold').style(
                            'color:#4ADE80' if is_correct else 'color:#F87171'
                        )
                        if is_correct:
                            ui.label(f"Công thức: {question['name']}").classes(
                                'mt-1 text-[12.5px]'
                            ).style('color:#94A3B8')
                            with ui.expansion('Xem lời giải').props('dense').classes(
                                'w-full mt-2 text-[12.5px]'
                            ).style('color:#67E8F9'):
                                render_solution(question, picked_option)
                        else:
                            with ui.element('div').classes('mt-3 flex flex-col gap-2'):
                                render_choice('Đáp án đúng', correct_option, 'good')
                                render_choice('Bạn đã chọn', picked_option, 'bad')
                            render_solution(question, picked_option)

                    with ui.element('div').classes(
                        'qz-actions flex w-full items-center justify-end gap-4'
                    ):
                        ui.label('Nhấn Enter để sang câu tiếp').classes('ch-kbd text-[11.5px]').style(
                            'color:#94A3B8'
                        )
                        add_button(
                            'Câu tiếp →'
                            if session.index + 1 < len(session.questions) else 'Xem kết quả →',
                            next_question,
                            style='background:#FB923C;color:#1A0B02;border-radius:11px;'
                                  'height:42px;padding:0 22px',
                            classes='text-[13px] font-semibold',
                        )

            with ui.element('div').classes('w-full flex flex-col gap-3'):
                hud()
                with ui.element('div').classes('flex w-full flex-col gap-3'):
                    stage()

        ui.keyboard(on_key=handle_key)

    start()


@ui.page('/admin')
@login_required
def admin_page() -> None:
    inject_assets()
    set_body_scroll(False)
    navbar('admin')
    storage = user_storage()
    subject = current_subject()
    chapters = subject_chapters(subject)
    default_topic = chapters[1]['id']
    default_section = chapters[1]['chapters'][0]['id']

    state: dict[str, Any] = {'query': '', 'editing_id': None}
    confirm_state: dict[str, Any] = {'action': None}

    topic_options = {c['id']: f"{c['icon']} {c['name']}".strip() for c in chapters}
    chapter_options = {
        sec['id']: f"{chapter['name']} · {sec['name']}"
        for chapter in chapters
        for sec in chapter['chapters']
    }

    def slug(text: str, fallback: str = 'cong-thuc-moi') -> str:
        value = re.sub(r'[^a-z0-9]+', '-', normalize_ascii(text)).strip('-')
        return value or fallback

    def unique_id(name: str) -> str:
        existing = {f['id'] for f in get_catalog(storage)} | storage.deleted_ids()
        base = slug(name)
        candidate = base
        counter = 2
        while candidate in existing:
            candidate = f'{base}-{counter}'
            counter += 1
        return candidate

    # ------------------------------------------------------------- dialogs
    form_dialog = ui.dialog()
    confirm_dialog = ui.dialog()
    confirm_label = None

    def ask_confirm(message: str, action) -> None:
        confirm_state['action'] = action
        if confirm_label is not None:
            confirm_label.set_text(message)
        confirm_dialog.open()

    with confirm_dialog, ui.card().classes('ch-card p-6').style(
        'width:440px;max-width:92vw;background:#151B26'
    ):
        ui.label('Xác nhận').classes('text-[16px] font-bold').style('color:#F1F5F9')
        confirm_label = ui.label('').classes('mt-2 text-[13px] leading-relaxed').style(
            'color:#94A3B8'
        )
        with ui.row().classes('mt-4 justify-end gap-2 w-full'):
            plain_button('Huỷ', on_click=confirm_dialog.close).props('flat no-caps').style(
                'color:#94A3B8'
            )

            def run_confirm() -> None:
                action = confirm_state.get('action')
                confirm_dialog.close()
                if callable(action):
                    action()

            plain_button('Đồng ý', on_click=run_confirm).props('unelevated no-caps').style(
                'background:#EF4444;color:white'
            )

    with form_dialog, ui.card().classes('ch-card p-6').style(
        'width:920px;max-width:94vw;max-height:88vh;overflow-y:auto;background:#151B26'
    ):
        form_title = ui.label('Thêm công thức').classes('text-lg font-bold').style(
            'color:#F1F5F9'
        )

        with ui.element('div').classes('grid grid-cols-1 md:grid-cols-2 gap-3 w-full mt-3'):
            name_input = ui.input(label='Tên công thức').props('outlined dense dark').classes('w-full')
            statement_input = ui.input(
                label='Mô tả / câu hỏi (statementText)'
            ).props('outlined dense dark').classes('w-full')
            topic_select = ui.select(
                topic_options, value=default_topic, label='Chương'
            ).props('outlined dense dark options-dense').classes('w-full')
            chapter_select = ui.select(
                chapter_options, value=default_section, label='Mục'
            ).props('outlined dense dark options-dense').classes('w-full')

        latex_input = ui.textarea(label='LaTeX (không kèm dấu $)').props(
            'outlined dense dark autogrow'
        ).classes('w-full mt-2 ch-mono').style('font-size:12.5px')

        ui.label('XEM TRƯỚC').classes(
            'mt-3 text-[10px] font-semibold uppercase tracking-[0.14em]'
        ).style('color:#8C9BB0')

        with ui.element('div').classes('ch-card mt-1 p-4 w-full min-w-0').style(
            'background:rgba(255,255,255,.02)'
        ):
            preview_name = ui.label('Công thức mới').classes(
                'text-[13px] font-semibold'
            ).style('color:#94A3B8')
            with ui.element('div').classes(
                'mt-2 w-full overflow-x-auto ch-scroll text-left'
            ):
                preview_math = ui.html('', sanitize=False, tag='span')
                preview_hint = ui.label('Nhập LaTeX để xem trước...').classes(
                    'text-[12px] italic'
                ).style('color:#7F8EA3')

        def update_preview() -> None:
            preview_name.set_text(name_input.value or 'Công thức mới')
            latex = (latex_input.value or '').strip()
            preview_math.set_content(render_latex_html(latex, display_mode=True))
            preview_math.set_visibility(bool(latex))
            preview_hint.set_visibility(not latex)

        latex_input.on_value_change(lambda _: update_preview())
        name_input.on_value_change(lambda _: update_preview())

        conditions_input = ui.textarea(
            label='Điều kiện áp dụng (mỗi dòng một điều kiện)'
        ).props('outlined dense dark autogrow').classes('w-full mt-2')
        symbols_input = ui.textarea(
            label='Ký hiệu (mỗi dòng: ký_hiệu = ý nghĩa)'
        ).props('outlined dense dark autogrow').classes('w-full mt-2')
        tags_input = ui.input(label='Tags (phân cách bằng dấu phẩy)').props(
            'outlined dense dark'
        ).classes('w-full mt-2')

        with ui.element('div').classes('grid grid-cols-1 md:grid-cols-2 gap-3 w-full mt-2'):
            example_problem = ui.textarea(
                label='Ví dụ — đề bài (rich text: $...$)'
            ).props('outlined dense dark autogrow').classes('w-full')
            example_answer = ui.textarea(
                label='Ví dụ — đáp án (LaTeX thuần hoặc rich text)'
            ).props('outlined dense dark autogrow').classes('w-full')
        example_steps = ui.textarea(
            label='Ví dụ — các bước giải (mỗi dòng một bước)'
        ).props('outlined dense dark autogrow').classes('w-full mt-2')

        with ui.row().classes('mt-4 justify-end gap-2 w-full'):
            plain_button('Huỷ', on_click=form_dialog.close).props('flat no-caps').style(
                'color:#94A3B8'
            )

            def save_form() -> None:
                name = (name_input.value or '').strip()
                latex = (latex_input.value or '').strip()
                topic_id = topic_select.value
                chapter_id = chapter_select.value
                if not name:
                    ui.notify('Tên công thức không được để trống.', type='negative')
                    return
                if not latex:
                    ui.notify('LaTeX không được để trống.', type='negative')
                    return
                hit = SECTION_BY_ID.get(chapter_id)
                if hit is None or hit[0]['id'] != topic_id:
                    ui.notify('Mục không thuộc chương đã chọn.', type='negative')
                    return

                conditions = [
                    line.strip() for line in (conditions_input.value or '').splitlines()
                    if line.strip()
                ]
                symbols = []
                for line in (symbols_input.value or '').splitlines():
                    if '=' in line:
                        symbol, meaning = line.split('=', 1)
                        if symbol.strip():
                            symbols.append({
                                'symbol': symbol.strip(),
                                'meaning': meaning.strip(),
                            })
                tags = [
                    tag.strip() for tag in (tags_input.value or '').split(',')
                    if tag.strip()
                ]
                examples = []
                problem = (example_problem.value or '').strip()
                answer = (example_answer.value or '').strip()
                steps = [
                    line.strip() for line in (example_steps.value or '').splitlines()
                    if line.strip()
                ]
                if problem or answer:
                    examples.append({
                        'problemLatex': problem,
                        'stepsLatex': steps,
                        'answerLatex': answer,
                    })

                formula_id = state['editing_id'] or unique_id(name)
                raw = {
                    'id': formula_id,
                    'topicId': topic_id,
                    'chapterId': chapter_id,
                    'name': name,
                    'nameAscii': normalize_ascii(name),
                    'latex': latex,
                    'statementText': (statement_input.value or '').strip()
                    or f'Chọn công thức đúng cho: {name}',
                    'symbols': symbols,
                    'conditions': conditions,
                    'examples': examples,
                    'tags': tags,
                    'source': 'user',
                    'quizAnswerLatex': None,
                }
                formula = normalize_formula(raw)
                if formula is None:
                    ui.notify('Dữ liệu chưa hợp lệ.', type='negative')
                    return
                if not storage.save_custom_formula(formula):
                    ui.notify('Không lưu được công thức.', type='negative')
                    return
                ui.notify('Đã lưu công thức.', type='positive')
                form_dialog.close()
                table.refresh()
                stats_row.refresh()

            plain_button('Lưu công thức', on_click=save_form).props('unelevated no-caps').style(
                'background:#22D3EE;color:#04121A'
            )

    def open_form(formula: dict[str, Any] | None = None) -> None:
        state['editing_id'] = formula['id'] if formula else None
        form_title.set_text('Sửa công thức' if formula else 'Thêm công thức')
        name_input.value = formula['name'] if formula else ''
        statement_input.value = formula.get('statementText', '') if formula else ''
        topic_select.value = formula['topicId'] if formula else default_topic
        chapter_select.value = formula['chapterId'] if formula else default_section
        latex_input.value = formula['latex'] if formula else ''
        conditions_input.value = '\n'.join(formula.get('conditions') or []) if formula else ''
        symbols_input.value = (
            '\n'.join(
                f"{symbol['symbol']} = {symbol['meaning']}"
                for symbol in (formula.get('symbols') or [])
            ) if formula else ''
        )
        tags_input.value = ', '.join(formula.get('tags') or []) if formula else ''
        if formula and formula.get('examples'):
            example = formula['examples'][0]
            example_problem.value = example.get('problemLatex', '')
            example_answer.value = example.get('answerLatex', '')
            example_steps.value = '\n'.join(example.get('stepsLatex') or [])
        else:
            example_problem.value = ''
            example_answer.value = ''
            example_steps.value = ''
        update_preview()
        form_dialog.open()

    @ui.refreshable
    def stats_row() -> None:
        catalog = subject_catalog(storage, subject)
        ids = {f['id'] for f in catalog}
        with ui.element('div').classes('flex items-center gap-2 flex-wrap'):
            for value, label, color in [
                (len(catalog), 'tổng công thức', '#22D3EE'),
                (sum(1 for f in catalog if f['source'] == 'seed'), 'seed', '#94A3B8'),
                (sum(1 for f in catalog if f['source'] == 'user'), 'của bạn', '#FB923C'),
                (len(ids & set(storage.favorites())), 'đã lưu', '#FBBF24'),
                (len(ids & set(storage.all_progress())), 'đã ôn', '#A78BFA'),
            ]:
                with ui.element('div').classes('ch-card px-3 py-1.5 flex items-center gap-1.5'):
                    ui.label(str(value)).classes('text-[13px] font-bold').style(f'color:{color}')
                    ui.label(label).classes('text-[10px] uppercase tracking-wider').style(
                        'color:#8C9BB0'
                    )

    def delete_formula(formula: dict[str, Any]) -> None:
        def do_delete() -> None:
            storage.delete_formula(formula['id'])
            table.refresh()
            stats_row.refresh()
            ui.notify('Đã xoá công thức.', type='positive')

        ask_confirm(
            f"Xoá \"{formula['name']}\"? Có thể khôi phục bằng nút Khôi phục mặc định.",
            do_delete,
        )

    @ui.refreshable
    def table() -> None:
        catalog = subject_catalog(storage, subject)
        query = normalize_ascii(state['query'])
        if query:
            catalog = [f for f in catalog if query in normalize_ascii(
                f"{f['name']} {f['nameAscii']} {f['topicId']} {f['chapterId']}"
            )]

        with ui.element('div').classes('ch-card w-full overflow-hidden'):
            with ui.element('div').classes(
                'flex items-center px-4 py-2.5 text-[10px] font-semibold uppercase tracking-wider'
            ).style('color:#8C9BB0;border-bottom:1px solid rgba(255,255,255,.08)'):
                ui.label('Công thức').classes('flex-1')
                ui.label('Mục').classes('w-64 hidden lg:block')
                ui.label('Nguồn').classes('w-24 hidden md:block')
                ui.label('Thao tác').classes('w-28 text-right')

            with ui.element('div').classes('ch-scroll').style(
                'max-height:56vh;overflow-y:auto'
            ):
                if not catalog:
                    ui.label('Không có công thức phù hợp.').classes(
                        'p-6 text-[13px] italic'
                    ).style('color:#8C9BB0')
                for formula in catalog:
                    with ui.element('div').classes('flex items-center px-4 py-2.5 gap-3').style(
                        'border-bottom:1px solid rgba(255,255,255,.05)'
                    ):
                        with ui.element('div').classes('flex-1 min-w-0'):
                            ui.label(formula['name']).classes(
                                'text-[13px] font-medium truncate'
                            ).style('color:#E6EDF7')
                            ui.label(formula['id']).classes('text-[10px] truncate').style(
                                'color:#7F8EA3'
                            )
                        ui.label(section_name(formula['chapterId'])).classes(
                            'w-64 text-[11px] truncate hidden lg:block'
                        ).style('color:#94A3B8')
                        with ui.element('div').classes('w-24 hidden md:block'):
                            is_user = formula.get('source') == 'user'
                            ui.label('của bạn' if is_user else 'seed').classes('ch-chip').style(
                                'color:#FB923C;border-color:rgba(251,146,60,.35)' if is_user
                                else 'color:#22D3EE;border-color:rgba(34,211,238,.28)'
                            )
                        with ui.element('div').classes(
                            'w-28 flex items-center justify-end gap-1'
                        ):
                            plain_button(
                                '✎', on_click=lambda _, f=formula: open_form(f)
                            ).props('flat dense no-caps').style('color:#22D3EE;padding:4px 8px;font-size:15px')
                            plain_button(
                                '🗑', on_click=lambda _, f=formula: delete_formula(f)
                            ).props('flat dense no-caps').style('color:#EF4444;padding:4px 8px;font-size:14px')

    def export_json() -> None:
        payload = json.dumps(storage.export_state(), ensure_ascii=False, indent=2)
        ui.download(payload.encode('utf-8'), 'calchub-export.json', 'application/json')
        ui.notify('Đã xuất JSON.', type='positive')

    async def import_json(event) -> None:
        try:
            content = await event.file.read()
            raw = content.decode('utf-8-sig') if isinstance(content, bytes) else str(content)
            storage.import_state(raw)
        except Exception as exc:
            ui.notify(f'Import thất bại: {exc}', type='negative')
            return
        ui.notify('Đã import dữ liệu.', type='positive')
        table.refresh()
        stats_row.refresh()

    def reset_defaults() -> None:
        storage.reset_all()
        table.refresh()
        stats_row.refresh()
        ui.notify('Đã khôi phục dữ liệu mặc định.', type='positive')

    with ui.element('div').classes('w-full px-6 py-7').style(
        'min-height:calc(100vh - var(--nav-h))'
    ):
        with ui.element('div').classes('w-full max-w-7xl mx-auto flex flex-col gap-4'):
            with ui.element('div').classes('flex items-end justify-between gap-4 flex-wrap'):
                with ui.element('div'):
                    ui.label('Quản lý công thức').classes(
                        'text-2xl font-bold tracking-tight'
                    ).style('color:#F1F5F9')
                    ui.label('Thêm, sửa, xoá và sao lưu thư viện của bạn.').classes(
                        'mt-1 text-[12px]'
                    ).style('color:#8C9BB0')
                with ui.element('div').classes('flex items-center gap-2 flex-wrap'):
                    add_button(
                        '+ Thêm công thức', lambda: open_form(None),
                        style='background:#22D3EE;color:#04121A;height:36px;padding:0 16px',
                        classes='text-[14px] font-semibold',
                    )
                    plain_button('Xuất JSON', on_click=export_json).props('outline no-caps').style(
                        'color:#E6EDF7;border-color:rgba(255,255,255,.18)'
                    )
                    ui.upload(
                        on_upload=import_json,
                        auto_upload=True,
                        max_file_size=5_000_000,
                    ).props('accept=.json').classes('ch-import hidden')
                    plain_button('Nhập JSON').props('outline no-caps').style(
                        'color:#E6EDF7;border-color:rgba(255,255,255,.18)'
                    ).on('click', js_handler=(
                        "() => document.querySelector('.ch-import input[type=file]').click()"
                    ))
                    plain_button(
                        'Khôi phục mặc định',
                        on_click=lambda: ask_confirm(
                            'Khôi phục mặc định sẽ xoá toàn bộ tiến độ, yêu thích và công thức '
                            'tự thêm/sửa ở cả 3 môn của tài khoản này. Bạn có chắc không?',
                            reset_defaults,
                        ),
                    ).props('flat no-caps').style('color:#FB923C')

            with ui.element('div'):
                stats_row()

            ui.input(
                placeholder='🔍 Lọc theo tên / chương / mục...',
                on_change=lambda event: (
                    state.update({'query': event.value or ''}), table.refresh()
                ),
            ).props('outlined dense clearable dark').classes('w-full max-w-md').style(
                'background:#151B26;border-radius:10px'
            )

            with ui.element('div'):
                table()

            ui.label(
                'Công thức seed là dữ liệu gốc (chỉnh sửa sẽ tạo bản ghi "của bạn" đè lên). '
                'Import/Export dùng JSON chuẩn của CalcHub (tương thích bản React).'
            ).classes('text-[11px] leading-relaxed').style('color:#7F8EA3')

from pathlib import Path
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from nicegui import app

_STATIC_DIR = Path(__file__).resolve().parent / "static"
if _STATIC_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")

@app.get("/manifest.json")
def manifest():
    data = """{
      "name": "CalcHub — Sổ tay Toán Đại học",
      "short_name": "CalcHub",
      "start_url": "/",
      "scope": "/",
      "display": "standalone",
      "background_color": "#0f172a",
      "theme_color": "#0f172a",
      "icons": [
        {"src": "/static/icon-192.png", "sizes": "192x192", "type": "image/png"},
        {"src": "/static/icon-512.png", "sizes": "512x512", "type": "image/png"}
      ]
    }"""
    return Response(content=data, media_type="application/manifest+json")

@app.get("/sw.js")
def sw():
    code = """
    self.addEventListener("install", e => self.skipWaiting());
    self.addEventListener("activate", e => e.waitUntil(clients.claim()));
    self.addEventListener("fetch", e => {
      if (e.request.method !== "GET") return;
      e.respondWith(fetch(e.request).catch(() => caches.match(e.request)));
    });
    """
    return Response(
        content=code,
        media_type="application/javascript",
        headers={"Service-Worker-Allowed": "/"},
    )
# ============================================================================
# 7. ENTRY POINT
# ============================================================================

def main() -> None:
    ui.add_head_html("""
    <link rel="manifest" href="/manifest.json">
    <meta name="theme-color" content="#0f172a">
    <script>
      if ("serviceWorker" in navigator) {
        window.addEventListener("load", () => {
          navigator.serviceWorker.register("/sw.js").catch(() => {});
        });
      }
    </script>
    """,shared=True)
    ui.run(
        host=os.environ.get('HOST', '0.0.0.0'),
        port=int(os.environ.get('PORT', '7860')),
        title='CalcHub — Sổ tay Toán Đại học',
        dark=True,
        reload=os.environ.get('CALCHUB_RELOAD', '0') == '1',
        show=False,
        favicon='∫',
        storage_secret=os.environ.get('CALCHUB_SECRET') or get_storage().session_secret(),
    )


if __name__ in {'__main__', '__mp_main__'}:
    main()
