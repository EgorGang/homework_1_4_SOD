import requests
import time
import pandas as pd
import os
from datetime import datetime

def fetch_page(url, params):
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        response = requests.get(
            url, 
            params=params, 
            timeout=20, 
            headers=headers,
            proxies={"http": None, "https": None} 
        )
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Ошибка сети: {e}")
        return None

def collect_data(total_limit=500, page_size=100):
    """
    Функция сбора данных постранично.
    """
    base_url = "https://dummyjson.com/products"
    all_products = []
    
    pages = (total_limit // page_size) + (1 if total_limit % page_size > 0 else 0)
    
    for page in range(pages):
        skip = page * page_size
        params = {
            "limit": page_size,
            "skip": skip
        }
        
        print(f"Загрузка страницы {page + 1} (записи с {skip} по {skip + page_size})...")
        data = fetch_page(base_url, params)
        
        if data and 'products' in data:
            all_products.extend(data['products'])
        else:
            print("Не удалось получить данные для этой страницы.")

        time.sleep(1.5) 
        
    return all_products

def save_raw(data, filename):
    """
    Функция сохранения сырых данных.
    """
    os.makedirs(os.path.dirname(filename), exist_ok=True)
    
    df = pd.DataFrame(data)
    df.to_json(filename, orient='records', force_ascii=False, indent=4)
    print(f"Успешно сохранено {len(df)} записей в файл {filename}")

if __name__ == "__main__":
    print("Запуск сбора...")
    raw_data = collect_data(total_limit=500, page_size=100)
    
    if raw_data:
        current_date = datetime.now().strftime("%Y-%m-%d")
        save_path = f"data/raw/products_raw_{current_date}.json"
        
        save_raw(raw_data, save_path)
        print("Готово.")
    else:
        print("Не удалось собрать данные.")
