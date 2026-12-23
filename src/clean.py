"""
Очистка сырого JSON-снимка (ДЗ 3).
Использование ИИ: каркас кода и Docker-файлов подготовлен с помощью ИИ (DeepSeek).
Автор проверил правила и может объяснить каждый шаг.

"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

RAW_DIR = Path("data/raw")
RAW_GLOB = "products_raw_*.json"
FALLBACK_RAW = Path("data/raw/products_raw_2026-12-13.json")

PROCESSED_DIR = Path("data/processed")
CLEAN_PATH = PROCESSED_DIR / "clean.csv"
JOURNAL_PATH = PROCESSED_DIR / "cleaning_journal.csv"

ALLOWED_CATEGORIES = {
    "beauty", "fragrances", "furniture", "groceries", "home-decoration",
    "kitchen-accessories", "laptops", "mens-shirts", "mens-shoes",
    "mens-watches", "mobile-accessories", "motorcycle", "skin-care",
    "smartphones", "sports-accessories", "sunglasses", "tablets", "tops",
    "vehicle", "womens-bags", "womens-dresses", "womens-jewellery",
    "womens-shoes", "womens-watches",
}

CRITICAL_FIELDS = ("id", "title", "category", "price", "rating", "stock")
RATING_MIN, RATING_MAX = 0.0, 5.0
MIN_KEEP_SHARE = 0.5  # страховка от случайного массового удаления


def find_raw_file() -> Path:
    candidates = sorted(RAW_DIR.glob(RAW_GLOB))
    if candidates:
        return candidates[-1]
    if FALLBACK_RAW.exists():
        return FALLBACK_RAW
    raise FileNotFoundError(
        f"В {RAW_DIR} нет файлов по маске {RAW_GLOB} и нет {FALLBACK_RAW}"
    )


def load_raw(path: Path) -> pd.DataFrame:
    with path.open("r", encoding="utf-8") as f:
        payload = json.load(f)

    if isinstance(payload, list):
        rows = payload
    elif isinstance(payload, dict) and isinstance(payload.get("products"), list):
        rows = payload["products"]
    elif isinstance(payload, dict) and isinstance(payload.get("data"), list):
        rows = payload["data"]
    elif isinstance(payload, dict):
        rows = [payload]
    else:
        raise ValueError("Неожиданная структура JSON: ожидался список или dict с products/data")

    if not rows:
        raise ValueError("JSON-снимок пуст: нет записей для очистки")

    return pd.DataFrame(rows)


def flatten_nested(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    if "dimensions" in df.columns:
        dims = df["dimensions"]
        for key in ("width", "height", "depth"):
            df[f"dimension_{key}"] = dims.apply(
                lambda x, k=key: x.get(k) if isinstance(x, dict) else None
            )

    if "meta" in df.columns:
        meta = df["meta"]
        df["meta_created_at"] = meta.apply(
            lambda x: x.get("createdAt") if isinstance(x, dict) else None
        )
        df["meta_updated_at"] = meta.apply(
            lambda x: x.get("updatedAt") if isinstance(x, dict) else None
        )
        df["meta_barcode"] = meta.apply(
            lambda x: x.get("barcode") if isinstance(x, dict) else None
        )

    if "reviews" in df.columns:
        df["reviews_count"] = df["reviews"].apply(
            lambda x: len(x) if isinstance(x, list) else pd.NA
        )

    if "images" in df.columns:
        df["images_count"] = df["images"].apply(
            lambda x: len(x) if isinstance(x, list) else pd.NA
        )

    if "tags" in df.columns:
        df["tags"] = df["tags"].apply(
            lambda x: ";".join(map(str, x)) if isinstance(x, list)
            else (x if pd.notna(x) else pd.NA)
        )

    drop_cols = [c for c in ("dimensions", "meta", "reviews", "images", "thumbnail")
                 if c in df.columns]
    return df.drop(columns=drop_cols)


def coerce_types(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    str_cols = [
        "id", "title", "description", "category", "brand", "sku",
        "warrantyInformation", "shippingInformation", "availabilityStatus",
        "returnPolicy", "meta_barcode", "tags",
    ]
    for c in str_cols:
        if c in df.columns:
            s = df[c].astype("string").str.strip()
            df[c] = s.mask(s == "")

    if "category" in df.columns:
        df["category"] = df["category"].str.lower()

    num_cols = [
        "price", "discountPercentage", "rating", "stock", "weight",
        "minimumOrderQuantity", "dimension_width", "dimension_height",
        "dimension_depth", "reviews_count", "images_count",
    ]
    for c in num_cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")

    for c in ("meta_created_at", "meta_updated_at"):
        if c in df.columns:
            df[c] = pd.to_datetime(df[c], errors="coerce", utc=True)

    return df


def drop_full_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    return df.drop_duplicates()


def handle_missing(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    critical = [c for c in CRITICAL_FIELDS if c in df.columns]
    mask = df[critical].notna().all(axis=1)
    if "id" in df.columns:
        mask &= df["id"].str.len().fillna(0) > 0
    if "category" in df.columns:
        mask &= df["category"].str.len().fillna(0) > 0
    return df[mask]


def drop_invalid_values(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    mask = pd.Series(True, index=df.index)

    if "price" in df.columns:
        mask &= df["price"] >= 0
    if "rating" in df.columns:
        mask &= df["rating"].between(RATING_MIN, RATING_MAX)
    if "stock" in df.columns:
        mask &= df["stock"] >= 0
    if "discountPercentage" in df.columns:
        mask &= df["discountPercentage"].isna() | df["discountPercentage"].between(0, 100)
    if "weight" in df.columns:
        mask &= df["weight"].isna() | (df["weight"] >= 0)
    if "category" in df.columns:
        mask &= df["category"].isin(ALLOWED_CATEGORIES)

    return df[mask]


def resolve_key_duplicates(df: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    dup_mask = df["id"].duplicated(keep=False)
    conflict_ids = int(df.loc[dup_mask, "id"].nunique())
    conflict_rows = int(dup_mask.sum())

    sort_col = None
    for c in ("meta_updated_at", "meta_created_at"):
        if c in df.columns and df[c].notna().any():
            sort_col = c
            break

    if sort_col:
        df = df.sort_values(sort_col, kind="mergesort")
        note = (
            f"конфликтных id: {conflict_ids}, строк в конфликтах: {conflict_rows}; "
            f"оставлена свежая версия по {sort_col}"
        )
    else:
        note = (
            f"конфликтных id: {conflict_ids}, строк в конфликтах: {conflict_rows}; "
            "метадаты отсутствуют — оставлена последняя запись в порядке снимка"
        )

    df = df.drop_duplicates(subset=["id"], keep="last")
    return df, note


PIPELINE = [
    ("flatten_nested", flatten_nested,
     "dimensions, meta, reviews, images, tags",
     "Распаковка вложенных полей и исключение URL-графики",
     "Для табличного анализа нужны плоские скалярные поля; сырой JSON остаётся нетронутым",
     "Ссылки на изображения и полные списки отзывов вне плоской таблицы"),
    ("coerce_types", coerce_types,
     "id, category, price, discountPercentage, rating, stock, weight, meta_*",
     "Приведение типов",
     "Корректные типы нужны для сравнений, сортировки и assert-проверок",
     "Невалидные числа/даты станут NA и будут отсеяны на шаге пропусков"),
    ("drop_full_duplicates", drop_full_duplicates,
     "все поля",
     "Удаление полных дубликатов",
     "Полное совпадение строк — техническая ошибка сбора/склейки страниц",
     "Только идентичные копии"),
    ("handle_missing", handle_missing,
     "id, title, category, price, rating, stock",
     "Удаление строк с пропусками в критичных полях",
     "Без этих полей нельзя описать товар и ответить на вопрос о цене и рейтинге",
     "Наблюдения с пропусками в критичных полях (ожидаемо малая доля)"),
    ("drop_invalid_values", drop_invalid_values,
     "price, rating, stock, discountPercentage, weight, category",
     "Удаление невозможных значений",
     "Цена/остаток < 0, рейтинг вне [0,5], скидка вне [0,100], неизвестная категория",
     "Редкие ошибочные записи"),
    ("resolve_key_duplicates", resolve_key_duplicates,
     "id",
     "Конфликт ключа: среди валидных версий оставляем самую свежую",
     "id должен быть уникален; свежая валидная версия приоритетна",
     "Старые версии карточек товара (сознательный выбор)"),
]


def pipe(df: pd.DataFrame, steps) -> tuple[pd.DataFrame, list[dict]]:
    journal: list[dict] = []
    for name, fn, field, rule, why, could_lose in steps:
        before = len(df)
        result = fn(df)
        note = ""
        if isinstance(result, tuple):
            df, note = result
        else:
            df = result
        after = len(df)
        journal.append({
            "Шаг": name,
            "Поле": field,
            "Правило": rule,
            "Почему оно подходит": why,
            "Строк до": before,
            "Строк после": after,
            "Удалено строк": before - after,
            "Что могли потерять": could_lose,
            "Примечание": note,
        })
    return df, journal


def validate(df: pd.DataFrame, raw_rows: int) -> None:
    assert not df.empty, "Результат пустой"

    assert "id" in df.columns, "После очистки отсутствует ключ id"
    assert df["id"].notna().all(), "id содержит пропуски"
    assert (df["id"].str.len() > 0).all(), "id содержит пустые строки"
    assert df["id"].is_unique, "id не уникален после очистки"

    for col in ("title", "category", "price", "rating", "stock"):
        assert col in df.columns, f"Отсутствует критичное поле {col}"
        assert df[col].notna().all(), f"Пропуски в критичном поле {col}"

    assert (df["price"] >= 0).all(), "Отрицательная цена после очистки"
    assert df["rating"].between(RATING_MIN, RATING_MAX).all(), "rating вне [0,5]"
    assert (df["stock"] >= 0).all(), "Отрицательный stock после очистки"
    assert df["category"].isin(ALLOWED_CATEGORIES).all(), "Неизвестная категория"

    if "discountPercentage" in df.columns:
        disc = df["discountPercentage"].dropna()
        assert disc.between(0, 100).all(), "discountPercentage вне [0,100]"

    keep_share = len(df) / raw_rows
    assert keep_share >= MIN_KEEP_SHARE, (
        f"Осталось только {keep_share:.1%} строк — ниже обоснованного порога "
        f"{MIN_KEEP_SHARE:.0%}"
    )


def main() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    raw_path = find_raw_file()
    print(f"Входной снимок: {raw_path}")

    raw = load_raw(raw_path)
    raw_rows = len(raw)

    df, journal = pipe(raw, PIPELINE)
    validate(df, raw_rows)

    df.to_csv(CLEAN_PATH, index=False, encoding="utf-8")
    jdf = pd.DataFrame(journal)
    jdf.to_csv(JOURNAL_PATH, index=False, encoding="utf-8")

    print("=== ОТЧЁТ ОБ ОЧИСТКЕ ===")
    print(jdf.to_string(index=False))
    print(f"raw rows: {raw_rows}; clean rows: {len(df)}; сохранено: {len(df) / raw_rows:.1%}")
    print(f"Записано: {CLEAN_PATH} и {JOURNAL_PATH}")
    print("Все assert-проверки пройдены.")


if __name__ == "__main__":
    main()