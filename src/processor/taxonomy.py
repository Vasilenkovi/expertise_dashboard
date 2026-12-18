"""Таксономия OECD FOS 2007 (уровни 1–2, без разделов «Другие …») и цвета для графиков.

Цвет направления — оттенок цвета его укрупнённой области; одна палитра на все графики
дашборда (та же, что на слайдах).
"""
from __future__ import annotations

FOS_L1 = {
    "1": ("Естественные науки", "Natural sciences", "#3B6FB6"),
    "2": ("Технические науки", "Engineering and technology", "#E07B39"),
    "3": ("Медицинские науки", "Medical and health sciences", "#C8443F"),
    "4": ("Сельскохозяйственные науки", "Agricultural sciences", "#5A9E4B"),
    "5": ("Социальные науки", "Social sciences", "#8E6BB5"),
    "6": ("Гуманитарные науки", "Humanities", "#B08D57"),
}

FOS_L2 = {
    "1.01": ("Математика", "Mathematics"),
    "1.02": ("Информатика", "Computer and information sciences"),
    "1.03": ("Физика", "Physical sciences"),
    "1.04": ("Химия", "Chemical sciences"),
    "1.05": ("Науки о Земле", "Earth and related environmental sciences"),
    "1.06": ("Биология", "Biological sciences"),
    "2.01": ("Строительство", "Civil engineering"),
    "2.02": ("Электротехника", "Electrical engineering, electronic engineering, information engineering"),
    "2.03": ("Машиностроение", "Mechanical engineering"),
    "2.04": ("Хим. технологии", "Chemical engineering"),
    "2.05": ("Материаловедение", "Materials engineering"),
    "2.06": ("Мед. инженерия", "Medical engineering"),
    "2.07": ("Экол. инженерия", "Environmental engineering"),
    "2.08": ("Экол. биотехнологии", "Environmental biotechnology"),
    "2.09": ("Пром. биотехнологии", "Industrial biotechnology"),
    "2.10": ("Нанотехнологии", "Nano-technology"),
    "3.01": ("Фундаментальная медицина", "Basic medicine"),
    "3.02": ("Клиническая медицина", "Clinical medicine"),
    "3.03": ("Здравоохранение", "Health sciences"),
    "3.04": ("Мед. биотехнологии", "Medical biotechnology"),
    "4.01": ("Агрономия, лесное хозяйство", "Agriculture, forestry, and fisheries"),
    "4.02": ("Животноводство", "Animal and dairy science"),
    "4.03": ("Ветеринария", "Veterinary science"),
    "4.04": ("Агробиотехнологии", "Agricultural biotechnology"),
    "5.01": ("Психология", "Psychology"),
    "5.02": ("Экономика", "Economics and business"),
    "5.03": ("Образование", "Educational sciences"),
    "5.04": ("Социология", "Sociology"),
    "5.05": ("Право", "Law"),
    "5.06": ("Политология", "Political science"),
    "5.07": ("Соц. и эк. география", "Social and economic geography"),
    "5.08": ("Медиа и коммуникации", "Media and communications"),
    "6.01": ("История и археология", "History and archaeology"),
    "6.02": ("Языкознание", "Languages and literature"),
    "6.03": ("Философия", "Philosophy, ethics and religion"),
    "6.04": ("Искусство", "Arts"),
}

_SHADES = [0.0, 0.38, -0.3, 0.6, -0.48, 0.22, -0.15, 0.72, 0.5, -0.38]


def _shade(hex_color: str, k: float) -> str:
    rgb = [int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]
    out = [c + (255 - c) * k if k > 0 else c * (1 + k) for c in rgb]
    return "#" + "".join(f"{int(round(max(0, min(255, v)))):02x}" for v in out)


def area_of(code: str) -> str:
    return code.split(".")[0]


def domain_color(code: str) -> str:
    """Цвет направления (уровень 2) или области (уровень 1)."""
    base = FOS_L1[area_of(code)][2]
    if "." not in code:
        return base
    siblings = sorted(c for c in FOS_L2 if area_of(c) == area_of(code))
    return _shade(base, _SHADES[siblings.index(code) % len(_SHADES)])
